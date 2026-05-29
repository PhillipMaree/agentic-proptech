#!/usr/bin/env bash
# Smoke-test the proptech-opa release: the server is healthy, the committed
# .rego policies actually loaded, and a representative allow/deny decision
# evaluates correctly.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=/dev/null
source "$HERE/_common.sh"

port_forward svc/proptech-opa 8181:8181
base=http://localhost:8181

wait_for_http "$base/health"
echo "OK:   OPA /health"

decide() {
  curl -fsS -X POST "$base/v1/data/proptech/$1" \
    -H 'content-type: application/json' -d "$2" | jq -r '.result'
}

# a2a: known tenant within delegation depth -> allow.
allow=$(decide a2a/allow '{"input":{"action":"invoke","tenant":"acme","delegation_depth":1}}')
[[ "$allow" == "true" ]] || { echo "FAIL: expected a2a allow=true, got '$allow'"; exit 1; }
echo "OK:   a2a allow (acme, depth 1) = true"

# a2a: unknown tenant -> deny.
deny=$(decide a2a/allow '{"input":{"action":"invoke","tenant":"intruder","delegation_depth":1}}')
[[ "$deny" == "false" ]] || { echo "FAIL: expected a2a allow=false for unknown tenant, got '$deny'"; exit 1; }
echo "OK:   a2a deny (unknown tenant) = false"

# mcp: tenant with the required scope -> allow.
mcp=$(decide mcp/allow '{"input":{"action":"call_tool","tenant":"globex","tool":"get_building","scopes":["building:read"]}}')
[[ "$mcp" == "true" ]] || { echo "FAIL: expected mcp allow=true, got '$mcp'"; exit 1; }
echo "OK:   mcp allow (globex, building:read) = true"

echo "OPA smoke passed."
