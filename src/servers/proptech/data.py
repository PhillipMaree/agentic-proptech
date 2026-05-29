"""Seed fixtures for the per-tenant building graphs.

Two tenants with disjoint portfolios — this is what proves tenant isolation:
a token for `acme` must never see `globex` buildings. Real deployments would
back this with an ingested graph; for the POC it is a small static fixture.
"""

from __future__ import annotations

# attribute keys allowed in search_buildings — guards the parameterised Cypher.
SEARCHABLE_ATTRIBUTES = ("city", "asset_class")

BUILDINGS: dict[str, list[dict]] = {
    "acme": [
        {"id": "ACM-001", "name": "Helios Tower", "city": "Berlin", "asset_class": "office", "year_built": 2014, "size_sqm": 18500, "occupancy_pct": 92.0},
        {"id": "ACM-002", "name": "Spree Logistics Park", "city": "Berlin", "asset_class": "logistics", "year_built": 2019, "size_sqm": 42000, "occupancy_pct": 88.0},
        {"id": "ACM-003", "name": "Mitte Retail Court", "city": "Munich", "asset_class": "retail", "year_built": 2008, "size_sqm": 9600, "occupancy_pct": 76.0},
        {"id": "ACM-004", "name": "Isar Office Campus", "city": "Munich", "asset_class": "office", "year_built": 2021, "size_sqm": 27300, "occupancy_pct": 95.0},
    ],
    "globex": [
        {"id": "GLX-101", "name": "Thames Gateway One", "city": "London", "asset_class": "office", "year_built": 2016, "size_sqm": 31000, "occupancy_pct": 90.0},
        {"id": "GLX-102", "name": "Canary Cold Store", "city": "London", "asset_class": "logistics", "year_built": 2020, "size_sqm": 38500, "occupancy_pct": 84.0},
        {"id": "GLX-103", "name": "Leith Mixed Quarter", "city": "Edinburgh", "asset_class": "residential", "year_built": 2012, "size_sqm": 15400, "occupancy_pct": 97.0},
        {"id": "GLX-104", "name": "Old Town Retail Arcade", "city": "Edinburgh", "asset_class": "retail", "year_built": 2005, "size_sqm": 7200, "occupancy_pct": 71.0},
    ],
}


def tenant_ids() -> list[str]:
    return list(BUILDINGS.keys())
