#!/usr/bin/env bash
# Lint and render every proptech Helm release variant. Catches template/values
# regressions without needing a cluster. Renders are piped through
# `kubectl apply --dry-run=client` so malformed manifests fail fast.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

APP=deploy/helm/proptech-app
OPA=deploy/helm/proptech-opa

echo ">> helm lint"
helm lint "$OPA"
for f in values.yaml values-frontend.yaml values-mcp.yaml values-discovery.yaml values-orchestrator.yaml; do
  helm lint "$APP" -f "$APP/$f"
done

render() {
  local name="$1"; shift
  echo ">> helm template $name"
  helm template "$name" "$@" | kubectl apply --dry-run=client -f - >/dev/null
}

render proptech-opa "$OPA"
render proptech-frontend     "$APP" -f "$APP/values-frontend.yaml"
render proptech-mcp          "$APP" -f "$APP/values-mcp.yaml"
render proptech-discovery    "$APP" -f "$APP/values-discovery.yaml"
render proptech-orchestrator "$APP" -f "$APP/values-orchestrator.yaml"

echo ">> All charts lint and render cleanly."
