---
name: ai_intel
description: Runs this project's AI Engineering Intelligence agent (the `python -m app` CLI) with a research query and returns the report inline, so the user doesn't have to open a terminal and run the command themselves. Use whenever the user invokes /ai_intel, or asks to run/query "the intelligence agent" / "ai engineering intelligence" against a question.
---

Run the multi-agent research CLI for this project and hand back its report.

## What this does

This project's root agent (`app/agents/root_agent.py`) is normally invoked as:

```
python -m app "<query>" [--topic TOPIC] [--days N]
```

This skill runs that command for the user with whatever query they gave the
skill, and returns the resulting report directly in the conversation —
they should never need to type the raw CLI command themselves.

## Steps

1. **Parse the query from `args`.** Treat the whole `args` string as the
   research query, EXCEPT: if it ends with `--topic <value>` and/or
   `--days <n>`, split those off and pass them as separate CLI flags
   (matching `app/__main__.py`'s `argparse` options) rather than leaving them
   inside the quoted query string.

   If `args` is empty, ask the user what they want researched instead of
   guessing — this agent makes real Gemini + GitHub/Fetch MCP calls per run,
   so don't invoke it speculatively.

2. **Run it with the project's venv Python**, from the project root
   (`/Users/vaishnaviaswale/Desktop/Projects/Architect/Projects/ai-engineering-intelligence`),
   using Bash:

   ```
   .venv/bin/python -m app "<query>" [--topic "<topic>"] [--days <n>]
   ```

   This is a live multi-agent run (Gemini + optionally GitHub/Fetch MCP), so
   it can take anywhere from ~20s to a few minutes depending on how many
   sub-agents the root agent decides to call — use a Bash timeout of at
   least 300000ms (5 min) and let the user know it's running rather than
   going silent.

3. **If it exits non-zero because `GOOGLE_API_KEY` isn't set** (the CLI
   prints a clear `ERROR: GOOGLE_API_KEY (or GEMINI_API_KEY) is not set`
   message and exits 1 — see `app/__main__.py`), relay that message plainly
   and point at `.env.example` / `.env` rather than retrying or working
   around it.

4. **Return the report to the user directly** — the command's stdout *is*
   the final Markdown answer from `IntelligenceSynthesisAgent` (or a direct
   answer for a narrower query); paste it back verbatim rather than
   summarizing or shortening it, per this agent's own instruction not to
   re-summarize its output.

5. **Surface tool failures if present.** The CLI prints a line like
   `[N tool failure(s) during this run — see saved research state for
   details]` to stderr when a sub-agent's result couldn't be parsed. If that
   line appears, mention it briefly after the report so the user knows the
   answer may be based on partial evidence.

6. **Mention where it saved artifacts**, briefly, one line: this run's raw
   research state and report are written under `research/raw/` and
   `research/reports/` (see `app/__main__.py::_save_research_artifacts`) —
   no need to open them unless the user asks, just note they exist.

## Notes

- Don't add your own retries, caching, or argument validation beyond what's
  above — this is a thin wrapper around the existing CLI, not a
  reimplementation of it.
- Don't run `tests/run_eval.py` from this skill — that's a separate,
  deliberately-not-automatic eval harness (see its own docstring), not part
  of a normal research query.
