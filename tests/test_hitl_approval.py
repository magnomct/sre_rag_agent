"""
Unit and Integration Tests for Stateful HITL Approval Gate,
OODA Auto-Mitigate Safeguard, and Post-Mortem Continuous RAG Learning Loop (v4.1 Task 4).
"""

import asyncio
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.testclient import TestClient

from agent.approval import (
    ApprovalNotFoundError,
    ConflictError,
    approval_gate,
)
from agent.tools import search_knowledge
from config import settings
import database
from events import broadcaster
from main import app
from models import AgentApprovalRecord
from rag.embeddings import generate_query_embedding
from rag.indexer import sre_indexer
from rag.postmortem_generator import generate_and_index_postmortem
from rag.vector_store import hybrid_vector_store

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate_hitl_and_rag_state():
    """Keep approval gate memory and indexer corpus isolated across tests."""
    sre_indexer.build_index()
    original_chunks = list(sre_indexer.chunks)
    original_indexed = sre_indexer._is_indexed
    approval_gate.clear_memory()
    if hasattr(app.state, "limiter") and hasattr(app.state.limiter, "_storage"):
        try:
            app.state.limiter._storage.reset()
        except Exception:
            pass
    yield
    approval_gate.clear_memory()
    sre_indexer.chunks = original_chunks
    sre_indexer._is_indexed = original_indexed
    hybrid_vector_store.refresh_bm25()
    if hasattr(app.state, "limiter") and hasattr(app.state.limiter, "_storage"):
        try:
            app.state.limiter._storage.reset()
        except Exception:
            pass


def test_agent_blocks_auto_mitigate_when_human_approval_required(monkeypatch):
    monkeypatch.setattr(settings, "require_human_approval", True)
    monkeypatch.setattr(settings, "environment", "development")
    approval_gate.clear_memory()

    called_mitigations = []

    async def _spy_execute(*args, **kwargs):
        called_mitigations.append((args, kwargs))
        return {
            "status": "executed",
            "action": args[0],
            "target": args[1],
            "description": "spy",
        }

    monkeypatch.setattr("agent.sre_agent.execute_mitigation", _spy_execute)

    resp = client.post(
        "/api/v1/agent/diagnose",
        json={"query": "OOMKilled exit code 137 in api deployment", "auto_mitigate": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "pending_approval"
    assert data["remediation"]["status"] == "pending_approval"
    approval_id = data["remediation"]["approval_id"]
    assert approval_id
    assert len(called_mitigations) == 0

    list_resp = client.get("/api/v1/agent/remediations?status=pending_approval")
    assert list_resp.status_code == 200
    listed = list_resp.json()
    assert listed["total"] >= 1
    assert any(item["approval_id"] == approval_id for item in listed["remediations"])

    app_resp = client.post(
        f"/api/v1/agent/remediations/{approval_id}/approve",
        json={"approver": "carlos.magno", "note": "Verified ArgoCD diff before rollback"},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "executed"
    assert app_resp.json()["approved_by"] == "carlos.magno"
    assert app_resp.json()["decision_note"] == "Verified ArgoCD diff before rollback"

    # Re-approving or rejecting an already executed approval must fail with 409 Conflict
    dup_resp = client.post(
        f"/api/v1/agent/remediations/{approval_id}/approve",
        json={"approver": "carlos.magno"},
    )
    assert dup_resp.status_code == 409

    rej_after_exec = client.post(
        f"/api/v1/agent/remediations/{approval_id}/reject",
        json={"approver": "carlos.magno", "reason": "Too late"},
    )
    assert rej_after_exec.status_code == 409


def test_production_enforces_hitl_even_when_require_human_approval_false(monkeypatch):
    monkeypatch.setattr(settings, "require_human_approval", False)
    monkeypatch.setattr(settings, "environment", "production")

    resp = client.post(
        "/api/v1/agent/diagnose",
        json={
            "query": "CrashLoopBackOff in production api",
            "auto_mitigate": True,
            "namespace": "prod",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["namespace"] == "prod"
    assert data["status"] == "pending_approval"
    assert data["remediation"]["status"] == "pending_approval"
    assert data["remediation"]["approval_id"]


def test_reject_lifecycle_and_error_responses(monkeypatch):
    monkeypatch.setattr(settings, "require_human_approval", True)

    diag_resp = client.post(
        "/api/v1/agent/diagnose",
        json={"query": "High P99 latency traffic spike", "auto_mitigate": False},
    )
    assert diag_resp.status_code == 200
    diag = diag_resp.json()
    assert diag["status"] == "recommendation_ready"
    assert diag["remediation"]["status"] == "pending_approval"
    approval_id = diag["remediation"]["approval_id"]

    # Blank approver must fail validation (422)
    blank_resp = client.post(
        f"/api/v1/agent/remediations/{approval_id}/approve",
        json={"approver": "   "},
    )
    assert blank_resp.status_code == 422

    # Unknown approval ID returns 404
    assert (
        client.post(
            "/api/v1/agent/remediations/apr-does-not-exist/approve",
            json={"approver": "oncall"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/agent/remediations/apr-does-not-exist/reject",
            json={"approver": "oncall", "reason": "N/A"},
        ).status_code
        == 404
    )

    # Reject pending remediation
    rej_resp = client.post(
        f"/api/v1/agent/remediations/{approval_id}/reject",
        json={"approver": "oncall.sre", "reason": "False positive alert during load test"},
    )
    assert rej_resp.status_code == 200
    rej_data = rej_resp.json()
    assert rej_data["status"] == "rejected"
    assert rej_data["rejected_by"] == "oncall.sre"
    assert rej_data["decision_note"] == "False positive alert during load test"

    # Subsequent approve/reject transitions fail with 409 Conflict
    assert (
        client.post(
            f"/api/v1/agent/remediations/{approval_id}/approve",
            json={"approver": "oncall.sre"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/agent/remediations/{approval_id}/reject",
            json={"approver": "oncall.sre", "reason": "Duplicate"},
        ).status_code
        == 409
    )


@pytest.mark.asyncio
async def test_approval_gate_concurrency_sse_and_db_schema(monkeypatch):
    class OfflineFactory:
        def __call__(self):
            raise ConnectionRefusedError("Postgres offline")

    monkeypatch.setattr(database, "AsyncSessionFactory", OfflineFactory())

    published_events = []

    async def _capture_publish(event_type, data):
        published_events.append((event_type, data))

    monkeypatch.setattr(broadcaster, "publish", _capture_publish)

    req = await approval_gate.create_request(
        action="rollout_undo",
        target="argocd/sre-rag-api",
        recommended_command="argocd app rollback sre-rag-api stable-100",
        namespace="sre-rag",
        incident_query="OOMKilled exit_code=137",
        root_cause="Bad memory limit",
    )
    aid = req["approval_id"]

    # Concurrent double-approve: exactly one succeeds and the second raises ConflictError
    outcomes = await asyncio.gather(
        approval_gate.approve(aid, approver="alice", note="first"),
        approval_gate.approve(aid, approver="bob", note="second"),
        return_exceptions=True,
    )
    successes = [o for o in outcomes if isinstance(o, dict)]
    conflicts = [o for o in outcomes if isinstance(o, ConflictError)]
    assert len(successes) == 1
    assert len(conflicts) == 1
    assert successes[0]["status"] == "executed"

    # Verify SSE approval_update emitted on creation and execution
    approval_events = [ev for ev in published_events if ev[0] == "approval_update"]
    assert len(approval_events) == 2
    assert approval_events[0][1]["status"] == "pending_approval"
    assert approval_events[1][1]["status"] == "executed"

    # Missing ID raises ApprovalNotFoundError
    with pytest.raises(ApprovalNotFoundError):
        await approval_gate.approve("apr-missing", approver="alice")

    # Verify ORM schema and migration chain
    cols = set(AgentApprovalRecord.__table__.columns.keys())
    assert {
        "approval_id",
        "status",
        "action",
        "target",
        "recommended_command",
        "approved_by",
        "rejected_by",
        "decision_note",
    }.issubset(cols)
    assert AgentApprovalRecord.__tablename__ == "agent_approvals"

    mig_path = Path(__file__).resolve().parent.parent / "app" / "migrations" / "versions" / "0004_v4_1_hitl_approvals.py"
    spec = importlib.util.spec_from_file_location("mig_0004", mig_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.revision == "0004_v4_1_hitl_approvals"
    assert mod.down_revision == "0003_v4_1_argocd_changes"


@pytest.mark.asyncio
async def test_approval_gate_persists_to_postgres_when_online(monkeypatch):
    saved_rows = {}

    class FakeResult:
        def __init__(self, row=None, rows=None):
            self._row = row
            self._rows = rows or []

        def scalar_one_or_none(self):
            return self._row

        def scalars(self):
            return self

        def all(self):
            return list(self._rows)

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        def add(self, obj):
            saved_rows[obj.approval_id] = obj

        async def execute(self, stmt):
            compiled = str(stmt.compile(compile_kwargs={"literal_binds": True}))
            for aid, row in saved_rows.items():
                if aid in compiled:
                    return FakeResult(row=row)
            if "pending_approval" in compiled:
                return FakeResult(rows=[r for r in saved_rows.values() if r.status == "pending_approval"])
            if "executed" in compiled:
                return FakeResult(rows=[r for r in saved_rows.values() if r.status == "executed"])
            return FakeResult(rows=list(saved_rows.values()))

        async def commit(self):
            return None

        async def refresh(self, obj):
            return None

    monkeypatch.setattr(database, "AsyncSessionFactory", lambda: FakeSession())

    created = await approval_gate.create_request(
        action="scale_replicas",
        target="deployment/sre-rag-api",
        recommended_command="kubectl scale deployment/sre-rag-api -n sre-rag --replicas=4",
    )
    aid = created["approval_id"]
    assert aid in saved_rows
    assert saved_rows[aid].status == "pending_approval"
    assert len(await approval_gate.list_pending()) == 1

    executed = await approval_gate.approve(aid, approver="db.operator", note="DB online test")
    assert executed["status"] == "executed"
    assert saved_rows[aid].status == "executed"
    assert saved_rows[aid].approved_by == "db.operator"
    assert await approval_gate.list_pending() == []
    assert len(await approval_gate.list_remediations(status="executed")) == 1


def test_postmortem_export_generates_markdown_and_updates_hybrid_index():
    resp = client.post(
        "/api/v1/postmortems/generate",
        json={
            "scenario_id": "oom-kill",
            "title": "OOMKill after ArgoCD memory limit change rev 999",
            "root_cause": "ArgoCD revision 999 lowered container memory limit to 128Mi",
            "action_taken": "argocd app rollback sre-rag-api stable-998",
            "mttr_seconds": 42.5,
            "write_to_disk": False,
        },
    )
    assert resp.status_code == 201
    payload = resp.json()
    assert "## O que deu certo" in payload["markdown"]
    assert payload["reindexed_chunks"] >= 1
    assert any("stable-998" in c.content for c in sre_indexer.chunks)

    # Verify newly indexed postmortem is searchable via HybridVectorStore & search_knowledge
    query = "ArgoCD memory limit change rev 999 stable-998"
    bm25_hits = hybrid_vector_store.search_bm25(query, top_k=5)
    assert any("stable-998" in h["chunk"].content for h in bm25_hits)

    knowledge = asyncio.run(search_knowledge(query, top_runbooks=1, top_postmortems=2))
    assert knowledge["postmortems"]
    assert any(
        "stable-998" in pm.get("what_worked_last_time", "")
        for pm in knowledge["postmortems"]
    )

    # Idempotent re-indexing should replace instead of duplicating chunks
    count_before = len(sre_indexer.chunks)
    resp2 = client.post(
        "/api/v1/postmortems/generate",
        json={
            "scenario_id": "oom-kill",
            "title": "OOMKill after ArgoCD memory limit change rev 999",
            "root_cause": "ArgoCD revision 999 lowered container memory limit to 128Mi",
            "action_taken": "argocd app rollback sre-rag-api stable-998",
            "mttr_seconds": 42.5,
            "write_to_disk": False,
        },
    )
    assert resp2.status_code == 201
    assert len(sre_indexer.chunks) == count_before


def test_postmortem_write_to_disk_and_path_traversal_guard(tmp_path, monkeypatch):
    fake_docs = tmp_path / "docs"
    (fake_docs / "postmortems").mkdir(parents=True)
    monkeypatch.setattr(sre_indexer, "docs_dir", fake_docs)

    # Explicit traversal in slug/filename must be rejected
    bad_resp = client.post(
        "/api/v1/postmortems/generate",
        json={
            "scenario_id": "oom-kill",
            "slug": "../../etc/passwd",
            "title": "Malicious path test",
            "root_cause": "Attempted path traversal",
            "action_taken": "blocked",
            "write_to_disk": True,
        },
    )
    assert bad_resp.status_code in (400, 422)

    with pytest.raises(ValueError):
        generate_and_index_postmortem(
            {
                "title": "Traversal test",
                "root_cause": "bad",
                "action_taken": "blocked",
                "filename": "../outside.md",
                "write_to_disk": True,
            }
        )

    # Dirty scenario_id is strictly sanitized inside docs/postmortems/
    safe_res = generate_and_index_postmortem(
        {
            "scenario_id": "../../etc/cron.d/pwn",
            "title": "Safe Disk Export Test",
            "root_cause": "Bad helm value",
            "action_taken": "argocd app rollback sre-rag-api rev-42",
            "write_to_disk": True,
        }
    )
    written_path = Path(safe_res["file_path"]).resolve()
    assert written_path.is_file()
    assert written_path.is_relative_to((fake_docs / "postmortems").resolve())
    assert ".." not in safe_res["filename"]


def test_hitl_and_postmortem_endpoints_enforce_rate_limits():
    # Postmortem generation limit is 20/minute
    pm_statuses = []
    for i in range(22):
        r = client.post(
            "/api/v1/postmortems/generate",
            json={
                "scenario_id": f"rate-test-{i}",
                "title": f"Rate Test Incident {i}",
                "root_cause": "Burst traffic",
                "action_taken": "scale replicas",
                "write_to_disk": False,
            },
        )
        pm_statuses.append(r.status_code)
    assert 429 in pm_statuses

    # Approval limit is 30/minute (across differing approval_id path params)
    app.state.limiter._storage.reset()
    approve_statuses = []
    for i in range(32):
        r = client.post(
            f"/api/v1/agent/remediations/apr-nonexistent-{i}/approve",
            json={"approver": "rate.tester"},
        )
        approve_statuses.append(r.status_code)
    assert 429 in approve_statuses

    # Reject limit is 30/minute (across differing approval_id path params)
    app.state.limiter._storage.reset()
    reject_statuses = []
    for i in range(32):
        r = client.post(
            f"/api/v1/agent/remediations/apr-nonexistent-{i}/reject",
            json={"approver": "rate.tester", "reason": "burst"},
        )
        reject_statuses.append(r.status_code)
    assert 429 in reject_statuses
