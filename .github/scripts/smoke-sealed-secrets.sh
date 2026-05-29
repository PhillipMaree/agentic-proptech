#!/usr/bin/env bash
# Assert that the committed Keycloak SealedSecrets were decrypted by the
# controller into real k8s Secrets with the expected key and the expected
# dev-realm client-secret value. This is the core guarantee: Keycloak secrets
# reach the workloads only via Sealed Secrets, never plaintext values.
set -euo pipefail

NAMESPACE="${NAMESPACE:-agentic-platform}"

# secret-name -> expected client-secret value (matches realm-agentic-dev.json).
declare -A EXPECT=(
  [proptech-frontend-oidc]=proptech-frontend-secret
  [proptech-orchestrator-oidc]=agent-orchestrator-secret
  [proptech-discovery-oidc]=agent-discovery-secret
  [proptech-mcp-oidc]=mcp-proptech-secret
)

fail=0
for name in "${!EXPECT[@]}"; do
  for _ in $(seq 1 30); do
    kubectl -n "$NAMESPACE" get "secret/$name" >/dev/null 2>&1 && break
    sleep 2
  done
  if ! kubectl -n "$NAMESPACE" get "secret/$name" >/dev/null 2>&1; then
    echo "FAIL: $name was not unsealed"; fail=1; continue
  fi
  got=$(kubectl -n "$NAMESPACE" get "secret/$name" -o jsonpath='{.data.client-secret}' | base64 -d)
  if [[ "$got" != "${EXPECT[$name]}" ]]; then
    echo "FAIL: $name client-secret mismatch (got '$got', want '${EXPECT[$name]}')"; fail=1
  else
    echo "OK:   $name unsealed with expected client-secret"
  fi
done

exit "$fail"
