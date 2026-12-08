# Service Level Objectives (SLOs)

Este documento define as metas de confiabilidade (SLOs) estabelecidas para os microsserviços do **SRE Production Lab**. Estas métricas são fundamentais para equilibrar inovação com confiabilidade.

## SLOs Definidos

| Serviço | SLI (Indicador) | SLO (Objetivo) | Janela | Descrição |
|---------|-----------------|----------------|--------|-----------|
| **API RAG** | **Availability:** `% requests com HTTP < 500` | 99.9% | 30 dias | Alta disponibilidade para consultas do usuário. Permite ~43 minutos de indisponibilidade por mês. |
| **API RAG** | **Latency:** `% requests < 500ms` | 99.5% | 30 dias | Respostas rápidas para manter a experiência do usuário fluída. |
| **PostgreSQL** | **Capacity:** `% conexões ativas / max conexões` | < 80% | Instantâneo | Evita exaustão do pool de conexões (saturação). |
| **Redis** | **Performance:** `% cache hit rate` | > 80% | 30 dias | Garante que o cache está sendo efetivo para reduzir carga e latência. |

## Error Budget e Burn Rate

Com um SLO de **99.9%** para Disponibilidade em 30 dias:
- **Error Budget Total:** 0.1% das requisições (ou ~43.2 minutos de downtime contínuo).
- Adotamos o modelo de **Multi-window Burn Rate** do Google SRE Workbook para alertas.

### Alertas de Burn Rate

Alertas não são disparados por falhas isoladas, mas sim pelo consumo acelerado do Error Budget.

| Severidade | Burn Rate | Janela Analisada | Consumo do Budget | Ação Esperada |
|------------|-----------|------------------|-------------------|---------------|
| **CRITICAL** | `> 14.4x` | 1 hora | Consome 2% do budget de 30 dias em 1 hora | Investigação imediata. Pode acionar pager. (MTTD esperado: < 5 min) |
| **WARNING** | `> 6x` | 6 horas | Consome 5% do budget de 30 dias em 6 horas | Cria ticket/alerta no Slack para investigação no horário comercial. |

## Monitoramento PromQL (Recording Rules)

O Prometheus pre-computa os SLIs usando Recording Rules para otimizar os dashboards e alertas:

- Disponibilidade (1h): `sli:availability:ratio_rate1h`
- Burn Rate (1h): `slo:availability:burn_rate1h`

Se `slo:availability:burn_rate1h > 14.4` E `slo:availability:burn_rate6h > 6`, o Alertmanager emite um alerta **CRITICAL**.


## API de Monitoramento Dinâmico de Error Budget (v4.0)

A partir da versão 4.0, o laboratório expõe a rota `GET /api/v1/slo/error-budget` que computa em tempo real:
- Disponibilidade atual em janela de 30 dias.
- Percentual de Error Budget consumido e restante relativo à meta de 99.9%.
- Status operacional do serviço:
  - `healthy`: Burn rate normal, budget preservado.
  - `warning`: Burn rate elevado, atenção operacional recomendada.
  - `critical`: Risco iminente de violação de SLA — acionamento de políticas de freeze de deploy.

## Autoscaling Orientado a SLIs (KEDA) & Auto-Triagem de Burn Rate (v5.0)

Na versão 5.0, os SLIs deixam de ser apenas observacionais e passam a acionar elasticidade e diagnóstico closed-loop:
- **KEDA `ScaledObject` (`helm/sre-rag/templates/keda-scaledobject.yaml`):** Quando `keda.enabled=true` (excluindo mutuamente o HPA nativo baseado apenas em CPU/memória), o KEDA escala os pods da API diretamente a partir de dois triggers PromQL:
  1. **Throughput SLI:** `sum(rate(http_requests_total{job="sre-rag-api"}[1m])) > 50` (RPS por réplica).
  2. **Tail Latency SLI (P95):** `histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket{job="sre-rag-api"}[2m])) by (le)) > 0.5` (500ms).
- **Roteamento Closed-Loop no Alertmanager (`monitoring/alertmanager/alertmanager.yml`):** Violações de Burn Rate `severity="critical"` são encaminhadas automaticamente para `POST /api/v1/webhooks/alertmanager` com autenticação Bearer, deduplicação por `fingerprint` e abertura imediata de investigação OODA retida em `pending_approval` (HITL) no War Room.
