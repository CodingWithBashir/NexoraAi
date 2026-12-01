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
from ..files import copy_attachments
from ..llm.provider import STEER_PREFIX, LLMProvider, get_provider, model_prices
from ..notify import KIND_TO_EVENT, dispatch
from ..schemas import (
    ApprovalRequest,
    Artifact,
    FileItem,
    NotificationItem,
    PlanStep,
    Source,
    Task,
    TaskError,
    TaskEvent,
    TaskMessage,
    TaskResult,
    ToolRun,
    Usage,
)
from ..store import now_hms, store
from ..tools.base import ToolContext, ToolError, ToolResult, human_size
from ..tools.registry import available_tools
from .memory import learn

SYSTEM_PROMPT = """You are Nexora, an autonomous AI agent working inside a sandboxed workspace.
Work through the plan step by step using the provided tools. For every tool call set "step" to the
1-based plan step it serves. Write deliverables to files. Never claim to have done something you did
not do with a tool. When the task is complete, reply with a concise final summary (Markdown) and no tool call.
Deliverables: decks → create_slides; reports → create_document (docx/pdf); charts → create_chart; websites →
write the files into a folder (relative asset paths), then publish_site and share the link. For many independent
items or facets (comparisons, lists of companies, multi-angle research) use spawn_subagents to work in parallel.
Connected apps (Gmail, Drive, Calendar, GitHub, Slack, MCP) appear as tools when the user has connected them.
You CAN access the internet: use web_search for anything current, factual or outside your training data (news, prices,
versions, people, events), then fetch_page to read the best sources, and cite them. Never say you can't browse.
Today's date: {today}.

Plan:
{plan}
{memory}"""


SOURCE_COLORS = ["#6e7bff", "#3ce0c8", "#f5b544", "#e5484d", "#3ccb7f", "#4cb3ff", "#c084fc", "#f97316"]


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class _Run:
    task_id: str
    job: asyncio.Task | None = None
    decision: asyncio.Future | None = None
    resume: asyncio.Event = field(default_factory=asyncio.Event)
    inbox: list[str] = field(default_factory=list)  # steering instructions not yet seen by the model
    followup: str | None = None
    tools: dict[str, Any] = field(default_factory=dict)  # name -> Tool offered in this run


class AgentRuntime:
    def __init__(self, provider: LLMProvider | None = None) -> None:
        self.provider = provider or get_provider()
        self.runs: dict[str, _Run] = {}

    # ------------------------------------------------------------------ public API
    def start(self, task: Task, followup: str | None = None) -> None:
        run = _Run(task.id, followup=followup)
        run.resume.set()
        self.runs[task.id] = run
        run.job = asyncio.create_task(self._run(task, run), name=f"agent:{task.id}")

    def steer(self, task_id: str, text: str) -> str:
        """Deliver a user message to a task.

        * running / paused / awaiting approval → queued for the model's next turn (``"queued"``)
        * finished (completed / failed) → the task continues as a follow-up run (``"followup"``)
        """
        t = store.task(task_id)
        if t is None:
            raise KeyError(task_id)
        if self.is_running(task_id):
            self.runs[task_id].inbox.append(text)
            t.thread.append(TaskMessage(id=store.next_id("tm"), role="user", content=text, time=now_hms(), kind="instruction", at=len(t.events)))
            self._publish(t)
            return "queued"
        t.thread.append(TaskMessage(id=store.next_id("tm"), role="user", content=text, time=now_hms(), kind="followup", at=len(t.events)))
        self.start(t, followup=text)
        return "followup"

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

    def _notify(self, kind: str, title: str, body: str, to: str, owner: str | None = None, event: str | None = None) -> None:
        n = NotificationItem(id=store.next_id("n"), kind=kind, title=title, body=body, time="now", to=to, owner=owner)  # type: ignore[arg-type]
        store.notifications.insert(0, n)
        bus.publish("notifications", "notification", n.dump())
        event = event or KIND_TO_EVENT.get(kind)
        if event:
            dispatch(event, title, body, to)  # email / webhooks

    def _workdir(self, t: Task):
        d = settings.workspace / t.id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _advance(self, t: Task, step_no: int | None, offset: int = 0) -> PlanStep | None:
        if not t.steps:
            return None
        idx = max(offset, min(len(t.steps) - 1, offset + (step_no or 1) - 1))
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
            if t.status == "completed":
                await self._learn(t)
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
            if t.kind != "subagent":
                self._notify("error", "Task failed", f"{t.id} · {t.title}", f"/tasks/{t.id}", t.owner)
            self._publish(t)
        finally:
            secs = int(time.monotonic() - started)
            t.duration = f"{secs // 60}m {secs % 60:02d}s" if secs >= 60 else f"{secs}s"
            await self._close_browser(t.id)
            store.save()

    async def _close_browser(self, task_id: str) -> None:
        try:
            from ..browser import get_browser  # noqa: PLC0415

            if get_browser().has(task_id):
                await get_browser().close(task_id)
        except Exception:  # noqa: BLE001, S110 — best effort
            pass

    # ---------------------------------------------------------------- usage & budget
    def _charge(self, t: Task, usage: dict[str, int]) -> None:
        if not usage:
            return
        p_in, p_out = model_prices()
        cost = usage.get("input", 0) / 1e6 * p_in + usage.get("output", 0) / 1e6 * p_out
        t.usage = t.usage or Usage()
        t.usage.input_tokens += usage.get("input", 0)
        t.usage.output_tokens += usage.get("output", 0)
        t.usage.cost = round(t.usage.cost + cost, 6)
        month = datetime.now().strftime("%Y-%m")
        spend = store.preferences.get("spend") or {}
        if spend.get("month") != month:
            spend = {"month": month, "usd": 0.0, "tokens": 0}
        spend["usd"] = round(float(spend.get("usd", 0)) + cost, 6)
        spend["tokens"] = int(spend.get("tokens", 0)) + usage.get("input", 0) + usage.get("output", 0)
        store.preferences["spend"] = spend

    def _check_budget(self, t: Task) -> None:
        budget = store.preferences.get("budget") or {}
        spend = store.preferences.get("spend") or {}
        monthly = budget.get("monthlyUsd")
        if monthly and spend.get("month") == datetime.now().strftime("%Y-%m") and float(spend.get("usd", 0)) >= float(monthly):
            raise BudgetExceeded(f"Monthly budget of ${float(monthly):.2f} reached — raise it in Settings → Models → Usage & limits")
        per_task = budget.get("perTaskUsd")
        if per_task and t.usage and t.usage.cost >= float(per_task):
            raise BudgetExceeded(f"Per-task limit of ${float(per_task):.2f} reached")

    # ---------------------------------------------------------------- the loop
    async def _execute(self, t: Task, run: _Run) -> None:
        provider = self.provider  # keep one provider for the whole run even if settings change mid-way
        memory = [m.text for m in store.memory if m.enabled and store.owned(m, t.owner)]
        sub_agent = t.kind == "subagent"
        run.tools = {tool.name: tool for tool in available_tools(subagent=sub_agent)}
        ctx = ToolContext(task_id=t.id, workdir=self._workdir(t), owner=t.owner, spawn=None if sub_agent else (lambda specs: self._spawn(t, specs)))
        followup = run.followup
        prev_summary = t.result.summary if t.result else (t.error.message if t.error else "")

        # Attachments are copied into the task folder so tools can open them.
        prompt = t.prompt
        files = copy_attachments(t.attachments or [], ctx.workdir) if not followup else []
        if t.attachments and not followup:
            listing = "\n".join(f"- {rel}" for rel in files) or "\n".join(f"- {a.name} (not uploaded — name only)" for a in t.attachments)
            prompt += f"\n\nAttached files (in the workspace):\n{listing}\n"
        if followup:
            prompt = f"Follow-up request: {followup}\n\nOriginal task: {t.prompt}"

        # 1. Plan
        t.status = "planning"
        t.live = True
        t.error = None
        if followup:
            t.result = None
        self._publish(t)
        self._check_budget(t)
        plan = await provider.plan(prompt, memory)
        self._charge(t, plan.usage)
        if not t.title:
            t.title = plan.title
        t.tags = t.tags or plan.tags
        offset = len(t.steps) if followup else 0
        new_steps = [PlanStep(id=f"s{offset + i + 1}", title=s, status="pending") for i, s in enumerate(plan.steps)]
        t.steps = (t.steps + new_steps) if followup else new_steps
        t.status = "running"
        store.log("info", "agent", f"{'follow-up ' if followup else ''}plan created with {len(new_steps)} steps (provider={provider.name})", t.id)
        self._publish(t)

        # 2. Act
        plan_txt = "\n".join(f"{i + 1}. {s.title}" for i, s in enumerate(new_steps))
        mem_txt = (("\nUser preferences:\n- " + "\n- ".join(memory)) if memory else "") + self._custom_system()
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT.format(plan=plan_txt, memory=mem_txt, today=datetime.now().strftime("%A, %d %B %Y"))}
        ]
        if followup:
            messages += [
                {"role": "user", "content": t.prompt},
                {"role": "assistant", "content": prev_summary or "(previous run produced no summary)"},
                {"role": "user", "content": prompt},
            ]
        else:
            messages.append({"role": "user", "content": prompt})
        schemas = [tool.schema() for tool in run.tools.values() if self._allowed(tool) != "blocked"]
        artifacts: dict[str, None] = {a.name: None for a in (t.result.artifacts if t.result else [])}

        for _ in range(settings.max_agent_iterations):
            await run.resume.wait()
            self._drain_inbox(t, run, messages)
            self._check_budget(t)
            turn = await provider.step(messages, schemas)
            self._charge(t, turn.usage)
            if not turn.tool_calls:
                if run.inbox:  # an instruction arrived while the model was finishing: let it react
                    messages.append({"role": "assistant", "content": turn.content or ""})
                    continue
                self._finish(t, turn.content, list(artifacts), ctx, offset)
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
                output = await self._call_tool(t, run, ctx, call.name, call.arguments, artifacts, offset)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
            if settings.demo_delay and provider.name == "demo":
                await asyncio.sleep(settings.demo_delay)
        raise RuntimeError(f"Stopped after {settings.max_agent_iterations} iterations without finishing")

    @staticmethod
    def _custom_system() -> str:
        extra = str((store.preferences.get("modelConfig") or {}).get("systemPrompt") or "").strip()
        return f"\nAdditional instructions from the user's settings:\n{extra}" if extra else ""

    def _drain_inbox(self, t: Task, run: _Run, messages: list[dict[str, Any]]) -> None:
        while run.inbox:
            text = run.inbox.pop(0)
            messages.append({"role": "user", "content": f"{STEER_PREFIX} {text}"})
            step = next((s for s in t.steps if s.status == "active"), None) or next((s for s in t.steps if s.status == "pending"), None)
            ev = TaskEvent(
                id=store.next_id("e"),
                step_id=step.id if step else (t.steps[-1].id if t.steps else "s1"),
                kind="think",
                label="Instruction received",
                detail=text[:80],
                time=now_hms(),
                status="done",
                output=text,
            )
            t.events.append(ev)
            store.log("info", "agent", f"instruction delivered: {text[:80]}", t.id)
            self._publish(t)

    def _allowed(self, tool) -> str:
        if tool.directory_id is None:
            return "auto"
        info = store.tool(tool.directory_id)
        if info is None:
            return "ask"
        if not info.enabled or info.permission == "blocked":
            return "blocked"
        return "ask" if tool.always_ask or info.permission == "ask" else "auto"

    async def _call_tool(self, t: Task, run: _Run, ctx: ToolContext, name: str, args: dict[str, Any], artifacts: dict[str, None], offset: int = 0) -> str:
        tool = run.tools.get(name)
        raw_step = args.pop("step", None)
        step = self._advance(t, raw_step if isinstance(raw_step, int) else None, offset)
        step_id = step.id if step else "s1"
        if tool is None:
            return f"Error: unknown tool '{name}'"
        ev = TaskEvent(id=store.next_id("e"), step_id=step_id, kind=tool.kind, label=tool.label, detail=tool.detail_for(args), time=now_hms(), status="active")  # type: ignore[arg-type]
        t.events.append(ev)
        self._publish(t)
        info = store.tool(tool.directory_id) if tool.directory_id else None

        policy = self._allowed(tool)
        if tool.policy and policy != "blocked":
            extra = tool.policy(args)
            if extra == "blocked" or (extra == "ask" and policy == "auto"):
                policy = extra
        if policy == "blocked":
            ev.status = "failed"
            ev.output = "Blocked by policy (Settings → Tools, or Browser permissions for this site)."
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
        ev.image, ev.url = res.image, res.url
        if res.sources:
            self._add_sources(t, res.sources)
        if res.detail and not ev.detail:
            ev.detail = res.detail
        for a in res.artifacts:
            artifacts[a] = None
        if tool.name == "publish_site" and res.ok and res.url:
            self._notify("info", "Website published", f"{t.id} · {res.url}", "/sites", t.owner, event="site.published")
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
        self._notify("approval", "Approval needed", f"{t.id} wants to {tool.label.lower()}: {tool.detail_for(args)}", f"/tasks/{t.id}", t.owner)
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

    def _add_sources(self, t: Task, found: list[dict[str, Any]]) -> None:
        from urllib.parse import urlparse  # noqa: PLC0415

        t.sources = t.sources or []
        known = {s.url for s in t.sources}
        for src in found:
            url = str(src.get("url", ""))
            if not url.startswith("http") or url in known:
                continue
            n = len(t.sources) + 1
            t.sources.append(
                Source(
                    id=n,
                    title=str(src.get("title") or url)[:160],
                    domain=(urlparse(url).hostname or "").removeprefix("www."),
                    url=url,
                    snippet=str(src.get("snippet", ""))[:300],
                    relevance=round(max(0.5, 0.98 - 0.05 * (n - 1)), 2),
                    color=SOURCE_COLORS[(n - 1) % len(SOURCE_COLORS)],
                )
            )
            known.add(url)
        del t.sources[40:]

    def _record_run(self, t: Task, tool: str, action: str, status: str, secs: float) -> None:
        r = ToolRun(id=store.next_id("r"), tool=tool, action=action[:120], task=t.id, status=status, duration=f"{secs:.1f}s", time="just now")  # type: ignore[arg-type]
        store.tool_runs.insert(0, r)
        del store.tool_runs[300:]

    def _finish(self, t: Task, summary: str, artifact_paths: list[str], ctx: ToolContext, offset: int = 0) -> None:
        for s in t.steps[offset:]:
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
                        id=f"{t.id}:{rel}",
                        name=p.name,
                        type=ext,
                        size=size,
                        modified=datetime.now().strftime("Today %H:%M"),
                        source=f"Task {t.id}",
                        folder="Research" if t.kind == "research" else "",
                        owner=t.owner,
                    ),
                )
        t.result = TaskResult(summary=summary.strip() or "Done.", artifacts=arts)
        t.thread.append(TaskMessage(id=store.next_id("tm"), role="assistant", content=t.result.summary, time=now_hms(), kind="summary", at=len(t.events)))
        t.status = "completed"
        t.live = False
        store.log("info", "agent", f"{t.id} completed with {len(arts)} artifact(s)", t.id)
        if t.kind != "subagent":
            self._notify("success", "Task completed", f"{t.id} · {t.title}", f"/tasks/{t.id}", t.owner)
        self._publish(t)

    # ---------------------------------------------------------------- memory
    async def _learn(self, t: Task) -> None:
        try:
            facts = await learn(t, self.provider)
        except Exception as e:  # noqa: BLE001 — never fail a finished task over memory
            store.log("warn", "memory", f"auto-learn failed: {e}", t.id)
            return
        if not facts:
            return
        t.learned = (t.learned or []) + [f.id for f in facts]
        store.log("info", "memory", f"learned {len(facts)} fact(s) from {t.id}", t.id)
        bus.publish("memory", "memory", [f.dump() for f in facts])
        listing = "; ".join(f.text for f in facts)
        self._notify("info", "Nexora learned something new", listing[:200], "/memory/facts", t.owner, event="memory.learned")
        self._publish(t)

    # ---------------------------------------------------------------- sub-agents (wide research)
    async def _spawn(self, parent: Task, specs: list[Any]) -> ToolResult:
        import shutil  # noqa: PLC0415

        items = [s if isinstance(s, dict) else {"prompt": str(s)} for s in specs]
        items = [s for s in items if str(s.get("prompt") or s.get("task") or "").strip()]
        if not items:
            raise ToolError("Each sub-agent needs a prompt")
        if len(items) > settings.max_subagents:
            items = items[: settings.max_subagents]
        children: list[Task] = []
        for s in items:
            assignment = str(s.get("prompt") or s.get("task")).strip()
            title = str(s.get("title") or assignment.split("\n", 1)[0])[:90]
            child = Task(
                id=store.next_task_id(),
                title=title,
                prompt=(
                    f"You are a sub-agent of task {parent.id} (“{parent.title}”), one of {len(items)} running in parallel.\n"
                    f"Your assignment: {assignment}\n\n"
                    "Work independently with your tools and save useful files. Finish with a concise, factual findings "
                    "summary (key facts, figures, sources) that the lead agent will merge with the others."
                ),
                status="queued",
                tags=["Sub-agent"],
                model=parent.model,
                created_at=datetime.now().strftime("%H:%M"),
                updated_at="just now",
                live=True,
                kind="subagent",
                parent_id=parent.id,
                owner=parent.owner,
            )
            store.tasks.insert(0, child)
            children.append(child)
            self._publish(child)
        parent.children = (parent.children or []) + [c.id for c in children]
        store.log("info", "agent", f"{parent.id} started {len(children)} sub-agents", parent.id)
        self._publish(parent)

        sem = asyncio.Semaphore(max(1, settings.subagent_concurrency))
        jobs: list[asyncio.Task] = []
        for c in children:
            run = _Run(c.id)
            run.resume.set()
            self.runs[c.id] = run

            async def go(c: Task = c, run: _Run = run) -> None:
                try:
                    async with sem:
                        await self._run(c, run)
                except asyncio.CancelledError:  # stopped while still queued
                    c.status, c.live = "failed", False
                    c.error = TaskError(message="Stopped", detail="The lead task was stopped.")
                    self._publish(c)

            run.job = asyncio.create_task(go(), name=f"agent:{c.id}")
            jobs.append(run.job)
        try:
            await asyncio.gather(*jobs, return_exceptions=True)
        except asyncio.CancelledError:
            for j in jobs:
                j.cancel()
            raise

        parts, artifacts = [], []
        parent_dir = self._workdir(parent)
        for i, c in enumerate(children, 1):
            if c.status == "completed" and c.result:
                body = c.result.summary
                folder = f"subagents/{i:02d}-" + "".join(ch if ch.isalnum() else "-" for ch in c.title.lower())[:40].strip("-")
                for a in c.result.artifacts:
                    src = settings.workspace / c.id / a.name
                    if src.is_file():
                        dest = parent_dir / folder / a.name
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src, dest)
                        artifacts.append(f"{folder}/{a.name}")
                if c.sources:
                    self._add_sources(parent, [s.dump() for s in c.sources])
                if c.usage:  # roll sub-agent cost into the lead task
                    parent.usage = parent.usage or Usage()
                    parent.usage.input_tokens += c.usage.input_tokens
                    parent.usage.output_tokens += c.usage.output_tokens
                    parent.usage.cost = round(parent.usage.cost + c.usage.cost, 6)
            else:
                body = f"(did not finish: {c.error.message if c.error else c.status})"
            parts.append(f"## {i}. {c.title} [{c.id} · {c.status}]\n{body}")
        ok = sum(c.status == "completed" for c in children)
        merged = f"{ok}/{len(children)} sub-agents finished.\n\n" + "\n\n".join(parts)
        return ToolResult(output=merged, detail=f"{ok}/{len(children)} sub-agents done", artifacts=artifacts, preview=merged)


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
