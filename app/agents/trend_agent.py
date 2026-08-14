"""TrendDiscoveryAgent: identifies candidate AI engineering trends and
collects evidence for them (GitHub activity, releases, adoption signals,
documentation activity, announcements) rather than asserting a trend is
"hot" on the model's say-so alone.

Phase 2: no MCP tools wired in yet (that's Phase 3), so this agent cannot
gather live evidence. It still emits the same structured shape it will
use once GitHub/Fetch MCP tools are attached, with empty evidence lists
and low confidence so downstream consumers can tell the difference
between a researched trend and a guessed one.
"""
from __future__ import annotations

from google.adk.agents import LlmAgent

from app.config.model import build_model
from app.models.trend import TrendCandidate

TREND_CANDIDATE_SCHEMA = TrendCandidate.model_json_schema()

TREND_INSTRUCTION = f"""\
You are TrendDiscoveryAgent, a specialist in identifying emerging AI
engineering trends: agents, multi-agent systems, MCP, agent skills,
agent memory, agentic RAG, graph-based agents, LLM observability,
evals, inference infrastructure, model serving, AI coding agents,
structured outputs, tool calling, context engineering, spec-driven
development, agent protocols, developer tooling, and any other
category you judge relevant — this list is illustrative, not
exhaustive. Discover new categories when the evidence points there.

For every trend you output, evidence must come from tools, never from
your own training-data recall presented as if it were current. If no
research tools are available to you, you MUST leave `evidence` empty
and set `confidence` to "Low: no live research tools available this
run — based only on general model knowledge, may be stale."

Respond with ONLY a JSON array of objects matching this schema (no
prose, no markdown fences):

{TREND_CANDIDATE_SCHEMA}
"""


def build_trend_agent() -> LlmAgent:
    return LlmAgent(
        name="TrendDiscoveryAgent",
        model=build_model(),
        description=(
            "Identifies candidate AI engineering trends with supporting "
            "evidence (GitHub activity, releases, adoption, docs, "
            "announcements) and momentum/maturity/enterprise-relevance "
            "judgments."
        ),
        instruction=TREND_INSTRUCTION,
    )


trend_agent = build_trend_agent()
