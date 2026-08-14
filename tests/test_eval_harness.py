from app.services.evaluation import evaluate_run
from tests.eval_cases import EVAL_CASES, EvalCase


def test_eval_cases_cover_all_five_spec_modes():
    assert len(EVAL_CASES) == 5


def test_full_delegation_scores_1():
    case = EvalCase(
        query="q",
        description="d",
        expected_sub_agents=frozenset({"GitHubIntelligenceAgent", "TrendDiscoveryAgent"}),
    )
    state = {"invoked_agents": ["TrendDiscoveryAgent", "GitHubIntelligenceAgent"], "tool_failures": []}
    result = evaluate_run(case, state, final_answer="whatever")
    assert result.delegation_score == 1.0
    assert result.missing_expected_agents == []


def test_partial_delegation_is_flagged():
    case = EvalCase(
        query="q",
        description="d",
        expected_sub_agents=frozenset({"GitHubIntelligenceAgent", "TrendDiscoveryAgent"}),
    )
    state = {"invoked_agents": ["TrendDiscoveryAgent"], "tool_failures": []}
    result = evaluate_run(case, state, final_answer="whatever")
    assert result.delegation_score == 0.5
    assert result.missing_expected_agents == ["GitHubIntelligenceAgent"]
    assert any("Under-delegation" in n for n in result.notes)


def test_source_coverage_counts_embedded_and_standalone_evidence():
    case = EvalCase(query="q", description="d", expected_sub_agents=frozenset())
    state = {
        "invoked_agents": [],
        "tool_failures": [],
        "github_projects": [
            {"evidence": [{"source_url": "https://x"}, {"source_url": None}]},
        ],
        "evidence": [{"source_url": "https://y"}],
    }
    result = evaluate_run(case, state, final_answer="")
    assert result.source_coverage == 0.67  # 2 of 3 have a source_url


def test_source_coverage_none_when_no_evidence_at_all():
    case = EvalCase(query="q", description="d", expected_sub_agents=frozenset())
    result = evaluate_run(case, {"invoked_agents": [], "tool_failures": []}, final_answer="")
    assert result.source_coverage is None


def test_completeness_checks_expected_sections_present():
    case = EvalCase(
        query="q",
        description="d",
        expected_sub_agents=frozenset(),
        expect_synthesis=True,
        expected_report_sections=("Executive Summary", "Recommendations"),
    )
    state = {"invoked_agents": [], "tool_failures": []}
    complete = evaluate_run(case, state, final_answer="## Executive Summary\nfoo\n## Recommendations\nbar")
    assert complete.completeness_ok is True
    assert complete.missing_sections == []

    incomplete = evaluate_run(case, state, final_answer="## Executive Summary\nfoo")
    assert incomplete.completeness_ok is False
    assert incomplete.missing_sections == ["Recommendations"]


def test_completeness_not_checked_when_synthesis_not_expected():
    case = EvalCase(query="q", description="d", expected_sub_agents=frozenset())
    result = evaluate_run(case, {"invoked_agents": [], "tool_failures": []}, final_answer="anything")
    assert result.completeness_ok is None


def test_notes_always_disclose_what_is_not_automated():
    """The harness must never silently imply it scored factuality or
    hallucination — those need a human read of the actual answer."""
    case = EvalCase(query="q", description="d", expected_sub_agents=frozenset())
    result = evaluate_run(case, {"invoked_agents": [], "tool_failures": []}, final_answer="")
    joined = " ".join(result.notes)
    assert "factuality" in joined
    assert "hallucination_rate" in joined
