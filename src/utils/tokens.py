from __future__ import annotations

import httpx

from src.utils import logger
from src.utils.config import get_config

log = logger(__name__)

TOKEN_EXCHANGE_GRANT = "urn:ietf:params:oauth:grant-type:token-exchange"  # noqa: S105 (grant URI, not a secret)  # nosec B105
DELEGATION_MAX_DEPTH = 2


async def exchange_token(subject_token: str, audience: str, scope: str | None = None) -> str:
    """Exchange the incoming token for a narrowed, audience-bound token for the
    next hop (Keycloak standard token exchange). The raw user token never travels
    past the first hop — each downstream receives only what it needs.
    """
    kc = get_config().keycloak
    data = {
        "grant_type": TOKEN_EXCHANGE_GRANT,
        "client_id": kc.client_id,
        "client_secret": kc.client_secret.get_secret_value(),
        "subject_token": subject_token,
        "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",  # noqa: S105 # nosec B105
        "audience": audience,
    }
    if scope:
        data["scope"] = scope

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(kc.token_url, data=data)
        if resp.status_code != 200:
            log.error("token exchange failed (%s → aud=%s): %s", resp.status_code, audience, resp.text)
            resp.raise_for_status()
        return resp.json()["access_token"]
