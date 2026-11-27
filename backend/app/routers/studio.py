"""Research runs, projects (real folders + terminal), automations, and the manual Browser workspace."""

from __future__ import annotations

import base64
import difflib
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from ..auth import actor, current_user, require_user
from ..automations import compose_prompt, refresh_next, run_automation, sync_status
from ..browser import BrowserError, BrowserUnavailable, get_browser, site_access
from ..config import settings
from ..files import projects_root
from ..schemas import TaskCreate
from ..store import store
from ..tools.base import ToolContext, ToolError, human_size, safe_path
from ..tools.builtin import _exec
from .tasks import new_task

router = APIRouter(prefix="/api", tags=["studio"], dependencies=[Depends(require_user)])


# ---------------------------------------------------------------- research
RESEARCH_PROMPT = (
    "Research: {q}\n\n"
    "Search the web, open and read the most relevant sources (use the browser for pages that need it), then write a "
    "well-structured Markdown report to report.md. Cite sources inline with numbers like [1], [2] that match the order "
    "in which you read them, and end with a Sources list. Depth: {depth}."
)


@router.post("/research", status_code=201)
async def start_research(body: dict[str, Any], request: Request) -> dict:
    q = str(body.get("query", "")).strip()
    if not q:
        raise HTTPException(422, "Empty query")
    depth = str(body.get("depth", "standard"))
    prompt = RESEARCH_PROMPT.format(q=q, depth=depth)
    t = new_task(
        TaskCreate(prompt=prompt, model=str(body.get("model") or "nexora-pro"), tags=["Research"]), current_user(request), actor(request), kind="research"
    )
    t.title = q[:80]
    return t.dump()


@router.get("/research")
def research(request: Request) -> dict:
    runs = [t for t in store.visible(store.tasks, current_user(request)) if t.kind == "research"]
    return {
        "runs": [t.dump() for t in runs],
        # Sample report shipped with the demo data (clearly labelled in the UI).
        "sample": {"history": store.research_history, "report": store.research_report, "citations": store.citations},
    }


# ---------------------------------------------------------------- projects
STARTERS: dict[str, dict[str, str]] = {
    "Python": {
        "README.md": "# {name}\n\n{description}\n\nRun `python main.py` in the terminal below.\n",
        "main.py": 'def main() -> None:\n    print("Hello from {name}!")\n\n\nif __name__ == "__main__":\n    main()\n',
        "requirements.txt": "",
    },
    "TypeScript": {
        "README.md": "# {name}\n\n{description}\n",
        "src/index.ts": "export function greet(name: string): string {{\n  return `Hello, ${{name}}!`\n}}\n\nconsole.log(greet('{name}'))\n",
        "package.json": '{{\n  "name": "{name}",\n  "private": true,\n  "type": "module"\n}}\n',
    },
}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "dist"}


def _project(pid: str, request: Request) -> dict[str, Any]:
    p = next((p for p in store.projects if p.get("id") == pid), None)
    if not p or not store.owned(p, current_user(request)):
        raise HTTPException(404, "Project not found")
    _ensure_folder(p)
    return p


def _ensure_folder(p: dict[str, Any]) -> None:
    root = projects_root() / p["id"]
    if root.exists():
        return
    root.mkdir(parents=True)
    for rel, body in STARTERS.get(p.get("lang", "Python"), STARTERS["Python"]).items():
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body.format(name=p.get("name", p["id"]), description=p.get("description", "")))


def _stats(p: dict[str, Any]) -> dict[str, Any]:
    root = projects_root() / p["id"]
    files = [f for f in root.rglob("*") if f.is_file() and not SKIP_DIRS & set(f.relative_to(root).parts)] if root.exists() else []
    return {**{k: v for k, v in p.items() if k != "owner"}, "files": len(files)}


@router.get("/projects")
def projects(request: Request) -> list[dict]:
    mine = store.visible(store.projects, current_user(request))
    for p in mine:
        _ensure_folder(p)
    return [_stats(p) for p in mine]


@router.post("/projects", status_code=201)
def create_project(body: dict[str, Any], request: Request) -> dict:
    name = re.sub(r"[^a-z0-9-]+", "-", str(body.get("name", "")).strip().lower()).strip("-")[:48]
    if not name:
        raise HTTPException(422, "Name required")
    if any(p["id"] == name for p in store.projects):
        raise HTTPException(409, "A project with that name exists")
    p = {
        "id": name,
        "name": name,
        "description": str(body.get("description", ""))[:200],
        "lang": body.get("lang") if body.get("lang") in STARTERS else "Python",
        "updated": "just now",
        "status": "idle",
        "owner": current_user(request),
    }
    store.projects.insert(0, p)
    _ensure_folder(p)
    store.log("info", "projects", f"project {name} created", actor(request))
    store.save()
    return _stats(p)


@router.get("/projects/{pid}/tree")
def project_tree(pid: str, request: Request) -> list[dict]:
    _project(pid, request)
    root = projects_root() / pid
    out = []
    for f in sorted(root.rglob("*")):
        rel = f.relative_to(root)
        if SKIP_DIRS & set(rel.parts):
            continue
        out.append({"path": str(rel), "dir": f.is_dir(), "size": human_size(f.stat().st_size) if f.is_file() else None})
        if len(out) >= 2000:
            break
    return out


@router.get("/projects/{pid}/files/{path:path}")
def read_project_file(pid: str, path: str, request: Request) -> dict:
    _project(pid, request)
    try:
        f = safe_path(projects_root() / pid, path)
    except ToolError as e:
        raise HTTPException(400, str(e)) from e
    if not f.is_file():
        raise HTTPException(404, "File not found")
    if f.stat().st_size > 1_000_000:
        raise HTTPException(413, "File too large to edit here")
    raw = f.read_bytes()
    if b"\x00" in raw[:4096]:
        raise HTTPException(415, "Binary file")
    return {"path": path, "content": raw.decode("utf-8", errors="replace")}


@router.put("/projects/{pid}/files/{path:path}")
def write_project_file(pid: str, path: str, body: dict[str, Any], request: Request) -> dict:
    p = _project(pid, request)
    try:
        f = safe_path(projects_root() / pid, path)
    except ToolError as e:
        raise HTTPException(400, str(e)) from e
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(str(body.get("content", "")), encoding="utf-8")
    p["updated"] = "just now"
    return {"path": path, "size": human_size(f.stat().st_size)}


@router.delete("/projects/{pid}/files/{path:path}", status_code=204)
def delete_project_file(pid: str, path: str, request: Request) -> None:
    _project(pid, request)
    try:
        f = safe_path(projects_root() / pid, path)
    except ToolError as e:
        raise HTTPException(400, str(e)) from e
    if f == (projects_root() / pid).resolve():
        raise HTTPException(400, "Refusing to delete the project root")
    if f.is_dir():
        shutil.rmtree(f)
    elif f.exists():
        f.unlink()


@router.post("/projects/{pid}/exec")
async def project_exec(pid: str, body: dict[str, Any], request: Request) -> dict:
    """Run a command typed by the user in the project terminal (same sandbox as the agent's shell tool)."""
    p = _project(pid, request)
    command = str(body.get("command", "")).strip()
    if not command:
        raise HTTPException(422, "Empty command")
    ctx = ToolContext(task_id=pid, workdir=projects_root() / pid)
    cmd = [sys.executable, "-c", command[len("python -c ") :]] if command.startswith("python -c ") else ["/bin/sh", "-c", command]
    try:
        rc, out = await _exec(cmd, ctx, settings.python_timeout)
    except ToolError as e:
        return {"code": 124, "output": str(e)}
    p["status"] = "idle" if rc == 0 else "error"
    p["updated"] = "just now"
    store.log("info", "terminal", f"{pid}$ {command[:80]} → {rc}", actor(request))
    return {"code": rc, "output": out}


@router.post("/projects/{pid}/agent", status_code=201)
async def project_agent(pid: str, body: dict[str, Any], request: Request) -> dict:
    """Ask the agent to work on the project: files are copied into the task workspace and results land in the task."""
    p = _project(pid, request)
    instruction = str(body.get("prompt", "")).strip()
    if not instruction:
        raise HTTPException(422, "Empty prompt")
    t = new_task(
        TaskCreate(prompt=f"Project {p['name']} ({p.get('lang', '')}) is in the folder project/ of your workspace.\n\n{instruction}", tags=["Code"]),
        current_user(request),
        actor(request),
    )
    shutil.copytree(projects_root() / pid, settings.workspace / t.id / "project", dirs_exist_ok=True, ignore=shutil.ignore_patterns(*SKIP_DIRS))
    return t.dump()


def _agent_copy(pid: str, task_id: str, request: Request) -> Path:
    _project(pid, request)
    t = store.task(task_id)
    user = current_user(request)
    if not t or (user is not None and t.owner != user):
        raise HTTPException(404, "Task not found")
    return settings.workspace / task_id / "project"


def _changed(pid: str, src: Path) -> list[tuple[str, str, Path]]:
    """Files the agent added (A) or modified (M) in its copy of the project."""
    dst = projects_root() / pid
    out: list[tuple[str, str, Path]] = []
    if not src.is_dir():
        return out
    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if not f.is_file() or SKIP_DIRS & set(rel.parts):
            continue
        other = dst / rel
        if not other.exists():
            out.append((str(rel), "A", f))
        elif other.read_bytes() != f.read_bytes():
            out.append((str(rel), "M", f))
    return out


@router.get("/projects/{pid}/changes/{task_id}")
def project_changes(pid: str, task_id: str, request: Request) -> dict:
    """Unified diffs between the project and the agent's working copy (``workspace/<task>/project``)."""
    src = _agent_copy(pid, task_id, request)
    dst = projects_root() / pid
    changes = []
    for rel, status, f in _changed(pid, src)[:50]:
        new = f.read_bytes()
        old = (dst / rel).read_bytes() if status == "M" else b""
        if b"\x00" in new[:4096] or b"\x00" in old[:4096]:
            changes.append({"path": rel, "status": status, "binary": True, "diff": "", "added": 0, "removed": 0})
            continue
        lines = list(
            difflib.unified_diff(
                old.decode("utf-8", "replace").splitlines(), new.decode("utf-8", "replace").splitlines(), f"a/{rel}", f"b/{rel}", n=2, lineterm=""
            )
        )
        added = sum(1 for x in lines if x.startswith("+") and not x.startswith("+++"))
        removed = sum(1 for x in lines if x.startswith("-") and not x.startswith("---"))
        changes.append({"path": rel, "status": status, "binary": False, "diff": "\n".join(lines[:600]), "added": added, "removed": removed})
    return {"changes": changes}


@router.post("/projects/{pid}/apply/{task_id}")
def apply_changes(pid: str, task_id: str, body: dict[str, Any], request: Request) -> dict:
    """Copy the agent's added/modified files into the project. ``paths`` limits it to some files."""
    src = _agent_copy(pid, task_id, request)
    only = set(body.get("paths") or [])
    root = projects_root() / pid
    applied = []
    for rel, _status, f in _changed(pid, src):
        if only and rel not in only:
            continue
        try:
            dest = safe_path(root, rel)
        except ToolError:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dest)
        applied.append(rel)
    p = _project(pid, request)
    p["updated"] = "just now"
    store.log("info", "projects", f"{pid}: applied {len(applied)} file(s) from {task_id}", actor(request))
    store.save()
    return {"applied": applied}


# ---------------------------------------------------------------- automations
DEFAULT_STEPS = [
    {"id": "n2", "kind": "agent", "title": "Do the work", "prompt": "", "tools": ["Browser", "Python"], "approval": False},
]


def _automation(aid: str, request: Request | None = None) -> dict[str, Any]:
    a = next((a for a in store.automations if a.get("id") == aid), None)
    if not a or (request is not None and not store.owned(a, current_user(request))):
        raise HTTPException(404, "Automation not found")
    return a


def _public(a: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in a.items() if k != "owner"}
    out["prompt"] = compose_prompt(a)
    out.setdefault("steps", [])
    out.setdefault("history", [])
    return out


@router.get("/automations")
def automations(request: Request) -> list[dict]:
    sync_status()
    return [_public(a) for a in store.visible(store.automations, current_user(request))]


@router.get("/automations/{aid}")
def automation(aid: str, request: Request) -> dict:
    sync_status()
    return _public(_automation(aid, request))


@router.post("/automations", status_code=201)
def create_automation(body: dict[str, Any], request: Request) -> dict:
    a = {
        "id": store.next_id("au"),
        "name": str(body.get("name") or "Untitled automation")[:80],
        "trigger": str(body.get("trigger") or "Every Monday 09:00"),
        "enabled": bool(body.get("enabled", True)),
        "steps": body.get("steps") or DEFAULT_STEPS,
        "runs": 0,
        "lastRun": "never",
        "history": [],
        "owner": current_user(request),
    }
    refresh_next(a)
    store.automations.insert(0, a)
    store.save()
    return _public(a)


@router.put("/automations/{aid}")
@router.patch("/automations/{aid}")
def update_automation(aid: str, body: dict[str, Any], request: Request) -> dict:
    a = _automation(aid, request)
    for k in ("name", "trigger", "enabled", "steps"):
        if k in body:
            a[k] = body[k]
    refresh_next(a)
    store.save()
    return _public(a)


@router.delete("/automations/{aid}", status_code=204)
def delete_automation(aid: str, request: Request) -> None:
    store.automations.remove(_automation(aid, request))
    store.save()


@router.post("/automations/{aid}/run", status_code=201)
async def run_now(aid: str, request: Request) -> dict:
    a = _automation(aid, request)
    t = run_automation(a, current_user(request))
    store.save()
    return {"automation": _public(a), "task": t.dump()}


# ---------------------------------------------------------------- manual browser (Browser workspace)
def _shot(snap: Any) -> dict[str, Any]:
    return {
        "url": snap.url,
        "title": snap.title,
        "image": "data:image/jpeg;base64," + base64.b64encode(snap.png).decode(),
        "elements": snap.elements,
        "at": datetime.now().strftime("%H:%M:%S"),
    }


@router.get("/browser/status")
def browser_status() -> dict:
    b = get_browser()
    return {"enabled": b.enabled, "reason": b.unavailable_reason}


@router.post("/browser/{sid}/{action}")
async def browser_action(sid: str, action: str, body: dict[str, Any], request: Request) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", sid):
        raise HTTPException(400, "Bad session id")
    sid = f"manual-{current_user(request) or 'local'}-{sid}"
    b = get_browser()
    try:
        if action == "open":
            url = str(body.get("url", "")).strip()
            full = url if "://" in url else "https://" + url
            if site_access(full) == "block":
                raise HTTPException(403, "Blocked by Settings → Browser permissions")
            snap = await b.open(sid, url)
        elif action == "click":
            snap = await b.click(sid, index=body.get("index"), x=body.get("x"), y=body.get("y"))
        elif action == "type":
            snap = await b.type(sid, str(body.get("text", "")), index=body.get("index"), submit=bool(body.get("submit")))
        elif action == "scroll":
            snap = await b.scroll(sid, str(body.get("direction", "down")))
        elif action == "back":
            snap = await b.back(sid)
        elif action == "forward":
            snap = await b.forward(sid)
        elif action == "key":
            snap = await b.press(sid, str(body.get("key", "")))
        elif action == "snapshot":
            snap = await b.snapshot(sid)
        elif action == "close":
            await b.close(sid)
            return {"closed": True}
        else:
            raise HTTPException(404, "Unknown action")
    except BrowserUnavailable as e:
        raise HTTPException(503, str(e)) from e
    except BrowserError as e:
        raise HTTPException(422, str(e)) from e
    return _shot(snap)
