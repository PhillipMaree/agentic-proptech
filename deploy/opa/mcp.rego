package proptech.mcp

import rego.v1

# MCP tool authorization: may this principal call this tool for its tenant?
# Returned document is {allow, reason} (queried at data.proptech.mcp).
# The MCP server already enforces aud + the building:read scope; OPA adds the
# tenant + per-tool contextual check (and is where richer rules would live).

default allow := false

known_tenants := {"acme", "globex"}

# Tool → scope required to call it.
tool_required_scope := {
	"get_building": "building:read",
	"search_buildings": "building:read",
}

allow if {
	input.action == "call_tool"
	known_tenants[input.tenant]
	required := tool_required_scope[input.tool]
	required in input.scopes
}

reason := "allowed" if allow

reason := sprintf("denied: tenant=%v tool=%v scopes=%v", [input.tenant, input.tool, input.scopes]) if not allow
