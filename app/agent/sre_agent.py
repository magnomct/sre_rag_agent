"""
SRE RAG Agent — Autonomous SRE Agent Module (v4.1)
Implements the reactive OODA Loop (Observe, Orient, Decide, Act) with ArgoCD change
correlation, stratified runbook/post-mortem retrieval, and live SSE streaming.
"""

import asyncio
import re
import time
from typing import Any, Dict, List, Optional

import structlog

from agent.approval import approval_gate
from agent.correlator import correlate_changes_to_alert
from agent.llm_provider import LLMReasoningProvider
from agent.tools import (
    ALLOWED_MITIGATION_ACTIONS,
    execute_mitigation,
    get_k8s_events,
    get_recent_deployments,
    query_prometheus,
    search_knowledge,
)
from config import settings
from events import broadcaster

logger = structlog.get_logger()

_SAFE_K8S_ARGOCD_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")
_INVALID_REVISION_SENTINELS = frozenset({"", "none", "null"})


def _sanitize_identifier(value: Any, fallback: str) -> str:
    """Validate K8s/ArgoCD identifiers against shell metacharacters, falling back safely."""
    cleaned = str(value or "").strip()
    if cleaned and _SAFE_K8S_ARGOCD_ID_RE.fullmatch(cleaned):
        return cleaned
    return fallback


_ORGANIC_REMEDIATION_RULES = (
    (
        ("oom",),
        "Organic memory pressure / Linux OOM Killer (Exit code 137) with no correlated deployment change.",
        "scale_replicas",
        "deployment/sre-rag-api",
        "kubectl scale deployment/sre-rag-api -n {ns} --replicas=4",
        0.88,
    ),
    (
        ("redis", "cache"),
        "Redis cache pressure or connection pool saturation with no correlated deployment change.",
        "clear_redis_cache",
        "redis/sre-rag-cache",
        "redis-cli -h redis FLUSHDB  # relieve cache eviction pressure",
        0.87,
    ),
    (
        ("pvc", "disk", "storage", "enospc"),
        "Persistent volume storage pressure with no correlated deployment change.",
        "increase_pvc_storage",
        "pvc/postgres-data",
        "kubectl patch pvc/postgres-data -n {ns} -p '{{\"spec\":{{\"resources\":{{\"requests\":{{\"storage\":\"20Gi\"}}}}}}}}'",
        0.85,
    ),
    (
        ("tls", "cert", "x509"),
        "TLS certificate expiration or invalid secret with no correlated deployment change.",
        "rotate_tls_secret",
        "secret/sre-rag-tls",
        "kubectl rollout restart deployment/sre-rag-api -n {ns}  # after rotating secret/sre-rag-tls",
        0.85,
    ),
    (
        ("latency", "p99", "traffic", "spike", "cpu", "load"),
        "Organic traffic surge or compute saturation causing P99 latency degradation (no correlated ArgoCD deployment).",
        "scale_replicas",
        "deployment/sre-rag-api",
        "kubectl scale deployment/sre-rag-api -n {ns} --replicas=4",
        0.86,
    ),
)


def _select_remediation_plan(
    incident_query: str,
    target_namespace: str,
    k8s_status: Dict[str, Any],
    suspected_change: Optional[Dict[str, Any]],
    correlation: Dict[str, Any],
) -> Dict[str, Any]:
    """Select root cause, whitelisted mitigation action, target, and command from causal evidence."""
    safe_ns = _sanitize_identifier(target_namespace, "sre-rag")
    if suspected_change:
        safe_app = _sanitize_identifier(suspected_change.get("app_name"), "sre-rag-api")
        safe_rev = _sanitize_identifier(suspected_change.get("revision"), "unknown")
        raw_prev = str(suspected_change.get("previous_revision") or "").strip()
        if raw_prev.lower() in _INVALID_REVISION_SENTINELS or raw_prev == safe_rev:
            safe_prev = ""
        else:
            safe_prev = _sanitize_identifier(raw_prev, "")

        diff_note = str(suspected_change.get("diff_summary") or "").strip()
        diff_clause = f": {diff_note}" if diff_note else ""
        root_cause = (
            f"Recent ArgoCD deployment '{safe_app}' (revision {safe_rev}) in namespace "
            f"'{safe_ns}' correlates with incident symptoms "
            f"(score={correlation['correlation_score']:.2f}){diff_clause}."
        )
        if safe_prev:
            recommended_command = f"argocd app rollback {safe_app} {safe_prev}"
        else:
            recommended_command = (
                f"kubectl rollout undo deployment/{safe_app} -n {safe_ns} "
                f"# ArgoCD revision {safe_rev} has no valid previous_revision"
            )
        return {
            "root_cause": root_cause,
            "selected_action": "rollout_undo",
            "target_resource": f"argocd/{safe_app}",
            "recommended_command": recommended_command,
            "confidence_score": round(
                min(0.99, max(0.75, 0.55 + correlation["correlation_score"] * 0.45)), 2
            ),
        }

    q = (incident_query or "").lower()
    exit_code = k8s_status.get("exit_code") if isinstance(k8s_status, dict) else None

    for keywords, root_cause, action, target, cmd_tpl, confidence in _ORGANIC_REMEDIATION_RULES:
        if (keywords == ("oom",) and exit_code == 137) or any(term in q for term in keywords):
            return {
                "root_cause": root_cause,
                "selected_action": action,
                "target_resource": target,
                "recommended_command": cmd_tpl.format(ns=safe_ns),
                "confidence_score": confidence,
            }

    return {
        "root_cause": "Runtime pod instability with no recent ArgoCD deployment correlation; rolling restart recommended.",
        "selected_action": "restart_deployment",
        "target_resource": "deployment/sre-rag-api",
        "recommended_command": f"kubectl rollout restart deployment/sre-rag-api -n {safe_ns}",
        "confidence_score": 0.82,
    }


class SREAgent:
    """
    Autonomous SRE Incident Investigator and Remediator.
    Executes iterative OODA loops, calls sandboxed tools, and streams reasoning steps.
    """

    def __init__(self, max_steps: int = 5):
        self.max_steps = max_steps

    async def _emit_stream(self, phase: str, thought: str, tool: Optional[str] = None, data: Optional[Dict[str, Any]] = None):
        """Emit real-time reasoning event to connected War Room clients via SSE."""
        payload = {
            "phase": phase,
            "thought": thought,
            "tool": tool,
            "data": data or {},
            "timestamp": time.time(),
        }
        try:
            await broadcaster.publish("agent_stream", payload)
        except Exception as e:
            logger.debug("sse_stream_emit_skipped", error=str(e))

    async def run_ooda_investigation(
        self, incident_query: str, auto_mitigate: bool = False, namespace: str = "sre-rag"
    ) -> Dict[str, Any]:
        """
        Execute full OODA incident response cycle:
        1. OBSERVE: Fetch live metrics, cluster event telemetry, and recent ArgoCD deployments.
        2. ORIENT: Retrieve runbooks/postmortems and correlate symptoms with ArgoCD deploys.
        3. DECIDE: Hypothesize causal root cause and select change-aware remediation action.
        4. ACT: Execute or formulate the targeted mitigation command.
        """
        start_time = time.monotonic()
        target_namespace = _sanitize_identifier(namespace, "sre-rag")
        timeline: List[Dict[str, Any]] = []

        # =====================================================================
        # 1. OBSERVE
        # =====================================================================
        thought_observe = (
            f"Analyzing incident symptoms: '{incident_query}' in namespace '{target_namespace}'. "
            "Inspecting Prometheus Golden Signals, Kubernetes pod status, and recent ArgoCD deployments."
        )
        await self._emit_stream("OBSERVE", thought_observe, tool="query_prometheus")

        prom_metrics = await query_prometheus("sum(rate(sre_rag_http_requests_total[5m]))")
        k8s_status = await get_k8s_events(namespace=target_namespace, pod_name="api-deployment-7f89d")
        deployments_resp = await get_recent_deployments(
            namespace=target_namespace,
            window_minutes=settings.argocd_correlation_window_minutes,
        )
        recent_deployments = deployments_resp.get("deployments", [])

        obs_data = {
            "prometheus": prom_metrics,
            "kubernetes": k8s_status,
            "deployments": recent_deployments,
        }
        timeline.append({"step": "OBSERVE", "thought": thought_observe, "data": obs_data})

        await asyncio.sleep(0.3)  # Smooth streaming pacing

        # =====================================================================
        # 2. ORIENT
        # =====================================================================
        thought_orient = (
            f"Correlating pod exit code {k8s_status.get('exit_code')} and {len(recent_deployments)} recent "
            f"ArgoCD deployment(s) in '{target_namespace}' against SRE runbooks & historical post-mortems."
        )
        await self._emit_stream("ORIENT", thought_orient, tool="search_knowledge")

        knowledge = await search_knowledge(incident_query)
        runbooks_list = knowledge.get("runbooks", [])
        postmortems_list = knowledge.get("postmortems", [])
        top_runbook = runbooks_list[0] if runbooks_list else None
        what_worked_last_time = next(
            (
                pm.get("what_worked_last_time")
                for pm in postmortems_list
                if pm.get("what_worked_last_time")
            ),
            "No historical post-mortem mitigation recorded.",
        )

        correlation = correlate_changes_to_alert(
            incident_query=incident_query,
            namespace=target_namespace,
            k8s_status=k8s_status,
            deployments=recent_deployments,
            window_minutes=settings.argocd_correlation_window_minutes,
        )
        suspected_change = (
            correlation["suspected_change"] if correlation.get("is_change_related") else None
        )

        orient_data = {
            "retrieved_runbooks": runbooks_list,
            "retrieved_postmortems": postmortems_list,
            "what_worked_last_time": what_worked_last_time,
            "change_correlation": correlation,
            "suspected_change": suspected_change,
        }
        timeline.append({"step": "ORIENT", "thought": thought_orient, "data": orient_data})

        await asyncio.sleep(0.3)

        # =====================================================================
        # 3. DECIDE
        # =====================================================================
        plan = _select_remediation_plan(
            incident_query=incident_query,
            target_namespace=target_namespace,
            k8s_status=k8s_status,
            suspected_change=suspected_change,
            correlation=correlation,
        )
        reasoning_source = "deterministic"
        guardrail_triggered = False

        if settings.llm_provider != "deterministic":
            provider = LLMReasoningProvider()
            llm_decision = await provider.synthesize_decision(
                {
                    "incident_query": incident_query,
                    "k8s_status": k8s_status,
                    "suspected_change": suspected_change,
                    "knowledge": knowledge,
                }
            )
            reasoning_source = llm_decision["reasoning_source"]
            guardrail_triggered = llm_decision["guardrail_triggered"]
            if llm_decision["reasoning_source"] not in ("deterministic", "deterministic_fallback"):
                plan = {
                    "root_cause": llm_decision["root_cause"],
                    "selected_action": llm_decision["selected_action"],
                    "target_resource": llm_decision["target_resource"],
                    "recommended_command": plan["recommended_command"],
                    "confidence_score": llm_decision["confidence_score"],
                }

        root_cause = plan["root_cause"]
        selected_action = plan["selected_action"]
        target_resource = plan["target_resource"]
        recommended_command = plan["recommended_command"]
        if selected_action not in ALLOWED_MITIGATION_ACTIONS:
            selected_action = "restart_deployment"
            guardrail_triggered = True

        thought_decide = (
            f"Root cause formulated: '{root_cause}'. Selected mitigation action: "
            f"'{selected_action}' on target '{target_resource}'."
        )
        await self._emit_stream("DECIDE", thought_decide, tool="policy_evaluator")

        decide_data = {
            "root_cause": root_cause,
            "selected_action": selected_action,
            "target": target_resource,
            "recommended_command": recommended_command,
            "suspected_change": suspected_change,
            "correlation_score": correlation["correlation_score"],
            "confidence_score": plan["confidence_score"],
        }
        timeline.append({"step": "DECIDE", "thought": thought_decide, "data": decide_data})

        await asyncio.sleep(0.3)

        # =====================================================================
        # 4. ACT
        # =====================================================================
        hitl_enforced = bool(settings.require_human_approval or settings.is_production)
        params: Dict[str, Any] = {
            "namespace": target_namespace,
            "recommended_command": recommended_command,
        }
        if suspected_change:
            params["revision"] = suspected_change.get("revision")
            if suspected_change.get("previous_revision"):
                params["previous_revision"] = suspected_change.get("previous_revision")

        if auto_mitigate and not hitl_enforced:
            thought_act = f"Executing automated remediation: '{selected_action}' on '{target_resource}'."
            await self._emit_stream("ACT", thought_act, tool="execute_mitigation")
            act_result = await execute_mitigation(selected_action, target_resource, parameters=params)
            act_result["recommended_command"] = recommended_command
            report_status = "mitigated"
        else:
            approval_req = await approval_gate.create_request(
                action=selected_action,
                target=target_resource,
                recommended_command=recommended_command,
                description=ALLOWED_MITIGATION_ACTIONS.get(selected_action, ""),
                namespace=target_namespace,
                incident_query=incident_query,
                root_cause=root_cause,
                parameters=params,
                suspected_revision=str((suspected_change or {}).get("revision") or ""),
                previous_revision=str((suspected_change or {}).get("previous_revision") or ""),
                requested_by="sre-agent",
            )
            if auto_mitigate:
                thought_act = (
                    f"HITL approval policy intercepted auto_mitigate for '{selected_action}' on "
                    f"'{target_resource}' (approval_id={approval_req['approval_id']}). Awaiting human approval."
                )
                report_status = "pending_approval"
            else:
                thought_act = (
                    f"Mitigation plan queued for operator approval: '{recommended_command}' "
                    f"({selected_action} on '{target_resource}', approval_id={approval_req['approval_id']})."
                )
                report_status = "recommendation_ready"

            await self._emit_stream("ACT", thought_act, tool="approval_gate", data=approval_req)
            act_result = {
                "status": "pending_approval",
                "approval_id": approval_req["approval_id"],
                "recommended_command": recommended_command,
                "action": selected_action,
                "target": target_resource,
                "description": ALLOWED_MITIGATION_ACTIONS.get(selected_action, ""),
                "policy_enforced": hitl_enforced,
            }

        timeline.append({"step": "ACT", "thought": thought_act, "data": act_result})

        elapsed = round(time.monotonic() - start_time, 3)
        final_report = {
            "incident": incident_query,
            "namespace": target_namespace,
            "status": report_status,
            "root_cause": root_cause,
            "remediation": act_result,
            "best_runbook": top_runbook.get("title") if top_runbook else "General Runbook",
            "what_worked_last_time": what_worked_last_time,
            "suspected_change": suspected_change,
            "correlation_score": correlation["correlation_score"],
            "causal_evidence": correlation["causal_evidence"],
            "reasoning_source": reasoning_source,
            "guardrail_triggered": guardrail_triggered,
            "duration_seconds": elapsed,
            "timeline": timeline,
        }

        logger.info("sre_agent_ooda_completed", incident=incident_query[:60], duration_s=elapsed)
        return final_report


# Global singleton agent
sre_agent = SREAgent()
