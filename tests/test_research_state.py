"""Tests for app/services/research_state.py — the layer that turned out,
during live Phase 7 testing, to be the difference between a graceful
"this failed" and a fabricated GitHub repo. See the fence-stripping
tests: without them, a fully correct sub-agent JSON result wrapped in
```json fences gets misread as a parse failure, which is exactly what
let the orchestrator LLM rationalize its way into inventing data.
"""
import json

import pytest

from app.services.research_state import (
    EVALUATIONS,
    EVIDENCE,
    GITHUB_PROJECTS,
    TOOL_FAILURES,
    get_research_state_snapshot,
    record_sub_agent_result,
)

VALID_REPO = {
    "full_name": "foo/bar",
    "description": "d",
    "url": "https://github.com/foo/bar",
    "maturity": "experimental",
    "actively_maintained": True,
    "evidence": [
        {
            "source_url": "https://github.com/foo/bar",
            "source_type": "github",
            "title": "bar",
            "retrieved_at": "2020-01-01T00:00:00Z",
            "claim": "bar exists",
            "relevance": 1,
            "reliability": 1,
        }
    ],
}

VALID_EVALUATION = {
    "technology": "MCP",
    "scores": {
        "momentum": 8,
        "technical_significance": 8,
        "production_maturity": 6,
        "developer_adoption": 7,
        "enterprise_relevance": 7,
        "ecosystem_strength": 7,
        "longevity_potential": 7,
        "learning_value": 8,
        "build_potential": 8,
    },
    "overall_score": 7.3,
    "classification": "Hot",
    "evidence": [],
    "reasoning": "strong evidence",
    "confidence": "High",
}


@pytest.fixture
def state():
    return {}


def test_valid_list_result_accumulates(state):
    record_sub_agent_result("GitHubIntelligenceAgent", "mcp repos", json.dumps([VALID_REPO]), state)
    snap = get_research_state_snapshot(state)
    assert len(snap[GITHUB_PROJECTS]) == 1
    assert snap[GITHUB_PROJECTS][0]["full_name"] == "foo/bar"
    assert snap[TOOL_FAILURES] == []


def test_empty_list_is_not_a_failure(state):
    """An agent legitimately finding nothing must not be conflated with
    a broken tool call — that distinction is the whole point of
    tool_failures existing as a separate list."""
    record_sub_agent_result("GitHubIntelligenceAgent", "mcp repos", "[]", state)
    snap = get_research_state_snapshot(state)
    assert snap[GITHUB_PROJECTS] == []
    assert snap[TOOL_FAILURES] == []


def test_empty_string_result_is_a_failure(state):
    """This is what AgentTool actually returns when a nested sub-agent
    run produces no final content and no error message."""
    reason = record_sub_agent_result("GitHubIntelligenceAgent", "mcp repos", "", state)
    assert reason is not None
    snap = get_research_state_snapshot(state)
    assert snap[GITHUB_PROJECTS] == []
    assert len(snap[TOOL_FAILURES]) == 1
    assert snap[TOOL_FAILURES][0]["agent"] == "GitHubIntelligenceAgent"


def test_markdown_fenced_json_is_not_treated_as_a_failure(state):
    """Regression test for the fabrication bug found live in Phase 7:
    gemini-2.5-flash wrapped a fully correct GitHubIntelligenceAgent
    JSON array in ```json fences despite explicit instructions not to.
    Before the fix, that made a *good* result indistinguishable from an
    empty/error one, and the orchestrator recovered by inventing a
    plausible-looking repo instead of reporting the failure."""
    fenced = "```json\n" + json.dumps([VALID_REPO]) + "\n```"
    reason = record_sub_agent_result("GitHubIntelligenceAgent", "mcp repos", fenced, state)
    assert reason is None
    snap = get_research_state_snapshot(state)
    assert len(snap[GITHUB_PROJECTS]) == 1
    assert snap[TOOL_FAILURES] == []


def test_bare_fence_without_json_language_tag_also_strips(state):
    fenced = "```\n" + json.dumps([VALID_REPO]) + "\n```"
    reason = record_sub_agent_result("GitHubIntelligenceAgent", "mcp repos", fenced, state)
    assert reason is None
    assert len(get_research_state_snapshot(state)[GITHUB_PROJECTS]) == 1


def test_multiple_calls_accumulate_not_overwrite(state):
    record_sub_agent_result("GitHubIntelligenceAgent", "topic a", json.dumps([VALID_REPO]), state)
    other_repo = {**VALID_REPO, "full_name": "foo/baz", "url": "https://github.com/foo/baz"}
    record_sub_agent_result("GitHubIntelligenceAgent", "topic b", json.dumps([other_repo]), state)
    snap = get_research_state_snapshot(state)
    assert {r["full_name"] for r in snap[GITHUB_PROJECTS]} == {"foo/bar", "foo/baz"}
    assert snap["research_topics"] == ["topic a", "topic b"]


def test_duplicate_topic_not_repeated(state):
    record_sub_agent_result("GitHubIntelligenceAgent", "same topic", json.dumps([VALID_REPO]), state)
    record_sub_agent_result("GitHubIntelligenceAgent", "same topic", "[]", state)
    assert get_research_state_snapshot(state)["research_topics"] == ["same topic"]


def test_evidence_retrieved_at_is_stamped_not_trusted(state):
    """The model can only guess wall-clock time; retrieved_at is
    metadata we control and must reflect when we actually parsed the
    result, not whatever the model wrote (observed live: a hardcoded
    stale placeholder date on otherwise-correct output)."""
    record_sub_agent_result("GitHubIntelligenceAgent", "mcp repos", json.dumps([VALID_REPO]), state)
    stamped = get_research_state_snapshot(state)[GITHUB_PROJECTS][0]["evidence"][0]["retrieved_at"]
    assert not stamped.startswith("2020-01-01")


def test_technology_evaluation_accumulates_across_calls(state):
    record_sub_agent_result("TechnologyEvaluationAgent", "MCP", json.dumps(VALID_EVALUATION), state)
    second = {**VALID_EVALUATION, "technology": "ADK"}
    record_sub_agent_result("TechnologyEvaluationAgent", "ADK", json.dumps(second), state)
    snap = get_research_state_snapshot(state)
    assert {e["technology"] for e in snap[EVALUATIONS]} == {"MCP", "ADK"}


def test_synthesis_agent_result_stored_as_final_report_not_parsed_as_json(state):
    markdown = "## Executive Summary\nSomething happened."
    reason = record_sub_agent_result("IntelligenceSynthesisAgent", "full report", markdown, state)
    assert reason is None
    assert state["final_report"] == markdown


def test_malformed_json_is_recorded_as_failure_with_agent_name(state):
    reason = record_sub_agent_result("DocumentationResearchAgent", "mcp docs", "not json at all {{{", state)
    assert reason is not None
    snap = get_research_state_snapshot(state)
    assert snap[EVIDENCE] == []
    assert snap[TOOL_FAILURES][0]["agent"] == "DocumentationResearchAgent"


def test_non_array_json_is_a_failure_not_silently_accepted(state):
    reason = record_sub_agent_result("GitHubIntelligenceAgent", "mcp repos", json.dumps({"not": "a list"}), state)
    assert reason is not None
    assert get_research_state_snapshot(state)[GITHUB_PROJECTS] == []


def test_invoked_agents_tracks_every_call_success_or_failure(state):
    """Needed for eval scoring of 'correct agent delegation' (spec
    section 18) — must record a call whether it succeeded or failed."""
    record_sub_agent_result("GitHubIntelligenceAgent", "a", json.dumps([VALID_REPO]), state)
    record_sub_agent_result("DocumentationResearchAgent", "b", "not json", state)
    assert get_research_state_snapshot(state)["invoked_agents"] == [
        "GitHubIntelligenceAgent",
        "DocumentationResearchAgent",
    ]


def test_unknown_agent_name_is_a_no_op(state):
    reason = record_sub_agent_result("SomeRandomTool", "x", "irrelevant", state)
    assert reason is None
    snap = get_research_state_snapshot(state)
    assert snap[GITHUB_PROJECTS] == snap[EVIDENCE] == snap[EVALUATIONS] == []
