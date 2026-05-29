from __future__ import annotations

from src.utils.auth import Principal


def tenant_from_principal(principal: Principal) -> str:
    """The one source of truth for tenant: the verified token claim.

    Replaces the reference designs' header-trust (`x-tenant-id`), which any caller
    could spoof. Tenant scoping (which FalkorDB graph is queried) keys off this.
    """
    if not principal.tenant:
        raise ValueError("principal has no tenant — refusing to serve")
    return principal.tenant
