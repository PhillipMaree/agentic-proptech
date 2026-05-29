from typing import Any

from a2a.types import AgentCapabilities, AgentCard, AgentSkill

from src.utils.config import get_config

cfg = get_config().agent_config_by_name("discovery")
issuer = get_config().keycloak.issuer

security_schemes: dict[str, Any] = {
    "keycloak": {
        "type": "openIdConnect",
        "openIdConnectUrl": f"{issuer}/.well-known/openid-configuration",
    }
}

agent_card = AgentCard(
    name="Building Discovery Agent",
    description="Answers PropTech building questions from a tenant-scoped portfolio graph, asking clarifying questions when a request is ambiguous.",
    url=cfg.url,
    version=cfg.version,
    default_input_modes=["application/json", "text/plain"],
    default_output_modes=["application/json"],
    capabilities=AgentCapabilities(streaming=True),
    skills=[
        AgentSkill(
            id="building_discovery",
            name="Building Discovery",
            description="Find and describe buildings (by id, city, or asset class) within the caller's tenant.",
            tags=["proptech", "buildings", "portfolio", "discovery"],
            examples=[
                "How many office buildings do we have in Berlin?",
                "Tell me about building ACM-001.",
                "Which logistics assets are in the portfolio?",
            ],
        ),
    ],
    security_schemes=security_schemes,  # type: ignore[arg-type]  # validated by pydantic at runtime
    security=[{"keycloak": ["agent:invoke:discovery", "building:read"]}],
    supports_authenticated_extended_card=False,
)
