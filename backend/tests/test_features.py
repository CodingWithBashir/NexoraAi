"""Steering, follow-ups, uploads/documents, knowledge, model connection & budget, sharing,
automations, projects, auth, sandbox wrapping, search parsing."""

import asyncio
import io
import json
import os
import time
from datetime import datetime

import httpx
import jwt
import pytest

from app import auth as auth_mod
from app.agent import runtime as rt_mod
from app.automations import next_run, parse_trigger, tick
from app.config import settings
from app.llm.provider import OpenAICompatibleProvider
from app.search import parse_ddg
from app.store import store
from app.tools.builtin import docker_wrap


async def wait_for(client, tid, statuses, limit=10.0):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        t = (await client.get(f"/api/tasks/{tid}")).json()
        if t["status"] in statuses:
            return t
        await asyncio.sleep(0.05)
    raise AssertionError(f"{tid} never reached {statuses}: {t['status']}")


def set_setting(name, value):
    object.__setattr__(settings, name, value)


# ---------------------------------------------------------------- steering & follow-ups
async def test_steer_running_task_then_follow_up(client):
    t = (await client.post("/api/tasks", json={"prompt": "Write a summary and email it to the team"})).json()
    await wait_for(client, t["id"], {"awaiting_approval"})
    r = (await client.post(f"/api/tasks/{t['id']}/messages", json={"content": "Keep it under 200 words"})).json()
    assert r["mode"] == "queued"
    await client.post(f"/api/tasks/{t['id']}/approve", json={})
    done = await wait_for(client, t["id"], {"completed", "failed"})
    assert done["status"] == "completed"
    assert any(e["label"] == "Instruction received" and "200 words" in e["detail"] for e in done["events"])
    assert "Keep it under 200 words" in done["result"]["summary"]
    kinds = [m["kind"] for m in done["thread"]]
    assert kinds == ["instruction", "summary"]

    steps_before = len(done["steps"])
    r = (await client.post(f"/api/tasks/{t['id']}/messages", json={"content": "Now add a table"})).json()
    assert r["mode"] == "followup"
    again = await wait_for(client, t["id"], {"completed", "failed"})
    assert again["status"] == "completed"
    assert len(again["steps"]) > steps_before and all(s["status"] == "done" for s in again["steps"][steps_before:])
    assert any(a["name"] == "follow-up.md" for a in again["result"]["artifacts"])
    assert [m["kind"] for m in again["thread"]][-2:] == ["followup", "summary"]


# ---------------------------------------------------------------- uploads, attachments, previews
def _docx_bytes(text: str) -> bytes:
    import docx

    d = docx.Document()
    d.add_heading("Quarterly notes", 1)
    d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


async def test_upload_attach_to_task_and_preview(client):
    up = (await client.post("/api/uploads", files={"file": ("notes.docx", _docx_bytes("Churn fell to 2.1 percent in Q3."), "application/octet-stream")})).json()
    assert up["id"].startswith("upload:") and up["type"] == "docx"
    prev = (await client.get(f"/api/files/{up['id']}/preview")).json()
    assert prev["kind"] == "markdown" and "Churn fell" in prev["text"] and "# Quarterly notes" in prev["text"]

    t = (await client.post("/api/tasks", json={"prompt": "Summarise the attached notes", "attachments": [up]})).json()
    done = await wait_for(client, t["id"], {"completed", "failed"})
    assert done["status"] == "completed", done.get("error")
    ev = next(e for e in done["events"] if e["label"] == "Reading document")
    assert "Churn fell" in ev["output"]
    assert done["attachments"][0]["name"] == "notes.docx"


async def test_table_preview_csv_and_xlsx(client):
    up = (await client.post("/api/uploads", files={"file": ("q.csv", b"region,tickets\nEU,120\nUS,98\n", "text/csv")})).json()
    p = (await client.get(f"/api/files/{up['id']}/preview")).json()
    assert p["kind"] == "table" and p["rows"][1] == ["EU", "120"]

    from openpyxl import Workbook

    wb = Workbook()
    wb.active.append(["a", "b"])
    wb.active.append([1, 2])
    buf = io.BytesIO()
    wb.save(buf)
    up = (await client.post("/api/uploads", files={"file": ("x.xlsx", buf.getvalue(), "application/octet-stream")})).json()
    p = (await client.get(f"/api/files/{up['id']}/preview")).json()
    assert p["kind"] == "table" and p["rows"] == [["a", "b"], ["1", "2"]]


async def test_upload_path_traversal_is_neutralised(client):
    up = (await client.post("/api/uploads", files={"file": ("../../etc/passwd", b"x", "text/plain")})).json()
    assert up["name"] == "passwd" and ".." not in up["id"]
    assert (await client.get("/api/files/upload:../../etc/passwd/content")).status_code == 404


# ---------------------------------------------------------------- knowledge
async def test_knowledge_index_search_and_chat(client):
    text = "Refund policy\n\nCustomers can request a refund within 30 days of purchase.\n\nShipping\n\nOrders ship in 2 business days."
    src = (await client.post("/api/knowledge", json={"name": "Policies", "text": text})).json()
    assert src["status"] == "Indexed" and src["chunks"] >= 1
    hits = (await client.get("/api/knowledge/search", params={"q": "refund days"})).json()
    assert hits and "30 days" in hits[0]["text"]

    c = (await client.post("/api/conversations", json={"title": "New chat"})).json()
    async with client.stream("POST", f"/api/conversations/{c['id']}/messages", json={"content": "What is the refund policy?"}) as r:
        body = "".join([chunk async for chunk in r.aiter_text()])
    assert "knowledge base" in body

    assert (await client.delete(f"/api/knowledge/{src['id']}")).status_code == 204
    assert (await client.get("/api/knowledge/search", params={"q": "refund"})).json() == []


# ---------------------------------------------------------------- model connection, usage & budget
def _fake_llm(script):
    """OpenAI-compatible fake: returns scripted responses in order and records requests."""
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        return httpx.Response(200, json=script[min(len(calls) - 1, len(script) - 1)])

    return httpx.MockTransport(handler), calls


def _msg(content=None, tool_calls=None, pin=100, pout=20):
    return {
        "choices": [{"message": {"role": "assistant", "content": content, "tool_calls": tool_calls}}],
        "usage": {"prompt_tokens": pin, "completion_tokens": pout},
    }


async def test_openai_provider_runs_tools_and_charges_usage(client):
    script = [
        _msg(json.dumps({"title": "Hello file", "tags": ["Code"], "steps": ["Write the file"]})),
        _msg(
            None,
            [{"id": "c1", "type": "function", "function": {"name": "write_file", "arguments": json.dumps({"path": "hi.txt", "content": "hi", "step": 1})}}],
        ),
        _msg("Wrote **hi.txt**."),
    ]
    transport, calls = _fake_llm(script)
    runtime = rt_mod.get_runtime()
    old = runtime.provider
    runtime.provider = OpenAICompatibleProvider("https://llm.test/v1", "sk-test", "test-model", transport=transport)
    try:
        t = (await client.post("/api/tasks", json={"prompt": "Write hi.txt"})).json()
        done = await wait_for(client, t["id"], {"completed", "failed"})
    finally:
        runtime.provider = old
    assert done["status"] == "completed", done.get("error")
    assert done["title"] == "Hello file" and done["result"]["artifacts"][0]["name"] == "hi.txt"
    assert done["usage"]["inputTokens"] == 300 and done["usage"]["outputTokens"] == 60 and done["usage"]["cost"] > 0
    assert any(t["function"]["name"] == "browser_open" for t in calls[1]["tools"])  # tool schemas were sent
    u = (await client.get("/api/usage")).json()
    assert u["tokens"] >= 360 and u["tasks"][0]["id"] == t["id"]


async def test_budget_stops_task(client):
    store.preferences["budget"] = {"monthlyUsd": 1.0}
    store.preferences["spend"] = {"month": datetime.now().strftime("%Y-%m"), "usd": 1.5, "tokens": 1}
    try:
        t = (await client.post("/api/tasks", json={"prompt": "Anything"})).json()
        done = await wait_for(client, t["id"], {"completed", "failed"})
    finally:
        store.preferences.pop("budget", None)
        store.preferences.pop("spend", None)
    assert done["status"] == "failed" and "budget" in done["error"]["message"].lower()


async def test_llm_settings_roundtrip_hides_key(client):
    r = (await client.put("/api/llm", json={"baseUrl": "https://api.example.com/v1/", "model": "m1", "apiKey": "sk-abcdef123456"})).json()
    assert r["source"] == "settings" and r["hasKey"] and r["keyHint"] == "••••3456" and "apiKey" not in r
    assert r["baseUrl"] == "https://api.example.com/v1" and r["provider"] == "openai-compatible"
    assert "llm" not in (await client.get("/api/preferences")).json()  # key never leaks through preferences
    r = (await client.put("/api/llm", json={"baseUrl": ""})).json()
    assert r["source"] is None and r["provider"] == "demo" and not r["hasKey"]
    assert (await client.post("/api/llm/test", json={})).json()["ok"] is False


# ---------------------------------------------------------------- sharing
async def test_share_link_is_public_read_only_and_revocable(client):
    tid = store.tasks[0].id
    s = (await client.post(f"/api/tasks/{tid}/share")).json()
    shared = (await client.get(f"/api/share/{s['token']}")).json()
    assert shared["id"] == tid and "shareToken" not in shared and "approval" not in shared
    await client.delete(f"/api/tasks/{tid}/share")
    assert (await client.get(f"/api/share/{s['token']}")).status_code == 404


# ---------------------------------------------------------------- automations
def test_trigger_parsing_and_next_run():
    assert parse_trigger("Every Monday 09:00") == {"type": "weekly", "days": [0], "hour": 9, "minute": 0}
    assert parse_trigger("Weekdays 08:45")["days"] == [0, 1, 2, 3, 4]
    assert parse_trigger("Every 15 minutes") == {"type": "interval", "minutes": 15}
    assert parse_trigger("New email (label: support)") == {"type": "event"}
    wed = datetime(2026, 11, 25, 10, 0)  # a Wednesday
    assert next_run(parse_trigger("Every Monday 09:00"), wed) == datetime(2026, 11, 30, 9, 0)
    assert next_run(parse_trigger("Daily 18:30"), wed) == datetime(2026, 11, 25, 18, 30)


async def test_automation_run_now_and_scheduler(client):
    autos = (await client.get("/api/automations")).json()
    au1 = next(a for a in autos if a["id"] == "au1")
    assert "Research competitor pricing" in au1["prompt"] and len(au1["steps"]) == 4
    r = (await client.post("/api/automations/au1/run")).json()
    assert r["task"]["kind"] == "automation" and r["automation"]["lastTask"] == r["task"]["id"]

    a = (
        await client.post("/api/automations", json={"name": "Ping", "trigger": "Every 5 minutes", "steps": [{"id": "x", "kind": "agent", "title": "Say hi"}]})
    ).json()
    a_store = next(x for x in store.automations if x["id"] == a["id"])
    a_store["nextAt"] = "2000-01-01T00:00"
    started = tick()
    assert len(started) == 1 and store.task(started[0]).automation_id == a["id"]
    done = await wait_for(client, started[0], {"completed", "failed"})
    tick()
    assert done["status"] == "completed" and a_store["history"][-1] == "success"


# ---------------------------------------------------------------- projects
async def test_project_files_and_terminal(client):
    p = (await client.post("/api/projects", json={"name": "My Tool", "lang": "Python"})).json()
    assert p["id"] == "my-tool" and p["files"] == 3
    tree = (await client.get("/api/projects/my-tool/tree")).json()
    assert {"main.py", "README.md"} <= {f["path"] for f in tree}
    await client.put("/api/projects/my-tool/files/main.py", json={"content": "print(6 * 7)\n"})
    assert (await client.get("/api/projects/my-tool/files/main.py")).json()["content"] == "print(6 * 7)\n"
    out = (await client.post("/api/projects/my-tool/exec", json={"command": "python3 main.py"})).json()
    assert out["code"] == 0 and out["output"].strip() == "42"
    assert (await client.get("/api/projects/my-tool/files/..%2F..%2Fsecret")).status_code in (400, 404)


async def test_project_agent_changes_and_apply(client):
    await client.post("/api/projects", json={"name": "diffy", "lang": "Python"})
    t = (await client.post("/api/projects/diffy/agent", json={"prompt": "Add a helper"})).json()
    copy = settings.workspace / t["id"] / "project"
    assert (copy / "main.py").is_file()  # the agent works on a copy
    (copy / "main.py").write_text("print('changed')\n")
    (copy / "helper.py").write_text("X = 1\n")
    ch = (await client.get(f"/api/projects/diffy/changes/{t['id']}")).json()["changes"]
    by = {c["path"]: c for c in ch}
    assert by["main.py"]["status"] == "M" and "+print('changed')" in by["main.py"]["diff"]
    assert by["helper.py"]["status"] == "A" and by["helper.py"]["added"] == 1
    r = (await client.post(f"/api/projects/diffy/apply/{t['id']}", json={"paths": ["helper.py"]})).json()
    assert r["applied"] == ["helper.py"]
    assert (await client.get("/api/projects/diffy/files/helper.py")).json()["content"] == "X = 1\n"
    assert "Hello" in (await client.get("/api/projects/diffy/files/main.py")).json()["content"]  # not applied
    ch = (await client.get(f"/api/projects/diffy/changes/{t['id']}")).json()["changes"]
    assert [c["path"] for c in ch] == ["main.py"]
    assert (await client.get("/api/projects/diffy/changes/NX-999")).status_code == 404


# ---------------------------------------------------------------- auth
@pytest.fixture
def supabase_auth():
    set_setting("auth", "supabase")
    set_setting("supabase_jwt_secret", "test-secret-test-secret-test-secret!")
    yield lambda sub: jwt.encode(
        {"sub": sub, "aud": "authenticated", "email": f"{sub}@x.dev", "exp": int(time.time()) + 600}, settings.supabase_jwt_secret, "HS256"
    )
    set_setting("auth", "none")
    set_setting("supabase_jwt_secret", "")


async def test_auth_requires_token_and_scopes_data(client, supabase_auth):
    assert (await client.get("/api/health")).status_code == 200
    assert (await client.get("/api/auth/config")).json()["mode"] == "supabase"
    assert (await client.get("/api/tasks")).status_code == 401
    bad = jwt.encode({"sub": "x", "aud": "authenticated"}, "wrong-secret-wrong-secret-wrong!!", "HS256")
    assert (await client.get("/api/tasks", headers={"Authorization": f"Bearer {bad}"})).status_code == 401

    alice = {"Authorization": f"Bearer {supabase_auth('alice')}"}
    bob = {"Authorization": f"Bearer {supabase_auth('bob')}"}
    assert (await client.get("/api/tasks", headers=alice)).json() == []  # seed data belongs to nobody
    t = (await client.post("/api/tasks", json={"prompt": "Alice's task"}, headers=alice)).json()
    assert t["owner"] == "alice"
    assert [x["id"] for x in (await client.get("/api/tasks", headers=alice)).json()] == [t["id"]]
    assert (await client.get("/api/tasks", headers=bob)).json() == []
    assert (await client.get(f"/api/tasks/{t['id']}", headers=bob)).status_code == 404
    # EventSource-style query token
    assert (await client.get(f"/api/tasks/{t['id']}?access_token={supabase_auth('alice')}")).status_code == 200
    await wait_for(client.__class__(transport=client._transport, base_url="http://test", headers=alice), t["id"], {"completed", "failed"})


async def test_auth_scopes_uploads_knowledge_and_automations(client, supabase_auth):
    alice = {"Authorization": f"Bearer {supabase_auth('alice')}"}
    bob = {"Authorization": f"Bearer {supabase_auth('bob')}"}
    up = (await client.post("/api/uploads", files={"file": ("secret.txt", b"zanzibar quarterly revenue figures", "text/plain")}, headers=alice)).json()
    # Bob can neither read Alice's upload nor smuggle it into his own task or knowledge base.
    assert (await client.get(f"/api/files/{up['id']}/content", headers=bob)).status_code == 404
    assert (await client.get(f"/api/files/{up['id']}/content", headers=alice)).status_code == 200
    t = (await client.post("/api/tasks", json={"prompt": "Read it", "attachments": [up]}, headers=bob)).json()
    assert not t.get("attachments")
    assert (await client.post("/api/knowledge", json={"fileId": up["id"]}, headers=bob)).status_code == 404

    src = (await client.post("/api/knowledge", json={"fileId": up["id"]}, headers=alice)).json()
    assert "owner" not in src
    assert [s["id"] for s in (await client.get("/api/knowledge", headers=alice)).json()] == [src["id"]]
    assert (await client.get("/api/knowledge", headers=bob)).json() == []
    assert (await client.get("/api/knowledge/search?q=zanzibar revenue", headers=alice)).json()
    assert (await client.get("/api/knowledge/search?q=zanzibar revenue", headers=bob)).json() == []
    assert (await client.delete(f"/api/knowledge/{src['id']}", headers=bob)).status_code == 404

    a = (await client.post("/api/automations", json={"name": "Alice's digest"}, headers=alice)).json()
    assert [x["id"] for x in (await client.get("/api/automations", headers=bob)).json()] == []
    assert (await client.get(f"/api/automations/{a['id']}", headers=bob)).status_code == 404
    assert (await client.post(f"/api/automations/{a['id']}/run", headers=bob)).status_code == 404
    assert (await client.patch(f"/api/automations/{a['id']}", json={"enabled": False}, headers=bob)).status_code == 404
    assert (await client.get(f"/api/automations/{a['id']}", headers=alice)).json()["name"] == "Alice's digest"
    await wait_for(client.__class__(transport=client._transport, base_url="http://test", headers=bob), t["id"], {"completed", "failed"})


async def test_auth_scopes_projects(client, supabase_auth):
    alice = {"Authorization": f"Bearer {supabase_auth('alice')}"}
    bob = {"Authorization": f"Bearer {supabase_auth('bob')}"}
    p = (await client.post("/api/projects", json={"name": "alice-app"}, headers=alice)).json()
    assert "owner" not in p
    assert [x["id"] for x in (await client.get("/api/projects", headers=alice)).json()] == ["alice-app"]
    assert (await client.get("/api/projects", headers=bob)).json() == []
    assert (await client.get(f"/api/projects/{p['id']}/tree", headers=bob)).status_code == 404
    assert (await client.get(f"/api/projects/{p['id']}/files/main.py", headers=bob)).status_code == 404
    assert (await client.put(f"/api/projects/{p['id']}/files/x.py", json={"content": "1"}, headers=bob)).status_code == 404
    assert (await client.post(f"/api/projects/{p['id']}/exec", json={"command": "ls"}, headers=bob)).status_code == 404
    assert (await client.get(f"/api/files/project:{p['id']}/main.py/content", headers=bob)).status_code == 404
    assert (await client.get(f"/api/projects/{p['id']}/files/main.py", headers=alice)).status_code == 200


async def test_thread_messages_are_timestamped(client):
    t = (await client.post("/api/tasks", json={"prompt": "Write a summary and email it to the team"})).json()
    await wait_for(client, t["id"], {"awaiting_approval"})
    await client.post(f"/api/tasks/{t['id']}/messages", json={"content": "Shorter please"})
    await client.post(f"/api/tasks/{t['id']}/approve", json={})
    done = await wait_for(client, t["id"], {"completed", "failed"})
    assert all(m.get("at") for m in done["thread"])


def test_auth_off_by_default():
    assert not auth_mod.enabled()


# ---------------------------------------------------------------- sandbox & search parsing
def test_docker_wrap_isolates():
    cmd = docker_wrap(["python", "-I", "x.py"], "/w/NX-1")
    assert cmd[:3] == ["docker", "run", "--rm"]
    assert "--network" in cmd and cmd[cmd.index("--network") + 1] == "none"
    assert "/w/NX-1:/workspace:rw" in cmd and "--cap-drop" in cmd and cmd[-3:] == ["python", "-I", "x.py"]


def test_parse_duckduckgo_html():
    raw = """
    <div class="result results_links web-result"><div class="links_main">
      <a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fev&amp;rut=x">EV <b>batteries</b></a>
      <a class="result__snippet" href="#">Solid-state cells reach 400 Wh/kg.</a>
    </div></div>
    <div class="result result--ad"><a class="result__a" href="https://duckduckgo.com/y.js?ad=1">Ad</a></div>
    """
    res = parse_ddg(raw)
    assert res == [{"title": "EV batteries", "url": "https://example.com/ev", "snippet": "Solid-state cells reach 400 Wh/kg."}]


# ---------------------------------------------------------------- research (demo, offline-safe)
async def test_research_run_completes_with_report(client):
    t = (await client.post("/api/research", json={"query": "solid-state batteries"})).json()
    assert t["kind"] == "research"
    done = await wait_for(client, t["id"], {"completed", "failed"}, limit=40)
    assert done["status"] == "completed"
    assert any(a["name"] == "report.md" for a in done["result"]["artifacts"])
    runs = (await client.get("/api/research")).json()["runs"]
    assert runs[0]["id"] == t["id"]


# ---------------------------------------------------------------- real browser (needs Chromium)
@pytest.mark.skipif(not os.environ.get("NEXORA_BROWSER_EXECUTABLE") and not os.environ.get("NEXORA_TEST_BROWSER"), reason="no Chromium configured")
async def test_browser_session_click_and_type(tmp_path):
    import threading
    from http.server import HTTPServer, SimpleHTTPRequestHandler

    (tmp_path / "index.html").write_text(
        "<title>Form</title><input name=q placeholder='Search'><button onclick=\"document.body.insertAdjacentHTML('beforeend','<p id=r>clicked '+document.querySelector('input').value+'</p>')\">Go</button>"
    )
    handler = lambda *a, **k: SimpleHTTPRequestHandler(*a, directory=str(tmp_path), **k)  # noqa: E731
    srv = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    from app.browser import BrowserManager

    b = BrowserManager(guard=lambda url: True)
    try:
        snap = await b.open("t", f"http://127.0.0.1:{srv.server_port}/")
        assert snap.title == "Form" and snap.png[:2] == b"\xff\xd8"
        inp = next(e for e in snap.elements if e["tag"] == "input")
        snap = await b.type("t", "nexora", index=inp["i"])
        btn = next(e for e in snap.elements if e["tag"] == "button")
        snap = await b.click("t", index=btn["i"])
        assert "clicked nexora" in snap.text
    finally:
        await b.shutdown()
        srv.shutdown()


async def test_private_addresses_blocked_for_agent_browser(client):
    from app.browser import is_public_url

    assert not is_public_url("http://127.0.0.1:8000/api/health")
    assert not is_public_url("file:///etc/passwd")
    assert is_public_url("data:text/html,hi")


async def test_dashboard_and_global_search(client):
    t = (await client.post("/api/tasks", json={"prompt": "Summarise the okapi conservation report"})).json()
    await client.post("/api/knowledge", json={"name": "Okapi notes", "text": "The okapi lives in the Ituri rainforest."})
    d = (await client.get("/api/dashboard")).json()
    assert d["counts"]["tasks"] >= 1 and "spendUsd" in d["usage"] and d["storageBytes"] >= 0
    assert {"running", "waiting", "mode"} <= set(d["sandboxes"])
    r = (await client.get("/api/search?q=okapi")).json()["results"]
    kinds = {x["kind"] for x in r}
    assert {"task", "knowledge"} <= kinds
    assert any(x["to"] == f"/tasks/{t['id']}" for x in r)
    assert (await client.get("/api/search?q=o")).json()["results"] == []
    await wait_for(client, t["id"], {"completed", "failed"})
