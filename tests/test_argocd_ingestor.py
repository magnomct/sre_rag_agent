"""
Unit and Integration Tests for ArgoCD Deployment Change Store,
HMAC Webhook Receiver, Live API Poller, and Lab Deploy Simulator (v4.1 Task 2).
"""

import hashlib
import hmac
import importlib.util
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from starlette.testclient import TestClient

from config import settings
from integrations.argocd import (
    ArgoCDDeploymentEvent,
    ArgoCDWebhookPayload,
    argocd_store,
)
from main import app
from models import DeploymentChangeRecord
import database

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_argocd_memory():
    argocd_store.clear_memory()
    yield
    argocd_store.clear_memory()


def _sign(secret: str, raw: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()


def test_argocd_webhook_rejects_invalid_hmac_and_malformed_payload(monkeypatch):
    monkeypatch.setattr(settings, "argocd_webhook_secret", "super-secret-key")
    payload = {"app_name": "sre-rag-api", "namespace": "sre-rag", "revision": "a1b2c3d"}

    bad_resp = client.post(
        "/api/v1/webhooks/argocd",
        json=payload,
        headers={"X-ArgoCD-Signature": "sha256=invalid"},
    )
    assert bad_resp.status_code == 401

    missing_sig_resp = client.post(
        "/api/v1/webhooks/argocd",
        json=payload,
    )
    assert missing_sig_resp.status_code == 401

    raw = json.dumps(payload).encode()
    valid_sig = _sign("super-secret-key", raw)

    # Invalid signature must return 401 BEFORE parsing JSON body
    bad_hmac_bad_json = client.post(
        "/api/v1/webhooks/argocd",
        content=b"{broken-json",
        headers={
            "Content-Type": "application/json",
            "X-ArgoCD-Signature": "sha256=deadbeef",
        },
    )
    assert bad_hmac_bad_json.status_code == 401

    bad_schema_raw = json.dumps({"namespace": "sre-rag"}).encode()
    bad_schema = client.post(
        "/api/v1/webhooks/argocd",
        content=bad_schema_raw,
        headers={
            "Content-Type": "application/json",
            "X-ArgoCD-Signature": _sign("super-secret-key", bad_schema_raw),
        },
    )
    assert bad_schema.status_code == 422

    bad_json_raw = b"{not-valid-json"
    bad_json = client.post(
        "/api/v1/webhooks/argocd",
        content=bad_json_raw,
        headers={
            "Content-Type": "application/json",
            "X-ArgoCD-Signature": _sign("super-secret-key", bad_json_raw),
        },
    )
    assert bad_json.status_code == 422

    ok_resp = client.post(
        "/api/v1/webhooks/argocd",
        content=raw,
        headers={"Content-Type": "application/json", "X-ArgoCD-Signature": valid_sig},
    )
    assert ok_resp.status_code == 202
    body = ok_resp.json()
    assert body["revision"] == "a1b2c3d"
    assert isinstance(body["deployed_at"], float)
    # Security headers middleware must still run on webhook responses
    assert ok_resp.headers.get("X-Content-Type-Options") == "nosniff"


def test_argocd_webhook_allows_unsigned_when_secret_unset(monkeypatch):
    monkeypatch.setattr(settings, "argocd_webhook_secret", "")
    resp = client.post(
        "/api/v1/webhooks/argocd",
        json={
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "no-secret-rev",
            "deployed_at": "2026-12-03T10:00:00Z",
        },
    )
    assert resp.status_code == 202
    data = resp.json()
    assert data["revision"] == "no-secret-rev"
    assert isinstance(data["deployed_at"], float)
    assert abs(data["deployed_at"] - datetime(2026, 12, 3, 10, 0, 0, tzinfo=timezone.utc).timestamp()) < 0.01


@pytest.mark.asyncio
async def test_argocd_store_falls_back_in_memory_when_db_offline(monkeypatch):
    class OfflineFactory:
        def __call__(self):
            raise ConnectionRefusedError("Postgres offline")

    monkeypatch.setattr(database, "AsyncSessionFactory", OfflineFactory())
    argocd_store.clear_memory()

    ev = await argocd_store.record_event({
        "app_name": "sre-rag-api",
        "namespace": "sre-rag",
        "revision": "f9e8d7c",
        "previous_revision": "1122334",
        "changed_files": ["helm/sre-rag/values.yaml"],
        "diff_summary": "memory limit reduced from 512Mi to 128Mi",
    })
    assert isinstance(ev["deployed_at"], float)

    recent = await argocd_store.list_recent(namespace="sre-rag", window_minutes=30)
    assert len(recent) >= 1
    assert recent[0]["revision"] == "f9e8d7c"
    assert isinstance(recent[0]["deployed_at"], float)
    assert recent[0]["changed_files"] == ["helm/sre-rag/values.yaml"]


@pytest.mark.asyncio
async def test_argocd_store_normalizes_deployed_at_and_enforces_ring_buffer(monkeypatch):
    class OfflineFactory:
        def __call__(self):
            raise ConnectionRefusedError("Postgres offline")

    monkeypatch.setattr(database, "AsyncSessionFactory", OfflineFactory())
    now = time.time()

    dt_input = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)
    ev_dt = await argocd_store.record_event({
        "app_name": "worker",
        "namespace": "batch",
        "revision": "rev-dt",
        "deployed_at": dt_input,
    })
    assert isinstance(ev_dt["deployed_at"], float)
    assert abs(ev_dt["deployed_at"] - dt_input.timestamp()) < 0.01

    # Add an old event (> 60m) and a fresh event inside window
    await argocd_store.record_event({
        "app_name": "sre-rag-api",
        "namespace": "sre-rag",
        "revision": "rev-stale",
        "deployed_at": now - 7200,
    })
    await argocd_store.record_event({
        "app_name": "sre-rag-api",
        "namespace": "sre-rag",
        "revision": "rev-fresh",
        "deployed_at": now - 30,
    })

    filtered = await argocd_store.list_recent(
        namespace="sre-rag", app_name="sre-rag-api", window_minutes=30
    )
    revs = [item["revision"] for item in filtered]
    assert "rev-fresh" in revs
    assert "rev-stale" not in revs
    assert "rev-dt" not in revs

    # Verify bounded deque(maxlen=200)
    argocd_store.clear_memory()
    for i in range(215):
        await argocd_store.record_event(
            {
                "app_name": "sre-rag-api",
                "namespace": "sre-rag",
                "revision": f"rev-{i}",
            },
            publish_sse=False,
        )
    assert argocd_store._memory_events.maxlen == 200
    assert len(argocd_store._memory_events) == 200
    assert argocd_store._memory_events[0]["revision"] == "rev-15"
    assert argocd_store._memory_events[-1]["revision"] == "rev-214"


def test_argocd_deployments_list_and_simulate_deploy_endpoints(monkeypatch):
    published_events = []

    async def fake_publish(event_type, data):
        published_events.append((event_type, data))

    from events import broadcaster

    monkeypatch.setattr(broadcaster, "publish", fake_publish)

    sim_default = client.post("/api/v1/argocd/simulate-deploy")
    assert sim_default.status_code == 200
    sim_data = sim_default.json()
    assert sim_data["app_name"] == "sre-rag-api"
    assert sim_data["health_status"] == "Degraded"
    assert isinstance(sim_data["deployed_at"], float)

    sim_custom = client.post(
        "/api/v1/argocd/simulate-deploy",
        json={
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "rev-custom-99",
            "previous_revision": "rev-custom-98",
            "diff_summary": "reduced memory limit to 128Mi",
            "health_status": "Degraded",
        },
    )
    assert sim_custom.status_code == 200
    assert sim_custom.json()["revision"] == "rev-custom-99"
    assert any(ev[0] == "argocd_deploy" for ev in published_events)

    list_resp = client.get("/api/v1/argocd/deployments?namespace=sre-rag&window_minutes=60")
    assert list_resp.status_code == 200
    payload = list_resp.json()
    assert payload["count"] >= 2
    assert any(d["revision"] == "rev-custom-99" for d in payload["deployments"])


@pytest.mark.asyncio
async def test_argocd_fetch_live_applications_optional_and_mocked(monkeypatch):
    monkeypatch.setattr(settings, "argocd_server_url", "")
    assert await argocd_store.fetch_live_applications() == []

    monkeypatch.setattr(settings, "argocd_server_url", "https://argocd.internal.local")
    monkeypatch.setattr(settings, "argocd_api_token", "argocd-token-xyz")

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {
        "items": [
            {
                "metadata": {"name": "sre-rag-api", "namespace": "argocd"},
                "spec": {"project": "platform", "destination": {"namespace": "sre-rag"}},
                "status": {
                    "sync": {"status": "Synced", "revision": "live-sha-2"},
                    "health": {"status": "Degraded"},
                    "operationState": {
                        "finishedAt": "2026-12-03T11:30:00Z",
                        "operation": {"initiatedBy": {"username": "ci-bot"}},
                    },
                    "history": [
                        {"revision": "live-sha-1", "deployedAt": "2026-12-03T10:00:00Z"},
                        {"revision": "live-sha-2", "deployedAt": "2026-12-03T11:30:00Z"},
                    ],
                    "summary": {"images": ["ghcr.io/magnomct/sre-rag-api:4.1.0"]},
                },
            }
        ]
    }

    captured = {}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, headers=None):
            captured["url"] = url
            captured["headers"] = headers
            return mock_response

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    apps = await argocd_store.fetch_live_applications()
    assert captured["url"] == "https://argocd.internal.local/api/v1/applications"
    assert captured["headers"]["Authorization"] == "Bearer argocd-token-xyz"
    assert len(apps) == 1
    assert apps[0]["app_name"] == "sre-rag-api"
    assert apps[0]["namespace"] == "sre-rag"
    assert apps[0]["revision"] == "live-sha-2"
    assert apps[0]["previous_revision"] == "live-sha-1"
    assert isinstance(apps[0]["deployed_at"], float)

    # Network failure returns [] without raising
    class FailingAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, headers=None):
            raise httpx.ConnectError("unreachable")

    monkeypatch.setattr(httpx, "AsyncClient", FailingAsyncClient)
    assert await argocd_store.fetch_live_applications() == []


@pytest.mark.asyncio
async def test_argocd_store_postgres_online_roundtrip_and_rate_limits(monkeypatch):
    stored_rows: list[DeploymentChangeRecord] = []

    class FakeResult:
        def __init__(self, rows):
            self._rows = rows

        def scalars(self):
            return self

        def all(self):
            return self._rows

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        def add(self, record):
            record.id = len(stored_rows) + 1
            stored_rows.append(record)

        async def commit(self):
            return None

        async def refresh(self, record):
            return None

        async def execute(self, stmt):
            return FakeResult(list(reversed(stored_rows)))

    monkeypatch.setattr(database, "AsyncSessionFactory", lambda: FakeSession())
    recorded = await argocd_store.record_event(
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "pg-rev-1",
            "previous_revision": "pg-rev-0",
            "changed_files": ["helm/sre-rag/values.yaml"],
            "diff_summary": "updated memory limit",
        },
        publish_sse=False,
    )
    assert recorded["id"] == 1
    assert isinstance(recorded["deployed_at"], float)

    listed = await argocd_store.list_recent(namespace="sre-rag", app_name="", window_minutes=30)
    assert len(listed) == 1
    assert listed[0]["revision"] == "pg-rev-1"
    assert listed[0]["changed_files"] == ["helm/sre-rag/values.yaml"]
    assert isinstance(listed[0]["deployed_at"], float)

    from main import limiter

    assert [str(l.limit) for l in limiter._route_limits["main.argocd_webhook"]] == ["60 per 1 minute"]
    assert [str(l.limit) for l in limiter._route_limits["main.simulate_argocd_deploy"]] == ["30 per 1 minute"]


def test_deployment_change_record_schema_and_migration_0003():
    cols = set(DeploymentChangeRecord.__table__.columns.keys())
    expected = {
        "id",
        "app_name",
        "project",
        "namespace",
        "revision",
        "previous_revision",
        "author",
        "commit_message",
        "image_tag",
        "sync_status",
        "health_status",
        "changed_files",
        "diff_summary",
        "deployed_at",
        "created_at",
    }
    assert expected.issubset(cols)
    assert DeploymentChangeRecord.__tablename__ == "deployment_changes"

    mig_path = (
        Path(__file__).resolve().parent.parent
        / "app"
        / "migrations"
        / "versions"
        / "0003_v4_1_argocd_changes.py"
    )
    assert mig_path.is_file()
    spec = importlib.util.spec_from_file_location("mig_0003", mig_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "0003_v4_1_argocd_changes"
    assert mod.down_revision == "0002_v4_1_change_and_vectors"


def test_argocd_webhook_non_ascii_signature_returns_401_not_500(monkeypatch):
    monkeypatch.setattr(settings, "argocd_webhook_secret", "super-secret-key")
    payload = {"app_name": "sre-rag-api", "namespace": "sre-rag", "revision": "a1b2c3d"}

    # Unit check with arbitrary Unicode
    assert argocd_store.verify_hmac_signature(b"{}", "sha256=caf\u00e9-\U0001f680") is False

    # HTTP check with raw non-ASCII header bytes (Starlette decodes headers as latin-1)
    resp = client.post(
        "/api/v1/webhooks/argocd",
        json=payload,
        headers=[(b"x-argocd-signature", b"sha256=caf\xe9")],
    )
    assert resp.status_code == 401


def test_argocd_simulate_deploy_invalid_overrides_return_422_not_500():
    for bad_payload in [
        {"app_name": ""},
        {"revision": "   "},
        {"deployed_at": "not-a-timestamp"},
        {"deployed_at": True},
    ]:
        resp = client.post("/api/v1/argocd/simulate-deploy", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload!r}, got {resp.status_code}"

    # Valid timestamp override should succeed cleanly
    ok_resp = client.post(
        "/api/v1/argocd/simulate-deploy",
        json={"deployed_at": "2026-12-03T10:00:00Z"},
    )
    assert ok_resp.status_code == 200
    assert isinstance(ok_resp.json()["deployed_at"], float)
