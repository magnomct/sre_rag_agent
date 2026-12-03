"""
Unit and Integration Tests for Alert-to-Change Correlation Engine
and Causal OODA Loop Integration (v4.1 Task 3).
"""

from datetime import datetime, timedelta, timezone
import time

import pytest

from agent.correlator import correlate_changes_to_alert
from agent.sre_agent import sre_agent
from agent.tools import ALLOWED_MITIGATION_ACTIONS, get_recent_deployments
import database
from integrations.argocd import argocd_store


@pytest.fixture(autouse=True)
def clean_argocd_memory():
    argocd_store.clear_memory()
    yield
    argocd_store.clear_memory()


def test_correlation_links_recent_oom_deploy_to_crashloop():
    now = time.time()
    deployments = [
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "bad-sha-999",
            "previous_revision": "good-sha-111",
            "deployed_at": now - 180,  # 3m ago
            "diff_summary": "reduced resources.limits.memory to 128Mi",
            "changed_files": ["helm/sre-rag/values.yaml"],
            "sync_status": "Synced",
            "health_status": "Degraded",
        }
    ]
    res = correlate_changes_to_alert(
        incident_query="api pod crashed OOMKilled exit_code=137",
        namespace="sre-rag",
        k8s_status={"exit_code": 137, "status": "CrashLoopBackOff"},
        deployments=deployments,
        window_minutes=30,
    )
    assert res["is_change_related"] is True
    assert res["correlation_score"] >= 0.70
    assert res["suspected_change"]["revision"] == "bad-sha-999"
    assert res["suspected_change"]["previous_revision"] == "good-sha-111"
    assert len(res["causal_evidence"]) >= 1


def test_correlation_ignores_stale_or_unrelated_namespace_deployments():
    now = time.time()
    deployments = [
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "old-sha-001",
            "deployed_at": now - (4 * 3600),  # 4h ago -> stale
            "diff_summary": "updated memory limit",
        },
        {
            "app_name": "prometheus",
            "namespace": "monitoring",  # unrelated namespace
            "revision": "mon-sha-002",
            "deployed_at": now - 60,
            "diff_summary": "bumped scrape interval",
            "health_status": "Degraded",
        },
    ]
    res = correlate_changes_to_alert(
        incident_query="high P99 latency without deploy",
        namespace="sre-rag",
        k8s_status={"exit_code": 0, "status": "Running"},
        deployments=deployments,
        window_minutes=30,
    )
    assert res["is_change_related"] is False
    assert res["suspected_change"] is None
    assert res["correlation_score"] < 0.4


def test_correlation_ignores_healthy_unrelated_same_namespace_deploy_and_parses_timestamps():
    now_dt = datetime.now(timezone.utc)
    iso_recent = (now_dt - timedelta(seconds=1)).isoformat()
    deployments = [
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "benign-sha-001",
            "deployed_at": iso_recent,
            "diff_summary": "updated footer banner text",
            "changed_files": ["app/templates/dashboard.html"],
            "sync_status": "Synced",
            "health_status": "Healthy",
        },
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "bad-dt-sha",
            "deployed_at": "not-a-timestamp",
            "diff_summary": "DATABASE_URL",
            "health_status": "Degraded",
        },
    ]
    res = correlate_changes_to_alert(
        incident_query="high P99 latency traffic spike",
        namespace="sre-rag",
        k8s_status={"exit_code": 0, "status": "Running"},
        deployments=deployments,
        window_minutes=30,
    )
    assert res["is_change_related"] is False
    assert res["suspected_change"] is None

    # datetime and int deployed_at values should also normalize cleanly
    dt_deployments = [
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "cpu-sha-222",
            "previous_revision": "cpu-sha-111",
            "deployed_at": now_dt - timedelta(minutes=2),
            "diff_summary": "resources.limits.cpu throttled from 1000m to 100m causing P99 latency",
            "sync_status": "OutOfSync",
            "health_status": "Degraded",
        }
    ]
    res_dt = correlate_changes_to_alert(
        incident_query="P99 latency spike CPU throttled",
        namespace="sre-rag",
        k8s_status={"exit_code": 0, "status": "Running"},
        deployments=dt_deployments,
        window_minutes=30,
    )
    assert res_dt["is_change_related"] is True
    assert res_dt["suspected_change"]["revision"] == "cpu-sha-222"


@pytest.mark.asyncio
async def test_get_recent_deployments_tool_filters_by_namespace_and_window(monkeypatch):
    class OfflineFactory:
        def __call__(self):
            raise ConnectionRefusedError("Postgres offline")

    monkeypatch.setattr(database, "AsyncSessionFactory", OfflineFactory())
    now = time.time()
    await argocd_store.record_event(
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "rev-recent",
            "previous_revision": "rev-prev",
            "deployed_at": now - 120,
        },
        publish_sse=False,
    )
    await argocd_store.record_event(
        {
            "app_name": "prom-stack",
            "namespace": "monitoring",
            "revision": "rev-other-ns",
            "deployed_at": now - 60,
        },
        publish_sse=False,
    )
    await argocd_store.record_event(
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "rev-stale",
            "deployed_at": now - 7200,
        },
        publish_sse=False,
    )

    out = await get_recent_deployments(namespace="sre-rag", window_minutes=30)
    assert out["namespace"] == "sre-rag"
    assert out["total_found"] == 1
    assert [d["revision"] for d in out["deployments"]] == ["rev-recent"]


@pytest.mark.asyncio
async def test_ooda_recommends_argocd_rollback_only_when_recent_change_correlates(monkeypatch):
    class OfflineFactory:
        def __call__(self):
            raise ConnectionRefusedError("Postgres offline")

    monkeypatch.setattr(database, "AsyncSessionFactory", OfflineFactory())
    argocd_store.clear_memory()
    await argocd_store.record_event(
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "bad-rev-42",
            "previous_revision": "stable-rev-41",
            "diff_summary": "changed DATABASE_URL secret mount name",
            "health_status": "Degraded",
        },
        publish_sse=False,
    )
    report = await sre_agent.run_ooda_investigation(
        "CrashLoopBackOff KeyError DATABASE_URL", auto_mitigate=False, namespace="sre-rag"
    )
    assert report["status"] == "recommendation_ready"
    assert report["suspected_change"]["revision"] == "bad-rev-42"
    assert "argocd app rollback sre-rag-api stable-rev-41" in report["remediation"]["recommended_command"]
    assert report["remediation"]["action"] == "rollout_undo"
    assert report["remediation"]["action"] in ALLOWED_MITIGATION_ACTIONS
    assert "what_worked_last_time" in report
    assert isinstance(report["what_worked_last_time"], str)
    assert len(report["what_worked_last_time"].strip()) > 0


@pytest.mark.asyncio
async def test_ooda_avoids_rollback_on_organic_spike_and_guards_missing_previous_revision(
    monkeypatch,
):
    class OfflineFactory:
        def __call__(self):
            raise ConnectionRefusedError("Postgres offline")

    monkeypatch.setattr(database, "AsyncSessionFactory", OfflineFactory())

    # 1. Organic spike with only an unrelated-namespace deploy -> must NOT suggest rollback
    await argocd_store.record_event(
        {
            "app_name": "grafana",
            "namespace": "monitoring",
            "revision": "mon-99",
            "previous_revision": "mon-98",
            "diff_summary": "updated dashboard json",
            "health_status": "Degraded",
        },
        publish_sse=False,
    )
    organic_report = await sre_agent.run_ooda_investigation(
        "High P99 latency traffic spike on API", auto_mitigate=False, namespace="sre-rag"
    )
    assert organic_report["status"] == "recommendation_ready"
    assert organic_report["suspected_change"] is None
    assert organic_report["remediation"]["action"] in ALLOWED_MITIGATION_ACTIONS
    assert organic_report["remediation"]["action"] != "rollout_undo"
    assert "argocd app rollback" not in organic_report["remediation"]["recommended_command"]

    # 2. Correlated deploy WITHOUT previous_revision -> safely guards fallback without 'None'
    argocd_store.clear_memory()
    await argocd_store.record_event(
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "bad-rev-no-prev",
            "previous_revision": "",
            "diff_summary": "changed DATABASE_URL secret mount name",
            "health_status": "Degraded",
        },
        publish_sse=False,
    )
    no_prev_report = await sre_agent.run_ooda_investigation(
        "CrashLoopBackOff KeyError DATABASE_URL", auto_mitigate=False, namespace="sre-rag"
    )
    assert no_prev_report["suspected_change"]["revision"] == "bad-rev-no-prev"
    assert no_prev_report["remediation"]["action"] == "rollout_undo"
    assert "None" not in no_prev_report["remediation"]["recommended_command"]
    assert "rollout undo" in no_prev_report["remediation"]["recommended_command"]


def test_correlation_ranks_degraded_culprit_above_newer_healthy_deploy_and_handles_edge_inputs():
    now = int(time.time())
    deployments = [
        {
            "app_name": "sre-rag-worker",
            "namespace": "sre-rag",
            "revision": "newer-healthy-rev",
            "deployed_at": now - 60,  # 1m ago, healthy, unrelated
            "diff_summary": "updated worker log format",
            "sync_status": "Synced",
            "health_status": "Healthy",
        },
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "older-culprit-rev",
            "previous_revision": "stable-rev-10",
            "deployed_at": now - 600,  # 10m ago, degraded, matching Redis pool diff
            "diff_summary": "REDIS_MAX_CONNECTIONS lowered from 100 to 10; pool exhaustion",
            "sync_status": "Synced",
            "health_status": "Degraded",
        },
    ]
    res = correlate_changes_to_alert(
        incident_query="Redis connection pool exhaustion",
        namespace="sre-rag",
        k8s_status={},
        deployments=deployments,
        window_minutes=30,
    )
    assert res["is_change_related"] is True
    assert res["suspected_change"]["revision"] == "older-culprit-rev"

    # Zero/negative window and empty deployments return empty non-related result
    assert correlate_changes_to_alert("OOM", "sre-rag", {}, deployments, window_minutes=0) == {
        "suspected_change": None,
        "correlation_score": 0.0,
        "causal_evidence": [],
        "is_change_related": False,
    }
    assert correlate_changes_to_alert("OOM", "sre-rag", {}, [], window_minutes=30) == {
        "suspected_change": None,
        "correlation_score": 0.0,
        "causal_evidence": [],
        "is_change_related": False,
    }


@pytest.mark.asyncio
async def test_ooda_auto_mitigate_and_organic_redis_remediation(monkeypatch):
    class OfflineFactory:
        def __call__(self):
            raise ConnectionRefusedError("Postgres offline")

    monkeypatch.setattr(database, "AsyncSessionFactory", OfflineFactory())

    # 1. Organic Redis pressure with no deployments -> clear_redis_cache
    redis_report = await sre_agent.run_ooda_investigation(
        "Redis cache eviction spike and connection pressure", auto_mitigate=False, namespace="sre-rag"
    )
    assert redis_report["suspected_change"] is None
    assert redis_report["remediation"]["action"] == "clear_redis_cache"
    assert redis_report["remediation"]["action"] in ALLOWED_MITIGATION_ACTIONS
    assert "argocd app rollback" not in redis_report["remediation"]["recommended_command"]

    # 2. Correlated deploy with auto_mitigate=True -> executes rollout_undo
    await argocd_store.record_event(
        {
            "app_name": "sre-rag-api",
            "namespace": "sre-rag",
            "revision": "bad-oom-rev-77",
            "previous_revision": "good-oom-rev-76",
            "diff_summary": "reduced resources.limits.memory to 128Mi OOMKilled",
            "health_status": "Degraded",
        },
        publish_sse=False,
    )
    mitigated = await sre_agent.run_ooda_investigation(
        "OOMKilled exit_code=137", auto_mitigate=True, namespace="sre-rag"
    )
    assert mitigated["status"] == "mitigated"
    assert mitigated["suspected_change"]["revision"] == "bad-oom-rev-77"
    assert mitigated["remediation"]["status"] == "executed"
    assert mitigated["remediation"]["action"] == "rollout_undo"
    assert "argocd app rollback sre-rag-api good-oom-rev-76" in mitigated["remediation"]["recommended_command"]
