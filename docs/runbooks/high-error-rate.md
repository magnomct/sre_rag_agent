# Runbook: High Error Rate

## Alert

`SLOAvailabilityBurnRateCritical` / `SLOAvailabilityBurnRateWarning`

## Severity

- **Warning**: Burn rate > 6x (1h) AND > 3x (6h)
- **Critical**: Burn rate > 14.4x (1h) AND > 6x (6h)

## Impact

Error budget sendo consumido rapidamente. Usuários recebendo erros 5xx.

## Diagnóstico

### 1. Identificar a taxa de erros

```promql
# Error rate geral
sum(rate(http_requests_total{status_code=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) * 100

# Error rate por endpoint
sum(rate(http_requests_total{status_code=~"5.."}[5m])) by (endpoint) / sum(rate(http_requests_total[5m])) by (endpoint) * 100

# Burn rate multi-window (1h e 6h) e status de Chaos
slo:availability:burn_rate1h
slo:availability:burn_rate6h
sre_rag_chaos_active
```

### 2. Verificar status dos pods

```bash
# Pods em erro
kubectl get pods -n sre-rag -o wide

# Eventos recentes
kubectl get events -n sre-rag --sort-by='.lastTimestamp' | tail -20

# Logs de erro
kubectl logs -n sre-rag -l app.kubernetes.io/name=sre-rag-api --tail=200 --since=15m | jq 'select(.level == "error")'
```

### 3. Verificar dependências

```bash
# Health check completo, Error Budget e fila HITL/ArgoCD (v5.0.1)
curl -s http://localhost:8080/api/v1/health/dependencies | jq
curl -s http://localhost:8080/api/v1/slo/error-budget | jq
curl -s "http://localhost:8080/api/v1/argocd/deployments?namespace=sre-rag&app_name=sre-rag-api&window_minutes=60" | jq
curl -s "http://localhost:8080/api/v1/agent/remediations?status=pending_approval" | jq

# PostgreSQL
kubectl exec -n sre-rag pod/postgresql-0 -- pg_isready

# Redis
kubectl exec -n sre-rag pod/redis-0 -- redis-cli ping
```

### 4. Verificar deploy recente

```bash
# Histórico de releases
helm history sre-rag -n sre-rag

# Último deploy
kubectl rollout history deployment/sre-rag-api -n sre-rag
```

## Mitigação

### Se causado por deploy recente (GitOps ArgoCD vs. Helm standalone)

```bash
# Em clusters geridos pelo ArgoCD (syncPolicy.automated.selfHeal: true), reverter de forma declarativa no Git
# (evita pod thrashing onde o ArgoCD desfaz um helm rollback imperativo):
git revert <bad_commit_sha> && git push origin main

# Em clusters Helm standalone (ou após suspender selfHeal na Application sre-rag-agent):
helm rollback sre-rag -n sre-rag

# Verificar estabilização do rollout
kubectl rollout status deployment/sre-rag-api -n sre-rag
```

### Se causado por dependência (PostgreSQL/Redis)

```bash
# Reiniciar PostgreSQL
kubectl delete pod postgresql-0 -n sre-rag

# Reiniciar Redis
kubectl delete pod redis-0 -n sre-rag
```

### Se causado por sobrecarga

```bash
# Escalar
kubectl scale deployment sre-rag-api -n sre-rag --replicas=5

# Verificar HPA
kubectl get hpa -n sre-rag
```

## Resolução

Confirme que o burn rate voltou ao normal:

```promql
slo:availability:burn_rate1h < 1
```

## Pós-Incidente

- [ ] Documentar timeline do incidente
- [ ] Calcular impacto no error budget
- [ ] Criar postmortem se SEV-1 ou SEV-2
- [ ] Adicionar action items para prevenir recorrência
