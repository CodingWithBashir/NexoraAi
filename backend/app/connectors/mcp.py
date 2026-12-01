"""Custom MCP (Model Context Protocol) servers as agent tools.

Two transports are supported:

* ``http``  — Streamable HTTP: JSON-RPC over POST; replies are JSON or an SSE stream. The
  ``Mcp-Session-Id`` header returned by ``initialize`` is echoed on later requests.
* ``stdio`` — a local command speaking newline-delimited JSON-RPC on stdin/stdout.

Each call opens a short session (initialize → request → close). That keeps servers stateless from
Nexora's side and avoids leaking processes; tool lists are cached on the server record.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any

from ..config import settings
from ..store import store
from ..tools.base import Tool, ToolContext, ToolError, ToolResult, clip
from . import mcp_oauth
from .http import client

PROTOCOL = "2025-06-18"
CLIENT_INFO = {"name": "nexora", "version": "1.0"}


def servers() -> list[dict[str, Any]]:
    return store.integrations.setdefault("mcp", [])


def server(sid: str) -> dict[str, Any] | None:
    return next((s for s in servers() if s["id"] == sid), None)


def stdio_allowed() -> bool:
    """Spawning local commands is a host-level capability: opt in with NEXORA_MCP_STDIO=1."""
    default = "1" if not settings.auth or settings.auth == "none" else "0"
    return (os.environ.get("NEXORA_MCP_STDIO") or default).strip().lower() in ("1", "true", "yes", "on")


class _Session:
    def __init__(self, srv: dict[str, Any]) -> None:
        self.srv = srv
        self.seq = 0
        self.session_id: str | None = None
        self.proc: asyncio.subprocess.Process | None = None
        self.http = None
        self.bearer: str | None = None
        self.retried = False

    async def __aenter__(self) -> _Session:
        if self.srv.get("transport") == "stdio":
            if not stdio_allowed():
                raise ToolError("stdio MCP servers are disabled on this server (set NEXORA_MCP_STDIO=1)")
            cmd = str(self.srv.get("command") or "").strip()
            if not cmd:
                raise ToolError("MCP server has no command")
            env = {**os.environ, **{str(k): str(v) for k, v in (self.srv.get("env") or {}).items()}}
            self.proc = await asyncio.create_subprocess_exec(
                cmd,
                *[str(a) for a in self.srv.get("args") or []],
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                env=env,
            )
        else:
            if not str(self.srv.get("url") or "").startswith(("http://", "https://")):
                raise ToolError("MCP server URL must start with http(s)://")
            self.bearer = await _bearer(self.srv)
            self.http = client()
        init = await self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": CLIENT_INFO})
        self.info = init
        await self.notify("notifications/initialized")
        return self

    async def __aexit__(self, *exc: Any) -> None:
        if self.http is not None:
            if self.session_id:
                try:
                    await self.http.delete(self.srv["url"], headers=self._headers())
                except Exception:  # noqa: BLE001, S110
                    pass
            await self.http.aclose()
        if self.proc is not None:
            try:
                self.proc.stdin.close()  # type: ignore[union-attr]
                await asyncio.wait_for(self.proc.wait(), 2)
            except Exception:  # noqa: BLE001
                self.proc.kill()

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": PROTOCOL}
        h.update({str(k): str(v) for k, v in (self.srv.get("headers") or {}).items()})
        if self.bearer and not any(k.lower() == "authorization" for k in h):
            h["Authorization"] = f"Bearer {self.bearer}"
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        return h

    async def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        msg = {"jsonrpc": "2.0", "method": method, **({"params": params} if params else {})}
        if self.proc is not None:
            self.proc.stdin.write((json.dumps(msg) + "\n").encode())  # type: ignore[union-attr]
            await self.proc.stdin.drain()  # type: ignore[union-attr]
        else:
            await self.http.post(self.srv["url"], json=msg, headers=self._headers())  # type: ignore[union-attr]

    async def request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.seq += 1
        rid = self.seq
        msg = {"jsonrpc": "2.0", "id": rid, "method": method, "params": params}
        timeout = max(settings.http_timeout, 30)
        if self.proc is not None:
            self.proc.stdin.write((json.dumps(msg) + "\n").encode())  # type: ignore[union-attr]
            await self.proc.stdin.drain()  # type: ignore[union-attr]
            while True:
                line = await asyncio.wait_for(self.proc.stdout.readline(), timeout)  # type: ignore[union-attr]
                if not line:
                    raise ToolError("MCP server exited")
                try:
                    reply = json.loads(line)
                except json.JSONDecodeError:
                    continue  # servers sometimes log to stdout
                if reply.get("id") == rid:
                    return _result(reply)
        r = await self.http.post(self.srv["url"], json=msg, headers=self._headers())  # type: ignore[union-attr]
        if r.status_code == 401 and self.srv.get("auth") == "oauth" and not self.retried:
            self.retried = True  # access token rejected: refresh once and retry
            self.bearer = await mcp_oauth.bearer(self.srv, force_refresh=True)
            r = await self.http.post(self.srv["url"], json=msg, headers=self._headers())  # type: ignore[union-attr]
        if r.status_code == 401:
            if self.srv.get("auth") == "oauth":
                self.srv.setdefault("oauth", {})["needs_auth"] = True
            raise ToolError(f"{self.srv.get('name', 'MCP server')} needs you to sign in (401). Connect it in Settings → Connectors.")
        if r.headers.get("mcp-session-id"):
            self.session_id = r.headers["mcp-session-id"]
        if r.status_code >= 400:
            raise ToolError(f"MCP server error {r.status_code}: {clip(r.text, 300)}")
        if "text/event-stream" in r.headers.get("content-type", ""):
            for block in r.text.split("\n\n"):
                data = "\n".join(ln[5:].strip() for ln in block.splitlines() if ln.startswith("data:"))
                if not data:
                    continue
                try:
                    reply = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if reply.get("id") == rid:
                    return _result(reply)
            raise ToolError("MCP server sent no reply")
        return _result(r.json())


async def _bearer(srv: dict[str, Any]) -> str | None:
    mode = srv.get("auth")
    if mode == "oauth":
        return await mcp_oauth.bearer(srv)
    if mode == "google":
        from . import google  # noqa: PLC0415

        return await google.token()
    return None


def _result(reply: dict[str, Any]) -> dict[str, Any]:
    if "error" in reply:
        e = reply["error"]
        raise ToolError(f"MCP error {e.get('code')}: {e.get('message')}")
    return reply.get("result") or {}


async def refresh_tools(srv: dict[str, Any]) -> list[dict[str, Any]]:
    async with _Session(srv) as s:
        tools: list[dict[str, Any]] = []
        cursor = None
        for _ in range(10):
            res = await s.request("tools/list", {"cursor": cursor} if cursor else {})
            tools += res.get("tools") or []
            cursor = res.get("nextCursor")
            if not cursor:
                break
        srv["serverName"] = (s.info.get("serverInfo") or {}).get("name")
    srv["tools"] = [
        {"name": t["name"], "description": t.get("description", ""), "inputSchema": t.get("inputSchema") or {"type": "object", "properties": {}}} for t in tools
    ]
    srv.pop("error", None)
    store.save()
    return srv["tools"]


async def call_tool(srv: dict[str, Any], name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    async with _Session(srv) as s:
        return await s.request("tools/call", {"name": name, "arguments": arguments})


def _slug(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]+", "_", s).strip("_").lower() or "server"


def _make_tool(srv: dict[str, Any], spec: dict[str, Any]) -> Tool:
    fname = f"mcp_{_slug(srv['name'])[:20]}_{_slug(spec['name'])}"[:64]

    async def run(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
        res = await call_tool(srv, spec["name"], args)
        parts = []
        for c in res.get("content") or []:
            if c.get("type") == "text":
                parts.append(c.get("text", ""))
            elif c.get("type") == "resource":
                parts.append(str((c.get("resource") or {}).get("text") or (c.get("resource") or {}).get("uri", "")))
            else:
                parts.append(f"[{c.get('type')} content]")
        if res.get("structuredContent") and not parts:
            parts.append(json.dumps(res["structuredContent"], ensure_ascii=False))
        text = "\n".join(parts) or "(no content)"
        return ToolResult(output=clip(text), detail=f"{srv['name']} · {spec['name']}", ok=not res.get("isError"))

    schema = spec.get("inputSchema") or {"type": "object", "properties": {}}
    if schema.get("type") != "object":
        schema = {"type": "object", "properties": {}}
    return Tool(
        fname,
        f"mcp-{srv['id']}",
        "app",
        f"Using {srv['name']}",
        (spec.get("description") or spec["name"])[:900],
        schema,
        run,
        risk="medium",
        summarize=lambda a: f"{srv['name']} · {spec['name']}",
    )


def tools() -> list[Tool]:
    return [_make_tool(s, t) for s in servers() if s.get("enabled", True) for t in s.get("tools") or []]


TOOL_CATEGORY = {"Developer": "Code", "Design": "Media", "Productivity": "Communication", "Sales": "Communication"}


def directory_entry(srv: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": f"mcp-{srv['id']}",
        "name": srv["name"] if srv.get("preset") else f"MCP · {srv['name']}",
        "description": srv.get("description") or f"Custom MCP server ({srv.get('transport', 'http')}).",
        "category": TOOL_CATEGORY.get(srv.get("category") or "", "Data"),
        "permission": "ask" if srv.get("requireApproval", True) else "auto",
        "icon": "Plug",
    }


def public(srv: dict[str, Any]) -> dict[str, Any]:
    secret_headers = {k: "••••" for k in (srv.get("headers") or {})}
    secret_env = {k: "••••" for k in (srv.get("env") or {})}
    out = {k: v for k, v in srv.items() if k not in ("headers", "env", "oauth")}
    return {**out, "headers": secret_headers, "env": secret_env, "oauth": mcp_oauth.status(srv)}
