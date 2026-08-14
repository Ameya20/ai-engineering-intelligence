"""MCP toolset factories. Kept modular and isolated here so agents don't
construct connection details themselves and so additional MCP servers
can be added later without touching agent code.

Every factory returns None (not an exception) when its required config
is missing, so agents can fall back to "no live evidence" behavior
instead of the whole run crashing — see spec section 13 (failure
handling): an unavailable MCP server should degrade the run, not
terminate it.
"""
from __future__ import annotations

import logging
import sys

from google.adk.tools import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams, StreamableHTTPConnectionParams
from mcp import StdioServerParameters

from app.config.settings import settings

logger = logging.getLogger("ai_engineering_intelligence.mcp")

GITHUB_MCP_URL = "https://api.githubcopilot.com/mcp/"

# Read-only, scoped to the toolsets our agents actually need. Deliberately
# excludes write-capable toolsets (e.g. actions, code_security triage) —
# this system only ever reads GitHub, never mutates it.
GITHUB_TOOLSETS = "repos,issues,pull_requests"


def build_github_mcp_toolset() -> McpToolset | None:
    if not settings.github_token:
        logger.warning("GITHUB_TOKEN not set — GitHubIntelligenceAgent will run without live GitHub evidence.")
        return None

    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=GITHUB_MCP_URL,
            headers={
                "Authorization": f"Bearer {settings.github_token}",
                "X-MCP-Readonly": "true",
                "X-MCP-Toolsets": GITHUB_TOOLSETS,
            },
        ),
    )


def build_fetch_mcp_toolset() -> McpToolset | None:
    """Local stdio Fetch MCP server (`mcp-server-fetch`), used by
    DocumentationResearchAgent.

    Run as `<this venv's python> -m mcp_server_fetch` rather than via
    `uvx mcp-server-fetch`: uvx resolves its own isolated `mcp` dependency
    (latest, 2.x) on first launch, which is incompatible with
    mcp-server-fetch's `mcp.shared.exceptions.McpError` import, and its
    install-progress output leaks onto stdout and confuses the JSON-RPC
    parser on cold start. Installing `mcp-server-fetch` into this venv
    keeps it on the same pinned `mcp<2` as everything else and skips the
    bootstrap entirely.
    """
    try:
        import mcp_server_fetch  # noqa: F401
    except ImportError:
        logger.warning(
            "mcp_server_fetch not installed — DocumentationResearchAgent will run without live Fetch MCP evidence."
        )
        return None

    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=["-m", "mcp_server_fetch"],
            ),
        ),
    )
