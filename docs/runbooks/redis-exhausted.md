# Runbook: Redis Connection Pool Exhaustion

## Alert

`RedisTooManyConnections` / `RedisConnectionPoolExhausted`

## Severity

- **Major (SEV-2)**: O Redis atingiu 100% da sua capacidade máxima de conexões (`maxclients`), rejeitando novos clientes.

## Impact

A API não consegue ler nem escrever no cache Redis, gerando erros `redis.exceptions.ConnectionError: ERR max number of clients reached`. Consequentemente, todas as requisições caem como cache miss no PostgreSQL, elevando drasticamente a latência e consumindo o Error Budget.

## Diagnóstico

### 1. Inspecionar conexões ativas no Redis
```bash
kubectl exec -n sre-rag pod/redis-0 -- redis-cli info clients
kubectl exec -n sre-rag pod/redis-0 -- redis-cli info stats | grep rejected_connections
```
Observe os campos:
- `connected_clients`: Número de clientes conectados.
- `blocked_clients`: Requisições em espera de conexão.
- `maxclients`: Limite absoluto configurado.

### 2. Verificar consultas no Prometheus
```promql
# Percentual de conexões ativas no Redis
redis_connected_clients / redis_config_maxclients * 100

# Erros de conexão na API
rate(redis_connection_errors_total[5m])
```

### 3. Analisar comportamento da API
Verifique se houve vazamento de conexões (connection leaks) em workers assíncronos ou conexões não reutilizadas na classe `RAGEngine` ([app/rag/engine.py]).

## Mitigação

### 1. Aumento emergencial de `maxclients` e reciclagem de conexões ociosas
Se o container `sts/redis` possui folga de memória abaixo do `limits.memory`, ajuste dinamicamente sem reinício (persistindo em seguida em `helm/sre-rag/values-prod.yaml` para o ArgoCD `selfHeal` não reverter):
```bash
kubectl exec -n sre-rag pod/redis-0 -- redis-cli config set timeout 300
kubectl exec -n sre-rag pod/redis-0 -- redis-cli config set maxclients 2000
```

### 2. Ajustar Connection Pooling e Cooldown na Aplicação (`v5.0.1`)
Revise os limites por worker do connection pool no `sre-rag-api-config` (`app/config.py` suporta `REDIS_MAX_CONNECTIONS` e circuit breaker automático `REDIS_COOLDOWN_SECONDS`):
```yaml
REDIS_MAX_CONNECTIONS: "16"
REDIS_COOLDOWN_SECONDS: "30"
```
Reaplique a configuração e realize um rollout ordenado:
```bash
kubectl rollout restart deployment/sre-rag-api -n sre-rag
```

> ⚠️ **Anti-Pattern**: Reiniciar abruptamente o pod do Redis descarta todos os dados da memória volátil e causa uma tempestade de requisições diretas (cache stampede) no PostgreSQL.

## Resolução

1. Confirme que o número de conexões retornou a um patamar saudável (< 70% do limite):
```bash
kubectl exec -n sre-rag pod/redis-0 -- redis-cli info clients | grep connected_clients
```
2. Valide que a taxa de acerto de cache (cache hit rate) voltou a subir:
```bash
curl -s http://localhost:8080/metrics | grep cache_hits_total
```

## Pós-Incidente

- [ ] Implementar Connection Pooling com encerramento garantido de conexões (context managers) na aplicação.
- [ ] Configurar alerta preditivo quando `connected_clients` ultrapassar 80% do `maxclients`.
