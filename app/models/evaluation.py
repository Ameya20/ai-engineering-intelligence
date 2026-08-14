from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.evidence import ResearchEvidence
from app.services.scoring import Classification


class EvaluationScores(BaseModel):
    """Every field here is agent judgment, not a measured fact — see
    TechnologyEvaluation.reasoning for how each score was justified."""

    momentum: float = Field(ge=0, le=10)
    technical_significance: float = Field(ge=0, le=10)
    production_maturity: float = Field(ge=0, le=10)
    developer_adoption: float = Field(ge=0, le=10)
    enterprise_relevance: float = Field(ge=0, le=10)
    ecosystem_strength: float = Field(ge=0, le=10)
    longevity_potential: float = Field(ge=0, le=10)
    learning_value: float = Field(ge=0, le=10)
    build_potential: float = Field(ge=0, le=10)


class TechnologyEvaluation(BaseModel):
    technology: str
    scores: EvaluationScores = Field(description="Agent judgment, informed by evidence")
    overall_score: float = Field(description="Calculated (deterministic mean of scores) — not agent-asserted")
    classification: Classification = Field(description="Calculated from overall_score/momentum/maturity — not agent-asserted")
    evidence: list[ResearchEvidence] = Field(default_factory=list, description="Observed evidence the scores were based on")
    reasoning: str = Field(description="Agent judgment explaining the scores, distinct from the evidence list")
    confidence: str = Field(description="High | Medium | Low, with reason tied to evidence volume/quality")
