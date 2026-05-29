from typing import Literal

from langchain.tools import tool

from src.remote.discovery.tools.proptech import mcp_session, parse_result


@tool
async def search_buildings(attribute: Literal["city", "asset_class"], value: str) -> dict:
    """Find buildings in the caller's portfolio where a whitelisted attribute matches.

    Args:
        attribute: one of "city" or "asset_class".
        value: the value to match, e.g. "Berlin" or "office".

    Returns:
        A dict {"count": int, "buildings": [...]}.
    """
    try:
        async with mcp_session() as session:
            response = await session.call_tool("search_buildings", {"attribute": attribute, "value": value})
            return parse_result(response)
    except Exception as e:  # noqa: BLE001 — surface as tool text for the model
        return {"error": f"search_buildings failed: {e}"}
