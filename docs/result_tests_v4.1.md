# Relatório de Execução de Testes Locais e Remotos — SRE RAG Agent v4.1.0

> **Data da Execução:** 2026-12-04  
> **Branch:** `main`  
> **Escopo Executado:** Baterias L1, L2, L3, L5, Varredura Trivy (`fs` e `image`) e preparação/ativação do CI Remoto (R1)

---

## 1. Resumo Executivo por Bateria

| Bateria | Escopo | Status | Observações Chave |
|---|---|---|---|
| **L1 — Offline / Regressão** | `scripts/verify_v4.1.sh`, `pytest`, `SEC-007`, `helm lint` | ✅ **PASS** | `verify_v4.1.sh` 11/11; `pytest` 66/66; `SRE-Eval` 14 casos (`85.2/100`, MRR `1.000`); `test_agent.py` 11/11; `helm lint` 0 erros |
| **L2 — Docker Compose (`pgvector`)** | `api` (`--workers 2`), `pgvector:pg15`, `redis:7-alpine`, `jaeger:1.57`, `nginx:alpine` | ✅ **PASS** | Extensão `vector 0.8.7`, 7 tabelas criadas (`document_chunks` + índice HNSW `m=16, ef_construction=64`), `backend_net` `Internal=true`, Jaeger registrando `sre-rag-api` |
| **L3 — Fluxos E2E Reais v4.1** | `/query`, ArgoCD simulator, OODA correlator, HITL `/approve`/`/reject`/`409`, Postmortem re-index, SSE ao vivo | ✅ **PASS** | `auto_mitigate=true` bloqueado como `pending_approval`; rollback orgânico evitado; Postmortem re-indexado (`150` chunks em `document_chunks`) e recuperado na consulta seguinte; SSE emitiu `argocd_deploy`, `agent_stream` e `approval_update` |
| **L4 — Browser DevTools (Chrome)** | Inspeção visual direta via `chrome_devtools` | ⚠️ **NÃO CONECTADO** | Porta 8000 do host ocupada por processo uvicorn de outro repositório (`/home/magno/ONE`); proxy testado na porta `8089` via HTTP/SSE e `DevToolsActivePort` do Chrome não estava habilitado. Cobertura funcional validada por E2E + SSE + `node -c` |
| **L5 — Cluster Kind + Helm PSS** | `kind` (`sre-rag`), Helm v0.4.0, PSS Restricted, NetworkPolicies, Chaos Real | ✅ **PASS** | 3 pods `1/1 Running` (`postgresql-0`, `redis-0`, `sre-rag-api`); 7 tabelas criadas; `/ready` 200; Chaos `CPU_CFS_THROTTLING` injetado e revertido |
| **Trivy Security Scan** | `trivy fs app/` e `trivy image sre_rag_agent-api:latest` | ✅ FS `0` / ⚠️ Image `5 HIGH` | `trivy fs app/` (`requirements.txt`): **0 CVEs HIGH/CRITICAL, 0 secrets**. Scan de imagem detectou `5 HIGH` Python (`jaraco.context 5.3.0`, `setuptools 78.1.0`, `starlette 0.52.1` x2, `wheel 0.45.1`) + CVEs sem fix upstream no `util-linux` do Debian 13.8 |
| **R1 — GitHub Actions CI** | `.github/workflows/ci.yml` + `.gitignore` | ⏸️ **ADIADO (Ignorado no Git)** | `ci.yml` atualizado e validado localmente (`ruff` crítico + `node -c`), mantido no `.gitignore` para ativação remota em etapa posterior |

---

## 2. Problemas Reais Encontrados e Corrigidos Durante os Testes

A execução com infraestrutura real em container (`--workers 2`) e cluster Kubernetes (Kind + PSS Restricted) revelou **5 defeitos reais** que não apareciam em testes unitários single-process:

1. **Race condition multi-worker em [app/database.py](../app/database.py):**  
   Dois workers Uvicorn executando `CREATE EXTENSION IF NOT EXISTS vector` e `Base.metadata.create_all` ao mesmo tempo provocavam `UniqueViolationError` no catálogo do PostgreSQL, impedindo a criação de `document_chunks`.  
   **Correção:** Serialização via advisory lock transacional (`pg_advisory_xact_lock`) para PostgreSQL em `_acquire_pg_xact_lock()`.
2. **Race condition de cache FlashRank em [app/rag/vector_store.py](../app/rag/vector_store.py):**  
   Dois workers baixavam e apagavam `/tmp/ms-marco-TinyBERT-L-2-v2.zip` concorrentemente (`FileNotFoundError`).  
   **Correção:** Lock exclusivo com `fcntl.flock` em `/tmp/.flashrank_init.lock` dentro de `_init_ranker()`.
3. **Path do Alembic dentro do container em [app/migrations/env.py](../app/migrations/env.py):**  
   Executar `alembic current` sem `PYTHONPATH=/app` falhava com `ModuleNotFoundError: No module named 'config'`.  
   **Correção:** Inserção automática de `APP_DIR` no `sys.path`.
4. **Tipo de `what_worked_last_time` no frontend em [app/static/js/modules/agent.js](../app/static/js/modules/agent.js):**  
   `/api/v1/agent/diagnose` retorna `what_worked_last_time` como `string`, mas `agent.js` assumia `Array` (omitindo o card e falhando `.map()` ao exportar Postmortem) e lia `updated.approver` em vez de `updated.approved_by`.  
   **Correção:** Helper `normalizeWhatWorked()` compatível com `string` e `Array`, e `updated.approved_by || updated.approver`.
5. **Conflito de Namespace & Limite de Memória no Helm Chart ([helm/sre-rag/templates/namespace.yaml](../helm/sre-rag/templates/namespace.yaml) e [helm/sre-rag/values.yaml](../helm/sre-rag/values.yaml)):**  
   - `helm upgrade --install --create-namespace` colidia com `templates/namespace.yaml` (`namespaces "sre-rag" already exists`). Corrigido condicionando o template a `{{- if .Values.global.createNamespace }}`.
   - Com 2 workers PyTorch/SentenceTransformer/FlashRank, `limits.memory: 512Mi` matava workers filhos durante startup no Kind; elevado para `requests.memory: 512Mi` / `limits.memory: 1024Mi`.

---

## 3. Evidências Principais Observadas

- **PostgreSQL (`document_chunks`, `deployment_changes`, `agent_approvals`):** `150` chunks persistidos após exportação de Postmortem; índice `"idx_document_chunks_hnsw" hnsw (embedding vector_cosine_ops) WITH (m='16', ef_construction='64')` ativo no Docker Compose e `7` relações criadas no pod `postgresql-0` do Kind.
- **SSE em tempo real via Nginx:** Eventos capturados na sequência `['connected', 'argocd_deploy', 'agent_stream', 'agent_stream', 'agent_stream', 'approval_update']`.
- **Jaeger Tracing UI:** Serviço `sre-rag-api` reportado em `/api/services` via OTLP gRPC (`jaeger:4317`).
- **Lint CI Pré-validado:** `ruff check --select=E9,F63,F7,F82 app/` retornou `All checks passed!`.
