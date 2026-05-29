#!/usr/bin/env bash
# Register proptech-mcp with the platform's Obot MCP gateway, so the tool is
# reachable through Obot's single federated endpoint (the forward-looking path;
# the discovery agent itself calls proptech-mcp directly for the POC).
#
# Obot's registry API surface varies by version. This script is best-effort: it
# posts a streamable-http MCP server entry and prints manual UI steps on failure.
set -euo pipefail

NS=agentic-platform
OBOT_SVC=platform-obot
OBOT_PORT=8080
MCP_URL=${MCP_URL:-http://proptech-mcp:9001/mcp}

echo "Registering proptech-mcp (${MCP_URL}) with Obot..."

# Port-forward Obot locally for the API call.
kubectl -n "$NS" port-forward "svc/${OBOT_SVC}" 18080:${OBOT_PORT} >/dev/null 2>&1 &
PF_PID=$!
trap 'kill $PF_PID 2>/dev/null || true' EXIT
sleep 3

BODY=$(cat <<JSON
{"name":"proptech-mcp","description":"PropTech building tools","url":"${MCP_URL}","transport":"streamable-http"}
JSON
)

if curl -fsS -X POST "http://localhost:18080/api/mcp-servers" \
     -H "content-type: application/json" -d "$BODY" >/dev/null 2>&1; then
  echo "registered with Obot."
else
  cat <<'EOF'
Could not auto-register (Obot API path differs by version).
Register manually:
  kubectl -n agentic-platform port-forward svc/platform-obot 8080:8080
  open http://localhost:8080  → add an MCP server:
     name: proptech-mcp
     transport: streamable-http
     url: http://proptech-mcp:9001/mcp
EOF
  exit 1
fi
