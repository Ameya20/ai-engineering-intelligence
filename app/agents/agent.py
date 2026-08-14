"""Discovery shim for `adk web`/`adk run`: the ADK CLI only recognizes a
directory as an agent if it contains a file literally named `agent.py`
(see google.adk.cli.utils.agent_loader.is_single_agent_directory) — it
does not inspect __init__.py. The real agent lives in root_agent.py;
this file just re-exports it under the name the CLI looks for.
"""
from app.agents.root_agent import root_agent

__all__ = ["root_agent"]
