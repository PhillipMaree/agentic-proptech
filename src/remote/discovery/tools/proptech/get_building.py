from langchain.tools import tool

from src.remote.discovery.tools.proptech import mcp_session, parse_result


@tool
async def get_building(building_id: str) -> dict:
    """Fetch a single building by its id (e.g. ACM-001) from the caller's portfolio.

    Args:
        building_id: the building id to look up.

    Returns:
        A dict with the building's properties, or {"found": false} if absent.
    """
    try:
        async with mcp_session() as session:
            response = await session.call_tool("get_building", {"building_id": building_id})
            return parse_result(response)
    except Exception as e:  # noqa: BLE001 — surface as tool text for the model
        return {"error": f"get_building failed: {e}"}
