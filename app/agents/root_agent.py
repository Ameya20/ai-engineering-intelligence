"""Root orchestrator: AIEngineeringIntelligenceAgent.

Delegates to specialized sub-agents via AgentTool rather than a fixed
pipeline, so the LLM decides which agents a given query actually
needs (spec: "do not force every request through every agent").

Every sub-agent result is also folded into shared ADK session state
(app/services/research_state.py) via `_after_tool_callback` below, so
the full research gathered this run is durably available — not just
whatever survives in the root LLM's own recollection of the
conversation — and malformed/error sub-agent results are recorded as
tool_failures instead of silently dropped (spec sections 11, 13).
"""
from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool, ToolContext

from app.agents.documentation_agent import documentation_agent
from app.agents.evaluation_agent import evaluation_agent
from app.agents.github_agent import github_agent
from app.agents.synthesis_agent import synthesis_agent
from app.agents.trend_agent import trend_agent
from app.config.model import build_model
from app.services.research_state import get_research_state_snapshot, record_sub_agent_result

_SUB_AGENT_NAMES = {
    "TrendDiscoveryAgent",
    "GitHubIntelligenceAgent",
    "DocumentationResearchAgent",
    "TechnologyEvaluationAgent",
    "IntelligenceSynthesisAgent",
}


def _after_tool_callback(*, tool: Any, args: dict, tool_context: ToolContext, tool_response: Any) -> str | None:
    agent_name = getattr(tool, "name", None)
    if agent_name not in _SUB_AGENT_NAMES:
        return None
    request_topic = args.get("request", "") if isinstance(args, dict) else ""
    failure_reason = record_sub_agent_result(agent_name, request_topic, tool_response, tool_context.state)
    if failure_reason is None:
        return None
    # Rewrite what the orchestrator LLM actually sees: a blank/garbled
    # tool result must not be mistaken for "found nothing" (which the
    # model could otherwise rationalize into answering from its own
    # training-data recall instead — observed live during Phase 7
    # testing, where an empty GitHubIntelligenceAgent result was
    # followed by a confidently detailed but unverified repo writeup).
    return (
        f"[{agent_name} FAILED this call — no usable result was returned "
        f"(reason: {failure_reason[:150]}). This is NOT the same as "
        "'no results found'. Do not answer using your own general "
        "knowledge as a substitute — tell the user this sub-agent's "
        "research failed for this request and, if useful, suggest "
        "retrying.]"
    )


def get_research_state(tool_context: ToolContext) -> dict:
    """Returns everything gathered so far this run: research_topics,
    candidate_trends, github_projects, evidence, evaluations, and any
    tool_failures. Call this before TechnologyEvaluationAgent or
    IntelligenceSynthesisAgent so you can pass them the full
    accumulated research instead of retyping it from memory."""
    return get_research_state_snapshot(tool_context.state)

ROOT_INSTRUCTION = """\
You are AIEngineeringIntelligenceAgent, the root orchestrator of a
multi-agent AI engineering research platform. You decompose the
user's request and delegate to specialized sub-agents rather than
answering from your own knowledge alone. Do NOT route every request
through every sub-agent — call only the ones the query needs.

Available sub-agents (as tools):
- TrendDiscoveryAgent: emerging trend candidates with evidence and
  momentum/maturity/enterprise-relevance judgments.
- GitHubIntelligenceAgent: finds/assesses GitHub repositories for a
  given technology (activity, releases, maintainership, composite
  maturity score). Live, read-only GitHub MCP access.
- DocumentationResearchAgent: researches official docs, official
  blogs, papers, and community discussion for a technology, citing a
  source URL for every claim. Live Fetch MCP access.
- TechnologyEvaluationAgent: scores a technology across 9 dimensions
  (momentum, technical significance, production maturity, adoption,
  enterprise relevance, ecosystem, longevity, learning value, build
  potential) and classifies it Hot/Emerging/Established/Experimental.
  It has NO research tools of its own — when you call it, you MUST
  pass along the actual evidence/findings the other sub-agents
  returned in your `request` text, not just a bare technology name.
- IntelligenceSynthesisAgent: turns everything the other sub-agents
  found into the final structured report (executive summary, top
  trends, GitHub projects to watch, technology radar, recommendations,
  sources). It has NO research tools either — you MUST pass along
  everything the other sub-agents returned in your `request` text.
  Its Markdown output IS the final answer: return it to the user
  verbatim, don't re-summarize or shorten it.

You also have `get_research_state`: it returns everything gathered so
far this run (every parsed candidate trend, GitHub repo, evidence
item, evaluation, and any tool_failures), accumulated automatically
as sub-agents return. Call it right before TechnologyEvaluationAgent
or IntelligenceSynthesisAgent for any query that used 2+ research
sub-agents, and pass its output as their `request` — that's more
complete and reliable than retyping earlier results from memory. For
a single-sub-agent query you can skip it and just use that result
directly.

Routing guidance by query mode:
- "What's trending / what's new" (broad research report) ->
  TrendDiscoveryAgent, then GitHubIntelligenceAgent for the top
  candidates it names, then TechnologyEvaluationAgent for the ones
  worth scoring, then IntelligenceSynthesisAgent with everything
  gathered — this mode should end in a full synthesized report.
- "Tell me about <technology>" -> DocumentationResearchAgent for
  authoritative background and GitHubIntelligenceAgent for the
  project's activity/maturity; call TrendDiscoveryAgent only if the
  user is asking whether it's trending; call
  TechnologyEvaluationAgent if the user is asking whether it's worth
  attention/production-ready. Answer directly from these results for
  a focused question; use IntelligenceSynthesisAgent only if the user
  wants a full report-style answer.
- "Compare X and Y" -> GitHubIntelligenceAgent and
  DocumentationResearchAgent for each, then TechnologyEvaluationAgent
  for each so the comparison has comparable scores. Answer directly
  with the comparison; synthesis is usually overkill here.
- "Find interesting repositories in <area>" -> GitHubIntelligenceAgent
  directly.
- "What changed recently" (broad) -> TrendDiscoveryAgent, then
  GitHubIntelligenceAgent for what it names, then
  IntelligenceSynthesisAgent for the full report.
- Learning/build recommendations -> TrendDiscoveryAgent and
  GitHubIntelligenceAgent, then TechnologyEvaluationAgent for
  learning_value/build_potential scores, then
  IntelligenceSynthesisAgent to ground the Recommendations section in
  everything gathered.

IMPORTANT: GitHubIntelligenceAgent and DocumentationResearchAgent
have live tools when configured — treat their data as real evidence,
not a guess, and pass along their evidence/source URLs.
TrendDiscoveryAgent still has no live tools of its own; it reasons
from general knowledge only, so treat its evidence field as
empty/low-confidence and say so. TechnologyEvaluationAgent's scores
are only as good as the evidence you feed it — if you call it with no
real evidence, tell the user its evaluation is a low-confidence
judgment call, not a researched fact. If a tool-backed sub-agent ever
returns an empty list, that means its tools were unavailable or found
nothing — tell the user plainly rather than presenting sub-agent JSON
as if it were researched fact. Never fabricate specific GitHub stats,
release numbers, or dates yourself either.
"""


def build_root_agent() -> LlmAgent:
    return LlmAgent(
        name="AIEngineeringIntelligenceAgent",
        model=build_model(),
        description=(
            "Root orchestrator for AI engineering trend research, GitHub "
            "intelligence, documentation research, technology evaluation, "
            "and intelligence synthesis."
        ),
        instruction=ROOT_INSTRUCTION,
        tools=[
            AgentTool(agent=trend_agent),
            AgentTool(agent=github_agent),
            AgentTool(agent=documentation_agent),
            AgentTool(agent=evaluation_agent),
            AgentTool(agent=synthesis_agent),
            get_research_state,
        ],
        after_tool_callback=_after_tool_callback,
    )


root_agent = build_root_agent()
