"""
SRE RAG Agent — Stateful Human-in-the-Loop (HITL) Approval Gate (v4.1)
Manages durable remediation approval requests (`pending_approval` -> `executed` | `rejected`)
with PostgreSQL persistence, in-memory fallback, concurrency guards, and SSE broadcasting.
"""

import asyncio
from datetime import datetime, timezone
import json
from typing import Any, Optional
import uuid

from sqlalchemy import select
import structlog

from agent.tools import ALLOWED_MITIGATION_ACTIONS, execute_mitigation
import database
from events import broadcaster
from models import AgentApprovalRecord

logger = structlog.get_logger()

_PENDING_STATUS = "pending_approval"


class ApprovalNotFoundError(Exception):
    """Raised when an approval_id does not exist in Postgres or fallback memory."""


class ConflictError(Exception):
    """Raised when attempting an invalid state transition on a finalized approval."""


def _iso_or_none(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt is not None else None


def _safe_json_loads(raw: Optional[str]) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


class ApprovalGateManager:
    """
    Stateful HITL remediation gate backed by PostgreSQL (`agent_approvals`)
    with bounded in-memory fallback when the database is unreachable.
    """

    def __init__(self, max_memory_records: int = 500):
        self._memory_records: dict[str, dict[str, Any]] = {}
        self._unpersisted_ids: set[str] = set()
        self._max_memory_records = max_memory_records
        self._lock = asyncio.Lock()

    def clear_memory(self) -> None:
        """Clear in-memory approval cache (used for test isolation)."""
        self._memory_records.clear()
        self._unpersisted_ids.clear()

    def _store_memory(self, record: dict[str, Any]) -> None:
        aid = record["approval_id"]
        if aid not in self._memory_records and len(self._memory_records) >= self._max_memory_records:
            evict_key = next(
                (k for k, v in self._memory_records.items() if v.get("status") != _PENDING_STATUS),
                next(iter(self._memory_records)),
            )
            self._memory_records.pop(evict_key, None)
            self._unpersisted_ids.discard(evict_key)
        self._memory_records[aid] = dict(record)

    @staticmethod
    def _orm_to_dict(row: AgentApprovalRecord) -> dict[str, Any]:
        return {
            "approval_id": row.approval_id,
            "status": row.status,
            "action": row.action,
            "target": row.target,
            "recommended_command": row.recommended_command,
            "description": row.description,
            "namespace": row.namespace,
            "incident_query": row.incident_query,
            "root_cause": row.root_cause,
            "parameters": _safe_json_loads(row.parameters_json),
            "suspected_revision": row.suspected_revision,
            "previous_revision": row.previous_revision,
            "requested_by": row.requested_by,
            "approved_by": row.approved_by,
            "rejected_by": row.rejected_by,
            "decision_note": row.decision_note,
            "execution_result": _safe_json_loads(row.execution_result_json),
            "created_at": _iso_or_none(row.created_at),
            "decided_at": _iso_or_none(row.decided_at),
            "executed_at": _iso_or_none(row.executed_at),
        }

    async def _publish_update(self, record: dict[str, Any]) -> None:
        try:
            await broadcaster.publish("approval_update", dict(record))
        except Exception as exc:
            logger.debug("approval_sse_publish_skipped", error=str(exc))

    async def create_request(
        self,
        action: str,
        target: str,
        recommended_command: str = "",
        *,
        description: str = "",
        namespace: str = "sre-rag",
        incident_query: str = "",
        root_cause: str = "",
        parameters: Optional[dict[str, Any]] = None,
        suspected_revision: str = "",
        previous_revision: str = "",
        requested_by: str = "sre-agent",
        publish_sse: bool = True,
    ) -> dict[str, Any]:
        """Create and persist a new pending remediation approval request."""
        now_dt = datetime.now(timezone.utc)
        approval_id = f"apr-{uuid.uuid4().hex[:12]}"
        params_dict = dict(parameters or {})
        resolved_desc = description or ALLOWED_MITIGATION_ACTIONS.get(action, "")

        record: dict[str, Any] = {
            "approval_id": approval_id,
            "status": _PENDING_STATUS,
            "action": action,
            "target": target,
            "recommended_command": recommended_command,
            "description": resolved_desc,
            "namespace": namespace or "sre-rag",
            "incident_query": incident_query,
            "root_cause": root_cause,
            "parameters": params_dict,
            "suspected_revision": suspected_revision,
            "previous_revision": previous_revision,
            "requested_by": requested_by,
            "approved_by": None,
            "rejected_by": None,
            "decision_note": "",
            "execution_result": {},
            "created_at": now_dt.isoformat(),
            "decided_at": None,
            "executed_at": None,
        }
        self._store_memory(record)

        try:
            async with database.AsyncSessionFactory() as session:
                orm_record = AgentApprovalRecord(
                    approval_id=approval_id,
                    incident_query=incident_query,
                    namespace=record["namespace"],
                    action=action,
                    target=target,
                    recommended_command=recommended_command,
                    root_cause=root_cause,
                    description=resolved_desc,
                    parameters_json=json.dumps(params_dict, ensure_ascii=False),
                    suspected_revision=suspected_revision,
                    previous_revision=previous_revision,
                    status=_PENDING_STATUS,
                    requested_by=requested_by,
                    created_at=now_dt,
                )
                session.add(orm_record)
                await session.commit()
        except Exception as exc:
            self._unpersisted_ids.add(approval_id)
            logger.warning("approval_create_db_fallback", approval_id=approval_id, error=str(exc))

        if publish_sse:
            await self._publish_update(record)

        return dict(record)

    async def _apply_decision(
        self,
        *,
        is_approve: bool,
        action: str,
        target: str,
        parameters: dict[str, Any],
        approver: str,
        note: str,
    ) -> dict[str, Any]:
        now_dt = datetime.now(timezone.utc)
        if not is_approve:
            return {
                "status": "rejected",
                "approved_by": None,
                "rejected_by": approver,
                "decision_note": note,
                "execution_result": {},
                "decided_at": now_dt,
                "executed_at": None,
            }

        exec_res = await execute_mitigation(action, target, parameters=parameters)
        exec_ok = exec_res.get("status") == "executed"
        return {
            "status": "executed" if exec_ok else "failed",
            "approved_by": approver,
            "rejected_by": None,
            "decision_note": note,
            "execution_result": exec_res,
            "decided_at": now_dt,
            "executed_at": now_dt if exec_ok else None,
        }

    async def _transition(
        self,
        approval_id: str,
        *,
        is_approve: bool,
        approver: str,
        note: str,
    ) -> dict[str, Any]:
        approver_clean = (approver or "").strip()
        if not approver_clean:
            raise ValueError("approver must not be empty")

        async with self._lock:
            db_handled = False
            updated_record: Optional[dict[str, Any]] = None

            try:
                async with database.AsyncSessionFactory() as session:
                    stmt = (
                        select(AgentApprovalRecord)
                        .where(AgentApprovalRecord.approval_id == approval_id)
                        .with_for_update()
                    )
                    res = await session.execute(stmt)
                    orm_row = res.scalar_one_or_none()
                    if orm_row is not None:
                        db_handled = True
                        if orm_row.status != _PENDING_STATUS:
                            raise ConflictError(
                                f"Approval '{approval_id}' is already '{orm_row.status}'."
                            )

                        outcome = await self._apply_decision(
                            is_approve=is_approve,
                            action=orm_row.action,
                            target=orm_row.target,
                            parameters=_safe_json_loads(orm_row.parameters_json),
                            approver=approver_clean,
                            note=note,
                        )
                        orm_row.status = outcome["status"]
                        orm_row.approved_by = outcome["approved_by"]
                        orm_row.rejected_by = outcome["rejected_by"]
                        orm_row.decision_note = outcome["decision_note"]
                        orm_row.execution_result_json = json.dumps(
                            outcome["execution_result"], ensure_ascii=False
                        )
                        orm_row.decided_at = outcome["decided_at"]
                        orm_row.executed_at = outcome["executed_at"]
                        await session.commit()
                        updated_record = self._orm_to_dict(orm_row)
                        self._unpersisted_ids.discard(approval_id)
            except (ConflictError, ApprovalNotFoundError, ValueError):
                raise
            except Exception as exc:
                logger.warning(
                    "approval_transition_db_fallback",
                    approval_id=approval_id,
                    error=str(exc),
                )

            if not db_handled:
                mem = self._memory_records.get(approval_id)
                if mem is None:
                    raise ApprovalNotFoundError(f"Approval '{approval_id}' not found.")
                if mem.get("status") != _PENDING_STATUS:
                    raise ConflictError(
                        f"Approval '{approval_id}' is already '{mem.get('status')}'."
                    )

                outcome = await self._apply_decision(
                    is_approve=is_approve,
                    action=mem["action"],
                    target=mem["target"],
                    parameters=dict(mem.get("parameters") or {}),
                    approver=approver_clean,
                    note=note,
                )
                updated_record = {
                    **mem,
                    "status": outcome["status"],
                    "approved_by": outcome["approved_by"],
                    "rejected_by": outcome["rejected_by"],
                    "decision_note": outcome["decision_note"],
                    "execution_result": outcome["execution_result"],
                    "decided_at": _iso_or_none(outcome["decided_at"]),
                    "executed_at": _iso_or_none(outcome["executed_at"]),
                }

            assert updated_record is not None
            self._store_memory(updated_record)
            await self._publish_update(updated_record)
            return dict(updated_record)

    async def approve(self, approval_id: str, approver: str, note: str = "") -> dict[str, Any]:
        """Approve a pending remediation request and execute the whitelisted mitigation."""
        return await self._transition(
            approval_id, is_approve=True, approver=approver, note=note
        )

    async def reject(self, approval_id: str, approver: str, reason: str = "") -> dict[str, Any]:
        """Reject a pending remediation request without executing cluster actions."""
        return await self._transition(
            approval_id, is_approve=False, approver=approver, note=reason
        )

    async def list_remediations(
        self, status: Optional[str] = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        """List remediation approval requests (newest first), optionally filtered by status."""
        status_filter = status.strip() if status and status.strip() else None

        try:
            async with database.AsyncSessionFactory() as session:
                stmt = select(AgentApprovalRecord)
                if status_filter:
                    stmt = stmt.where(AgentApprovalRecord.status == status_filter)
                stmt = stmt.order_by(
                    AgentApprovalRecord.created_at.desc(),
                    AgentApprovalRecord.id.desc(),
                ).limit(limit)
                res = await session.execute(stmt)
                rows = res.scalars().all()
                db_items = [self._orm_to_dict(row) for row in rows]
                db_ids = {item["approval_id"] for item in db_items}
                offline_items = [
                    dict(item)
                    for item in reversed(list(self._memory_records.values()))
                    if item["approval_id"] in self._unpersisted_ids
                    and item["approval_id"] not in db_ids
                    and (status_filter is None or item.get("status") == status_filter)
                ]
                return (offline_items + db_items)[:limit]
        except Exception as exc:
            logger.warning("approval_list_db_fallback", error=str(exc))

        items = [
            dict(item)
            for item in reversed(list(self._memory_records.values()))
            if status_filter is None or item.get("status") == status_filter
        ]
        return items[:limit]

    async def list_pending(self) -> list[dict[str, Any]]:
        """Return all currently pending remediation approval requests."""
        return await self.list_remediations(status=_PENDING_STATUS)


approval_gate = ApprovalGateManager()
