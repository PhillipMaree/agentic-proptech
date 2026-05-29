package proptech.a2a

import rego.v1

# A2A authorization: may one agent invoke another (or the frontend the orchestrator)?
# The document returned to the app is {allow, reason} (queried at data.proptech.a2a).

default allow := false

# Tenants that exist in this dev realm. Flip/extend to demonstrate policy changes.
known_tenants := {"acme", "globex"}

allow if {
	input.action == "invoke"
	known_tenants[input.tenant]
	input.delegation_depth <= 2
}

reason := "allowed" if allow

reason := sprintf("denied: tenant=%v skill=%v depth=%v", [input.tenant, input.target_skill, input.delegation_depth]) if not allow
