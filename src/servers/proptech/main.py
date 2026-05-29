from __future__ import annotations

from typing import Annotated

from fastmcp import Context, FastMCP
from pydantic import Field

from src.servers.proptech import graph
from src.servers.proptech.data import SEARCHABLE_ATTRIBUTES
from src.utils import logger
from src.utils.audit import audit_mcp
from src.utils.auth import DEV_NOAUTH, AuthError, Principal, bearer_from_headers, dev_principal, validate_token
from src.utils.authz import allow_tool
from src.utils.config import get_config
from src.utils.tenancy import tenant_from_principal

log = logger(__name__)

mcp = FastMCP("mcp-proptech")

REQUIRED_SCOPE = "building:read"


def _audience() -> str:
    return get_config().mcp_config_by_name("proptech-mcp").audience


def _realm() -> str:
    return get_config().keycloak.issuer.rsplit("/realms/", 1)[-1]


async def _authorize(ctx: Context, tool: str, resource: str | None = None) -> Principal:
    """Validate the bearer (aud + scope), then ask OPA. Tenant comes from the token."""
    if DEV_NOAUTH:
        return dev_principal()
    try:
        headers = ctx.request_context.request.headers  # type: ignore[union-attr]
    except AttributeError as exc:
        raise AuthError("MCP request has no HTTP headers — bearer auth requires HTTP transport") from exc

    token = bearer_from_headers(dict(headers))
    principal = validate_token(token, audience=_audience())

    if not principal.has_scope(REQUIRED_SCOPE):
        audit_mcp(principal, _realm(), tool, resource, decision=False, reason=f"missing scope {REQUIRED_SCOPE}")
        raise AuthError(f"token missing required scope {REQUIRED_SCOPE}")

    allowed, reason = await allow_tool(principal, tool, resource)
    audit_mcp(principal, _realm(), tool, resource, decision=allowed, reason=reason)
    if not allowed:
        raise AuthError(f"policy denied: {reason}")
    return principal


@mcp.tool()
async def get_building(building_id: Annotated[str, Field(description="Building id, e.g. ACM-001")], ctx: Context) -> dict:
    """Fetch one building by id from the caller's tenant graph."""
    principal = await _authorize(ctx, "get_building", resource=building_id)
    tenant = tenant_from_principal(principal)
    building = graph.query_building(tenant, building_id)
    if building is None:
        return {"found": False, "building_id": building_id}
    return {"found": True, "building": building}


@mcp.tool()
async def search_buildings(
    attribute: Annotated[str, Field(description=f"Attribute to filter on, one of: {', '.join(SEARCHABLE_ATTRIBUTES)}")],
    value: Annotated[str, Field(description="Value to match, e.g. 'Berlin' or 'office'")],
    ctx: Context,
) -> dict:
    """Search buildings in the caller's tenant graph by a whitelisted attribute."""
    if attribute not in SEARCHABLE_ATTRIBUTES:
        return {"error": f"attribute must be one of {list(SEARCHABLE_ATTRIBUTES)}"}
    principal = await _authorize(ctx, "search_buildings", resource=f"{attribute}={value}")
    tenant = tenant_from_principal(principal)
    matches = graph.search_buildings(tenant, attribute, value)
    return {"count": len(matches), "buildings": matches}


def run() -> None:
    mcp.run(transport="streamable-http", host="0.0.0.0", port=9001)  # noqa: S104 (containerised server)  # nosec B104


if __name__ == "__main__":
    run()
