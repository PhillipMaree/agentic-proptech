from __future__ import annotations

import json
from uuid import uuid4

from src.utils import logger
from src.utils.auth import Principal

# A dedicated logger name so the lines are easy to select in Loki (service=proptech, logger=proptech.audit).
log = logger("proptech.audit")


def _emit(record: dict) -> None:
    log.info("AUDIT %s", json.dumps(record, default=str, sort_keys=True))


def audit_a2a(principal: Principal, realm: str, target_agent: str, target_skill: str, decision: bool, reason: str, correlation_id: str | None = None) -> None:
    """One structured line per A2A authorization decision."""
    _emit(
        {
            "kind": "a2a",
            "realm": realm,
            "azp": principal.azp,
            "sub": principal.sub,
            "user": principal.act_sub,
            "tenant": principal.tenant,
            "target_agent": target_agent,
            "target_skill": target_skill,
            "scopes": principal.scopes,
            "task_id": principal.task_id,
            "decision": "allow" if decision else "deny",
            "reason": reason,
            "correlation_id": correlation_id or str(uuid4()),
        }
    )


def audit_mcp(
    principal: Principal,
    realm: str,
    tool: str,
    resource: str | None,
    decision: bool,
    reason: str,
    outcome: str | None = None,
    correlation_id: str | None = None,
) -> None:
    """One structured line per MCP tool authorization (and optional outcome)."""
    _emit(
        {
            "kind": "mcp",
            "realm": realm,
            "azp": principal.azp,
            "sub": principal.sub,
            "user": principal.act_sub,
            "tenant": principal.tenant,
            "tool": tool,
            "resource": resource,
            "scopes": principal.scopes,
            "task_id": principal.task_id,
            "decision": "allow" if decision else "deny",
            "reason": reason,
            "outcome": outcome,
            "correlation_id": correlation_id or str(uuid4()),
        }
    )
