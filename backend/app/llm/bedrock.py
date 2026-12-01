"""Amazon Bedrock provider (Converse API) authenticated with a **Bedrock API key**.

Bedrock API keys are bearer tokens (``Authorization: Bearer <key>``), so no AWS SDK or SigV4 signing
is needed. One provider covers every Converse-capable model: Anthropic Claude, Amazon Nova, Meta
Llama, Mistral, DeepSeek, … — pass a model id or a cross-region inference profile id such as
``us.anthropic.claude-sonnet-4-5-20250929-v1:0``.

The agent runtime speaks the OpenAI message format; this module converts it to Converse:

* ``system`` messages → the top-level ``system`` blocks
* assistant ``tool_calls`` → ``toolUse`` blocks; ``tool`` messages → ``toolResult`` blocks in a user turn
* consecutive same-role turns are merged (Converse requires strict user/assistant alternation)

Streaming chat uses ``/converse-stream``, which returns the binary AWS event-stream encoding.
"""

from __future__ import annotations

import json
import struct
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import quote

import httpx

from .provider import PLAN_SYSTEM, AssistantTurn, Plan, ToolCall, _parse_plan

DEFAULT_REGION = "us-east-1"
DEFAULT_MODEL = "us.amazon.nova-pro-v1:0"

# Suggested models (USD per 1M input/output tokens, on-demand list prices) — the UI offers these as presets.
PRESETS: list[dict[str, Any]] = [
    {"id": "us.anthropic.claude-sonnet-4-5-20250929-v1:0", "name": "Claude Sonnet 4.5", "priceInput": 3.0, "priceOutput": 15.0},
    {"id": "us.anthropic.claude-haiku-4-5-20251001-v1:0", "name": "Claude Haiku 4.5", "priceInput": 1.0, "priceOutput": 5.0},
    {"id": "us.amazon.nova-pro-v1:0", "name": "Amazon Nova Pro", "priceInput": 0.8, "priceOutput": 3.2},
    {"id": "us.amazon.nova-lite-v1:0", "name": "Amazon Nova Lite", "priceInput": 0.06, "priceOutput": 0.24},
    {"id": "us.meta.llama3-3-70b-instruct-v1:0", "name": "Llama 3.3 70B Instruct", "priceInput": 0.72, "priceOutput": 0.72},
    {"id": "mistral.mistral-large-2407-v1:0", "name": "Mistral Large (24.07)", "priceInput": 2.0, "priceOutput": 6.0},
]


class BedrockError(RuntimeError):
    pass


# --------------------------------------------------------------------------- message conversion
def _text_blocks(content: Any) -> list[dict[str, Any]]:
    text = content if isinstance(content, str) else json.dumps(content) if content else ""
    return [{"text": text}] if text and text.strip() else []


def to_converse(messages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """OpenAI-style chat messages → (system blocks, Converse messages)."""
    system: list[dict[str, Any]] = []
    out: list[dict[str, Any]] = []

    def push(role: str, blocks: list[dict[str, Any]]) -> None:
        if not blocks:
            return
        if out and out[-1]["role"] == role:
            out[-1]["content"].extend(blocks)
        else:
            out.append({"role": role, "content": list(blocks)})

    for m in messages:
        role = m.get("role")
        if role == "system":
            system.extend(_text_blocks(m.get("content")))
        elif role == "user":
            push("user", _text_blocks(m.get("content")))
        elif role == "assistant":
            blocks = _text_blocks(m.get("content"))
            for tc in m.get("tool_calls") or []:
                fn = tc.get("function") or {}
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {"_raw": fn.get("arguments")}
                blocks.append(
                    {"toolUse": {"toolUseId": tc.get("id") or "call", "name": fn.get("name", ""), "input": args if isinstance(args, dict) else {"value": args}}}
                )
            push("assistant", blocks or [{"text": "…"}])
        elif role == "tool":
            text = str(m.get("content") or "") or "(no output)"
            status = "error" if text.startswith(("Error", "ERROR", "Tool error")) else "success"
            push("user", [{"toolResult": {"toolUseId": m.get("tool_call_id") or "call", "content": [{"text": text}], "status": status}}])
    # Converse conversations must start with a user turn.
    if out and out[0]["role"] != "user":
        out.insert(0, {"role": "user", "content": [{"text": "Continue."}]})
    if not out:
        out.append({"role": "user", "content": [{"text": "Hello"}]})
    return system, out


def to_tool_config(tools: list[dict[str, Any]]) -> dict[str, Any] | None:
    specs = []
    for t in tools or []:
        fn = t.get("function") or t
        schema = fn.get("parameters") or {"type": "object", "properties": {}}
        specs.append({"toolSpec": {"name": fn["name"], "description": (fn.get("description") or fn["name"])[:1000], "inputSchema": {"json": schema}}})
    return {"tools": specs} if specs else None


def from_converse(data: dict[str, Any]) -> AssistantTurn:
    msg = (data.get("output") or {}).get("message") or {}
    text: list[str] = []
    calls: list[ToolCall] = []
    for b in msg.get("content") or []:
        if "text" in b:
            text.append(b["text"])
        elif "toolUse" in b:
            tu = b["toolUse"]
            calls.append(ToolCall(id=tu.get("toolUseId", ""), name=tu.get("name", ""), arguments=tu.get("input") or {}))
    u = data.get("usage") or {}
    return AssistantTurn(content="".join(text), tool_calls=calls, usage={"input": int(u.get("inputTokens") or 0), "output": int(u.get("outputTokens") or 0)})


# --------------------------------------------------------------------------- AWS event-stream decoding
def _parse_headers(raw: bytes) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    i = 0
    while i < len(raw):
        n = raw[i]
        name = raw[i + 1 : i + 1 + n].decode()
        i += 1 + n
        kind = raw[i]
        i += 1
        if kind == 7:  # string
            (ln,) = struct.unpack(">H", raw[i : i + 2])
            headers[name] = raw[i + 2 : i + 2 + ln].decode()
            i += 2 + ln
        elif kind == 6:  # bytes
            (ln,) = struct.unpack(">H", raw[i : i + 2])
            headers[name] = raw[i + 2 : i + 2 + ln]
            i += 2 + ln
        elif kind in (0, 1):  # bool true / false
            headers[name] = kind == 0
        elif kind == 2:
            headers[name] = raw[i]
            i += 1
        elif kind == 3:
            (headers[name],) = struct.unpack(">h", raw[i : i + 2])
            i += 2
        elif kind == 4:
            (headers[name],) = struct.unpack(">i", raw[i : i + 4])
            i += 4
        elif kind in (5, 8):  # int64 / timestamp
            (headers[name],) = struct.unpack(">q", raw[i : i + 8])
            i += 8
        elif kind == 9:  # uuid
            headers[name] = raw[i : i + 16]
            i += 16
        else:
            break
    return headers


class EventStreamDecoder:
    """Incremental decoder for ``application/vnd.amazon.eventstream`` frames → (headers, payload)."""

    def __init__(self) -> None:
        self.buf = b""

    def feed(self, chunk: bytes) -> list[tuple[dict[str, Any], bytes]]:
        self.buf += chunk
        frames = []
        while len(self.buf) >= 12:
            total, hlen = struct.unpack(">II", self.buf[:8])
            if len(self.buf) < total:
                break
            frame, self.buf = self.buf[:total], self.buf[total:]
            headers = _parse_headers(frame[12 : 12 + hlen])
            frames.append((headers, frame[12 + hlen : total - 4]))
        return frames


def encode_event(event_type: str, payload: dict[str, Any], message_type: str = "event") -> bytes:
    """Build one event-stream frame (used by tests to fake Bedrock; CRCs are computed properly)."""
    import zlib  # noqa: PLC0415

    def h(name: str, value: str) -> bytes:
        v = value.encode()
        return bytes([len(name)]) + name.encode() + b"\x07" + struct.pack(">H", len(v)) + v

    headers = h(":event-type", event_type) + h(":content-type", "application/json") + h(":message-type", message_type)
    body = json.dumps(payload).encode()
    total = 12 + len(headers) + len(body) + 4
    prelude = struct.pack(">II", total, len(headers))
    prelude += struct.pack(">I", zlib.crc32(prelude) & 0xFFFFFFFF)
    msg = prelude + headers + body
    return msg + struct.pack(">I", zlib.crc32(msg) & 0xFFFFFFFF)


# --------------------------------------------------------------------------- provider
class BedrockProvider:
    name = "bedrock"

    def __init__(
        self,
        api_key: str,
        model: str,
        region: str = DEFAULT_REGION,
        transport: httpx.AsyncBaseTransport | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> None:
        if not api_key:
            raise BedrockError("A Bedrock API key is required")
        self.api_key = api_key
        self.model = model or DEFAULT_MODEL
        self.region = region or DEFAULT_REGION
        self.transport = transport
        self.temperature = temperature
        self.max_tokens = max_tokens

    @property
    def base(self) -> str:
        return f"https://bedrock-runtime.{self.region}.amazonaws.com/model/{quote(self.model, safe='')}"

    def _headers(self, stream: bool = False) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.amazon.eventstream" if stream else "application/json",
        }

    def _body(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, max_tokens: int | None = None, temperature: float | None = None
    ) -> dict[str, Any]:
        system, msgs = to_converse(messages)
        body: dict[str, Any] = {
            "messages": msgs,
            "inferenceConfig": {"maxTokens": max_tokens or self.max_tokens, "temperature": self.temperature if temperature is None else temperature},
        }
        if system:
            body["system"] = system
        tc = to_tool_config(tools or [])
        if tc:
            body["toolConfig"] = tc
        return body

    @staticmethod
    def _error(status: int, text: str) -> BedrockError:
        try:
            msg = json.loads(text).get("message") or text
        except (json.JSONDecodeError, AttributeError):
            msg = text
        hint = ""
        if status in (401, 403):
            hint = " — check the Bedrock API key and that it is allowed to call this model in this region."
        elif status == 404 or "model identifier is invalid" in str(msg).lower():
            hint = " — check the model id (newer models need an inference-profile id such as us.anthropic.…)."
        elif status == 400 and "on-demand throughput" in str(msg).lower():
            hint = " — use the cross-region inference profile id (prefix us., eu. or apac.)."
        return BedrockError(f"Bedrock error {status}: {str(msg)[:400]}{hint}")

    async def converse(self, body: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=180, transport=self.transport) as c:
            r = await c.post(f"{self.base}/converse", headers=self._headers(), json=body)
        if r.status_code >= 400:
            raise self._error(r.status_code, r.text)
        return r.json()

    async def plan(self, prompt: str, memory: list[str]) -> Plan:
        mem = ("\nKnown user preferences:\n- " + "\n- ".join(memory)) if memory else ""
        data = await self.converse(
            self._body([{"role": "system", "content": PLAN_SYSTEM + mem}, {"role": "user", "content": prompt}], max_tokens=800, temperature=0.2)
        )
        turn = from_converse(data)
        plan = _parse_plan(turn.content, prompt)
        plan.usage = turn.usage
        return plan

    async def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AssistantTurn:
        return from_converse(await self.converse(self._body(messages, tools)))

    async def complete(self, messages: list[dict[str, Any]], max_tokens: int = 1500) -> AssistantTurn:
        return from_converse(await self.converse(self._body(messages, max_tokens=max_tokens)))

    async def ping(self) -> str:
        data = await self.converse(self._body([{"role": "user", "content": "Reply with the single word: ok"}], max_tokens=10, temperature=0))
        return from_converse(data).content.strip()

    async def stream_chat(self, messages: list[dict[str, Any]]) -> AsyncIterator[str]:
        decoder = EventStreamDecoder()
        async with httpx.AsyncClient(timeout=180, transport=self.transport) as c:
            async with c.stream("POST", f"{self.base}/converse-stream", headers=self._headers(stream=True), json=self._body(messages)) as r:
                if r.status_code >= 400:
                    raise self._error(r.status_code, (await r.aread()).decode(errors="replace"))
                async for chunk in r.aiter_bytes():
                    for headers, payload in decoder.feed(chunk):
                        try:
                            data = json.loads(payload or b"{}")
                        except json.JSONDecodeError:
                            continue
                        if headers.get(":message-type") == "exception":
                            raise BedrockError(f"Bedrock stream error ({headers.get(':exception-type')}): {data.get('message', '')[:300]}")
                        if headers.get(":event-type") == "contentBlockDelta":
                            text = (data.get("delta") or {}).get("text")
                            if text:
                                yield text

    async def list_models(self) -> list[dict[str, Any]]:
        """Models and inference profiles this key can see (control-plane API; best effort)."""
        out: list[dict[str, Any]] = []
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=30, transport=self.transport) as c:
            r = await c.get(f"https://bedrock.{self.region}.amazonaws.com/inference-profiles", headers=headers, params={"maxResults": 200})
            if r.status_code < 400:
                for p in r.json().get("inferenceProfileSummaries") or []:
                    out.append({"id": p.get("inferenceProfileId"), "name": p.get("inferenceProfileName") or p.get("inferenceProfileId"), "kind": "profile"})
            r2 = await c.get(
                f"https://bedrock.{self.region}.amazonaws.com/foundation-models",
                headers=headers,
                params={"byOutputModality": "TEXT", "byInferenceType": "ON_DEMAND"},
            )
            if r2.status_code < 400:
                for m in r2.json().get("modelSummaries") or []:
                    if "TEXT" in (m.get("outputModalities") or []):
                        out.append({"id": m.get("modelId"), "name": f"{m.get('providerName', '')} {m.get('modelName', '')}".strip(), "kind": "model"})
            if r.status_code >= 400 and r2.status_code >= 400:
                raise self._error(r2.status_code, r2.text)
        return out
