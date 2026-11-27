"""Automations: saved multi-step workflows that run as agent tasks, on a schedule or on demand.

An automation is stored as a plain dict (it round-trips through the editor unchanged)::

    {"id", "name", "enabled", "trigger": "Every Monday 09:00",
     "steps": [{"id", "kind": "agent"|"condition"|"action", "title", "prompt", "tools", "approval"}],
     "runs", "lastRun", "next", "history": ["success", ...], "lastTask"}

Time-based triggers are parsed from the trigger text ("Every Monday 09:00", "Weekdays 08:45",
"Daily 18:00", "Every hour", "Every 15 minutes"). Event triggers ("New email …", "File added …")
need an integration that isn't connected, so those automations only run with **Run now**.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta
from typing import Any

from .store import store

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
TICK_SECONDS = 30


def parse_trigger(text: str) -> dict[str, Any]:
    t = text.strip().lower()
    hm = re.search(r"(\d{1,2}):(\d{2})", t)
    hour, minute = (int(hm.group(1)), int(hm.group(2))) if hm else (9, 0)
    if m := re.search(r"every\s+(\d+)\s*(minute|min|hour)", t):
        n = int(m.group(1)) * (60 if m.group(2).startswith("hour") else 1)
        return {"type": "interval", "minutes": max(5, n)}
    if re.search(r"every\s+hour|hourly", t):
        return {"type": "interval", "minutes": 60}
    if "weekday" in t:
        return {"type": "weekly", "days": [0, 1, 2, 3, 4], "hour": hour, "minute": minute}
    days = [i for i, d in enumerate(DAYS) if d in t or re.search(rf"\b{d[:3]}\b", t)]
    if days:
        return {"type": "weekly", "days": days, "hour": hour, "minute": minute}
    if "daily" in t or "every day" in t or (hm and t.startswith(("at ", "every"))):
        return {"type": "weekly", "days": list(range(7)), "hour": hour, "minute": minute}
    return {"type": "event"}


def next_run(schedule: dict[str, Any], after: datetime) -> datetime | None:
    if schedule["type"] == "interval":
        return after + timedelta(minutes=schedule["minutes"])
    if schedule["type"] == "weekly":
        base = after.replace(hour=schedule["hour"], minute=schedule["minute"], second=0, microsecond=0)
        for add in range(8):
            cand = base + timedelta(days=add)
            if cand > after and cand.weekday() in schedule["days"]:
                return cand
    return None


def label_next(when: datetime | None, enabled: bool) -> str:
    if not enabled:
        return "Paused"
    if when is None:
        return "On event"
    return when.strftime("Today %H:%M") if when.date() == datetime.now().date() else when.strftime("%a %H:%M")


def compose_prompt(a: dict[str, Any]) -> str:
    """Turn the workflow into one agent task."""
    lines = [f"Automation: {a.get('name', 'Untitled')}", "", "Carry out this workflow in order:"]
    for i, s in enumerate(a.get("steps") or [], 1):
        kind = s.get("kind", "agent")
        title = s.get("title", "")
        body = (s.get("prompt") or "").strip()
        if kind == "condition":
            lines.append(f"{i}. Check the condition: {title}. Only continue with the following action steps if it holds; otherwise stop and report why.")
        elif kind == "action":
            lines.append(f"{i}. Action: {title}." + (" This needs the user's approval." if s.get("approval") else "") + (f" {body}" if body else ""))
        else:
            tools = ", ".join(s.get("tools") or [])
            lines.append(f"{i}. {title}." + (f" {body}" if body else "") + (f" (Tools: {tools})" if tools else ""))
    if len(lines) == 3:
        lines.append("1. " + (a.get("name") or "Run the automation"))
    lines += ["", "Write the deliverables to files and finish with a short summary."]
    return "\n".join(lines)


def run_automation(a: dict[str, Any], owner: str | None = None, reason: str = "manual") -> Any:
    from .routers.tasks import new_task  # noqa: PLC0415 — avoid import cycle
    from .schemas import TaskCreate  # noqa: PLC0415

    t = new_task(
        TaskCreate(prompt=compose_prompt(a), tags=["Automation"]),
        owner,
        "scheduler" if reason == "schedule" else "Bashir",
        kind="automation",
        automation_id=a["id"],
    )
    t.title = a.get("name") or t.title
    a["runs"] = int(a.get("runs", 0)) + 1
    a["lastTask"] = t.id
    a["lastRun"] = "running"
    store.log("info", "scheduler", f"automation '{a.get('name')}' started ({reason}) → {t.id}", "scheduler" if reason == "schedule" else "Bashir")
    return t


def sync_status() -> None:
    """Fold finished automation tasks back into run history."""
    for a in store.automations:
        tid = a.get("lastTask")
        if not tid or a.get("lastRun") != "running":
            continue
        t = store.task(tid)
        if t and t.status in ("completed", "failed"):
            a["lastRun"] = "success" if t.status == "completed" else "failed"
            a["history"] = ([*a.get("history", []), a["lastRun"]])[-30:]
            store.save()


def refresh_next(a: dict[str, Any], now: datetime | None = None) -> None:
    now = now or datetime.now()
    sched = parse_trigger(str(a.get("trigger", "")))
    nxt = next_run(sched, now)
    a["schedule"] = sched
    a["nextAt"] = nxt.isoformat(timespec="minutes") if nxt else None
    a["next"] = label_next(nxt, bool(a.get("enabled")))


async def scheduler_loop() -> None:
    for a in store.automations:
        refresh_next(a)
    while True:
        await asyncio.sleep(TICK_SECONDS)
        try:
            tick()
        except Exception as e:  # noqa: BLE001 — the scheduler must keep running
            store.log("error", "scheduler", f"tick failed: {e}")


def tick(now: datetime | None = None) -> list[str]:
    now = now or datetime.now()
    sync_status()
    started: list[str] = []
    for a in store.automations:
        if not a.get("enabled") or not a.get("nextAt"):
            continue
        if datetime.fromisoformat(a["nextAt"]) <= now:
            t = run_automation(a, a.get("owner"), "schedule")
            started.append(t.id)
            refresh_next(a, now)
    return started
