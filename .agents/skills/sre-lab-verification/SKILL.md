---
name: sre-lab-verification
description: >-
  Use when verifying the SRE RAG Agent full-stack locally in Docker Compose (pgvector, Redis, Jaeger, Nginx),
  deploying to a local Kind Kubernetes cluster with Helm PSS Restricted, running Trivy container/filesystem scans,
  or publishing tagged images to Docker Hub.
---

# SRE Lab Full-Stack Verification Runbook

## 1. Offline Gate
- Run `bash scripts/verify_v5.0.sh` (12/12 checks for `v5.0.1` / Helm Chart `v0.5.1`, incl. OpenAPI contract tests, StatefulSet PSS Restricted, KEDA 5xx filter & `SEC-008`) and `helm lint helm/sre-rag/`.

## 2. Docker Compose (`pgvector:pg15` + Redis + Jaeger + Nginx)
- Check port `8000` availability before starting `proxy`; if occupied on host, test Nginx via an ephemeral container on `sre_rag_proxy_net` mapped to another host port (e.g., `-p 8089:80`).
- Database credentials: `POSTGRES_USER=sre_user`, `POSTGRES_DB=sre_rag`.
- Verify `vector` extension and HNSW index on `document_chunks`:
  `docker compose exec -T postgres psql -U sre_user -d sre_rag -c "\d document_chunks"`
- Verify live SSE (`/api/v1/events/stream`), closed-loop Alertmanager webhook dedup (`POST /api/v1/webhooks/alertmanager`), and Jaeger services (`http://localhost:16686/api/services`).

## 3. Kind + Helm PSS Restricted
- Create `sre-rag` namespace and `secret/sre-rag-db-credentials` (`postgres-password`) before or alongside install.
- Load local images (`kind load docker-image ... --name sre-rag`) and pass `--set monitoring.serviceMonitor.enabled=false` if Prometheus Operator CRDs are absent.
- Test `/healthz`, `/ready`, `/api/v1/agent/diagnose`, and `/api/v1/chaos/real/*` via `kubectl port-forward`; clean up the Kind cluster after verification unless asked to keep it.

## 4. Trivy & Docker Hub Release
- Run FS scan: `docker run --rm -v "$PWD:/work" aquasec/trivy:latest fs --severity HIGH,CRITICAL --no-progress /work/app`
- Run image scan: `docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:latest image --severity HIGH,CRITICAL --no-progress <image:tag>`
- When publishing to Docker Hub (`carlosmagnogcs/sre-rag-api`), build with `-f docker/Dockerfile ./app/`, push version tag + `:latest`, and update the real `sha256:...` digest in `DOCKERHUB.md`.
