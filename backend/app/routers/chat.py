"""Conversations API with token streaming over SSE."""

from __future__ import annotations

import time
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from ..events import sse
from ..llm.provider import get_provider
from ..schemas import ChatMessage, ChatSend, Conversation, ConversationCreate, Feedback
from ..store import store

router = APIRouter(prefix="/api/conversations", tags=["chat"])

SYSTEM = "You are Nexora, a helpful, precise AI assistant. Answer in Markdown. Be concise and honest about uncertainty."


def _get(cid: str) -> Conversation:
    c = store.conversation(cid)
    if not c:
        raise HTTPException(404, f"Conversation {cid} not found")
    return c


def _hm() -> str:
    return datetime.now().strftime("%H:%M")


@router.get("")
def list_conversations() -> list[dict]:
    return [c.model_dump(by_alias=True, exclude_none=True, exclude={"messages"}) for c in store.conversations]


@router.post("", status_code=201)
def create_conversation(body: ConversationCreate) -> dict:
    c = Conversation(id=store.next_id("c"), title=body.title, model=body.model, updated_at="now", group="Today")
    store.conversations.insert(0, c)
    return c.dump()


@router.get("/{cid}")
def get_conversation(cid: str) -> dict:
    return _get(cid).dump()


@router.delete("/{cid}", status_code=204)
def delete_conversation(cid: str) -> None:
    store.conversations.remove(_get(cid))
    store.save()


@router.patch("/{cid}/messages/{mid}")
def set_feedback(cid: str, mid: str, body: Feedback) -> dict:
    c = _get(cid)
    m = next((m for m in c.messages if m.id == mid), None)
    if not m:
        raise HTTPException(404, "Message not found")
    m.feedback = body.feedback
    return m.dump()


@router.post("/{cid}/messages")
async def send_message(cid: str, body: ChatSend) -> StreamingResponse:
    """Appends the user message and streams the assistant reply.

    SSE events: ``user`` (stored user message), ``start`` (assistant message shell),
    ``delta`` ({"text"}), ``done`` (final assistant message) or ``error`` ({"message"}).
    """
    c = _get(cid)
    user = ChatMessage(id=store.next_id("m"), role="user", content=body.content, created_at=_hm(), attachments=body.attachments or None)
    c.messages.append(user)
    if c.title in ("New chat", "") and len(c.messages) == 1:
        c.title = body.content.strip().splitlines()[0][:48]
    if body.model:
        c.model = store.model_name(body.model)
    c.updated_at, c.group = "now", "Today"
    history = [{"role": "system", "content": SYSTEM}] + [{"role": m.role, "content": m.content} for m in c.messages[-30:]]
    provider = get_provider()

    async def gen():
        yield sse("user", user.dump())
        reply = ChatMessage(id=store.next_id("m"), role="assistant", content="", created_at=_hm(), streaming=True)
        yield sse("start", reply.dump())
        started = time.monotonic()
        first_token: float | None = None
        try:
            async for delta in provider.stream_chat(history):
                if first_token is None:
                    first_token = time.monotonic()
                reply.content += delta
                yield sse("delta", {"text": delta})
        except Exception as e:  # noqa: BLE001 — report to client, keep partial text
            store.log("error", "chat", f"stream failed: {e}", cid)
            yield sse("error", {"message": str(e)[:300]})
        reply.streaming = None
        reply.thought_for = max(1, round((first_token or time.monotonic()) - started)) if first_token else None
        c.messages.append(reply)
        store.save()
        yield sse("done", reply.dump())

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
