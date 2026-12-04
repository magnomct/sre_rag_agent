# Plano de Testes e Validação do Ambiente (v4.1.0)

> **Versão Alvo:** SRE RAG Agent v4.1.0  
> **Ambiente Local:** Linux / WSL2 / Docker Engine + Docker Compose (`pgvector:pg15`, Redis 7, Nginx, Jaeger) / Cluster Kind + Helm v3  
> **Ambiente Remoto:** GitHub Actions CI (`ubuntu-latest`, `pgvector:pg16`, `redis:7.4-alpine`, Trivy, Helm, Buildx -> GHCR)

---

## 1. Pré-requisitos e Variáveis Realistas

| Serviço / Recurso | Configuração Real do Lab |
|---|---|
| **PostgreSQL + pgvector** | `pgvector/pgvector:pg15` (`POSTGRES_USER=sre_user`, `POSTGRES_DB=sre_rag`, rede interna `backend_net`) |
| **Tabelas v4.1** | `document_chunks` (`idx_document_chunks_hnsw` HNSW cosseno), `deployment_changes`, `agent_approvals`, além das tabelas v3.5 |
| **API FastAPI** | `sre-rag-api` (`--workers 2`, porta interna `8080`, Nginx proxy `:80` / `:8000`) |
| **Kubernetes (Kind / Helm)** | Secret `sre-rag-db-credentials` (`postgres-password`), `api.resources.limits.memory=1024Mi` para 2 workers PyTorch/FlashRank, PSS Restricted |

---

## 2. Roteiro Local (Baterias L1 a L5)

### L1 — Pré-voo Automatizado (Offline)
```bash
bash scripts/verify_v4.1.sh
helm lint helm/sre-rag/ && helm template sre-rag helm/sre-rag/ > /dev/null
PYTHONPATH=.:app ./app/.venv/bin/pytest tests/ -v
```

### L2 — Infraestrutura Docker Compose, `pgvector` HNSW & Jaeger
```bash
docker compose up -d --build
docker compose ps
docker network inspect sre_rag_backend_net --format '{{.Internal}}'   # Esperado: true
docker compose exec -T api curl -s http://localhost:8080/healthz
docker compose exec -T api curl -s http://localhost:8080/ready
docker compose exec -T api alembic current
docker compose exec -T postgres psql -U sre_user -d sre_rag -c "SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';"
docker compose exec -T postgres psql -U sre_user -d sre_rag -c "\d document_chunks"
```

### L3 — Fluxos Ponta a Ponta v4.1 (ArgoCD, Correlação OODA, HITL, Postmortem & SSE)
1. **Tokenizador Técnico & RAG:** `POST /api/v1/query` com `exit_code=137` / `OOMKilled`.
2. **Ingestão ArgoCD:** `POST /api/v1/argocd/simulate-deploy` (e `POST /api/v1/webhooks/argocd` com `X-ArgoCD-Signature` HMAC-SHA256 válida `202` vs inválida `401`).
3. **Correlação Causal + Gate HITL:** `POST /api/v1/agent/diagnose` com `auto_mitigate: true` deve retornar `status="pending_approval"`, `suspected_change.revision`, `what_worked_last_time` e `remediation.approval_id`. Em namespace orgânico sem deploy, não deve propor `argocd app rollback`.
4. **Transições HITL & Idempotência:** `POST /api/v1/agent/remediations/{id}/approve` -> `executed` (2ª chamada retorna HTTP `409`); `POST .../reject` -> `rejected`.
5. **Loop Contínuo de Postmortem:** `POST /api/v1/postmortems/generate` retorna HTTP `201` com `reindexed_chunks >= 1` e sincroniza `document_chunks` no Postgres + BM25.
6. **Stream SSE ao vivo:** `GET /api/v1/events/stream` emite `connected`, `argocd_deploy`, `agent_stream` (`OBSERVE`, `ORIENT`, `DECIDE`) e `approval_update`.

### L4 — War Room UI (Browser)
1. Abrir `/dashboard` (via `:8000` ou `:80`), aba War Room, DevTools sem erros JS.
2. Acionar **🚀 Investigar (OODA)** e validar timeline ao vivo, badge em `#agent-argocd-changes`, bloco *"O que deu certo na última vez"* e botões **Aprovar e Executar / Rejeitar / Exportar Postmortem** em `#agent-approval-box`.
3. No terminal `#terminal-input`, validar `Tab` (`argocd` -> `argocd app list`) e `ArrowUp`/`ArrowDown` com histórico persistido no `localStorage`.

### L5 — Kubernetes Local (Kind + Helm PSS Restricted + Chaos Real)
```bash
kind create cluster --name sre-rag
kind load docker-image sre_rag_agent-api:latest pgvector/pgvector:pg15 redis:7-alpine --name sre-rag
kubectl create namespace sre-rag
kubectl create secret generic sre-rag-db-credentials -n sre-rag --from-literal=postgres-password=sre_password
helm upgrade --install sre-rag ./helm/sre-rag/ --namespace sre-rag \
  --set api.image.repository=sre_rag_agent-api --set api.image.tag=latest --set api.image.pullPolicy=Never \
  --set api.replicaCount=1 --set api.autoscaling.enabled=false --set api.pdb.enabled=false \
  --set monitoring.serviceMonitor.enabled=false --set postgresql.image.repository=pgvector/pgvector \
  --set postgresql.image.tag=pg15 --set redis.image.tag=7-alpine --set ingress.enabled=false --wait
```
Validar `/healthz`, `/ready`, `/api/v1/agent/diagnose`, `/api/v1/chaos/real/cpu-throttle` + `/revert`, e `\dt` no pod `postgresql-0`.

---

## 3. Roteiro Remoto (GitHub Actions CI/CD, Trivy & Registries)
1. **R1 — CI Remoto (`.github/workflows/ci.yml`):**
   - Lint crítico Python (`ruff check --select=E9,F63,F7,F82 app/`) + `node -c` em todos os arquivos JS.
   - `alembic upgrade head` + `pytest tests/ -v` + `scripts/test_agent.py` contra `pgvector/pgvector:pg16` e `redis:7.4-alpine`.
   - `trivy fs` em `app/` (`CRITICAL,HIGH`, `exit-code: '1'`), `helm lint` + `helm template`, e build/push GHCR + scan Trivy na imagem.
2. **R2/R3 — Docker Hub & CD Remoto (`.github/workflows/cd.yml`):**
   - Opcional mediante secrets configurados (`KUBECONFIG` no environment `staging`, Docker Hub token quando publicar tag `:4.1`).
