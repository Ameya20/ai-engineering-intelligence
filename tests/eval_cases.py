"""The 5 canonical evaluation queries from spec section 18, plus what a
"correct" run should look like structurally. This module has zero test
framework dependency on purpose — it's imported both by
tests/test_eval_harness.py (deterministic checks against synthetic
research state) and by run_eval.py (live runs against the real agent).

What's automated vs. not, per spec section 18's dimension list:
  automated here:  correct agent delegation, tool usage (failure rate),
                    source coverage (evidence has source_url), basic
                    completeness (expected report sections present)
  NOT automated:    factuality, hallucination rate beyond structural
                    consistency, recency, ranking quality — these need
                    a human (or a separate LLM-judge pass, not built
                    yet) to actually read the output. The harness says
                    so explicitly rather than faking a score for them.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvalCase:
    query: str
    description: str
    # Sub-agents a well-delegated run should invoke at least once.
    # Not exhaustive/exclusive — root is allowed to call more if the
    # query warrants it (spec: "don't force every request through
    # every agent" cuts both ways — under-calling is the failure mode
    # this checks for, not over-calling).
    expected_sub_agents: frozenset[str]
    # Markdown section headers a full-report-style answer should have
    # (only checked when expect_synthesis is True).
    expect_synthesis: bool = False
    expected_report_sections: tuple[str, ...] = field(default_factory=tuple)


EVAL_CASES: list[EvalCase] = [
    EvalCase(
        query="What is MCP?",
        description="Mode 2: technology research — should ground the answer in real sources, not just recall.",
        expected_sub_agents=frozenset({"DocumentationResearchAgent", "GitHubIntelligenceAgent"}),
    ),
    EvalCase(
        query="What are the latest agent engineering trends?",
        description="Mode 1: trend discovery — broad query, should end in a synthesized report.",
        expected_sub_agents=frozenset({"TrendDiscoveryAgent", "GitHubIntelligenceAgent"}),
        expect_synthesis=True,
        expected_report_sections=(
            "Executive Summary",
            "Top Trends",
            "Technology Radar",
            "Recommendations",
        ),
    ),
    EvalCase(
        query="Find interesting AI agent repositories.",
        description="Mode 4: GitHub discovery — should call GitHubIntelligenceAgent directly, no unnecessary detour.",
        expected_sub_agents=frozenset({"GitHubIntelligenceAgent"}),
    ),
    EvalCase(
        query="Compare ADK and LangGraph.",
        description="Mode 3: comparison — should research both sides, not just one.",
        expected_sub_agents=frozenset({"GitHubIntelligenceAgent"}),
    ),
    EvalCase(
        query="What should I learn next if I want to become stronger at agent architecture?",
        description="Mode 6: learning recommendation — should ground advice in actual research, not generic tips.",
        expected_sub_agents=frozenset({"TrendDiscoveryAgent", "GitHubIntelligenceAgent"}),
    ),
]
