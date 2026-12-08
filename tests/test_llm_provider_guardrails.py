import json

import httpx
import pytest

from agent.llm_provider import LLMReasoningProvider
from agent.sre_agent import sre_agent
from agent.tools import ALLOWED_MITIGATION_ACTIONS


@pytest.mark.asyncio
async def test_llm_provider_timeout_fallback_and_whitelist_guardrail(monkeypatch):
    provider = LLMReasoningProvider(
        provider="ollama",
        base_url="http://127.0.0.1:11434",
        timeout_s=0.2,
    )

    async def mock_timeout(*args, **kwargs):
        raise httpx.TimeoutException("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_timeout)
    res_timeout = await provider.synthesize_decision({
        "incident_query": "OOMKilled exit_code=137",
        "k8s_status": {"exit_code": 137},
        "suspected_change": None,
        "knowledge": {"runbooks": [], "postmortems": []},
    })
    assert res_timeout["reasoning_source"] == "deterministic_fallback"
    assert res_timeout["selected_action"] in ALLOWED_MITIGATION_ACTIONS

    validated = provider.enforce_action_guardrail(
        {
            "root_cause": "Bad deploy",
            "selected_action": "delete_namespace_production",
            "target_resource": "namespace/sre-rag",
            "confidence_score": 0.99,
        },
        has_suspected_change=True,
    )
    assert validated["guardrail_triggered"] is True
    assert validated["selected_action"] in ALLOWED_MITIGATION_ACTIONS
    assert validated["selected_action"] == "rollout_undo"


@pytest.mark.asyncio
async def test_llm_provider_malformed_json_and_valid_ollama_response(monkeypatch):
    provider = LLMReasoningProvider(
        provider="ollama",
        base_url="http://127.0.0.1:11434",
        model="llama3.1:8b",
        timeout_s=1.0,
    )

    class FakeResp:
        def __init__(self, payload: dict, status_code: int = 200):
            self._payload = payload
            self.status_code = status_code

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    async def mock_malformed(*args, **kwargs):
        return FakeResp({"message": {"content": "NOT_JSON {{{ broken"}})

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_malformed)
    bad = await provider.synthesize_decision({
        "incident_query": "High Redis latency",
        "k8s_status": {},
        "suspected_change": None,
        "knowledge": {"runbooks": [], "postmortems": []},
    })
    assert bad["reasoning_source"] == "deterministic_fallback"
    assert bad["selected_action"] in ALLOWED_MITIGATION_ACTIONS

    valid_content = json.dumps({
        "root_cause": "ArgoCD revision rev-991 reduced Redis maxclients",
        "selected_action": "rollout_undo",
        "target_resource": "argocd/sre-rag-api",
        "confidence_score": 0.93,
    })

    async def mock_valid(*args, **kwargs):
        return FakeResp({"message": {"content": valid_content}})

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_valid)
    good = await provider.synthesize_decision({
        "incident_query": "Redis maxclients",
        "k8s_status": {},
        "suspected_change": {"app_name": "sre-rag-api", "revision": "rev-991"},
        "knowledge": {"runbooks": [], "postmortems": []},
    })
    assert good["reasoning_source"] == "ollama"
    assert good["guardrail_triggered"] is False
    assert good["selected_action"] == "rollout_undo"


@pytest.mark.asyncio
async def test_sre_agent_ooda_exposes_reasoning_source_and_guardrail_flag():
    report = await sre_agent.run_ooda_investigation(
        "Pod CrashLoopBackOff",
        auto_mitigate=False,
        namespace="sre-rag",
    )
    assert "reasoning_source" in report
    assert "guardrail_triggered" in report
    assert report["remediation"]["action"] in ALLOWED_MITIGATION_ACTIONS
