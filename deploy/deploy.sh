#!/usr/bin/env bash
# Build proptech images, load them into the agentic-platform kind cluster, and
# install the charts into the agentic-platform namespace.
#
#   deploy/deploy.sh           # build + load + install everything
#   deploy/deploy.sh --down    # uninstall the proptech releases
#
# Prereqs: the platform is up (deploy.sh --up in agentic-platform), incl.
# platform-keycloak + platform-falkordb + platform-litellm-secrets, and
# `cloud-provider-kind` is running on the host for the frontend LoadBalancer.
set -euo pipefail

NS=agentic-platform
CLUSTER=agentic-platform
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

CHART=deploy/helm/proptech-app

uninstall() {
  helm -n "$NS" uninstall proptech-frontend proptech-orchestrator proptech-discovery proptech-mcp proptech-opa || true
}

build_and_load() {
  docker build -t proptech-mcp:dev          -f compose/mcp-proptech/Dockerfile .
  docker build -t proptech-discovery:dev    -f compose/agent-discovery/Dockerfile .
  docker build -t proptech-orchestrator:dev -f compose/agent-orchestrator/Dockerfile .
  docker build -t proptech-frontend:dev     frontend
  for img in proptech-mcp proptech-discovery proptech-orchestrator proptech-frontend; do
    kind load docker-image "$img:dev" --name "$CLUSTER"
  done
}

configmaps() {
  kubectl -n "$NS" create configmap proptech-config \
    --from-file=config.yaml=config/config.yaml --dry-run=client -o yaml | kubectl apply -f -
  kubectl -n "$NS" create configmap proptech-opa-policies \
    --from-file=deploy/opa --dry-run=client -o yaml | kubectl apply -f -
  kubectl -n "$NS" create configmap proptech-grafana-dashboard \
    --from-file=deploy/grafana/litellm-tokens-dashboard.json --dry-run=client -o yaml | kubectl apply -f -
  kubectl -n "$NS" label configmap proptech-grafana-dashboard grafana_dashboard=1 --overwrite
}

oidc_secrets() {
  # Keycloak client secrets come strictly from Sealed Secrets — never inline
  # plaintext. The committed deploy/sealed-secrets/*.sealedsecret.yaml manifests
  # are decrypted by the sealed-secrets controller into the proptech-*-oidc
  # Secrets the charts reference. Values still match realm-agentic-dev.json.
  #
  # The controller is normally owned by the platform cluster. For a self-contained
  # local kind cluster we seed it here with the committed CI keypair (idempotent).
  if ! kubectl -n kube-system get deploy/sealed-secrets-controller >/dev/null 2>&1; then
    deploy/sealed-secrets/install-controller.sh
  fi
  kubectl -n "$NS" apply -f deploy/sealed-secrets/
  # Wait for the controller to materialise the Secrets before installing charts.
  for s in proptech-frontend-oidc proptech-orchestrator-oidc proptech-discovery-oidc proptech-mcp-oidc; do
    for _ in $(seq 1 30); do
      kubectl -n "$NS" get "secret/$s" >/dev/null 2>&1 && break
      sleep 2
    done
    kubectl -n "$NS" get "secret/$s" >/dev/null 2>&1 || { echo "sealed secret $s not unsealed" >&2; exit 1; }
  done
}

install() {
  helm -n "$NS" upgrade --install proptech-opa deploy/helm/proptech-opa --wait
  helm -n "$NS" upgrade --install proptech-mcp "$CHART" -f "$CHART/values-mcp.yaml" --wait
  helm -n "$NS" upgrade --install proptech-discovery "$CHART" -f "$CHART/values-discovery.yaml" --wait
  helm -n "$NS" upgrade --install proptech-orchestrator "$CHART" -f "$CHART/values-orchestrator.yaml" --wait
  helm -n "$NS" upgrade --install proptech-frontend "$CHART" -f "$CHART/values-frontend.yaml" --wait
}

seed() {
  kubectl -n "$NS" rollout status deploy/proptech-mcp
  kubectl -n "$NS" exec deploy/proptech-mcp -- python -m src.servers.proptech.seed_graph
}

if [[ "${1:-}" == "--down" ]]; then
  uninstall
  exit 0
fi

build_and_load
configmaps
oidc_secrets
install
seed
bash deploy/register-mcp.sh || echo "register-mcp: skipped/failed (see script) — federation is optional for the POC"
echo "done. Frontend external IP: kubectl -n $NS get svc proptech-frontend"
