from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.evidence import ResearchEvidence

MaturityLevel = Literal["experimental", "emerging", "mature"]


class GitHubIntelligenceScore(BaseModel):
    """Composite score — deliberately not a raw star count. Kept modular so
    the weighting/inputs can change without touching callers."""

    repository_activity: float = Field(ge=0, le=10)
    recent_releases: float = Field(ge=0, le=10)
    contributor_activity: float = Field(ge=0, le=10)
    issue_activity: float = Field(ge=0, le=10)
    community_adoption: float = Field(ge=0, le=10)
    organization_adoption: float = Field(ge=0, le=10)
    documentation_quality: float = Field(ge=0, le=10)
    project_maturity: float = Field(ge=0, le=10)


class RepositoryAssessment(BaseModel):
    full_name: str = Field(description="owner/repo")
    description: str
    url: str
    maturity: MaturityLevel
    actively_maintained: bool
    notable_org_or_contributors: list[str] = Field(default_factory=list)
    score: GitHubIntelligenceScore | None = Field(
        default=None, description="None when insufficient live evidence to score"
    )
    evidence: list[ResearchEvidence] = Field(default_factory=list)
    related_projects: list[str] = Field(default_factory=list)
