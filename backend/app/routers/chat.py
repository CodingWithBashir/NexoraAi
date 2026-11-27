"""Conversations API with token streaming over SSE."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..auth import current_user, require_user
from ..documents import DocumentError, extract_text
from ..events import sse
from ..files import allowed_attachments, resolve
from ..knowledge import get_index
from ..llm.provider import get_provider
from ..schemas import Attachment, ChatMessage, ChatSend, Conversation, ConversationCreate, Feedback
from ..store import store
from ..tools.base import ToolError

router = APIRouter(prefix="/api/conversations", tags=["chat"], dependencies=[Depends(require_user)])

SYSTEM = "You are Nexora, a helpful, precise AI assistant. Answer in Markdown. Be concise and honest about uncertainty."


def _get(cid: str, request: Request) -> Conversation:
    c = store.conversation(cid)
    if not c or not store.owned(c, current_user(request)):
        raise HTTPException(404, f"Conversation {cid} not found")
    return c


def _attachment_text(atts: list[Attachment], budget: int = 40_000) -> str:
    """Extracted text of uploaded attachments, appended to the user turn sent to the model."""
    parts: list[str] = []
    for a in atts:
        if not a.id or budget <= 0:
            continue
        try:
            text = extract_text(resolve(a.id), budget)
        except (ToolError, DocumentError, OSError) as e:
            text = f"(could not read: {e})"
        budget -= len(text)
        parts.append(f"\n\n--- Attached file: {a.name} ---\n{text}")
    return "".join(parts)


def _knowledge_context(query: str, user: str | None = None) -> str:
    from ..knowledge import allowed_sources, tokenize  # noqa: PLC0415

    q = set(tokenize(query))
    # BM25 scores aren't comparable across corpus sizes, so require that the passage covers enough of the query instead.
    hits = [h for h in get_index().search(query, k=4, allowed=allowed_sources(user)) if q and len(q & set(tokenize(h.text))) / len(q) >= 0.34]
    if not hits:
        return ""
    body = "\n\n".join(f"[K{i + 1}] {h.source}: {h.text[:1200]}" for i, h in enumerate(hits))
    return f"Knowledge base passages (the user's own documents). Cite them as [K1], [K2]… when you use them:\n\n{body}"


def _hm() -> str:
    return datetime.now().strftime("%H:%M")


@router.get("")
def list_conversations(request: Request) -> list[dict]:
    return [c.model_dump(by_alias=True, exclude_none=True, exclude={"messages"}) for c in store.visible(store.conversations, current_user(request))]


@router.post("", status_code=201)
def create_conversation(body: ConversationCreate, request: Request) -> dict:
    c = Conversation(id=store.next_id("c"), title=body.title, model=body.model, updated_at="now", group="Today", owner=current_user(request))
    store.conversations.insert(0, c)
    return c.dump()


@router.get("/{cid}")
def get_conversation(cid: str, request: Request) -> dict:
    return _get(cid, request).dump()


@router.delete("/{cid}", status_code=204)
def delete_conversation(cid: str, request: Request) -> None:
    store.conversations.remove(_get(cid, request))
    store.save()


@router.patch("/{cid}/messages/{mid}")
def set_feedback(cid: str, mid: str, body: Feedback, request: Request) -> dict:
    c = _get(cid, request)
    m = next((m for m in c.messages if m.id == mid), None)
    if not m:
        raise HTTPException(404, "Message not found")
    m.feedback = body.feedback
    return m.dump()


@router.post("/{cid}/messages")
async def send_message(cid: str, body: ChatSend, request: Request) -> StreamingResponse:
    """Appends the user message and streams the assistant reply.

    SSE events: ``user`` (stored user message), ``start`` (assistant message shell),
    ``delta`` ({"text"}), ``done`` (final assistant message) or ``error`` ({"message"}).
    """
    c = _get(cid, request)
    body.attachments = allowed_attachments(body.attachments, current_user(request))
    user = ChatMessage(id=store.next_id("m"), role="user", content=body.content, created_at=_hm(), attachments=body.attachments or None)
    c.messages.append(user)
    if c.title in ("New chat", "") and len(c.messages) == 1:
        c.title = body.content.strip().splitlines()[0][:48]
    if body.model:
        c.model = store.model_name(body.model)
    c.updated_at, c.group = "now", "Today"
    extra = str((store.preferences.get("modelConfig") or {}).get("systemPrompt") or "").strip()
    system = SYSTEM + (f"\n\n{extra}" if extra else "")
    memory = [m.text for m in store.memory if m.enabled and store.owned(m, current_user(request))]
    if memory:
        system += "\n\nKnown user preferences:\n- " + "\n- ".join(memory[:30])
    history: list[dict] = [{"role": "system", "content": system}]
    kb = await asyncio.to_thread(_knowledge_context, body.content, current_user(request))
    if kb:
        history.append({"role": "system", "content": kb})
    history += [{"role": m.role, "content": m.content} for m in c.messages[-30:-1]]
    history.append({"role": "user", "content": body.content + await asyncio.to_thread(_attachment_text, body.attachments)})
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
