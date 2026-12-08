import time

import pytest
from starlette.testclient import TestClient

from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_rate_limiter_storage():
    """Clear slowapi in-memory counters between E2E tests."""
    storage = getattr(app.state.limiter, "_storage", None)
    if storage is not None and hasattr(storage, "reset"):
        storage.reset()


def test_dashboard_exposes_v41_hitl_and_argocd_containers():
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    html = resp.text
    assert "agent-live-panel" in html
    assert "agent-argocd-changes" in html
    assert "agent-approval-box" in html
    assert "v=4.1.0" in html


def test_v41_esm_modules_expose_sse_api_and_terminal_hooks():
    sse_js = client.get("/static/js/modules/sse.js")
    assert sse_js.status_code == 200
    for ev_name in ("agent_stream", "argocd_deploy", "approval_update"):
        assert ev_name in sse_js.text

    api_js = client.get("/static/js/modules/api.js")
    assert api_js.status_code == 200
    for fn_name in (
        "approveRemediation",
        "rejectRemediation",
        "generatePostmortem",
        "getRecentArgoDeployments",
    ):
        assert fn_name in api_js.text

    agent_js = client.get("/static/js/modules/agent.js")
    assert agent_js.status_code == 200
    assert "escapeHtml" in agent_js.text
    assert "agent-approval-box" in agent_js.text
    assert "normalizeWhatWorked" in agent_js.text
    assert "approved_by" in agent_js.text

    terminal_js = client.get("/static/js/modules/terminal.js")
    assert terminal_js.status_code == 200
    assert "ArrowUp" in terminal_js.text
    assert "localStorage" in terminal_js.text


def test_full_v41_argocd_diagnose_approve_and_postmortem_flow():
    sim = client.post(
        "/api/v1/argocd/simulate-deploy",
        json={
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "rev-v41-bad",
            "previous_revision": "rev-v40-good",
            "diff_summary": "updated redis maxclients env to 10 causing ERR max number of clients reached",
            "health_status": "Degraded",
            "deployed_at": time.time(),
        },
    )
    assert sim.status_code in (200, 201)

    diag = client.post(
        "/api/v1/agent/diagnose",
        json={
            "query": "Redis ERR max number of clients reached on sre-rag-api",
            "auto_mitigate": False,
            "namespace": "sre-rag",
        },
    )
    assert diag.status_code == 200
    body = diag.json()
    assert body["suspected_change"]["revision"] == "rev-v41-bad"
    approval_id = body["remediation"]["approval_id"]
    assert approval_id

    approved = client.post(
        f"/api/v1/agent/remediations/{approval_id}/approve",
        json={"approver": "sre-oncall", "note": "Verified rollback in War Room"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "executed"

    pm = client.post(
        "/api/v1/postmortems/generate",
        json={
            "title": "Postmortem Redis Maxclients v41",
            "scenario_id": "v41-redis-e2e",
            "severity": "SEV-1",
            "namespace": "sre-rag",
            "mttr_seconds": 12.5,
            "summary": "Redis ERR max number of clients reached after rev-v41-bad rollout",
            "root_cause": "ArgoCD revision rev-v41-bad lowered maxclients to 10",
            "action_taken": body["remediation"]["recommended_command"],
            "what_worked": "Rollback to rev-v40-good via ArgoCD restored Redis connections",
            "write_to_disk": False,
        },
    )
    assert pm.status_code == 201
    pm_body = pm.json()
    assert "ArgoCD" in pm_body["markdown"]
    assert pm_body["reindexed_chunks"] >= 1
