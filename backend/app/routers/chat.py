"""Conversations API with token streaming over SSE."""

from __future__ import annotations

import asyncio
import json
import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..auth import current_user, require_user
from ..config import settings
from ..documents import DocumentError, extract_text
from ..events import sse
from ..files import allowed_attachments, resolve
from ..knowledge import get_index
from ..llm.provider import get_provider
from ..schemas import Attachment, ChatMessage, ChatSend, ChatTool, Conversation, ConversationCreate, Feedback, Source
from ..store import store
from ..tools.base import ToolContext, ToolError, clip

router = APIRouter(prefix="/api/conversations", tags=["chat"], dependencies=[Depends(require_user)])

SYSTEM = "You are Nexora, a helpful, precise AI assistant. Answer in Markdown. Be concise and honest about uncertainty."
SEARCH_HINT = (
    "\n\nYou have live internet access through the web_search and fetch_page tools. Use web_search whenever the answer "
    "depends on current or specific facts (news, prices, releases, people, events, documentation, anything after your "
    "training data or that you're unsure of); read a page with fetch_page when snippets aren't enough. Skip tools for "
    "greetings, opinions, writing and maths. Cite web sources inline as [1], [2]… matching the result numbers. "
    "Never claim you can't browse. Today's date: {today}."
)
MAX_SEARCH_ROUNDS = 4
SEARCH_WORDS = re.compile(r"\b(latest|news|today|current|price|who|what|when|where|how|search|find|look up|weather|release|version|2\d{3})\b", re.I)


def _chat_tools() -> dict[str, Any]:
    from ..tools.builtin import TOOLS  # noqa: PLC0415

    return {t.name: t for t in TOOLS if t.name in ("web_search", "fetch_page")}


def _domain(url: str) -> str:
    return urlparse(url).netloc.removeprefix("www.")


def _add_sources(found: list[Source], items: list[dict]) -> str:
    """Register new sources; returns the tool output renumbered to the global citation ids."""
    lines = []
    for x in items:
        url = str(x.get("url") or "")
        if not url.startswith("http"):
            continue
        src = next((s for s in found if s.url == url), None)
        if src is None:
            src = Source(id=len(found) + 1, title=str(x.get("title") or url)[:200], domain=_domain(url), url=url, snippet=str(x.get("snippet") or "")[:300])
            found.append(src)
        lines.append(f"[{src.id}] {src.title}\n{src.url}\n{src.snippet}")
    return "\n\n".join(lines)


async def _run_chat_tool(name: str, args: dict, cid: str, found: list[Source]) -> tuple[str, ChatTool]:
    tool = _chat_tools().get(name)
    if tool is None:
        return f"Unknown tool {name}", ChatTool(kind="think", label=name)
    if name == "web_search":
        label = ChatTool(kind="search", label=f"Searched “{str(args.get('query', ''))[:60]}”")
    else:
        label = ChatTool(kind="browser", label=f"Read {_domain(str(args.get('url', ''))) or 'page'}")
    workdir = settings.workspace / "_chat" / cid
    workdir.mkdir(parents=True, exist_ok=True)
    try:
        res = await tool.run(args, ToolContext(task_id=f"chat-{cid}", workdir=workdir))
    except ToolError as e:
        return f"Tool error: {e}", label
    if name == "web_search" and res.sources:
        return _add_sources(found, res.sources) or res.output, label
    if res.sources:
        _add_sources(found, res.sources)
    return clip(res.output, 7000), label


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


def _search_on() -> bool:
    return (store.preferences.get("search") or {}).get("chat", True) is not False


def _looks_like_search(text: str) -> bool:
    t = text.strip()
    return len(t.split()) >= 3 and (t.endswith("?") or bool(SEARCH_WORDS.search(t)))


def _demo_search_reply(question: str, found: list[Source], out: str) -> str:
    if not found:
        return (
            f"I searched the web for *{question.strip()[:120]}* but got nothing back: {out[:300]}\n\nConnect a model in **Settings → Models** for full answers."
        )
    items = "\n".join(f"{s.id}. [{s.title}]({s.url}) — {s.snippet[:160]}" for s in found[:6])
    return (
        f"Here's what I found on the web for *{question.strip()[:120]}*:\n\n{items}\n\n"
        "I'm in **demo mode**, so I can search but not write a real answer yet. Connect a model in **Settings → Models** "
        "and I'll read these sources and answer with citations."
    )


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
        found: list[Source] = []
        final: str | None = None
        try:
            if body.web_search and _search_on() and provider.name != "demo":
                msgs = [dict(m) for m in history]
                msgs[0]["content"] += SEARCH_HINT.format(today=datetime.now().strftime("%A, %d %B %Y"))
                schemas = [t.schema() for t in _chat_tools().values()]
                try:
                    for rnd in range(MAX_SEARCH_ROUNDS + 1):
                        if rnd == MAX_SEARCH_ROUNDS:
                            msgs.append({"role": "user", "content": "Answer now from the results above, without calling more tools."})
                        turn = await provider.step(msgs, schemas)
                        if not turn.tool_calls or rnd == MAX_SEARCH_ROUNDS:
                            final = turn.content or ""
                            break
                        calls = turn.tool_calls[:3]
                        msgs.append(
                            {
                                "role": "assistant",
                                "content": turn.content or None,
                                "tool_calls": [
                                    {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}} for c in calls
                                ],
                            }
                        )
                        for call in calls:
                            out, chip = await _run_chat_tool(call.name, call.arguments, cid, found)
                            reply.tools = [*(reply.tools or []), chip]
                            yield sse("tool", chip.dump())
                            msgs.append({"role": "tool", "tool_call_id": call.id, "content": out})
                except Exception as e:  # noqa: BLE001 — model without tool support: answer without search
                    store.log("warn", "chat", f"web search unavailable for this model ({str(e)[:160]}); answering without it", cid)
                    final = None
            elif body.web_search and _search_on() and provider.name == "demo" and not kb and not body.attachments and _looks_like_search(body.content):
                out, chip = await _run_chat_tool("web_search", {"query": body.content[:200]}, cid, found)
                reply.tools = [chip]
                yield sse("tool", chip.dump())
                final = _demo_search_reply(body.content, found, out)
            if final is not None:
                first_token = time.monotonic()
                for tok in re.findall(r"\S+\s*|\s+", final):
                    reply.content += tok
                    yield sse("delta", {"text": tok})
                    await asyncio.sleep(0.004)
            else:
                async for delta in provider.stream_chat(history):
                    if first_token is None:
                        first_token = time.monotonic()
                    reply.content += delta
                    yield sse("delta", {"text": delta})
        except Exception as e:  # noqa: BLE001 — report to client, keep partial text
            store.log("error", "chat", f"stream failed: {e}", cid)
            yield sse("error", {"message": str(e)[:300]})
        if found:
            cited = {int(n) for n in re.findall(r"\[(\d+)\]", reply.content)}
            reply.sources = [s for s in found if s.id in cited] or found[:6]
        reply.streaming = None
        reply.thought_for = max(1, round((first_token or time.monotonic()) - started)) if first_token else None
        c.messages.append(reply)
        store.save()
        yield sse("done", reply.dump())

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
