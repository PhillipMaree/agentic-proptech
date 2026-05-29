from __future__ import annotations

from typing import Any

import httpx

from src.utils import logger
from src.utils.auth import Principal
from src.utils.config import get_config

log = logger(__name__)


async def _query_opa(package: str, payload: dict[str, Any]) -> tuple[bool, str]:
    """POST the decision input to an OPA package whose document is {allow, reason}.

    Fails closed (deny) on any error.
    """
    url = f"{get_config().opa.url}/v1/data/proptech/{package}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json={"input": payload})
            resp.raise_for_status()
            result = resp.json().get("result") or {}
    except Exception as e:  # noqa: BLE001
        log.error("OPA query failed (%s): %s — denying", package, e)
        return False, f"opa unavailable: {e}"

    allow = bool(result.get("allow", False))
    reason = result.get("reason", "allowed" if allow else "denied by policy")
    return allow, reason


async def allow_invoke(principal: Principal, target_skill: str) -> tuple[bool, str]:
    """A2A: may this principal invoke `target_skill` on the next agent?"""
    return await _query_opa(
        "a2a",
        {
            "action": "invoke",
            "target_skill": target_skill,
            "tenant": principal.tenant,
            "azp": principal.azp,
            "sub": principal.sub,
            "act_sub": principal.act_sub,
            "scopes": principal.scopes,
            "delegation_depth": principal.delegation_depth,
            "task_id": principal.task_id,
        },
    )


async def allow_tool(principal: Principal, tool: str, resource: str | None = None) -> tuple[bool, str]:
    """MCP: may this principal call `tool` for its tenant (and resource)?"""
    return await _query_opa(
        "mcp",
        {
            "action": "call_tool",
            "tool": tool,
            "resource": resource,
            "tenant": principal.tenant,
            "azp": principal.azp,
            "sub": principal.sub,
            "act_sub": principal.act_sub,
            "scopes": principal.scopes,
            "task_id": principal.task_id,
        },
    )
