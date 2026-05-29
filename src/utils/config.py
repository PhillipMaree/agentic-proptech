import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

__config__ = None

# src/utils/config.py -> parents[2] is the repo root (/app in containers).
ROOT = Path(__file__).resolve().parents[2]
# Override with PROPTECH_CONFIG to point at e.g. config/config.local.yaml when
# running an agent on the host against Compose-published ports.
CONFIG_ROOT = Path(os.environ.get("PROPTECH_CONFIG", ROOT / "config" / "config.yaml"))


class StreamableHttpConnection(BaseModel):
    transport: Literal["streamable_http"]
    url: str


class Llm(BaseModel):
    model: str
    temperature: float = 0.0


class Agent(BaseModel):
    name: str
    host: str
    port: int
    version: str
    url: str
    audience: str
    llm: Llm | None = None


class Mcp(BaseModel):
    name: str
    audience: str
    connection: StreamableHttpConnection


class Gateway(BaseModel):
    """Platform LiteLLM proxy — the single LLM egress (PII masking + token tracking)."""

    url: str
    api_key: SecretStr


class Redis(BaseModel):
    host: str
    port: int = 6379
    db: int = 0


class FalkorDB(BaseModel):
    host: str
    port: int = 6379


class Otel(BaseModel):
    endpoint: str
    service_name: str = "proptech"


class Keycloak(BaseModel):
    issuer: str
    jwks_url: str
    token_url: str
    client_id: str
    client_secret: SecretStr = SecretStr("")


class Opa(BaseModel):
    url: str


class Config(BaseSettings):
    """Application settings, loaded from config/config.yaml with env overrides.

    Env overrides use a double-underscore delimiter, e.g. GATEWAY__API_KEY,
    KEYCLOAK__CLIENT_SECRET, OTEL__SERVICE_NAME.
    """

    model_config = SettingsConfigDict(
        env_prefix="",
        env_nested_delimiter="__",
    )

    agents: list[Agent]
    gateway: Gateway
    redis: Redis = Field(default_factory=lambda: Redis(host="redis"))
    falkordb: FalkorDB = Field(default_factory=lambda: FalkorDB(host="falkordb"))
    otel: Otel
    keycloak: Keycloak
    opa: Opa
    mcp: list[Mcp] = Field(default_factory=list)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
            YamlConfigSettingsSource(settings_cls, yaml_file=CONFIG_ROOT),
        )

    def agent_config_by_name(self, name: str) -> Agent:
        for agent in self.agents:
            if agent.name == name:
                return agent
        raise ValueError(404, f"Config does not exist for agent name {name}")

    def mcp_config_by_name(self, name: str) -> Mcp:
        for mcp in self.mcp:
            if mcp.name == name:
                return mcp
        raise ValueError(404, f"Config does not exist for mcp server name {name}")


def get_config() -> Config:
    global __config__
    if __config__ is None:
        __config__ = Config()  # type: ignore[call-arg]  # fields populated from YAML/env sources
    return __config__
