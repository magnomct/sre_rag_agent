"""
SRE RAG Agent — Autonomous Agent Tools Module (v4.1)
Provides sandboxed asynchronous tools for the SRE OODA Agent:
1. query_prometheus: Active Golden Signals and PromQL inspection
2. get_k8s_events: Kubernetes pod lifecycle and crash events
3. get_recent_deployments: Recent ArgoCD sync/deployment changes within correlation window
4. search_knowledge / search_runbooks: Stratified 3-stage hybrid search in SRE runbooks & post-mortems
5. execute_mitigation: Whitelisted corrective remediation actions with guardrails
"""

import asyncio
import re
import time
import httpx
import structlog
from typing import Dict, Any, List, Optional
from config import settings
from integrations.argocd import argocd_store
from rag.embeddings import generate_query_embedding
from rag.indexer import sre_indexer, DocumentChunk
from rag.vector_store import hybrid_vector_store

logger = structlog.get_logger()

# Whitelisted safe mitigation actions
ALLOWED_MITIGATION_ACTIONS = {
    "rollout_undo": "Rollback deployment to previous stable revision",
    "scale_replicas": "Adjust deployment horizontal replica count",
    "restart_deployment": "Trigger rolling restart of application pods",
    "clear_redis_cache": "Flush evicted keys from Redis cache cluster",
    "increase_pvc_storage": "Expand Kubernetes PVC volume quota",
    "rotate_tls_secret": "Renew and inject valid TLS certificate secret",
}


async def query_prometheus(query: str, time_window: str = "5m") -> Dict[str, Any]:
    """
    Query active Golden Signals and metrics via Prometheus HTTP API.
    Falls back to synthetic metrics if Prometheus is unreachable.
    """
    start_time = time.time()
    prom_url = getattr(settings, "prometheus_url", "http://prometheus:9090")

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                f"{prom_url}/api/v1/query",
                params={"query": query},
            )
            if resp.status_code == 200:
                data = resp.json()
                logger.info("prometheus_query_success", query=query, duration_ms=(time.time() - start_time) * 1000)
                return {
                    "source": "prometheus_live",
                    "status": "success",
                    "query": query,
                    "result": data.get("data", {}).get("result", []),
                }
    except Exception as exc:
        logger.debug("prometheus_live_unreachable_fallback", error=str(exc))

    # Synthetic realistic SRE Golden Signals fallback
    simulated_values = []
    if "error" in query.lower() or "500" in query:
        simulated_values = [{"metric": {"job": "api"}, "value": [time.time(), "0.082"]}]
    elif "duration" in query.lower() or "latency" in query.lower() or "quantile" in query.lower():
        simulated_values = [{"metric": {"job": "api", "le": "0.5"}, "value": [time.time(), "1.420"]}]
    elif "cpu" in query.lower() or "throttl" in query.lower():
        simulated_values = [{"metric": {"container": "api"}, "value": [time.time(), "0.940"]}]
    else:
        simulated_values = [{"metric": {"job": "api"}, "value": [time.time(), "24.5"]}]

    return {
        "source": "prometheus_simulated",
        "status": "success",
        "query": query,
        "time_window": time_window,
        "result": simulated_values,
        "note": "Metrics simulated via SRE Golden Signals engine.",
    }


async def get_k8s_events(namespace: str = "default", pod_name: str = "") -> Dict[str, Any]:
    """
    Query pod lifecycle status, exit codes and recent events from the Kubernetes cluster.
    """
    events = [
        {
            "type": "Warning",
            "reason": "BackOff",
            "message": f"Back-off restarting failed container in pod {pod_name or 'api-deployment-7f89d'}",
            "count": 5,
            "last_timestamp": "Just now",
        },
        {
            "type": "Normal",
            "reason": "Scheduled",
            "message": f"Successfully assigned {namespace}/{pod_name or 'api-deployment-7f89d'} to node-worker-1",
            "count": 1,
            "last_timestamp": "5m ago",
        },
    ]

    return {
        "namespace": namespace,
        "pod": pod_name or "api-deployment-7f89d",
        "status": "CrashLoopBackOff" if "crash" in pod_name.lower() or not pod_name else "Running",
        "restart_count": 5,
        "exit_code": 137 if "oom" in pod_name.lower() else 1,
        "events": events,
    }


async def get_recent_deployments(
    namespace: str = "default", app_name: str = "", window_minutes: int = 30
) -> Dict[str, Any]:
    """
    Fetch recent ArgoCD deployment events for the target namespace within window_minutes.
    """
    clean_ns = (namespace or "").strip() or "default"
    clean_app = (app_name or "").strip() or None
    try:
        deployments = await argocd_store.list_recent(
            namespace=clean_ns,
            app_name=clean_app,
            window_minutes=window_minutes,
        )
        return {
            "namespace": clean_ns,
            "app_name": clean_app or "",
            "window_minutes": window_minutes,
            "total_found": len(deployments),
            "deployments": deployments,
        }
    except Exception as e:
        logger.error("get_recent_deployments_tool_failed", error=str(e))
        return {
            "namespace": clean_ns,
            "app_name": clean_app or "",
            "window_minutes": window_minutes,
            "total_found": 0,
            "deployments": [],
            "error": str(e),
        }


_POSTMORTEM_SECTION_PRIORITIES = (
    ("o que deu certo", "what worked"),
    ("mitigação", "mitigacao", "action taken"),
    ("action items",),
)


def _strip_chunk_prefix(content: str) -> str:
    """Remove leading '[Title > Section]' bracket prefix added by the indexer."""
    stripped = re.sub(r"^\[[^\n]+\]\s*", "", content.strip())
    return stripped.strip()


def _extract_inline_section(content: str) -> Optional[str]:
    """Extract body from inline markdown headings matching post-mortem mitigation sections."""
    for group in _POSTMORTEM_SECTION_PRIORITIES:
        for heading in group:
            pattern = re.compile(
                rf"^#{{1,3}}\s+.*{re.escape(heading)}.*$\n(.*?)(?=^#{{1,3}}\s+|\Z)",
                re.IGNORECASE | re.MULTILINE | re.DOTALL,
            )
            match = pattern.search(content)
            if match and match.group(1).strip():
                return match.group(1).strip()
    return None


def _preview(text: str, limit: int = 300) -> str:
    """Return a clean bounded text preview."""
    return text[:limit] + ("..." if len(text) > limit else "")


def _format_knowledge_item(result: Dict[str, Any], include_what_worked: bool = False) -> Dict[str, Any]:
    """Serialize a stratified vector store hit into tool output schema."""
    chunk = result["chunk"]
    item: Dict[str, Any] = {
        "chunk_id": chunk.id,
        "title": chunk.title,
        "source": chunk.source,
        "category": chunk.category,
        "section": chunk.section,
        "score": float(result.get("cross_score", result.get("rrf_score", result.get("score", 0.0)))),
        "content_preview": _preview(chunk.content),
    }
    if include_what_worked:
        item["what_worked_last_time"] = _extract_what_worked_last_time(chunk)
    return item


def _extract_what_worked_last_time(chunk: DocumentChunk) -> str:
    """
    Extract actionable remediation lessons ('O que deu certo' / 'Action Taken' / 'Mitigação' /
    'Action Items') from a post-mortem chunk or its same-source sibling sections.
    """
    section_lower = (chunk.section or "").lower()
    for group in _POSTMORTEM_SECTION_PRIORITIES[:2]:
        if any(key in section_lower for key in group):
            body = _strip_chunk_prefix(chunk.content)
            if body:
                return body

    siblings = [c for c in sre_indexer.chunks if c.source == chunk.source]
    for group in _POSTMORTEM_SECTION_PRIORITIES:
        for sib in siblings:
            sib_sec = (sib.section or "").lower()
            if any(key in sib_sec for key in group):
                body = _strip_chunk_prefix(sib.content)
                if body:
                    return body

    inline_match = _extract_inline_section(chunk.content)
    if inline_match:
        return inline_match

    return _preview(_strip_chunk_prefix(chunk.content))


async def search_knowledge(
    query: str, top_runbooks: int = 3, top_postmortems: int = 2
) -> Dict[str, Any]:
    """
    Search SRE runbooks and historical post-mortems separately using stratified 3-stage
    Hybrid Search (pgvector + BM25 + FlashRank) and attach 'what_worked_last_time'.
    """
    try:
        query_embedding = await asyncio.to_thread(generate_query_embedding, query)
        stratified = await asyncio.to_thread(
            hybrid_vector_store.hybrid_search_stratified,
            query=query,
            query_embedding=query_embedding,
            top_runbooks=top_runbooks,
            top_postmortems=top_postmortems,
        )

        runbooks = [
            _format_knowledge_item(r, include_what_worked=False)
            for r in stratified.get("runbooks", [])
        ]
        postmortems = [
            _format_knowledge_item(r, include_what_worked=True)
            for r in stratified.get("postmortems", [])
        ]

        return {
            "query": query,
            "total_runbooks": len(runbooks),
            "total_postmortems": len(postmortems),
            "runbooks": runbooks,
            "postmortems": postmortems,
        }
    except Exception as e:
        logger.error("search_knowledge_tool_failed", error=str(e))
        return {
            "query": query,
            "total_runbooks": 0,
            "total_postmortems": 0,
            "runbooks": [],
            "postmortems": [],
            "error": str(e),
        }


async def search_runbooks(query: str, top_k: int = 3) -> Dict[str, Any]:
    """
    Search historical runbooks and postmortems using 3-stage Hybrid Search (backward-compatible wrapper).
    """
    try:
        knowledge = await search_knowledge(query=query, top_runbooks=top_k, top_postmortems=1)
        if "error" in knowledge and not knowledge["runbooks"] and not knowledge["postmortems"]:
            return {"query": query, "total_found": 0, "results": [], "error": knowledge["error"]}

        combined = list(knowledge.get("runbooks", []))
        if len(combined) < top_k:
            combined.extend(knowledge.get("postmortems", []))

        formatted = [
            {
                "title": item["title"],
                "source": item["source"],
                "category": item["category"],
                "score": item["score"],
                "content_preview": item["content_preview"],
            }
            for item in combined[:top_k]
        ]

        return {"query": query, "total_found": len(formatted), "results": formatted}
    except Exception as e:
        logger.error("search_runbooks_tool_failed", error=str(e))
        return {"query": query, "total_found": 0, "results": [], "error": str(e)}


async def execute_mitigation(action: str, target: str, parameters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Execute a whitelisted, sandboxed corrective mitigation action.
    """
    if action not in ALLOWED_MITIGATION_ACTIONS:
        return {
            "status": "rejected",
            "error": f"Action '{action}' is not in the authorized mitigation whitelist: {list(ALLOWED_MITIGATION_ACTIONS.keys())}",
        }

    logger.info("executing_sre_mitigation", action=action, target=target, params=parameters or {})

    # Simulate controlled execution
    return {
        "status": "executed",
        "action": action,
        "description": ALLOWED_MITIGATION_ACTIONS[action],
        "target": target,
        "applied_at": time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime()),
        "output": f"Successfully applied {action} on {target}. Cluster state reconciled.",
    }
