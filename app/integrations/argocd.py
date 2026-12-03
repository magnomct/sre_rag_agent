"""
SRE RAG Agent — ArgoCD Deployment Change Store & Webhook / API / Lab Ingestor (v4.1)
Captures ArgoCD sync/deployment events with constant-time HMAC-SHA256 verification,
optional live ArgoCD API polling, lab deploy simulation, PostgreSQL persistence,
bounded in-memory ring-buffer fallback, and SSE event broadcasting.
"""

from collections import deque
from datetime import datetime, timezone
import hashlib
import hmac
import json
import math
import re
import time
from typing import Any, Optional

import httpx
from pydantic import BaseModel, Field, ValidationInfo, field_validator
from sqlalchemy import select
import structlog

from config import settings
import database
from events import broadcaster
from models import DeploymentChangeRecord

logger = structlog.get_logger()

_OPTIONAL_STR_DEFAULTS = {
    "project": "default",
    "namespace": "default",
    "author": "argocd",
    "sync_status": "Synced",
    "health_status": "Healthy",
}

_SIMULATED_DEPLOY_PRESETS: dict[str, dict[str, Any]] = {
    "oom": {
        "app_name": "sre-rag-api",
        "project": "default",
        "namespace": "sre-rag",
        "revision": "a1b2c3d-oom",
        "previous_revision": "9d8e7f6-stable",
        "author": "ci-cd-bot@sre-lab.local",
        "commit_message": "chore(helm): tune API container memory limit to 128Mi",
        "image_tag": "sre-rag-api:4.1.0-rc1",
        "sync_status": "Synced",
        "health_status": "Degraded",
        "changed_files": ["helm/sre-rag/values.yaml"],
        "diff_summary": "resources.limits.memory reduced from 512Mi to 128Mi (OOMKilled exit_code=137)",
    },
    "redis": {
        "app_name": "sre-rag-api",
        "project": "default",
        "namespace": "sre-rag",
        "revision": "b7c8d9e-redis",
        "previous_revision": "9d8e7f6-stable",
        "author": "ci-cd-bot@sre-lab.local",
        "commit_message": "perf(redis): tighten connection pool maxclients cap",
        "image_tag": "sre-rag-api:4.1.0-rc2",
        "sync_status": "Synced",
        "health_status": "Degraded",
        "changed_files": ["helm/sre-rag/values-prod.yaml"],
        "diff_summary": "REDIS_MAX_CONNECTIONS lowered from 100 to 10; pool exhaustion risk",
    },
    "config": {
        "app_name": "sre-rag-api",
        "project": "default",
        "namespace": "sre-rag",
        "revision": "c4d5e6f-cfg",
        "previous_revision": "9d8e7f6-stable",
        "author": "ci-cd-bot@sre-lab.local",
        "commit_message": "refactor(config): rename DATABASE_URL secret mount key",
        "image_tag": "sre-rag-api:4.1.0-rc3",
        "sync_status": "Synced",
        "health_status": "Degraded",
        "changed_files": ["helm/sre-rag/templates/deployment.yaml"],
        "diff_summary": "Changed DATABASE_URL secretKeyRef mount name causing CrashLoopBackOff",
    },
    "cpu": {
        "app_name": "sre-rag-api",
        "project": "default",
        "namespace": "sre-rag",
        "revision": "d1e2f3a-cpu",
        "previous_revision": "9d8e7f6-stable",
        "author": "ci-cd-bot@sre-lab.local",
        "commit_message": "chore(resources): lower API cpu limit to 100m",
        "image_tag": "sre-rag-api:4.1.0-rc4",
        "sync_status": "Synced",
        "health_status": "Degraded",
        "changed_files": ["helm/sre-rag/values.yaml"],
        "diff_summary": "resources.limits.cpu throttled from 1000m to 100m causing P99 latency spike",
    },
}


def normalize_deployed_at(value: Any) -> float:
    """Convert missing, numeric, datetime, or ISO-8601 timestamp inputs to Unix epoch float."""
    if value is None:
        return time.time()
    if isinstance(value, bool):
        raise ValueError("deployed_at cannot be a boolean")
    if isinstance(value, (int, float)):
        ts = float(value)
        if not math.isfinite(ts):
            raise ValueError("deployed_at must be a finite number")
        return ts
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        return float(dt.timestamp())
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return time.time()
        if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", raw):
            ts = float(raw)
            if not math.isfinite(ts):
                raise ValueError("deployed_at must be a finite number")
            return ts
        iso = f"{raw[:-1]}+00:00" if raw.endswith(("Z", "z")) else raw
        try:
            dt = datetime.fromisoformat(iso)
        except ValueError as exc:
            raise ValueError(f"Invalid deployed_at timestamp: {value!r}") from exc
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return float(dt.timestamp())
    raise ValueError(f"Unsupported deployed_at type: {type(value).__name__}")


def _coerce_changed_files(value: Any) -> list[str]:
    """Normalize changed_files input into a list of non-empty path strings."""
    if value is None:
        return []
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return []
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return [part.strip() for part in raw.split(",") if part.strip()]
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
        return [str(parsed).strip()] if str(parsed).strip() else []
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    raise ValueError("changed_files must be a list of strings")


class _ArgoCDBaseEvent(BaseModel):
    """Shared validation fields for ArgoCD deployment events and webhook payloads."""

    app_name: str = Field(..., min_length=1)
    project: str = Field(default="default")
    namespace: str = Field(default="default")
    revision: str = Field(..., min_length=1)
    previous_revision: str = Field(default="")
    author: str = Field(default="argocd")
    commit_message: str = Field(default="")
    image_tag: str = Field(default="")
    sync_status: str = Field(default="Synced")
    health_status: str = Field(default="Healthy")
    changed_files: list[str] = Field(default_factory=list)
    diff_summary: str = Field(default="")

    @field_validator("app_name", "revision", mode="after")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be empty")
        return stripped

    @field_validator(
        "project",
        "namespace",
        "previous_revision",
        "author",
        "commit_message",
        "image_tag",
        "sync_status",
        "health_status",
        "diff_summary",
        mode="before",
    )
    @classmethod
    def _default_none_optional_str(cls, value: Any, info: ValidationInfo) -> Any:
        if value is None:
            return _OPTIONAL_STR_DEFAULTS.get(info.field_name or "", "")
        return value

    @field_validator("changed_files", mode="before")
    @classmethod
    def _coerce_files(cls, value: Any) -> list[str]:
        return _coerce_changed_files(value)


class ArgoCDWebhookPayload(_ArgoCDBaseEvent):
    """Inbound ArgoCD webhook payload strictly requiring app_name and revision."""

    deployed_at: Optional[float] = Field(default=None)

    @field_validator("deployed_at", mode="before")
    @classmethod
    def _coerce_optional_timestamp(cls, value: Any) -> Optional[float]:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return normalize_deployed_at(value)


class ArgoCDDeploymentEvent(_ArgoCDBaseEvent):
    """Canonical ArgoCD deployment event with normalized Unix epoch deployed_at float."""

    deployed_at: float = Field(default_factory=time.time)

    @field_validator("deployed_at", mode="before")
    @classmethod
    def _coerce_timestamp(cls, value: Any) -> float:
        return normalize_deployed_at(value)

    def to_record_dict(self) -> dict[str, Any]:
        """Serialize event into plain dictionary consumed by correlator and API responses."""
        return {
            "app_name": self.app_name,
            "project": self.project,
            "namespace": self.namespace,
            "revision": self.revision,
            "previous_revision": self.previous_revision,
            "author": self.author,
            "commit_message": self.commit_message,
            "image_tag": self.image_tag,
            "sync_status": self.sync_status,
            "health_status": self.health_status,
            "changed_files": list(self.changed_files),
            "diff_summary": self.diff_summary,
            "deployed_at": float(self.deployed_at),
        }


class ArgoCDSimulateDeployRequest(BaseModel):
    """Optional request overrides for lab deploy simulation endpoint."""

    scenario: Optional[str] = Field(default=None)
    app_name: Optional[str] = Field(default=None)
    project: Optional[str] = Field(default=None)
    namespace: Optional[str] = Field(default=None)
    revision: Optional[str] = Field(default=None)
    previous_revision: Optional[str] = Field(default=None)
    author: Optional[str] = Field(default=None)
    commit_message: Optional[str] = Field(default=None)
    image_tag: Optional[str] = Field(default=None)
    sync_status: Optional[str] = Field(default=None)
    health_status: Optional[str] = Field(default=None)
    changed_files: Optional[list[str]] = Field(default=None)
    diff_summary: Optional[str] = Field(default=None)
    deployed_at: Optional[float] = Field(default=None)

    @field_validator("app_name", "revision", mode="after")
    @classmethod
    def _strip_optional_non_empty(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be empty")
        return stripped

    @field_validator("changed_files", mode="before")
    @classmethod
    def _coerce_optional_files(cls, value: Any) -> Optional[list[str]]:
        if value is None:
            return None
        return _coerce_changed_files(value)

    @field_validator("deployed_at", mode="before")
    @classmethod
    def _coerce_optional_timestamp(cls, value: Any) -> Optional[float]:
        if value is None:
            return None
        return normalize_deployed_at(value)


class ArgoCDChangeStore:
    """
    Stores and queries ArgoCD deployment events using PostgreSQL as primary store
    with a bounded collections.deque(maxlen=200) fallback when offline.
    """

    def __init__(self, max_memory_events: int = 200):
        self._memory_events: deque[dict[str, Any]] = deque(maxlen=max_memory_events)

    def clear_memory(self) -> None:
        """Clear in-memory ring-buffer events (used for test isolation)."""
        self._memory_events.clear()

    def verify_hmac_signature(
        self, raw_body: bytes, signature_header: Optional[str]
    ) -> bool:
        """
        Verify X-ArgoCD-Signature ('sha256=<hex>') using constant-time hmac.compare_digest.
        Returns True automatically when argocd_webhook_secret is unconfigured.
        """
        secret = settings.argocd_webhook_secret or ""
        if not secret.strip():
            return True
        if not signature_header:
            return False

        header = signature_header.strip()
        if not header.lower().startswith("sha256="):
            return False

        provided_hex = header.split("=", 1)[1].strip().lower()
        body_bytes = raw_body if isinstance(raw_body, bytes) else str(raw_body).encode("utf-8")
        expected_hex = hmac.new(
            secret.encode("utf-8"),
            body_bytes,
            hashlib.sha256,
        ).hexdigest()
        expected_bytes = f"sha256={expected_hex}".encode("ascii")
        provided_bytes = f"sha256={provided_hex}".encode("utf-8", errors="replace")
        return hmac.compare_digest(expected_bytes, provided_bytes)

    @staticmethod
    def _normalize_event(
        event: ArgoCDDeploymentEvent | ArgoCDWebhookPayload | dict[str, Any],
    ) -> ArgoCDDeploymentEvent:
        if isinstance(event, ArgoCDDeploymentEvent):
            return event
        if isinstance(event, ArgoCDWebhookPayload):
            data = event.model_dump()
            if data.get("deployed_at") is None:
                data["deployed_at"] = time.time()
            return ArgoCDDeploymentEvent(**data)
        return ArgoCDDeploymentEvent(**event)

    @staticmethod
    def _orm_to_dict(record: DeploymentChangeRecord) -> dict[str, Any]:
        return {
            "id": record.id,
            "app_name": record.app_name,
            "project": record.project,
            "namespace": record.namespace,
            "revision": record.revision,
            "previous_revision": record.previous_revision,
            "author": record.author,
            "commit_message": record.commit_message,
            "image_tag": record.image_tag,
            "sync_status": record.sync_status,
            "health_status": record.health_status,
            "changed_files": _coerce_changed_files(record.changed_files),
            "diff_summary": record.diff_summary,
            "deployed_at": float(record.deployed_at),
        }

    @staticmethod
    def _argocd_app_to_dict(item: dict[str, Any]) -> dict[str, Any]:
        """Convert either an ArgoCD /api/v1/applications resource or flat event dict."""
        if "metadata" not in item and "status" not in item:
            return ArgoCDDeploymentEvent(**item).to_record_dict()

        metadata = item.get("metadata") or {}
        spec = item.get("spec") or {}
        status = item.get("status") or {}
        sync = status.get("sync") or {}
        health = status.get("health") or {}
        history = status.get("history") or []
        op_state = status.get("operationState") or {}
        images = (status.get("summary") or {}).get("images") or []

        revision = sync.get("revision") or (history[-1].get("revision") if history else "") or "unknown"
        previous_revision = history[-2].get("revision", "") if len(history) >= 2 else ""
        deployed_raw = op_state.get("finishedAt") or (
            history[-1].get("deployedAt") if history else None
        )
        initiated_by = (op_state.get("operation") or {}).get("initiatedBy") or {}

        return ArgoCDDeploymentEvent(
            app_name=metadata.get("name") or item.get("app_name") or "unknown",
            project=spec.get("project") or "default",
            namespace=(spec.get("destination") or {}).get("namespace")
            or metadata.get("namespace")
            or "default",
            revision=revision,
            previous_revision=previous_revision,
            author=initiated_by.get("username") or "argocd",
            image_tag=str(images[0]) if images else "",
            sync_status=sync.get("status") or "Unknown",
            health_status=health.get("status") or "Unknown",
            deployed_at=normalize_deployed_at(deployed_raw),
        ).to_record_dict()

    async def record_event(
        self,
        event: ArgoCDDeploymentEvent | ArgoCDWebhookPayload | dict[str, Any],
        *,
        publish_sse: bool = True,
    ) -> dict[str, Any]:
        """Persist an ArgoCD deployment event to PostgreSQL with bounded memory fallback."""
        normalized = self._normalize_event(event)
        record_dict = normalized.to_record_dict()
        self._memory_events.append(record_dict)

        try:
            async with database.AsyncSessionFactory() as session:
                orm_record = DeploymentChangeRecord(
                    app_name=normalized.app_name,
                    project=normalized.project,
                    namespace=normalized.namespace,
                    revision=normalized.revision,
                    previous_revision=normalized.previous_revision,
                    author=normalized.author,
                    commit_message=normalized.commit_message,
                    image_tag=normalized.image_tag,
                    sync_status=normalized.sync_status,
                    health_status=normalized.health_status,
                    changed_files=json.dumps(normalized.changed_files),
                    diff_summary=normalized.diff_summary,
                    deployed_at=float(normalized.deployed_at),
                )
                session.add(orm_record)
                await session.commit()
                await session.refresh(orm_record)
                record_dict["id"] = orm_record.id
        except Exception as exc:
            logger.warning("argocd_record_event_db_fallback", error=str(exc))

        if publish_sse:
            try:
                await broadcaster.publish("argocd_deploy", dict(record_dict))
            except Exception as exc:
                logger.debug("argocd_sse_publish_skipped", error=str(exc))

        return dict(record_dict)

    async def list_recent(
        self,
        namespace: Optional[str] = None,
        app_name: Optional[str] = None,
        window_minutes: int = 30,
    ) -> list[dict[str, Any]]:
        """List recent deployment events within window_minutes, newest first."""
        if window_minutes <= 0:
            return []

        cutoff = time.time() - (window_minutes * 60)
        ns_filter = namespace.strip() if namespace and namespace.strip() else None
        app_filter = app_name.strip() if app_name and app_name.strip() else None

        try:
            async with database.AsyncSessionFactory() as session:
                stmt = select(DeploymentChangeRecord).where(
                    DeploymentChangeRecord.deployed_at >= cutoff
                )
                if ns_filter:
                    stmt = stmt.where(DeploymentChangeRecord.namespace == ns_filter)
                if app_filter:
                    stmt = stmt.where(DeploymentChangeRecord.app_name == app_filter)
                stmt = stmt.order_by(
                    DeploymentChangeRecord.deployed_at.desc(),
                    DeploymentChangeRecord.id.desc(),
                ).limit(200)
                result = await session.execute(stmt)
                rows = result.scalars().all()
                if rows:
                    return [self._orm_to_dict(row) for row in rows]
        except Exception as exc:
            logger.warning("argocd_list_recent_db_fallback", error=str(exc))

        filtered = [
            dict(item)
            for item in reversed(self._memory_events)
            if float(item["deployed_at"]) >= cutoff
            and (ns_filter is None or item.get("namespace") == ns_filter)
            and (app_filter is None or item.get("app_name") == app_filter)
        ]
        filtered.sort(key=lambda item: float(item["deployed_at"]), reverse=True)
        return filtered

    async def fetch_live_applications(self) -> list[dict[str, Any]]:
        """Poll ArgoCD /api/v1/applications when ARGOCD_SERVER_URL is configured."""
        server_url = (settings.argocd_server_url or "").strip()
        if not server_url:
            return []

        url = f"{server_url.rstrip('/')}/api/v1/applications"
        headers: dict[str, str] = {}
        token = (settings.argocd_api_token or "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url, headers=headers)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            logger.warning("argocd_fetch_live_applications_failed", error=str(exc))
            return []

        raw_items = payload.get("items", []) if isinstance(payload, dict) else payload
        if not isinstance(raw_items, list):
            return []

        apps: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            try:
                apps.append(self._argocd_app_to_dict(item))
            except Exception as exc:
                logger.debug("argocd_skip_malformed_app", error=str(exc))
        return apps

    @staticmethod
    def build_simulated_deploy(
        overrides: Optional[ArgoCDSimulateDeployRequest | dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Build a realistic bad-deploy event payload for War Room labs."""
        override_dict: dict[str, Any] = {}
        if isinstance(overrides, ArgoCDSimulateDeployRequest):
            override_dict = overrides.model_dump(exclude_none=True)
        elif isinstance(overrides, dict):
            override_dict = {k: v for k, v in overrides.items() if v is not None}

        scenario_key = str(override_dict.pop("scenario", None) or "oom").strip().lower()
        preset = dict(_SIMULATED_DEPLOY_PRESETS.get(scenario_key, _SIMULATED_DEPLOY_PRESETS["oom"]))
        preset.update(override_dict)
        if "deployed_at" not in preset or preset["deployed_at"] is None:
            preset["deployed_at"] = time.time()
        return preset


argocd_store = ArgoCDChangeStore()
