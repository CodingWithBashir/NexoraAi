"""The Nexora agent loop.

    plan ─▶ (model decides tool call ─▶ policy check ─▶ [approval] ─▶ execute ─▶ observe)* ─▶ result

Every state change is written to the ``Task`` model and published on the event bus
(channel ``task:<id>`` and ``tasks``), which the SSE endpoints stream to the UI. The event
vocabulary mirrors the frontend store: ``task`` (full snapshot), ``event``, ``approval``,
``status``.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..config import settings
from ..events import bus
from ..llm.provider import LLMProvider, get_provider
from ..schemas import ApprovalRequest, Artifact, FileItem, NotificationItem, PlanStep, Task, TaskError, TaskEvent, TaskResult, ToolRun
from ..store import now_hms, store
from ..tools.base import ToolContext, ToolError, human_size
from ..tools.builtin import BY_NAME, TOOLS

SYSTEM_PROMPT = """You are Nexora, an autonomous AI agent working inside a sandboxed workspace.
Work through the plan step by step using the provided tools. For every tool call set "step" to the
1-based plan step it serves. Write deliverables to files. Never claim to have done something you did
not do with a tool. When the task is complete, reply with a concise final summary (Markdown) and no tool call.

Plan:
{plan}
{memory}"""


@dataclass
class _Run:
    task_id: str
    job: asyncio.Task | None = None
    decision: asyncio.Future | None = None
    resume: asyncio.Event = field(default_factory=asyncio.Event)


class AgentRuntime:
    def __init__(self, provider: LLMProvider | None = None) -> None:
        self.provider = provider or get_provider()
        self.runs: dict[str, _Run] = {}

    # ------------------------------------------------------------------ public API
    def start(self, task: Task) -> None:
        run = _Run(task.id)
        run.resume.set()
        self.runs[task.id] = run
        run.job = asyncio.create_task(self._run(task, run), name=f"agent:{task.id}")

    def is_running(self, task_id: str) -> bool:
        r = self.runs.get(task_id)
        return bool(r and r.job and not r.job.done())

    def decide(self, task_id: str, approved: bool, always_allow: bool = False, payload: str | None = None) -> bool:
        r = self.runs.get(task_id)
        if not r or not r.decision or r.decision.done():
            return False
        r.decision.set_result((approved, always_allow, payload))
        return True

    def pause(self, task_id: str) -> bool:
        r = self.runs.get(task_id)
        t = store.task(task_id)
        if not r or not t or t.status != "running":
            return False
        r.resume.clear()
        self._set_status(t, "paused")
        return True

    def resume(self, task_id: str) -> bool:
        r = self.runs.get(task_id)
        t = store.task(task_id)
        if not r or not t or t.status != "paused":
            return False
        self._set_status(t, "running")
        r.resume.set()
        return True

    def stop(self, task_id: str) -> bool:
        r = self.runs.get(task_id)
        if not r or not r.job or r.job.done():
            return False
        r.job.cancel()
        return True

    # ------------------------------------------------------------------ internals
    def _publish(self, t: Task, event: str = "task", data: Any = None) -> None:
        t.updated_at = "just now"
        payload = data if data is not None else t.dump()
        bus.publish(f"task:{t.id}", event, payload)  # "*" subscribers (global stream) receive it too

    def _set_status(self, t: Task, status: str) -> None:
        t.status = status  # type: ignore[assignment]
        self._publish(t)

    def _notify(self, kind: str, title: str, body: str, to: str) -> None:
        n = NotificationItem(id=store.next_id("n"), kind=kind, title=title, body=body, time="now", to=to)  # type: ignore[arg-type]
        store.notifications.insert(0, n)
        bus.publish("notifications", "notification", n.dump())

    def _workdir(self, t: Task):
        d = settings.workspace / t.id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _advance(self, t: Task, step_no: int | None) -> PlanStep | None:
        if not t.steps:
            return None
        idx = max(0, min(len(t.steps) - 1, (step_no or 1) - 1))
        for i, s in enumerate(t.steps):
            if i < idx and s.status in ("pending", "active"):
                s.status = "done"
            elif i == idx and s.status != "done":
                s.status = "active"
        return t.steps[idx]

    async def _run(self, t: Task, run: _Run) -> None:
        started = time.monotonic()
        try:
            await self._execute(t, run)
        except asyncio.CancelledError:
            t.status = "failed"
            t.live = False
            t.error = TaskError(message="Stopped by user", detail="The run was cancelled before it finished.")
            for s in t.steps:
                if s.status == "active":
                    s.status = "skipped"
            store.log("warn", "agent", f"{t.id} stopped by user", t.id)
            self._publish(t)
        except Exception as e:  # noqa: BLE001 — any failure must surface in the UI, not kill the server
            t.status = "failed"
            t.live = False
            t.error = TaskError(message=str(e).splitlines()[0][:200] or type(e).__name__, detail=f"{type(e).__name__}: {e}")
            for s in t.steps:
                if s.status == "active":
                    s.status = "failed"
            store.log("error", "agent", f"{t.id} failed: {e}", t.id)
            self._notify("error", "Task failed", f"{t.id} · {t.title}", f"/tasks/{t.id}")
            self._publish(t)
        finally:
            secs = int(time.monotonic() - started)
            t.duration = f"{secs // 60}m {secs % 60:02d}s" if secs >= 60 else f"{secs}s"
            store.save()

    async def _execute(self, t: Task, run: _Run) -> None:
        memory = [m.text for m in store.memory if m.enabled]
        # 1. Plan
        t.status = "planning"
        t.live = True
        self._publish(t)
        plan = await self.provider.plan(t.prompt, memory)
        if not t.title:
            t.title = plan.title
        t.tags = t.tags or plan.tags
        t.steps = [PlanStep(id=f"s{i + 1}", title=s, status="pending") for i, s in enumerate(plan.steps)]
        t.status = "running"
        store.log("info", "agent", f"plan created with {len(t.steps)} steps (provider={self.provider.name})", t.id)
        self._publish(t)

        # 2. Act
        plan_txt = "\n".join(f"{i + 1}. {s.title}" for i, s in enumerate(t.steps))
        mem_txt = ("\nUser preferences:\n- " + "\n- ".join(memory)) if memory else ""
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT.format(plan=plan_txt, memory=mem_txt)},
            {"role": "user", "content": t.prompt},
        ]
        schemas = [tool.schema() for tool in TOOLS if self._allowed(tool) != "blocked"]
        ctx = ToolContext(task_id=t.id, workdir=self._workdir(t))
        artifacts: dict[str, None] = {}

        for _ in range(settings.max_agent_iterations):
            await run.resume.wait()
            turn = await self.provider.step(messages, schemas)
            if not turn.tool_calls:
                self._finish(t, turn.content, list(artifacts), ctx)
                return
            messages.append(
                {
                    "role": "assistant",
                    "content": turn.content or None,
                    "tool_calls": [
                        {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}} for c in turn.tool_calls
                    ],
                }
            )
            for call in turn.tool_calls:
                output = await self._call_tool(t, run, ctx, call.name, call.arguments, artifacts)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
            if settings.demo_delay and self.provider.name == "demo":
                await asyncio.sleep(settings.demo_delay)
        raise RuntimeError(f"Stopped after {settings.max_agent_iterations} iterations without finishing")

    def _allowed(self, tool) -> str:
        if tool.directory_id is None:
            return "auto"
        info = store.tool(tool.directory_id)
        if info is None:
            return "ask"
        if not info.enabled or info.permission == "blocked":
            return "blocked"
        return "ask" if tool.always_ask or info.permission == "ask" else "auto"

    async def _call_tool(self, t: Task, run: _Run, ctx: ToolContext, name: str, args: dict[str, Any], artifacts: dict[str, None]) -> str:
        tool = BY_NAME.get(name)
        raw_step = args.pop("step", None)
        step = self._advance(t, raw_step if isinstance(raw_step, int) else None)
        step_id = step.id if step else "s1"
        if tool is None:
            return f"Error: unknown tool '{name}'"
        ev = TaskEvent(id=store.next_id("e"), step_id=step_id, kind=tool.kind, label=tool.label, detail=tool.detail_for(args), time=now_hms(), status="active")  # type: ignore[arg-type]
        t.events.append(ev)
        self._publish(t)
        info = store.tool(tool.directory_id) if tool.directory_id else None

        policy = self._allowed(tool)
        if policy == "blocked":
            ev.status = "failed"
            ev.output = "Blocked by tool policy (Settings → Tools)."
            self._record_run(t, tool.name if not info else info.name, ev.detail or name, "denied", 0)
            self._publish(t)
            return "Error: this tool is blocked by the user's policy. Choose another approach."

        if policy == "ask":
            approved, always, edited = await self._await_approval(t, run, tool, args, info.name if info else tool.name)
            if edited:
                try:
                    args = {**args, **json.loads(edited)}
                except json.JSONDecodeError:
                    pass
            if always and info:
                info.permission = "auto"
            if not approved:
                ev.status = "failed"
                ev.output = "Denied by user."
                self._record_run(t, info.name if info else name, ev.detail or name, "denied", 0)
                self._publish(t)
                return "The user denied this action. Do not retry it; continue without it or explain what is blocked."

        started = time.monotonic()
        try:
            res = await tool.run(args, ctx)
        except ToolError as e:
            ev.status = "failed"
            ev.output = str(e)
            self._record_run(t, info.name if info else name, ev.detail or name, "error", time.monotonic() - started)
            self._publish(t)
            return f"Error: {e}"
        except Exception as e:  # noqa: BLE001 — unexpected tool crash is reported to the model, not raised
            ev.status = "failed"
            ev.output = f"{type(e).__name__}: {e}"
            self._record_run(t, info.name if info else name, ev.detail or name, "error", time.monotonic() - started)
            self._publish(t)
            return f"Error: {type(e).__name__}: {e}"

        ev.status = "done" if res.ok else "failed"
        ev.output = res.preview if res.preview is not None else res.output
        if res.detail and not ev.detail:
            ev.detail = res.detail
        for a in res.artifacts:
            artifacts[a] = None
        if info:
            info.uses += 1
        self._record_run(t, info.name if info else name, ev.detail or name, "success" if res.ok else "error", time.monotonic() - started)
        store.log("info" if res.ok else "warn", tool.name, f"{ev.label} {ev.detail or ''}".strip(), t.id)
        self._publish(t)
        return res.output

    async def _await_approval(self, t: Task, run: _Run, tool, args: dict[str, Any], tool_name: str) -> tuple[bool, bool, str | None]:
        loop = asyncio.get_running_loop()
        run.decision = loop.create_future()
        payload = json.dumps(args, indent=2, ensure_ascii=False)
        t.approval = ApprovalRequest(
            title=_approval_title(tool.name, args, tool_name),
            description=f"Nexora wants to use the {tool_name} tool: {tool.detail_for(args) or tool.name}. Review the payload before it runs.",
            tool=tool.name,
            risk=tool.risk,
            payload=payload[:4000],  # type: ignore[arg-type]
        )
        t.status = "awaiting_approval"
        store.log("warn", "policy", f"{tool.name} requires approval", t.id)
        self._notify("approval", "Approval needed", f"{t.id} wants to {tool.label.lower()}: {tool.detail_for(args)}", f"/tasks/{t.id}")
        self._publish(t)
        try:
            approved, always, edited = await run.decision
        finally:
            run.decision = None
        t.approval = None
        t.status = "running"
        store.log("info", "policy", f"{tool.name} {'approved' if approved else 'denied'} by user", "Bashir")
        self._publish(t)
        return approved, always, edited

    def _record_run(self, t: Task, tool: str, action: str, status: str, secs: float) -> None:
        r = ToolRun(id=store.next_id("r"), tool=tool, action=action[:120], task=t.id, status=status, duration=f"{secs:.1f}s", time="just now")  # type: ignore[arg-type]
        store.tool_runs.insert(0, r)
        del store.tool_runs[300:]

    def _finish(self, t: Task, summary: str, artifact_paths: list[str], ctx: ToolContext) -> None:
        for s in t.steps:
            if s.status in ("active", "pending"):
                s.status = "done"
        arts: list[Artifact] = []
        root = ctx.workdir.resolve()
        for rel in artifact_paths:
            p = root / rel
            if not p.is_file():
                continue
            ext = p.suffix.lstrip(".").lower() or "txt"
            size = human_size(p.stat().st_size)
            arts.append(Artifact(name=rel, type=ext, size=size))
            if not any(f.id == f"{t.id}:{rel}" for f in store.files):
                store.files.insert(
                    0,
                    FileItem(
                        id=f"{t.id}:{rel}", name=p.name, type=ext, size=size, modified=datetime.now().strftime("Today %H:%M"), source=f"Task {t.id}", folder=""
                    ),
                )
        t.result = TaskResult(summary=summary.strip() or "Done.", artifacts=arts)
        t.status = "completed"
        t.live = False
        store.log("info", "agent", f"{t.id} completed with {len(arts)} artifact(s)", t.id)
        self._notify("success", "Task completed", f"{t.id} · {t.title}", f"/tasks/{t.id}")
        self._publish(t)


def _approval_title(name: str, args: dict[str, Any], tool_name: str) -> str:
    """Plain-language action shown after "Approval required —" in the UI."""
    if name == "send_email":
        n = len(args.get("to") or [])
        return f"Send an email to {n} recipient{'' if n == 1 else 's'}"
    if name == "run_shell":
        return "Run a shell command"
    if name == "http_request":
        return f"Make an HTTP {str(args.get('method', 'GET')).upper()} request"
    return f"Use {tool_name}"


runtime: AgentRuntime | None = None


def get_runtime() -> AgentRuntime:
    global runtime
    if runtime is None:
        runtime = AgentRuntime()
    return runtime
