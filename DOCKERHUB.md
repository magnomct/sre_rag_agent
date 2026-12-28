# SRE RAG Agent — Enterprise Autonomous SRE Platform & Closed-Loop GitOps Lab (v5.0.1)

[![Docker Pulls](https://img.shields.io/docker/pulls/carlosmagnogcs/sre-rag-api)](https://hub.docker.com/r/carlosmagnogcs/sre-rag-api)
[![Version](https://img.shields.io/badge/version-5.0.1-blue)](https://hub.docker.com/r/carlosmagnogcs/sre-rag-api)
[![Image Size](https://img.shields.io/badge/image%20size-387%20MB%20(compressed)%20%2F%20~1.4%20GB-brightgreen)](https://hub.docker.com/r/carlosmagnogcs/sre-rag-api)
[![Well-Architected](https://img.shields.io/badge/Well--Architected-9.65%2F10-purple)](https://github.com/magnomct/sre_rag_agent)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**SRE RAG Agent v5.0** elevates the autonomous SRE platform to enterprise scale with **Closed-Loop Alertmanager Webhook Auto-Triage** (fingerprint storm deduplication + mandatory HITL gating), a **Pluggable LLM Reasoning Provider** (Ollama / OpenAI-compatible + `ALLOWED_MITIGATION_ACTIONS` anti-hallucination guardrail), **Multi-Worker Distributed SSE & Chaos State** via Redis Pub/Sub, **Declarative ArgoCD GitOps**, **External Secrets Operator (Vault/ESO) & SealedSecrets**, and **KEDA SLI Autoscaling + STRICT mTLS Zero-Trust Mesh**.

---

## 🚀 What's New in Version 5.0.1 (Helm/Mesh Hardening & Auto-Recovering Redis Circuit Breaker)

- 🌐 **Ingress & ACME HTTP-01 Mesh Compatibility**: Aligns `Ingress` backend to `sre-rag-api` (`spec.ingressClassName: nginx`, `renew-before: 720h`) and scopes Istio `PeerAuthentication` (`STRICT` mTLS) to `app.kubernetes.io/part-of: sre-rag-lab` pods so `cert-manager` HTTP-01 solver pods are never blocked.
- 📈 **KEDA 5xx Scale-Out Guard & Auto-Recovering Redis Pool**: Filters `status_code!~"5.."` in KEDA's `sre_rag_http_rps` trigger, replaces the permanent Redis disable latch in `RAGEngine` with a 30s cooldown circuit breaker (`REDIS_COOLDOWN_SECONDS=30`, `REDIS_MAX_CONNECTIONS=16`), and parameterizes `--maxclients`/`--timeout` on `sts/redis`.
- 🛡️ **Full StatefulSet PSS Restricted & Bounded `/tmp`**: Enforces `runAsNonRoot`, `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false`, and `drop: ["ALL"]` across `postgresql` and `redis` StatefulSets plus `emptyDir.sizeLimit: "256Mi"` and `ephemeral-storage` on `sre-rag-api` (Helm Chart `v0.5.1`).

## 🚀 What's New in Version 5.0

- 🔔 **Closed-Loop Alertmanager Auto-Triage**: Constant-time Bearer-authenticated `POST /api/v1/webhooks/alertmanager` deduplicates firing alerts by `fingerprint` via Redis `SET NX EX` (with in-memory fallback) and dispatches background OODA diagnosis strictly enforcing `auto_mitigate=False` (`pending_approval` HITL gate).
- 🧠 **Pluggable LLM Adapter & Action Guardrails**: Supports local **Ollama**, **OpenAI-compatible** APIs, and deterministic offline synthesis with `enforce_action_guardrail()` blocking hallucinated commands outside `ALLOWED_MITIGATION_ACTIONS` and falling back cleanly on timeouts.
- 📡 **Multi-Worker Distributed SSE & Chaos**: Fan-out across Uvicorn/Kubernetes replicas via Redis Pub/Sub (`sre:events:stream`) and distributed chaos tracking (`sre:chaos:active`) preserving the 60-second Dead Man's Switch.
- ♾️ **GitOps, ESO/Vault, KEDA & Zero-Trust mTLS**: Declarative ArgoCD `Application` + HMAC Notifications (`gitops/argocd/`), Helm templates for `ExternalSecret`, `SealedSecret`, KEDA `ScaledObject` (with automatic HPA mutual exclusion), Istio `PeerAuthentication` (`STRICT` mTLS), OpenAPI contract fuzzing, and `SEC-008` (**12/12 PASS** in `scripts/test_agent.py`).

## 🚀 Version 4.1 Highlights

- 🔗 **ArgoCD Change Correlation Engine**: HMAC-SHA256 webhook ingestion (`/api/v1/webhooks/argocd`), optional ArgoCD API poller, and lab simulator persisted to PostgreSQL (`deployment_changes`). The OODA loop correlates deployment windows, namespaces, and diff keywords before proposing rollbacks, preventing false positives on organic spikes.
- 🔎 **Technical SRE Tokenizer & Stratified Post-Mortem Search**: Preserves exact kernel/Kubernetes tokens (`exit_code=137`, pod names, hashes) in BM25Okapi alongside `pgvector` HNSW dense vectors (`document_chunks`) and FlashRank re-ranking, surfacing historical *"What worked last time"* sections from Post-Mortems.
- 🛡️ **Stateful HITL Approval Gate & Continuous Post-Mortem Loop**: Blocks `auto_mitigate=true` when `require_human_approval=True` or `ENVIRONMENT=production` (`agent_approvals`), provides War Room `[Approve & Execute]` / `[Reject]` controls, and exports/re-indexes Markdown Post-Mortems (`POST /api/v1/postmortems/generate`).
- 🔒 **DevSecOps `SEC-007` Continuous Audit**: Expands `scripts/test_agent.py` to 11/11 PASS checks enforcing HMAC 401 rejection, HITL bypass prevention, and rate-limited mutation routes, with 14/14 SRE-Eval scenarios (`100% Hit@K`, `1.000 MRR`, `85.2/100` Composite Score).

## 🚀 Version 4.0 Foundation

- 🤖 **Autonomous SRE Agent with OODA Loop**: Intelligent closed-loop incident responder cycling through *Observe, Orient, Decide, Act* with native asynchronous Tool Calling (`query_prometheus`, `get_k8s_events`, `search_runbooks`, `execute_mitigation`) and live SSE reasoning streams.
- 🔍 **3-Stage Hybrid Retrieval & Neural Re-ranking**: Dense vector search via PostgreSQL 15 + `pgvector` (HNSW cosine index) fused with sparse lexical BM25Okapi scoring using RRF (k=60) and re-ordered with **FlashRank Cross-Encoder** for sub-30ms precision.
- ⚡ **Real Chaos Engineering at Kernel Level**: Controlled fault injection targeting Linux cgroups (`cgroup-oom` via `stress-ng`, CFS `cpu-throttle`, and `tc netem` packet latency), governed by an automated **60-second Dead Man's Switch** safety harness.
- 🔭 **3D Observability with OpenTelemetry & Jaeger**: Distributed tracing spanning FastAPI, Asyncpg, and Redis with contextual injection of `trace_id` and `span_id` into structured JSON logs for instant alert-to-trace correlation.
- 📊 **Dynamic SLO & Error Budget Tracking**: Live evaluation of service availability, remaining budget, and burn rate via `/api/v1/slo/error-budget`.
- 🛡️ **Enterprise DevSecOps & PSS Restricted**: Adheres to Kubernetes Pod Security Standards `restricted` profile (`readOnlyRootFilesystem: true`, non-root execution under `appuser`, `drop: ["ALL"]` capabilities, `seccompProfile: RuntimeDefault`), perimeter ReDoS mitigation in Nginx, zero known CVEs across pinned dependencies (Jinja2 3.1.6, certifi, python-dotenv, Starlette, OpenTelemetry 1.45.1+), Zero-Trust NetworkPolicies, and 10 continuous compliance audits in `scripts/test_agent.py` (`SEC-006`).
- 💻 **Resilient War Room Terminal**: Web terminal for live incident remediation with immediate first-try resolution, recursion-free DOM scrolling, and native SRE diagnostic CLI simulations (`kubectl get pods`, `kubectl logs`, `df -h`).

---

## 🛠️ Complete Technology Stack (v5.0)

- **Backend & Async Core:** Python 3.12, FastAPI 0.115+, Uvicorn (`--workers 2`), Pydantic V2, SQLAlchemy 2.0 (`asyncpg`), Alembic, SSE-Starlette, SlowAPI, Tenacity
- **AI, Hybrid RAG & LLM Guardrails:** PyTorch (CPU-only), Sentence-Transformers (`all-MiniLM-L6-v2`), PostgreSQL 15 + `pgvector` (HNSW), BM25Okapi (`rank-bm25`), FlashRank Cross-Encoder, Ollama / OpenAI-compatible LLM Adapter
- **Distributed Messaging & Cache:** Redis 7 (Pub/Sub multi-worker SSE, chaos state sync, fingerprint deduplication)
- **Kubernetes, GitOps & Cloud IaC:** Kubernetes (Kind / OCI OKE), Helm 3 (`v0.5.1`), ArgoCD (`Application` & HMAC `Notifications`), KEDA (`ScaledObject` PromQL SLI autoscaling), Terraform (OCI), Docker Compose, Nginx
- **Zero-Trust Security & Secrets:** Istio (`PeerAuthentication` `STRICT` mTLS), External Secrets Operator (ESO / HashiCorp Vault / AWS SM), Bitnami SealedSecrets, Kubernetes PSS Restricted & `NetworkPolicies`
- **3D Observability & Quality:** Prometheus, Alertmanager (Closed-Loop Webhook), Grafana, OpenTelemetry (OTLP/gRPC), Jaeger, Structlog, Trivy, Bandit, Ruff, Pre-Commit, Pytest (84 tests + OpenAPI Contract Fuzzing)

---

## 🏷️ Available Image Tags

| Tag | Description | Digest |
|---|---|---|
| `carlosmagnogcs/sre-rag-api:5.0.1` | **Official v5.0.1 Release** (Helm/Mesh Hardening, KEDA 5xx Guard, StatefulSet PSS Restricted & Auto-Recovering Redis Circuit Breaker) | `sha256:786ceaf5...` |
| `carlosmagnogcs/sre-rag-api:5.0` | Previous v5.0.0 Release (Closed-Loop Alertmanager Triage, Pluggable LLM Guardrails, Redis Multi-Worker SSE, ESO/KEDA/mTLS) | `sha256:55535c0e...` |
| `carlosmagnogcs/sre-rag-api:4.1` | Previous v4.1.0 Release (ArgoCD Change Correlation, HITL Gate, Technical Tokenizer & Post-Mortem Boost) | `sha256:e4967d28...` |
| `carlosmagnogcs/sre-rag-api:4.0` | Previous v4.0.0 Release (Autonomous Agent, pgvector, Real Chaos, OpenTelemetry) | `sha256:5b094a17...` |
| `carlosmagnogcs/sre-rag-api:latest` | Current latest published production release (v5.0.1) | `sha256:786ceaf5...` |

---

## ⚡ Quick Start

### Option 1: Standalone Container

```bash
docker run -d \
  --name sre-rag-api \
  -p 8080:8080 \
  -e ENVIRONMENT=production \
  -e POSTGRES_HOST=postgresql \
  -e POSTGRES_PORT=5432 \
  -e POSTGRES_DB=sre_rag \
  -e POSTGRES_USER=sre_user \
  -e POSTGRES_PASSWORD=your_password \
  -e REDIS_HOST=redis \
  -e REDIS_PORT=6379 \
  carlosmagnogcs/sre-rag-api:5.0.1
```

### Option 2: Complete Local Stack (Docker Compose)

Clone the repository and spin up the full 5-container topology (FastAPI API, PostgreSQL pgvector, Redis, Jaeger Tracing, and Nginx Reverse Proxy):

```bash
git clone https://github.com/magnomct/sre_rag_agent.git
cd sre_rag_agent
docker compose up -d
```

Access the services:
- **Interactive SRE Dashboard & War Room**: `http://localhost:8000` or `http://localhost:80`
- **Jaeger Distributed Tracing UI**: `http://localhost:16686`
- **Direct FastAPI OpenAPI / Swagger**: `http://localhost:8080/docs`

---

## 🔍 Core Endpoints & Probes

| Endpoint | Method | Purpose |
|---|:---:|---|
| `/healthz` | `GET` | Kubernetes Liveness Probe (`{"status":"alive"}`) |
| `/ready` | `GET` | Kubernetes Readiness Probe (validates PostgreSQL & Redis latency) |
| `/startup` | `GET` | Kubernetes Startup Probe |
| `/metrics` | `GET` | Prometheus RED metrics (`http_requests_total`, latency histograms) |
| `/api/v1/slo/error-budget` | `GET` | Real-time SLO availability, budget consumption & burn rate |
| `/api/v1/agent/diagnose` | `POST` | Dispatches Autonomous SRE OODA Agent investigation with ArgoCD correlation, LLM guardrails & HITL Gate |
| `/api/v1/agent/remediations` | `GET` | Lists HITL remediation approval requests (`pending_approval` / `executed` / `rejected`) |
| `/api/v1/agent/remediations/{id}/approve` | `POST` | Approves and executes a gated HITL remediation plan |
| `/api/v1/agent/remediations/{id}/reject` | `POST` | Rejects a proposed remediation plan without cluster mutation |
| `/api/v1/webhooks/alertmanager` | `POST` | Receives Bearer-authenticated Alertmanager webhooks with fingerprint dedup & HITL OODA triage |
| `/api/v1/webhooks/argocd` | `POST` | Receives HMAC-SHA256 verified ArgoCD deployment events |
| `/api/v1/argocd/deployments` | `GET` | Queries recent ArgoCD deployment changes within correlation window |
| `/api/v1/postmortems/generate` | `POST` | Generates Markdown Post-Mortem and re-indexes it into Hybrid RAG |
| `/api/v1/events/stream` | `GET` | Server-Sent Events (SSE) telemetry & reasoning stream |
| `/api/v1/query` | `POST` | 3-Stage Hybrid RAG query (Dense + BM25 + FlashRank) |
| `/api/v1/chaos/real/active` | `GET` | Lists currently active kernel/cgroup chaos experiments |

---

## 🏛️ Well-Architected Compliance

The v5.0 architecture has been comprehensively self-assessed across all 6 pillars of the **Cloud Well-Architected Framework** with an average score of **9.65/10 (96.5%)**:
- **Operational Excellence:** 9.8 / 10
- **Security & DevSecOps:** 9.8 / 10
- **Reliability (SRE):** 9.9 / 10
- **Performance Efficiency:** 9.7 / 10
- **Cost Optimization:** 9.5 / 10
- **Sustainability:** 9.2 / 10

---

## 🔗 Repository & Documentation

- **GitHub Repository**: [https://github.com/magnomct/sre_rag_agent](https://github.com/magnomct/sre_rag_agent)
- **Author**: Carlos Magno Cordeiro ([@magnomct](https://github.com/magnomct))
- **License**: MIT License
