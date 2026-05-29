from __future__ import annotations

import os

import jwt
from jwt import PyJWKClient
from pydantic import BaseModel, Field

from src.utils import logger
from src.utils.config import get_config

log = logger(__name__)

_jwk_client: PyJWKClient | None = None

# Dev-only escape hatch: when set, every hop skips JWT validation, token exchange
# and OPA, and uses a synthetic Principal. Lets you run/step the agents without
# Keycloak. NEVER enable outside local debugging.
DEV_NOAUTH = os.environ.get("PROPTECH_DEV_NOAUTH", "") in ("1", "true", "True")
if DEV_NOAUTH:
    log.warning("PROPTECH_DEV_NOAUTH is ON — auth, token exchange and OPA are bypassed (dev only)")


def dev_principal() -> Principal:
    """Synthetic identity for PROPTECH_DEV_NOAUTH mode. Tenant from PROPTECH_DEV_TENANT."""
    tenant = os.environ.get("PROPTECH_DEV_TENANT", "acme")
    return Principal(
        sub="dev-user",
        azp="dev",
        tenant=tenant,
        scopes=["building:read", "agent:invoke:orchestrator", "agent:invoke:discovery"],
        raw="dev-noauth",
    )


class AuthError(Exception):
    """Raised when a token is missing or fails validation (→ 401/403)."""


class Principal(BaseModel):
    """The validated identity behind a request. Tenant comes from here — never
    from a header."""

    sub: str
    azp: str | None = None
    tenant: str
    act_sub: str | None = None  # the user this service account acts on behalf of
    scopes: list[str] = Field(default_factory=list)
    task_id: str | None = None
    delegation_depth: int = 0
    raw: str = ""

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes


def _jwks() -> PyJWKClient:
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = PyJWKClient(get_config().keycloak.jwks_url, cache_keys=True)
    return _jwk_client


def validate_token(token: str, audience: str) -> Principal:
    """Verify signature (JWKS), `iss`, `aud`, `exp`, then map claims to a Principal.

    Raises AuthError on any failure. Audience binding is mandatory: a token minted
    for another service is rejected here.
    """
    if not token:
        raise AuthError("missing bearer token")

    kc = get_config().keycloak
    try:
        signing_key = _jwks().get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            audience=audience,
            issuer=kc.issuer,
            options={"require": ["exp", "iss", "aud"]},
        )
    except Exception as e:  # noqa: BLE001 — uniform 401 surface
        raise AuthError(f"token validation failed: {e}") from e

    tenant = claims.get("tenant")
    if not tenant:
        raise AuthError("token has no tenant claim")

    scope_str = claims.get("scope", "")
    return Principal(
        sub=claims.get("sub", ""),
        azp=claims.get("azp"),
        tenant=tenant,
        act_sub=(claims.get("act") or {}).get("sub"),
        scopes=scope_str.split() if scope_str else [],
        task_id=claims.get("task_id"),
        delegation_depth=int(claims.get("delegation_depth", 0)),
        raw=token,
    )


def bearer_from_headers(headers: dict | None) -> str:
    """Extract the raw token from an Authorization header mapping (case-insensitive)."""
    if not headers:
        raise AuthError("no request headers — auth is mandatory")
    auth = None
    for k, v in dict(headers).items():
        if k.lower() == "authorization":
            auth = v
            break
    if not auth or not auth.lower().startswith("bearer "):
        raise AuthError("missing or malformed Authorization header")
    return auth.split(" ", 1)[1].strip()
