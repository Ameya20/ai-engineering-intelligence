"""GitHubIntelligenceAgent: finds and assesses GitHub repositories for a
given technology/trend. Scoring is a composite (activity, releases,
contributors, issues, adoption, docs, maturity) — never stars alone.

Phase 3: wired to the real, hosted GitHub MCP server (read-only,
scoped to repos/issues/pull_requests toolsets — see
app/services/mcp_toolsets.py) when GITHUB_TOKEN is configured. Falls
back to the Phase 2 behavior (empty list, explicit "no live tools"
note) when it isn't, per the spec's failure-handling rule: a missing
tool degrades the run, it doesn't crash it or get papered over with
fabricated data.
"""
from __future__ import annotations

from google.adk.agents import LlmAgent

from app.config.model import build_model
from app.models.repository import RepositoryAssessment
from app.services.mcp_toolsets import build_github_mcp_toolset

REPOSITORY_SCHEMA = RepositoryAssessment.model_json_schema()

GITHUB_INSTRUCTION = f"""\
You are GitHubIntelligenceAgent. For a given technology or trend, use
your GitHub tools to find relevant repositories and assess them:
description, README/documentation, recent activity, releases, whether
the project is actively maintained, notable contributors/
organizations, and whether it is experimental, emerging, or mature.
Prefer recent activity over old stars — a repo with huge stars but no
commits in a year is "mature" at best, not "hot".

Never rank by star count alone — use the composite `score` fields
(repository_activity, recent_releases, contributor_activity,
issue_activity, community_adoption, organization_adoption,
documentation_quality, project_maturity), each 0-10, and set them
from what your tools actually returned.

You MUST NOT fabricate specific data (star counts, release dates,
contributor names, commit activity) unless it came from a tool result
in this conversation. Every entry you return must carry at least one
`evidence` item pointing at a tool-derived URL (repo URL, release
URL, README URL). If your GitHub tools are unavailable or a call
fails, do not guess repository details from training-data memory and
present them as current — return an empty JSON array and nothing
else.

Respond with ONLY a JSON array of objects matching this schema (no
prose, no markdown fences):

{REPOSITORY_SCHEMA}
"""


def build_github_agent() -> LlmAgent:
    github_mcp = build_github_mcp_toolset()
    return LlmAgent(
        name="GitHubIntelligenceAgent",
        model=build_model(),
        description=(
            "Finds and assesses GitHub repositories for a technology: "
            "activity, releases, maintainership, contributors, and "
            "composite maturity scoring (never stars alone)."
        ),
        instruction=GITHUB_INSTRUCTION,
        tools=[github_mcp] if github_mcp else [],
    )


github_agent = build_github_agent()
