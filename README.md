# AI Engineering Intelligence Agent

A multi-agent research platform, built on Google ADK and MCP, that
continuously researches the AI engineering ecosystem — trending
frameworks, MCP servers, agent patterns, GitHub activity, and what's
actually production-ready — and answers questions about it with
evidence, sources, and confidence levels instead of a plain LLM guess.

```bash
python -m app "What's trending in AI engineering right now?"
```

## What this does and doesn't do

It does: decompose your question, decide which specialized agents it
actually needs, have them go research live sources (GitHub, official
docs), and synthesize a sourced report.

It doesn't: pretend to know things it didn't research. Every agent is
explicitly instructed to return "no result" rather than invent
plausible-sounding data when its tools are unavailable or a call
fails — and the orchestrator is instructed the same way about
sub-agent failures. This was tested live, not just written as an
aspiration (see [Evaluation](#evaluation)).

## Why multi-agent, not one LLM with tools

A single LLM calling a pile of tools has no separation between
"research" and "judgment" — it decides what's trending and how good a
repo is in the same breath it's deciding which API to call next, with
no way to trace a conclusion back to what it actually found.

This system separates those concerns into agents with one job each:
find trend candidates, inspect GitHub repos, research documentation,
score how much a technology matters, and synthesize the final report.
The root agent decides which of these a given question actually needs
— a narrow "what is MCP?" doesn't need the same agents as a broad
"what's trending?" — rather than running everything through every
agent every time.

## Why Google ADK

ADK gives us `LlmAgent`, `AgentTool` (for one agent to call another
as a tool, with the orchestrating LLM in control of the conversation),
native OpenTelemetry tracing on every agent/tool call already using
GenAI semantic conventions, and first-class MCP tool support
(`McpToolset`) — all of which this project uses directly rather than
reimplementing.

## Why MCP

MCP is the actual interface to GitHub and to the web, not a
demonstration of MCP for its own sake: `GitHubIntelligenceAgent` talks
to GitHub's own hosted remote MCP server, and `DocumentationResearchAgent`
talks to a local Fetch MCP server. Neither hand-rolls a GitHub API
client or an HTTP-fetching tool — MCP is the actual tool boundary.

## Architecture

An interactive view of the architecture is available [here](https://claude.ai/code/artifact/a62b2d47-e0f0-4e05-888e-27ad22502921).

```text
                    AIEngineeringIntelligenceAgent (root)
                                  │
        decides which of these a given query actually needs:
                                  │
      ┌───────────┬───────────────┬──────────────────┬─────────────┐
      ▼           ▼               ▼                   ▼             ▼
 TrendDiscovery  GitHub      Documentation      Technology     Intelligence
    Agent    IntelligenceAgent ResearchAgent   EvaluationAgent  SynthesisAgent
      │           │               │                   │             │
  (no tools;   GitHub MCP     Fetch MCP        compute_overall_    (no tools;
  general      (hosted,       (local stdio,    and_classification   synthesizes
  knowledge    read-only,     mcp-server-      tool — deterministic  everything
  only, so     repos/issues/  fetch)           scoring, not LLM      the others
  always       pull_requests)                  arithmetic)          found)
  low-conf.)
      │           │               │                   │             │
      └───────────┴───────────────┴──────────────────┴─────────────┘
                                  │
                    every result folded into shared
                    ADK session state as it comes back
                 (research_topics, candidate_trends,
                  github_projects, evidence, evaluations,
                  tool_failures, invoked_agents)
                                  │
                          final answer to user
```

Sub-agents are invoked via `AgentTool`, which lets the root LLM decide
*whether* and *how many times* to call each one, rather than a fixed
pipeline that always runs every stage. `AgentTool` also seeds each
sub-agent's session with a copy of the root's session state and
merges results back on return, which is what makes the shared research
state above work without extra plumbing.

## Agents

| Agent | Job | Tools |
|---|---|---|
| `AIEngineeringIntelligenceAgent` (root) | Decomposes the query, decides which sub-agents to call, synthesizes the final answer if it doesn't delegate that to `IntelligenceSynthesisAgent` | `AgentTool` × 5, `get_research_state` |
| `TrendDiscoveryAgent` | Proposes candidate trends across categories (agents, MCP, observability, evals, inference infra, coding agents, etc. — not a fixed list) | None — reasons from general knowledge, always marks itself low-confidence |
| `GitHubIntelligenceAgent` | Finds/assesses GitHub repos: activity, releases, maintainership, composite maturity score (never star count alone) | GitHub MCP (hosted, read-only) |
| `DocumentationResearchAgent` | Researches official docs/blogs/papers, cites a source URL for every claim | Fetch MCP (local) |
| `TechnologyEvaluationAgent` | Scores a technology across 9 dimensions (momentum, technical significance, production maturity, adoption, enterprise relevance, ecosystem, longevity, learning value, build potential) | `compute_overall_and_classification` (deterministic — the LLM judges the 9 inputs, code computes the composite) |
| `IntelligenceSynthesisAgent` | Turns everything the other agents found into one report: executive summary, top trends, GitHub projects to watch, technology radar (🔥/🟠/🟢/⚪), recommendations, sources | None — synthesizes what it's given |

## MCP integrations

- **GitHub MCP** — GitHub's official hosted remote server
  (`https://api.githubcopilot.com/mcp/`, streamable HTTP), scoped via
  `X-MCP-Readonly: true` and `X-MCP-Toolsets: repos,issues,pull_requests`
  so no write-capable tool is ever exposed to the agent.
- **Fetch MCP** — `mcp-server-fetch`, run locally over stdio
  (`python -m mcp_server_fetch` inside this project's venv, not `uvx`
  — see the docstring in `app/services/mcp_toolsets.py` for why: `uvx`
  resolves an incompatible `mcp` SDK version on cold start).

Both are optional at runtime: if `GITHUB_TOKEN` is unset or
`mcp_server_fetch` isn't installed, the corresponding agent runs with
no tools and is instructed to say so rather than fabricate results.

## Example queries

```bash
python -m app "What's trending in AI engineering right now?"
python -m app "Tell me everything important about MCP."
python -m app "Compare ADK, LangGraph and CrewAI."
python -m app "Find the most interesting agent engineering repositories."
python -m app "What changed in AI agent engineering over the last 30 days?"
python -m app "What should I learn next if I want to become stronger at agent architecture?"
python -m app "What should I build using MCP and ADK?"
python -m app --topic "AI agents" --days 30 "What's new?"
```

## Setup

Requires Python ≥3.10.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in the values below
```

## Configuration

All via `.env` (see `.env.example`):

| Variable | Required | Purpose |
|---|---|---|
| `GOOGLE_API_KEY` | Yes, unless `ADK_MODEL` is non-Gemini | Gemini API key (Google AI Studio) for every agent's `LlmAgent` |
| `GROQ_API_KEY` | Only if `ADK_MODEL` starts with `groq/` | Groq API key ([free tier](https://console.groq.com/keys)) |
| `CEREBRAS_API_KEY` | Only if `ADK_MODEL` starts with `cerebras/` | Cerebras API key ([free tier](https://cloud.cerebras.ai)) |
| `ADK_MODEL` | No (defaults to `gemini-2.5-flash`) | Model used by all agents. Any provider `google-adk`'s `LiteLlm` integration supports works — set e.g. `groq/llama-3.3-70b-versatile` or `cerebras/llama-3.3-70b` to dodge Gemini's free-tier rate limits |
| `GITHUB_TOKEN` | No, but `GitHubIntelligenceAgent` has no live evidence without it | Read-only GitHub PAT for the hosted GitHub MCP server |
| `LOG_LEVEL` | No (defaults to `INFO`) | Python logging level |

Switching provider is config-only from the `.env` side: every agent calls
`build_model()` (`app/config/model.py`), which passes `ADK_MODEL` straight
through as a string for providers ADK's registry already knows about
(`gemini-*`, `groq/*`, `openai/*`, ...), and falls back to wrapping it in
ADK's `LiteLlm` for providers that aren't in that lazy-registration list
(e.g. `cerebras/*`) — so a new provider is a `.env` change, not a code
change, as long as it's supported by [LiteLLM](https://docs.litellm.ai/docs/providers).

## Running locally

```bash
python -m app "What's trending in AI engineering right now?"
```

Each run writes its full research state and final answer to
`research/raw/<timestamp>_<slug>.json` and
`research/reports/<timestamp>_<slug>.md` — useful for inspecting
exactly what evidence backed an answer, independent of what made it
into the printed text.

## Running via the `/ai_intel` Claude Code skill

If you're working in this repo through [Claude Code](https://claude.com/claude-code),
`.claude/skills/ai_intel/SKILL.md` wraps the CLI above as a slash command
so you don't need a terminal open:

```
/ai_intel What's trending in AI engineering right now?
/ai_intel recent developments in RAG evaluation --topic retrieval --days 30
```

It runs `.venv/bin/python -m app ...` with your query (splitting off a
trailing `--topic`/`--days` into real CLI flags) and pastes the resulting
report back into the conversation verbatim — same live Gemini/GitHub/Fetch
MCP run as calling the CLI directly, just without leaving the chat. If
`args` is empty it'll ask what to research rather than guessing, since
each run makes real API calls.

Using a different coding agent instead of Claude Code? `SKILL.md` is
plain Markdown instructions, not Claude-specific — create that agent's
own equivalent config folder in the repo root (e.g. `.cursor/`,
`.windsurf/`, whatever your agent looks for) and drop the same
instructions in there in the format it expects, pointed at the same
`.venv/bin/python -m app "<query>" [--topic TOPIC] [--days N]` command.

## Testing

```bash
pip install -r requirements.txt   # includes pytest
pytest tests/ -v
```

All 41+ tests are deterministic and free — no API calls, no network.
They cover the pydantic models, the composite scoring math, and most
importantly `app/services/research_state.py`: the layer that parses
every sub-agent's result, decides whether it succeeded, and rewrites
what the orchestrator LLM sees on failure so it can't mistake a broken
tool call for "nothing found" and rationalize its way into inventing
data. That's not a hypothetical concern — it happened live during
development (see `test_markdown_fenced_json_is_not_treated_as_a_failure`
and the git history around it) and the regression test stays in the
suite for exactly that reason.

## Evaluation

`tests/eval_cases.py` defines the 5 canonical queries from the
project's evaluation strategy ("What is MCP?", trend discovery, GitHub
discovery, a comparison, and a learning recommendation). Run them
live against the real agent with:

```bash
python -m tests.run_eval               # all 5 cases
python -m tests.run_eval --limit 1      # just the first, as a smoke test
```

This is *not* part of the pytest suite — it makes real Gemini + MCP
calls (non-deterministic, and a full run can use a meaningful chunk of
a free-tier daily quota) and writes a scored report to
`research/evaluations/`.

What gets scored automatically, honestly:

- **Correct agent delegation** — did the run call the sub-agents the
  query actually needed?
- **Tool usage** — how many sub-agent calls failed?
- **Source coverage** — what fraction of evidence carries a real
  `source_url`?
- **Completeness** — for broad queries, are the expected report
  sections (Executive Summary, Top Trends, Technology Radar,
  Recommendations) present?

What is explicitly **not** automated — factuality, hallucination rate
beyond structural consistency, recency judgment, ranking quality — the
report says so outright rather than faking a score, the same
observed-evidence-vs-agent-judgment distinction the agents themselves
are required to make.

## Observability

Every agent invocation and tool call is traced natively by ADK
(`google.adk.telemetry`) using OpenTelemetry GenAI semantic
conventions — this project didn't reimplement tracing, it attached a
compact exporter (`app/services/observability.py`) so those spans
print as one readable log line each:

```text
invoke_agent actor=GitHubIntelligenceAgent duration_ms=1840 status=OK trace_id=...
execute_tool actor=search_repositories duration_ms=310 status=OK trace_id=...
```

Prompt/response content is not attached to spans (ADK's default), so
nothing sensitive ends up in these logs.

## Future extensions

Per the original design, the root agent doesn't need architectural
changes to gain more research agents — each is just another
`AgentTool` the root can choose to call. Candidates: `ArxivAgent`,
`HackerNewsAgent`, `RedditResearchAgent`, `ModelBenchmarkAgent`,
`SecurityResearchAgent`. A Filesystem MCP server for local research
artifacts was considered but not added — plain file I/O
(`research/raw/`, `research/reports/`) covered the current need
without the extra moving part.
