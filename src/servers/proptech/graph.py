from __future__ import annotations

from falkordb import FalkorDB

from src.servers.proptech.data import SEARCHABLE_ATTRIBUTES
from src.utils.config import get_config


def _db() -> FalkorDB:
    cfg = get_config().falkordb
    return FalkorDB(host=cfg.host, port=cfg.port)


def get_tenant_graph(tenant_id: str):
    """Return the FalkorDB graph handle for a tenant. Index-level isolation:
    every tenant has its own graph named `tenant:{tenant_id}`."""
    return _db().select_graph(f"tenant:{tenant_id}")


def _node_to_dict(node) -> dict:
    """FalkorDB Node → plain dict of its properties."""
    props = getattr(node, "properties", None)
    return dict(props) if props else {}


def query_building(tenant_id: str, building_id: str) -> dict | None:
    g = get_tenant_graph(tenant_id)
    res = g.query("MATCH (b:Building {id: $id}) RETURN b", {"id": building_id})
    if not res.result_set:
        return None
    return _node_to_dict(res.result_set[0][0])


def search_buildings(tenant_id: str, attribute: str, value: str) -> list[dict]:
    # Defence in depth: only whitelisted property names may be interpolated into
    # the label-property path; values are always parameterised ($value).
    if attribute not in SEARCHABLE_ATTRIBUTES:
        raise ValueError(f"attribute must be one of {SEARCHABLE_ATTRIBUTES}, got {attribute!r}")
    g = get_tenant_graph(tenant_id)
    cypher = f"MATCH (b:Building) WHERE b.{attribute} = $value RETURN b"  # noqa: S608 — attribute whitelisted above
    res = g.query(cypher, {"value": value})
    return [_node_to_dict(row[0]) for row in res.result_set]
