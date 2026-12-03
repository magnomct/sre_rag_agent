# Arquitetura do SRE Production Lab (v4.1)

## Visão Geral

O **SRE Production Lab v4.1** evolui a plataforma corporativa de simulação SRE, engenharia de caos, observabilidade tridimensional e resposta autônoma a incidentes com **correlação causal de deploys ArgoCD**, **busca híbrida estratificada com tokenização técnica SRE (`pgvector` HNSW persistido em PostgreSQL)**, **máquina de estados Human-in-the-Loop (HITL)** e **loop contínuo de geração/re-indexação de Postmortems**, mantendo conformidade estrita com o perfil **Pod Security Standards (PSS) Restricted**.

---

## Diagrama da Arquitetura v4.1

```mermaid
graph TD
    User([SRE Operator / War Room UI]) -->|HTTP / SSE / HITL| Nginx[Proxy Reverso Nginx]
    Argo([ArgoCD Controller]) -->|Webhook HMAC-SHA256| Nginx
    Nginx -->|Reverse Proxy :8080| API[API FastAPI SRE RAG Engine v4.1]

    subgraph "Core Application & AI Engine (Pod Security Restricted)"
        API --> ArgoIngest[ArgoCD Ingestor & Change Store]
        API --> OODA[Agente SRE Autônomo - OODA + Correlator + HITL Gate]
        API --> Hybrid[Hybrid Vector Store: pgvector HNSW + Tech Tokenizer BM25 + FlashRank]
        API --> PMGen[Postmortem Generator + Continuous Re-index]
        API --> ChaosOrch[Real Chaos Orchestrator + Dead Man Switch 60s]
        API --> SLO[SLO & Error Budget Monitor]
        API --> OTel[OpenTelemetry SDK + Trace Context Injector]
    end

    subgraph "Data & Persistence Layer (backend_net / Internal)"
        Hybrid -->|pgvector HNSW document_chunks| PG[(PostgreSQL 15 + pgvector)]
        ArgoIngest -->|deployment_changes| PG
        OODA -->|agent_approvals HITL| PG
        API -->|Asyncpg Session & Cache| PG
        API -->|Key-Value & Incident State| Redis[(Redis 7)]
    end

    subgraph "Observability & Tracing Infrastructure"
        OTel -->|OTLP / gRPC :4317| Jaeger[Jaeger Tracing Collector]
        API -->|Metrics Scrape :8080| Prom[Prometheus Server]
        Prom -->|Recording Rules & Alerts| AM[Alertmanager]
        Prom -->|Dashboards| Grafana[Grafana Visualization]
    end

    subgraph "Chaos Fault Injection Targets"
        ChaosOrch -.->|cgroups v2 memory limit| CgroupMem[Kernel Memory Pressure / OOM]
        ChaosOrch -.->|CFS Quota / Period| CgroupCPU[CPU Throttling]
        ChaosOrch -.->|tc netem delay 200ms| Netem[Network Latency & Jitter]
    end
```

---

## Componentes da Arquitetura v4.1

### 1. Agente SRE Autônomo com Ciclo OODA (`app/agent/`)
- **Ciclo OODA (Observe, Orient, Decide, Act):**
  - **Observe (Observar):** Consulta métricas em tempo real no Prometheus (`query_prometheus`) e inspeciona eventos recentes de pods e nós no Kubernetes (`get_k8s_events`).
  - **Orient (Orientar):** Executa busca híbrida 3-stage no acervo de runbooks operacionais (`search_runbooks`) para correlacionar os sintomas com padrões conhecidos.
  - **Decide (Decidir):** Avalia os runbooks retornados, isola a provável causa raiz e seleciona o plano de mitigação ótimo.
  - **Act (Agir):** Executa ações corretivas (`execute_mitigation`), como escala de réplicas, reinicialização graciosa de pods em CrashLoop ou rollbacks, sob aprovação configurável (`auto_mitigate`).
- **Streaming de Telemetria:** Transmite cada estágio do raciocínio e execução ao vivo para o War Room via Server-Sent Events (SSE).

### 2. Motor de Busca Vetorial Híbrido 3-Stage (`app/rag/vector_store.py`)
- **Fase 1 (Recuperação Densa):** Busca por similaridade de cosseno usando `pgvector` com índice **HNSW** (`m=16`, `ef_construction=64`) para recall semântico profundo.
- **Fase 2 (Recuperação Esparsa):** Busca léxica com algoritmo **BM25Okapi** (`rank-bm25`), garantindo precisão em termos exatos como códigos de erro de contêiner (`exit code 137`), sinais do kernel (`SIGKILL`, `SIGTERM`) e nomes de anotações do Kubernetes.
- **Fase 3 (Fusão & Re-ranking):**
  - **Reciprocal Rank Fusion (RRF, $k=60$):** Combina as duas listas ordenadas de forma agnóstica à escala dos scores originais:
    $$RRF\_Score(d) = \sum_{m \in \{dense, sparse\}} rac{1}{60 + rank_m(d)}$$
  - **Cross-Encoder Re-ranking com FlashRank:** Reavalia os top $N$ documentos através de um modelo neural cross-encoder ultra-leve, garantindo ordenação precisa com sobretaxa de latência inferior a 15ms.
  - **Fallback Gracioso:** Opera automaticamente com o índice vetorial em memória (`sre_indexer`) caso o PostgreSQL ou pgvector estejam temporariamente indisponíveis.

### 3. Orquestrador de Chaos Engineering Real (`app/chaos_real.py`)
- **Injeção de Baixo Nível:**
  - **Pressão de Memória / OOM:** Manipulação direta de limites do cgroup v2 (`memory.max` / `memory.high`) simulando vazamentos e disparos do OOM Killer.
  - **CPU Throttling:** Ajuste fino do agendador CFS do Linux (`cpu.cfs_quota_us` / `cpu.cfs_period_us`) simulando contenção de processamento.
  - **Latência de Rede:** Emulação de atraso e jitter de pacotes utilizando `tc qdisc add dev eth0 root netem delay 200ms 40ms distribution normal`.
- **Dead Man's Switch Automático (60 Segundos):** Cada experimento inicia um temporizador assíncrono em background. Caso nenhuma intervenção manual ou reversão ocorra, o sistema restaura automaticamente os cgroups e qdiscs de rede para o estado padrão, prevenindo indisponibilidade permanente no cluster.

### 4. Observabilidade Tridimensional com OpenTelemetry & Jaeger (`app/telemetry.py`)
- **OpenTelemetry SDK:** TracerProvider configurado com recurso declarativo (`service.name=sre-rag-api`, `service.version=4.0`).
- **Instrumentação Automática:** Spans distribuídos gerados automaticamente para requisições FastAPI, transações assíncronas do PostgreSQL via `AsyncPGInstrumentor` e operações de cache com `RedisInstrumentor`.
- **Exportação OTLP/gRPC:** Spans são enviados via BatchSpanProcessor para o coletor Jaeger (`http://jaeger:4317`) com fallback silencioso para console em ambientes sem tracing.
- **Correlação Métrica-Log-Trace:** Processor dedicado no `structlog` (`inject_otel_context`) injeta `trace_id` e `span_id` em todos os eventos JSON estruturados, permitindo saltar de um log de erro diretamente para o rastreamento no Jaeger.

### 5. Monitoramento Dinâmico de SLO & Error Budget (`/api/v1/slo/error-budget`)
- **Cálculo em Tempo Real:** Avalia disponibilidade de 30 dias com base no target definido (e.g., 99.9% de uptime para rotas de saúde e consulta).
- **Consumo e Burn Rate:** Monitora percentual consumido e restante do Error Budget, emitindo alertas operacionais com status `healthy`, `warning` ou `critical`.

### 6. DevSecOps Corporativo & Pod Security Standards (PSS Restricted)
- **Deployment Helm:**
  - `readOnlyRootFilesystem: true` com volumes `emptyDir` efêmeros em `/tmp` e `/run`.
  - `runAsNonRoot: true` e `runAsUser: 10001`.
  - `allowPrivilegeEscalation: false`.
  - `capabilities.drop: ["ALL"]`.
  - `seccompProfile.type: RuntimeDefault`.
- **Zero-Trust NetworkPolicies:**
  - Isolamento estrito de tráfego ingress/egress.
  - A API só comunica com PostgreSQL na porta 5432, Redis na 6379, Jaeger na 4317 e CoreDNS na porta 53.
  - Banco de dados e cache rejeitam qualquer conexão externa à API.
- **Auditoria de Vulnerabilidades & Hardening:** Scan automatizado com Trivy e suíte de auditoria contínua `scripts/test_agent.py` (**11/11 testes PASS** incluindo `SEC-006` e `SEC-007`), garantindo ausência de CVEs conhecidas nas dependências pinadas, verificação HMAC-SHA256 em webhooks ArgoCD, política obrigatória HITL bloqueando `auto_mitigate=true`, limites perimetrais contra ReDoS no Nginx (`large_client_header_buffers`) e eliminação de superfícies de ataque órfãs (`langchain`).

### 7. Correlação ArgoCD & Gate HITL (`app/integrations/argocd.py`, `app/agent/correlator.py`, `app/agent/approval.py`)
- **Ingestão de Mudanças (`deployment_changes`):** Recebe eventos de sync/deploy via Webhook (`HMAC-SHA256` validado sobre payload bruto), poller opcional ArgoCD API ou endpoint de simulação, com fallback em memória protegido por ring buffer.
- **Correlação Causal (`correlate_changes_to_alert`):** Ranqueia deploys recentes combinando proximidade temporal, aderência de namespace/app, estado `Degraded` e matching léxico de diff/commit contra os sintomas — distinguindo regressões de release de picos orgânicos.
- **Aprovação Humana Persistente (`agent_approvals`):** Garante transição controlada (`pending_approval` → `approved` → `executed` / `rejected`) e bloqueia execução automática sempre que `require_human_approval=True` ou em produção, realimentando o índice híbrido via `generate_and_index_postmortem()`.

---

## Matriz de Endpoints da API v4.1

| Método | Endpoint | Descrição |
| :--- | :--- | :--- |
| `POST` | `/api/v1/agent/diagnose` | Aciona o ciclo OODA do Agente SRE com correlação ArgoCD e HITL Gate |
| `GET` | `/api/v1/agent/remediations` | Lista planos de remediação gerenciados pelo gate HITL |
| `POST` | `/api/v1/agent/remediations/{approval_id}/approve` | Aprova e executa uma mitigação pendente com auditoria |
| `POST` | `/api/v1/agent/remediations/{approval_id}/reject` | Rejeita uma mitigação proposta sem alterar o cluster |
| `POST` | `/api/v1/webhooks/argocd` | Recebe eventos de deploy ArgoCD com verificação HMAC-SHA256 |
| `GET` | `/api/v1/argocd/deployments` | Consulta mudanças recentes dentro da janela de correlação |
| `POST` | `/api/v1/argocd/simulate-deploy` | Emite um evento de deploy degradado para simulações no War Room |
| `POST` | `/api/v1/postmortems/generate` | Gera Postmortem Markdown e re-indexa no RAG Híbrido + BM25 |
| `GET` | `/api/v1/agent/stream` | Stream SSE em tempo real das etapas de raciocínio do Agente |
| `POST` | `/api/v1/chaos/real/cgroup-oom` | Injeta limite estrito de cgroup memory gerando pressão de OOM |
| `POST` | `/api/v1/chaos/real/cpu-throttle`| Injeta limitação agressiva no agendador CFS de CPU |
| `POST` | `/api/v1/chaos/real/latency` | Injeta latência e jitter de rede via `tc netem` |
| `POST` | `/api/v1/chaos/real/revert` | Reversão manual imediata de todos os experimentos ativos |
| `GET` | `/api/v1/chaos/real/active` | Lista experimentos de caos ativos e tempo restante do Dead Man's Switch |
| `GET` | `/api/v1/slo/error-budget` | Retorna métricas de disponibilidade e queima de Error Budget |
| `POST` | `/api/v1/query` | Consulta RAG assistida pelo motor de busca híbrida 3-stage |
| `GET` | `/api/v1/events/stream` | Stream SSE de métricas operacionais e eventos do laboratório |
| `GET` | `/health` | Health check resiliente com latência real e cache TTL de 5s |
