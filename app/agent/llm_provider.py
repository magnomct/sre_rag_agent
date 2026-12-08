"""
SRE RAG Agent — Pluggable LLM Reasoning Adapter with Guardrails (v5.0)
Supports deterministic mode (default), local Ollama (/api/chat), and OpenAI-compatible
endpoints (/v1/chat/completions) with strict timeout fallback and action whitelist validation.
"""

import json
import re
from typing import Any, Dict, Optional

import httpx
import structlog
from pydantic import BaseModel, Field, ValidationError

from agent.tools import ALLOWED_MITIGATION_ACTIONS
from config import settings

logger = structlog.get_logger()


class LLMDecisionOutput(BaseModel):
    root_cause: str = Field(..., min_length=1)
    selected_action: str = Field(..., min_length=1)
    target_resource: str = Field(default="deployment/sre-rag-api", min_length=1)
    confidence_score: float = Field(default=0.8, ge=0.0, le=1.0)


def _strip_code_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


class LLMReasoningProvider:
    """Configurable LLM synthesizer wrapped in deterministic fallback and action guardrails."""

    def __init__(
        self,
        provider: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ):
        self.provider = (provider if provider is not None else settings.llm_provider).strip().lower()
        self.base_url = (base_url if base_url is not None else settings.llm_base_url).rstrip("/")
        self.model = model if model is not None else settings.llm_model
        self.api_key = api_key if api_key is not None else settings.llm_api_key
        self.timeout_s = float(timeout_s if timeout_s is not None else settings.llm_timeout_seconds)

    def enforce_action_guardrail(
        self,
        decision: Dict[str, Any],
        has_suspected_change: bool = False,
    ) -> Dict[str, Any]:
        """Reject any action outside ALLOWED_MITIGATION_ACTIONS and clamp confidence."""
        raw_action = str(decision.get("selected_action") or "").strip()
        guardrail_triggered = raw_action not in ALLOWED_MITIGATION_ACTIONS
        if guardrail_triggered:
            safe_action = "rollout_undo" if has_suspected_change else "restart_deployment"
            logger.warning(
                "llm_guardrail_triggered",
                rejected_action=raw_action,
                fallback_action=safe_action,
            )
        else:
            safe_action = raw_action

        try:
            confidence = float(decision.get("confidence_score", 0.8))
        except (TypeError, ValueError):
            confidence = 0.8
        confidence = round(max(0.0, min(1.0, confidence)), 2)

        return {
            "root_cause": str(decision.get("root_cause") or "Runtime anomaly detected").strip(),
            "selected_action": safe_action,
            "target_resource": str(
                decision.get("target_resource")
                or ("argocd/sre-rag-api" if safe_action == "rollout_undo" else "deployment/sre-rag-api")
            ).strip(),
            "confidence_score": confidence,
            "guardrail_triggered": guardrail_triggered,
        }

    def _deterministic_decision(
        self,
        context: Dict[str, Any],
        reasoning_source: str = "deterministic_fallback",
    ) -> Dict[str, Any]:
        suspected_change = context.get("suspected_change")
        k8s_status = context.get("k8s_status") or {}
        query = str(context.get("incident_query") or "").lower()
        exit_code = k8s_status.get("exit_code") if isinstance(k8s_status, dict) else None

        if suspected_change:
            app_name = suspected_change.get("app_name") or "sre-rag-api"
            rev = suspected_change.get("revision") or "unknown"
            return {
                "root_cause": f"Recent deployment '{app_name}' (revision {rev}) correlates with incident symptoms.",
                "selected_action": "rollout_undo",
                "target_resource": f"argocd/{app_name}",
                "confidence_score": 0.9,
                "reasoning_source": reasoning_source,
                "guardrail_triggered": False,
            }

        if exit_code == 137 or "oom" in query or "memory" in query:
            action = "scale_replicas"
            cause = "Container memory pressure / OOMKilled (exit_code=137) detected without recent deploy."
        elif "redis" in query or "maxclients" in query:
            action = "clear_redis_cache"
            cause = "Redis connection/cache saturation detected."
        else:
            action = "restart_deployment"
            cause = "Runtime instability detected; rolling restart recommended."

        return {
            "root_cause": cause,
            "selected_action": action,
            "target_resource": "deployment/sre-rag-api",
            "confidence_score": 0.82,
            "reasoning_source": reasoning_source,
            "guardrail_triggered": False,
        }

    def _build_messages(self, context: Dict[str, Any]) -> list[Dict[str, str]]:
        allowed = ", ".join(sorted(ALLOWED_MITIGATION_ACTIONS.keys()))
        system_prompt = (
            "You are an SRE incident analyzer. Respond ONLY with a valid JSON object containing: "
            "root_cause (string), selected_action (must be one of: "
            f"{allowed}), target_resource (string), confidence_score (float 0..1)."
        )
        user_payload = json.dumps(
            {
                "incident_query": context.get("incident_query", ""),
                "k8s_status": context.get("k8s_status", {}),
                "suspected_change": context.get("suspected_change"),
                "knowledge_titles": [
                    item.get("title", "")
                    for item in (context.get("knowledge") or {}).get("runbooks", [])[:3]
                ],
            },
            default=str,
        )
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_payload},
        ]

    async def synthesize_decision(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Synthesize OODA decision via configured LLM provider with strict fallback."""
        has_suspected_change = bool(context.get("suspected_change"))
        if self.provider == "deterministic":
            return self._deterministic_decision(context, reasoning_source="deterministic")

        if self.provider not in ("ollama", "openai_compat"):
            return self._deterministic_decision(context, reasoning_source="deterministic_fallback")

        messages = self._build_messages(context)
        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                if self.provider == "ollama":
                    resp = await client.post(
                        f"{self.base_url}/api/chat",
                        json={
                            "model": self.model,
                            "messages": messages,
                            "stream": False,
                            "format": "json",
                        },
                    )
                    resp.raise_for_status()
                    raw_content = (resp.json().get("message") or {}).get("content", "")
                else:
                    headers = {"Content-Type": "application/json"}
                    if self.api_key:
                        headers["Authorization"] = f"Bearer {self.api_key}"
                    resp = await client.post(
                        f"{self.base_url}/v1/chat/completions",
                        headers=headers,
                        json={
                            "model": self.model,
                            "messages": messages,
                            "temperature": 0.1,
                            "response_format": {"type": "json_object"},
                        },
                    )
                    resp.raise_for_status()
                    choices = resp.json().get("choices") or [{}]
                    raw_content = (choices[0].get("message") or {}).get("content", "")

            parsed = json.loads(_strip_code_fences(raw_content))
            validated = LLMDecisionOutput.model_validate(parsed)
            guarded = self.enforce_action_guardrail(
                validated.model_dump(),
                has_suspected_change=has_suspected_change,
            )
            guarded["reasoning_source"] = self.provider
            return guarded
        except (httpx.TimeoutException, httpx.HTTPError, json.JSONDecodeError, ValidationError, Exception) as exc:
            logger.warning("llm_synthesis_fallback", provider=self.provider, error=str(exc))
            return self._deterministic_decision(context, reasoning_source="deterministic_fallback")


llm_provider = LLMReasoningProvider()
