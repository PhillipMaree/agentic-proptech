from typing import Any

from a2a.types import AgentCapabilities, AgentCard, AgentSkill

from src.utils.config import get_config

cfg = get_config().agent_config_by_name("orchestrator")
issuer = get_config().keycloak.issuer

security_schemes: dict[str, Any] = {
    "keycloak": {
        "type": "openIdConnect",
        "openIdConnectUrl": f"{issuer}/.well-known/openid-configuration",
    }
}

agent_card = AgentCard(
    name="Building Discovery Orchestrator",
    description="Entry-point agent. Delegates PropTech building questions to the discovery agent over A2A with audience-bound, tenant-scoped tokens.",
    url=cfg.url,
    version=cfg.version,
    default_input_modes=["application/json", "text/plain"],
    default_output_modes=["application/json"],
    capabilities=AgentCapabilities(streaming=True),
    skills=[
        AgentSkill(
            id="building_discovery_orchestration",
            name="Building Discovery Orchestration",
            description="Routes a user's PropTech question to the building-discovery agent and relays its answer or clarifying question.",
            tags=["proptech", "orchestration", "a2a"],
            examples=[
                "How many office buildings do we have in Berlin?",
                "Tell me about building GLX-101.",
            ],
        ),
    ],
    security_schemes=security_schemes,  # type: ignore[arg-type]  # validated by pydantic at runtime
    security=[{"keycloak": ["agent:invoke:orchestrator"]}],
    supports_authenticated_extended_card=False,
)
