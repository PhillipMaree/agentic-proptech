"""Idempotent per-tenant graph seeding. Drops and rebuilds each tenant's graph
from the fixture in data.py. Run once after the stack is up:

    python -m src.servers.proptech.seed_graph
"""

from __future__ import annotations

import contextlib

from src.servers.proptech.data import BUILDINGS
from src.servers.proptech.graph import get_tenant_graph
from src.utils import logger

log = logger(__name__)


def seed() -> None:
    for tenant_id, buildings in BUILDINGS.items():
        g = get_tenant_graph(tenant_id)
        with contextlib.suppress(Exception):
            g.delete()  # drop any existing graph for a clean rebuild (absent on first run)
        g = get_tenant_graph(tenant_id)
        for b in buildings:
            g.query(
                """
                CREATE (:Building {
                    id: $id, name: $name, city: $city, asset_class: $asset_class,
                    year_built: $year_built, size_sqm: $size_sqm, occupancy_pct: $occupancy_pct
                })
                """,
                b,
            )
        log.info("seeded tenant=%s buildings=%d", tenant_id, len(buildings))


if __name__ == "__main__":
    seed()
