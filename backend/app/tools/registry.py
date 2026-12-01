"""The tool set offered to the model for a run: built-ins, deliverables, sub-agents and connected apps."""

from __future__ import annotations

from typing import Any

from .base import Tool, ToolContext, ToolError, ToolResult
from .builtin import TOOLS as BUILTIN
from .studio import STUDIO_TOOLS


async def _spawn_subagents(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    if ctx.spawn is None:
        raise ToolError("Sub-agents cannot start further sub-agents. Do the work directly.")
    tasks = args.get("tasks") or []
    if not isinstance(tasks, list) or not tasks:
        raise ToolError("Provide tasks: [{title, prompt}] — one per independent sub-question")
    return await ctx.spawn(tasks)


SPAWN = Tool(
    "spawn_subagents",
    "t15",
    "agents",
    "Running sub-agents",
    "Wide research: split the work into independent sub-tasks that run IN PARALLEL as separate sub-agents "
    "(each has its own tools and workspace), then receive all their findings merged. Use for comparing many "
    "items, researching many entities, or covering several facets at once. Each prompt must be self-contained.",
    {
        "type": "object",
        "properties": {
            "tasks": {
                "type": "array",
                "items": {"type": "object", "properties": {"title": {"type": "string"}, "prompt": {"type": "string"}}, "required": ["prompt"]},
                "description": "2–8 independent assignments",
            }
        },
        "required": ["tasks"],
    },
    _spawn_subagents,
    summarize=lambda a: f"{len(a.get('tasks') or [])} sub-agents",
)


def available_tools(subagent: bool = False) -> list[Tool]:
    from ..connectors import connector_tools  # noqa: PLC0415 — connectors import the store

    tools = [*BUILTIN, *STUDIO_TOOLS]
    if not subagent:
        tools.append(SPAWN)
    seen = {t.name for t in tools}
    for t in connector_tools():
        if t.name not in seen:
            tools.append(t)
            seen.add(t.name)
    return tools
