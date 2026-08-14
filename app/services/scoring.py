"""Composite scoring logic, isolated from the data models so weights and
formulas can change without touching callers. Every function here
produces a *calculated* score from *agent-judgment* inputs — the
inputs themselves are opinions the LLM formed from evidence, not
measured facts. Keep that distinction visible to callers/README.
"""
from __future__ import annotations

from typing import Literal

from app.models.repository import GitHubIntelligenceScore

Classification = Literal["Hot", "Emerging", "Established", "Experimental"]


def github_composite_score(score: GitHubIntelligenceScore) -> float:
    """Equal-weighted mean across the 8 GitHub intelligence dimensions.
    Deliberately not star count. Change the weighting here, not at call
    sites, if some dimensions should matter more than others."""
    values = [
        score.repository_activity,
        score.recent_releases,
        score.contributor_activity,
        score.issue_activity,
        score.community_adoption,
        score.organization_adoption,
        score.documentation_quality,
        score.project_maturity,
    ]
    return round(sum(values) / len(values), 2)


def technology_overall_score(dimension_scores: dict[str, float]) -> float:
    """Equal-weighted mean across whatever evaluation dimensions were
    scored (see app/models/evaluation.py). Empty input scores as 0."""
    if not dimension_scores:
        return 0.0
    return round(sum(dimension_scores.values()) / len(dimension_scores), 2)


def classify_technology(overall_score: float, momentum: float, maturity: float) -> Classification:
    """Maps calculated scores to the Technology Radar categories used in
    the final report (spec section 7). Thresholds are a starting point,
    not a validated model — kept here so they're easy to tune."""
    if maturity >= 7:
        return "Established"
    if momentum >= 7 and overall_score >= 6:
        return "Hot"
    if overall_score >= 4:
        return "Emerging"
    return "Experimental"
