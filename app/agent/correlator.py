"""
SRE RAG Agent — Alert-to-Change Correlation Engine (v4.1)
Correlates incident telemetry against recent ArgoCD deployment events using
temporal recency decay, ArgoCD health/sync status, and technical SRE token overlap.
"""

import re
import time
from typing import Any

from integrations.argocd import normalize_deployed_at
from rag.tokenizer import tokenize_technical

CORRELATION_THRESHOLD = 0.45
_RECENCY_WEIGHT = 0.45
_STATUS_WEIGHT = 0.25
_OVERLAP_WEIGHT = 0.30
_MAX_FUTURE_SKEW_SECONDS = 60.0

_STOPWORDS = frozenset({
    "a", "an", "and", "at", "by", "for", "from", "in", "into", "is", "of",
    "on", "or", "the", "to", "with", "without", "pod", "pods", "api", "app",
    "service", "container", "deployment", "yaml", "yml", "json", "helm",
    "values", "sre", "rag", "changed", "updated", "reduced", "bumped",
    "lowered", "set", "name", "text", "default", "high",
})

_SYMPTOM_EQUIVALENTS: dict[str, set[str]] = {
    "oom": {"memory", "oom", "oomkilled", "137"},
    "oomkilled": {"memory", "oom", "oomkilled", "137"},
    "137": {"memory", "oom", "oomkilled", "137"},
    "memory": {"memory", "oom", "oomkilled", "137"},
    "enospc": {"pvc", "storage", "disk", "volume", "quota"},
    "x509": {"tls", "ssl", "cert", "certificate"},
}


def _meaningful_tokens(text: str) -> set[str]:
    """Extract normalized technical tokens while dropping generic filler words."""
    return {tok for tok in tokenize_technical(text) if tok not in _STOPWORDS}


def _extract_query_context(incident_query: str, k8s_status: dict[str, Any]) -> tuple[set[str], str]:
    """Build expanded query/pod tokens alongside raw lowercase context text for app matching."""
    pod_name = ""
    base_tokens = _meaningful_tokens(incident_query or "")
    if isinstance(k8s_status, dict):
        pod_name = str(k8s_status.get("pod") or k8s_status.get("pod_name") or "").strip()
        if pod_name:
            base_tokens.update(_meaningful_tokens(pod_name))
        exit_code = k8s_status.get("exit_code")
        if exit_code == 137 or str(exit_code) == "137":
            base_tokens.update({"137", "oomkilled"})
        status_val = str(k8s_status.get("status") or "").strip().lower()
        if status_val == "crashloopbackoff":
            base_tokens.add("crashloopbackoff")

    expanded = set(base_tokens)
    for tok in base_tokens:
        if tok in _SYMPTOM_EQUIVALENTS:
            expanded.update(_SYMPTOM_EQUIVALENTS[tok])
    context_text = f"{incident_query or ''} {pod_name}".strip().lower()
    return expanded, context_text


def _extract_diff_tokens(deploy: dict[str, Any]) -> set[str]:
    """Extract normalized technical tokens from diff_summary, commit_message, and changed_files."""
    raw_files = deploy.get("changed_files")
    if isinstance(raw_files, str):
        files_text = raw_files
    elif isinstance(raw_files, (list, tuple, set)):
        files_text = " ".join(str(item) for item in raw_files if item)
    else:
        files_text = ""

    diff_summary = str(deploy.get("diff_summary") or "").strip()
    commit_msg = str(deploy.get("commit_message") or "").strip()
    combined = f"{diff_summary} {commit_msg} {files_text}".strip()
    return _meaningful_tokens(combined)


def _extract_change_tokens(deploy: dict[str, Any]) -> set[str]:
    """Extract normalized technical tokens from diff, commit message, files, and app_name."""
    tokens = _extract_diff_tokens(deploy)
    app_name = str(deploy.get("app_name") or "").strip()
    if app_name:
        tokens.update(_meaningful_tokens(app_name))
    return tokens


def _compute_app_affinity(
    app_name: str, expanded_query: set[str], query_context_text: str
) -> tuple[bool, list[str]]:
    """Match deployment app_name against incident query or pod name using boundary-safe checks."""
    cleaned = app_name.strip().lower()
    if not cleaned or cleaned in _STOPWORDS:
        return False, []

    exact_match = False
    matches: list[str] = []
    if len(cleaned) >= 3 and re.search(
        rf"(?<![a-z0-9]){re.escape(cleaned)}(?![a-z0-9])", query_context_text
    ):
        exact_match = True
        matches.append(cleaned)

    app_tokens = _meaningful_tokens(cleaned)
    for tok in sorted(expanded_query & app_tokens):
        if tok not in matches:
            matches.append(tok)
    return exact_match, matches


def _score_deployment(
    deploy: dict[str, Any],
    target_ns: str,
    expanded_query: set[str],
    query_context_text: str,
    window_seconds: float,
    now: float,
) -> dict[str, Any] | None:
    """Compute causal correlation score and evidence for a single deployment event."""
    if not isinstance(deploy, dict):
        return None

    deploy_ns = str(deploy.get("namespace") or "").strip() or "default"
    if deploy_ns != target_ns:
        return None

    raw_deployed_at = deploy.get("deployed_at")
    if raw_deployed_at is None or (isinstance(raw_deployed_at, str) and not raw_deployed_at.strip()):
        return None
    try:
        deployed_ts = normalize_deployed_at(raw_deployed_at)
    except ValueError:
        return None

    raw_delta = now - deployed_ts
    if raw_delta < -_MAX_FUTURE_SKEW_SECONDS or raw_delta > window_seconds:
        return None
    delta_seconds = max(0.0, raw_delta)

    recency_score = max(0.0, 1.0 - (delta_seconds / window_seconds)) * _RECENCY_WEIGHT

    health_status = str(deploy.get("health_status") or "").strip()
    sync_status = str(deploy.get("sync_status") or "").strip()
    is_degraded = health_status.lower() == "degraded"
    is_unsynced = bool(sync_status) and sync_status.lower() != "synced"
    status_score = _STATUS_WEIGHT if (is_degraded or is_unsynced) else 0.0

    diff_tokens = _extract_diff_tokens(deploy)
    diff_matched = sorted(expanded_query & diff_tokens)
    diff_overlap_score = min(_OVERLAP_WEIGHT, len(diff_matched) * 0.15)

    app_name_raw = str(deploy.get("app_name") or "").strip()
    exact_app_match, app_matches = _compute_app_affinity(
        app_name_raw, expanded_query, query_context_text
    )

    # Reward app_name/pod affinity only when corroborated by abnormal status or diff/commit overlap
    # so healthy unrelated deploys do not false-trigger on service names in organic traffic alerts.
    app_bonus = 0.0
    if app_matches and (status_score > 0.0 or diff_overlap_score > 0.0):
        app_bonus = 0.15 if exact_app_match else 0.08

    total_score = round(
        min(1.0, max(0.0, recency_score + status_score + diff_overlap_score + app_bonus)), 4
    )
    is_related = (
        total_score >= CORRELATION_THRESHOLD
        and (status_score > 0.0 or diff_overlap_score > 0.0)
    )

    app_name = app_name_raw or "unknown"
    revision = str(deploy.get("revision") or "").strip() or "unknown"
    age_minutes = round(delta_seconds / 60.0, 1)
    evidence = [
        f"Recent deploy '{app_name}' (rev {revision}) in namespace '{deploy_ns}' {age_minutes}m ago "
        f"(recency=+{recency_score:.2f})"
    ]
    if status_score > 0.0:
        evidence.append(
            f"ArgoCD status abnormal: health={health_status or 'Unknown'}, "
            f"sync={sync_status or 'Unknown'} (+{status_score:.2f})"
        )
    if diff_matched:
        evidence.append(
            f"Technical diff/commit/file overlap [{', '.join(diff_matched[:5])}] (+{diff_overlap_score:.2f})"
        )
    if app_bonus > 0.0:
        evidence.append(
            f"Target service/pod affinity [{', '.join(app_matches[:3])}] (+{app_bonus:.2f})"
        )

    return {
        "deploy": deploy,
        "score": total_score,
        "exact_app_match": exact_app_match,
        "deployed_ts": deployed_ts,
        "is_related": is_related,
        "evidence": evidence,
    }


def correlate_changes_to_alert(
    incident_query: str,
    namespace: str,
    k8s_status: dict,
    deployments: list[dict],
    window_minutes: int = 30,
) -> dict[str, Any]:
    """
    Correlate incident symptoms and Kubernetes status with recent ArgoCD deployments.

    Returns suspected_change only when an in-namespace deployment within window_minutes
    meets the causal correlation threshold (>= 0.45) with corroborating health or diff evidence.
    """
    if window_minutes <= 0 or not deployments:
        return {
            "suspected_change": None,
            "correlation_score": 0.0,
            "causal_evidence": [],
            "is_change_related": False,
        }

    now = time.time()
    window_seconds = float(window_minutes) * 60.0
    target_ns = (namespace or "").strip() or "default"
    expanded_query, query_context_text = _extract_query_context(incident_query, k8s_status or {})

    candidates = [
        scored
        for deploy in deployments
        if (
            scored := _score_deployment(
                deploy,
                target_ns,
                expanded_query,
                query_context_text,
                window_seconds,
                now,
            )
        )
        is not None
    ]

    if not candidates:
        return {
            "suspected_change": None,
            "correlation_score": 0.0,
            "causal_evidence": [],
            "is_change_related": False,
        }

    best = max(
        candidates,
        key=lambda item: (
            item["is_related"],
            item["score"],
            item["exact_app_match"],
            item["deployed_ts"],
        ),
    )

    return {
        "suspected_change": dict(best["deploy"]) if best["is_related"] else None,
        "correlation_score": best["score"],
        "causal_evidence": best["evidence"],
        "is_change_related": best["is_related"],
    }
