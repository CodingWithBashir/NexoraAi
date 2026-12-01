"""Wide research, deliverables, websites, playbooks, auto-memory, notifications and connectors."""

import asyncio
import hashlib
import hmac
import json
import sys
import textwrap

import httpx
import pytest

from app import notify
from app.config import settings
from app.connectors import http as conn_http
from app.connectors import mcp
from app.documents import extract_text, preview
from app.office import parse_markdown, read_slides
from app.store import store
from app.tools.base import ToolContext, ToolError
from app.tools.registry import available_tools
from app.tools.studio import _create_chart, _create_document, _create_slides

pytestmark = pytest.mark.asyncio


async def wait_for(client, task_id, statuses, limit=20.0, approve=False):
    deadline = asyncio.get_event_loop().time() + limit
    t = {}
    while asyncio.get_event_loop().time() < deadline:
        t = (await client.get(f"/api/tasks/{task_id}")).json()
        if approve and t["status"] == "awaiting_approval":
            await client.post(f"/api/tasks/{task_id}/approve", json={})
        elif t["status"] in statuses:
            return t
        await asyncio.sleep(0.05)
    raise AssertionError(f"task {task_id} never reached {statuses}; last={t.get('status')}")


@pytest.fixture
def ctx(tmp_path):
    return ToolContext(task_id="T-test", workdir=tmp_path)


@pytest.fixture(autouse=True)
def _reset_transports():
    yield
    conn_http.TRANSPORT = None
    notify.TRANSPORT = None


# ---------------------------------------------------------------- deliverables
async def test_markdown_parser_blocks():
    kinds = [b.kind for b in parse_markdown("# T\n\npara **b**\n\n- a\n- b\n\n| x | y |\n|---|---|\n| 1 | 2 |\n\n> q\n\n```\ncode\n```\n\n![c](c.png)")]
    assert kinds == ["heading", "para", "bullets", "table", "quote", "code", "image"]


async def test_chart_slides_docx_pdf_tools(ctx):
    chart = await _create_chart(
        {"type": "line", "title": "Growth", "labels": ["Q1", "Q2"], "series": [{"name": "ARR", "values": [1, 2]}], "path": "charts/g.png"}, ctx
    )
    assert chart.artifacts == ["charts/g.png"] and (ctx.workdir / "charts/g.png").read_bytes()[:4] == b"\x89PNG"
    svg = await _create_chart({"type": "pie", "labels": ["a", "b"], "series": [{"values": [1, 3]}], "path": "p.svg"}, ctx)
    assert (ctx.workdir / svg.artifacts[0]).read_text().lstrip().startswith("<?xml")
    with pytest.raises(ToolError):
        await _create_chart({"type": "radar", "series": [{"values": [1]}]}, ctx)

    slides = {
        "path": "deck",
        "theme": "light",
        "slides": [
            {"layout": "title", "title": "Acme", "subtitle": "Seed round"},
            {"layout": "bullets", "title": "Problem", "bullets": ["Slow", "Costly"], "notes": "Tell the story"},
            {"layout": "chart", "title": "Traction", "chart": {"type": "column", "labels": ["Jan", "Feb"], "series": [{"name": "Users", "values": [10, 30]}]}},
            {"layout": "image", "title": "Growth", "image": "charts/g.png"},
            {"layout": "stats", "title": "KPIs", "stats": [{"value": "3x", "label": "growth"}]},
        ],
    }
    res = await _create_slides(slides, ctx)
    assert res.artifacts == ["deck.pptx"]
    deck = read_slides(ctx.workdir / "deck.pptx")["slides"]
    assert [s["title"] for s in deck][:3] == ["Acme", "Problem", "Traction"]
    assert deck[1]["bullets"] == ["Slow", "Costly"] and deck[1]["notes"] == "Tell the story"
    assert deck[2]["chart"]["labels"] == ["Jan", "Feb"] and deck[2]["chart"]["series"][0]["values"] == [10.0, 30.0]
    assert deck[3]["picture"] == "charts/g.png" and deck[4]["stats"] == [{"value": "3x", "label": "growth"}]
    assert preview(ctx.workdir / "deck.pptx")["kind"] == "slides"
    assert "Slide 2: Problem" in extract_text(ctx.workdir / "deck.pptx")
    with pytest.raises(ToolError):
        await _create_slides({"slides": [{"layout": "hologram"}]}, ctx)

    md = "# Report\n\nRevenue grew **18%** — “nice” ✓.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n![Growth](charts/g.png)"
    docx = await _create_document({"format": "docx", "title": "Q3", "content": md}, ctx)
    assert docx.artifacts == ["report.docx"] and "Revenue grew 18%" in extract_text(ctx.workdir / "report.docx")
    pdf = await _create_document({"path": "out/q3.pdf", "title": "Q3 ✓", "content": md}, ctx)
    assert pdf.artifacts == ["out/q3.pdf"] and "Revenue grew" in extract_text(ctx.workdir / "out/q3.pdf")


async def test_demo_task_builds_deck_and_chart(client):
    t = (await client.post("/api/tasks", json={"prompt": "Make a pitch deck with a chart for Acme robots"})).json()
    done = await wait_for(client, t["id"], {"completed", "failed"})
    assert done["status"] == "completed", done.get("error")
    names = {a["name"] for a in done["result"]["artifacts"]}
    assert {"deck.pptx", "charts/keywords.png", "report.md"} <= names
    pv = (await client.get(f"/api/files/{t['id']}:deck.pptx/preview")).json()
    assert pv["kind"] == "slides" and len(pv["slides"]) == 5 and pv["slides"][2]["chart"]["labels"]


# ---------------------------------------------------------------- websites
async def test_build_and_publish_website(client):
    t = (await client.post("/api/tasks", json={"prompt": "Build a landing page website for Acme"})).json()
    done = await wait_for(client, t["id"], {"completed", "failed"}, approve=True)  # publishing asks first
    assert done["status"] == "completed", done.get("error")
    pub = next(e for e in done["events"] if e["label"] == "Publishing site")
    assert pub["status"] == "done" and "/api/sites/" in pub["url"]
    sites = (await client.get("/api/sites")).json()
    site = next(s for s in sites if s["taskId"] == t["id"])
    r = await client.get(site["url"])
    assert r.status_code == 200 and "<h1>" in r.text and "sandbox" in r.headers["content-security-policy"]
    assert (await client.get(f"/api/sites/{site['slug']}/../../state.json")).status_code == 404
    assert (await client.get(f"/api/sites/{site['slug']}/some/client/route")).status_code == 200  # SPA fallback
    assert (await client.delete(f"/api/sites/{site['id']}")).status_code == 204
    assert (await client.get(site["url"])).status_code == 404


async def test_publish_rewrites_root_paths_and_updates_in_place(tmp_path):
    from app.sites import publish

    (tmp_path / "dist/assets").mkdir(parents=True)
    (tmp_path / "dist/index.html").write_text('<script src="/assets/app.js"></script><a href="//cdn.x/y">x</a>')
    (tmp_path / "dist/assets/app.js").write_text("console.log(1)")
    a = publish(tmp_path, "dist", "My App", "T1", None)
    html = (settings.workspace / "_sites" / a["slug"] / "index.html").read_text()
    assert f'src="/api/sites/{a["slug"]}/assets/app.js"' in html and 'href="//cdn.x/y"' in html
    b = publish(tmp_path, "dist", "My App v2", "T1", None)
    assert b["slug"] == a["slug"] and b["name"] == "My App v2"
    with pytest.raises(ToolError):
        publish(tmp_path, "../", "x", "T1", None)


# ---------------------------------------------------------------- wide research
async def test_wide_research_runs_parallel_subagents(client):
    t = (await client.post("/api/tasks", json={"prompt": "Wide research: Notion, Coda and Confluence"})).json()
    done = await wait_for(client, t["id"], {"completed", "failed"})
    assert done["status"] == "completed", done.get("error")
    assert len(done["children"]) == 3
    kids = [(await client.get(f"/api/tasks/{c}")).json() for c in done["children"]]
    assert all(k["kind"] == "subagent" and k["parentId"] == t["id"] and k["status"] == "completed" for k in kids)
    assert {k["title"] for k in kids} == {"Research: Notion", "Research: Coda", "Research: Confluence"} or len({k["title"] for k in kids}) == 3
    names = {a["name"] for a in done["result"]["artifacts"]}
    assert "wide-research.docx" in names and sum(n.endswith("findings.md") for n in names) == 3
    text = extract_text(settings.workspace / t["id"] / "wide-research.docx")
    assert "3/3 sub-agents finished" in text
    # sub-agents don't get the spawn tool, the lead does
    assert "spawn_subagents" not in {x.name for x in available_tools(subagent=True)}


# ---------------------------------------------------------------- playbooks
async def test_playbooks_run_create_and_save_from_task(client):
    pbs = (await client.get("/api/playbooks")).json()
    assert {"pb-wide-compare", "pb-pitch-deck", "pb-landing-page"} <= {p["id"] for p in pbs}
    r = await client.post("/api/playbooks/pb-pitch-deck/run", json={"values": {"company": "Acme"}})
    assert r.status_code == 422 and "One-line description" in r.json()["detail"]
    t = (await client.post("/api/playbooks/pb-pitch-deck/run", json={"values": {"company": "Acme", "description": "robots"}})).json()
    assert t["playbookId"] == "pb-pitch-deck" and "10-slide pitch deck for Acme: robots" in t["prompt"]
    await wait_for(client, t["id"], {"completed", "failed"})
    assert next(p for p in (await client.get("/api/playbooks")).json() if p["id"] == "pb-pitch-deck")["uses"] == 1

    mine = (
        await client.post("/api/playbooks", json={"name": "Brief", "prompt": "Summarise {{topic}} for {{audience}}", "steps": ["Research {{topic}}", "Write"]})
    ).json()
    assert [v["name"] for v in mine["variables"]] == ["topic", "audience"] and not mine["builtin"]
    t2 = (await client.post(f"/api/playbooks/{mine['id']}/run", json={"values": {"topic": "AI", "audience": "execs"}})).json()
    assert "Follow this playbook:\n1. Research AI\n2. Write" in t2["prompt"]
    assert (await client.put("/api/playbooks/pb-pitch-deck", json={"name": "x"})).status_code == 403
    saved = (await client.post(f"/api/playbooks/from-task/{t2['id']}", json={"name": "Again"})).json()
    assert saved["name"] == "Again" and saved["category"] == "Saved"
    assert (await client.delete(f"/api/playbooks/{mine['id']}")).status_code == 204


# ---------------------------------------------------------------- memory
async def test_auto_learned_memory(client):
    before = len(store.memory)
    t = (await client.post("/api/tasks", json={"prompt": "My name is Amina Uwase. I prefer reports in PDF with charts. Summarise solar trends."})).json()
    done = await wait_for(client, t["id"], {"completed", "failed"})
    for _ in range(40):
        done = (await client.get(f"/api/tasks/{t['id']}")).json()
        if done.get("learned"):
            break
        await asyncio.sleep(0.05)
    facts = {m.text for m in store.memory}
    assert "The user's name is Amina Uwase." in facts and "Prefers reports in PDF with charts." in facts
    assert len(done["learned"]) == len(store.memory) - before == 2
    assert next(m for m in store.memory if m.id == done["learned"][0]).source.startswith(f"Learned from {t['id']}")
    # no duplicates on a second run, and nothing learned when disabled
    t2 = (await client.post("/api/tasks", json={"prompt": "I prefer reports in PDF with charts please. Never use emojis in reports."})).json()
    await wait_for(client, t2["id"], {"completed"})
    await asyncio.sleep(0.2)
    assert sum("PDF with charts" in m.text for m in store.memory) == 1
    await client.put("/api/preferences", json={"memorySettings": {"autoLearn": False}})
    n = len(store.memory)
    t3 = (await client.post("/api/tasks", json={"prompt": "My name is Someone Else. Hello."})).json()
    await wait_for(client, t3["id"], {"completed"})
    await asyncio.sleep(0.2)
    assert len(store.memory) == n


# ---------------------------------------------------------------- notifications
async def test_webhook_and_email_notifications(client, monkeypatch):
    got = []

    def handler(request: httpx.Request) -> httpx.Response:
        got.append(request)
        return httpx.Response(204)

    notify.TRANSPORT = httpx.MockTransport(handler)
    r = (await client.post("/api/notify/webhooks", json={"url": "https://hooks.example.com/nexora", "name": "Ops"})).json()
    secret = r["secret"]
    hook = r["webhooks"][0]
    assert hook["hasSecret"] and "secret" not in hook
    await client.post("/api/notify/webhooks", json={"url": "https://hooks.slack.com/x", "format": "slack", "events": ["task.failed"]})

    sent = []
    monkeypatch.setattr(notify, "_send_smtp", lambda msg: sent.append(msg))
    monkeypatch.setattr(notify, "smtp_configured", lambda: True)
    await client.put("/api/notify/email", json={"enabled": True, "to": "me@example.com, bad", "events": ["task.completed"]})

    t = (await client.post("/api/tasks", json={"prompt": "Write a haiku"})).json()
    await wait_for(client, t["id"], {"completed"})
    await notify.drain()
    assert len(got) == 1  # the Slack hook only wants failures
    body = got[0].content
    assert got[0].headers["x-nexora-signature"] == "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    payload = json.loads(body)
    assert payload["event"] == "task.completed" and t["id"] in payload["body"]
    assert len(sent) == 1 and sent[0]["To"] == "me@example.com" and sent[0]["Subject"] == "[Nexora] Task completed"
    log = (await client.get("/api/notify")).json()["log"]
    assert {e["channel"] for e in log} == {"email", "webhook:Ops"} and all(e["ok"] for e in log)
    res = (await client.post("/api/notify/test", json={"channel": hook["id"]})).json()
    assert res["ok"] and json.loads(got[-1].content)["event"] == "test"


# ---------------------------------------------------------------- connectors
def _api(routes):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        for (method, frag), resp in routes.items():
            if request.method == method and frag in str(request.url):
                return resp(request) if callable(resp) else httpx.Response(200, json=resp)
        return httpx.Response(404, json={"message": "not mocked"})

    return httpx.MockTransport(handler), seen


async def test_github_and_slack_connectors_become_tools(client, ctx):
    transport, seen = _api(
        {
            ("GET", "api.github.com/user"): {"login": "bashir"},
            ("GET", "/search/repositories"): {
                "total_count": 1,
                "items": [{"full_name": "a/b", "stargazers_count": 5, "description": "demo", "html_url": "https://github.com/a/b"}],
            },
            ("POST", "/repos/a/b/issues"): {"number": 7, "html_url": "https://github.com/a/b/issues/7"},
            ("GET", "slack.com/api/auth.test"): {"ok": True, "team": "Acme", "user": "nexora"},
            ("GET", "conversations.list"): {"ok": True, "channels": [{"id": "C1", "name": "general", "is_member": True}]},
            ("POST", "chat.postMessage"): {"ok": True, "ts": "1.2"},
        }
    )
    conn_http.TRANSPORT = transport
    assert "github_search" not in {t.name for t in available_tools()}
    r = (await client.post("/api/connectors/github", json={"token": "ghp_x"})).json()
    assert r["github"] == {
        "connected": True,
        "login": "bashir",
        "tools": ["github_search", "github_get_file", "github_list_issues", "github_create_issue", "github_comment"],
    }
    assert "ghp_x" not in json.dumps(r)
    tools = {t.name: t for t in available_tools()}
    out = await tools["github_search"].run({"query": "nexora"}, ctx)
    assert "a/b ★5" in out.output and seen[-1].headers["authorization"] == "Bearer ghp_x"
    assert tools["github_create_issue"].always_ask
    assert (await tools["github_create_issue"].run({"repo": "a/b", "title": "Bug"}, ctx)).url.endswith("/7")
    assert store.tool("c-github") is not None

    await client.post("/api/connectors/slack", json={"token": "xoxb-1"})
    tools = {t.name: t for t in available_tools()}
    assert "posted" in (await tools["slack_post"].run({"channel": "#general", "text": "hi"}, ctx)).output.lower()
    assert json.loads(seen[-1].content) == {"channel": "C1", "text": "hi"}
    r = (await client.delete("/api/connectors/github")).json()
    assert not r["github"]["connected"] and "github_search" not in {t.name for t in available_tools()}


async def test_google_connector_gmail_and_oauth_flow(client, ctx):
    transport, seen = _api(
        {
            ("GET", "oauth2/v2/userinfo"): {"email": "me@gmail.com"},
            ("GET", "messages/m1"): {
                "id": "m1",
                "snippet": "Lunch?",
                "payload": {"headers": [{"name": "Subject", "value": "Hi"}, {"name": "From", "value": "a@b.c"}, {"name": "Date", "value": "today"}]},
            },
            ("GET", "gmail/v1/users/me/messages"): {"messages": [{"id": "m1"}]},
            ("POST", "oauth2.googleapis.com/token"): {"access_token": "ya29.new", "refresh_token": "1//r", "expires_in": 3600},
        }
    )
    conn_http.TRANSPORT = transport
    r = (await client.post("/api/connectors/google/token", json={"accessToken": "ya29.x"})).json()
    assert r["google"]["connected"] and r["google"]["email"] == "me@gmail.com" and "gmail_search" in r["google"]["tools"]
    tools = {t.name: t for t in available_tools()}
    out = await tools["gmail_search"].run({"query": "is:unread"}, ctx)
    assert "Subject: Hi" in out.output and "Lunch?" in out.output
    assert tools["gmail_send"].always_ask and tools["calendar_create"].always_ask
    r = (await client.put("/api/connectors/google/services", json={"gmail": False})).json()
    assert "gmail_search" not in r["google"]["tools"] and "drive_search" in r["google"]["tools"]

    # OAuth: authorize → callback with state → tokens stored, refreshable
    assert (await client.post("/api/connectors/google/authorize")).status_code == 400  # no client yet
    await client.put("/api/connectors/google/client", json={"clientId": "cid.apps.googleusercontent.com", "clientSecret": "s3cret"})
    url = (await client.post("/api/connectors/google/authorize")).json()["url"]
    assert "access_type=offline" in url and "gmail.send" in url
    state = store.integrations["google"]["state"]
    bad = await client.get("/api/connectors/google/callback", params={"code": "c", "state": "nope"}, follow_redirects=False)
    assert "google=error" in bad.headers["location"]
    ok = await client.get("/api/connectors/google/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert ok.status_code in (302, 307) and "google=connected" in ok.headers["location"]
    g = (await client.get("/api/connectors")).json()["google"]
    assert g["refreshable"] and g["hasClient"] and "s3cret" not in json.dumps(g)


async def test_mcp_http_server_tools(client, ctx):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "DELETE":
            return httpx.Response(204)
        msg = json.loads(request.content)
        calls.append((msg.get("method"), request.headers.get("mcp-session-id"), request.headers.get("authorization")))
        if msg["method"] == "initialize":
            return httpx.Response(
                200,
                json={"jsonrpc": "2.0", "id": msg["id"], "result": {"serverInfo": {"name": "weather"}, "capabilities": {}}},
                headers={"Mcp-Session-Id": "sess-1"},
            )
        if "id" not in msg:
            return httpx.Response(202)
        if msg["method"] == "tools/list":
            return httpx.Response(
                200,
                json={
                    "jsonrpc": "2.0",
                    "id": msg["id"],
                    "result": {
                        "tools": [
                            {
                                "name": "get_forecast",
                                "description": "Forecast for a city",
                                "inputSchema": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
                            }
                        ]
                    },
                },
            )
        if msg["method"] == "tools/call":
            body = f"event: message\ndata: {json.dumps({'jsonrpc': '2.0', 'id': msg['id'], 'result': {'content': [{'type': 'text', 'text': 'Sunny in ' + msg['params']['arguments']['city']}]}})}\n\n"
            return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})
        return httpx.Response(400)

    conn_http.TRANSPORT = httpx.MockTransport(handler)
    srv = (
        await client.post(
            "/api/connectors/mcp", json={"name": "Weather", "transport": "http", "url": "https://mcp.example.com/mcp", "headers": {"Authorization": "Bearer k"}}
        )
    ).json()
    assert [t["name"] for t in srv["tools"]] == ["get_forecast"] and srv["headers"] == {"Authorization": "••••"} and not srv.get("error")
    tool = next(t for t in available_tools() if t.name == "mcp_weather_get_forecast")
    assert tool.parameters["required"] == ["city"] and store.tool(f"mcp-{srv['id']}").permission == "ask"
    res = await tool.run({"city": "Kigali"}, ctx)
    assert res.output == "Sunny in Kigali"
    assert ("tools/call", "sess-1", "Bearer k") in calls  # session id + secret header are sent
    await client.put(f"/api/connectors/mcp/{srv['id']}", json={"enabled": False})
    assert not any(t.name.startswith("mcp_weather") for t in available_tools())
    assert (await client.delete(f"/api/connectors/mcp/{srv['id']}")).status_code == 204


async def test_mcp_stdio_server(client, ctx, tmp_path):
    script = tmp_path / "echo_server.py"
    script.write_text(
        textwrap.dedent(
            """
            import json, sys
            for line in sys.stdin:
                msg = json.loads(line)
                if "id" not in msg:
                    continue
                if msg["method"] == "initialize":
                    res = {"serverInfo": {"name": "echo"}, "capabilities": {"tools": {}}}
                elif msg["method"] == "tools/list":
                    res = {"tools": [{"name": "echo", "description": "Echo text", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}}]}
                else:
                    res = {"content": [{"type": "text", "text": "echo: " + msg["params"]["arguments"]["text"]}]}
                print("log line that is not json", flush=True)
                print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": res}), flush=True)
            """
        )
    )
    srv = (
        await client.post(
            "/api/connectors/mcp", json={"name": "Echo", "transport": "stdio", "command": sys.executable, "args": [str(script)], "requireApproval": False}
        )
    ).json()
    assert srv["tools"][0]["name"] == "echo" and srv["serverName"] == "echo", srv.get("error")
    tool = next(t for t in available_tools() if t.name == "mcp_echo_echo")
    assert (await tool.run({"text": "hi"}, ctx)).output == "echo: hi"
    assert store.tool(f"mcp-{srv['id']}").permission == "auto"
    assert mcp.server(srv["id"]) is not None


async def test_send_email_tool_uses_smtp_when_configured(ctx, monkeypatch):
    from app.tools.builtin import _send_email

    sent = []
    monkeypatch.setattr(notify, "smtp_configured", lambda: False)
    res = await _send_email({"to": "a@example.com", "subject": "Hi", "body": "Hello"}, ctx)
    assert "nothing left this machine" in res.output and not sent
    monkeypatch.setattr(notify, "smtp_configured", lambda: True)
    monkeypatch.setattr(notify, "_send_smtp", lambda msg: sent.append(msg))
    res = await _send_email({"to": ["a@example.com", "b@example.com"], "subject": "Hi", "body": "Hello"}, ctx)
    assert res.output.startswith("Sent email to a@example.com, b@example.com") and len(sent) == 1
    assert sent[0]["Subject"] == "Hi" and res.artifacts[0].startswith("outbox/")

    def boom(msg):
        raise OSError("connection refused")

    monkeypatch.setattr(notify, "_send_smtp", boom)
    with pytest.raises(ToolError, match="SMTP send failed"):
        await _send_email({"to": "a@example.com", "subject": "x", "body": "y"}, ctx)


async def test_memory_never_learns_secrets():
    from app.agent.memory import is_sensitive

    assert is_sensitive("My password is hunter2")
    assert is_sensitive("use the key sk-abcdefghijklmnop")
    assert is_sensitive("my card is 4111 1111 1111 1111")
    assert is_sensitive("4111-1111-1111-1111")
    assert not is_sensitive("Works on a 2025 roadmap for 12 teams")
    assert not is_sensitive("Prefers concise answers with tables")
    assert not is_sensitive("The user's name is Amina.")


async def test_connectors_registered_at_startup(client):
    r = await client.get("/api/tools")
    ids = {t["id"] for t in r.json()}
    assert {"t13", "t14", "t15"} <= ids


async def test_google_redirect_uri_uses_forwarded_host(client):
    r = await client.get("/api/connectors", headers={"X-Forwarded-Host": "app.example.com", "X-Forwarded-Proto": "https,http"})
    assert r.json()["googleRedirectUri"] == "https://app.example.com/api/connectors/google/callback"
