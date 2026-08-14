"""Shared research-run state, kept in the root agent's ADK session state
rather than re-typed into every prompt (spec section 11/12).

Why this works across AgentTool calls: `AgentTool.run_async` seeds each
sub-agent's child session with a copy of the *parent's* state at call
time, and merges the child's state_delta back into the parent's state
when it returns (see google/adk/tools/agent_tool.py). So writing here,
from a callback on the ROOT agent's own tool_context, makes every
sub-agent's result durably visible for the rest of the run without the
root LLM having to retype it from memory into the next prompt.

Spec section 11 keys: current_query, research_topics, candidate_trends,
github_projects, evidence, evaluations, final_report. Spec section 13:
a sub-agent result that isn't valid JSON (a tool error, a truncated
response) is recorded as a failure instead of silently dropped or
mistaken for a legitimate "nothing found" empty list.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from app.models.evaluation import TechnologyEvaluation
from app.models.evidence import ResearchEvidence
from app.models.repository import RepositoryAssessment
from app.models.trend import TrendCandidate

logger = logging.getLogger("ai_engineering_intelligence.state")

CANDIDATE_TRENDS = "candidate_trends"
GITHUB_PROJECTS = "github_projects"
EVIDENCE = "evidence"
EVALUATIONS = "evaluations"
RESEARCH_TOPICS = "research_topics"
FINAL_REPORT = "final_report"
TOOL_FAILURES = "tool_failures"
INVOKED_AGENTS = "invoked_agents"

_LIST_AGENTS: dict[str, tuple[str, type]] = {
    "TrendDiscoveryAgent": (CANDIDATE_TRENDS, TrendCandidate),
    "GitHubIntelligenceAgent": (GITHUB_PROJECTS, RepositoryAssessment),
    "DocumentationResearchAgent": (EVIDENCE, ResearchEvidence),
}


_CODE_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*\n?(.*?)\n?```\s*$", re.DOTALL)


def _strip_code_fences(text: str) -> str:
    """Agents are instructed not to wrap JSON in markdown fences, but
    models do it anyway often enough that treating a fenced-but-valid
    response as a failure would be worse than just stripping the fence
    (confirmed live: gemini-2.5-flash wrapped a fully correct
    GitHubIntelligenceAgent JSON array in ```json fences, which made a
    good result look identical to an empty/error response)."""
    match = _CODE_FENCE_RE.match(text.strip())
    return match.group(1) if match else text


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stamp_retrieved_at(parsed: list) -> None:
    """Overwrites every evidence item's retrieved_at with the actual
    current time. The model fills this field in itself (it has to, per
    the schema) but has no way to know real wall-clock time, so it
    guesses — observed live as a hardcoded stale placeholder date on
    otherwise-correct output. retrieved_at is metadata we control, so
    trust our own clock instead of the model's guess."""
    now = datetime.now(timezone.utc)
    for item in parsed:
        if isinstance(item, ResearchEvidence):
            item.retrieved_at = now
        elif hasattr(item, "evidence"):
            for ev in item.evidence:
                ev.retrieved_at = now


def _record_failure(state: Any, agent_name: str, reason: str) -> str:
    failures = list(state.get(TOOL_FAILURES, []))
    failures.append({"agent": agent_name, "reason": reason[:300], "at": _now()})
    state[TOOL_FAILURES] = failures
    logger.warning("Could not parse %s result as evidence-shaped JSON: %s", agent_name, reason[:200])
    return reason


def record_sub_agent_result(agent_name: str, request_topic: str, raw_result: Any, state: Any) -> str | None:
    """Parses one sub-agent's tool result and folds it into shared state.
    Never raises — a malformed/error result becomes a tool_failures
    entry (degrade the run, don't crash it) and its failure reason is
    returned so the caller can rewrite what the orchestrator LLM sees
    (an empty/garbled tool result must not read as "no findings", which
    an LLM can rationalize into answering from its own recall instead —
    see root_agent._after_tool_callback)."""
    invoked = list(state.get(INVOKED_AGENTS, []))
    invoked.append(agent_name)
    state[INVOKED_AGENTS] = invoked

    topic = (request_topic or "").strip()[:160]
    if topic:
        topics = list(state.get(RESEARCH_TOPICS, []))
        if topic not in topics:
            topics.append(topic)
            state[RESEARCH_TOPICS] = topics

    text = raw_result if isinstance(raw_result, str) else json.dumps(raw_result)
    text = _strip_code_fences(text)

    if agent_name in _LIST_AGENTS:
        key, model = _LIST_AGENTS[agent_name]
        try:
            items = json.loads(text)
            if not isinstance(items, list):
                raise ValueError("expected a JSON array")
            parsed = [model.model_validate(item) for item in items]
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            return _record_failure(state, agent_name, str(exc))
        _stamp_retrieved_at(parsed)
        existing = state.get(key, [])
        state[key] = existing + [p.model_dump(mode="json") for p in parsed]
        return None

    if agent_name == "TechnologyEvaluationAgent":
        try:
            parsed_eval = TechnologyEvaluation.model_validate_json(text)
        except ValidationError as exc:
            return _record_failure(state, agent_name, str(exc))
        _stamp_retrieved_at([parsed_eval])
        existing = state.get(EVALUATIONS, [])
        state[EVALUATIONS] = existing + [parsed_eval.model_dump(mode="json")]
        return None

    if agent_name == "IntelligenceSynthesisAgent":
        state[FINAL_REPORT] = text
        return None

    return None


def get_research_state_snapshot(state: Any) -> dict:
    """Everything gathered so far this run, for a sub-agent call (e.g.
    TechnologyEvaluationAgent, IntelligenceSynthesisAgent) that needs the
    accumulated research instead of one sub-agent's single result."""
    return {
        RESEARCH_TOPICS: state.get(RESEARCH_TOPICS, []),
        CANDIDATE_TRENDS: state.get(CANDIDATE_TRENDS, []),
        GITHUB_PROJECTS: state.get(GITHUB_PROJECTS, []),
        EVIDENCE: state.get(EVIDENCE, []),
        EVALUATIONS: state.get(EVALUATIONS, []),
        TOOL_FAILURES: state.get(TOOL_FAILURES, []),
        INVOKED_AGENTS: state.get(INVOKED_AGENTS, []),
    }
