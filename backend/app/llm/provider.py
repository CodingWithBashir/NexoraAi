"""LLM providers.

* ``OpenAICompatibleProvider`` — any Chat Completions API (OpenAI, OpenRouter, Together,
  vLLM, LM Studio, Ollama's /v1…) configured with ``NEXORA_LLM_BASE_URL`` / ``_API_KEY`` / ``_MODEL``.
* ``DemoProvider`` — deterministic and offline, so the whole product (planning, real tool
  execution, approvals, streaming) works with zero configuration. It is clearly labelled as
  demo output and never pretends to be a model.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from ..config import settings


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class AssistantTurn:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


@dataclass
class Plan:
    title: str
    tags: list[str]
    steps: list[str]


class LLMProvider(Protocol):
    name: str

    async def plan(self, prompt: str, memory: list[str]) -> Plan: ...

    async def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AssistantTurn: ...

    def stream_chat(self, messages: list[dict[str, Any]]) -> AsyncIterator[str]: ...


PLAN_SYSTEM = (
    "You are the planner for Nexora, an autonomous agent. Break the user's request into 2-6 concrete, "
    'verifiable steps. Reply with JSON only: {"title": short task title (<= 60 chars), '
    '"tags": 1-2 single-word tags, "steps": [step titles, imperative, <= 50 chars each]}.'
)


def _parse_plan(text: str, prompt: str) -> Plan:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(m.group(0) if m else text)
        steps = [str(s)[:80] for s in data.get("steps", []) if str(s).strip()][:8]
        if steps:
            return Plan(title=str(data.get("title") or prompt)[:80], tags=[str(t) for t in data.get("tags", [])][:3], steps=steps)
    except (json.JSONDecodeError, AttributeError, TypeError):
        pass
    return default_plan(prompt)


def default_plan(prompt: str) -> Plan:
    title = re.sub(r"\s+", " ", prompt).strip()
    title = title[:57] + "…" if len(title) > 60 else title
    return Plan(
        title=title[:1].upper() + title[1:],
        tags=[],
        steps=["Understand the request", "Gather and process information", "Produce the deliverable", "Review and summarise"],
    )


class OpenAICompatibleProvider:
    name = "openai-compatible"

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url = base_url
        self.model = model
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"

    async def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=120) as c:
            r = await c.post(f"{self.base_url}/chat/completions", headers=self.headers, json={"model": self.model, **body})
        if r.status_code >= 400:
            raise RuntimeError(f"LLM error {r.status_code}: {r.text[:500]}")
        return r.json()

    async def plan(self, prompt: str, memory: list[str]) -> Plan:
        mem = ("\nKnown user preferences:\n- " + "\n- ".join(memory)) if memory else ""
        data = await self._post({"messages": [{"role": "system", "content": PLAN_SYSTEM + mem}, {"role": "user", "content": prompt}], "temperature": 0.2})
        return _parse_plan(data["choices"][0]["message"].get("content") or "", prompt)

    async def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AssistantTurn:
        data = await self._post({"messages": messages, "tools": tools, "tool_choice": "auto", "temperature": 0.2})
        msg = data["choices"][0]["message"]
        calls = []
        for tc in msg.get("tool_calls") or []:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"_raw": tc["function"].get("arguments")}
            calls.append(ToolCall(id=tc.get("id", ""), name=tc["function"]["name"], arguments=args))
        return AssistantTurn(content=msg.get("content") or "", tool_calls=calls)

    async def stream_chat(self, messages: list[dict[str, Any]]) -> AsyncIterator[str]:
        async with httpx.AsyncClient(timeout=120) as c:
            async with c.stream(
                "POST", f"{self.base_url}/chat/completions", headers=self.headers, json={"model": self.model, "messages": messages, "stream": True}
            ) as r:
                if r.status_code >= 400:
                    body = (await r.aread()).decode(errors="replace")
                    raise RuntimeError(f"LLM error {r.status_code}: {body[:500]}")
                async for line in r.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    chunk = line[5:].strip()
                    if chunk == "[DONE]":
                        break
                    try:
                        delta = json.loads(chunk)["choices"][0]["delta"].get("content")
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
                    if delta:
                        yield delta


class DemoProvider:
    """Scripted offline agent: real tool calls, deterministic decisions, honest labelling."""

    name = "demo"

    async def plan(self, prompt: str, memory: list[str]) -> Plan:  # noqa: ARG002
        p = prompt.lower()
        plan = default_plan(prompt)
        tags = [
            t for k, t in (("research", "Research"), ("report", "Report"), ("email", "Email"), ("code", "Code"), ("data", "Data"), ("analy", "Data")) if k in p
        ]
        steps = ["Clarify the goal and constraints", "Collect and analyse data with Python", "Write the deliverable"]
        if _wants_email(p):
            steps.append("Send the result by email")
        steps.append("Review and summarise")
        return Plan(title=plan.title, tags=list(dict.fromkeys(tags))[:2] or ["Demo"], steps=steps)

    async def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AssistantTurn:  # noqa: ARG002
        prompt = next((m["content"] for m in messages if m["role"] == "user"), "")
        n = sum(1 for m in messages if m["role"] == "assistant")  # one scripted call per turn
        steps = _demo_steps(prompt)
        if n < len(steps):
            name, args = steps[n]
            return AssistantTurn(tool_calls=[ToolCall(id=f"demo{n}", name=name, arguments=args)])
        return AssistantTurn(
            content=(
                "**Demo run complete.** Nexora executed the plan with real sandboxed tools: it ran Python to analyse the request, "
                "wrote `report.md` to the task workspace"
                + (", and queued an email after your approval" if _wants_email(prompt.lower()) else "")
                + ".\n\nThis run used the offline demo planner. Connect a model by setting `NEXORA_LLM_BASE_URL`, `NEXORA_LLM_API_KEY` "
                "and `NEXORA_LLM_MODEL` to get genuine reasoning."
            )
        )

    async def stream_chat(self, messages: list[dict[str, Any]]) -> AsyncIterator[str]:
        last = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        text = (
            f"You asked: *{last.strip()[:200]}*\n\n"
            "I'm running in **demo mode** — no language model is connected yet, so I can't give a real answer. Here's how I'd approach it once one is:\n\n"
            "1. **Clarify the goal** — restate what success looks like.\n"
            "2. **Gather inputs** — relevant files, pages and notes from memory.\n"
            "3. **Draft the deliverable** — a first version you can react to quickly.\n\n"
            "To enable real responses, set `NEXORA_LLM_BASE_URL`, `NEXORA_LLM_API_KEY` and `NEXORA_LLM_MODEL` for the backend "
            "(any OpenAI-compatible API, including a local Ollama server) and restart it."
        )
        for tok in re.findall(r"\S+\s*", text):
            yield tok


def _wants_email(p: str) -> bool:
    return any(k in p for k in ("email", "e-mail", "send it to", "mail it"))


def _demo_steps(prompt: str) -> list[tuple[str, dict[str, Any]]]:
    words = re.findall(r"[A-Za-z']+", prompt)
    code = (
        "import collections, json\n"
        f"prompt = {json.dumps(prompt)}\n"
        'words = [w.lower().strip(".,!?;:") for w in prompt.split()]\n'
        "stop = set('a an the and or of to for in on with by is are be it this that we our you your i me my'.split())\n"
        "keys = [w for w in words if w and w not in stop and len(w) > 2]\n"
        "top = collections.Counter(keys).most_common(8)\n"
        "stats = {'words': len(words), 'unique_keywords': len(set(keys)), 'top_keywords': top}\n"
        "json.dump(stats, open('analysis.json', 'w'), indent=2)\n"
        "print('words:', stats['words'])\n"
        "for k, n in top: print(f'{k:<18}{n}')\n"
        "print('wrote analysis.json')\n"
    )
    report = (
        f"# {(prompt[:70] + '…') if len(prompt) > 70 else prompt}\n\n"
        "## Summary\n\nThis report was produced by Nexora's **offline demo planner**. It demonstrates the full agent loop — "
        "planning, sandboxed Python execution, file creation and approval gating — without a language model.\n\n"
        f"## Request\n\n> {prompt}\n\n"
        f"## Analysis\n\nThe request contains {len(words)} words. Key terms are listed in `analysis.json`, generated by the Python step.\n\n"
        "## Next steps\n\n- Connect an LLM (see backend README) for real research and writing.\n- Re-run this task to compare.\n"
    )
    steps: list[tuple[str, dict[str, Any]]] = [
        ("think", {"thought": "Restate the goal, identify the deliverable, choose tools.", "step": 1}),
        ("run_python", {"code": code, "step": 2}),
        ("write_file", {"path": "report.md", "content": report, "step": 3}),
    ]
    if _wants_email(prompt.lower()):
        steps.append(("send_email", {"to": ["team@example.com"], "subject": "Nexora report", "body": report, "step": 4}))
    steps.append(("list_files", {"path": ".", "step": len(steps) + 1 if _wants_email(prompt.lower()) else 4}))
    return steps


def get_provider() -> LLMProvider:
    if settings.llm_enabled:
        return OpenAICompatibleProvider(settings.llm_base_url, settings.llm_api_key, settings.llm_model)
    return DemoProvider()
