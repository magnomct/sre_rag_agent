"""
SRE RAG Agent — Alert-to-Change Correlation Engine (v4.1)
Correlates incident telemetry against recent ArgoCD deployment events using
temporal recency decay, ArgoCD health/sync status, and technical SRE token overlap.
"""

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


def _extract_expanded_query_tokens(incident_query: str, k8s_status: dict[str, Any]) -> set[str]:
    """Build normalized technical query tokens augmented with Kubernetes crash signals."""
    base_tokens = _meaningful_tokens(incident_query or "")
    if isinstance(k8s_status, dict):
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
    return expanded


def _extract_change_tokens(deploy: dict[str, Any]) -> set[str]:
    """Extract normalized technical tokens from deployment diff summary and changed files."""
    raw_files = deploy.get("changed_files")
    if isinstance(raw_files, str):
        files_text = raw_files
    elif isinstance(raw_files, (list, tuple, set)):
        files_text = " ".join(str(item) for item in raw_files if item)
    else:
        files_text = ""

    diff_summary = str(deploy.get("diff_summary") or "").strip()
    commit_msg = str(deploy.get("commit_message") or "").strip() if not diff_summary else ""
    combined = f"{diff_summary} {commit_msg} {files_text}".strip()
    return _meaningful_tokens(combined)


def _score_deployment(
    deploy: dict[str, Any],
    target_ns: str,
    expanded_query: set[str],
    window_seconds: float,
    now: float,
) -> dict[str, Any] | None:
    """Compute causal correlation score and evidence for a single deployment event."""
    if not isinstance(deploy, dict):
        return None

    deploy_ns = str(deploy.get("namespace") or "default").strip()
    if target_ns and deploy_ns != target_ns:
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

    change_tokens = _extract_change_tokens(deploy)
    matched_tokens = sorted(expanded_query & change_tokens)
    overlap_score = min(_OVERLAP_WEIGHT, len(matched_tokens) * 0.15)

    total_score = round(min(1.0, max(0.0, recency_score + status_score + overlap_score)), 4)
    # A 0s-old healthy, synced deploy with zero symptom/diff overlap must not trigger a rollback.
    is_related = total_score >= CORRELATION_THRESHOLD and (status_score > 0.0 or overlap_score > 0.0)

    app_name = deploy.get("app_name") or "unknown"
    revision = deploy.get("revision") or "unknown"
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
    if matched_tokens:
        evidence.append(
            f"Technical diff/file overlap [{', '.join(matched_tokens[:5])}] (+{overlap_score:.2f})"
        )

    return {
        "deploy": deploy,
        "score": total_score,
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
    target_ns = (namespace or "").strip()
    expanded_query = _extract_expanded_query_tokens(incident_query, k8s_status or {})

    candidates = [
        scored
        for deploy in deployments
        if (scored := _score_deployment(deploy, target_ns, expanded_query, window_seconds, now)) is not None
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
        key=lambda item: (item["is_related"], item["score"], item["deployed_ts"]),
    )

    return {
        "suspected_change": dict(best["deploy"]) if best["is_related"] else None,
        "correlation_score": best["score"],
        "causal_evidence": best["evidence"],
        "is_change_related": best["is_related"],
    }
