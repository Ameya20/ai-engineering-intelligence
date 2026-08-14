"""CLI entrypoint.

Usage:
    python -m app "What's trending in AI engineering right now?"
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from google.adk.runners import InMemoryRunner
from google.genai import types

from app.agents.root_agent import root_agent
from app.config.settings import settings
from app.services.observability import configure_observability
from app.services.research_state import get_research_state_snapshot

logger = logging.getLogger("ai_engineering_intelligence")

RESEARCH_DIR = Path(__file__).resolve().parent.parent / "research"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m app")
    parser.add_argument("query", help="Research question for the intelligence agent")
    parser.add_argument("--topic", default=None, help="Optional topic filter")
    parser.add_argument("--days", type=int, default=None, help="Optional recency window in days")
    return parser.parse_args(argv)


def _slug(query: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")[:60] or "query"


async def run(query: str) -> tuple[str, dict]:
    runner = InMemoryRunner(agent=root_agent, app_name=settings.app_name)
    user_id = "cli-user"
    session_id = str(uuid.uuid4())
    await runner.session_service.create_session(
        app_name=settings.app_name,
        user_id=user_id,
        session_id=session_id,
        state={"current_query": query},
    )

    message = types.Content(role="user", parts=[types.Part.from_text(text=query)])

    final_text_parts: list[str] = []
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=message
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_text_parts.extend(p.text for p in event.content.parts if p.text)

    session = await runner.session_service.get_session(
        app_name=settings.app_name, user_id=user_id, session_id=session_id
    )
    research_state = get_research_state_snapshot(session.state) if session else {}

    return "\n".join(final_text_parts).strip(), research_state


def _save_research_artifacts(query: str, answer: str, research_state: dict) -> None:
    """Persist this run's research state and final answer under
    research/{raw,reports}/, per the project layout in spec section 15 —
    keeps a durable, inspectable trail of what was actually gathered,
    separate from whatever text happened to reach the terminal."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    slug = _slug(query)

    raw_path = RESEARCH_DIR / "raw" / f"{timestamp}_{slug}.json"
    raw_path.write_text(
        json.dumps({"query": query, "retrieved_at": timestamp, **research_state}, indent=2),
        encoding="utf-8",
    )

    report_path = RESEARCH_DIR / "reports" / f"{timestamp}_{slug}.md"
    report_path.write_text(answer, encoding="utf-8")

    logger.info("Saved research state to %s and report to %s", raw_path, report_path)


def _missing_api_key_message() -> str | None:
    """Which env var is required depends on ADK_MODEL's provider prefix
    (e.g. "groq/..." needs GROQ_API_KEY, not a Gemini key)."""
    if settings.model_name.startswith("groq/"):
        if not settings.groq_api_key:
            return "ERROR: GROQ_API_KEY is not set. Copy .env.example to .env and fill it in."
        return None
    if settings.model_name.startswith("cerebras/"):
        if not settings.cerebras_api_key:
            return "ERROR: CEREBRAS_API_KEY is not set. Copy .env.example to .env and fill it in."
        return None
    if not settings.google_api_key:
        return (
            "ERROR: GOOGLE_API_KEY (or GEMINI_API_KEY) is not set. "
            "Copy .env.example to .env and fill it in."
        )
    return None


def main(argv: list[str] | None = None) -> None:
    configure_observability()

    missing_key_message = _missing_api_key_message()
    if missing_key_message:
        print(missing_key_message, file=sys.stderr)
        sys.exit(1)

    args = parse_args(argv if argv is not None else sys.argv[1:])
    query = args.query
    if args.topic:
        query = f"[topic={args.topic}] {query}"
    if args.days:
        query = f"[days={args.days}] {query}"

    answer, research_state = asyncio.run(run(query))
    print(answer)

    if research_state.get("tool_failures"):
        print(
            f"\n[{len(research_state['tool_failures'])} tool failure(s) during this run "
            "— see saved research state for details]",
            file=sys.stderr,
        )

    _save_research_artifacts(query, answer, research_state)


if __name__ == "__main__":
    main()
