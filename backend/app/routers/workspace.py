"""Models & model connection, preferences, usage, tools, memory, notifications, logs, system."""

from __future__ import annotations

import platform
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from .. import auth
from ..agent.runtime import get_runtime
from ..auth import actor, current_user, require_user
from ..config import settings
from ..llm.provider import get_provider, llm_connection, make_provider, model_prices
from ..schemas import MemoryFact, MemoryFactIn, ToolUpdate
from ..store import store

router = APIRouter(prefix="/api", tags=["workspace"], dependencies=[Depends(require_user)])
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


PREF_KEYS = {"defaultModel", "modelConfig", "sitePermissions", "browser", "security", "general", "budget", "memorySettings"}


@router.get("/preferences")
def get_preferences() -> dict:
    return {k: v for k, v in store.preferences.items() if k in PREF_KEYS}


@router.put("/preferences")
def put_preferences(body: dict[str, Any]) -> dict:
    store.preferences.update({k: v for k, v in body.items() if k in PREF_KEYS})
    store.save()
    return get_preferences()


# ---------------------------------------------------------------- model connection (Settings → Models)
def _public_connection() -> dict:
    from ..llm.bedrock import PRESETS  # noqa: PLC0415

    c = llm_connection()
    stored = store.preferences.get("llm") or {}
    key = c["apiKey"]
    return {
        "kind": c["provider"],  # "openai" | "bedrock"
        "baseUrl": c["baseUrl"],
        "model": c["model"],
        "region": c["region"],
        "source": c["source"],  # "settings" | "env" | None (demo mode)
        "configured": c["configured"],
        "hasKey": bool(key),
        "keyHint": f"••••{key[-4:]}" if len(key) >= 8 else ("••••" if key else ""),
        "priceInput": model_prices()[0],
        "priceOutput": model_prices()[1],
        "customPrices": bool(stored.get("priceInput") or stored.get("priceOutput")),
        "provider": get_runtime().provider.name,
        "bedrockPresets": PRESETS,
    }


@router.get("/llm")
def get_llm() -> dict:
    return _public_connection()


@router.put("/llm")
def put_llm(body: dict[str, Any], request: Request) -> dict:
    """Save the connection. ``kind`` picks the provider; an omitted ``apiKey`` keeps the stored key
    (only while the provider kind stays the same). An empty ``baseUrl`` (OpenAI) or key (Bedrock) = demo/env."""
    cur = dict(store.preferences.get("llm") or {})
    kind = str(body.get("kind") or cur.get("provider") or "openai")
    if kind not in ("openai", "bedrock"):
        raise HTTPException(422, "kind must be openai or bedrock")
    if kind != cur.get("provider", "openai"):
        cur.pop("apiKey", None)  # never reuse a key across providers
    cur["provider"] = kind
    if "baseUrl" in body:
        cur["baseUrl"] = str(body["baseUrl"] or "").strip().rstrip("/")
    if "model" in body:
        cur["model"] = str(body["model"] or "").strip()
    if "region" in body:
        region = str(body["region"] or "").strip()
        if region and not re.fullmatch(r"[a-z]{2}(-gov)?-[a-z]+-\d", region):
            raise HTTPException(422, "Region looks wrong (e.g. us-east-1)")
        cur["region"] = region
    if body.get("apiKey") is not None:
        cur["apiKey"] = str(body["apiKey"]).strip()
    for k in ("priceInput", "priceOutput"):
        if body.get(k) is not None:
            cur[k] = float(body[k])
    if kind == "openai" and not cur.get("baseUrl"):
        cur.pop("apiKey", None)
    store.preferences["llm"] = cur
    get_runtime().provider = get_provider()  # new tasks use the new connection immediately
    where = f"Bedrock {cur.get('region') or settings.bedrock_region}" if kind == "bedrock" else (cur.get("baseUrl") or "demo")
    store.log("info", "models", f"model connection updated ({where} · {cur.get('model') or '-'})", actor(request))
    store.save()
    return _public_connection()


def _candidate(body: dict[str, Any]) -> dict[str, Any]:
    """Connection to test: posted values over saved ones (a missing key reuses the saved key of the same kind)."""
    c = llm_connection()
    kind = str(body.get("kind") or c["provider"])
    same = kind == c["provider"]
    key = body.get("apiKey") or (c["apiKey"] if same else "")
    if kind == "bedrock":
        return {
            "provider": "bedrock",
            "apiKey": key,
            "model": body.get("model") or (c["model"] if same else "") or settings.bedrock_model,
            "region": body.get("region") or (c["region"] if same else "") or settings.bedrock_region,
        }
    return {
        "provider": "openai",
        "baseUrl": str(body.get("baseUrl") or (c["baseUrl"] if same else "")).rstrip("/"),
        "apiKey": key,
        "model": body.get("model") or c["model"] or settings.llm_model,
    }


@router.post("/llm/test")
async def test_llm(body: dict[str, Any] | None = None) -> dict:
    """Verify a connection. Uses the posted values when given, otherwise the saved ones."""
    cand = _candidate(body or {})
    if cand["provider"] == "bedrock" and not cand["apiKey"]:
        return {"ok": False, "message": "Enter your Bedrock API key."}
    if cand["provider"] == "openai" and not cand["baseUrl"]:
        return {"ok": False, "message": "No base URL — Nexora is in demo mode."}
    started = time.monotonic()
    try:
        reply = await make_provider(cand, 0).ping()
    except Exception as e:  # noqa: BLE001 — report any failure to the UI
        return {"ok": False, "message": str(e).splitlines()[0][:400] or type(e).__name__}
    return {"ok": True, "message": f"{cand['model']} replied “{reply[:40]}” in {time.monotonic() - started:.1f}s"}


@router.post("/llm/models")
async def list_llm_models(body: dict[str, Any] | None = None) -> dict:
    """Bedrock: the models/inference profiles the key can list (falls back to presets in the UI)."""
    from ..llm.bedrock import BedrockProvider  # noqa: PLC0415

    cand = _candidate(body or {})
    if cand["provider"] != "bedrock" or not cand["apiKey"]:
        return {"models": [], "message": "Model listing is available for Amazon Bedrock with an API key."}
    try:
        models = await BedrockProvider(cand["apiKey"], cand["model"], cand["region"]).list_models()
    except Exception as e:  # noqa: BLE001
        return {"models": [], "message": str(e).splitlines()[0][:300]}
    return {"models": models, "message": f"{len(models)} models and inference profiles in {cand['region']}"}


@router.get("/usage")
def usage(request: Request) -> dict:
    month = datetime.now().strftime("%Y-%m")
    spend = store.preferences.get("spend") or {}
    if spend.get("month") != month:
        spend = {"month": month, "usd": 0.0, "tokens": 0}
    tasks = [t for t in store.visible(store.tasks, current_user(request)) if t.usage]
    top = sorted(tasks, key=lambda t: t.usage.cost if t.usage else 0, reverse=True)[:8]
    return {
        "month": month,
        "spendUsd": round(float(spend.get("usd", 0)), 4),
        "tokens": int(spend.get("tokens", 0)),
        "budget": store.preferences.get("budget") or {},
        "tasks": [{"id": t.id, "title": t.title, **(t.usage.dump() if t.usage else {})} for t in top],
    }


# ---------------------------------------------------------------- tools
@router.get("/tools")
def list_tools() -> list[dict]:
    return [t.dump() for t in store.tools]


@router.patch("/tools/{tool_id}")
def update_tool(tool_id: str, body: ToolUpdate, request: Request) -> dict:
    t = store.tool(tool_id)
    if not t:
        raise HTTPException(404, "Tool not found")
    if body.permission is not None:
        t.permission = body.permission
    if body.enabled is not None:
        t.enabled = body.enabled
    store.log("info", "policy", f"{t.name}: permission={t.permission} enabled={t.enabled}", actor(request))
    store.save()
    return t.dump()


@router.get("/tool-runs")
def tool_runs(request: Request, limit: int = 100) -> list[dict]:
    user = current_user(request)
    runs = store.tool_runs if user is None else [r for r in store.tool_runs if (t := store.task(r.task)) and t.owner == user]
    return [r.dump() for r in runs[:limit]]


# ---------------------------------------------------------------- memory
def _fact(fact_id: str, request: Request) -> MemoryFact:
    m = next((m for m in store.memory if m.id == fact_id), None)
    if not m or not store.owned(m, current_user(request)):
        raise HTTPException(404, "Memory not found")
    return m


@router.get("/memory")
def list_memory(request: Request) -> list[dict]:
    return [m.dump() for m in store.visible(store.memory, current_user(request))]


@router.post("/memory", status_code=201)
def add_memory(body: MemoryFactIn, request: Request) -> dict:
    m = MemoryFact(
        id=store.next_id("mf"),
        text=body.text,
        category=body.category,
        scope=body.scope,
        enabled=body.enabled,
        source="Added manually",
        confidence=1.0,
        updated="just now",
        owner=current_user(request),
    )
    store.memory.insert(0, m)
    store.save()
    return m.dump()


@router.put("/memory/{fact_id}")
def update_memory(fact_id: str, body: MemoryFactIn, request: Request) -> dict:
    m = _fact(fact_id, request)
    m.text, m.category, m.scope, m.enabled, m.updated = body.text, body.category, body.scope, body.enabled, "just now"
    store.save()
    return m.dump()


@router.delete("/memory/{fact_id}", status_code=204)
def delete_memory(fact_id: str, request: Request) -> None:
    store.memory.remove(_fact(fact_id, request))
    store.save()


# ---------------------------------------------------------------- notifications & logs
@router.get("/notifications")
def notifications(request: Request) -> list[dict]:
    return [n.dump() for n in store.visible(store.notifications, current_user(request))]


@router.post("/notifications/read-all")
def read_all(request: Request) -> dict:
    for n in store.visible(store.notifications, current_user(request)):
        n.read = True
    return {"ok": True}


@router.get("/logs")
def logs(request: Request, level: str | None = None, limit: int = 200) -> list[dict]:
    # With accounts on, each user only sees their own entries (the audit trail is shared server-side).
    me = actor(request) if current_user(request) else None
    return [entry.dump() for entry in store.logs if (not level or entry.level == level) and (me is None or entry.actor == me)][:limit]


# ---------------------------------------------------------------- dashboard & global search
def _dir_bytes(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.exists() else 0


@router.get("/dashboard")
def dashboard(request: Request) -> dict:
    """Numbers for the home screen, scoped to the signed-in user."""
    user = current_user(request)
    rt = get_runtime()
    mine = store.visible(store.tasks, user)
    ws = settings.workspace
    if user is None:
        storage = _dir_bytes(ws)
    else:
        uploads = {f.id.split(":", 1)[1].split("/", 1)[0] for f in store.visible(store.files, user) if f.id.startswith("upload:")}
        storage = sum(_dir_bytes(ws / t.id) for t in mine) + sum(_dir_bytes(ws / "_uploads" / u) for u in uploads)
        storage += sum(_dir_bytes(ws / "projects" / p["id"]) for p in store.visible(store.projects, user))
    me = actor(request) if user else None
    files = [f for f in store.visible(store.files, user) if ":" in f.id]
    return {
        "usage": usage(request),
        "storageBytes": storage,
        "sandboxes": {
            "running": sum(rt.is_running(t.id) for t in mine),
            "waiting": sum(t.status == "awaiting_approval" for t in mine),
            "mode": settings.sandbox,
        },
        "counts": {
            "tasks": len(mine),
            "completed": sum(t.status == "completed" for t in mine),
            "failed": sum(t.status == "failed" for t in mine),
            "files": len(files),
            "projects": len(store.visible(store.projects, user)),
            "automations": len(store.visible(store.automations, user)),
            "knowledge": len(store.visible(store.knowledge_sources, user)),
        },
        "activity": [e.dump() for e in store.logs if me is None or e.actor == me][:6],
        "recentFiles": [{**f.dump(), "stored": True} for f in files[:4]],
    }


@router.get("/search")
def search(q: str, request: Request, limit: int = 30) -> dict:
    """Global search across tasks, chats, files, projects, automations, memory and the knowledge base."""
    from ..knowledge import allowed_sources, get_index  # noqa: PLC0415

    user = current_user(request)
    needle = q.strip().lower()
    if len(needle) < 2:
        return {"results": []}
    out: list[dict[str, Any]] = []

    def add(kind: str, id_: str, title: str, sub: str, to: str) -> None:
        out.append({"kind": kind, "id": id_, "title": title, "sub": sub, "to": to})

    for t in store.visible(store.tasks, user):
        if needle in t.title.lower() or needle in t.prompt.lower() or needle == t.id.lower():
            add("task", t.id, t.title, f"{t.id} · {t.status.replace('_', ' ')}", f"/tasks/{t.id}")
    for c in store.visible(store.conversations, user):
        hit = needle in c.title.lower() or any(needle in (m.content or "").lower() for m in c.messages)
        if hit:
            add("chat", c.id, c.title, f"Chat · {c.updated_at}", f"/chat/{c.id}")
    for f in store.visible(store.files, user):
        if needle in f.name.lower():
            add("file", f.id, f.name, f"{f.source} · {f.size}", f"/files?f={f.id}")
    for p in store.visible(store.projects, user):
        if needle in p["name"].lower() or needle in str(p.get("description", "")).lower():
            add("project", p["id"], p["name"], p.get("description") or "Project", f"/projects/{p['id']}")
    for a in store.visible(store.automations, user):
        if needle in str(a.get("name", "")).lower():
            add("automation", a["id"], a["name"], a.get("trigger", ""), f"/automations/{a['id']}")
    for m in store.visible(store.memory, user):
        if needle in m.text.lower():
            add("memory", m.id, m.text[:90], f"Memory · {m.category}", "/memory/facts")
    seen: set[str] = set()
    for h in get_index().search(q, k=8, allowed=allowed_sources(user)):
        if h.source_id in seen:
            continue
        seen.add(h.source_id)
        add("knowledge", f"{h.source_id}#{h.chunk}", h.source, h.text[:120].replace("\n", " "), "/memory/knowledge")
    return {"results": out[:limit]}


# ---------------------------------------------------------------- system (public: health, auth config)
public = APIRouter(prefix="/api", tags=["system"])


@public.get("/health")
def health() -> dict:
    rt = get_runtime()
    c = llm_connection()
    return {
        "status": "ok",
        "provider": rt.provider.name,
        "llm": {"configured": c["configured"], "kind": c["provider"], "model": c["model"] or None},
        "auth": settings.auth,
        "uptime": round(time.time() - STARTED),
    }


@public.get("/auth/config")
def auth_config() -> dict:
    """Public settings the frontend needs to show the sign-in screen (no build-time env required)."""
    if not auth.enabled():
        return {"mode": "none"}
    return {"mode": "supabase", "supabaseUrl": settings.supabase_url, "anonKey": settings.supabase_anon_key}


@router.get("/diagnostics")
def diagnostics() -> dict:
    from ..browser import get_browser  # noqa: PLC0415

    rt = get_runtime()
    ws = settings.workspace
    c = llm_connection()
    b = get_browser()
    used = sum(p.stat().st_size for p in ws.rglob("*") if p.is_file()) if ws.exists() else 0
    return {
        "services": [
            {"name": "API", "status": "operational"},
            {"name": "Agent runtime", "status": "operational", "detail": f"{sum(rt.is_running(t.id) for t in store.tasks)} active run(s)"},
            {
                "name": "LLM provider",
                "status": "operational" if c["configured"] else "degraded",
                "detail": (f"Amazon Bedrock · {c['region']} · {c['model']}" if c["provider"] == "bedrock" else c["model"])
                if c["configured"]
                else "demo mode — no model configured",
            },
            {"name": "Web search", "status": "operational", "detail": "SearXNG" if settings.search_url else "DuckDuckGo (default)"},
            {"name": "Browser", "status": "operational" if b.enabled else "degraded", "detail": b.unavailable_reason or "Playwright · Chromium"},
            {
                "name": "Code sandbox",
                "status": "operational",
                "detail": "Docker containers" if settings.sandbox == "docker" else "local subprocess (not isolated)",
            },
            {"name": "Persistence", "status": "operational", "detail": "Postgres" if settings.database_url else "JSON file"},
        ],
        "system": {"python": sys.version.split()[0], "platform": platform.platform(), "workspace": str(ws), "workspaceBytes": used},
    }
