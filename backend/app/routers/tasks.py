"""Tasks API + live SSE streams."""

from __future__ import annotations

import asyncio
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

from ..agent.runtime import get_runtime
from ..auth import actor, current_user, require_user
from ..config import settings
from ..events import bus, sse
from ..files import allowed_attachments, copy_attachments
from ..schemas import ApprovalDecision, Task, TaskCreate, TaskMessageIn
from ..store import store
from ..tools.base import ToolError, safe_path

router = APIRouter(prefix="/api/tasks", tags=["tasks"], dependencies=[Depends(require_user)])

HEARTBEAT = 15.0


def _get(task_id: str, request: Request | None = None) -> Task:
    t = store.task(task_id)
    if not t or (request is not None and not store.owned(t, current_user(request))):
        raise HTTPException(404, f"Task {task_id} not found")
    return t


def new_task(body: TaskCreate, owner: str | None, who: str = "Bashir", kind: str | None = None, automation_id: str | None = None) -> Task:
    """Create and start a task (also used by research and the automations scheduler)."""
    t = Task(
        id=store.next_task_id(),
        title="",
        prompt=body.prompt,
        status="queued",
        tags=body.tags,
        model=store.model_name(body.model),
        created_at=datetime.now().strftime("%H:%M"),
        updated_at="just now",
        live=True,
        attachments=body.attachments or None,
        kind=kind,  # type: ignore[arg-type]
        automation_id=automation_id,
        owner=owner,
    )
    store.tasks.insert(0, t)
    store.log("info", "api", f"task created: {body.prompt[:80]}", who)
    get_runtime().start(t)
    return t


@router.get("")
def list_tasks(request: Request, status: str | None = None) -> list[dict]:
    return [t.dump() for t in store.visible(store.tasks, current_user(request)) if not status or t.status == status]


@router.post("", status_code=201)
async def create_task(body: TaskCreate, request: Request) -> dict:
    body.attachments = allowed_attachments(body.attachments, current_user(request))
    return new_task(body, current_user(request), actor(request)).dump()


@router.get("/{task_id}")
def get_task(task_id: str, request: Request) -> dict:
    return _get(task_id, request).dump()


@router.post("/{task_id}/messages")
async def task_message(task_id: str, body: TaskMessageIn, request: Request) -> dict:
    """Steer a running task, or continue a finished one with a follow-up."""
    t = _get(task_id, request)
    text = body.content.strip()
    atts = allowed_attachments(body.attachments, current_user(request))
    if atts:
        # Copy first so the agent can read them as soon as it sees the message.
        paths = copy_attachments(atts, settings.workspace / task_id)
        text += "\n\n(Attached: " + ", ".join(paths or [a.name for a in atts]) + ")"
    mode = get_runtime().steer(task_id, text)
    store.log("info", "api", f"{t.id} {'instruction' if mode == 'queued' else 'follow-up'}: {text[:80]}", actor(request))
    return {"mode": mode, "task": t.dump()}


@router.post("/{task_id}/share")
def share(task_id: str, request: Request) -> dict:
    t = _get(task_id, request)
    if not t.share_token:
        t.share_token = secrets.token_urlsafe(12)
        store.save()
    return {"token": t.share_token, "path": f"/share/{t.share_token}"}


@router.delete("/{task_id}/share", status_code=204)
def unshare(task_id: str, request: Request) -> None:
    t = _get(task_id, request)
    t.share_token = None
    store.save()


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: str, request: Request) -> None:
    t = _get(task_id, request)
    get_runtime().stop(task_id)
    store.tasks.remove(t)
    store.save()


@router.post("/{task_id}/approve")
def approve(task_id: str, request: Request, body: ApprovalDecision | None = None) -> dict:
    t = _get(task_id, request)
    body = body or ApprovalDecision()
    if not get_runtime().decide(task_id, True, body.always_allow, body.payload):
        if t.status != "awaiting_approval":
            raise HTTPException(409, "Task is not awaiting approval")
        # Seed/demo task with no live run behind it: resolve locally.
        t.approval = None
        t.status = "running"
    return t.dump()


@router.post("/{task_id}/deny")
def deny(task_id: str, request: Request) -> dict:
    t = _get(task_id, request)
    if not get_runtime().decide(task_id, False):
        if t.status != "awaiting_approval":
            raise HTTPException(409, "Task is not awaiting approval")
        t.approval = None
        t.status = "failed"
    return t.dump()


@router.post("/{task_id}/retry", status_code=201)
async def retry(task_id: str, request: Request) -> dict:
    old = _get(task_id, request)
    if get_runtime().is_running(task_id):
        raise HTTPException(409, "Task is still running")
    model = next((m.id for m in store.models if m.name == old.model), old.model)
    body = TaskCreate(prompt=old.prompt, model=model, tags=old.tags, attachments=old.attachments or [])
    return new_task(body, current_user(request), actor(request), kind=old.kind).dump()


@router.post("/{task_id}/pause")
def pause(task_id: str, request: Request) -> dict:
    _get(task_id, request)
    if not get_runtime().pause(task_id):
        raise HTTPException(409, "Task is not running")
    return _get(task_id).dump()


@router.post("/{task_id}/resume")
def resume(task_id: str, request: Request) -> dict:
    _get(task_id, request)
    if not get_runtime().resume(task_id):
        raise HTTPException(409, "Task is not paused")
    return _get(task_id).dump()


@router.post("/{task_id}/stop")
def stop(task_id: str, request: Request) -> dict:
    _get(task_id, request)
    if not get_runtime().stop(task_id):
        raise HTTPException(409, "Task is not running")
    return _get(task_id).dump()


@router.get("/{task_id}/files/{path:path}")
def task_file(task_id: str, path: str, request: Request) -> FileResponse:
    _get(task_id, request)
    try:
        p = safe_path(settings.workspace / task_id, path)
    except ToolError as e:
        raise HTTPException(400, str(e)) from e
    if not p.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(p, filename=p.name)


async def _stream(request: Request, channel: str, first: list[str], flt=None):
    yield "retry: 3000\n\n"
    for frame in first:
        yield frame
    q = bus.open(channel)
    try:
        while not await request.is_disconnected():
            try:
                msg = await asyncio.wait_for(q.get(), timeout=HEARTBEAT)
            except TimeoutError:
                yield ": ping\n\n"
                continue
            if flt is None or flt(msg):
                yield sse(msg["event"], msg["data"])
    finally:
        bus.close(channel, q)


SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


@router.get("/{task_id}/stream")
async def stream_task(task_id: str, request: Request) -> StreamingResponse:
    t = _get(task_id, request)
    return StreamingResponse(_stream(request, f"task:{task_id}", [sse("task", t.dump())]), media_type="text/event-stream", headers=SSE_HEADERS)


events_router = APIRouter(tags=["events"], dependencies=[Depends(require_user)])


@events_router.get("/api/events")
async def stream_all(request: Request) -> StreamingResponse:
    """Global stream: task snapshots (event ``task``) and notifications (event ``notification``)."""
    user = current_user(request)
    flt = None if user is None else (lambda msg: msg["data"].get("owner") == user)
    return StreamingResponse(_stream(request, "*", [], flt), media_type="text/event-stream", headers=SSE_HEADERS)


# ---------------------------------------------------------------- public, read-only replays
share_router = APIRouter(prefix="/api/share", tags=["share"])


def _shared(token: str) -> Task:
    t = next((t for t in store.tasks if t.share_token and secrets.compare_digest(t.share_token, token)), None)
    if not t:
        raise HTTPException(404, "This share link is invalid or was revoked")
    return t


@share_router.get("/{token}")
def shared_task(token: str) -> dict:
    t = _shared(token)
    data = t.dump()
    for k in ("owner", "shareToken", "approval"):
        data.pop(k, None)
    return data


@share_router.get("/{token}/files/{path:path}")
def shared_file(token: str, path: str) -> FileResponse:
    t = _shared(token)
    try:
        p = safe_path(settings.workspace / t.id, path)
    except ToolError as e:
        raise HTTPException(400, str(e)) from e
    if not p.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(p, filename=p.name)
