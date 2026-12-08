from pathlib import Path
import yaml

REPO = Path(__file__).resolve().parent.parent


def test_argocd_application_and_notifications_manifests_are_valid():
    app_path = REPO / "gitops" / "argocd" / "application.yaml"
    notif_path = REPO / "gitops" / "argocd" / "notifications-cm.yaml"
    readme_path = REPO / "gitops" / "argocd" / "README.md"

    app_yaml = yaml.safe_load(app_path.read_text(encoding="utf-8"))
    notif_yaml = yaml.safe_load(notif_path.read_text(encoding="utf-8"))
    readme_text = readme_path.read_text(encoding="utf-8")

    assert app_yaml["apiVersion"] == "argoproj.io/v1alpha1"
    assert app_yaml["kind"] == "Application"
    assert app_yaml["spec"]["source"]["path"] == "helm/sre-rag"
    sync_policy = app_yaml["spec"]["syncPolicy"]
    assert sync_policy["automated"]["prune"] is True
    assert sync_policy["automated"]["selfHeal"] is True
    assert "CreateNamespace=true" in sync_policy["syncOptions"]

    notif_data = str(notif_yaml["data"])
    assert notif_yaml["kind"] == "ConfigMap"
    assert "on-sync-succeeded" in notif_data
    assert "on-health-degraded" in notif_data
    assert "/api/v1/webhooks/argocd" in notif_data
    for field in (
        "app_name",
        "namespace",
        "revision",
        "previous_revision",
        "sync_status",
        "health_status",
    ):
        assert field in notif_data
    assert "$webhook-hmac-secret" in notif_data
    assert "file:///" not in readme_text
