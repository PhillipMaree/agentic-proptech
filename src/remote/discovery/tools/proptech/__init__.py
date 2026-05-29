"""MCP tool plumbing for the discovery agent.

Each tool call mints a fresh, audience-bound token (aud=mcp-proptech) by exchanging
the agent's current inbound token, then calls proptech-mcp directly over
streamable-http with that bearer. Tenant is never sent — it rides inside the token.
"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient

from src.utils import logger
from src.utils.auth import DEV_NOAUTH
from src.utils.config import get_config
from src.utils.request_context import get_principal
from src.utils.tokens import exchange_token

log = logger(__name__)

MCP_NAME = "proptech-mcp"
MCP_SCOPE = "building:read"


@asynccontextmanager
async def mcp_session():
    principal = get_principal()
    if principal is None:
        raise RuntimeError("no principal in context — discovery tool called without auth")

    mcp = get_config().mcp_config_by_name(MCP_NAME)
    conn: dict[str, Any] = mcp.connection.model_dump()
    if not DEV_NOAUTH:
        token = await exchange_token(principal.raw, audience=mcp.audience, scope=MCP_SCOPE)
        conn["headers"] = {"Authorization": f"Bearer {token}"}
    client = MultiServerMCPClient({MCP_NAME: conn})
    async with client.session(MCP_NAME) as session:
        yield session


def parse_result(response) -> Any:
    """Normalise an MCP CallToolResult into a plain Python object."""
    structured = getattr(response, "structuredContent", None)
    if structured:
        return structured
    content = getattr(response, "content", None)
    if content:
        text = getattr(content[0], "text", None)
        if text:
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return text
    return None
