"""Everything else the UI reads: models, files, tools, memory, notifications, logs, research, system."""

from __future__ import annotations

import os
import platform
import sys
import time
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..agent.runtime import get_runtime
from ..config import settings
from ..schemas import MemoryFact, MemoryFactIn, ToolUpdate
from ..store import store
from ..tools.base import ToolError, safe_path

router = APIRouter(prefix="/api", tags=["workspace"])
STARTED = time.time()


# ---------------------------------------------------------------- models & preferences
@router.get("/models")
def list_models() -> list[dict]:
    return [m.dump() for m in store.models]


@router.patch("/models/{model_id}")
def update_model(model_id: str, body: dict[str, Any]) -> dict:
    m = next((m for m in store.models if m.id == model_id), None)
    if not m:
        raise HTTPException(404, "Model not found")
    if "enabled" in body:
        m.enabled = bool(body["enabled"])
    store.save()
    return m.dump()


@router.get("/preferences")
def get_preferences() -> dict:
    return store.preferences


@router.put("/preferences")
def put_preferences(body: dict[str, Any]) -> dict:
    store.preferences.update(body)
    store.save()
    return store.preferences


# ---------------------------------------------------------------- files
@router.get("/files")
def list_files() -> list[dict]:
    return [f.dump() for f in store.files]


@router.get("/files/{file_id}/content")
def file_content(file_id: str) -> FileResponse:
    """Agent-generated files (id ``NX-148:report.md``) are served from the task workspace."""
    if ":" not in file_id:
        raise HTTPException(404, "Demo file has no stored content")
    task_id, rel = file_id.split(":", 1)
    try:
        p = safe_path(settings.workspace / task_id, rel)
    except ToolError as e:
        raise HTTPException(400, str(e)) from e
    if not p.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(p, filename=p.name)


# ---------------------------------------------------------------- tools
@router.get("/tools")
def list_tools() -> list[dict]:
    return [t.dump() for t in store.tools]


@router.patch("/tools/{tool_id}")
def update_tool(tool_id: str, body: ToolUpdate) -> dict:
    t = store.tool(tool_id)
    if not t:
        raise HTTPException(404, "Tool not found")
    if body.permission is not None:
        t.permission = body.permission
    if body.enabled is not None:
        t.enabled = body.enabled
    store.log("info", "policy", f"{t.name}: permission={t.permission} enabled={t.enabled}", "Bashir")
    store.save()
    return t.dump()


@router.get("/tool-runs")
def tool_runs(limit: int = 100) -> list[dict]:
    return [r.dump() for r in store.tool_runs[:limit]]


# ---------------------------------------------------------------- memory
@router.get("/memory")
def list_memory() -> list[dict]:
    return [m.dump() for m in store.memory]


@router.post("/memory", status_code=201)
def add_memory(body: MemoryFactIn) -> dict:
    m = MemoryFact(
        id=store.next_id("mf"),
        text=body.text,
        category=body.category,
        scope=body.scope,
        enabled=body.enabled,
        source="Added manually",
        confidence=1.0,
        updated="just now",
    )
    store.memory.insert(0, m)
    store.save()
    return m.dump()


@router.put("/memory/{fact_id}")
def update_memory(fact_id: str, body: MemoryFactIn) -> dict:
    m = next((m for m in store.memory if m.id == fact_id), None)
    if not m:
        raise HTTPException(404, "Memory not found")
    m.text, m.category, m.scope, m.enabled, m.updated = body.text, body.category, body.scope, body.enabled, "just now"
    store.save()
    return m.dump()


@router.delete("/memory/{fact_id}", status_code=204)
def delete_memory(fact_id: str) -> None:
    m = next((m for m in store.memory if m.id == fact_id), None)
    if not m:
        raise HTTPException(404, "Memory not found")
    store.memory.remove(m)
    store.save()


@router.get("/knowledge")
def knowledge() -> list[dict]:
    return store.knowledge_sources


# ---------------------------------------------------------------- notifications & logs
@router.get("/notifications")
def notifications() -> list[dict]:
    return [n.dump() for n in store.notifications]


@router.post("/notifications/read-all")
def read_all() -> dict:
    for n in store.notifications:
        n.read = True
    return {"ok": True}


@router.get("/logs")
def logs(level: str | None = None, limit: int = 200) -> list[dict]:
    return [entry.dump() for entry in store.logs if not level or entry.level == level][:limit]


# ---------------------------------------------------------------- research, automations, projects (read models)
@router.get("/research")
def research() -> dict:
    return {"history": store.research_history, "report": store.research_report, "citations": store.citations}


@router.get("/automations")
def automations() -> list[dict]:
    return store.automations


@router.patch("/automations/{aid}")
def update_automation(aid: str, body: dict[str, Any]) -> dict:
    a = next((a for a in store.automations if a.get("id") == aid), None)
    if not a:
        raise HTTPException(404, "Automation not found")
    if "enabled" in body:
        a["enabled"] = bool(body["enabled"])
    store.save()
    return a


@router.get("/projects")
def projects() -> list[dict]:
    return store.projects


# ---------------------------------------------------------------- system
@router.get("/health")
def health() -> dict:
    rt = get_runtime()
    return {
        "status": "ok",
        "provider": rt.provider.name,
        "llm": {"configured": settings.llm_enabled, "model": settings.llm_model if settings.llm_enabled else None},
        "uptime": round(time.time() - STARTED),
    }


@router.get("/diagnostics")
def diagnostics() -> dict:
    rt = get_runtime()
    ws = settings.workspace
    search = os.environ.get("NEXORA_SEARCH_URL")
    used = sum(p.stat().st_size for p in ws.rglob("*") if p.is_file()) if ws.exists() else 0
    return {
        "services": [
            {"name": "API", "status": "operational"},
            {"name": "Agent runtime", "status": "operational", "detail": f"{sum(rt.is_running(t.id) for t in store.tasks)} active run(s)"},
            {
                "name": "LLM provider",
                "status": "operational" if settings.llm_enabled else "degraded",
                "detail": settings.llm_model if settings.llm_enabled else "demo mode — no model configured",
            },
            {"name": "Web search", "status": "operational" if search else "degraded", "detail": "SearXNG" if search else "not configured"},
        ],
        "system": {"python": sys.version.split()[0], "platform": platform.platform(), "workspace": str(ws), "workspaceBytes": used},
    }
