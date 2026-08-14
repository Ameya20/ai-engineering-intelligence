"""Runs the 5 canonical eval cases (spec section 18) live against the
real agent and writes a scored report to research/evaluations/.

Not a pytest test (deliberately not named test_*.py) — it makes real
Gemini + GitHub MCP + Fetch MCP calls, is not deterministic, and a
single run can burn a meaningful chunk of a free-tier daily quota
(observed live: 2-10+ Gemini calls per case depending on how many
sub-agents get invoked). Run it deliberately, not as part of CI.

Usage:
    python -m tests.run_eval               # all 5 cases
    python -m tests.run_eval --limit 1      # just the first case, as a smoke test
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.__main__ import run as run_query  # noqa: E402
from app.services.evaluation import evaluate_run, format_eval_report  # noqa: E402
from tests.eval_cases import EVAL_CASES  # noqa: E402

EVALUATIONS_DIR = Path(__file__).resolve().parent.parent / "research" / "evaluations"


async def main(limit: int | None) -> None:
    cases = EVAL_CASES[:limit] if limit else EVAL_CASES
    results = []
    for case in cases:
        print(f"Running: {case.query!r} ...")
        answer, research_state = await run_query(case.query)
        result = evaluate_run(case, research_state, answer)
        results.append(result)
        print(f"  delegation={result.delegation_score} tool_failures={result.tool_failure_count}")

    report = format_eval_report(results)
    EVALUATIONS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EVALUATIONS_DIR / f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_eval.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"\nSaved report to {out_path}")
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N cases")
    args = parser.parse_args()
    asyncio.run(main(args.limit))
