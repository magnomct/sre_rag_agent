"""
SRE RAG Agent — Alertmanager Closed-Loop Webhook Handler (v5.0)
Ingests Prometheus Alertmanager webhook deliveries, deduplicates firing alerts by
fingerprint (Redis SET NX EX with bounded in-memory monotonic TTL fallback),
and triggers HITL-gated OODA + ArgoCD investigations automatically.
"""

import hashlib
import hmac
import threading
import time
from typing import Any, Dict, List, Optional

import structlog
from pydantic import BaseModel, ConfigDict, Field

from agent.sre_agent import sre_agent
from config import settings
from events import broadcaster

logger = structlog.get_logger()

try:
    import redis.asyncio as aioredis
    _HAS_REDIS_ASYNC = True
except Exception:
    aioredis = None
    _HAS_REDIS_ASYNC = False


class AlertItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: str = Field(default="firing")
    fingerprint: Optional[str] = Field(default=None)
    labels: Dict[str, str] = Field(default_factory=dict)
    annotations: Dict[str, str] = Field(default_factory=dict)


class AlertmanagerWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: str = Field(default="firing")
    alerts: List[AlertItem] = Field(default_factory=list)


class AlertmanagerWebhookHandler:
    """Deduplicated Alertmanager webhook processor with strict HITL enforcement."""

    def __init__(self, max_memory_entries: int = 1000):
        self._max_memory_entries = max_memory_entries
        self._dedup_cache: Dict[str, float] = {}
        self._lock = threading.Lock()
        self._redis_client: Optional[Any] = None

    def clear_dedup_cache(self) -> None:
        with self._lock:
            self._dedup_cache.clear()

    def verify_bearer_token(self, authorization_header: Optional[str]) -> bool:
        expected = (settings.alertmanager_webhook_token or "").strip()
        if not expected:
            return True
        if not authorization_header:
            return False
        parts = authorization_header.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return False
        token = parts[1].strip()
        return hmac.compare_digest(token.encode("utf-8"), expected.encode("utf-8"))

    def _get_redis_client(self) -> Optional[Any]:
        if self._redis_client is not None:
            return self._redis_client
        if not _HAS_REDIS_ASYNC or not settings.redis_url:
            return None
        try:
            self._redis_client = aioredis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
            )
        except Exception:
            self._redis_client = None
        return self._redis_client

    async def _acquire_dedup_slot(self, fingerprint: str) -> bool:
        ttl = max(1, int(settings.alert_dedup_ttl_seconds))
        now = time.monotonic()

        with self._lock:
            expired = [fp for fp, exp in self._dedup_cache.items() if exp <= now]
            for fp in expired:
                del self._dedup_cache[fp]
            if fingerprint in self._dedup_cache:
                return False
            if len(self._dedup_cache) >= self._max_memory_entries:
                oldest_fp = next(iter(self._dedup_cache))
                del self._dedup_cache[oldest_fp]
            self._dedup_cache[fingerprint] = now + ttl

        client = self._get_redis_client()
        if client is not None:
            try:
                acquired = await client.set(
                    f"sre:alert:dedup:{fingerprint}", "1", nx=True, ex=ttl
                )
                return bool(acquired)
            except Exception as exc:
                logger.debug("alertmanager_redis_dedup_fallback", error=str(exc))
        return True

    async def _release_dedup_slot(self, fingerprint: str) -> None:
        with self._lock:
            self._dedup_cache.pop(fingerprint, None)
        client = self._get_redis_client()
        if client is not None:
            try:
                await client.delete(f"sre:alert:dedup:{fingerprint}")
            except Exception:
                pass

    @staticmethod
    def _compute_fingerprint(item: AlertItem) -> str:
        if item.fingerprint and item.fingerprint.strip():
            return item.fingerprint.strip()
        raw = "|".join([
            item.labels.get("alertname", "unknown"),
            item.labels.get("namespace", "default"),
            item.labels.get("pod", ""),
            item.labels.get("severity", ""),
        ])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    async def process_webhook(self, payload_dict: Dict[str, Any]) -> Dict[str, Any]:
        payload = AlertmanagerWebhookPayload.model_validate(payload_dict)

        triggered = 0
        deduplicated = 0
        resolved = 0
        investigations: List[Dict[str, Any]] = []

        for item in payload.alerts:
            status = (item.status or payload.status or "firing").lower().strip()
            fp = self._compute_fingerprint(item)

            if status == "resolved":
                await self._release_dedup_slot(fp)
                resolved += 1
                continue

            if status != "firing":
                continue

            if not await self._acquire_dedup_slot(fp):
                deduplicated += 1
                continue

            alertname = item.labels.get("alertname", "SREAlert")
            namespace = item.labels.get("namespace", "sre-rag") or "sre-rag"
            pod = item.labels.get("pod", "")
            severity = item.labels.get("severity", "warning")
            summary = item.annotations.get("summary") or item.annotations.get("description") or alertname
            target_desc = f"{namespace}/{pod}" if pod else namespace
            query = f"[{severity}] {alertname} in {target_desc}: {summary}"

            # Mandatory HITL enforcement: auto_mitigate=False is forced on webhook triggers
            report = await sre_agent.run_ooda_investigation(
                query, auto_mitigate=False, namespace=namespace
            )
            remediation = report.get("remediation") or {}
            hitl_status = remediation.get("status") or report.get("status") or "pending_approval"

            entry = {
                "fingerprint": fp,
                "alertname": alertname,
                "namespace": namespace,
                "pod": pod,
                "severity": severity,
                "status": hitl_status,
                "ooda_status": report.get("status"),
                "root_cause": report.get("root_cause"),
                "suspected_change": report.get("suspected_change"),
                "remediation": remediation,
            }
            investigations.append(entry)
            triggered += 1

            try:
                await broadcaster.publish("alert_triage_ready", entry)
            except Exception as exc:
                logger.debug("alert_triage_sse_skipped", error=str(exc))

        return {
            "status": "accepted",
            "triggered": triggered,
            "deduplicated": deduplicated,
            "resolved": resolved,
            "investigations": investigations,
        }


alertmanager_handler = AlertmanagerWebhookHandler()
