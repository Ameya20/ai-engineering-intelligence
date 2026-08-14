"""Scores one run of the agent against an EvalCase (tests/eval_cases.py).

Only scores what can honestly be checked by code: which sub-agents ran,
whether tool calls failed, whether evidence carries source URLs,
whether an expected report has its expected sections. Everything the
spec asks for that genuinely requires reading the output (factuality,
hallucination beyond structural consistency, recency judgment, ranking
quality) is reported as NOT_AUTOMATED rather than faked — see spec
section 18's own instruction not to pretend scores are objective facts
applied one level up, to the evaluator itself.
"""
from __future__ import annotations

from dataclasses import dataclass, field

NOT_AUTOMATED = (
    "factuality",
    "hallucination_rate (beyond structural consistency)",
    "recency",
    "ranking_quality",
)


@dataclass
class EvalResult:
    query: str
    invoked_agents: list[str]
    expected_sub_agents: frozenset[str]
    delegation_score: float
    missing_expected_agents: list[str]
    tool_failure_count: int
    source_coverage: float | None
    completeness_ok: bool | None
    missing_sections: list[str]
    notes: list[str] = field(default_factory=list)


def _source_coverage(research_state: dict) -> float | None:
    """Fraction of evidence items (both standalone and embedded in
    GitHub repo assessments) that carry a source_url."""
    checks = []
    for repo in research_state.get("github_projects", []):
        for ev in repo.get("evidence", []):
            checks.append(bool(ev.get("source_url")))
    for ev in research_state.get("evidence", []):
        checks.append(bool(ev.get("source_url")))
    if not checks:
        return None
    return round(sum(checks) / len(checks), 2)


def evaluate_run(case, research_state: dict, final_answer: str) -> EvalResult:
    invoked = research_state.get("invoked_agents", [])
    invoked_set = set(invoked)
    missing = sorted(case.expected_sub_agents - invoked_set)
    delegation_score = (
        round(len(case.expected_sub_agents & invoked_set) / len(case.expected_sub_agents), 2)
        if case.expected_sub_agents
        else 1.0
    )

    completeness_ok: bool | None = None
    missing_sections: list[str] = []
    if case.expect_synthesis:
        missing_sections = [s for s in case.expected_report_sections if s not in final_answer]
        completeness_ok = not missing_sections

    notes = [f"NOT_AUTOMATED: {dim} — requires human review of the actual answer text." for dim in NOT_AUTOMATED]
    if missing:
        notes.append(f"Under-delegation: expected {sorted(case.expected_sub_agents)} but never called {missing}.")
    if research_state.get("tool_failures"):
        notes.append(f"{len(research_state['tool_failures'])} tool failure(s) occurred — check they were reported, not papered over.")

    return EvalResult(
        query=case.query,
        invoked_agents=invoked,
        expected_sub_agents=case.expected_sub_agents,
        delegation_score=delegation_score,
        missing_expected_agents=missing,
        tool_failure_count=len(research_state.get("tool_failures", [])),
        source_coverage=_source_coverage(research_state),
        completeness_ok=completeness_ok,
        missing_sections=missing_sections,
        notes=notes,
    )


def format_eval_report(results: list[EvalResult]) -> str:
    lines = ["# Evaluation Report", ""]
    for r in results:
        lines.append(f"## {r.query}")
        lines.append(f"- Invoked agents: {r.invoked_agents}")
        lines.append(f"- Delegation score: {r.delegation_score} (expected {sorted(r.expected_sub_agents)})")
        if r.missing_expected_agents:
            lines.append(f"- ⚠️ Missing expected agents: {r.missing_expected_agents}")
        lines.append(f"- Tool failures: {r.tool_failure_count}")
        lines.append(f"- Source coverage: {r.source_coverage}")
        if r.completeness_ok is not None:
            status = "✅" if r.completeness_ok else "⚠️"
            lines.append(f"- Report completeness: {status} (missing sections: {r.missing_sections})")
        for note in r.notes:
            lines.append(f"  - {note}")
        lines.append("")
    return "\n".join(lines)
