# GitOps Declarativo com ArgoCD — SRE RAG Agent v5.0

Este diretório contém os manifestos declarativos do **ArgoCD (`argoproj.io/v1alpha1`)** e do **ArgoCD Notifications** que alimentam automaticamente o motor de **Change Correlation** (`/api/v1/webhooks/argocd`) do Agente SRE.

## Arquivos

- [`application.yaml`](./application.yaml): Define a `Application` apontando para [`helm/sre-rag`](../../helm/sre-rag) (`values.yaml` + `values-prod.yaml`) com `prune: true`, `selfHeal: true` e `CreateNamespace=true` (compatível com `global.createNamespace: false` no Helm Chart).
- [`notifications-cm.yaml`](./notifications-cm.yaml): Configura `argocd-notifications-cm` com os gatilhos `on-sync-succeeded` e `on-health-degraded`, enviando payloads JSON compatíveis com `ArgoCDWebhookPayload` (`app/integrations/argocd.py`) e referenciando `$webhook-hmac-secret` via Kubernetes Secret (zero credenciais em texto plano no Git).

## Como Aplicar no Cluster

1. Provisione o segredo do ArgoCD Notifications (ou sincronize via External Secrets Operator):
   ```bash
   kubectl patch secret argocd-notifications-secret -n argocd \
     --type merge -p '{"stringData":{"webhook-hmac-secret":"sha256=<HMAC_CONFIGURADO>"}}'
   ```
2. Aplique o ConfigMap de notificações e a Application:
   ```bash
   kubectl apply -f gitops/argocd/notifications-cm.yaml
   kubectl apply -f gitops/argocd/application.yaml
   ```
