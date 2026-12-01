"""Amazon Bedrock provider: Converse request/response mapping, tool use, event-stream chat, settings."""

import asyncio
import json
import time

import httpx

from app.agent import runtime as rt_mod
from app.llm.bedrock import BedrockProvider, EventStreamDecoder, encode_event, to_converse


def bedrock_transport(replies, seen):
    """Fake bedrock-runtime: returns scripted Converse responses and records requests."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        seen.append({"url": str(request.url), "auth": request.headers.get("authorization"), "body": body})
        if request.url.path.endswith("/converse-stream"):
            frames = b"".join(
                [
                    encode_event("messageStart", {"role": "assistant"}),
                    encode_event("contentBlockDelta", {"delta": {"text": "Hello "}, "contentBlockIndex": 0}),
                    encode_event("contentBlockDelta", {"delta": {"text": "from Bedrock"}, "contentBlockIndex": 0}),
                    encode_event("messageStop", {"stopReason": "end_turn"}),
                ]
            )
            return httpx.Response(200, content=frames, headers={"content-type": "application/vnd.amazon.eventstream"})
        if not replies:
            return httpx.Response(400, json={"message": "no more scripted replies"})
        return httpx.Response(200, json=replies.pop(0))

    return httpx.MockTransport(handler)


def reply(content, stop="end_turn", inp=100, out=20):
    return {
        "output": {"message": {"role": "assistant", "content": content}},
        "stopReason": stop,
        "usage": {"inputTokens": inp, "outputTokens": out, "totalTokens": inp + out},
    }


def test_message_conversion_merges_roles_and_maps_tools():
    msgs = [
        {"role": "system", "content": "You are Nexora."},
        {"role": "user", "content": "Write hi.txt"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "t1", "type": "function", "function": {"name": "write_file", "arguments": '{"path": "hi.txt"}'}}],
        },
        {"role": "tool", "tool_call_id": "t1", "content": "Wrote hi.txt"},
        {"role": "user", "content": "[Instruction from the user while you work] shorter"},
    ]
    system, conv = to_converse(msgs)
    assert system == [{"text": "You are Nexora."}]
    assert [m["role"] for m in conv] == ["user", "assistant", "user"]
    assert conv[1]["content"][0]["toolUse"] == {"toolUseId": "t1", "name": "write_file", "input": {"path": "hi.txt"}}
    # tool result and the steering message share one user turn (strict alternation)
    assert "toolResult" in conv[2]["content"][0] and conv[2]["content"][1]["text"].endswith("shorter")


def test_event_stream_decoder_handles_split_frames():
    data = encode_event("contentBlockDelta", {"delta": {"text": "a"}}) + encode_event("contentBlockDelta", {"delta": {"text": "b"}})
    d = EventStreamDecoder()
    got = d.feed(data[:7]) + d.feed(data[7:30]) + d.feed(data[30:])
    assert [json.loads(p)["delta"]["text"] for _, p in got] == ["a", "b"]
    assert got[0][0][":event-type"] == "contentBlockDelta"


async def test_bedrock_agent_run_with_tool_use(client):
    seen = []
    replies = [
        reply([{"text": '{"title": "Hello file", "tags": ["Files"], "steps": ["Write the file"]}'}]),
        reply(
            [{"text": "Writing it."}, {"toolUse": {"toolUseId": "tu1", "name": "write_file", "input": {"path": "hi.txt", "content": "hi", "step": 1}}}],
            stop="tool_use",
        ),
        reply([{"text": "Wrote **hi.txt**."}]),
    ]
    runtime = rt_mod.get_runtime()
    old = runtime.provider
    runtime.provider = BedrockProvider("bedrock-key-123", "us.amazon.nova-pro-v1:0", "eu-west-1", transport=bedrock_transport(replies, seen))
    try:
        t = (await client.post("/api/tasks", json={"prompt": "Write hi.txt"})).json()
        end = time.monotonic() + 10
        while time.monotonic() < end:
            done = (await client.get(f"/api/tasks/{t['id']}")).json()
            if done["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.05)
    finally:
        runtime.provider = old
    assert done["status"] == "completed", done.get("error")
    assert done["title"] == "Hello file" and done["result"]["artifacts"][0]["name"] == "hi.txt"
    assert done["usage"]["inputTokens"] == 300 and done["usage"]["outputTokens"] == 60
    first = seen[0]
    assert first["url"] == "https://bedrock-runtime.eu-west-1.amazonaws.com/model/us.amazon.nova-pro-v1%3A0/converse"
    assert first["auth"] == "Bearer bedrock-key-123"
    step = seen[1]["body"]
    assert any(s["toolSpec"]["name"] == "write_file" for s in step["toolConfig"]["tools"])
    assert step["system"][0]["text"].startswith("You are Nexora")
    # the tool result went back as a toolResult block
    last = seen[2]["body"]["messages"][-1]["content"]
    assert any("toolResult" in b and b["toolResult"]["toolUseId"] == "tu1" for b in last)


async def test_bedrock_streaming_chat():
    seen = []
    p = BedrockProvider("k" * 20, "us.anthropic.claude-haiku-4-5-20251001-v1:0", transport=bedrock_transport([], seen))
    out = "".join([c async for c in p.stream_chat([{"role": "user", "content": "hi"}])])
    assert out == "Hello from Bedrock" and seen[0]["url"].endswith("/converse-stream")


async def test_bedrock_errors_carry_hints():
    def handler(request):
        return httpx.Response(403, json={"message": "The security token included in the request is invalid."})

    p = BedrockProvider("bad-key", "us.amazon.nova-lite-v1:0", transport=httpx.MockTransport(handler))
    try:
        await p.ping()
        raise AssertionError("expected an error")
    except RuntimeError as e:
        assert "403" in str(e) and "API key" in str(e)


async def test_bedrock_settings_roundtrip(client):
    r = (
        await client.put("/api/llm", json={"kind": "bedrock", "apiKey": "ABSKbedrockkey9876", "region": "us-west-2", "model": "us.amazon.nova-pro-v1:0"})
    ).json()
    assert r["kind"] == "bedrock" and r["configured"] and r["provider"] == "bedrock" and r["keyHint"] == "••••9876"
    assert r["region"] == "us-west-2" and "apiKey" not in r and r["bedrockPresets"]
    assert (await client.get("/api/health")).json()["llm"] == {"configured": True, "kind": "bedrock", "model": "us.amazon.nova-pro-v1:0"}
    assert (await client.put("/api/llm", json={"kind": "bedrock", "region": "nowhere"})).status_code == 422
    # Switching provider drops the Bedrock key instead of sending it to another host.
    r = (await client.put("/api/llm", json={"kind": "openai", "baseUrl": ""})).json()
    assert not r["configured"] and not r["hasKey"] and r["provider"] == "demo"
    assert (await client.post("/api/llm/test", json={"kind": "bedrock"})).json() == {"ok": False, "message": "Enter your Bedrock API key."}
