#!/usr/bin/env bash
# Install the Sealed Secrets controller and pre-load a sealing keypair so the
# committed *.sealedsecret.yaml manifests decrypt into real k8s Secrets.
#
#   deploy/sealed-secrets/install-controller.sh            # use the CI keypair (default)
#   SEAL_CERT=c.crt SEAL_KEY=c.key deploy/.../install-controller.sh  # use a real keypair
#
# The controller adopts any Secret in its namespace that is type kubernetes.io/tls
# and carries the label `sealedsecrets.bitnami.com/sealed-secrets-key=active`, so
# we create that Secret *before* the controller boots. Idempotent: safe to re-run.
#
# In a real platform cluster the controller is owned by agentic-platform and seeded
# with the cluster's own key; you'd re-seal the manifests with `seal.sh` against
# that cluster's cert. The committed CI keypair exists only so ephemeral CI (and a
# throwaway local kind cluster) can exercise the genuine seal->unseal path with the
# non-prod dev-realm secret values.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
NAMESPACE=kube-system
RELEASE=sealed-secrets
CHART_VERSION="${SEALED_SECRETS_CHART_VERSION:-2.17.4}"   # controller >= v0.27

CERT="${SEAL_CERT:-$HERE/ci/sealed-secrets-ci.crt}"
KEY="${SEAL_KEY:-$HERE/ci/sealed-secrets-ci.key}"

[[ -f "$CERT" && -f "$KEY" ]] || { echo "missing keypair: $CERT / $KEY" >&2; exit 1; }

echo ">> Pre-loading active sealing key into $NAMESPACE"
kubectl -n "$NAMESPACE" create secret tls sealed-secrets-key \
  --cert "$CERT" --key "$KEY" \
  --dry-run=client -o yaml |
  kubectl label --local -f - --dry-run=client -o yaml \
    sealedsecrets.bitnami.com/sealed-secrets-key=active |
  kubectl apply -f -

echo ">> Installing sealed-secrets controller (chart $CHART_VERSION)"
helm repo add sealed-secrets https://bitnami-labs.github.io/sealed-secrets >/dev/null 2>&1 || true
helm repo update sealed-secrets >/dev/null
helm upgrade --install "$RELEASE" sealed-secrets/sealed-secrets \
  --namespace "$NAMESPACE" \
  --version "$CHART_VERSION" \
  --set fullnameOverride=sealed-secrets-controller \
  --wait --timeout 5m

kubectl -n "$NAMESPACE" rollout status deploy/sealed-secrets-controller --timeout=120s
echo ">> Sealed Secrets controller ready."
