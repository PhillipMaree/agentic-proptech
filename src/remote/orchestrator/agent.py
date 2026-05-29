from collections.abc import AsyncIterable
from typing import Any

from src.utils import logger
from src.utils.a2a_client import A2AClient
from src.utils.agent import Executor
from src.utils.audit import audit_a2a
from src.utils.auth import DEV_NOAUTH
from src.utils.authz import allow_invoke
from src.utils.config import get_config
from src.utils.request_context import get_principal
from src.utils.tokens import exchange_token

log = logger(__name__)

DISCOVERY_SKILL = "building_discovery"
DISCOVERY_SCOPE = "agent:invoke:discovery building:read"


class OrchestratorDelegator:
    """Stateless delegator. Validates (via OPA) that the caller may invoke the
    discovery agent, mints a narrowed token bound to discovery's audience, then
    relays discovery's streamed result — passing `input_required` straight through
    so the frontend can ask the user the clarifying question."""

    def _realm(self) -> str:
        return get_config().keycloak.issuer.rsplit("/realms/", 1)[-1]

    async def astream(self, query: str, session_id: str, user_input: str | None = None) -> AsyncIterable[dict[str, Any]]:
        principal = get_principal()
        if principal is None:
            yield {"is_task_complete": True, "require_user_input": False, "message": {"error": "no principal"}}
            return

        if not DEV_NOAUTH:
            allowed, reason = await allow_invoke(principal, DISCOVERY_SKILL)
            audit_a2a(principal, self._realm(), "discovery", DISCOVERY_SKILL, allowed, reason)
            if not allowed:
                yield {"is_task_complete": True, "require_user_input": False, "message": {"error": f"delegation denied: {reason}"}}
                return

        discovery = get_config().agent_config_by_name("discovery")
        token = None if DEV_NOAUTH else await exchange_token(principal.raw, audience=discovery.audience, scope=DISCOVERY_SCOPE)

        last: dict | None = None
        async with A2AClient(base_url=discovery.url, session_id=session_id, bearer=token, thread_id=session_id) as client:
            async for evt in client.astream(query=query, user_input=user_input):
                last = evt
                yield {"is_task_complete": False, "require_user_input": False, "message": f"discovery → {evt['state']}"}

        if last is None:
            yield {"is_task_complete": True, "require_user_input": False, "message": {"error": "no response from discovery"}}
            return

        if last["state"] == "input_required":
            yield {"is_task_complete": False, "require_user_input": True, "message": last["message"]}
        elif last["state"] == "completed":
            yield {"is_task_complete": True, "require_user_input": False, "message": last["message"]}
        else:
            yield {"is_task_complete": True, "require_user_input": False, "message": last["message"]}


class OrchestratorAgentExecutor(Executor):
    agent_name = "orchestrator"
    skill_id = "building_discovery_orchestration"

    async def link_agent(self):
        return OrchestratorDelegator()
