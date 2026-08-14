"""Tests for root_agent._after_tool_callback — specifically that a
sub-agent parse failure gets its result *rewritten* before the
orchestrator LLM ever sees it, not just logged. Logging alone was not
enough in practice: with the callback returning None on failure (the
original implementation), the orchestrator LLM saw an empty/garbled
string and, live, chose to answer from its own recall instead of
reporting the failure. Overriding the value it sees is what actually
prevents that.
"""
import json

from app.agents.root_agent import _after_tool_callback


class _FakeTool:
    def __init__(self, name: str):
        self.name = name


class _FakeToolContext:
    def __init__(self):
        self.state: dict = {}


def test_non_sub_agent_tool_is_ignored():
    tool = _FakeTool("get_research_state")
    ctx = _FakeToolContext()
    result = _after_tool_callback(tool=tool, args={}, tool_context=ctx, tool_response={"x": 1})
    assert result is None


def test_successful_result_is_not_overridden():
    tool = _FakeTool("GitHubIntelligenceAgent")
    ctx = _FakeToolContext()
    repo = json.dumps(
        [
            {
                "full_name": "foo/bar",
                "description": "d",
                "url": "https://github.com/foo/bar",
                "maturity": "experimental",
                "actively_maintained": True,
            }
        ]
    )
    result = _after_tool_callback(
        tool=tool, args={"request": "mcp repos"}, tool_context=ctx, tool_response=repo
    )
    assert result is None  # None means "don't override" — the LLM sees the real data
    assert len(ctx.state["github_projects"]) == 1


def test_failed_result_is_rewritten_into_an_explicit_failure_notice():
    tool = _FakeTool("GitHubIntelligenceAgent")
    ctx = _FakeToolContext()
    result = _after_tool_callback(
        tool=tool, args={"request": "mcp repos"}, tool_context=ctx, tool_response=""
    )
    assert result is not None
    assert "FAILED" in result
    assert "GitHubIntelligenceAgent" in result
    assert "do not answer using your own general knowledge" in result.lower()
    assert ctx.state["tool_failures"][0]["agent"] == "GitHubIntelligenceAgent"
