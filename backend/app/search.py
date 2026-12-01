"""Web search with several engines and automatic fallback.

Order in ``auto`` mode: every engine that has a key (Tavily → Brave → Serper/Google → Exa), then a SearXNG
instance if set, then the key-free engines (DuckDuckGo HTML → DuckDuckGo Lite → Wikipedia). An engine that
errors, is rate-limited or returns nothing hands over to the next one, so the agent can always search.

Keys come from Settings → Search (stored server-side, never shown again) or env vars:
``NEXORA_TAVILY_API_KEY`` / ``TAVILY_API_KEY``, ``NEXORA_BRAVE_API_KEY`` / ``BRAVE_API_KEY``,
``NEXORA_SERPER_API_KEY`` / ``SERPER_API_KEY``, ``NEXORA_EXA_API_KEY`` / ``EXA_API_KEY``, and
``NEXORA_SEARCH_URL`` for SearXNG. ``NEXORA_SEARCH_PROVIDER`` pins one engine (still falls back).
"""

from __future__ import annotations

import html
import os
import re
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from .config import settings
from .tools.base import ToolError

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
TRANSPORT: httpx.AsyncBaseTransport | None = None  # tests inject httpx.MockTransport

KEYED = {
    "tavily": {"label": "Tavily", "env": "TAVILY_API_KEY", "signup": "https://app.tavily.com", "note": "Built for AI agents. 1,000 free searches/month."},
    "brave": {
        "label": "Brave Search",
        "env": "BRAVE_API_KEY",
        "signup": "https://api-dashboard.search.brave.com",
        "note": "Independent index. Free tier available.",
    },
    "serper": {"label": "Serper (Google results)", "env": "SERPER_API_KEY", "signup": "https://serper.dev", "note": "Google results. 2,500 free queries."},
    "exa": {"label": "Exa", "env": "EXA_API_KEY", "signup": "https://dashboard.exa.ai", "note": "Neural search, good for research."},
}
FREE = {
    "searxng": {"label": "SearXNG (self-hosted)"},
    "duckduckgo": {"label": "DuckDuckGo (no key)"},
    "wikipedia": {"label": "Wikipedia (no key)"},
}
ENGINES = [*KEYED, *FREE]


class Blocked(Exception):
    """The engine answered with a bot check / rate limit instead of results."""


# --------------------------------------------------------------------------- config
def _conf() -> dict[str, Any]:
    from .store import store  # noqa: PLC0415 — the store imports tools

    return store.preferences.setdefault("search", {})


def key(engine: str) -> str:
    stored = str((_conf().get("keys") or {}).get(engine) or "").strip()
    env = KEYED[engine]["env"]
    return stored or os.environ.get(f"NEXORA_{env}", "").strip() or os.environ.get(env, "").strip()


def searx_url() -> str:
    return (str(_conf().get("searxngUrl") or "").strip() or settings.search_url).rstrip("/")


def preferred() -> str:
    p = str(_conf().get("provider") or os.environ.get("NEXORA_SEARCH_PROVIDER", "") or "auto").lower()
    return p if p in ENGINES else "auto"


def available(engine: str) -> bool:
    if engine in KEYED:
        return bool(key(engine))
    if engine == "searxng":
        return bool(searx_url())
    return True


def order() -> list[str]:
    chain = [e for e in ENGINES if available(e)]
    p = preferred()
    if p != "auto" and p in chain:
        chain.remove(p)
        chain.insert(0, p)
    return chain


def public() -> dict[str, Any]:
    c = _conf()
    return {
        "provider": preferred(),
        "order": order(),
        "searxngUrl": searx_url(),
        "engines": [
            {
                "id": e,
                "label": meta["label"],
                "needsKey": e in KEYED,
                "configured": available(e),
                "fromEnv": e in KEYED and bool(key(e)) and not (c.get("keys") or {}).get(e),
                "signup": meta.get("signup"),
                "note": meta.get("note"),
            }
            for e, meta in {**KEYED, **FREE}.items()
        ],
    }


# --------------------------------------------------------------------------- engines
def _clean(t: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t or "")).split())


def _r(title: str, url: str, snippet: str) -> dict[str, str]:
    return {"title": _clean(title)[:200] or url, "url": url, "snippet": _clean(snippet)[:400]}


def _check(r: httpx.Response, engine: str) -> None:
    if r.status_code in (401, 403):
        raise ToolError(f"{engine}: API key rejected ({r.status_code})")
    if r.status_code == 429:
        raise Blocked(f"{engine}: rate limited")
    r.raise_for_status()


async def _tavily(c: httpx.AsyncClient, q: str, n: int) -> list[dict[str, str]]:
    r = await c.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {key('tavily')}"},
        json={"query": q, "max_results": n, "search_depth": "basic"},
    )
    _check(r, "Tavily")
    return [_r(x.get("title", ""), x.get("url", ""), x.get("content", "")) for x in r.json().get("results", [])]


async def _brave(c: httpx.AsyncClient, q: str, n: int) -> list[dict[str, str]]:
    r = await c.get(
        "https://api.search.brave.com/res/v1/web/search",
        params={"q": q, "count": n},
        headers={"X-Subscription-Token": key("brave"), "Accept": "application/json"},
    )
    _check(r, "Brave")
    return [_r(x.get("title", ""), x.get("url", ""), x.get("description", "")) for x in (r.json().get("web") or {}).get("results", [])]


async def _serper(c: httpx.AsyncClient, q: str, n: int) -> list[dict[str, str]]:
    r = await c.post("https://google.serper.dev/search", headers={"X-API-KEY": key("serper")}, json={"q": q, "num": n})
    _check(r, "Serper")
    data = r.json()
    out = []
    if box := data.get("answerBox"):
        if box.get("link"):
            out.append(_r(box.get("title", "Answer"), box["link"], box.get("answer") or box.get("snippet", "")))
    return out + [_r(x.get("title", ""), x.get("link", ""), x.get("snippet", "")) for x in data.get("organic", [])]


async def _exa(c: httpx.AsyncClient, q: str, n: int) -> list[dict[str, str]]:
    r = await c.post(
        "https://api.exa.ai/search",
        headers={"x-api-key": key("exa")},
        json={"query": q, "numResults": n, "contents": {"text": {"maxCharacters": 400}}},
    )
    _check(r, "Exa")
    return [_r(x.get("title", ""), x.get("url", ""), x.get("text", "")) for x in r.json().get("results", [])]


async def _searxng(c: httpx.AsyncClient, q: str, n: int) -> list[dict[str, str]]:
    r = await c.get(f"{searx_url()}/search", params={"q": q, "format": "json"})
    _check(r, "SearXNG")
    return [_r(x.get("title", ""), x.get("url", ""), x.get("content", "")) for x in r.json().get("results", [])[:n]]


def _ddg_href(href: str) -> str:
    href = html.unescape(href)
    if "duckduckgo.com/l/" in href:
        qs = parse_qs(urlparse(href if href.startswith("http") else "https:" + href).query)
        href = unquote(qs.get("uddg", [href])[0])
    return href


def _ddg_blocked(r: httpx.Response) -> bool:
    t = r.text
    return r.status_code == 202 or "anomaly-modal" in t or "challenge-form" in t or "Unfortunately, bots use DuckDuckGo too" in t


def parse_ddg(raw: str, limit: int = 8) -> list[dict[str, str]]:
    """Results from DuckDuckGo's no-JS HTML page."""
    out: list[dict[str, str]] = []
    for blk in re.split(r'<div[^>]+class="[^"]*\bresult\b', raw)[1:]:
        m = re.search(r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        if not m:
            continue
        href = _ddg_href(m.group(1))
        if "duckduckgo.com/y.js" in href or not href.startswith("http"):
            continue  # ads / internal links
        sn = re.search(r'class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|div|td)>', blk, re.S)
        out.append(_r(m.group(2), href, sn.group(1) if sn else ""))
        if len(out) >= limit:
            break
    return out


def parse_ddg_lite(raw: str, limit: int = 8) -> list[dict[str, str]]:
    """Results from lite.duckduckgo.com (table layout: link row, then snippet row)."""
    out: list[dict[str, str]] = []
    links = list(
        re.finditer(
            r"<a[^>]+href=\"([^\"]+)\"[^>]*class=['\"]result-link['\"][^>]*>(.*?)</a>|<a[^>]+class=['\"]result-link['\"][^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>",
            raw,
            re.S,
        )
    )
    snippets = re.findall(r"<td[^>]+class=['\"]result-snippet['\"][^>]*>(.*?)</td>", raw, re.S)
    for i, m in enumerate(links):
        href = _ddg_href(m.group(1) or m.group(3))
        if "duckduckgo.com/y.js" in href or not href.startswith("http"):
            continue
        out.append(_r(m.group(2) or m.group(4), href, snippets[i] if i < len(snippets) else ""))
        if len(out) >= limit:
            break
    return out


async def _duckduckgo(c: httpx.AsyncClient, q: str, n: int) -> list[dict[str, str]]:
    r = await c.post("https://html.duckduckgo.com/html/", data={"q": q}, headers={"Referer": "https://html.duckduckgo.com/"})
    if r.status_code == 200 and not _ddg_blocked(r) and (res := parse_ddg(r.text, n)):
        return res
    r = await c.post("https://lite.duckduckgo.com/lite/", data={"q": q}, headers={"Referer": "https://lite.duckduckgo.com/"})
    if r.status_code != 200 or _ddg_blocked(r):
        raise Blocked("DuckDuckGo: bot check / rate limit")
    return parse_ddg_lite(r.text, n)


async def _wikipedia(c: httpx.AsyncClient, q: str, n: int) -> list[dict[str, str]]:
    r = await c.get(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "query", "list": "search", "srsearch": q, "srlimit": min(n, 8), "format": "json", "utf8": 1},
    )
    _check(r, "Wikipedia")
    hits = (r.json().get("query") or {}).get("search", [])
    return [_r(h["title"], f"https://en.wikipedia.org/wiki/{h['title'].replace(' ', '_')}", h.get("snippet", "")) for h in hits]


RUN: dict[str, Callable[[httpx.AsyncClient, str, int], Awaitable[list[dict[str, str]]]]] = {
    "tavily": _tavily,
    "brave": _brave,
    "serper": _serper,
    "exa": _exa,
    "searxng": _searxng,
    "duckduckgo": _duckduckgo,
    "wikipedia": _wikipedia,
}


async def search(query: str, limit: int = 8, engines: list[str] | None = None) -> tuple[list[dict[str, str]], str, list[str]]:
    """``(results, engine_used, notes)``. Raises ToolError only when every engine failed."""
    query = query.strip()
    if not query:
        raise ToolError("Empty query")
    notes: list[str] = []
    async with httpx.AsyncClient(timeout=max(settings.http_timeout, 8), headers={"User-Agent": UA}, follow_redirects=True, transport=TRANSPORT) as c:
        for e in engines or order():
            try:
                res = await RUN[e](c, query, limit)
            except (ToolError, Blocked) as ex:
                notes.append(str(ex))
                continue
            except (httpx.HTTPError, ValueError, KeyError) as ex:
                notes.append(f"{e}: {type(ex).__name__}")
                continue
            seen: set[str] = set()
            res = [x for x in res if x["url"].startswith("http") and not (x["url"] in seen or seen.add(x["url"]))][:limit]  # type: ignore[func-returns-value]
            if res:
                return res, e, notes
            notes.append(f"{e}: no results")
    raise ToolError("Web search failed on every engine (" + "; ".join(notes) + "). Add a free search API key in Settings → Search.")
