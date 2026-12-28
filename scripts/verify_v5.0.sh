#!/usr/bin/env bash
# ==============================================================================
# SRE RAG Agent — Script de Verificação e Validação Automatizada da v5.0.0
# Executa a verificação dos 12 critérios de aceite da versão 5.0.0.
# ==============================================================================

set -uo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

GREEN='\033[0;32m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

PASSED=0
FAILED=0

check_step() {
    local desc="$1"
    local cmd="$2"
    echo -n "Checking: $desc ... "
    if eval "$cmd" > /dev/null 2>&1; then
        echo -e "${GREEN}PASS${NC}"
        PASSED=$((PASSED + 1))
    else
        echo -e "${RED}FAIL${NC}"
        FAILED=$((FAILED + 1))
    fi
}

echo -e "${BLUE}====================================================${NC}"
echo -e "${BLUE}  SRE RAG Agent — Validação de Aceite v5.0.1        ${NC}"
echo -e "${BLUE}====================================================${NC}"

check_step "1. Distributed SSE & Chaos Redis Pub/Sub (app/events.py, app/chaos_real.py)" \
  "./app/.venv/bin/python3 -m py_compile app/events.py app/chaos_real.py"

check_step "2. Closed-Loop Alertmanager Webhook (app/integrations/alertmanager.py)" \
  "[ -f app/integrations/alertmanager.py ] && ./app/.venv/bin/python3 -m py_compile app/integrations/alertmanager.py"

check_step "3. Pluggable LLM Adapter & Guardrails (app/agent/llm_provider.py)" \
  "[ -f app/agent/llm_provider.py ] && ./app/.venv/bin/python3 -m py_compile app/agent/llm_provider.py"

check_step "4. ArgoCD Declarative GitOps Manifests (gitops/argocd/)" \
  "[ -f gitops/argocd/application.yaml ] && [ -f gitops/argocd/notifications-cm.yaml ]"

check_step "5. ESO & SealedSecrets Helm Templates" \
  "helm template sre-rag helm/sre-rag/ --set externalSecrets.enabled=true | grep -q 'kind: ExternalSecret'"

check_step "6. KEDA SLI Autoscaling (HPA Mutual Exclusion) & STRICT mTLS" \
  "helm template sre-rag helm/sre-rag/ --set keda.enabled=true --set serviceMesh.mtlsStrict=true | grep -q 'kind: ScaledObject' && ! (helm template sre-rag helm/sre-rag/ --set keda.enabled=true | grep -q 'kind: HorizontalPodAutoscaler')"

check_step "7. Pre-Commit Supply Chain Hooks (.pre-commit-config.yaml)" \
  "[ -f .pre-commit-config.yaml ] && grep -q 'gitleaks' .pre-commit-config.yaml"

check_step "8. Versão 5.0.1 em config.py e Helm Chart.yaml (v0.5.1)" \
  "grep -q 'app_version: str = Field(default=\"5.0.1\"' app/config.py && grep -q 'appVersion: \"5.0.1\"' helm/sre-rag/Chart.yaml && grep -q 'version: 0.5.1' helm/sre-rag/Chart.yaml"

check_step "9. Helm Lint & Validação Sintática JS ESM (node -c)" \
  "helm lint helm/sre-rag/ && node -c app/static/js/dashboard.js && node -c app/static/js/app.js && node -c app/static/js/modules/sse.js && node -c app/static/js/modules/api.js && node -c app/static/js/modules/agent.js && node -c app/static/js/modules/terminal.js"

check_step "10. Testes de Contrato OpenAPI (tests/test_openapi_contract.py)" \
  "PYTHONPATH=.:app ./app/.venv/bin/pytest tests/test_openapi_contract.py -q"

check_step "11. Suíte Completa de Testes Pytest (v5.0 + v4.1 + E2E)" \
  "PYTHONPATH=.:app ./app/.venv/bin/pytest tests/ -q"

check_step "12. Auditoria Contínua SRETestAgent (12/12 PASS incl. SEC-008)" \
  "PYTHONPATH=app ./app/.venv/bin/python3 scripts/test_agent.py"

echo -e "${BLUE}====================================================${NC}"
echo -e "Resultado: ${GREEN}$PASSED passaram${NC}, ${RED}$FAILED falharam${NC} (Total: $((PASSED + FAILED)))"
echo -e "${BLUE}====================================================${NC}"

if [ "$FAILED" -gt 0 ]; then
    exit 1
fi
