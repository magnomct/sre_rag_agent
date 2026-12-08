from pathlib import Path
import subprocess
import yaml

REPO = Path(__file__).resolve().parent.parent


def render_helm(*set_args: str) -> list[dict]:
    cmd = ["helm", "template", "sre-rag", str(REPO / "helm" / "sre-rag")]
    for s in set_args:
        cmd.extend(["--set", s])
    out = subprocess.check_output(cmd, text=True)
    return [doc for doc in yaml.safe_load_all(out) if doc]


def test_helm_external_secrets_and_pss_restricted_integrity():
    docs = render_helm("externalSecrets.enabled=true")
    kinds = [d["kind"] for d in docs]
    assert "ExternalSecret" in kinds

    ext = next(d for d in docs if d["kind"] == "ExternalSecret")
    assert ext["spec"]["target"]["name"] == "sre-rag-app-secrets"

    dep = next(
        d for d in docs if d["kind"] == "Deployment" and d["metadata"]["name"] == "sre-rag-api"
    )
    pod_sec = dep["spec"]["template"]["spec"]["securityContext"]
    ctr = dep["spec"]["template"]["spec"]["containers"][0]
    ctr_sec = ctr["securityContext"]
    assert pod_sec["runAsNonRoot"] is True
    assert pod_sec["seccompProfile"]["type"] == "RuntimeDefault"
    assert ctr_sec["readOnlyRootFilesystem"] is True
    assert ctr_sec["allowPrivilegeEscalation"] is False
    assert "ALL" in ctr_sec["capabilities"]["drop"]

    env_names = {e["name"] for e in ctr["env"]}
    for expected_env in (
        "POSTGRES_PASSWORD",
        "REDIS_PASSWORD",
        "ARGOCD_WEBHOOK_SECRET",
        "ALERTMANAGER_WEBHOOK_TOKEN",
        "LLM_API_KEY",
    ):
        assert expected_env in env_names


def test_helm_sealed_secrets_optional_and_prod_values_contain_zero_plaintext_secrets():
    docs = render_helm(
        "sealedSecrets.enabled=true",
        "sealedSecrets.encryptedData.postgres-password=AgBy3EncryptedDummy==",
    )
    kinds = [d["kind"] for d in docs]
    assert "SealedSecret" in kinds

    prod_values = yaml.safe_load((REPO / "helm" / "sre-rag" / "values-prod.yaml").read_text())
    serialized = yaml.safe_dump(prod_values).lower()
    for forbidden in ("sre_password", "am-token", "sk-", "ghp_"):
        assert forbidden not in serialized
