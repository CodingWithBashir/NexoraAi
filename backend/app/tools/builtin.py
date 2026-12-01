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
def docker_wrap(cmd: list[str], workdir: str) -> list[str]:
    """Run ``cmd`` in a throwaway container: no network (by default), capped memory/CPU/PIDs, only the task folder mounted."""
    return [
        "docker", "run", "--rm", "-i",
        "--network", settings.docker_network,
        "--memory", "512m", "--cpus", "1", "--pids-limit", "256",
        "--read-only", "--tmpfs", "/tmp:rw,size=64m",
        "--security-opt", "no-new-privileges", "--cap-drop", "ALL",
        "--user", f"{os.getuid()}:{os.getgid()}" if hasattr(os, "getuid") else "1000:1000",
        "-e", "HOME=/workspace", "-e", "PYTHONIOENCODING=utf-8", "-e", "MPLBACKEND=Agg",
        "-v", f"{workdir}:/workspace:rw", "-w", "/workspace",
        settings.docker_image, *cmd,
    ]  # fmt: skip


async def _exec(cmd: list[str], ctx: ToolContext, limit: float, stdin: bytes | None = None) -> tuple[int, str]:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(ctx.workdir), "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}
    if settings.sandbox == "docker":
        cmd = docker_wrap(["python" if c == sys.executable else c for c in cmd], str(ctx.workdir.resolve()))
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
        src = {"title": title or str(r.url), "url": str(r.url), "snippet": " ".join(text.split())[:240]}
        return ToolResult(output=clip(f"# {title}\nURL: {r.url}\n\n{text}", 15_000), detail=str(r.url), sources=[src])
    return ToolResult(output=clip(r.text, 15_000), detail=str(r.url), sources=[{"title": str(r.url), "url": str(r.url), "snippet": r.text[:240]}])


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


def parse_ddg(raw: str, limit: int = 8) -> list[dict[str, str]]:
    """Results from DuckDuckGo's no-JS HTML page."""
    from urllib.parse import parse_qs, unquote, urlparse  # noqa: PLC0415

    out: list[dict[str, str]] = []
    blocks = re.split(r'<div[^>]+class="[^"]*\bresult\b', raw)[1:]
    for blk in blocks:
        m = re.search(r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        if not m:
            continue
        href = html.unescape(m.group(1))
        if "duckduckgo.com/l/" in href:
            q = parse_qs(urlparse(href if href.startswith("http") else "https:" + href).query)
            href = unquote(q.get("uddg", [href])[0])
        if "duckduckgo.com/y.js" in href or not href.startswith("http"):
            continue  # ads / internal links
        sn = re.search(r'class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|div|td)>', blk, re.S)
        clean = lambda t: html.unescape(re.sub(r"<[^>]+>", "", t)).strip()  # noqa: E731
        out.append({"title": clean(m.group(2)), "url": href, "snippet": clean(sn.group(1)) if sn else ""})
        if len(out) >= limit:
            break
    return out


async def _web_search(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    query = str(args.get("query", "")).strip()
    if not query:
        raise ToolError("Empty query")
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) NexoraAgent/0.2"}
    async with httpx.AsyncClient(timeout=settings.http_timeout, headers=headers, follow_redirects=True) as c:
        try:
            if settings.search_url:
                r = await c.get(f"{settings.search_url}/search", params={"q": query, "format": "json"})
                r.raise_for_status()
                results = [{"title": x.get("title", ""), "url": x.get("url", ""), "snippet": x.get("content", "")} for x in r.json().get("results", [])[:8]]
            else:
                r = await c.post("https://html.duckduckgo.com/html/", data={"q": query})
                r.raise_for_status()
                results = parse_ddg(r.text)
        except httpx.HTTPError as e:
            raise ToolError(
                f"Search failed ({type(e).__name__}). Set NEXORA_SEARCH_URL to a SearXNG instance, or use fetch_page/browser_open with a known URL."
            ) from e
    if not results:
        return ToolResult(output="No results", detail=query)
    lines = [f"[{i + 1}] {x['title']}\n{x['url']}\n{x['snippet']}" for i, x in enumerate(results)]
    return ToolResult(output="\n\n".join(lines), detail=query, sources=results)


# --------------------------------------------------------------------------- browser
async def _browser_result(snap: Any, ctx: ToolContext, detail: str) -> ToolResult:
    shots = ctx.workdir / "_browser"
    shots.mkdir(exist_ok=True)
    name = f"_browser/shot-{len(list(shots.glob('shot-*.jpg'))) + 1:03d}.jpg"
    (ctx.workdir / name).write_bytes(snap.png)
    src = [{"title": snap.title or snap.url, "url": snap.url, "snippet": " ".join(snap.text.split())[:240]}] if snap.url.startswith("http") else []
    return ToolResult(output=snap.describe(), detail=detail, image=name, url=snap.url, sources=src)


async def _browser_call(ctx: ToolContext, action: str, **kw: Any) -> Any:
    from ..browser import BrowserError, BrowserUnavailable, get_browser  # noqa: PLC0415

    b = get_browser()
    try:
        return await getattr(b, action)(ctx.task_id, **kw)
    except BrowserUnavailable as e:
        raise ToolError(f"Interactive browser unavailable: {e}. Use fetch_page instead.") from e
    except BrowserError as e:
        raise ToolError(str(e)) from e


async def _browser_open(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    url = str(args.get("url", "")).strip()
    from ..browser import BrowserUnavailable, get_browser  # noqa: PLC0415

    if not get_browser().enabled:  # graceful fallback: plain fetch, no screenshot
        res = await _fetch_page({"url": url}, ctx)
        res.output = f"(Interactive browser unavailable: {get_browser().unavailable_reason}. Fetched the page as text instead.)\n\n{res.output}"
        return res
    try:
        snap = await _browser_call(ctx, "open", url=url)
    except ToolError as e:
        if isinstance(e.__cause__, BrowserUnavailable):
            res = await _fetch_page({"url": url}, ctx)
            res.output = f"(Interactive browser unavailable. Fetched the page as text instead.)\n\n{res.output}"
            return res
        raise
    return await _browser_result(snap, ctx, snap.url)


async def _browser_click(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    idx = args.get("element")
    snap = await _browser_call(ctx, "click", index=int(idx) if idx is not None else None)
    return await _browser_result(snap, ctx, f"element {idx}")


async def _browser_type(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    idx = args.get("element")
    text = str(args.get("text", ""))
    snap = await _browser_call(ctx, "type", text=text, index=int(idx) if idx is not None else None, submit=bool(args.get("submit")))
    return await _browser_result(snap, ctx, f"“{text[:40]}”")


async def _browser_scroll(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    direction = str(args.get("direction", "down"))
    snap = await _browser_call(ctx, "scroll", direction=direction)
    return await _browser_result(snap, ctx, direction)


def _site_policy(args: dict[str, Any]) -> str | None:
    from ..browser import site_access  # noqa: PLC0415

    url = str(args.get("url", ""))
    access = site_access(url if "://" in url else "https://" + url)
    return {"block": "blocked", "ask": "ask"}.get(access)


# --------------------------------------------------------------------------- documents & knowledge
async def _read_document(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    from ..documents import DocumentError, extract_text  # noqa: PLC0415

    path = safe_path(ctx.workdir, str(args.get("path", "")))
    if not path.is_file():
        raise ToolError(f"No such file: {args.get('path')}")
    try:
        text = await asyncio.to_thread(extract_text, path, 60_000)
    except DocumentError as e:
        raise ToolError(str(e)) from e
    rel = str(path.relative_to(ctx.workdir.resolve()))
    return ToolResult(output=clip(text, 30_000), detail=rel, preview=clip(text, 30_000))


async def _search_knowledge(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    from ..knowledge import allowed_sources, get_index  # noqa: PLC0415
    from ..store import store  # noqa: PLC0415

    query = str(args.get("query", ""))
    task = store.task(ctx.task_id)
    hits = get_index().search(query, k=int(args.get("k", 5) or 5), allowed=allowed_sources(task.owner if task else None))
    if not hits:
        return ToolResult(output="No matching passages in the knowledge base.", detail=query)
    out = "\n\n".join(f"[{i + 1}] {h.source} (chunk {h.chunk + 1}, score {h.score})\n{h.text}" for i, h in enumerate(hits))
    return ToolResult(output=out, detail=query)


# --------------------------------------------------------------------------- communication
async def _send_email(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    """Never sends silently: approval is mandatory. Sent through SMTP when configured (Settings → Notifications
    or NEXORA_SMTP_*); otherwise only written to the outbox. A copy always lands in ``outbox/``."""
    msg = EmailMessage()
    to = args.get("to") or []
    to = [to] if isinstance(to, str) else list(to)
    if not to:
        raise ToolError("No recipients")
    msg["To"] = ", ".join(to)
    msg["Subject"] = str(args.get("subject", "(no subject)"))
    msg["Date"] = datetime.now().strftime("%a, %d %b %Y %H:%M:%S")
    msg.set_content(str(args.get("body", "")))
    from .. import notify  # noqa: PLC0415 — avoid an import cycle

    sent = False
    if notify.smtp_configured():
        try:
            await asyncio.to_thread(notify._send_smtp, msg)
            sent = True
        except Exception as e:  # noqa: BLE001 — surface SMTP problems to the agent
            raise ToolError(f"SMTP send failed: {type(e).__name__}: {e}") from e
    outbox = ctx.workdir / "outbox"
    outbox.mkdir(exist_ok=True)
    name = f"outbox/{datetime.now().strftime('%Y%m%d-%H%M%S')}.eml"
    (ctx.workdir / name).write_bytes(bytes(msg))
    if sent:
        return ToolResult(output=f"Sent email to {', '.join(to)} (copy saved to {name}).", detail=_plural(len(to), "recipient"), artifacts=[name])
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
        policy=_site_policy,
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

TOOLS += [
    Tool(
        "browser_open",
        "t1",
        "browser",
        "Browsing",
        "Open a URL in a real browser. Returns the page text, a numbered list of clickable/typeable elements and a screenshot.",
        {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
        _browser_open,
        summarize=lambda a: str(a.get("url", ""))[:80],
        policy=_site_policy,
    ),
    Tool(
        "browser_click",
        "t1",
        "browser",
        "Clicking",
        "Click an element on the current page by its number from the last browser result.",
        {"type": "object", "properties": {"element": {"type": "integer"}}, "required": ["element"]},
        _browser_click,
        summarize=lambda a: f"element {a.get('element')}",
    ),
    Tool(
        "browser_type",
        "t1",
        "browser",
        "Typing",
        "Type text into an element (by number) on the current page; set submit=true to press Enter.",
        {"type": "object", "properties": {"element": {"type": "integer"}, "text": {"type": "string"}, "submit": {"type": "boolean"}}, "required": ["text"]},
        _browser_type,
        risk="medium",
        summarize=lambda a: f"“{str(a.get('text', ''))[:40]}”",
    ),
    Tool(
        "browser_scroll",
        "t1",
        "browser",
        "Scrolling",
        "Scroll the current page: down, up, top or bottom.",
        {"type": "object", "properties": {"direction": {"type": "string", "enum": ["down", "up", "top", "bottom"]}}},
        _browser_scroll,
        summarize=lambda a: str(a.get("direction", "down")),
    ),
    Tool(
        "read_document",
        "t11",
        "file",
        "Reading document",
        "Extract the text of a document in the workspace (PDF, Word .docx, Excel .xlsx, CSV, Markdown, HTML, text).",
        {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
        _read_document,
        summarize=lambda a: str(a.get("path", "")),
    ),
    Tool(
        "search_knowledge",
        None,
        "search",
        "Searching knowledge",
        "Search the user's knowledge base (their uploaded documents) and return the most relevant passages.",
        {"type": "object", "properties": {"query": {"type": "string"}, "k": {"type": "integer"}}, "required": ["query"]},
        _search_knowledge,
        summarize=lambda a: str(a.get("query", ""))[:80],
    ),
]

BY_NAME = {t.name: t for t in TOOLS}
