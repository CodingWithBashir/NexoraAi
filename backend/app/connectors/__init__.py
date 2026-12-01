"""Connectors expose the user's apps (Google, GitHub, Slack, custom MCP servers) as agent tools.

Credentials live in ``store.integrations`` (server-side only). A connector's tools are offered to the
model only while it is connected; permissions are managed per connector in the Tools directory.
"""

from __future__ import annotations

from ..store import store
from ..tools.base import Tool
from . import github, google, mcp, slack


def ensure_directory() -> None:
    for entry in google.DIRECTORY + github.DIRECTORY + slack.DIRECTORY:
        store.ensure_tool_info(**entry)
    for srv in mcp.servers():
        store.ensure_tool_info(**mcp.directory_entry(srv))
    cal = store.tool("t7")
    if cal and google.connected() and "calendar" in google.enabled_services() and not cal.enabled and not store.integrations.get("calendarTouched"):
        cal.enabled = True  # the seed ships Calendar disabled; connecting Google turns it on once
        store.integrations["calendarTouched"] = True


def connector_tools() -> list[Tool]:
    return google.tools() + github.tools() + slack.tools() + mcp.tools()


def overview() -> dict:
    return {
        "google": google.public(),
        "github": github.public(),
        "slack": slack.public(),
        "mcp": [mcp.public(s) for s in mcp.servers()],
        "mcpStdio": mcp.stdio_allowed(),
    }
