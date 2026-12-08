# 🚀 Playbook Passo a Passo para Amanhã — Execução Controlada (`v4.1.0` → `v5.0.0`)

> **Status:** Pronto para Kickoff em `2026-12-03`  
> **Regra de Hoje:** Nenhuma alteração executada em código, dependências ou Git. Apenas preparação completa dos planos.  
> **Abordagem Recomendada no Start:** **Subagent-driven** (`superpowers:subagent-driven-development`), garantindo revisão independente a cada Task antes que a próxima Task consuma sua interface.

---

## Mapa dos Documentos Preparados

| Ordem de Leitura | Arquivo | Papel |
|---|---|---|
| **0 (Este guia)** | [`2026-12-02-kickoff-step-by-step-amanha.md`](./2026-12-02-kickoff-step-by-step-amanha.md) | Passo a passo cronológico para começar amanhã de manhã sem atrito. |
| **1 (Roadmap + G-C-C-D)** | [`2026-12-02-roadmap-v4.1-v5.0-gccd-schedule.md`](./2026-12-02-roadmap-v4.1-v5.0-gccd-schedule.md) | Arquitetura consolidada, cronograma de 6 semanas (4 Waves), Prompts G-C-C-D do Hydrogen e Matriz de Docs. |
| **2 (Plano v4.1.0)** | [`2026-12-02-v4.1-argocd-change-correlation-hitl-rag.md`](./2026-12-02-v4.1-argocd-change-correlation-hitl-rag.md) | Tasks 1–6 TDD: Tokenizer técnico, `pgvector` HNSW, Postmortem Boost, ArgoCD Change Correlation, HITL Stateful e UI. |
| **3 (Plano v5.0.0)** | [`2026-12-02-v5.0-closed-loop-gitops-eso-keda-mesh.md`](./2026-12-02-v5.0-closed-loop-gitops-eso-keda-mesh.md) | Tasks 1–7 TDD: Redis Pub/Sub Multi-Worker, Alertmanager Closed-Loop, LLM Guardrails, ArgoCD GitOps, ESO/Vault, KEDA + mTLS e CI. |

---

## Passo 0: Pré-Voo e Isolamento da Branch amanhã (5–10 min)

Antes de alterar a primeira linha de código amanhã:

1. **Validar baseline v4.0 atual e espaço em disco (WSL Rule 3):**
   ```bash
   cd /home/magno/sre_rag_agent
   git status
   df -h .
   PYTHONPATH=.:app ./app/.venv/bin/pytest -q tests/
   PYTHONPATH=app ./app/.venv/bin/python3 scripts/test_agent.py
   ```
   *Critério de partida:* `19 passed` no Pytest e `10 Passed` (`SEC-001..SEC-006`) no `test_agent.py`.

2. **Salvar os planos de planejamento (opcional antes de criar worktree/branch de feature):**
   ```bash
   git add docs/superpowers/plans/
   git commit -m "docs(plans): add v4.1.0 and v5.0.0 implementation plans, schedule, and G-C-C-D prompts"
   ```

3. **Criar Worktree / Branch isolada para a Release v4.1.0:**
   *(Use uma branch dedicada para manter `main` e `release/v4.0` 100% íntegras durante o desenvolvimento)*
   ```bash
   git checkout -b feat/v4.1-argocd-hitl-rag
   # ou via worktree isolado:
   # git worktree add ../sre_rag_agent_v41 -b feat/v4.1-argocd-hitl-rag
   ```

4. **Verificar serviços locais disponíveis (se for testar `pgvector` ao vivo no Task 1):**
   ```bash
   helm version
   node -v
   # Opcional para testes ao vivo de Alembic + pgvector:
   # docker compose up -d postgres redis
   ```

---

## Passo 1: Executar Wave 1 (`v4.1.0` — Motor Híbrido Técnico & Correlação ArgoCD)

**Como iniciar com o Hydrogen amanhã:**
Envie o **Prompt G-C-C-D — Wave 1** (`Seção 3.2` de [`2026-12-02-roadmap-v4.1-v5.0-gccd-schedule.md`](./2026-12-02-roadmap-v4.1-v5.0-gccd-schedule.md)) instruindo execução via `superpowers:subagent-driven-development`.

### Sequência exata da Wave 1:
1. **`v4.1 Task 1` — Tokenizer Técnico SRE, `pgvector` HNSW & Estratificação de Post-Mortems**
   - *Atenção especial já mapeada:* incluir guarda em `app/database.py` (`CREATE EXTENSION IF NOT EXISTS vector` com fallback seguro) e alinhar `.github/workflows/ci.yml` (`pgvector/pgvector:pg16`).
   - *Checkpoint:* `PYTHONPATH=.:app ./app/.venv/bin/pytest tests/test_tokenizer_and_pgvector.py tests/test_rag.py -v`
2. **`v4.1 Task 2` — ArgoCD Deployment Change Store & Webhook / API / Simulador**
   - *Validação de segurança:* testar HMAC inválido retornando HTTP `401` e payload incompleto retornando `422`.
   - *Checkpoint:* `PYTHONPATH=.:app ./app/.venv/bin/pytest tests/test_argocd_ingestor.py -v`
3. **`v4.1 Task 3` — Correlacionador Temporal/Diff & Integração no Ciclo OODA**
   - *Validação crítica:* garantir que deploys antigos (> 30 min) ou de outro namespace (`monitoring`) NÃO geram recomendação falsa de rollback (`rollout_undo`).
   - *Checkpoint:* `PYTHONPATH=.:app ./app/.venv/bin/pytest tests/test_change_correlation.py tests/e2e/test_v4_autonomous_flows.py -v`

---

## Passo 2: Executar Wave 2 (`v4.1.0` — Aprovação HITL, War Room UI, Eval & Release)

**Como acionar:**
Após aprovação do checkpoint da Wave 1, envie o **Prompt G-C-C-D — Wave 2** (`Seção 3.3`).

### Sequência exata da Wave 2:
4. **`v4.1 Task 4` — Gate Stateful HITL & Loop Contínuo de Post-Mortems**
   - *Validação crítica:* enviar `auto_mitigate=true` com `require_human_approval=True` e confirmar bloqueio em `pending_approval`; aprovar 1x (`executed`) e confirmar `409 Conflict` em tentativa duplicada.
   - *Checkpoint:* `PYTHONPATH=.:app ./app/.venv/bin/pytest tests/test_hitl_approval.py -v`
5. **`v4.1 Task 5` — War Room UI (`agent.js`, `terminal.js`, `api.js`, `dashboard.html`) + Correção do SSE (`sse.js`)**
   - *Regra obrigatória (`AGENTS.md` §1):* rodar `node -c` em **todos** os módulos JS modificados imediatamente após editar.
   - *Checkpoint:* `node -c app/static/js/**/*.js` + `PYTHONPATH=.:app ./app/.venv/bin/pytest tests/e2e/test_v41_argocd_hitl_flows.py -v`
6. **`v4.1 Task 6` — Benchmark `SRE-Eval` Expandido, Auditoria `SEC-007`, Script `verify_v4.1.sh` & Docs**
   - *Checkpoint de Release v4.1.0:*
     ```bash
     PYTHONPATH=.:app ./app/.venv/bin/pytest -v tests/
     PYTHONPATH=app ./app/.venv/bin/python3 scripts/test_agent.py   # Esperado: 11/11 PASS (SEC-007)
     bash scripts/verify_v4.1.sh
     helm lint helm/sre-rag/
     ```

---

## Passo 3: Checkpoint Intermediário (`v4.1.0` Live Smoke Test antes da `v5.0.0`)

Antes de partir para a v5.0, validar a `v4.1.0` rodando ponta a ponta no stack Docker Compose local:

1. **Subir ambiente com migrações:**
   ```bash
   docker compose up -d --build
   # Aplicar migrações 0001 -> 0004 no Postgres:
   docker compose exec api alembic upgrade head
   ```
2. **Simular cenário completo ArgoCD → OODA → HITL Approval → Post-Mortem:**
   - Disparar `POST /api/v1/argocd/simulate-deploy` com regressão simulada (`memory limit 128Mi`).
   - Abrir dashboard (`http://localhost:8000` ou `:80`) → aba War Room → clicar `🚀 Investigar (OODA)`.
   - Conferir streaming SSE ao vivo (`OBSERVE → ORIENT → DECIDE → ACT`), badge do deploy suspeito, trecho *"What Worked Last Time"* de post-mortems e botão **[✅ Aprovar e Executar]** / **[❌ Rejeitar]**.
3. **Congelar Tag/Release `v4.1.0`:** merge controlado em `main` e criação de branch `feat/v5.0-enterprise-platform` (e `release/v4.1`).

---

## Passo 4: Executar Wave 3 (`v5.0.0` — Multi-Worker Pub/Sub, Alertmanager & Pluggable LLM)

**Como acionar:**
Em nova branch `feat/v5.0-enterprise-platform`, enviar o **Prompt G-C-C-D — Wave 3** (`Seção 3.4`).

### Sequência exata da Wave 3:
1. **`v5.0 Task 1` — `EventBroadcaster` + `RealChaosOrchestrator` em Redis Pub/Sub** (`tests/test_distributed_sse.py`)
2. **`v5.0 Task 2` — Webhook Closed-Loop do Alertmanager com Deduplicação** (`tests/test_alertmanager_webhook.py` + `monitoring/alertmanager/alertmanager.yml`)
3. **`v5.0 Task 3` — Adaptador LLM Plugável (`Ollama` / Cloud) + Guardrail Whitelist** (`tests/test_llm_provider_guardrails.py`)

---

## Passo 5: Executar Wave 4 (`v5.0.0` — GitOps ArgoCD, ESO/Vault, KEDA, mTLS & Release Final)

**Como acionar:**
Enviar o **Prompt G-C-C-D — Wave 4** (`Seção 3.5`).

### Sequência exata da Wave 4:
4. **`v5.0 Task 4` — Manifestos Declarativos GitOps em `gitops/argocd/`** (`tests/test_gitops_manifests.py`)
5. **`v5.0 Task 5` — Helm `ExternalSecret` (ESO/Vault) & `SealedSecret`** (`tests/test_helm_v5_policies.py` + `helm lint`)
6. **`v5.0 Task 6` — Helm `KEDA ScaledObject` (SLIs Prometheus) & `PeerAuthentication` STRICT mTLS**
7. **`v5.0 Task 7` — `.pre-commit-config.yaml`, `schemathesis`, Fix `ci.yml`, `SEC-008`, `verify_v5.0.sh` & Docs `v5.0.0`**

---

## Passo 6: Limpeza de Disco & Higiene Pós-Execução (`AGENTS.md` §3)

Ao concluir cada Wave no ambiente WSL local:
```bash
rm -rf .pytest_cache app/__pycache__ tests/__pycache__
pip cache purge 2>/dev/null || true
```
*(Regra de ouro: nunca instalar PyTorch sem `--index-url https://download.pytorch.org/whl/cpu`.)*
