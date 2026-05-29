from pydantic import BaseModel, ConfigDict, Field


class Building(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Stable building id, e.g. ACM-001")
    name: str = Field(description="Human-readable building name")
    city: str = Field(description="City the building is in")
    asset_class: str = Field(description="Asset class, e.g. office, retail, logistics, residential")
    year_built: int = Field(description="Year of construction")
    size_sqm: float = Field(description="Gross floor area in square metres")
    occupancy_pct: float = Field(description="Current occupancy as a percentage")


class DiscoveryAnswer(BaseModel):
    """Structured answer for a PropTech building question."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(description="Restatement of the user's question")
    answer: str = Field(description="Natural-language answer grounded in tool results — never fabricated")
    buildings: list[Building] = Field(default_factory=list, description="Buildings referenced in the answer (from tool output only)")
