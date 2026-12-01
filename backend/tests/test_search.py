"""Web search engines with fallback, search settings API, and chat that searches before answering."""

import json

import httpx
import pytest

from app import search
from app.llm.provider import OpenAICompatibleProvider
from app.routers import chat as chat_router
from app.store import store

DDG_BLOCK = '<html><div class="anomaly-modal__title">Unfortunately, bots use DuckDuckGo too.</div></html>'
LITE = """<table><tr><td><a rel="nofollow" href="https://example.org/a" class='result-link'>Example <b>A</b></a></td></tr>
<tr><td class='result-snippet'>Snippet about A.</td></tr></table>"""


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for k in ("TAVILY_API_KEY", "BRAVE_API_KEY", "SERPER_API_KEY", "EXA_API_KEY", "NEXORA_TAVILY_API_KEY", "NEXORA_SEARCH_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    store.preferences.pop("search", None)
    yield
    search.TRANSPORT = None
    store.preferences.pop("search", None)


def _engines(calls):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        calls.append(url.split("?")[0])
        if url.startswith("https://api.tavily.com"):
            assert request.headers["authorization"] == "Bearer tv-key"
            return httpx.Response(429, json={"detail": "rate limited"})
        if url.startswith("https://google.serper.dev"):
            assert request.headers["x-api-key"] == "sp-key"
            return httpx.Response(200, json={"organic": [{"title": "Nexora 2026", "link": "https://news.test/n", "snippet": "Fresh news"}]})
        if url.startswith("https://html.duckduckgo.com"):
            return httpx.Response(202, text=DDG_BLOCK)
        if url.startswith("https://lite.duckduckgo.com"):
            return httpx.Response(200, text=LITE)
        if url.startswith("https://en.wikipedia.org"):
            return httpx.Response(200, json={"query": {"search": [{"title": "Kigali", "snippet": "Capital of <b>Rwanda</b>"}]}})
        return httpx.Response(404)

    return httpx.MockTransport(handler)


async def test_keyed_engines_first_then_fallback():
    calls: list[str] = []
    search.TRANSPORT = _engines(calls)
    store.preferences["search"] = {"keys": {"tavily": "tv-key", "serper": "sp-key"}}
    assert search.order()[:2] == ["tavily", "serper"]
    res, engine, notes = await search.search("nexora news")
    assert engine == "serper" and res[0]["url"] == "https://news.test/n"
    assert "rate limited" in notes[0]


async def test_duckduckgo_block_falls_back_to_lite_then_wikipedia():
    calls: list[str] = []
    search.TRANSPORT = _engines(calls)
    res, engine, _ = await search.search("example a")
    assert engine == "duckduckgo" and res == [{"title": "Example A", "url": "https://example.org/a", "snippet": "Snippet about A."}]
    assert calls[:2] == ["https://html.duckduckgo.com/html/", "https://lite.duckduckgo.com/lite/"]
    res, engine, _ = await search.search("kigali", engines=["wikipedia"])
    assert engine == "wikipedia" and res[0]["url"].endswith("/wiki/Kigali") and res[0]["snippet"] == "Capital of Rwanda"


async def test_all_engines_failing_raises_helpful_error():
    search.TRANSPORT = httpx.MockTransport(lambda r: httpx.Response(503))
    with pytest.raises(Exception, match="Settings → Search"):
        await search.search("anything")


async def test_search_settings_api_masks_keys(client):
    r = await client.put("/api/settings/search", json={"provider": "brave", "keys": {"brave": "br-secret", "bogus": "x"}, "chat": False})
    data = r.json()
    assert data["provider"] == "brave" and data["order"][0] == "brave" and data["chat"] is False
    assert "br-secret" not in json.dumps(data)
    assert next(e for e in data["engines"] if e["id"] == "brave")["configured"] is True
    await client.put("/api/settings/search", json={"keys": {"brave": "••••"}})
    assert store.preferences["search"]["keys"]["brave"] == "br-secret"
    await client.put("/api/settings/search", json={"keys": {"brave": ""}})
    assert "brave" not in store.preferences["search"]["keys"]
    assert (await client.put("/api/settings/search", json={"provider": "nope"})).status_code == 422


async def test_search_test_endpoint(client):
    search.TRANSPORT = _engines([])
    r = (await client.post("/api/settings/search/test", json={"query": "kigali", "engine": "wikipedia"})).json()
    assert r["ok"] and r["engine"] == "wikipedia" and r["results"]


def _llm(seen):
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        msgs = body["messages"]
        if not any(m["role"] == "tool" for m in msgs):
            assert any(t["function"]["name"] == "web_search" for t in body["tools"])
            assert "live internet access" in msgs[0]["content"]
            call = {"id": "c1", "type": "function", "function": {"name": "web_search", "arguments": json.dumps({"query": "nexora news"})}}
            return httpx.Response(200, json={"choices": [{"message": {"content": None, "tool_calls": [call]}}]})
        tool_out = next(m["content"] for m in msgs if m["role"] == "tool")
        assert tool_out.startswith("[1] Nexora 2026")
        return httpx.Response(200, json={"choices": [{"message": {"content": "Big news today [1]."}}]})

    return httpx.MockTransport(handler)


async def test_chat_searches_the_web_and_cites(client, monkeypatch):
    seen: list = []
    search.TRANSPORT = _engines([])
    store.preferences["search"] = {"keys": {"serper": "sp-key"}}
    provider = OpenAICompatibleProvider("https://llm.test/v1", "k", "m", transport=_llm(seen))
    monkeypatch.setattr(chat_router, "get_provider", lambda: provider)
    cid = (await client.post("/api/conversations", json={})).json()["id"]
    async with client.stream("POST", f"/api/conversations/{cid}/messages", json={"content": "What's the latest Nexora news?"}) as r:
        body = "".join([chunk async for chunk in r.aiter_text()])
    events = [line.split(": ", 1)[1] for line in body.splitlines() if line.startswith("event: ")]
    assert "tool" in events and events[-1] == "done"
    msg = (await client.get(f"/api/conversations/{cid}")).json()["messages"][-1]
    assert msg["content"] == "Big news today [1]."
    assert msg["sources"][0]["url"] == "https://news.test/n" and msg["sources"][0]["domain"] == "news.test"
    assert msg["tools"][0]["kind"] == "search" and "nexora news" in msg["tools"][0]["label"]


async def test_chat_without_search_streams_directly(client, monkeypatch):
    seen: list = []
    provider = OpenAICompatibleProvider("https://llm.test/v1", "k", "m", transport=_llm(seen))

    async def fake_stream(messages):
        yield "plain answer"

    monkeypatch.setattr(provider, "stream_chat", fake_stream)
    monkeypatch.setattr(chat_router, "get_provider", lambda: provider)
    cid = (await client.post("/api/conversations", json={})).json()["id"]
    async with client.stream("POST", f"/api/conversations/{cid}/messages", json={"content": "Write a haiku about rain", "webSearch": False}) as r:
        _ = "".join([chunk async for chunk in r.aiter_text()])
    assert not seen
    assert (await client.get(f"/api/conversations/{cid}")).json()["messages"][-1]["content"] == "plain answer"


async def test_demo_chat_shows_real_search_results(client):
    search.TRANSPORT = _engines([])
    cid = (await client.post("/api/conversations", json={})).json()["id"]
    async with client.stream("POST", f"/api/conversations/{cid}/messages", json={"content": "What is example a?"}) as r:
        _ = "".join([chunk async for chunk in r.aiter_text()])
    msg = (await client.get(f"/api/conversations/{cid}")).json()["messages"][-1]
    assert "https://example.org/a" in msg["content"] and "demo mode" in msg["content"] and msg["sources"]
