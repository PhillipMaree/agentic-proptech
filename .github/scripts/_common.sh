#!/usr/bin/env bash
# Shared helpers for proptech CI smoke scripts.
set -euo pipefail

NAMESPACE="${NAMESPACE:-agentic-platform}"

# wait_for_http URL [tries] [sleep] — poll until URL returns any HTTP status.
wait_for_http() {
  local url="$1" tries="${2:-30}" gap="${3:-2}"
  for _ in $(seq 1 "$tries"); do
    if curl -fsS -o /dev/null "$url"; then return 0; fi
    sleep "$gap"
  done
  echo "timed out waiting for $url" >&2
  return 1
}

# port_forward SVC LOCAL:REMOTE — background port-forward, auto-killed on exit.
port_forward() {
  local target="$1" map="$2"
  kubectl -n "$NAMESPACE" port-forward "$target" "$map" >/dev/null 2>&1 &
  local pid=$!
  # shellcheck disable=SC2064
  trap "kill $pid >/dev/null 2>&1 || true" EXIT
  sleep 3
}
