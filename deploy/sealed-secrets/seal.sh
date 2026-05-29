#!/usr/bin/env bash
# (Re)generate the committed Keycloak SealedSecrets for the proptech services.
#
#   deploy/sealed-secrets/seal.sh                 # seal against the CI keypair (regenerates it if absent)
#   SEAL_CERT=/path/to/cluster.crt deploy/sealed-secrets/seal.sh   # seal against a real cluster cert
#
# Each proptech service reads its Keycloak client secret from a k8s Secret that
# the sealed-secrets controller materialises from these SealedSecret manifests.
# The raw secret values below are the *dev-realm* client secrets that already
# ship in agentic-platform's realm-agentic-dev.json — sealing them is what lets
# us commit them to git safely and keep the IdP secret out of plaintext values.
#
# SealedSecrets are sealed with `strict` scope (the default): the encrypted blob
# is bound to {namespace, name}, so it only unseals as that exact Secret. Keep
# NS in sync with deploy/deploy.sh.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
NS=agentic-platform

CI_CRT="$HERE/ci/sealed-secrets-ci.crt"
CI_KEY="$HERE/ci/sealed-secrets-ci.key"

# Use a caller-supplied cert (real cluster) or fall back to the committed CI cert.
CERT="${SEAL_CERT:-$CI_CRT}"

if [[ "$CERT" == "$CI_CRT" && ! -f "$CI_CRT" ]]; then
  echo ">> No CI keypair found — generating deploy/sealed-secrets/ci/ (CI-only, non-prod)."
  mkdir -p "$HERE/ci"
  openssl req -x509 -nodes -newkey rsa:4096 \
    -keyout "$CI_KEY" -out "$CI_CRT" \
    -subj "/CN=sealed-secrets/O=agentic-proptech-ci" -days 36500 2>/dev/null
  chmod 600 "$CI_KEY"
fi

echo ">> Sealing against: $CERT"

# name -> client-secret value (matches realm-agentic-dev.json clients).
seal() {
  local name="$1" value="$2" outfile="$3"
  kubectl create secret generic "$name" \
    --namespace "$NS" \
    --from-literal=client-secret="$value" \
    --dry-run=client -o yaml |
    kubeseal --cert "$CERT" --scope strict --format yaml \
    > "$HERE/$outfile"
  echo "   wrote $outfile"
}

seal proptech-frontend-oidc     proptech-frontend-secret  proptech-frontend-oidc.sealedsecret.yaml
seal proptech-orchestrator-oidc agent-orchestrator-secret proptech-orchestrator-oidc.sealedsecret.yaml
seal proptech-discovery-oidc    agent-discovery-secret    proptech-discovery-oidc.sealedsecret.yaml
seal proptech-mcp-oidc          mcp-proptech-secret       proptech-mcp-oidc.sealedsecret.yaml

echo ">> Done. Commit the *.sealedsecret.yaml files (and, for CI only, deploy/sealed-secrets/ci/)."
