import pytest
from starlette.testclient import TestClient

from config import settings
from integrations.alertmanager import alertmanager_handler
from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_limiter_and_dedup():
    storage = getattr(app.state.limiter, "_storage", None)
    if storage is not None and hasattr(storage, "reset"):
        storage.reset()
    alertmanager_handler.clear_dedup_cache()


def test_alertmanager_webhook_deduplicates_duplicate_firing_fingerprints(monkeypatch):
    monkeypatch.setattr(settings, "alertmanager_webhook_token", "am-token-500")

    webhook_body = {
        "status": "firing",
        "alerts": [
            {
                "status": "firing",
                "fingerprint": "fp-crash-991",
                "labels": {
                    "alertname": "KubePodCrashLooping",
                    "namespace": "sre-rag",
                    "pod": "sre-rag-api-7f89d",
                    "severity": "critical",
                },
                "annotations": {"summary": "Pod crashing with exit_code=137 OOMKilled"},
            }
        ],
    }

    unauth = client.post("/api/v1/webhooks/alertmanager", json=webhook_body)
    assert unauth.status_code == 401

    wrong_tok = client.post(
        "/api/v1/webhooks/alertmanager",
        json=webhook_body,
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert wrong_tok.status_code == 401
    assert alertmanager_handler.verify_bearer_token("Bearer inválido-ç") is False

    headers = {"Authorization": "Bearer am-token-500"}
    first = client.post("/api/v1/webhooks/alertmanager", json=webhook_body, headers=headers)
    assert first.status_code == 202
    body = first.json()
    assert body["triggered"] == 1
    assert body["deduplicated"] == 0
    assert body["investigations"][0]["status"] == "pending_approval"
    assert body["investigations"][0]["remediation"]["approval_id"]

    second = client.post("/api/v1/webhooks/alertmanager", json=webhook_body, headers=headers)
    assert second.status_code == 202
    assert second.json()["triggered"] == 0
    assert second.json()["deduplicated"] == 1


def test_alertmanager_resolved_clears_dedup_without_spurious_investigation(monkeypatch):
    monkeypatch.setattr(settings, "alertmanager_webhook_token", "")

    resolved_body = {
        "status": "resolved",
        "alerts": [
            {
                "status": "resolved",
                "fingerprint": "fp-resolved-100",
                "labels": {"alertname": "SLOLatencyBurnRateCritical", "namespace": "sre-rag"},
                "annotations": {"summary": "Latency recovered"},
            }
        ],
    }

    res = client.post("/api/v1/webhooks/alertmanager", json=resolved_body)
    assert res.status_code == 202
    data = res.json()
    assert data["triggered"] == 0
    assert data["resolved"] == 1
    assert data["investigations"] == []
