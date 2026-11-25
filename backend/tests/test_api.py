import asyncio
import json

import pytest

pytestmark = pytest.mark.asyncio


async def wait_for(client, task_id, statuses, limit=15.0):
    deadline = asyncio.get_event_loop().time() + limit
    while asyncio.get_event_loop().time() < deadline:
        t = (await client.get(f"/api/tasks/{task_id}")).json()
        if t["status"] in statuses:
            return t
        await asyncio.sleep(0.05)
    raise AssertionError(f"task {task_id} never reached {statuses}; last={t['status']}")


async def test_health_reports_demo_provider(client):
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["provider"] == "demo"
    assert r.json()["llm"]["configured"] is False


async def test_seed_matches_frontend_contract(client):
    tasks = (await client.get("/api/tasks")).json()
    assert {"NX-148", "NX-147", "NX-143"} <= {t["id"] for t in tasks}
    t = next(t for t in tasks if t["id"] == "NX-147")
    assert t["status"] == "awaiting_approval"
    assert {"createdAt", "updatedAt", "steps", "events", "approval"} <= t.keys()  # camelCase on the wire
    assert t["events"][0]["stepId"]


async def test_agent_runs_real_tools_end_to_end(client):
    r = await client.post("/api/tasks", json={"prompt": "Analyse our onboarding survey and write a short report"})
    assert r.status_code == 201
    tid = r.json()["id"]
    t = await wait_for(client, tid, {"completed", "failed"})
    assert t["status"] == "completed", t.get("error")
    assert len(t["steps"]) >= 3 and all(s["status"] == "done" for s in t["steps"])
    kinds = [e["kind"] for e in t["events"]]
    assert "terminal" in kinds and "file" in kinds
    py = next(e for e in t["events"] if e["kind"] == "terminal")
    assert "wrote analysis.json" in py["output"]  # Python really executed
    names = {a["name"] for a in t["result"]["artifacts"]}
    assert {"report.md", "analysis.json"} <= names
    # artifact is downloadable and registered in Files
    f = await client.get(f"/api/tasks/{tid}/files/report.md")
    assert f.status_code == 200 and "## Summary" in f.text
    files = (await client.get("/api/files")).json()
    assert any(x["id"] == f"{tid}:report.md" for x in files)
    runs = (await client.get("/api/tool-runs")).json()
    assert any(r["task"] == tid and r["status"] == "success" for r in runs)


async def test_email_requires_approval_and_deny_is_respected(client):
    tid = (await client.post("/api/tasks", json={"prompt": "Write a summary and email it to the team"})).json()["id"]
    t = await wait_for(client, tid, {"awaiting_approval"})
    assert t["approval"]["tool"] == "send_email" and t["approval"]["risk"] == "high"
    assert t["approval"]["title"] == "Send an email to 1 recipient"
    assert json.loads(t["approval"]["payload"])["to"] == ["team@example.com"]
    notes = (await client.get("/api/notifications")).json()
    assert notes[0]["kind"] == "approval" and notes[0]["to"] == f"/tasks/{tid}"
    await client.post(f"/api/tasks/{tid}/deny")
    t = await wait_for(client, tid, {"completed", "failed"})
    email = next(e for e in t["events"] if e["kind"] == "email")
    assert email["status"] == "failed" and "Denied" in email["output"]
    assert not any(a["name"].startswith("outbox/") for a in t["result"]["artifacts"])


async def test_email_approved_writes_outbox_not_network(client):
    tid = (await client.post("/api/tasks", json={"prompt": "Draft notes and email it to the team"})).json()["id"]
    await wait_for(client, tid, {"awaiting_approval"})
    await client.post(f"/api/tasks/{tid}/approve", json={"alwaysAllow": False})
    t = await wait_for(client, tid, {"completed", "failed"})
    assert t["status"] == "completed"
    assert any(a["name"].startswith("outbox/") and a["type"] == "eml" for a in t["result"]["artifacts"])


async def test_blocked_tool_is_never_executed(client):
    # Block the Python sandbox, the demo plan's analysis step must fail without running code.
    await client.patch("/api/tools/t3", json={"permission": "blocked"})
    tid = (await client.post("/api/tasks", json={"prompt": "Analyse this"})).json()["id"]
    t = await wait_for(client, tid, {"completed", "failed"})
    assert not any(e["kind"] == "terminal" and e["status"] == "done" for e in t["events"])
    assert not any(a["name"] == "analysis.json" for a in t["result"]["artifacts"])


async def test_stop_marks_task_failed(client):
    tid = (await client.post("/api/tasks", json={"prompt": "Write it up and email it to the team"})).json()["id"]
    await wait_for(client, tid, {"awaiting_approval"})
    assert (await client.post(f"/api/tasks/{tid}/stop")).status_code == 200
    t = await wait_for(client, tid, {"failed"})
    assert t["error"]["message"] == "Stopped by user"


async def test_workspace_sandbox_blocks_traversal(client):
    r = await client.get("/api/tasks/NX-148/files/../../etc/passwd")
    assert r.status_code in (400, 404)


async def test_chat_streams_sse(client):
    cid = (await client.post("/api/conversations", json={})).json()["id"]
    async with client.stream("POST", f"/api/conversations/{cid}/messages", json={"content": "Hello Nexora"}) as r:
        assert r.headers["content-type"].startswith("text/event-stream")
        body = "".join([chunk async for chunk in r.aiter_text()])
    events = [line.split(": ", 1)[1] for line in body.splitlines() if line.startswith("event: ")]
    assert events[0] == "user" and events[1] == "start" and events[-1] == "done"
    assert events.count("delta") > 5
    conv = (await client.get(f"/api/conversations/{cid}")).json()
    assert conv["title"] == "Hello Nexora"
    assert conv["messages"][-1]["role"] == "assistant" and "demo mode" in conv["messages"][-1]["content"]


async def test_memory_crud(client):
    r = await client.post("/api/memory", json={"text": "Prefers metric units", "category": "Preference"})
    assert r.status_code == 201
    fid = r.json()["id"]
    r = await client.put(f"/api/memory/{fid}", json={"text": "Prefers metric units and 24h time", "category": "Preference", "enabled": False})
    assert r.json()["enabled"] is False
    assert (await client.delete(f"/api/memory/{fid}")).status_code == 204
    assert all(m["id"] != fid for m in (await client.get("/api/memory")).json())


async def test_event_bus_open_close_is_clean():
    from app.events import EventBus

    b = EventBus()
    q = b.open("task:X")
    b.publish("task:X", "task", {"id": "X"})
    assert (await q.get())["data"] == {"id": "X"}
    b.close("task:X", q)
    assert b.subscribers("task:X") == 0
    b.publish("task:X", "task", {})  # no subscribers: must not raise
