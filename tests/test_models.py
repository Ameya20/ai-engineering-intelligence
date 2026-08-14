from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.models.evidence import ResearchEvidence
from app.models.repository import GitHubIntelligenceScore, RepositoryAssessment
from app.models.trend import TrendCandidate


def _evidence(**overrides) -> dict:
    base = {
        "source_url": "https://github.com/foo/bar",
        "source_type": "github",
        "title": "bar",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "claim": "bar is active",
        "relevance": 0.9,
        "reliability": 0.9,
    }
    base.update(overrides)
    return base


def test_research_evidence_requires_relevance_in_0_1():
    with pytest.raises(ValidationError):
        ResearchEvidence.model_validate(_evidence(relevance=1.5))


def test_research_evidence_source_url_optional():
    """source_url is allowed to be None only when no tool was available —
    this is a deliberate escape hatch, not a mistake, so it must not be
    a required field."""
    ev = ResearchEvidence.model_validate(_evidence(source_url=None))
    assert ev.source_url is None


def test_research_evidence_rejects_unknown_source_type():
    with pytest.raises(ValidationError):
        ResearchEvidence.model_validate(_evidence(source_type="tweet"))


def test_trend_candidate_score_bounds():
    with pytest.raises(ValidationError):
        TrendCandidate.model_validate(
            {
                "name": "x",
                "category": "y",
                "momentum_score": 11,
                "maturity_score": 5,
                "enterprise_relevance_score": 5,
                "confidence": "Low",
            }
        )


def test_trend_candidate_evidence_defaults_empty():
    trend = TrendCandidate.model_validate(
        {
            "name": "x",
            "category": "y",
            "momentum_score": 5,
            "maturity_score": 5,
            "enterprise_relevance_score": 5,
            "confidence": "Low",
        }
    )
    assert trend.evidence == []


def test_repository_assessment_score_is_optional():
    """score is None when there isn't enough live evidence to compute
    one — must not be required, or agents would be forced to invent a
    composite score with nothing behind it."""
    repo = RepositoryAssessment.model_validate(
        {
            "full_name": "foo/bar",
            "description": "d",
            "url": "https://github.com/foo/bar",
            "maturity": "experimental",
            "actively_maintained": True,
        }
    )
    assert repo.score is None


def test_repository_assessment_rejects_unknown_maturity():
    with pytest.raises(ValidationError):
        RepositoryAssessment.model_validate(
            {
                "full_name": "foo/bar",
                "description": "d",
                "url": "https://github.com/foo/bar",
                "maturity": "legendary",
                "actively_maintained": True,
            }
        )


def test_github_intelligence_score_bounds():
    with pytest.raises(ValidationError):
        GitHubIntelligenceScore(
            repository_activity=11,
            recent_releases=5,
            contributor_activity=5,
            issue_activity=5,
            community_adoption=5,
            organization_adoption=5,
            documentation_quality=5,
            project_maturity=5,
        )
