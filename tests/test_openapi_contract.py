import pytest
from starlette.testclient import TestClient

from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_limiter():
    storage = getattr(app.state.limiter, "_storage", None)
    if storage is not None and hasattr(storage, "reset"):
        storage.reset()


def test_openapi_schema_exposes_all_v5_enterprise_routes():
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert schema["openapi"].startswith("3.")
    assert schema["info"]["version"] == "5.0.1"

    paths = schema["paths"]
    for required_path in (
        "/healthz",
        "/ready",
        "/api/v1/slo/error-budget",
        "/api/v1/argocd/deployments",
        "/api/v1/agent/remediations",
        "/api/v1/webhooks/argocd",
        "/api/v1/webhooks/alertmanager",
        "/api/v1/postmortems/generate",
    ):
        assert required_path in paths


def test_core_endpoints_contract_fuzz_never_returns_http_500():
    """Verify core GET and mutation endpoints validate malformed inputs without 500s."""
    for path in (
        "/healthz",
        "/api/v1/slo/error-budget",
        "/api/v1/argocd/deployments?window_minutes=15",
        "/api/v1/agent/remediations?status=pending_approval",
    ):
        res = client.get(path)
        assert res.status_code < 500, f"{path} returned {res.status_code}"

    # Malformed mutation payloads must yield 4xx validation/auth errors, never 500
    fuzz_cases = [
        ("/api/v1/webhooks/alertmanager", {"alerts": "not-a-list"}),
        ("/api/v1/postmortems/generate", {"title": "", "root_cause": "", "action_taken": ""}),
        ("/api/v1/agent/remediations/nonexistent-id/approve", {"approver": "sre"}),
        ("/api/v1/argocd/simulate-deploy", {"deployed_at": ["invalid-type"]}),
    ]
    for path, bad_payload in fuzz_cases:
        res = client.post(path, json=bad_payload)
        assert 400 <= res.status_code < 500, f"{path} returned {res.status_code}"

    try:
        import schemathesis  # type: ignore
        st_schema = schemathesis.openapi.from_dict(app.openapi())
        assert "/api/v1/webhooks/alertmanager" in st_schema
    except ImportError:
        pass
