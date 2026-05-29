# Keycloak secrets via Sealed Secrets

Keycloak is the IdP for the whole stack. Every proptech service authenticates to
it with a confidential client secret. Those secrets must never sit in plaintext
in `values-*.yaml` or in `deploy.sh` — they are committed here **encrypted** as
[Sealed Secrets](https://github.com/bitnami-labs/sealed-secrets) and decrypted
in-cluster by the sealed-secrets controller into ordinary `Secret`s, which the
charts mount via `secretKeyRef`.

## What's here

| File | Purpose |
| --- | --- |
| `*.sealedsecret.yaml` | The four committed, encrypted Keycloak client secrets (frontend, orchestrator, discovery, mcp). Safe to commit. |
| `ci/sealed-secrets-ci.crt` / `.key` | A **CI-only, non-production** sealing keypair so ephemeral kind clusters (CI and local dev) can decrypt the manifests above. |
| `install-controller.sh` | Installs the controller and pre-loads a sealing key (CI key by default). |
| `seal.sh` | (Re)generates the `*.sealedsecret.yaml` manifests from the dev-realm values. |

The four `client-secret` values match the clients in agentic-platform's
`realm-agentic-dev.json`, so they are already non-sensitive dev values — sealing
them is what enforces the "no plaintext IdP secrets in git" rule end to end.

Each SealedSecret is sealed with **strict scope**: the ciphertext is bound to
`{namespace: agentic-platform, name: proptech-<svc>-oidc}` and will only ever
unseal as that exact Secret.

## Local / CI flow

```bash
# 1. Controller + CI key (idempotent)
deploy/sealed-secrets/install-controller.sh
# 2. Apply the encrypted manifests; the controller decrypts them
kubectl -n agentic-platform apply -f deploy/sealed-secrets/
# 3. The proptech-*-oidc Secrets now exist
kubectl -n agentic-platform get secret proptech-mcp-oidc
```

`deploy/deploy.sh` does steps 1–2 automatically before installing the charts.

## Production

In a real cluster the controller is owned by agentic-platform and holds its own
private key — **do not** ship the CI key there. Re-seal against that cluster's
public cert and commit the result:

```bash
kubeseal --fetch-cert \
  --controller-namespace kube-system \
  --controller-name sealed-secrets-controller > cluster.crt
SEAL_CERT=cluster.crt deploy/sealed-secrets/seal.sh
```

## Rotating the dev secrets

Edit the values in `seal.sh` (and the matching realm clients), then re-run it.
