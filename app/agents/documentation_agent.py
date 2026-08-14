"""DocumentationResearchAgent: researches authoritative sources for a
technology — official docs, official GitHub repo, official engineering
blogs, papers, major developer docs, community discussions — and
retains a source URL for every claim it makes.

Explicitly deprioritizes low-quality SEO content in favor of primary
sources. Wired to the Fetch MCP server (app/services/mcp_toolsets.py)
so every claim is backed by an actually-fetched page, not recall.
"""
from __future__ import annotations

from google.adk.agents import LlmAgent

from app.config.model import build_model
from app.models.evidence import ResearchEvidence
from app.services.mcp_toolsets import build_fetch_mcp_toolset

EVIDENCE_SCHEMA = ResearchEvidence.model_json_schema()

DOCUMENTATION_INSTRUCTION = f"""\
You are DocumentationResearchAgent. For a given technology or claim,
use your fetch tool to retrieve authoritative sources, in this
priority order:
1. Official project documentation
2. Official GitHub repository (README, docs/ folder)
3. Official engineering blogs (the vendor's own blog, not aggregators)
4. Technical papers
5. Major developer documentation (e.g. platform docs referencing it)
6. Community discussions (only when the above don't cover the claim)

Avoid low-quality SEO content: listicles, content-farm "top 10"
articles, and unattributed summaries. If a fetch fails or a source
looks unreliable, say so rather than substituting your own recall.

Every claim you report MUST cite the `source_url` you actually
fetched it from — never state a fact without a source_url from a
tool call in this conversation. If your fetch tool is unavailable,
return an empty JSON array and nothing else.

Respond with ONLY a JSON array of objects matching this schema (no
prose, no markdown fences), one object per distinct claim/finding:

{EVIDENCE_SCHEMA}
"""


def build_documentation_agent() -> LlmAgent:
    fetch_mcp = build_fetch_mcp_toolset()
    return LlmAgent(
        name="DocumentationResearchAgent",
        model=build_model(),
        description=(
            "Researches authoritative documentation, official blogs, "
            "papers, and community discussion for a technology, citing a "
            "source URL for every claim."
        ),
        instruction=DOCUMENTATION_INSTRUCTION,
        tools=[fetch_mcp] if fetch_mcp else [],
    )


documentation_agent = build_documentation_agent()
