#!/usr/bin/env bash
# ==============================================================================
# SRE RAG Agent — Script de Verificação e Validação Automatizada da v4.1.0
# Executa a verificação dos critérios de aceite da versão 4.1.0.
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
echo -e "${BLUE}  SRE RAG Agent — Validação de Aceite v4.1.0        ${NC}"
echo -e "${BLUE}====================================================${NC}"

check_step "1. Tokenizer Técnico SRE (app/rag/tokenizer.py)" \
  "[ -f app/rag/tokenizer.py ] && ./app/.venv/bin/python3 -m py_compile app/rag/tokenizer.py"

check_step "2. Ingestor ArgoCD (app/integrations/argocd.py)" \
  "[ -f app/integrations/argocd.py ] && ./app/.venv/bin/python3 -m py_compile app/integrations/argocd.py"

check_step "3. Motor de Correlação Causal (app/agent/correlator.py)" \
  "[ -f app/agent/correlator.py ] && ./app/.venv/bin/python3 -m py_compile app/agent/correlator.py"

check_step "4. Máquina de Estados HITL (app/agent/approval.py)" \
  "[ -f app/agent/approval.py ] && ./app/.venv/bin/python3 -m py_compile app/agent/approval.py"

check_step "5. Gerador de Postmortems (app/rag/postmortem_generator.py)" \
  "[ -f app/rag/postmortem_generator.py ] && ./app/.venv/bin/python3 -m py_compile app/rag/postmortem_generator.py"

check_step "6. Migrações Alembic v4.1 (0002..0004) válidas" \
  "(cd app && PYTHONPATH=. ./.venv/bin/alembic upgrade head --sql)"

check_step "7. Versão 4.1 em config.py e Helm Chart.yaml (v0.4.0)" \
  "grep -q 'app_version: str = Field(default=\"4.1\"' app/config.py && grep -q 'appVersion: \"4.1\"' helm/sre-rag/Chart.yaml && grep -q 'version: 0.4.0' helm/sre-rag/Chart.yaml"

check_step "8. Validação sintática JavaScript ESM (node -c)" \
  "node -c app/static/js/dashboard.js && node -c app/static/js/app.js && node -c app/static/js/modules/sse.js && node -c app/static/js/modules/api.js && node -c app/static/js/modules/agent.js && node -c app/static/js/modules/terminal.js"

check_step "9. Benchmark SRE-Eval >= 14 casos e composite >= 75%" \
  "[ \$(./app/.venv/bin/python3 -c \"import json; d=json.load(open('tests/eval/benchmark_dataset.json')); print(len(d['test_cases']))\") -ge 14 ] && PYTHONPATH=.:app ./app/.venv/bin/pytest tests/test_rag.py -q"

check_step "10. Suíte completa de testes Pytest (v4.1 + E2E + regressão)" \
  "PYTHONPATH=.:app ./app/.venv/bin/pytest tests/ -q"

check_step "11. Auditoria de Segurança e Performance (11/11 PASS incl. SEC-007)" \
  "PYTHONPATH=app ./app/.venv/bin/python3 scripts/test_agent.py"

echo -e "${BLUE}====================================================${NC}"
echo -e "Resultado: ${GREEN}$PASSED passaram${NC}, ${RED}$FAILED falharam${NC} (Total: $((PASSED + FAILED)))"
echo -e "${BLUE}====================================================${NC}"

if [ "$FAILED" -gt 0 ]; then
    exit 1
fi
