"""Tool contract shared by every agent capability."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


class ToolError(Exception):
    """Raised by a tool for an expected, user-facing failure (bad path, timeout…)."""


@dataclass
class ToolContext:
    task_id: str
    workdir: Path  # per-task sandbox directory; tools may not escape it
    owner: str | None = None  # user the task belongs to (None in single-user mode)
    # Runtime hook for spawn_subagents: (specs, step) -> merged findings. None inside sub-agents.
    spawn: Callable[[list[dict[str, Any]]], Awaitable[str]] | None = None


@dataclass
class ToolResult:
    output: str
    detail: str | None = None  # short mono text shown on the timeline chip
    artifacts: list[str] = field(default_factory=list)  # workspace-relative paths created/changed
    ok: bool = True
    preview: str | None = None  # UI-only content for the Computer panel (e.g. the file just written)
    image: str | None = None  # workspace-relative screenshot shown in the Browser tab
    url: str | None = None  # current page URL (browser tools)
    sources: list[dict[str, Any]] = field(default_factory=list)  # web sources read (title, url, snippet) → citations


@dataclass
class Tool:
    name: str  # function name exposed to the model
    directory_id: str | None  # ToolInfo.id in the Tools directory (permissions live there)
    kind: str  # ToolKind for the UI
    label: str  # present-tense verb shown in the timeline ("Running", "Creating file")
    description: str
    parameters: dict[str, Any]
    run: Callable[[dict[str, Any], ToolContext], Awaitable[ToolResult]]
    always_ask: bool = False  # e.g. external communication — approval regardless of directory setting
    risk: str = "low"
    summarize: Callable[[dict[str, Any]], str] | None = None  # args -> chip detail
    # Extra per-call policy, e.g. site permissions for the browser: returns "ask", "blocked" or None.
    policy: Callable[[dict[str, Any]], str | None] | None = None

    def schema(self) -> dict[str, Any]:
        params = {**self.parameters}
        props = {**params.get("properties", {}), "step": {"type": "integer", "description": "1-based index of the plan step this action belongs to."}}
        params["properties"] = props
        return {"type": "function", "function": {"name": self.name, "description": self.description, "parameters": params}}

    def detail_for(self, args: dict[str, Any]) -> str:
        if self.summarize:
            try:
                return self.summarize(args)
            except Exception:  # noqa: BLE001 — summary is cosmetic
                pass
        return ""


def safe_path(workdir: Path, rel: str) -> Path:
    """Resolve ``rel`` inside ``workdir`` or raise — blocks ``..`` and absolute escapes."""
    if not rel or rel.strip() in {".", "/"}:
        return workdir.resolve()
    p = (workdir / rel.lstrip("/")).resolve()
    root = workdir.resolve()
    if p != root and root not in p.parents:
        raise ToolError(f"Path '{rel}' is outside the task workspace")
    return p


def human_size(n: float) -> str:
    if n < 1024:
        return f"{int(n)} B"
    for unit in ("KB", "MB", "GB"):
        n /= 1024
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if n < 10 else f"{n:.0f} {unit}"
    return f"{n:.0f} GB"


def assert_public_url(url: str) -> None:
    """SSRF guard: only http(s) to publicly routable hosts."""
    u = urlparse(url)
    if u.scheme not in {"http", "https"} or not u.hostname:
        raise ToolError("Only http(s) URLs are allowed")
    try:
        infos = socket.getaddrinfo(u.hostname, None)
    except socket.gaierror as e:
        raise ToolError(f"Cannot resolve host {u.hostname}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise ToolError(f"Refusing to access non-public address {ip}")


def clip(text: str, limit: int = 12_000) -> str:
    return text if len(text) <= limit else text[:limit] + f"\n… [truncated {len(text) - limit} chars]"
