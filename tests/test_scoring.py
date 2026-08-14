from app.models.repository import GitHubIntelligenceScore
from app.services.scoring import classify_technology, github_composite_score, technology_overall_score


def test_github_composite_score_is_equal_weighted_mean():
    score = GitHubIntelligenceScore(
        repository_activity=10,
        recent_releases=10,
        contributor_activity=10,
        issue_activity=10,
        community_adoption=10,
        organization_adoption=10,
        documentation_quality=10,
        project_maturity=10,
    )
    assert github_composite_score(score) == 10.0


def test_github_composite_score_never_uses_stars():
    """The model has no star_count field at all — this is a structural
    guarantee, not just a scoring-weight choice."""
    assert "star" not in GitHubIntelligenceScore.model_fields


def test_technology_overall_score_empty_is_zero():
    assert technology_overall_score({}) == 0.0


def test_technology_overall_score_mean():
    assert technology_overall_score({"a": 4, "b": 8}) == 6.0


def test_classify_technology_established_when_mature():
    assert classify_technology(overall_score=9, momentum=9, maturity=8) == "Established"


def test_classify_technology_hot_when_high_momentum_and_overall():
    assert classify_technology(overall_score=7, momentum=8, maturity=3) == "Hot"


def test_classify_technology_emerging_mid_overall():
    assert classify_technology(overall_score=5, momentum=3, maturity=2) == "Emerging"


def test_classify_technology_experimental_when_low():
    assert classify_technology(overall_score=2, momentum=1, maturity=1) == "Experimental"
