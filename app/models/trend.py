from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.evidence import ResearchEvidence


class TrendCandidate(BaseModel):
    name: str
    category: str
    evidence: list[ResearchEvidence] = Field(default_factory=list)
    momentum_score: float = Field(ge=0, le=10, description="Agent judgment, not a measured fact")
    maturity_score: float = Field(ge=0, le=10, description="Agent judgment, not a measured fact")
    enterprise_relevance_score: float = Field(ge=0, le=10, description="Agent judgment, not a measured fact")
    confidence: str = Field(description="High | Medium | Low, with reason tied to evidence volume/quality")
