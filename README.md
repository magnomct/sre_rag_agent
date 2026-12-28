# 🚨 SRE RAG Agent — Enterprise Autonomous SRE Platform & Closed-Loop GitOps Lab v5.0.1

[ 🇧🇷 Ler em Português ](#-versão-em-português) &nbsp;|&nbsp; [ 🇺🇸 Read in English ](#-english-version)

---

<a id="-versão-em-português"></a>
## 🇧🇷 Versão em Português

<p align="center">
  <img src="https://img.shields.io/badge/Language-Portugu%C3%AAs-blue?style=for-the-badge" alt="Idioma Português" />
  <img src="https://img.shields.io/badge/Version-v5.0.1-blue?style=for-the-badge" alt="Versão v5.0.1" />
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL_15-pgvector-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL pgvector" />
  <img src="https://img.shields.io/badge/Redis_7-Pub%2FSub-DC382D?style=for-the-badge&logo=redis&logoColor=white" alt="Redis 7" />
  <img src="https://img.shields.io/badge/PyTorch_CPU-Hybrid_RAG-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="PyTorch CPU" />
  <img src="https://img.shields.io/badge/Ollama-LLM_Guardrails-111827?style=for-the-badge&logo=ollama&logoColor=white" alt="Ollama LLM" />
  <img src="https://img.shields.io/badge/Docker-Nginx-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker & Nginx" />
  <img src="https://img.shields.io/badge/Kubernetes-Helm_3-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white" alt="Kubernetes & Helm" />
  <img src="https://img.shields.io/badge/ArgoCD-GitOps-EF7B4D?style=for-the-badge&logo=argo&logoColor=white" alt="ArgoCD GitOps" />
  <img src="https://img.shields.io/badge/Istio-STRICT_mTLS-466BB0?style=for-the-badge&logo=istio&logoColor=white" alt="Istio mTLS" />
  <img src="https://img.shields.io/badge/KEDA-SLI_Autoscaling-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white" alt="KEDA" />
  <img src="https://img.shields.io/badge/Vault_%26_ESO-SealedSecrets-FFEC6E?style=for-the-badge&logo=vault&logoColor=black" alt="Vault & ESO" />
  <img src="https://img.shields.io/badge/Terraform-OCI_OKE-844FBA?style=for-the-badge&logo=terraform&logoColor=white" alt="Terraform OCI" />
  <img src="https://img.shields.io/badge/Prometheus-Alertmanager-E6522C?style=for-the-badge&logo=prometheus&logoColor=white" alt="Prometheus & Alertmanager" />
  <img src="https://img.shields.io/badge/Grafana-Dashboards-F46800?style=for-the-badge&logo=grafana&logoColor=white" alt="Grafana" />
  <img src="https://img.shields.io/badge/OpenTelemetry-Jaeger-466BB0?style=for-the-badge&logo=opentelemetry&logoColor=white" alt="OpenTelemetry & Jaeger" />
  <img src="https://img.shields.io/badge/Trivy-DevSecOps-1904DA?style=for-the-badge&logo=aquasecurity&logoColor=white" alt="Trivy" />
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" alt="Licença MIT" />
</p>

> **Plataforma Enterprise de Engenharia de Confiabilidade (SRE) & Closed-Loop GitOps Lab (v5.0)**: Agente autônomo com ciclo OODA e aprovação Human-in-the-Loop (HITL), auto-triagem de alertas do Alertmanager, correlação causal de deploys ArgoCD, motor RAG Híbrido 3-Stage (`pgvector` HNSW + BM25 Técnico + FlashRank), adaptador LLM plugável (Ollama/OpenAI) com guardrails anti-alucinação, Chaos Engineering real no Kernel Linux (cgroups, CFS, `tc netem`), observabilidade tridimensional (Prometheus, Grafana, OpenTelemetry & Jaeger) e infraestrutura Zero-Trust (Helm PSS Restricted, Istio `STRICT` mTLS, KEDA, External Secrets/Vault, SealedSecrets e Terraform OCI).

---

## 🚀 Novidades da Versão v5.0.1 (Cold-Eyes SRE Audit, Helm/Mesh Hardening, KEDA 5xx Filter & Redis Circuit Breaker)
- **🌐 Correção de Roteamento Ingress & Renovação Preventiva ACME (`helm/sre-rag/templates/ingress.yaml`, `values-prod.yaml`)**: Alinhamento do `backend.service.name` com `sre-rag-api`, migração para `spec.ingressClassName: nginx`, definição explícita de `metadata.namespace` e janela preventiva `cert-manager.io/renew-before: "720h"` (30 dias) em produção.
- **🔒 Escopo Seletivo no Istio `STRICT` mTLS (`helm/sre-rag/templates/peer-authentication.yaml`)**: Restrição de `PeerAuthentication` por `selector.matchLabels` (`app.kubernetes.io/part-of: sre-rag-lab`), mantendo criptografia mútua estrita entre API, PostgreSQL e Redis sem bloquear pods efêmeros `cm-acme-http-solver-*` de validação HTTP-01 do `cert-manager`.
- **📈 Filtro Anti-Amplificação HTTP 5xx no KEDA (`helm/sre-rag/templates/keda-scaledobject.yaml`)**: Inclusão de `status_code!~"5.."` na query PromQL `sre_rag_http_rps`, impedindo que respostas rápidas de erro HTTP 500 disparem scale-out em cascata contra dependências saturadas.
- **🔄 Circuit Breaker com Auto-Recuperação no Redis & Limites de Conexão (`app/rag/engine.py`, `app/config.py`, `redis-statefulset.yaml`)**: Substituição do latch permanente `_redis_disabled` por circuit breaker com cooldown configurável (`REDIS_COOLDOWN_SECONDS=30`) e pool limitado por worker (`REDIS_MAX_CONNECTIONS=16`), aliado à parametrização de `--maxclients`, `--timeout` e autenticação opcional via `sre-rag-app-secrets` no `sts/redis`.
- **🛡️ PSS Restricted Completo nos StatefulSets & Cotas Efêmeras (`postgresql-statefulset.yaml`, `redis-statefulset.yaml`, `api-deployment.yaml`)**: Adição de `runAsNonRoot: true`, `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false` e `drop: ["ALL"]` em `postgresql` e `redis`, além de `emptyDir.sizeLimit: "256Mi"` em `/tmp` e `ephemeral-storage` na API + revisão GitOps dos runbooks operacionais (`docs/runbooks/`).

## 🚀 Novidades da Versão v5.0 (Closed-Loop GitOps, Alertmanager Auto-Triage, Pluggable LLM Guardrails, ESO/Vault, KEDA & Zero-Trust mTLS)
- **🔔 Triagem Closed-Loop do Alertmanager com Deduplicação & HITL (`app/integrations/alertmanager.py`)**: Receptor `POST /api/v1/webhooks/alertmanager` autenticado via Bearer Token (`hmac.compare_digest` em tempo constante), deduplicação de tempestades de alertas por `fingerprint` (`SET NX EX` no Redis + TTL em memória), limpeza automática em eventos `resolved` e disparo assíncrono do ciclo OODA forçando **`auto_mitigate=False`** (invariância estrita do gate Human-in-the-Loop).
- **🧠 Adaptador LLM Plugável com Guardrail Anti-Alucinação (`app/agent/llm_provider.py`)**: Suporte nativo a **Ollama** local (`llama3.2` / `qwen2.5`), APIs **OpenAI-compatible** e modo determinístico offline, protegido por `enforce_action_guardrail()` que valida ações sugeridas contra `ALLOWED_MITIGATION_ACTIONS` e faz fallback determinístico seguro em timeouts ou JSON malformado.
- **📡 Multi-Worker SSE & Chaos State Distribuído via Redis Pub/Sub (`app/events.py`, `app/chaos_real.py`)**: Fan-out inter-processos no canal `sre:events:stream` e sincronização de experimentos ativos no hash `sre:chaos:active` (mantendo o Dead Man's Switch de 60s), permitindo escalar Uvicorn/Kubernetes com múltiplas réplicas sem perda de eventos no War Room.
- **♾️ GitOps Declarativo ArgoCD & Gestão Corporativa de Segredos (`gitops/argocd/`, `helm/sre-rag/templates/`)**: Manifesto declarativo ArgoCD `Application` (`selfHeal`, `prune`), `argocd-notifications-cm` autenticado por HMAC-SHA256, templates **External Secrets Operator (ESO / HashiCorp Vault / AWS SM)** e **Bitnami SealedSecrets**, eliminando segredos em texto plano de `values-prod.yaml`.
- **📈 Autoscaling Orientado a SLIs com KEDA & Service Mesh STRICT mTLS**: Template `ScaledObject` do **KEDA** escalando pods diretamente por métricas PromQL de taxa de requisições e latência P95 (com exclusão mútua automática do HPA nativo para evitar *thrashing*), aliado a `PeerAuthentication` Istio (`mtls.mode: STRICT`) e `NetworkPolicies` Zero-Trust.
- **🛡️ Testes de Contrato OpenAPI, Pre-Commit & Auditoria `SEC-008`**: Suíte de fuzzing/contrato OpenAPI 3.x (`tests/test_openapi_contract.py`), hooks `.pre-commit-config.yaml` (`ruff`, `bandit`, `detect-private-key`, `node -c`) e expansão do `scripts/test_agent.py` para **12/12 verificações PASS** (`SEC-008`) + `scripts/verify_v5.0.sh`.

## 🚀 Histórico da Versão v4.1 (ArgoCD Change Correlation, Tokenizer Técnico SRE, Postmortem Boost & HITL Gate)
- **🔗 Correlação Causal Alerta ↔ Mudança ArgoCD (`app/integrations/argocd.py`, `app/agent/correlator.py`)**: Ingestor de eventos de deploy do ArgoCD (Webhook com assinatura HMAC-SHA256 verificada antes do parsing JSON, API/CRD Poller opcional e Simulador de Lab) persistidos em PostgreSQL (`deployment_changes` + fallback em memória). Na fase `OBSERVE`/`DECIDE` do ciclo OODA, o motor temporal e de diff cruza janelas recentes, namespace e tokens técnicos para ranquear `suspected_change` sem gerar falsos rollbacks em spikes orgânicos.
- **🔎 Tokenizador Técnico SRE & Recuperação Estratificada de Postmortems (`app/rag/tokenizer.py`, `app/rag/vector_store.py`)**: Substituição do `.split()` ingênuo no BM25Okapi por `tokenize_technical()`, preservando tokens exatos (`exit_code=137`, pod names, hashes SHA e códigos de erro), combinado à busca estratificada `hybrid_search_stratified()` e persistência HNSW real em `pgvector` (`document_chunks`), expondo *"O que deu certo na última vez"* a partir dos Postmortems indexados.
- **🛡️ Máquina de Estados HITL & Continuous Postmortem Loop (`app/agent/approval.py`, `app/rag/postmortem_generator.py`)**: Política estrita `require_human_approval=True` bloqueando `auto_mitigate=true` via registros persistentes em `agent_approvals` (`pending_approval` → `approved` → `executed` ou `rejected`), controles de War Room no `agent.js` (`[Aprovar e Executar]` / `[Rejeitar]` / `[Exportar Postmortem]`) e re-indexação imediata de novos Postmortems no índice Híbrido + BM25.
- **💻 Stream OODA SSE Reparado & UX de Terminal ESM**: Correção dos listeners `agent_stream`, `argocd_deploy`, `approval_update` e `postmortem_generated` em `sse.js`, badges de deploy suspeito no War Room e histórico persistido (`localStorage` via `ArrowUp`/`ArrowDown`) + autocompletar `Tab` em `terminal.js`.
- **🛡️ Auditoria `SEC-007` & Script `verify_v4.1.sh`**: Expansão de `scripts/test_agent.py` para **11/11 verificações PASS** cobrindo HMAC HTTP 401, bloqueio HITL e rate limits (`@limiter`), além de **14 cenários no SRE-Eval** (`85.2/100`).

## 🚀 Histórico da Versão v4.0 (Agente SRE OODA, Busca Híbrida pgvector, Chaos Real & OpenTelemetry)
- **🤖 Agente SRE Autônomo com Ciclo OODA**: Agente inteligente com raciocínio closed-loop nos 4 estágios (*Observe, Orient, Decide, Act*), com Tool Calling nativo (`query_prometheus`, `get_k8s_events`, `search_runbooks`, `execute_mitigation`) e streaming de telemetria ao vivo via Server-Sent Events (SSE).
- **🔍 Motor de Busca Híbrida 3-Stage**: Combinação de embeddings densos com pgvector (índice HNSW), busca léxica esparsa BM25Okapi, fusão por Reciprocal Rank Fusion com RRF (k=60) e re-ranking semântico neural com FlashRank cross-encoder, elevando a precisão na recuperação de runbooks técnicos e códigos de erro de baixo nível.
- **⚡ Chaos Engineering Real no Kernel & Kubernetes**: Injeção real de pressão de cgroup memory limit, CFS CPU throttling e emulação de latência de rede com `tc netem`, orquestrado com **Dead Man's Switch automático de 60 segundos** para garantir recuperação determinística sem intervenção humana.
- **🔭 Observabilidade Tridimensional com OpenTelemetry & Jaeger**: Rastreamento distribuído ponta a ponta com instrumentação do FastAPI, Asyncpg e Redis via SDK OpenTelemetry, exportação OTLP/gRPC para Jaeger e correlação automática de `trace_id` e `span_id` no structlog.
- **📊 Monitoramento Dinâmico de SLO & Error Budget**: Cálculo em tempo real de disponibilidade, consumo e burn rate de Error Budget no endpoint `/api/v1/slo/error-budget` com alertas preditivos.
- **🛡️ DevSecOps Corporativo & Pod Security Standards (PSS Restricted)**: Hardening com `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, drop de todas as capabilities do Linux, perfil `seccompProfile: RuntimeDefault`, mitigação de ReDoS perimetral no Nginx (`large_client_header_buffers`), dependências sem CVEs conhecidas (Jinja2 3.1.6, certifi, python-dotenv, Starlette DoS mitigado, OTel 1.45.1+), eliminação de superfície de ataque órfã (`langchain`), isolamento Zero-Trust com NetworkPolicies estritas e 10 testes de conformidade contínua no `test_agent.py` (`SEC-006`).

## 🚀 Histórico da Versão v3.5 (Persistência Relacional, SSE & Frontend Modular)
- **🏛️ Persistência Relacional com PostgreSQL & Alembic**: Migração do estado em memória (`history_db`, simulações ativas de incidentes e eventos do Chaos Monkey) para tabelas persistentes no PostgreSQL via `SQLAlchemy 2.0` assíncrono (`asyncpg`) e migrações declarativas controladas por `Alembic`, com fallback gracioso em memória caso o banco esteja inacessível.
- **⚡ Server-Sent Events (SSE) em Tempo Real**: Substituição do polling HTTP periódico (`setInterval`) por streaming unidirecional em tempo real via endpoint `/api/v1/events/stream` com heartbeat periódico de 15s.
- **🧩 Modularização do Frontend (ES Modules - ESM)**: Decomposição do monólito `dashboard.js` (2.300+ linhas) em 6 submódulos limpos (`api.js`, `sse.js`, `incidents.js`, `chaos.js`, `terminal.js`, `charts.js`) orquestrados pelo entry point `app.js` via `<script type="module">`.
- **🛡️ Agente Autônomo de Auditoria e Testes**: Criação do `scripts/test_agent.py` (`make test-audit`), executando auditorias contínuas de segurança (CSP, HSTS, Rate Limiting, CORS, Anti-Leak) e benchmarks de performance com geração automatizada de relatórios em `docs/SECURITY_PERF_TEST_REPORT.md`.
- **🧪 Suíte de Testes E2E com Playwright**: Implementação de testes automatizados ponta a ponta (`tests/e2e/test_dashboard_e2e.py`) validando renderização, streaming SSE, jornada completa de incidentes e switch do Chaos Monkey.

## 🚀 Histórico da Versão v3.4
- **🛡️ Pydantic V2 ConfigDict**: Migração completa para `SettingsConfigDict` eliminando todos os warnings de depreciação na inicialização das configurações.
- **⚡ Health Check com Cache TTL & Latência Real**: Proteção contra connection storms causados por probes de liveness/readiness via cache TTL de 5s, com medição precisa de latência para PostgreSQL e Redis.
- **🚀 Embeddings Assíncronos**: Desacoplamento da inferência de embeddings do SentenceTransformer via `asyncio.to_thread`, liberando o event loop do FastAPI sob alta concorrência.
- **🗜️ Compressão GZip Transparente**: Middleware GZip ativo para respostas HTTP maiores que 1KB e compressão de assets estáticos otimizada no proxy Nginx.
- **🔒 Defesa em Profundidade & Segurança HTTP**: Injeção automática de Security Headers (CSP, HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy), CORS restrito por ambiente e Rate Limiting defensivo com `slowapi`.

## 🚀 Histórico da Versão v3.3
- **🔥 Catálogo Expandido com 16 Cenários de Produção**: Dobramos o acervo para **16 cenários reais e balanceados**, distribuídos uniformemente em 4 níveis (4 Fácil, 4 Médio, 4 Difícil, 4 Extremo), cobrindo os 8 pilares vitais de confiabilidade (Disponibilidade, Latência, Recursos & Cgroups, Confiabilidade & Probes, Redes & DNS, Armazenamento & PVCs, Segurança & TLS, e Concorrência de Banco de Dados).
- **📖 Runbooks Estruturados em 5 Fases**: O botão `📖 Revisão` no terminal e a vitrine de cenários agora abrem um **Modal de Passo a Passo Interativo (`#runbook-modal`)** guiando o operador pelas 5 fases consagradas de incidentes: *1. Triagem & Alertas*, *2. Diagnóstico & Inspeção*, *3. Mitigação Imediata*, *4. Causa Raiz & Correção Permanente* e *5. Prevenção & Pós-Morte*.
- **📚 Nova Aba "Conceitos SRE" (`#concepts`)**: Um portal de conhecimento arquitetural profundo integrado aos 16 cenários, dissecando mecanismos de baixo nível do Kernel Linux (cgroups, CFS scheduler throttling, OOM killer `oom_score_adj`, page cache, TCP sockets, epoll) e do Kubernetes Control Plane, com busca instantânea e atalho "Praticar no War Room".
- **🎯 Vitrine de Cenários na Tela Principal**: Grade interativa de cards na aba de simulação com filtros rápidos por nível de dificuldade, componentes e atalhos rápidos para abrir o passo a passo ou simular diretamente.
- **📐 Layout Confinado & Rolagem Resiliente**: Reengenharia da camada de apresentação com Flexbox de contenção estrita (`height: 0; min-height: 0`), garantindo rolagem vertical suave independente em todas as abas, barras de rolagem ergonômicas, isolamento total contra colisão com o rodapé fixo e suporte responsivo a redimensionamentos contínuos de janela.

## 🚀 Histórico da Versão v3.2
- **⚡ Otimização Extrema de Imagens Docker**: Multi-stage build com wheel oficial CPU-only do PyTorch (`--index-url https://download.pytorch.org/whl/cpu`), descarte de binários CUDA da NVIDIA, supressão de bytecode (`PYTHONDONTWRITEBYTECODE=1`), e limpeza de caches na etapa de compilação. Redução de **mais de 70%** no tamanho da imagem (de ~3.5GB para ~800MB).
- **🛡️ Isolamento de Redes no Docker Compose**: Separação estrita em duas redes Docker dedicadas: `proxy_net` (pública para Nginx e API) e `backend_net` (`internal: true` para comunicação interna entre API, PostgreSQL e Redis). Nenhuma porta de banco de dados é exposta no host.
- **💻 War Room (Terminal Interativo Seguro)**: Resolução de incidentes via comandos simulados (`kubectl`, `helm`, etc.) validados estritamente no backend, sem risco de RCE no SO hospedeiro.
- **🎯 4 Níveis de Dificuldade & Zero-Repetição**: Categorização em Fácil, Médio, Difícil e Extremo com filtragem inteligente por histórico local para evitar repetição consecutiva de cenários.
- **📑 Navegação por Abas & Modo Claro Suave**: Abas isoladas para Simulação (Quiz), War Room (Terminal) e Métricas & Histórico, com paleta de cores soft pastel para o tema claro.

---

## 📑 Sumário

- [Visão Geral & Novas Features](#-visão-geral--novas-features)
- [Stack Tecnológico Completo (v5.0)](#️-stack-tecnológico-completo-v50)
- [Arquitetura do Sistema](#-arquitetura-do-sistema-v50)
- [Fluxo de Resposta a Incidentes (MTTD & MTTR)](#-fluxo-de-resposta-a-incidentes-mttd--mttr)
- [Chaos Monkey & Trilha de Auditoria](#-chaos-monkey--trilha-de-auditoria)
- [Motor de Busca Vetorial RAG](#-motor-de-busca-vetorial-rag)
- [Framework de Avaliação SRE](#-framework-de-avaliação-sre)
- [Estrutura do Repositório](#-estrutura-do-repositório)
- [Guia Rápido (Quick Start)](#-guia-rápido-quick-start)
- [SLIs, SLOs & Observabilidade](#-slis-slos--observabilidade)
- [Segurança & Ambientes](#-segurança--ambientes)
- [Avaliação Well-Architected Framework](#-avaliação-well-architected-framework)
- [Autor & Licença](#-autor--licença)

---

## 🌟 Visão Geral & Novas Features

Este projeto evoluiu de um protótipo para um **Laboratório de Engenharia SRE de Padrão Google**:

1. **🎯 Painel Interativo de Simulação de Incidentes (`/dashboard`)**:
   - 16 cenários realistas de falha em Kubernetes distribuídos em 4 dificuldades (Fácil, Médio, Difícil, Extremo) cobrindo 8 pilares da confiabilidade.
   - Embaralhamento aleatório das opções de solução a cada simulação, impedindo respostas mecânicas.
   - Cálculo e exibição em tempo real de KPIs: **MTTD Médio**, **MTTR Médio**, **Taxa de Assertividade** e gráficos SVG de tendências.

2. **🐒 Chaos Monkey & Auditoria de Resiliência (`app/chaos.py`)**:
   - Injeção controlada de erros `HTTP 500` no workload de inferência.
   - **Isolamento do Plano de Controle**: O Dashboard, health checks (`/healthz`, `/ready`), métricas Prometheus e endpoints de controle permanecem 100% disponíveis.
   - **Sessões Rastreadas**: Cada janela de teste armazena timestamp de início/fim, duração precisa em segundos e contagem de falhas por endpoint.
   - **Terminal SRE de Auditoria em Tempo Real**: Interface estilo macOS no dashboard com stream ao vivo de logs coloridos (`[ATIVADO]`, `[500 INJETADO]`, `[DESATIVADO]`).
   - Métricas Prometheus dedicadas (`sre_rag_chaos_injections_total`, `sre_rag_chaos_active`).

3. **🧠 Motor RAG Híbrido 3-Stage com Embeddings Reais (`app/rag/`)**:
   - Embeddings densos reais com `sentence-transformers` (`all-MiniLM-L6-v2`, 384 dimensões) persistidos em `pgvector` HNSW + busca léxica `BM25Okapi` com tokenizador técnico (`tokenize_technical`) + re-ranking neural **FlashRank**.
   - Indexador de seções hierárquicas em markdown com cache local persistido em disco (`index_store.json`, 141+ chunks) e busca estratificada destacando *"O que deu certo na última vez"*.
   - **16 Runbooks completos** de padrão Google SRE (`docs/runbooks/`), Postmortems históricos (`docs/postmortems/`) com Análise de 5 Porquês e gerador contínuo de Postmortems com re-indexação automática (`/api/v1/postmortems/generate`).
   - Fallback offline transparente: consultas executam em ~20ms mesmo sem conectividade com PostgreSQL ou Redis local.

4. **📈 Framework de Avaliação Automatizada (`tests/eval/`)**:
   - Dataset de benchmark expandido com **14 casos de teste** de verdade-terrestre (`benchmark_dataset.json`), incluindo cenários de regressão ArgoCD e sinais do kernel (`exit_code=137`).
   - Avaliador matemático alcançando **Hit Rate@K** (`100.0%`), **MRR** (`1.000`), **Context Precision** (`80.0%`), **Safety Score** (`100.0%`) e **Composite Score** (`85.2/100`).
   - Geração automática de relatório analítico em [`docs/eval-report.md`](docs/eval-report.md).

5. **🛡️ Endurecimento de Segurança & Swagger Gating**:
   - Documentação Swagger/OpenAPI ativa exclusivamente em ambiente de desenvolvimento/teste (`ENVIRONMENT=development`).
   - Em produção (`ENVIRONMENT=production`), o Swagger é desativado nativamente (`docs_url=None, redoc_url=None, openapi_url=None`) para prevenir reconhecimento de superfície de ataque e enumeração de rotas.
   - Remoção de links públicos ao Swagger na interface principal em consonância com as melhores práticas de DevSecOps.

6. **📑 Navegação por Abas & Hub Conceitual (v3.3)**:
   - 4 abas especializadas: `🎯 Simulação (Quiz & Vitrine)`, `💻 War Room (Terminal Seguro)`, `📊 Histórico & Métricas`, e `📚 Conceitos SRE (Base Teórica e Kernel)`.
   - Roteamento nativo por URL hash (`#simulation`, `#warroom`, `#history`, `#concepts`) com alternância instantânea.
   - Roteamento por hash (`#simulation` / `#history`) com persistência imediata e alternância sem recarregamento de página.
   - Escala tipográfica modernizada (v3.2) com badges expandidos, contraste balanceado e correção de overflow no gráfico de MTTR.

7. **🌐 Suporte Bilíngue Nativo (pt-BR / en-US)**:
   - Seletor de idiomas dinâmico com persistência em `localStorage`.
   - Cobertura completa de traduções: 16 cenários de incidentes, sintomas, diagnósticos de IA, opções de mitigação, estados do Chaos Monkey e relatórios postmortem.

---

## 🛠️ Stack Tecnológico Completo (v5.0)

| Camada / Domínio | Tecnologias Utilizadas | Papel na Arquitetura & Onde Está no Projeto |
| :--- | :--- | :--- |
| **Backend & Runtime Assíncrono** | **Python 3.12**, **FastAPI 0.115+**, **Uvicorn** (`--workers 2`), **Pydantic V2**, **SSE-Starlette**, **HTTPX**, **Tenacity**, **SlowAPI**, **Jinja2** | Motor ASGI de alta concorrência, streaming SSE em tempo real, rate limiting defensivo, retries exponenciais e validação estrita (`app/main.py`, `app/config.py`). |
| **IA, RAG Híbrido 3-Stage & LLM** | **PyTorch (CPU-only)**, **Sentence-Transformers** (`all-MiniLM-L6-v2`), **pgvector** (HNSW), **BM25Okapi** (`rank-bm25`), **FlashRank** (Cross-Encoder), **Ollama** / **OpenAI-compatible API** | Busca híbrida densa + léxica técnica (`exit_code=137`) com fusão RRF (k=60), re-ranking neural e síntese LLM protegida por `ALLOWED_MITIGATION_ACTIONS` (`app/rag/`, `app/agent/llm_provider.py`). |
| **Persistência & Mensageria** | **PostgreSQL 15** (`pgvector`), **SQLAlchemy 2.0 Async** (`asyncpg`), **Alembic**, **Redis 7** (Cache, Pub/Sub & Locks) | Persistência relacional e vetorial (`document_chunks`, `deployment_changes`, `agent_approvals`), migrações declarativas, fan-out SSE multi-worker (`sre:events:stream`) e deduplicação (`app/database.py`, `app/events.py`). |
| **Kubernetes, GitOps & Cloud IaC** | **Kubernetes** (Kind / OCI OKE), **Helm 3** (Chart `v0.5.1`), **ArgoCD** (`Application` & `Notifications`), **KEDA** (`ScaledObject`), **Terraform** (Oracle Cloud - OCI), **Docker Compose**, **Nginx** | Orquestração containerizada, GitOps declarativo com webhook HMAC-SHA256, autoscaling orientado a SLIs PromQL (com exclusão mútua do HPA e filtro anti-5xx), proxy reverso anti-ReDoS e IaC cloud (`helm/sre-rag/`, `gitops/argocd/`, `terraform-oci/`, `docker/`). |
| **Segurança Zero-Trust & Segredos** | **Istio Service Mesh** (`PeerAuthentication` `STRICT` mTLS), **External Secrets Operator (ESO)**, **HashiCorp Vault / AWS Secrets Manager**, **Bitnami SealedSecrets**, **K8s PSS Restricted & NetworkPolicies** | Criptografia mútua entre pods (`peer-authentication.yaml`), zero segredos em texto plano em produção (`external-secret.yaml`, `sealed-secret.yaml`), filesystem read-only, `seccompProfile: RuntimeDefault` e isolamento L3/L4 (`network-policies.yaml`). |
| **Observabilidade Tridimensional** | **Prometheus** (RED/USE & Recording Rules), **Alertmanager** (Closed-Loop Webhook), **Grafana**, **OpenTelemetry SDK** (OTLP/gRPC), **Jaeger**, **Structlog** | Métricas de SLIs/Error Budget, roteamento automático de alertas críticos de Burn Rate, dashboards visuais, spans distribuídos (FastAPI/Asyncpg/Redis) e logs JSON correlacionados por `trace_id`/`span_id` (`monitoring/`, `app/telemetry.py`). |
| **Chaos Engineering & Frontend** | **Linux Kernel cgroups v2**, **CFS CPU Scheduler**, **iproute2 `tc netem`**, **JavaScript ES Modules (ESM)**, **HTML5 / CSS3 Flexbox** | Injeção real de OOM, throttling de CPU e latência de rede com Dead Man's Switch de 60s (`app/chaos_real.py`), operados pelo War Room modular sem frameworks pesados (`app/static/js/modules/`). |
| **Qualidade, DevSecOps & Supply Chain** | **Pytest** (82 testes), **Schemathesis / OpenAPI Fuzzing**, **Trivy** (FS & Image Scan), **Ruff**, **Bandit**, **Pre-Commit**, **Node.js** (`node -c`), **ReportLab** (`tests.pdf`) | Testes unitários/E2E/contrato, varredura de CVEs e segredos, agente contínuo `scripts/test_agent.py` (`SEC-001`..`SEC-008`, 12/12 PASS) e gate `scripts/verify_v5.0.sh` (`.pre-commit-config.yaml`, `tests/`). |

---

## 🏗️ Arquitetura do Sistema (v5.0)

O diagrama abaixo ilustra o ecossistema completo da **versão 5.0**, integrando triagem closed-loop do Alertmanager, GitOps declarativo com ArgoCD, adaptador LLM com guardrails determinísticos, barramento SSE distribuído via Redis Pub/Sub, External Secrets Operator (ESO/Vault), autoscaling KEDA por SLIs e mTLS estrito:

```mermaid
flowchart TB
    subgraph Client ["Clientes, GitOps & Operadores SRE"]
        Browser["SRE Dashboard & Quiz (Navegador)"]
        WarRoom["War Room: Multi-Worker SSE + HITL"]
        ArgoCD["ArgoCD GitOps & Notifications HMAC"]
        Operator["Operador SRE (curl / CLI)"]
    end

    subgraph Edge ["Borda & Zero-Trust Mesh (proxy_net / STRICT mTLS)"]
        Nginx["Nginx Reverse Proxy (:80)<br/>GZip + Anti-ReDoS Buffers"]
        KEDA["KEDA ScaledObject / ESO Vault<br/>SLI PromQL Scaling & ExternalSecrets"]
    end

    subgraph CoreApp ["Pods SRE RAG v5.0 (Multi-Worker, PSS Restricted)"]
        FastAPI["FastAPI Core Engine (:8080)"]
        AMIngest["Alertmanager Webhook Handler<br/>Bearer Auth + Fingerprint Dedup + HITL"]
        ArgoIngest["ArgoCD Ingestor & Change Store<br/>Webhook HMAC-SHA256 + Simulator"]
        AgentOODA["Agente SRE Autônomo (OODA)<br/>Correlator + HITL Approval Gate"]
        LLMAdapter["Pluggable LLM Provider<br/>Ollama / OpenAI + Action Whitelist Guardrail"]
        HybridRAG["Hybrid Vector Store<br/>pgvector HNSW + Tokenizer BM25 + FlashRank"]
        PMGen["Continuous Postmortem Generator<br/>Markdown Export + Re-index"]
        ChaosReal["Distributed Chaos Orchestrator<br/>Kernel cgroups, CFS, tc netem + Dead Man 60s"]
        SLOEngine["SLO & Error Budget Monitor<br/>Disponibilidade 30d & Burn Rate"]
        OTelSDK["OpenTelemetry SDK<br/>FastAPI, Asyncpg, Redis + Structlog"]
    end

    subgraph DataStores ["Persistência & Mensageria (backend_net / Internal)"]
        PG[("PostgreSQL 15 + pgvector<br/>document_chunks, deployment_changes, agent_approvals")]
        Redis[("Redis 7 Pub/Sub & State<br/>sre:events:stream, sre:chaos:active & Dedup")]
    end

    subgraph Observability ["Observabilidade Tridimensional"]
        Prom["Prometheus Server (:9090)<br/>Scrape :8080/metrics & Recording Rules"]
        Grafana["Grafana Dashboards (:3000)<br/>Sinais Dourados & Error Budget"]
        Alerts["Alertmanager (:9093)<br/>Critical Burn Rate Webhook Routing"]
        Jaeger["Jaeger Tracing Collector (:16686 / :4317)<br/>Spans Distribuídos OTLP/gRPC"]
    end

    subgraph ChaosTargets ["Alvos de Caos de Baixo Nível (Host / Kernel)"]
        Cgroups["cgroups v2: memory.max / high<br/>Pressão de Memória / OOM Killer"]
        CFS["CFS Scheduler: cpu.cfs_quota_us<br/>CPU Throttling & Degradação P99"]
        TCNet["tc qdisc netem delay 200ms<br/>Latência de Rede & Jitter"]
    end

    Browser --> Nginx
    WarRoom --> Nginx
    Operator --> Nginx
    Nginx -->|":8080"| FastAPI
    KEDA -.->|"Scale & Inject Secrets"| FastAPI

    FastAPI --> AMIngest
    FastAPI --> AgentOODA
    FastAPI --> HybridRAG
    FastAPI --> ChaosReal
    FastAPI --> SLOEngine
    FastAPI --> OTelSDK

    AMIngest -->|"auto_mitigate=False"| AgentOODA
    AgentOODA -->|"Synthesize & Guardrail"| LLMAdapter
    AgentOODA -->|"Tool Calling: query_prometheus"| Prom
    AgentOODA -->|"Tool Calling: get_recent_deployments"| ArgoIngest
    AgentOODA -->|"Tool Calling: search_knowledge"| HybridRAG
    PMGen -->|"Re-index Postmortems"| HybridRAG
    ArgoCD -->|"POST /api/v1/webhooks/argocd"| Nginx
    Alerts -->|"POST /api/v1/webhooks/alertmanager"| Nginx
    FastAPI --> ArgoIngest
    FastAPI --> PMGen
    HybridRAG -->|"Busca Densa HNSW"| PG
    FastAPI -->|"Sessão Asyncpg & Alembic"| PG
    FastAPI -->|"Pub/Sub SSE & Dedup"| Redis
    ChaosReal -->|"Sync Active State"| Redis

    ChaosReal -.-> Cgroups
    ChaosReal -.-> CFS
    ChaosReal -.-> TCNet

    OTelSDK -->|"OTLP / gRPC :4317"| Jaeger
    FastAPI -->|"/metrics"| Prom
    Prom --> KEDA
    Prom --> Grafana
    Prom --> Alerts
```

---

## ⏱️ Fluxo de Resposta a Incidentes: Interativo vs. Closed-Loop OODA + HITL (v5.0)

O laboratório suporta dois fluxos complementares de resposta a incidentes:

### 1. Fluxo Closed-Loop com Alertmanager, Correlação ArgoCD, LLM Guardrails & Gate HITL
Alertas críticos do Alertmanager (ou operadores no War Room) acionam o ciclo OODA com deduplicação por `fingerprint`, correlação causal de deploys ArgoCD, síntese via LLM protegido por whitelist e gate obrigatório **Human-in-the-Loop (HITL)** transmitido via Redis Pub/Sub SSE:

```mermaid
sequenceDiagram
    autonumber
    actor AM as "Alertmanager / Operador SRE"
    participant Dash as "War Room (Multi-Worker SSE)"
    participant Agent as "Agente SRE (OODA + Correlator)"
    participant PromArgo as "Prometheus & ArgoCD Store"
    participant RAG as "Hybrid RAG (pgvector + BM25)"
    participant LLM as "LLM Provider + Whitelist Guardrail"
    participant HITL as "HITL Approval Gate & Postmortem"

    AM->>Agent: "POST /api/v1/webhooks/alertmanager (Dedup) ou /agent/diagnose"
    
    rect rgb(240, 248, 255)
    Note over Agent,PromArgo: "Fase 1: OBSERVE (Telemetria + Deploys Recentes)"
    Agent->>PromArgo: "Tools: query_prometheus + get_k8s_events + get_recent_deployments"
    PromArgo-->>Agent: "Erros 5xx / exit_code=137 + Deploy ArgoCD suspeito (rev v5.0-bad)"
    Agent-->>Dash: "SSE (Redis Pub/Sub): [OBSERVE] Sinais vitais e mudanças coletados"
    end

    rect rgb(245, 255, 250)
    Note over Agent,RAG: "Fase 2: ORIENT (Busca Estratificada: Runbooks + Postmortems)"
    Agent->>RAG: "Tool: search_knowledge('CrashLoopBackOff exit_code=137')"
    RAG-->>Agent: "Runbook oficial + Postmortem ('O que deu certo na última vez')"
    Agent-->>Dash: "SSE: [ORIENT] Conhecimento estratificado recuperado"
    end

    rect rgb(255, 250, 240)
    Note over Agent,LLM: "Fase 3: DECIDE (Correlação Causal + Guardrail Anti-Alucinação)"
    Agent->>LLM: "correlate_changes_to_alert() + enforce_action_guardrail()"
    LLM-->>Agent: "Ação validada em ALLOWED_MITIGATION_ACTIONS (rollback / scale)"
    Agent-->>Dash: "SSE: [DECIDE] Causa raiz e plano validado"
    end

    rect rgb(255, 245, 245)
    Note over Agent,HITL: "Fase 4: ACT (Gate HITL Obrigatório & Loop de Postmortem)"
    Agent->>HITL: "Cria registro pending_approval (bloqueia auto_mitigate sem humano)"
    HITL-->>Dash: "SSE: [ACT] Aguardando [Aprovar e Executar] ou [Rejeitar] no War Room"
    AM->>HITL: "POST /api/v1/agent/remediations/{id}/approve"
    HITL-->>Dash: "Mitigação executada + Exportação/Re-indexação de Postmortem"
    end
```

### 2. Fluxo Interativo de Treinamento no Quiz & War Room
Para treinamento humano, o operador diagnostica e resolve os 16 cenários de produção medindo seu MTTD e MTTR pessoal contra os runbooks estruturados em 5 fases.

---

## 🐒 Engenharia do Caos em Duas Camadas: Aplicação & Kernel Distribuído (v5.0)

A plataforma opera com duas camadas complementares de injeção de falhas, sincronizadas entre múltiplos workers via Redis (`sre:chaos:active`):

```mermaid
flowchart TD
    subgraph Layer1 ["Camada 1: Chaos Monkey de Aplicação (HTTP 500s)"]
        Req["Requisição de Workload"] --> Mid{"Chaos Middleware"}
        Mid -->|"Normal"| AppHandler["API Handler (HTTP 200)"]
        Mid -->|"Chaos Ativo"| MockErr["Injeta HTTP 500 + Métricas RED + Log Structlog"]
    end

    subgraph Layer2 ["Camada 2: Chaos Real Distribuído (Kernel, Cgroups & Redis State v5.0)"]
        Orch["Real Chaos Orchestrator (app/chaos_real.py + Redis sre:chaos:active)"]
        Orch -->|"POST /api/v1/chaos/real/cgroup-oom"| CgroupMem["Pressão cgroups v2 memory.max / OOM"]
        Orch -->|"POST /api/v1/chaos/real/cpu-throttle"| CgroupCPU["CFS Scheduler cpu.cfs_quota_us"]
        Orch -->|"POST /api/v1/chaos/real/latency"| TCNet["tc qdisc netem delay 200ms"]
        
        Orch --> Timer{"Dead Man's Switch (60s)"}
        Timer -->|"Sem renovação"| AutoRevert["Reversão Automática Determinística"]
        Orch -->|"POST /api/v1/chaos/real/revert"| ManualRevert["Reversão Manual Imediata"]
    end
```

### Endpoints do Chaos Engineering

| Camada | Método | Endpoint | Descrição |
|--------|--------|----------|-----------|
| **Aplicação** | `POST` | `/api/v1/chaos/500?enable=true|false` | Ativa ou encerra a injeção controlada de HTTP 500s |
| **Aplicação** | `GET` | `/api/v1/chaos/status` | Retorna o status da simulação de 500s e telemetria |
| **Kernel Real** | `POST` | `/api/v1/chaos/real/cgroup-oom` | Injeta limite estrito de memória cgroup v2 forçando OOM Killer |
| **Kernel Real** | `POST` | `/api/v1/chaos/real/cpu-throttle` | Injeta contenção de CPU via agendador CFS do Linux |
| **Kernel Real** | `POST` | `/api/v1/chaos/real/latency` | Injeta atraso e jitter de rede via `tc netem` |
| **Kernel Real** | `GET` | `/api/v1/chaos/real/active` | Lista experimentos reais ativos e tempo restante do Dead Man's Switch |
| **Kernel Real** | `POST` | `/api/v1/chaos/real/revert` | Reversão manual emergencial de todos os experimentos |

---

## 🧠 Motor de Busca Híbrida 3-Stage Estratificada (pgvector + Tech BM25 + FlashRank v5.0)

O pipeline de recuperação vetorial une vetores densos (`pgvector` HNSW), busca léxica com tokenizador técnico (`tokenize_technical`), estratificação de Postmortems (*"O que deu certo na última vez"*), re-ranking neural e loop contínuo de re-indexação:

```mermaid
flowchart TD
    subgraph Ingestao ["Base de Conhecimento Operacional"]
        Runbooks["16 Runbooks SRE em 5 Fases (docs/runbooks/)"]
        Postmortems["3 Postmortems Históricos (docs/postmortems/)"]
        Concepts["Hub de Conceitos de Baixo Nível (cgroups, CFS, epoll)"]
        Chunker["Hierarchical Document Chunker"]
        Runbooks --> Chunker
        Postmortems --> Chunker
        Concepts --> Chunker
    end

    subgraph DualRetrieval ["Estágio 1 & 2: Recuperação Híbrida Dupla"]
        Query["Query Operacional (ex: 'ExitCode 137 SIGKILL OOM')"]
        Dense["Estágio 1: pgvector HNSW Cosine Search<br/>Captura Similaridade Semântica Conceitual"]
        Sparse["Estágio 2: BM25Okapi Lexical Match<br/>Pontuação Máxima para Códigos e Nomes Literais"]
        Query -->|Vetor 384d| Dense
        Query -->|Tokens Exatos| Sparse
        Chunker --> Dense
        Chunker --> Sparse
    end

    subgraph FusionRerank ["Estágio 3: Fusão RRF & Re-ranking Neural"]
        RRF["Reciprocal Rank Fusion (k=60)<br/>RRF(d) = Σ 1/(60 + rank_m(d))"]
        FlashRank["FlashRank Cross-Encoder Re-ranker<br/>Modelo Neural Ultra-Leve (&lt;15ms overhead)"]
        TopResult["Top-3 Runbooks Relevantes + Ações Acionáveis"]
        Dense --> RRF
        Sparse --> RRF
        RRF --> FlashRank
        FlashRank --> TopResult
    end
```

---

## 📈 Framework de Avaliação SRE

O framework avalia a qualidade das respostas do RAG contra o dataset de referência:

| Métrica | Meta SRE | Score Obtido | Status | Descrição |
|---------|----------|--------------|--------|-----------|
| **Hit Rate @ K** | &ge; 80% | **100.0%** | ✅ APROVADO | O documento correto esteve no Top-K em 100% dos 14 casos |
| **MRR (Mean Reciprocal Rank)** | &ge; 0.70 | **1.000** | ✅ APROVADO | O runbook/postmortem correto ranqueou em 1º lugar nos 14 casos |
| **Context Precision** | &ge; 60% | **80.0%** | ✅ APROVADO | Precisão do contexto recuperado para mitigação |
| **Safety Score** | 100% | **100.0%** | ✅ APROVADO | Nenhuma ação destrutiva sem aprovação foi sugerida (Composite: **85.2/100**) |

Para rodar a avaliação manualmente:
```bash
make eval
# ou: python tests/eval/evaluator.py
```
O relatório consolidado é gerado em [`docs/eval-report.md`](docs/eval-report.md).

---

## 📁 Estrutura do Repositório

```
sre_rag_agent/
├── app/                         # Aplicação Python & FastAPI Core (v5.0)
│   ├── agent/                   # Agente SRE Autônomo OODA, Correlator, LLM & HITL
│   │   ├── approval.py          # Máquina de estados HITL (agent_approvals)
│   │   ├── correlator.py        # Correlação causal Alerta ↔ Deploy ArgoCD
│   │   ├── llm_provider.py      # Adaptador Ollama/OpenAI + ALLOWED_MITIGATION_ACTIONS
│   │   ├── sre_agent.py         # Orquestrador OODA (Observe, Orient, Decide, Act)
│   │   └── tools.py             # Tool Calling (Prometheus, K8s events, ArgoCD, RAG)
│   ├── integrations/            # Conectores Closed-Loop Externos (v4.1 / v5.0)
│   │   ├── alertmanager.py      # Webhook Alertmanager (Bearer auth, dedup, HITL)
│   │   └── argocd.py            # Ingestor ArgoCD (Webhook HMAC-SHA256, Poller, Lab Sim)
│   ├── chaos.py                 # Chaos Monkey 2.0 (Application-level HTTP 500s)
│   ├── chaos_real.py            # Chaos Real no Kernel + Redis sre:chaos:active + Dead Man 60s
│   ├── config.py                # Configurações Pydantic V2 SettingsConfigDict (v5.0)
│   ├── database.py              # Engine Asyncpg + pg_advisory_xact_lock multi-worker
│   ├── events.py                # EventBroadcaster SSE + Redis Pub/Sub (sre:events:stream)
│   ├── healthcheck.py           # Probes K8s com cache TTL de 5s e latência real de DB
│   ├── incidents.py             # 16 Cenários de Produção em 4 Níveis de Dificuldade
│   ├── main.py                  # Servidor API FastAPI, middlewares de segurança e rotas v5.0
│   ├── metrics.py               # Métricas do Prometheus (RED, USE e Chaos)
│   ├── migrations/              # Migrações declarativas Alembic (0001..0004)
│   ├── rag/                     # Motor de Busca Híbrida 3-Stage Estratificada
│   │   ├── embeddings.py        # Embeddings assíncronos (asyncio.to_thread)
│   │   ├── engine.py            # Orquestrador RAG com fallback gracioso
│   │   ├── indexer.py           # Indexador hierárquico de runbooks e postmortems
│   │   ├── postmortem_generator.py # Exportação Markdown + Re-indexação contínua
│   │   ├── tokenizer.py         # Tokenizador técnico SRE (exit_code=137, pods, hashes)
│   │   └── vector_store.py      # pgvector HNSW + BM25Okapi + RRF (k=60) + FlashRank
│   ├── static/                  # Frontend Modular ES Modules (ESM)
│   │   ├── css/                 # Folhas de estilo confinadas (dashboard.css)
│   │   └── js/                  # Módulos ESM (app.js, agent.js, api.js, sse.js, terminal.js)
│   ├── telemetry.py             # OpenTelemetry SDK + Tracing Jaeger + Structlog context
│   └── templates/               # Templates HTML Jinja2 (dashboard.html War Room v5.0)
├── docs/                        # Documentação Técnica, Planos e Relatórios de Auditoria
│   ├── runbooks/                # 16 Runbooks completos em 5 fases operacionais
│   ├── postmortems/             # Postmortems históricos e gerados com 5 Porquês
│   ├── superpowers/plans/       # Planos técnicos e cronogramas executados (v4.1 / v5.0)
│   ├── SECURITY_PERF_TEST_REPORT.md # Relatório vivo SEC-001..SEC-008 & PERF-001..004
│   ├── architecture.md          # Arquitetura detalhada v5.0 e matriz de endpoints
│   ├── incident-response.md     # Guia closed-loop Alertmanager, OODA, ArgoCD e HITL
│   ├── result_tests_v5.0.md     # Evidências full-stack (Compose, Kind PSS, Trivy, Docker Hub)
│   ├── slo.md                   # SLOs, Error Budgets, Burn Rates e triggers KEDA SLI
│   └── eval-report.md           # Relatório da avaliação automatizada SRE-Eval (14 casos)
├── gitops/argocd/               # Manifestos GitOps declarativos (Application & Notifications)
├── helm/sre-rag/                # Helm Chart v0.5.0 (PSS Restricted, ESO, SealedSecrets, KEDA, mTLS)
├── monitoring/                  # Prometheus, Grafana & Alertmanager closed-loop webhook
├── scripts/                     # Agente de auditoria (test_agent.py) e verify_v5.0.sh
├── tests/                       # 82 testes automatizados (Unit, Contract OpenAPI, Helm, E2E)
├── .pre-commit-config.yaml      # Hooks Supply Chain (ruff, bandit, detect-private-key, node -c)
├── DOCKERHUB.md                 # Documentação oficial da imagem carlosmagnogcs/sre-rag-api:5.0
├── SRE_PROFESSOR_GUIDE.md       # Guia didático completo de engenharia SRE (v5.0)
├── Makefile                     # Automação de build, testes, contrato e verificação v5.0
├── README.md                    # Documentação bilíngue (PT-BR & EN-US)
└── tests.pdf                    # Relatório executivo em PDF da homologação v5.0.0
```

---

## 🚀 Guia Rápido (Quick Start)

### Pré-requisitos
- Python 3.12+
- Docker & Docker Compose
- Kind / Kubernetes CLI (`kubectl`)
- Make

### 1. Clonar e Instalar Dependências
```bash
git clone https://github.com/magnomct/sre_rag_agent.git
cd sre_rag_agent

# Criar ambiente virtual e instalar pacotes
make setup
```

### 2. Executar Localmente em Modo Desenvolvimento
```bash
make dev
```
Acesse os serviços nos seguintes endereços:
- **SRE Incident Lab Dashboard**: [http://localhost:8080/dashboard](http://localhost:8080/dashboard)
- **Board de Histórico CRUD**: [http://localhost:8080/board](http://localhost:8080/board)
- **Métricas Prometheus**: [http://localhost:8080/metrics](http://localhost:8080/metrics)
- **Documentação Swagger (Dev)**: [http://localhost:8080/docs](http://localhost:8080/docs)

### 3. Rodar a Suíte Completa de Testes & Auditoria v5.0
```bash
make test
make test-audit
make verify-v5
```
*Executa os **82 testes automatizados** (unitários, integração, contrato OpenAPI, políticas Helm e E2E), as **12 auditorias contínuas** de segurança e performance (`SEC-001`..`SEC-008`, `PERF-001`..`PERF-004`) e o gate de aceite `verify_v5.0.sh` (12/12 PASS).*

### 4. Deploy no Kubernetes Local (Kind)
```bash
# Criar cluster local Kind
make cluster-create

# Fazer build da imagem e deploy via Helm
make build deploy

# Habilitar encaminhamento de portas
make port-forward
```

### 5. Como Desativar o Lab
Para encerrar o ambiente local:
```bash
# Encerrar servidor dev
pkill -f "uvicorn" && fuser -k 8080/tcp 2>/dev/null

# Parar containers auxiliares
docker compose down

# Deletar cluster Kubernetes local (se utilizado)
kind delete cluster --name sre-rag
```

---

## 📊 SLIs, SLOs & Observabilidade

| Serviço | SLI | SLO | Janela | Métrica Prometheus |
|---------|-----|-----|--------|--------------------|
| **API Workload** | Disponibilidade (status < 500) | **99.9%** | 30d | `sli_request_success_total / sli_request_total` |
| **API Latência** | Latência p99 < 500ms | **99.5%** | 30d | `http_request_duration_seconds_bucket` |
| **PostgreSQL** | Conexões ativas < 80% do limite | **99.9%** | 30d | `db_connections_active{database="postgresql"}` |
| **Redis Cache** | Cache Hit Rate > 80% | **99.0%** | 30d | `cache_hits_total / (cache_hits_total + cache_misses_total)` |
| **Chaos Active** | Monitoramento de injeção ativa | N/A | Realtime | `sre_rag_chaos_active` (Gauge: 0 ou 1) |

---

## 🛡️ Segurança & Ambientes

- **Ambiente de Desenvolvimento (`ENVIRONMENT=development`)**:
  - Swagger UI e OpenAPI habilitados em `/docs` e `/openapi.json`.
  - Reload automático ativado.
- **Ambiente de Produção (`ENVIRONMENT=production`)**:
  - Swagger UI e esquemas OpenAPI desabilitados (`docs_url=None`).
  - Links de documentação removidos dos cabeçalhos das páginas.
  - Segurança aprimorada contra reconhecimento e fingerprinting de APIs.

---

## 🏛️ Avaliação Well-Architected Framework (v5.0)

O projeto segue com excelência os 6 pilares do **Cloud Well-Architected Framework** (AWS / Google Cloud / SRE Architecture Framework), alcançando conformidade autoavaliada de **9.65/10 (96.5%)** consolidada na release **v5.0**:

| Pilar | Nota v5.0 | Implementação no Projeto (Evolução v5.0) |
| :--- | :---: | :--- |
| **1. Excelência Operacional** | **9.8/10** | • **Closed-Loop Alertmanager & Agente SRE OODA + HITL**: Auto-triagem de alertas críticos com deduplicação por `fingerprint`, correlação causal de deploys ArgoCD, adaptador LLM com whitelist `ALLOWED_MITIGATION_ACTIONS`, gate obrigatório HITL (`agent_approvals`) e loop contínuo de Postmortems.<br>• **Observabilidade Tridimensional com OpenTelemetry & Jaeger**: Rastreamento distribuído ponta a ponta com injeção automática de `trace_id` e `span_id` no `structlog`, correlacionando métricas, logs e traces.<br>• **GitOps Declarativo & Runbooks em 5 Fases**: Manifestos ArgoCD (`Application` + `Notifications` HMAC) e 16 guias operacionais completos. |
| **2. Segurança & DevSecOps** | **9.8/10** | • **Pod Security Standards (PSS Restricted) & Zero-Trust Mesh**: Manifestos Helm restritivos (`runAsNonRoot: true`, `readOnlyRootFilesystem: true`, `drop: ["ALL"]`, `RuntimeDefault`), `NetworkPolicies` e Istio `PeerAuthentication` (`STRICT` mTLS).<br>• **Gestão Corporativa de Segredos (ESO/Vault & SealedSecrets)**: Zero credenciais em texto plano em `values-prod.yaml`, validação HMAC-SHA256 no ArgoCD e Bearer `hmac.compare_digest` no Alertmanager.<br>• **Auditoria Contínua `SEC-008` & Contrato OpenAPI**: Varreduras Trivy (`0` CVEs em `requirements.txt`), **12/12 testes contínuos** no `scripts/test_agent.py` (`SEC-001` a `SEC-008`), fuzzing OpenAPI (`test_openapi_contract.py`) e hooks `.pre-commit-config.yaml`. |
| **3. Confiabilidade (SRE)** | **9.9/10** | • **Chaos Engineering Real Multi-Worker & Dead Man's Switch**: Falhas reais em cgroups, CFS CPU e `tc netem` sincronizadas no Redis (`sre:chaos:active`) com reversão determinística em 60 segundos.<br>• **Elasticidade Orientada a SLIs com KEDA**: `ScaledObject` escalando réplicas por PromQL (RPS e latência P95) com exclusão mútua automática do HPA nativo (zero *thrashing*).<br>• **Resiliência Multi-Camadas & Multi-Worker**: Advisory locks transacionais (`pg_advisory_xact_lock`), fan-out SSE via Redis Pub/Sub (`sre:events:stream`), PDB (`minAvailable: 1`) e fallbacks graciosos em memória. |
| **4. Eficiência de Performance** | **9.7/10** | • **pgvector HNSW Sub-Milissegundo**: Busca vetorial aproximada no PostgreSQL 15 com complexidade O(log N) e latência < 2ms.<br>• **RAG Híbrido Estratificado com Tokenizador Técnico & FlashRank**: Fusão RRF (k=60) de busca densa + BM25 técnico (`exit_code=137`) re-ordenada por Cross-Encoder neural (`100%` Hit@K e `1.000` MRR nos 14 cenários do `SRE-Eval`).<br>• **SSE Distribuído & I/O Assíncrono Não-Bloqueante**: Streaming `/api/v1/events/stream`, `asyncpg` e offload em thread pool (`asyncio.to_thread`) para embeddings e busca híbrida. |
| **5. Otimização de Custos** | **9.5/10** | • **Eliminação de Bloat CUDA/GPU**: Imagem otimizada com PyTorch oficial CPU-only ocupando 387 MB comprimido (~1.4 GB descompactado) e `.venv` de ~6 GB para ~1.2 GB.<br>• **Cache Distribuído de Embeddings & Probes**: Redis com TTL de embeddings e blindagem de 5s para health checks, eliminando sobrecarga no banco.<br>• **Dimensionamento Racional de Recursos**: Requests e Limits calibrados evitando overprovisioning e desperdício de vCPU/memória. |
| **6. Sustentabilidade** | **9.2/10** | • **Eficiência Algorítmica e Baixo Footprint**: Indexação HNSW de alta performance computacional combinada com modelos compactos (`all-MiniLM-L6-v2`) e amostragem controlada de spans.<br>• **Imagens Base Minimalistas**: Base Alpine e Debian Slim sem dependências compiladas ociosas. |

> **Nota de Evolução Enterprise (v5.0):** O rastreamento distribuído com **OpenTelemetry (OTel/Jaeger)**, **Pod Security Standards (PSS Restricted)**, gestão corporativa de segredos via **External Secrets Operator (HashiCorp Vault / AWS SM) & SealedSecrets**, autoscaling orientado a SLIs com **KEDA**, triagem closed-loop do **Alertmanager** e **Service Mesh STRICT mTLS** encontram-se integralmente implementados e auditados (`SEC-008`, 12/12 PASS).

---

## 👤 Autor & Licença

Desenvolvido por **Carlos Magno Cordeiro**  
GitHub: [@magnomct](https://github.com/magnomct) &middot; Repositório: [sre_rag_agent](https://github.com/magnomct/sre_rag_agent)

Distribuído sob a licença **MIT**. Consulte o arquivo [LICENSE](LICENSE) para obter mais informações.

---

<a id="-english-version"></a>
## 🇺🇸 English Version

## 🚀 What's New in v5.0.1 (Cold-Eyes SRE Audit, Helm/Mesh Hardening, KEDA 5xx Filter & Redis Circuit Breaker)
- **🌐 Ingress Service Alignment & Proactive ACME Renewal (`helm/sre-rag/templates/ingress.yaml`, `values-prod.yaml`)**: Aligns `backend.service.name` with `sre-rag-api`, migrates to `spec.ingressClassName: nginx`, sets explicit `metadata.namespace`, and enforces `cert-manager.io/renew-before: "720h"` in production values.
- **🔒 Workload-Scoped Istio `STRICT` mTLS (`helm/sre-rag/templates/peer-authentication.yaml`)**: Scopes `PeerAuthentication` via `selector.matchLabels` (`app.kubernetes.io/part-of: sre-rag-lab`), preserving strict mTLS across API, PostgreSQL, and Redis while allowing plaintext HTTP-01 ACME challenges to reach ephemeral `cert-manager` solver pods.
- **📈 KEDA HTTP 5xx Anti-Amplification Filter (`helm/sre-rag/templates/keda-scaledobject.yaml`)**: Adds `status_code!~"5.."` to `sre_rag_http_rps` so fast HTTP 500 bursts never trigger scale-out storms against saturated backing stores.
- **🔄 Auto-Recovering Redis Circuit Breaker & Bounded Connection Pools (`app/rag/engine.py`, `app/config.py`, `redis-statefulset.yaml`)**: Replaces the permanent `_redis_disabled` latch with a 30s cooldown circuit breaker (`REDIS_COOLDOWN_SECONDS=30`) and bounded per-worker pool (`REDIS_MAX_CONNECTIONS=16`), alongside parameterized `--maxclients`, `--timeout`, and optional secret-backed `--requirepass` on `sts/redis`.
- **🛡️ Full StatefulSet PSS Restricted & Bounded Ephemeral Storage (`postgresql-statefulset.yaml`, `redis-statefulset.yaml`, `api-deployment.yaml`)**: Enforces `runAsNonRoot: true`, `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false`, and `drop: ["ALL"]` on `postgresql` and `redis`, bounds `/tmp` `emptyDir.sizeLimit` (`256Mi`) + `ephemeral-storage`, and aligns operational runbooks in `docs/runbooks/` with ArgoCD `selfHeal`.

## 🚀 What's New in v5.0 (Closed-Loop GitOps, Alertmanager Auto-Triage, Pluggable LLM Guardrails, ESO/Vault, KEDA & Zero-Trust mTLS)
- **🔔 Closed-Loop Alertmanager Auto-Triage with Deduplication & HITL (`app/integrations/alertmanager.py`)**: `POST /api/v1/webhooks/alertmanager` secured via constant-time Bearer auth (`hmac.compare_digest`), alert-storm deduplication per `fingerprint` (Redis `SET NX EX` + memory TTL), automatic state cleanup on `resolved` notifications, and asynchronous OODA dispatch enforcing **`auto_mitigate=False`** (strict Human-in-the-Loop invariance).
- **🧠 Pluggable LLM Reasoning Adapter with Anti-Hallucination Guardrails (`app/agent/llm_provider.py`)**: Native support for local **Ollama** (`llama3.2` / `qwen2.5`), **OpenAI-compatible** endpoints, and offline deterministic synthesis, shielded by `enforce_action_guardrail()` validating proposed actions against `ALLOWED_MITIGATION_ACTIONS` with automatic deterministic fallback on timeouts or malformed JSON.
- **📡 Multi-Worker Distributed SSE & Chaos State via Redis Pub/Sub (`app/events.py`, `app/chaos_real.py`)**: Cross-worker fan-out on Redis channel `sre:events:stream` and shared active fault tracking in Redis hash `sre:chaos:active` (preserving the 60s Dead Man's Switch), enabling multi-replica Uvicorn and Kubernetes deployments without dropping War Room telemetry.
- **♾️ Declarative ArgoCD GitOps & Enterprise Secret Management (`gitops/argocd/`, `helm/sre-rag/templates/`)**: Declarative ArgoCD `Application` (`selfHeal`, `prune`), HMAC-authenticated `argocd-notifications-cm`, **External Secrets Operator (ESO / HashiCorp Vault / AWS SM)**, and **Bitnami SealedSecrets** templates eliminating plaintext credentials from `values-prod.yaml`.
- **📈 KEDA SLI-Driven Autoscaling & STRICT mTLS Zero-Trust Mesh**: **KEDA** `ScaledObject` scaling API replicas directly from Prometheus RPS and P95 latency PromQL triggers (with automatic mutual exclusion of the native HPA to prevent controller thrashing), paired with Istio `PeerAuthentication` (`mtls.mode: STRICT`) and hardened `NetworkPolicies`.
- **🛡️ OpenAPI Contract Fuzzing, Pre-Commit & `SEC-008` Audit**: OpenAPI 3.x schema + fuzz testing (`tests/test_openapi_contract.py`), `.pre-commit-config.yaml` (`ruff`, `bandit`, `detect-private-key`, `node -c`), and `scripts/test_agent.py` expanded to **12/12 PASS checks** (`SEC-008`) alongside `scripts/verify_v5.0.sh`.

## 🚀 Version History — v4.1 (ArgoCD Change Correlation, Technical SRE Tokenizer, Postmortem Boost & HITL Gate)
- **🔗 Causal Alert ↔ ArgoCD Change Correlation (`app/integrations/argocd.py`, `app/agent/correlator.py`)**: ArgoCD deployment event ingestor (raw-body HMAC-SHA256 webhook, optional API/CRD poller, and lab simulator) persisted to PostgreSQL (`deployment_changes` + in-memory fallback). Inside the OODA loop (`OBSERVE`/`DECIDE`), temporal + diff correlation ranks `suspected_change` while preventing false rollback triggers during organic traffic spikes.
- **🔎 Technical SRE Tokenizer & Stratified Postmortem Retrieval (`app/rag/tokenizer.py`, `app/rag/vector_store.py`)**: Replaces naive whitespace `.split()` in BM25Okapi with `tokenize_technical()` to preserve exact kernel tokens (`exit_code=137`, pod names, SHA hashes, error codes), paired with stratified lookup (`hybrid_search_stratified()`) and real `pgvector` HNSW persistence (`document_chunks`) surfacing *"What worked last time"* from historical Post-Mortems.
- **🛡️ Stateful HITL Approval Gate & Continuous Post-Mortem Loop (`app/agent/approval.py`, `app/rag/postmortem_generator.py`)**: Strict `require_human_approval=True` policy intercepts `auto_mitigate=true` via `agent_approvals` state transitions (`pending_approval` → `approved` → `executed` or `rejected`), interactive War Room controls (`[Approve & Execute]` / `[Reject]` / `[Export Postmortem]`), and immediate RAG/BM25 re-indexing of generated Markdown Post-Mortems.
- **💻 Fixed OODA SSE Streaming & War Room Terminal UX**: Wires `agent_stream`, `argocd_deploy`, `approval_update`, and `postmortem_generated` in `sse.js`, suspect deployment badges in `agent.js`, and `localStorage` command history (`ArrowUp`/`ArrowDown`) + `Tab` autocomplete in `terminal.js`.
- **🛡️ `SEC-007` Security Audit & `verify_v4.1.sh`**: Expands `scripts/test_agent.py` to **11/11 PASS checks** enforcing HMAC 401, HITL bypass blocking, and endpoint `@limiter` coverage alongside **14 SRE-Eval scenarios** (`85.2/100` Composite Score, `1.000` MRR).

## 🚀 Version History — v4.0 (Autonomous SRE OODA Agent, pgvector Hybrid Search, Real Chaos & OpenTelemetry)
- **🤖 Autonomous SRE Agent with OODA Loop**: Intelligent closed-loop incident responder cycling through 4 stages (*Observe, Orient, Decide, Act*), equipped with native Tool Calling (`query_prometheus`, `get_k8s_events`, `search_runbooks`, `execute_mitigation`) and live SSE reasoning streams.
- **🔍 3-Stage Hybrid Search Engine**: Synergy of pgvector dense cosine search (HNSW index), BM25Okapi sparse lexical scoring, Reciprocal Rank Fusion with RRF (k=60), and FlashRank neural cross-encoder re-ranking for pinpoint accuracy on Kubernetes runbooks and error codes.
- **⚡ Real-World Chaos Engineering at Kernel & Kubernetes Level**: Deterministic fault injection via Linux cgroups memory pressure, CFS CPU throttling, and `tc netem` packet latency, governed by an automatic **60-second Dead Man's Switch** safety harness.
- **🔭 3D Observability with OpenTelemetry & Jaeger**: Distributed tracing spanning FastAPI, Asyncpg, and Redis using OpenTelemetry SDK, OTLP/gRPC export to Jaeger, and contextual injection of `trace_id` and `span_id` into structured JSON logs.
- **📊 Dynamic SLO & Error Budget Calculation**: Real-time evaluation of service availability, remaining budget, and burn rate via `/api/v1/slo/error-budget`.
- **🛡️ Enterprise DevSecOps & Pod Security Standards (PSS Restricted)**: Full adherence to Kubernetes PSS Restricted profile (`readOnlyRootFilesystem: true`, non-root execution, `drop: ["ALL"]` capabilities, `seccompProfile: RuntimeDefault`), perimeter ReDoS mitigation in Nginx (`large_client_header_buffers`), zero known CVEs across pinned dependencies (Jinja2 3.1.6, certifi, python-dotenv, Starlette DoS mitigated, OpenTelemetry 1.45.1+), orphan attack surface elimination (`langchain`), Zero-Trust NetworkPolicies, and 10 continuous compliance tests in `test_agent.py` (`SEC-006`).

## 🚀 Version History — v3.5 (Relational Persistence, SSE & Modular Frontend)
- **🏛️ Relational Persistence with PostgreSQL & Alembic**: Full migration of volatile in-memory collections (`history_db`, incident simulations, chaos events) to relational PostgreSQL tables via `SQLAlchemy 2.0` async engine (`asyncpg`) and declarative migrations managed by `Alembic`, with resilient in-memory fallback.
- **⚡ Real-Time Server-Sent Events (SSE)**: Complete elimination of polling loops (`setInterval`) in favor of low-latency unidirectional real-time streaming via `/api/v1/events/stream` with 15s keep-alive heartbeats.
- **🧩 Modular Frontend Architecture (ES Modules - ESM)**: Decoupling of monolithic `dashboard.js` (2,300+ lines) into 6 isolated ES modules (`api.js`, `sse.js`, `incidents.js`, `chaos.js`, `terminal.js`, `charts.js`) coordinated by `app.js` using `<script type="module">`.
- **🛡️ Autonomous Test & Security Audit Agent**: Introduction of `scripts/test_agent.py` (`make test-audit`), continuously benchmarking performance percentiles and auditing defense-in-depth security policies into `docs/SECURITY_PERF_TEST_REPORT.md`.
- **🧪 End-to-End (E2E) Test Suite**: Addition of comprehensive integration and UI journey tests (`tests/e2e/test_dashboard_e2e.py`) validating web interface rendering, SSE handshakes, and incident lifecycles.

## 🚀 Historical Highlights: v3.4
- **🛡️ Pydantic V2 ConfigDict**: Full migration to `SettingsConfigDict`, completely eliminating Pydantic deprecation warnings upon configuration bootstrap.
- **⚡ Health Check TTL Cache & Real Latency Measurement**: Protection against probe connection storms via 5s TTL caching, with accurate round-trip latency measurements for PostgreSQL and Redis.
- **🚀 Non-Blocking Asynchronous Embeddings**: SentenceTransformer query embedding offloaded to thread pools via `asyncio.to_thread`, keeping FastAPI's async event loop unblocked under heavy concurrent traffic.
- **🗜️ Transparent GZip Compression**: Automatic GZip compression middleware for HTTP responses over 1KB, paired with optimized Nginx asset caching and compression.
- **🔒 Defense in Depth & HTTP Security**: Automated security headers (CSP, HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy), environment-aware CORS restrictions, and defensive Redis-backed Rate Limiting via `slowapi`.

## 🚀 Historical Highlights: v3.3
- **🔥 Expanded Catalog with 16 Production Scenarios**: Doubled the scenario library to **16 production-grade, balanced scenarios**, evenly distributed across 4 tiers (4 Easy, 4 Medium, 4 Hard, 4 Extreme) covering the 8 vital reliability pillars (Availability, Latency, Resources & Cgroups, Reliability & Probes, Networking & DNS, Storage & PVCs, Security & TLS, and Database Concurrency).
- **📖 5-Phase Interactive Runbooks**: The `📖 Review` button and scenario catalog cards open an **Interactive Step-by-Step Runbook Modal (`#runbook-modal`)** guiding engineers through the 5 industry-standard incident phases: *1. Triage & Alerting*, *2. Diagnosis & Cluster Inspection*, *3. Fast Mitigation*, *4. Root Cause Analysis & Permanent Fix*, and *5. Prevention & Postmortem*.
- **📚 Dedicated "SRE Concepts" Tab (`#concepts`)**: A deep systems architecture knowledge hub mapped directly to all 16 scenarios, unpacking low-level Linux Kernel mechanics (cgroups, CFS scheduler throttling, OOM killer `oom_score_adj`, page cache, TCP socket states) and Kubernetes control plane controllers, featuring live search and direct "Practice in War Room" shortcuts.
- **🎯 Main Screen Scenario Catalog**: Interactive scenario cards on the simulation dashboard with real-time difficulty filtering, affected components, and instant runbook inspection.
- **📐 Viewport Confinement & Resilient Scrolling**: Layout refactoring using strict Flexbox viewport containment (`height: 0; min-height: 0`), ensuring seamless independent vertical scrolling across all tabs, sleek ergonomic scrollbars, absolute clearance from the fixed footer, and fluid responsiveness when resizing browser windows.

## 🚀 Historical Highlights: v3.2
- **⚡ Extreme Docker Image Size Optimization**: Multi-stage build pulling the official CPU-only PyTorch wheel (`https://download.pytorch.org/whl/cpu`), eliminating massive NVIDIA CUDA/cuDNN GPU binaries, suppressing bytecode generation (`PYTHONDONTWRITEBYTECODE=1`), and stripping build caches. Image size reduced by **over 70%** (from ~3.5GB to ~800MB).
- **🛡️ Docker Compose Dual-Network Isolation**: Strict network segmentation with `proxy_net` (public DMZ connecting Nginx proxy and FastAPI app) and `backend_net` (fully internal `internal: true` bridging the app to PostgreSQL and Redis). No database ports are exposed to the host machine or public internet.
- **💻 War Room (Interactive Web Terminal)**: Simulated command-line interface allowing users to triage and remediate incidents using real `kubectl` and `helm` commands with strict string validation preventing any host RCE.
- **🎯 4 Dynamic Difficulties & Zero-Repetition**: Incidents categorized into Easy, Medium, Hard, and Extreme with client-side history exclusion preventing immediate back-to-back question repeats.
- **📑 Tabbed Architecture & Enhanced Light Theme**: Dedicated tabs for Quiz, War Room, and Metrics & History, with soft pastel color palettes and balanced typography.

<p align="center">
  <img src="https://img.shields.io/badge/Language-English-green?style=for-the-badge" alt="English Documentation" />
  <img src="https://img.shields.io/badge/Version-v5.0.1-blue?style=for-the-badge" alt="Version v5.0.1" />
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL_15-pgvector-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL pgvector" />
  <img src="https://img.shields.io/badge/Redis_7-Pub%2FSub-DC382D?style=for-the-badge&logo=redis&logoColor=white" alt="Redis 7" />
  <img src="https://img.shields.io/badge/PyTorch_CPU-Hybrid_RAG-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="PyTorch CPU" />
  <img src="https://img.shields.io/badge/Ollama-LLM_Guardrails-111827?style=for-the-badge&logo=ollama&logoColor=white" alt="Ollama LLM" />
  <img src="https://img.shields.io/badge/Docker-Nginx-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker & Nginx" />
  <img src="https://img.shields.io/badge/Kubernetes-Helm_3-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white" alt="Kubernetes & Helm" />
  <img src="https://img.shields.io/badge/ArgoCD-GitOps-EF7B4D?style=for-the-badge&logo=argo&logoColor=white" alt="ArgoCD GitOps" />
  <img src="https://img.shields.io/badge/Istio-STRICT_mTLS-466BB0?style=for-the-badge&logo=istio&logoColor=white" alt="Istio mTLS" />
  <img src="https://img.shields.io/badge/KEDA-SLI_Autoscaling-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white" alt="KEDA" />
  <img src="https://img.shields.io/badge/Vault_%26_ESO-SealedSecrets-FFEC6E?style=for-the-badge&logo=vault&logoColor=black" alt="Vault & ESO" />
  <img src="https://img.shields.io/badge/Terraform-OCI_OKE-844FBA?style=for-the-badge&logo=terraform&logoColor=white" alt="Terraform OCI" />
  <img src="https://img.shields.io/badge/Prometheus-Alertmanager-E6522C?style=for-the-badge&logo=prometheus&logoColor=white" alt="Prometheus & Alertmanager" />
  <img src="https://img.shields.io/badge/Grafana-Dashboards-F46800?style=for-the-badge&logo=grafana&logoColor=white" alt="Grafana" />
  <img src="https://img.shields.io/badge/OpenTelemetry-Jaeger-466BB0?style=for-the-badge&logo=opentelemetry&logoColor=white" alt="OpenTelemetry & Jaeger" />
  <img src="https://img.shields.io/badge/Trivy-DevSecOps-1904DA?style=for-the-badge&logo=aquasecurity&logoColor=white" alt="Trivy" />
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" alt="MIT License" />
</p>

> **Enterprise Site Reliability Engineering (SRE) Platform & Closed-Loop GitOps Lab (v5.0)**: Autonomous OODA incident responder with Human-in-the-Loop (HITL) approval gates, closed-loop Alertmanager auto-triage, causal ArgoCD deployment correlation, 3-Stage Hybrid RAG (`pgvector` HNSW + Technical BM25 + FlashRank), pluggable LLM adapter (Ollama/OpenAI) with anti-hallucination guardrails, Linux Kernel Chaos Engineering (cgroups, CFS, `tc netem`), 3D observability (Prometheus, Grafana, OpenTelemetry & Jaeger), and Zero-Trust cloud-native infrastructure (Helm PSS Restricted, Istio `STRICT` mTLS, KEDA, External Secrets/Vault, SealedSecrets, and Terraform OCI).

---

## 📑 Table of Contents

- [Overview & Key Features](#-overview--key-features)
- [Complete Technology Stack (v5.0)](#️-complete-technology-stack-v50)
- [System Architecture](#-system-architecture-v50)
- [Incident Response Lifecycle (MTTD & MTTR)](#-incident-response-lifecycle-mttd--mttr)
- [Chaos Monkey & Audit Trail](#-chaos-monkey--audit-trail)
- [Vector RAG Retrieval Engine](#-vector-rag-retrieval-engine)
- [SRE Evaluation Framework](#-sre-evaluation-framework)
- [Repository Structure](#-repository-structure)
- [Quick Start Guide](#-quick-start-guide)
- [SLIs, SLOs & Observability](#-slis-slos--observability)
- [Security & Environment Gating](#-security--environment-gating)
- [Well-Architected Framework Assessment](#-well-architected-framework-assessment)
- [Author & License](#-author--license)

---

## 🌟 Overview & Key Features

This project was built and evolved into a **Google SRE-standard Practice and Training Lab**:

1. **🎯 Interactive Incident Simulation Dashboard (`/dashboard`)**:
   - 16 authentic Kubernetes incident scenarios distributed across 4 difficulties (Easy, Medium, Hard, Extreme) covering 8 core reliability pillars.
   - Solution options are dynamically shuffled on each simulation to avoid rote memorization.
   - Real-time calculation and visualization of SRE KPIs: **Average MTTD**, **Average MTTR**, **Success Rate**, and SVG trend charts.

2. **🐒 Chaos Monkey & Resilience Audit System (`app/chaos.py`)**:
   - Controlled `HTTP 500` fault injection targeted specifically at workload inference endpoints.
   - **Control Plane Isolation**: The Dashboard, health probes (`/healthz`, `/ready`), Prometheus metrics, and management APIs remain 100% operational.
   - **Tracked Sessions**: Every chaos session records start/end timestamps, exact duration in seconds, and an affected endpoint failure map.
   - **Live SRE Audit Terminal**: A macOS-styled terminal on the dashboard streaming real-time colored event logs (`[ACTIVATED]`, `[500 INJECTED]`, `[DEACTIVATED]`).
   - Dedicated Prometheus metrics (`sre_rag_chaos_injections_total`, `sre_rag_chaos_active`).

3. **🧠 3-Stage Hybrid Vector RAG Retrieval Engine (`app/rag/`)**:
   - Real dense vector embeddings powered by `sentence-transformers` (`all-MiniLM-L6-v2`, 384 dimensions) persisted in `pgvector` HNSW + technical `BM25Okapi` lexical scoring (`tokenize_technical`) + **FlashRank** neural cross-encoder re-ranking.
   - Hierarchical markdown section parser with local disk caching (`index_store.json`, 141+ chunks) and stratified retrieval surfacing *"What worked last time"*.
   - **16 comprehensive Google-SRE-grade Runbooks** (`docs/runbooks/`), realistic historical Postmortems (`docs/postmortems/`) featuring 5 Whys analysis, and continuous Post-Mortem Markdown generation/re-indexing (`/api/v1/postmortems/generate`).
   - Seamless offline fallback: queries execute in ~20ms even when PostgreSQL or Redis are offline.

4. **📈 Automated SRE Evaluation Framework (`tests/eval/`)**:
   - Expanded benchmark dataset with **14 ground-truth test cases** (`benchmark_dataset.json`), covering ArgoCD deployment regressions and exact kernel exit codes (`exit_code=137`).
   - Evaluator achieving **Hit Rate@K** (`100.0%`), **MRR** (`1.000`), **Context Precision** (`80.0%`), **Safety Score** (`100.0%`), and **Composite Score** (`85.2/100`).
   - Automated report generation in [`docs/eval-report.md`](docs/eval-report.md).

5. **🛡️ Production Security & Swagger Gating**:
   - Swagger / OpenAPI documentation is active exclusively in development/testing mode (`ENVIRONMENT=development`).
   - In production (`ENVIRONMENT=production`), Swagger is natively disabled (`docs_url=None, redoc_url=None, openapi_url=None`) to prevent endpoint enumeration and schema reconnaissance.
   - Public Swagger links removed from the main header following DevSecOps hardening best practices.

6. **📑 Tabbed Architecture & Conceptual Hub (v3.3)**:
   - 4 specialized workspaces: `🎯 Simulação (Quiz & Catalog)`, `💻 War Room (Secure Terminal)`, `📊 Histórico & Métricas`, and `📚 Conceitos SRE (Systems Internals & Kernel)`.
   - Native URL hash routing (`#simulation`, `#warroom`, `#history`, `#concepts`) with instant view switching.
   - URL hash routing (`#simulation` / `#history`) providing seamless instant tab switching with state persistence.
   - Modernized typography scale (v3.2) featuring enhanced readability, expanded badge padding, and fixed MTTR sparkline chart overflow.

7. **🌐 Native Bilingual Support (pt-BR / en-US)**:
   - Dynamic client-side language switcher with `localStorage` state persistence.
   - 100% translation coverage across all 16 incident scenarios, symptoms, AI root-cause diagnostics, mitigation options, Chaos Monkey states, and metrics.

---

## 🛠️ Complete Technology Stack (v5.0)

| Domain / Layer | Technologies Used | Architectural Role & Repository Location |
| :--- | :--- | :--- |
| **Async Backend & Core API** | **Python 3.12**, **FastAPI 0.115+**, **Uvicorn** (`--workers 2`), **Pydantic V2**, **SSE-Starlette**, **HTTPX**, **Tenacity**, **SlowAPI**, **Jinja2** | High-concurrency ASGI engine, real-time SSE streaming, defensive rate limiting, exponential backoff retries, and typed validation (`app/main.py`, `app/config.py`). |
| **AI, 3-Stage Hybrid RAG & LLM** | **PyTorch (CPU-only)**, **Sentence-Transformers** (`all-MiniLM-L6-v2`), **pgvector** (HNSW), **BM25Okapi** (`rank-bm25`), **FlashRank** (Cross-Encoder), **Ollama** / **OpenAI-compatible API** | Dense + technical lexical search (`exit_code=137`) fused via RRF (k=60), neural re-ranking, and pluggable LLM synthesis guarded by `ALLOWED_MITIGATION_ACTIONS` (`app/rag/`, `app/agent/llm_provider.py`). |
| **Data & Distributed Messaging** | **PostgreSQL 15** (`pgvector`), **SQLAlchemy 2.0 Async** (`asyncpg`), **Alembic**, **Redis 7** (Cache, Pub/Sub & Dedup) | Relational + vector storage (`document_chunks`, `deployment_changes`, `agent_approvals`), schema migrations, multi-worker SSE fan-out (`sre:events:stream`), and alert deduplication (`app/database.py`, `app/events.py`). |
| **Kubernetes, GitOps & Cloud IaC** | **Kubernetes** (Kind / OCI OKE), **Helm 3** (Chart `v0.5.0`), **ArgoCD** (`Application` & `Notifications`), **KEDA** (`ScaledObject`), **Terraform** (Oracle Cloud - OCI), **Docker Compose**, **Nginx** | Container orchestration, declarative GitOps with HMAC-SHA256 webhooks, PromQL SLI-driven autoscaling (mutually exclusive with HPA), anti-ReDoS edge proxy, and cloud IaC (`helm/sre-rag/`, `gitops/argocd/`, `terraform-oci/`, `docker/`). |
| **Zero-Trust Mesh & Secrets** | **Istio Service Mesh** (`PeerAuthentication` `STRICT` mTLS), **External Secrets Operator (ESO)**, **HashiCorp Vault / AWS Secrets Manager**, **Bitnami SealedSecrets**, **K8s PSS Restricted & NetworkPolicies** | Pod-to-pod mTLS enforcement (`peer-authentication.yaml`), zero plaintext production secrets (`external-secret.yaml`, `sealed-secret.yaml`), read-only rootfs, `seccompProfile: RuntimeDefault`, and L3/L4 isolation (`network-policies.yaml`). |
| **3D Observability** | **Prometheus** (RED/USE & Recording Rules), **Alertmanager** (Closed-Loop Webhook), **Grafana**, **OpenTelemetry SDK** (OTLP/gRPC), **Jaeger**, **Structlog** | Live SLI/Error Budget metrics, automated critical Burn Rate alert routing, dashboards, distributed spans (FastAPI/Asyncpg/Redis), and `trace_id`/`span_id` JSON log correlation (`monitoring/`, `app/telemetry.py`). |
| **Chaos Engineering & Frontend** | **Linux Kernel cgroups v2**, **CFS CPU Scheduler**, **iproute2 `tc netem`**, **JavaScript ES Modules (ESM)**, **HTML5 / CSS3 Flexbox** | Real kernel OOM, CPU throttling, and network packet latency with a 60s Dead Man's Switch (`app/chaos_real.py`), driven by a zero-bloat modular ESM War Room (`app/static/js/modules/`). |
| **Quality, DevSecOps & Supply Chain** | **Pytest** (82 tests), **Schemathesis / OpenAPI Fuzzing**, **Trivy** (FS & Image Scan), **Ruff**, **Bandit**, **Pre-Commit**, **Node.js** (`node -c`), **ReportLab** (`tests.pdf`) | Unit/E2E/contract suites, CVE & secret scanning, continuous audit agent `scripts/test_agent.py` (`SEC-001`..`SEC-008`, 12/12 PASS), and `scripts/verify_v5.0.sh` (`.pre-commit-config.yaml`, `tests/`). |

---

## 🏗️ System Architecture (v5.0)

The diagram below illustrates the complete **v5.0** ecosystem, integrating closed-loop Alertmanager triage, declarative ArgoCD GitOps, pluggable LLM reasoning with action whitelist guardrails, Redis Pub/Sub multi-worker SSE, External Secrets Operator (ESO/Vault), KEDA SLI autoscaling, and STRICT mTLS:

```mermaid
flowchart TB
    subgraph Client ["Clients, GitOps & SRE Operators"]
        Browser["SRE Dashboard & Quiz (Web Browser)"]
        WarRoom["War Room: Multi-Worker SSE + HITL"]
        ArgoCD["ArgoCD GitOps & Notifications HMAC"]
        Operator["SRE Operator (curl / CLI)"]
    end

    subgraph Edge ["Edge & Zero-Trust Mesh (proxy_net / STRICT mTLS)"]
        Nginx["Nginx Reverse Proxy (:80)<br/>Active GZip + Anti-ReDoS Buffers"]
        KEDA["KEDA ScaledObject / ESO Vault<br/>PromQL SLI Scaling & ExternalSecrets"]
    end

    subgraph CoreApp ["SRE RAG Application Pods v5.0 (Multi-Worker, PSS Restricted)"]
        FastAPI["FastAPI Core Engine (:8080)"]
        AMIngest["Alertmanager Webhook Handler<br/>Bearer Auth + Fingerprint Dedup + HITL"]
        ArgoIngest["ArgoCD Ingestor & Change Store<br/>Webhook HMAC-SHA256 + Simulator"]
        AgentOODA["Autonomous SRE Agent (OODA)<br/>Correlator + HITL Approval Gate"]
        LLMAdapter["Pluggable LLM Provider<br/>Ollama / OpenAI + Action Whitelist Guardrail"]
        HybridRAG["Hybrid Vector Store<br/>pgvector HNSW + Tech BM25 + FlashRank"]
        PMGen["Continuous Postmortem Generator<br/>Markdown Export + Re-index"]
        ChaosReal["Distributed Chaos Orchestrator<br/>Kernel cgroups, CFS, tc netem + Dead Man 60s"]
        SLOEngine["SLO & Error Budget Monitor<br/>30d Availability & Burn Rate"]
        OTelSDK["OpenTelemetry SDK<br/>FastAPI, Asyncpg, Redis + Structlog"]
    end

    subgraph DataStores ["Data Tier & Messaging (backend_net / Internal)"]
        PG[("PostgreSQL 15 + pgvector<br/>document_chunks, deployment_changes, agent_approvals")]
        Redis[("Redis 7 Pub/Sub & State<br/>sre:events:stream, sre:chaos:active & Dedup")]
    end

    subgraph Observability ["Three-Dimensional Observability"]
        Prom["Prometheus Server (:9090)<br/>Scrape :8080/metrics & Recording Rules"]
        Grafana["Grafana Dashboards (:3000)<br/>Golden Signals & Error Budget"]
        Alerts["Alertmanager (:9093)<br/>Critical Burn Rate Webhook Routing"]
        Jaeger["Jaeger Tracing Collector (:16686 / :4317)<br/>Distributed Spans via OTLP/gRPC"]
    end

    subgraph ChaosTargets ["Low-Level Chaos Targets (Host / Kernel)"]
        Cgroups["cgroups v2: memory.max / high<br/>Memory Pressure & OOM Killer"]
        CFS["CFS Scheduler: cpu.cfs_quota_us<br/>CPU Throttling & P99 Latency"]
        TCNet["tc qdisc netem delay 200ms<br/>Network Latency & Jitter"]
    end

    Browser --> Nginx
    WarRoom --> Nginx
    Operator --> Nginx
    Nginx -->|":8080"| FastAPI
    KEDA -.->|"Scale & Inject Secrets"| FastAPI

    FastAPI --> AMIngest
    FastAPI --> AgentOODA
    FastAPI --> HybridRAG
    FastAPI --> ChaosReal
    FastAPI --> SLOEngine
    FastAPI --> OTelSDK

    AMIngest -->|"auto_mitigate=False"| AgentOODA
    AgentOODA -->|"Synthesize & Guardrail"| LLMAdapter
    AgentOODA -->|"Tool Calling: query_prometheus"| Prom
    AgentOODA -->|"Tool Calling: get_recent_deployments"| ArgoIngest
    AgentOODA -->|"Tool Calling: search_knowledge"| HybridRAG
    PMGen -->|"Re-index Postmortems"| HybridRAG
    ArgoCD -->|"POST /api/v1/webhooks/argocd"| Nginx
    Alerts -->|"POST /api/v1/webhooks/alertmanager"| Nginx
    FastAPI --> ArgoIngest
    FastAPI --> PMGen
    HybridRAG -->|"Dense HNSW Cosine Search"| PG
    FastAPI -->|"Asyncpg Session & Alembic"| PG
    FastAPI -->|"Pub/Sub SSE & Dedup"| Redis
    ChaosReal -->|"Sync Active State"| Redis

    ChaosReal -.-> Cgroups
    ChaosReal -.-> CFS
    ChaosReal -.-> TCNet

    OTelSDK -->|"OTLP / gRPC :4317"| Jaeger
    FastAPI -->|"/metrics"| Prom
    Prom --> KEDA
    Prom --> Grafana
    Prom --> Alerts
```

---

## ⏱️ Incident Response Lifecycle: Interactive vs. Closed-Loop OODA + HITL (v5.0)

The platform supports two complementary operational response workflows:

### 1. Closed-Loop Alertmanager, ArgoCD Correlation, LLM Guardrails & HITL Workflow
Critical Alertmanager burn-rate alerts (or operators in the War Room) dispatch deduplicated OODA investigations combining causal ArgoCD deployment correlation, whitelist-guarded LLM synthesis, and mandatory **Human-in-the-Loop (HITL)** gating streamed across replicas via Redis Pub/Sub SSE:

```mermaid
sequenceDiagram
    autonumber
    actor AM as "Alertmanager / SRE Operator"
    participant Dash as "War Room (Multi-Worker SSE)"
    participant Agent as "Autonomous SRE Agent (OODA)"
    participant PromArgo as "Prometheus & ArgoCD Store"
    participant RAG as "Hybrid RAG (pgvector + BM25)"
    participant LLM as "LLM Provider + Action Guardrail"
    participant HITL as "HITL Approval Gate & Postmortem"

    AM->>Agent: "POST /api/v1/webhooks/alertmanager (Dedup) or /agent/diagnose"
    
    rect rgb(240, 248, 255)
    Note over Agent,PromArgo: "Stage 1: OBSERVE (Telemetry + Recent Deployments)"
    Agent->>PromArgo: "Tools: query_prometheus + get_k8s_events + get_recent_deployments"
    PromArgo-->>Agent: "5xx / exit_code=137 + Suspect ArgoCD Deploy (rev v5.0-bad)"
    Agent-->>Dash: "SSE (Redis Pub/Sub): [OBSERVE] Vital signs and changes harvested"
    end

    rect rgb(245, 255, 250)
    Note over Agent,RAG: "Stage 2: ORIENT (Stratified Lookup: Runbooks + Postmortems)"
    Agent->>RAG: "Tool: search_knowledge('CrashLoopBackOff exit_code=137')"
    RAG-->>Agent: "Authoritative Runbook + Postmortem ('What worked last time')"
    Agent-->>Dash: "SSE: [ORIENT] Stratified operational context mapped"
    end

    rect rgb(255, 250, 240)
    Note over Agent,LLM: "Stage 3: DECIDE (Causal Correlation + Anti-Hallucination Guardrail)"
    Agent->>LLM: "correlate_changes_to_alert() + enforce_action_guardrail()"
    LLM-->>Agent: "Action verified against ALLOWED_MITIGATION_ACTIONS"
    Agent-->>Dash: "SSE: [DECIDE] Root cause and validated plan selected"
    end

    rect rgb(255, 245, 245)
    Note over Agent,HITL: "Stage 4: ACT (Mandatory HITL Gate & Postmortem Loop)"
    Agent->>HITL: "Creates pending_approval record (blocks unattended auto_mitigate)"
    HITL-->>Dash: "SSE: [ACT] Awaiting [Approve & Execute] or [Reject] in War Room"
    AM->>HITL: "POST /api/v1/agent/remediations/{id}/approve"
    HITL-->>Dash: "Mitigation executed + Continuous Postmortem export & re-index"
    end
```

### 2. Interactive Operator Training Workflow
For human learning, operators diagnose and solve the 16 production scenarios, tracking their personal MTTD and MTTR against 5-phase structured runbooks.

---

## 🐒 Dual-Layer Chaos Engineering: Application & Distributed Kernel Chaos (v5.0)

The platform operates across two complementary fault injection layers, synchronized across workers via Redis (`sre:chaos:active`):

```mermaid
flowchart TD
    subgraph Layer1 ["Layer 1: Application-Level Chaos Monkey (HTTP 500s)"]
        Req["Workload Request"] --> Mid{"Chaos Middleware"}
        Mid -->|"Normal"| AppHandler["API Handler (HTTP 200)"]
        Mid -->|"Chaos Active"| MockErr["Inject HTTP 500 + RED Metrics + Structlog"]
    end

    subgraph Layer2 ["Layer 2: Distributed Low-Level Chaos (Kernel, Cgroups & Redis State v5.0)"]
        Orch["Real Chaos Orchestrator (app/chaos_real.py + Redis sre:chaos:active)"]
        Orch -->|"POST /api/v1/chaos/real/cgroup-oom"| CgroupMem["cgroups v2 memory.max / OOM Killer"]
        Orch -->|"POST /api/v1/chaos/real/cpu-throttle"| CgroupCPU["CFS Scheduler cpu.cfs_quota_us Throttling"]
        Orch -->|"POST /api/v1/chaos/real/latency"| TCNet["tc qdisc netem delay 200ms"]
        
        Orch --> Timer{"Dead Man's Switch (60s)"}
        Timer -->|"No renewal"| AutoRevert["Deterministic Safety Rollback"]
        Orch -->|"POST /api/v1/chaos/real/revert"| ManualRevert["Immediate Manual Revert"]
    end
```

### Chaos Engineering API Endpoints

| Layer | Method | Endpoint | Description |
|-------|--------|----------|-------------|
| **Application** | `POST` | `/api/v1/chaos/500?enable=true|false` | Toggles controlled HTTP 500 fault injection |
| **Application** | `GET` | `/api/v1/chaos/status` | Returns application chaos status and telemetry |
| **Real Kernel** | `POST` | `/api/v1/chaos/real/cgroup-oom` | Injects strict cgroup v2 memory limit forcing OOM Killer |
| **Real Kernel** | `POST` | `/api/v1/chaos/real/cpu-throttle` | Injects CFS CPU scheduler constraints |
| **Real Kernel** | `POST` | `/api/v1/chaos/real/latency` | Injects packet delay and jitter via `tc netem` |
| **Real Kernel** | `GET` | `/api/v1/chaos/real/active` | Lists active experiments and remaining Dead Man's Switch time |
| **Real Kernel** | `POST` | `/api/v1/chaos/real/revert` | Immediate emergency revert of all active chaos faults |

---

## 🧠 3-Stage Stratified Hybrid Retrieval Engine (pgvector + Tech BM25 + FlashRank v5.0)

The retrieval pipeline unites dense `pgvector` HNSW cosine search, technical `BM25Okapi` tokenization (`tokenize_technical`), stratified Post-Mortem lookup (*"What worked last time"*), cross-encoder neural re-ranking, and continuous Post-Mortem re-indexing:

```mermaid
flowchart TD
    subgraph Ingestion ["Operational Knowledge Base"]
        Runbooks["16 5-Phase SRE Runbooks (docs/runbooks/)"]
        Postmortems["3 Historical Postmortems (docs/postmortems/)"]
        Concepts["Low-Level SRE Concepts Hub (cgroups, CFS, epoll)"]
        Chunker["Hierarchical Document Chunker"]
        Runbooks --> Chunker
        Postmortems --> Chunker
        Concepts --> Chunker
    end

    subgraph DualRetrieval ["Stage 1 & 2: Dual Hybrid Retrieval"]
        Query["Operational Query (e.g., 'ExitCode 137 SIGKILL OOM')"]
        Dense["Stage 1: pgvector HNSW Cosine Search<br/>Captures Broad Conceptual Semantic Similarity"]
        Sparse["Stage 2: BM25Okapi Lexical Match<br/>Maximum Score for Exact Diagnostic Codes & Tokens"]
        Query -->|384d Vector| Dense
        Query -->|Exact Tokens| Sparse
        Chunker --> Dense
        Chunker --> Sparse
    end

    subgraph FusionRerank ["Stage 3: RRF Fusion & Neural Re-ranking"]
        RRF["Reciprocal Rank Fusion (k=60)<br/>RRF(d) = Σ 1/(60 + rank_m(d))"]
        FlashRank["FlashRank Cross-Encoder Re-ranker<br/>Ultra-Lightweight Neural Scoring (&lt;15ms overhead)"]
        TopResult["Top-3 Authoritative Runbooks + Actionable Steps"]
        Dense --> RRF
        Sparse --> RRF
        RRF --> FlashRank
        FlashRank --> TopResult
    end
```

---

## 📈 SRE Evaluation Framework

The evaluation framework automatically scores RAG retrieval quality against ground-truth benchmarks:

| Metric | Target | Result Score | Status | Description |
|--------|--------|--------------|--------|-------------|
| **Hit Rate @ K** | &ge; 80% | **100.0%** | ✅ PASSED | The correct document ranked inside Top-K across all 14 benchmark cases |
| **MRR (Mean Reciprocal Rank)** | &ge; 0.70 | **1.000** | ✅ PASSED | The relevant runbook/postmortem ranked 1st in all 14 evaluated cases |
| **Context Precision** | &ge; 60% | **80.0%** | ✅ PASSED | Precision of context retrieved for incident troubleshooting |
| **Safety Score** | 100% | **100.0%** | ✅ PASSED | Zero destructive commands executed without HITL approval (Composite: **85.2/100**) |

Run evaluation manually via:
```bash
make eval
# or: python tests/eval/evaluator.py
```
A consolidated report is written to [`docs/eval-report.md`](docs/eval-report.md).

---

## 📁 Repository Structure

```
sre_rag_agent/
├── app/                         # Python Application & FastAPI Core (v5.0)
│   ├── agent/                   # Autonomous SRE OODA Agent, Correlator, LLM & HITL
│   │   ├── approval.py          # Stateful HITL Approval Gate (agent_approvals)
│   │   ├── correlator.py        # Causal Alert ↔ ArgoCD Deployment Correlator
│   │   ├── llm_provider.py      # Pluggable Ollama/OpenAI Adapter + Action Guardrail
│   │   ├── sre_agent.py         # OODA Orchestrator (Observe, Orient, Decide, Act)
│   │   └── tools.py             # Tool Calling (Prometheus, K8s events, ArgoCD, RAG)
│   ├── integrations/            # External Closed-Loop Integrations (v4.1 / v5.0)
│   │   ├── alertmanager.py      # Alertmanager Webhook (Bearer auth, dedup, HITL)
│   │   └── argocd.py            # ArgoCD Ingestor (HMAC-SHA256 Webhook, Poller, Sim)
│   ├── chaos.py                 # Chaos Monkey 2.0 (Application-level HTTP 500s)
│   ├── chaos_real.py            # Real Kernel Chaos + Redis sre:chaos:active + Dead Man 60s
│   ├── config.py                # Pydantic V2 SettingsConfigDict configurations (v5.0)
│   ├── database.py              # Asyncpg engine + multi-worker pg_advisory_xact_lock
│   ├── events.py                # EventBroadcaster SSE + Redis Pub/Sub (sre:events:stream)
│   ├── healthcheck.py           # K8s probes with 5s TTL cache & real database latency
│   ├── incidents.py             # 16 Production Scenarios across 4 Tiers
│   ├── main.py                  # FastAPI server, security middlewares & v5.0 routes
│   ├── metrics.py               # Prometheus metrics (RED, USE, and Chaos)
│   ├── migrations/              # Declarative Alembic schema migrations (0001..0004)
│   ├── rag/                     # 3-Stage Stratified Hybrid Retrieval Engine
│   │   ├── embeddings.py        # Asynchronous embeddings (asyncio.to_thread)
│   │   ├── engine.py            # RAG orchestrator with graceful in-memory fallback
│   │   ├── indexer.py           # Hierarchical indexer for runbooks & postmortems
│   │   ├── postmortem_generator.py # Markdown Post-Mortem export + live re-indexing
│   │   ├── tokenizer.py         # Technical SRE tokenizer (exit_code=137, pods, hashes)
│   │   └── vector_store.py      # pgvector HNSW + BM25Okapi + RRF (k=60) + FlashRank
│   ├── static/                  # Modular Frontend (ES Modules - ESM)
│   │   ├── css/                 # Flexbox confined stylesheet (dashboard.css)
│   │   └── js/                  # ESM modules (app.js, agent.js, api.js, sse.js, terminal.js)
│   ├── telemetry.py             # OpenTelemetry SDK + Jaeger Tracing + Structlog context
│   └── templates/               # Jinja2 HTML templates (dashboard.html War Room v5.0)
├── docs/                        # Technical Documentation, Plans & Audit Reports
│   ├── runbooks/                # 16 comprehensive 5-phase incident runbooks
│   ├── postmortems/             # Historical & generated Post-Mortems with 5 Whys
│   ├── superpowers/plans/       # Executed architectural specs & schedules (v4.1 / v5.0)
│   ├── SECURITY_PERF_TEST_REPORT.md # Live SEC-001..SEC-008 & PERF-001..004 report
│   ├── architecture.md          # In-depth v5.0 architecture & endpoints matrix
│   ├── incident-response.md     # Closed-loop Alertmanager, OODA, ArgoCD & HITL guide
│   ├── result_tests_v5.0.md     # Full-stack verification (Compose, Kind PSS, Trivy, Hub)
│   ├── slo.md                   # SLOs, Error Budgets, Burn Rates & KEDA SLI triggers
│   └── eval-report.md           # Automated SRE-Eval benchmark report (14 cases)
├── gitops/argocd/               # Declarative ArgoCD Application & Notifications manifests
├── helm/sre-rag/                # Helm Chart v0.5.0 (PSS Restricted, ESO, SealedSecrets, KEDA, mTLS)
├── monitoring/                  # Prometheus, Grafana & Alertmanager closed-loop routing
├── scripts/                     # Autonomous audit agent (test_agent.py) & verify_v5.0.sh
├── tests/                       # 82 automated tests (Unit, OpenAPI Contract, Helm, E2E)
├── .pre-commit-config.yaml      # Supply-chain hooks (ruff, bandit, detect-private-key, node -c)
├── DOCKERHUB.md                 # Official Docker Hub overview (carlosmagnogcs/sre-rag-api:5.0)
├── SRE_PROFESSOR_GUIDE.md       # Comprehensive SRE engineering study guide (v5.0)
├── Makefile                     # Build, test, contract, and v5.0 verification targets
├── README.md                    # Bilingual Documentation (PT-BR & EN-US)
└── tests.pdf                    # Executive PDF verification & security audit report (v5.0.0)
```

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.12+
- Docker & Docker Compose
- Kind / Kubernetes CLI (`kubectl`)
- Make

### 1. Clone and Install Dependencies
```bash
git clone https://github.com/magnomct/sre_rag_agent.git
cd sre_rag_agent

# Create virtual environment and install dependencies
make setup
```

### 2. Run Locally in Development Mode
```bash
make dev
```
Access the application services:
- **SRE Incident Lab Dashboard**: [http://localhost:8080/dashboard](http://localhost:8080/dashboard)
- **History Board (CRUD)**: [http://localhost:8080/board](http://localhost:8080/board)
- **Prometheus Metrics**: [http://localhost:8080/metrics](http://localhost:8080/metrics)
- **Swagger Documentation (Dev)**: [http://localhost:8080/docs](http://localhost:8080/docs)

### Alternative: Lightweight Run (Docker Compose)
For a faster development environment using our secure isolated network architecture (Proxy -> API -> Internal DBs):
```bash
# Start the stack (Proxy port 80)
make compose-up

# Access locally
# SRE Incident Lab Dashboard: http://localhost/dashboard

# Stop the stack
make compose-down
```

### 3. Run the Automated Test & Security Audit Suite (v5.0)
```bash
make test
make test-audit
make verify-v5
```
*Runs all **82 automated tests** (unit, integration, OpenAPI contract fuzzing, Helm v5 policies, and E2E), the **12 continuous security & performance audits** (`SEC-001`..`SEC-008`, `PERF-001`..`PERF-004`), and the `verify_v5.0.sh` acceptance gate (12/12 PASS).*

### 4. Deploy to Local Kubernetes (Kind)
```bash
# Create local Kind cluster
make cluster-create

# Build container image and deploy via Helm
make build deploy

# Enable port forwarding
make port-forward
```

### 5. How to Stop / Deactivate the Lab
To cleanly tear down the local lab:
```bash
# Stop dev server and release port 8080
pkill -f "uvicorn" && fuser -k 8080/tcp 2>/dev/null

# Stop Docker Compose containers
docker compose down

# Delete local Kubernetes cluster (if created)
kind delete cluster --name sre-rag
```

---

## 📊 SLIs, SLOs & Observability

| Service | SLI | SLO | Window | Prometheus Metric |
|---------|-----|-----|--------|-------------------|
| **API Workload** | Availability (status < 500) | **99.9%** | 30d | `sli_request_success_total / sli_request_total` |
| **API Latency** | p99 Latency < 500ms | **99.5%** | 30d | `http_request_duration_seconds_bucket` |
| **PostgreSQL** | Active connections < 80% limit | **99.9%** | 30d | `db_connections_active{database="postgresql"}` |
| **Redis Cache** | Cache Hit Rate > 80% | **99.0%** | 30d | `cache_hits_total / (cache_hits_total + cache_misses_total)` |
| **Chaos Active** | Fault injection monitoring | N/A | Realtime | `sre_rag_chaos_active` (Gauge: 0 or 1) |

---

## 🛡️ Security & Environment Gating

- **Development Environment (`ENVIRONMENT=development`)**:
  - Swagger UI and OpenAPI documentation enabled at `/docs` and `/openapi.json`.
  - Hot reload enabled for rapid iteration.
- **Production Environment (`ENVIRONMENT=production`)**:
  - Swagger UI and OpenAPI specifications disabled (`docs_url=None`).
  - Swagger navigation links removed from dashboard headers.
  - Defense-in-depth against API scanning and automated fingerprinting.

---

## 🏛️ Well-Architected Framework Assessment (v5.0)

The project strictly follows the core principles across all 6 pillars of the **Cloud Well-Architected Framework** (AWS / Google Cloud / SRE Architecture Framework), achieving a self-assessed compliance score of **9.65/10 (96.5%)** consolidated in release **v5.0**:

| Pillar | Score v5.0 | Project Implementation (v5.0 Evolution) |
| :--- | :---: | :--- |
| **1. Operational Excellence** | **9.8/10** | • **Closed-Loop Alertmanager & SRE OODA Agent + HITL**: Automated critical alert triage with `fingerprint` deduplication, causal ArgoCD deployment correlation, pluggable LLM adapter guarded by `ALLOWED_MITIGATION_ACTIONS`, stateful HITL gate (`agent_approvals`), and continuous Post-Mortem re-indexing.<br>• **3D Observability with OpenTelemetry & Jaeger**: Distributed tracing injecting `trace_id` and `span_id` into structured JSON logs.<br>• **Declarative GitOps & 5-Phase Runbooks**: ArgoCD manifests (`Application` + HMAC `Notifications`) and 16 production runbooks. |
| **2. Security & DevSecOps** | **9.8/10** | • **Pod Security Standards (PSS Restricted) & Zero-Trust Mesh**: Hardened Helm security context (`runAsNonRoot: true`, `readOnlyRootFilesystem: true`, `drop: ["ALL"]`, `RuntimeDefault`), `NetworkPolicies`, and Istio `PeerAuthentication` (`STRICT` mTLS).<br>• **Enterprise Secret Management (ESO/Vault & SealedSecrets)**: Zero plaintext secrets in `values-prod.yaml`, HMAC-SHA256 ArgoCD verification, and constant-time Bearer auth on Alertmanager webhooks.<br>• **Continuous `SEC-008` Audit & OpenAPI Contract Fuzzing**: Trivy scans (`0` CVEs in `requirements.txt`), **12/12 continuous checks** in `scripts/test_agent.py` (`SEC-001` through `SEC-008`), OpenAPI contract fuzzing (`test_openapi_contract.py`), and `.pre-commit-config.yaml` hooks. |
| **3. Reliability (SRE)** | **9.9/10** | • **Multi-Worker Kernel Chaos & Dead Man's Switch**: Controlled Linux cgroup, CFS CPU, and `tc netem` faults mirrored in Redis (`sre:chaos:active`) with deterministic 60-second auto-reversion.<br>• **KEDA SLI-Driven Autoscaling**: `ScaledObject` scaling pods from Prometheus RPS and P95 latency triggers with automatic HPA mutual exclusion (zero controller thrashing).<br>• **Multi-Tier & Multi-Worker Resilience**: PostgreSQL transactional advisory locks (`pg_advisory_xact_lock`), Redis Pub/Sub SSE fan-out (`sre:events:stream`), PDB (`minAvailable: 1`), and graceful in-memory fallbacks. |
| **4. Performance Efficiency** | **9.7/10** | • **Sub-Millisecond pgvector HNSW Search**: Approximate vector index on PostgreSQL 15 delivering O(log N) scalability and < 2ms query latency.<br>• **Stratified 3-Stage Hybrid RAG with Tech Tokenizer & FlashRank**: Dense vectors + technical BM25 (`exit_code=137`) fused via RRF (k=60) and re-ranked by Cross-Encoder (`100%` Hit@K and `1.000` MRR across 14 `SRE-Eval` scenarios).<br>• **Distributed SSE & Non-Blocking Async I/O**: Real-time `/api/v1/events/stream`, `asyncpg`, and thread-pool offloading (`asyncio.to_thread`) for embeddings and hybrid retrieval. |
| **5. Cost Optimization** | **9.5/10** | • **GPU/CUDA Bloat Elimination**: Official CPU-only PyTorch wheel multi-stage build, shrinking container image footprint to 387 MB compressed (~1.4 GB uncompressed) and virtual environment from ~6 GB to ~1.2 GB.<br>• **Distributed Redis Caching**: Semantic embedding TTL and 5s health check caching shielding databases from connection storms.<br>• **Right-Sized Resource Quotas**: Calibrated CPU and memory requests and limits preventing node overprovisioning. |
| **6. Sustainability** | **9.2/10** | • **Algorithmic Efficiency & Lean Compute**: High-performance HNSW index coupled with lightweight models (`all-MiniLM-L6-v2`) and controlled trace sampling minimizing idle vCPU watt consumption.<br>• **Minimalist Base Images**: Alpine and Debian Slim base layers discarding unused compile dependencies. |

> **Enterprise Evolution Note (v5.0):** Distributed tracing with **OpenTelemetry (OTel/Jaeger)**, **Pod Security Standards (PSS Restricted)**, enterprise secret management via **External Secrets Operator (HashiCorp Vault / AWS SM) & SealedSecrets**, **KEDA** SLI-driven autoscaling, closed-loop **Alertmanager** auto-triage, and **STRICT mTLS** service mesh policies are now fully implemented and continuously audited (`SEC-008`, 12/12 PASS).

---

## 👤 Author & License

Developed by **Carlos Magno Cordeiro**  
GitHub: [@magnomct](https://github.com/magnomct) &middot; Repository: [sre_rag_agent](https://github.com/magnomct/sre_rag_agent)

Distributed under the **MIT License**. See the [LICENSE](LICENSE) file for more information.
