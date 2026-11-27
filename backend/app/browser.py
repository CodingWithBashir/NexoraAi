"""Real headless browser (Playwright + Chromium) for the agent and the Browser workspace.

Each session (one per task, or one per manual Browser tab) gets its own browser context.
Every action returns a ``Snapshot``: URL, title, visible text, a numbered list of interactive
elements (so a model can say "click 4") and a JPEG screenshot.

Safety:
* every request (including sub-resources and redirects) is checked — only http(s) to public
  addresses, so the agent can't reach the server's private network;
* per-site rules from Settings → Browser permissions (``allow`` / ``ask`` / ``block``);
* idle sessions are closed after ``IDLE_SECONDS``.

Setup: ``pip install playwright && playwright install chromium`` — or point
``NEXORA_BROWSER_EXECUTABLE`` at an existing Chromium. ``NEXORA_BROWSER=off`` disables it.
"""

from __future__ import annotations

import asyncio
import fnmatch
import ipaddress
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from .config import settings

IDLE_SECONDS = 600
VIEWPORT = {"width": 1280, "height": 800}
LAUNCH_ARGS = ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--no-zygote", "--single-process"]

_ELEMENTS_JS = """() => {
  document.querySelectorAll('[data-nx-id]').forEach(e => e.removeAttribute('data-nx-id'));
  const sel = 'a[href],button,input:not([type=hidden]),textarea,select,summary,[role=button],[role=link],[role=tab],[role=menuitem],[contenteditable=true]';
  const out = []; let i = 0;
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none' || st.opacity === '0') continue;
    el.setAttribute('data-nx-id', String(i));
    const label = (el.innerText || el.value || el.getAttribute('aria-label') || el.getAttribute('placeholder') ||
      el.getAttribute('title') || el.getAttribute('name') || el.getAttribute('href') || '').trim().replace(/\\s+/g, ' ').slice(0, 80);
    out.push({ i, tag: el.tagName.toLowerCase(), type: el.getAttribute('type') || '', label,
      x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) });
    if (++i >= 80) break;
  }
  return out;
}"""


class BrowserError(Exception):
    pass


class BrowserUnavailable(BrowserError):
    pass


@dataclass
class Snapshot:
    url: str
    title: str
    text: str
    elements: list[dict[str, Any]]
    png: bytes

    def describe(self, text_limit: int = 5000) -> str:
        els = "\n".join(f"[{e['i']}] {e['tag']}{'(' + e['type'] + ')' if e['type'] else ''} {e['label']!r}" for e in self.elements) or "(none)"
        text = self.text[:text_limit] + ("…" if len(self.text) > text_limit else "")
        return f"URL: {self.url}\nTitle: {self.title}\n\nInteractive elements (use the number to click/type):\n{els}\n\nVisible text:\n{text}"


# ------------------------------------------------------------------------- policy
def site_access(url: str, rules: list[dict[str, Any]] | None = None) -> str:
    """``allow`` / ``ask`` / ``block`` for a URL according to Settings → Browser permissions."""
    if rules is None:
        from .store import store  # noqa: PLC0415 — avoid import cycle

        rules = store.preferences.get("sitePermissions") or []
    host = (urlparse(url).hostname or "").lower()
    for r in rules:
        pattern = str(r.get("domain", "")).lower().strip()
        if not pattern:
            continue
        if fnmatch.fnmatch(host, pattern) or host == pattern.lstrip("*.") or host.endswith("." + pattern.lstrip("*.")):
            return str(r.get("access", "allow"))
    return "allow"


_host_cache: dict[str, tuple[bool, float]] = {}


def is_public_url(url: str) -> bool:
    u = urlparse(url)
    if u.scheme in ("data", "blob", "about"):
        return True
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    cached = _host_cache.get(u.hostname)
    if cached and cached[1] > time.time():
        return cached[0]
    try:
        ok = all(_public_ip(info[4][0]) for info in socket.getaddrinfo(u.hostname, None))
    except socket.gaierror:
        ok = False
    _host_cache[u.hostname] = (ok, time.time() + 300)
    return ok


def _public_ip(addr: str) -> bool:
    ip = ipaddress.ip_address(addr)
    return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified)


# ------------------------------------------------------------------------- sessions
@dataclass
class _Session:
    context: Any
    page: Any
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_used: float = field(default_factory=time.time)


class BrowserManager:
    def __init__(self, guard: Callable[[str], bool] | None = None) -> None:
        self.guard = guard or is_public_url
        self._pw: Any = None
        self._browser: Any = None
        self._sessions: dict[str, _Session] = {}
        self._start_lock = asyncio.Lock()
        self.unavailable_reason: str | None = None if settings.browser != "off" else "disabled (NEXORA_BROWSER=off)"

    @property
    def enabled(self) -> bool:
        return self.unavailable_reason is None

    async def _ensure(self) -> Any:
        if self._browser is not None and self._browser.is_connected():
            return self._browser
        if self.unavailable_reason:
            raise BrowserUnavailable(self.unavailable_reason)
        async with self._start_lock:
            if self._browser is not None and self._browser.is_connected():
                return self._browser
            try:
                from playwright.async_api import async_playwright  # noqa: PLC0415 — optional dependency
            except ImportError:
                self.unavailable_reason = "Playwright is not installed (pip install playwright)"
                raise BrowserUnavailable(self.unavailable_reason) from None
            try:
                self._pw = await async_playwright().start()
                kwargs: dict[str, Any] = {"args": LAUNCH_ARGS, "headless": True}
                if settings.browser_executable:
                    kwargs["executable_path"] = settings.browser_executable
                self._browser = await self._pw.chromium.launch(**kwargs)
            except Exception as e:  # noqa: BLE001 — missing browser binary, missing system libs…
                self.unavailable_reason = f"Chromium could not start: {str(e).splitlines()[0][:200]}"
                raise BrowserUnavailable(self.unavailable_reason) from e
        return self._browser

    async def _session(self, sid: str) -> _Session:
        await self._reap()
        s = self._sessions.get(sid)
        if s and not s.page.is_closed():
            s.last_used = time.time()
            return s
        browser = await self._ensure()
        ctx = await browser.new_context(viewport=VIEWPORT, user_agent=None, accept_downloads=False, locale="en-US")

        async def route(r: Any) -> None:
            if self.guard(r.request.url):
                await r.continue_()
            else:
                await r.abort("blockedbyclient")

        await ctx.route("**/*", route)
        page = await ctx.new_page()
        s = _Session(ctx, page)
        self._sessions[sid] = s
        return s

    async def _reap(self) -> None:
        now = time.time()
        for sid in [k for k, s in self._sessions.items() if now - s.last_used > IDLE_SECONDS]:
            await self.close(sid)

    async def close(self, sid: str) -> None:
        s = self._sessions.pop(sid, None)
        if s:
            try:
                await s.context.close()
            except Exception:  # noqa: BLE001, S110 — already closed
                pass

    async def shutdown(self) -> None:
        for sid in list(self._sessions):
            await self.close(sid)
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:  # noqa: BLE001, S110
                pass
        if self._pw is not None:
            await self._pw.stop()
        self._browser = self._pw = None

    def has(self, sid: str) -> bool:
        return sid in self._sessions

    # ---------------------------------------------------------------- actions
    async def _snap(self, s: _Session) -> Snapshot:
        page = s.page
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:  # noqa: BLE001, S110 — snapshot whatever is there
            pass
        elements = await page.evaluate(_ELEMENTS_JS)
        text = await page.evaluate("() => document.body ? document.body.innerText : ''")
        png = await page.screenshot(type="jpeg", quality=70)
        return Snapshot(url=page.url, title=await page.title(), text=" ".join(text.split("\n\n"))[:20_000], elements=elements, png=png)

    async def open(self, sid: str, url: str) -> Snapshot:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        if not self.guard(url):
            raise BrowserError("Only public http(s) addresses can be opened")
        s = await self._session(sid)
        async with s.lock:
            try:
                await s.page.goto(url, wait_until="domcontentloaded", timeout=int(settings.http_timeout * 1000) + 10_000)
            except Exception as e:  # noqa: BLE001
                raise BrowserError(f"Could not load {url}: {str(e).splitlines()[0][:200]}") from e
            await asyncio.sleep(0.6)  # let client-side rendering settle
            return await self._snap(s)

    async def click(self, sid: str, index: int | None = None, x: float | None = None, y: float | None = None) -> Snapshot:
        s = await self._session(sid)
        async with s.lock:
            try:
                if index is not None:
                    await s.page.click(f'[data-nx-id="{int(index)}"]', timeout=5000)
                elif x is not None and y is not None:
                    await s.page.mouse.click(float(x), float(y))
                else:
                    raise BrowserError("Give an element number (or x/y)")
            except BrowserError:
                raise
            except Exception as e:  # noqa: BLE001
                raise BrowserError(f"Click failed: {str(e).splitlines()[0][:200]}") from e
            await asyncio.sleep(0.8)
            return await self._snap(s)

    async def type(self, sid: str, text: str, index: int | None = None, submit: bool = False) -> Snapshot:
        s = await self._session(sid)
        async with s.lock:
            try:
                if index is not None:
                    await s.page.fill(f'[data-nx-id="{int(index)}"]', text, timeout=5000)
                else:
                    await s.page.keyboard.type(text)
                if submit:
                    await s.page.keyboard.press("Enter")
            except Exception as e:  # noqa: BLE001
                raise BrowserError(f"Typing failed: {str(e).splitlines()[0][:200]}") from e
            await asyncio.sleep(1.0 if submit else 0.3)
            return await self._snap(s)

    async def scroll(self, sid: str, direction: str = "down") -> Snapshot:
        s = await self._session(sid)
        async with s.lock:
            dy = {"down": 650, "up": -650, "top": -1e6, "bottom": 1e6}.get(direction, 650)
            await s.page.evaluate(f"window.scrollBy(0, {dy})")
            await asyncio.sleep(0.3)
            return await self._snap(s)

    async def back(self, sid: str) -> Snapshot:
        s = await self._session(sid)
        async with s.lock:
            try:
                await s.page.go_back(timeout=8000)
            except Exception:  # noqa: BLE001, S110 — no history
                pass
            return await self._snap(s)

    async def forward(self, sid: str) -> Snapshot:
        s = await self._session(sid)
        async with s.lock:
            try:
                await s.page.go_forward(timeout=8000)
            except Exception:  # noqa: BLE001, S110 — nothing to go forward to
                pass
            return await self._snap(s)

    _KEYS = frozenset({"Enter", "Tab", "Escape", "Backspace", "Delete", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "PageUp", "PageDown", "Home", "End"})

    async def press(self, sid: str, key: str) -> Snapshot:
        if key not in self._KEYS:
            raise BrowserError(f"Unsupported key: {key}")
        s = await self._session(sid)
        async with s.lock:
            await s.page.keyboard.press(key)
            await asyncio.sleep(0.5 if key == "Enter" else 0.15)
            return await self._snap(s)

    async def snapshot(self, sid: str) -> Snapshot:
        s = await self._session(sid)
        async with s.lock:
            return await self._snap(s)


_manager: BrowserManager | None = None


def get_browser() -> BrowserManager:
    global _manager
    if _manager is None:
        _manager = BrowserManager()
    return _manager
