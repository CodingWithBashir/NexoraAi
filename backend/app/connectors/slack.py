"""Slack connector (bot token, xoxb-…): list channels, read history, post messages."""

from __future__ import annotations

from typing import Any

from ..store import store
from ..tools.base import Tool, ToolContext, ToolError, ToolResult
from .http import client

API = "https://slack.com/api"


def conf() -> dict[str, Any]:
    return store.integrations.setdefault("slack", {})


def connected() -> bool:
    return bool(conf().get("token"))


async def call(method: str, **params: Any) -> dict[str, Any]:
    tok = conf().get("token") or ""
    if not tok:
        raise ToolError("Slack is not connected — add a bot token in Settings → Connectors")
    async with client() as http:
        if method.endswith((".postMessage",)):
            r = await http.post(f"{API}/{method}", headers={"Authorization": f"Bearer {tok}"}, json=params)
        else:
            r = await http.get(f"{API}/{method}", headers={"Authorization": f"Bearer {tok}"}, params=params)
    data = r.json() if r.content else {}
    if not data.get("ok"):
        err = data.get("error") or f"HTTP {r.status_code}"
        hint = {
            "not_in_channel": " — invite the bot to the channel first (/invite @YourBot)",
            "invalid_auth": " — the token is invalid",
            "missing_scope": f" — add the {data.get('needed', '')} scope to the Slack app",
        }.get(err, "")
        raise ToolError(f"Slack error: {err}{hint}")
    return data


async def verify(token: str) -> dict[str, Any]:
    conf()["token"] = token.strip()
    try:
        me = await call("auth.test")
    except ToolError:
        conf().pop("token", None)
        raise
    conf().update({"team": me.get("team"), "bot": me.get("user")})
    store.save()
    return conf()


async def _channel_id(name: str) -> str:
    name = name.strip().lstrip("#")
    if name[:1] in "CGD" and name.isupper():
        return name
    data = await call("conversations.list", limit=1000, types="public_channel,private_channel", exclude_archived="true")
    for c in data.get("channels") or []:
        if c["name"] == name:
            return c["id"]
    raise ToolError(f"No channel named #{name} visible to the bot")


async def _list_channels(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    data = await call("conversations.list", limit=200, types="public_channel,private_channel", exclude_archived="true")
    ch = data.get("channels") or []
    return ToolResult(
        output="\n".join(f"- #{c['name']} ({c['id']}){' · member' if c.get('is_member') else ''} · {c.get('num_members', '?')} members" for c in ch)
        or "No channels.",
        detail=f"{len(ch)} channels",
    )


async def _read(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    cid = await _channel_id(str(args.get("channel") or ""))
    data = await call("conversations.history", channel=cid, limit=max(1, min(int(args.get("limit") or 20), 100)))
    msgs = list(reversed(data.get("messages") or []))
    return ToolResult(
        output="\n".join(f"[{m.get('ts')}] {m.get('user') or m.get('bot_id') or '?'}: {m.get('text', '')}" for m in msgs) or "No messages.",
        detail=f"#{args.get('channel', '')}",
    )


async def _post(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    cid = await _channel_id(str(args.get("channel") or ""))
    data = await call("chat.postMessage", channel=cid, text=str(args.get("text") or ""))
    return ToolResult(output=f"Posted to #{args.get('channel')} (ts {data.get('ts')}).", detail=f"#{args.get('channel', '')}")


S = {"type": "string"}
TOOLS = [
    Tool(
        "slack_list_channels",
        "c-slack",
        "app",
        "Listing Slack channels",
        "List Slack channels visible to the bot.",
        {"type": "object", "properties": {}},
        _list_channels,
    ),
    Tool(
        "slack_read_channel",
        "c-slack",
        "app",
        "Reading Slack",
        "Read recent messages of a Slack channel (name or id).",
        {"type": "object", "properties": {"channel": S, "limit": {"type": "integer"}}, "required": ["channel"]},
        _read,
        summarize=lambda a: f"#{str(a.get('channel', '')).lstrip('#')}",
    ),
    Tool(
        "slack_post",
        "c-slack",
        "app",
        "Posting to Slack",
        "Post a message to a Slack channel. Always requires approval.",
        {"type": "object", "properties": {"channel": S, "text": S}, "required": ["channel", "text"]},
        _post,
        always_ask=True,
        risk="high",
        summarize=lambda a: f"#{str(a.get('channel', '')).lstrip('#')}",
    ),
]
DIRECTORY = [
    {
        "id": "c-slack",
        "name": "Slack",
        "description": "Read channels and post messages through your Slack bot.",
        "category": "Communication",
        "permission": "ask",
        "icon": "MessageSquare",
    }
]


def tools() -> list[Tool]:
    return TOOLS if connected() else []


def public() -> dict[str, Any]:
    c = conf()
    return {"connected": connected(), "team": c.get("team"), "bot": c.get("bot"), "tools": [t.name for t in tools()]}
