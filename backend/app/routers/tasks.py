"""Tasks API + live SSE streams."""

from __future__ import annotations

import asyncio
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

from ..agent.runtime import get_runtime
from ..config import settings
from ..events import bus, sse
from ..schemas import ApprovalDecision, Task, TaskCreate
from ..store import store
from ..tools.base import ToolError, safe_path

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

HEARTBEAT = 15.0


def _get(task_id: str) -> Task:
    t = store.task(task_id)
    if not t:
        raise HTTPException(404, f"Task {task_id} not found")
    return t


@router.get("")
def list_tasks(status: str | None = None) -> list[dict]:
    return [t.dump() for t in store.tasks if not status or t.status == status]


@router.post("", status_code=201)
async def create_task(body: TaskCreate) -> dict:
    now = datetime.now().strftime("%H:%M")
    t = Task(
        id=store.next_task_id(),
        title="",
        prompt=body.prompt,
        status="queued",
        tags=body.tags,
        model=store.model_name(body.model),
        created_at=now,
        updated_at="just now",
        live=True,
    )
    store.tasks.insert(0, t)
    store.log("info", "api", f"task created: {body.prompt[:80]}", "Bashir")
    get_runtime().start(t)
    return t.dump()


@router.get("/{task_id}")
def get_task(task_id: str) -> dict:
    return _get(task_id).dump()


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: str) -> None:
    t = _get(task_id)
    get_runtime().stop(task_id)
    store.tasks.remove(t)
    store.save()


@router.post("/{task_id}/approve")
def approve(task_id: str, body: ApprovalDecision | None = None) -> dict:
    t = _get(task_id)
    body = body or ApprovalDecision()
    if not get_runtime().decide(task_id, True, body.always_allow, body.payload):
        if t.status != "awaiting_approval":
            raise HTTPException(409, "Task is not awaiting approval")
        # Seed/demo task with no live run behind it: resolve locally.
        t.approval = None
        t.status = "running"
    return t.dump()


@router.post("/{task_id}/deny")
def deny(task_id: str) -> dict:
    t = _get(task_id)
    if not get_runtime().decide(task_id, False):
        if t.status != "awaiting_approval":
            raise HTTPException(409, "Task is not awaiting approval")
        t.approval = None
        t.status = "failed"
    return t.dump()


@router.post("/{task_id}/retry", status_code=201)
async def retry(task_id: str) -> dict:
    old = _get(task_id)
    if get_runtime().is_running(task_id):
        raise HTTPException(409, "Task is still running")
    return await create_task(TaskCreate(prompt=old.prompt, model=old.model, tags=old.tags))


@router.post("/{task_id}/pause")
def pause(task_id: str) -> dict:
    if not get_runtime().pause(task_id):
        raise HTTPException(409, "Task is not running")
    return _get(task_id).dump()


@router.post("/{task_id}/resume")
def resume(task_id: str) -> dict:
    if not get_runtime().resume(task_id):
        raise HTTPException(409, "Task is not paused")
    return _get(task_id).dump()


@router.post("/{task_id}/stop")
def stop(task_id: str) -> dict:
    if not get_runtime().stop(task_id):
        raise HTTPException(409, "Task is not running")
    return _get(task_id).dump()


@router.get("/{task_id}/files/{path:path}")
def task_file(task_id: str, path: str) -> FileResponse:
    _get(task_id)
    try:
        p = safe_path(settings.workspace / task_id, path)
    except ToolError as e:
        raise HTTPException(400, str(e)) from e
    if not p.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(p, filename=p.name)


async def _stream(request: Request, channel: str, first: list[str]):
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
            yield sse(msg["event"], msg["data"])
    finally:
        bus.close(channel, q)


SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


@router.get("/{task_id}/stream")
async def stream_task(task_id: str, request: Request) -> StreamingResponse:
    t = _get(task_id)
    return StreamingResponse(_stream(request, f"task:{task_id}", [sse("task", t.dump())]), media_type="text/event-stream", headers=SSE_HEADERS)


events_router = APIRouter(tags=["events"])


@events_router.get("/api/events")
async def stream_all(request: Request) -> StreamingResponse:
    """Global stream: task snapshots (event ``task``) and notifications (event ``notification``)."""
    return StreamingResponse(_stream(request, "*", []), media_type="text/event-stream", headers=SSE_HEADERS)
