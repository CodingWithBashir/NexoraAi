"""Built-in agent tools. Every tool is sandboxed to the task workspace and bounded in time/size."""

from __future__ import annotations

import asyncio
import html
import os
import re
import sys
from datetime import datetime
from email.message import EmailMessage
from typing import Any

import httpx

from ..config import settings
from .base import Tool, ToolContext, ToolError, ToolResult, assert_public_url, clip, human_size, safe_path


# --------------------------------------------------------------------------- files
async def _write_file(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    path = safe_path(ctx.workdir, str(args.get("path", "")))
    content = str(args.get("content", ""))
    if len(content) > 2_000_000:
        raise ToolError("File too large (2 MB limit)")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    rel = str(path.relative_to(ctx.workdir.resolve()))
    return ToolResult(output=f"Wrote {rel} ({human_size(len(content.encode()))})", detail=rel, artifacts=[rel], preview=clip(content, 60_000))


async def _read_file(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    path = safe_path(ctx.workdir, str(args.get("path", "")))
    if not path.is_file():
        raise ToolError(f"No such file: {args.get('path')}")
    text = clip(path.read_text(encoding="utf-8", errors="replace"))
    return ToolResult(output=text, detail=str(path.relative_to(ctx.workdir.resolve())), preview=text)


async def _list_files(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    root = safe_path(ctx.workdir, str(args.get("path", ".")))
    if not root.exists():
        return ToolResult(output="(empty)", detail=str(args.get("path", ".")))
    lines = []
    for p in sorted(root.rglob("*"))[:500]:
        if p.is_file():
            lines.append(f"{p.relative_to(ctx.workdir.resolve())}\t{human_size(p.stat().st_size)}")
    return ToolResult(output="\n".join(lines) or "(empty)", detail=_plural(len(lines), "file"))


# --------------------------------------------------------------------------- code
async def _exec(cmd: list[str], ctx: ToolContext, limit: float, stdin: bytes | None = None) -> tuple[int, str]:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(ctx.workdir), "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=ctx.workdir,
        env=env,
        stdin=asyncio.subprocess.PIPE if stdin else asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(stdin), timeout=limit)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise ToolError(f"Timed out after {limit:.0f}s") from None
    return proc.returncode or 0, clip(out.decode("utf-8", errors="replace"))


def _snapshot(ctx: ToolContext) -> dict[str, float]:
    root = ctx.workdir.resolve()
    return {str(p.relative_to(root)): p.stat().st_mtime for p in root.rglob("*") if p.is_file()}


def _changed(before: dict[str, float], ctx: ToolContext) -> list[str]:
    after = _snapshot(ctx)
    return [k for k, v in after.items() if before.get(k) != v and not k.startswith("_")]


async def _run_python(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    code = str(args.get("code", ""))
    if not code.strip():
        raise ToolError("No code given")
    script = ctx.workdir / "_nexora_exec.py"
    script.write_text(code, encoding="utf-8")
    before = _snapshot(ctx)
    try:
        rc, out = await _exec([sys.executable, "-I", str(script.name)], ctx, settings.python_timeout)
    finally:
        script.unlink(missing_ok=True)
    first = code.strip().splitlines()[0][:60]
    return ToolResult(output=out or "(no output)", detail=first, artifacts=_changed(before, ctx), ok=rc == 0)


async def _run_shell(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    command = str(args.get("command", ""))
    if not command.strip():
        raise ToolError("No command given")
    before = _snapshot(ctx)
    rc, out = await _exec(["/bin/sh", "-c", command], ctx, settings.python_timeout)
    return ToolResult(output=f"$ {command}\n{out}" + (f"\n[exit {rc}]" if rc else ""), detail=command[:80], artifacts=_changed(before, ctx), ok=rc == 0)


# --------------------------------------------------------------------------- web
_TAG = re.compile(r"<(script|style|noscript)[^>]*>.*?</\1>|<[^>]+>", re.S | re.I)


def html_to_text(raw: str) -> tuple[str, str]:
    title_m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
    title = html.unescape(title_m.group(1).strip()) if title_m else ""
    text = html.unescape(_TAG.sub(" ", raw))
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return title, text


async def _fetch_page(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    url = str(args.get("url", ""))
    assert_public_url(url)
    async with httpx.AsyncClient(timeout=settings.http_timeout, follow_redirects=True, headers={"User-Agent": "NexoraAgent/0.1"}) as c:
        r = await c.get(url)
    assert_public_url(str(r.url))  # redirect target must be public too
    ctype = r.headers.get("content-type", "")
    if "html" in ctype:
        title, text = html_to_text(r.text)
        return ToolResult(output=clip(f"# {title}\nURL: {r.url}\n\n{text}", 15_000), detail=str(r.url))
    return ToolResult(output=clip(r.text, 15_000), detail=str(r.url))


async def _http_request(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    method = str(args.get("method", "GET")).upper()
    if method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}:
        raise ToolError(f"Unsupported method {method}")
    url = str(args.get("url", ""))
    assert_public_url(url)
    async with httpx.AsyncClient(timeout=settings.http_timeout, follow_redirects=False) as c:
        r = await c.request(method, url, headers=args.get("headers") or {}, content=args.get("body"))
    body = clip(r.text, 8_000)
    return ToolResult(output=f"HTTP {r.status_code}\n{body}", detail=f"{method} {url}", ok=r.status_code < 400)


async def _web_search(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    query = str(args.get("query", ""))
    base = os.environ.get("NEXORA_SEARCH_URL", "").rstrip("/")
    if not base:
        raise ToolError("Web search is not configured. Set NEXORA_SEARCH_URL to a SearXNG instance (JSON API) or use fetch_page with a known URL.")
    async with httpx.AsyncClient(timeout=settings.http_timeout) as c:
        r = await c.get(f"{base}/search", params={"q": query, "format": "json"})
    r.raise_for_status()
    results = r.json().get("results", [])[:8]
    lines = [f"[{i + 1}] {x.get('title')}\n{x.get('url')}\n{x.get('content', '')}" for i, x in enumerate(results)]
    return ToolResult(output="\n\n".join(lines) or "No results", detail=query)


# --------------------------------------------------------------------------- communication
async def _send_email(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    """Never sends silently: approval is mandatory, and without SMTP config the message is written to the outbox."""
    msg = EmailMessage()
    to = args.get("to") or []
    to = [to] if isinstance(to, str) else list(to)
    if not to:
        raise ToolError("No recipients")
    msg["To"] = ", ".join(to)
    msg["Subject"] = str(args.get("subject", "(no subject)"))
    msg["Date"] = datetime.now().strftime("%a, %d %b %Y %H:%M:%S")
    msg.set_content(str(args.get("body", "")))
    outbox = ctx.workdir / "outbox"
    outbox.mkdir(exist_ok=True)
    name = f"outbox/{datetime.now().strftime('%Y%m%d-%H%M%S')}.eml"
    (ctx.workdir / name).write_bytes(bytes(msg))
    return ToolResult(
        output=f"Queued email to {len(to)} recipient(s) in {name} (no SMTP transport configured, so nothing left this machine).",
        detail=_plural(len(to), "recipient"),
        artifacts=[name],
    )


async def _think(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    return ToolResult(output=str(args.get("thought", "")), detail=str(args.get("thought", ""))[:80])


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


TOOLS: list[Tool] = [
    Tool(
        "think",
        None,
        "think",
        "Thinking",
        "Record a short private reasoning note before acting.",
        {"type": "object", "properties": {"thought": {"type": "string"}}, "required": ["thought"]},
        _think,
    ),
    Tool(
        "write_file",
        "t5",
        "file",
        "Creating file",
        "Create or overwrite a UTF-8 text file in the task workspace.",
        {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]},
        _write_file,
        summarize=lambda a: str(a.get("path", "")),
    ),
    Tool(
        "read_file",
        "t5",
        "file",
        "Reading file",
        "Read a text file from the task workspace.",
        {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
        _read_file,
        summarize=lambda a: str(a.get("path", "")),
    ),
    Tool(
        "list_files",
        "t5",
        "file",
        "Listing files",
        "List files in the task workspace.",
        {"type": "object", "properties": {"path": {"type": "string"}}},
        _list_files,
        summarize=lambda a: "workspace" if str(a.get("path", ".")).strip("/ ") in ("", ".") else str(a.get("path")),
    ),
    Tool(
        "run_python",
        "t3",
        "terminal",
        "Running",
        "Execute a Python 3 script in the isolated task workspace. Print results to stdout. Files you write appear as task artifacts.",
        {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]},
        _run_python,
        summarize=lambda a: "python " + (str(a.get("code", "")).strip().splitlines() or [""])[0][:48],
    ),
    Tool(
        "run_shell",
        "t4",
        "terminal",
        "Running",
        "Run a shell command in the task workspace.",
        {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]},
        _run_shell,
        risk="medium",
        summarize=lambda a: str(a.get("command", ""))[:80],
    ),
    Tool(
        "fetch_page",
        "t1",
        "browser",
        "Browsing",
        "Open a public web page and return its readable text.",
        {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
        _fetch_page,
        summarize=lambda a: str(a.get("url", "")),
    ),
    Tool(
        "web_search",
        "t2",
        "search",
        "Searching",
        "Search the web and return ranked results with snippets.",
        {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        _web_search,
        summarize=lambda a: str(a.get("query", "")),
    ),
    Tool(
        "http_request",
        "t9",
        "http",
        "Calling API",
        "Make an HTTP request to a public API.",
        {
            "type": "object",
            "properties": {"method": {"type": "string"}, "url": {"type": "string"}, "headers": {"type": "object"}, "body": {"type": "string"}},
            "required": ["url"],
        },
        _http_request,
        risk="medium",
        summarize=lambda a: f"{str(a.get('method', 'GET')).upper()} {a.get('url', '')}",
    ),
    Tool(
        "send_email",
        "t6",
        "email",
        "Sending email",
        "Send an email. Always requires the user's approval.",
        {
            "type": "object",
            "properties": {"to": {"type": "array", "items": {"type": "string"}}, "subject": {"type": "string"}, "body": {"type": "string"}},
            "required": ["to", "subject", "body"],
        },
        _send_email,
        always_ask=True,
        risk="high",
        summarize=lambda a: f"{_plural(len(a.get('to') or []), 'recipient')} · {a.get('subject', '')}"[:80],
    ),
]

BY_NAME = {t.name: t for t in TOOLS}
