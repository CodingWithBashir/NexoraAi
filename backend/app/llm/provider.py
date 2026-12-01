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
    usage: dict[str, int] = field(default_factory=dict)  # {"input": n, "output": n}


@dataclass
class Plan:
    title: str
    tags: list[str]
    steps: list[str]
    usage: dict[str, int] = field(default_factory=dict)


STEER_PREFIX = "[Instruction from the user while you work]"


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

    def __init__(self, base_url: str, api_key: str, model: str, transport: httpx.AsyncBaseTransport | None = None, temperature: float = 0.2) -> None:
        self.base_url = base_url
        self.model = model
        self.transport = transport  # tests inject httpx.MockTransport
        self.temperature = temperature
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=120, transport=self.transport)

    async def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        async with self._client() as c:
            r = await c.post(f"{self.base_url}/chat/completions", headers=self.headers, json={"model": self.model, **body})
        if r.status_code >= 400:
            raise RuntimeError(f"LLM error {r.status_code}: {r.text[:500]}")
        return r.json()

    @staticmethod
    def _usage(data: dict[str, Any]) -> dict[str, int]:
        u = data.get("usage") or {}
        return {"input": int(u.get("prompt_tokens") or 0), "output": int(u.get("completion_tokens") or 0)}

    async def plan(self, prompt: str, memory: list[str]) -> Plan:
        mem = ("\nKnown user preferences:\n- " + "\n- ".join(memory)) if memory else ""
        data = await self._post({"messages": [{"role": "system", "content": PLAN_SYSTEM + mem}, {"role": "user", "content": prompt}], "temperature": 0.2})
        plan = _parse_plan(data["choices"][0]["message"].get("content") or "", prompt)
        plan.usage = self._usage(data)
        return plan

    async def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AssistantTurn:
        data = await self._post({"messages": messages, "tools": tools, "tool_choice": "auto", "temperature": self.temperature})
        msg = data["choices"][0]["message"]
        calls = []
        for tc in msg.get("tool_calls") or []:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"_raw": tc["function"].get("arguments")}
            calls.append(ToolCall(id=tc.get("id", ""), name=tc["function"]["name"], arguments=args))
        return AssistantTurn(content=msg.get("content") or "", tool_calls=calls, usage=self._usage(data))

    async def ping(self) -> str:
        """One tiny completion to verify the connection (Settings → Models → Test)."""
        data = await self._post({"messages": [{"role": "user", "content": "Reply with the single word: ok"}], "max_tokens": 5, "temperature": 0})
        return (data["choices"][0]["message"].get("content") or "").strip()

    async def stream_chat(self, messages: list[dict[str, Any]]) -> AsyncIterator[str]:
        async with self._client() as c:
            async with c.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json={"model": self.model, "messages": messages, "stream": True, "temperature": self.temperature},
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
        if _is_research(prompt):
            steps = ["Search the web for sources", "Read the most relevant source", "Write a cited report", "Review and summarise"]
        elif _is_followup(prompt):
            steps = ["Review the previous result", "Apply the requested changes", "Summarise what changed"]
        else:
            steps = ["Clarify the goal and constraints"]
            if _attachments(prompt):
                steps.append("Read the attached files")
            steps += ["Collect and analyse data with Python", "Write the deliverable"]
            if _wants_email(p):
                steps.append("Send the result by email")
            steps.append("Review and summarise")
        return Plan(title=plan.title.removeprefix("Research: "), tags=list(dict.fromkeys(tags))[:2] or ["Demo"], steps=steps)

    async def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AssistantTurn:  # noqa: ARG002
        # The task (or follow-up) the current run serves = the last user message that isn't a steering instruction.
        start = max((i for i, m in enumerate(messages) if m["role"] == "user" and not str(m["content"]).startswith(STEER_PREFIX)), default=0)
        prompt = str(messages[start]["content"]) if messages else ""
        after = messages[start + 1 :]
        # Acknowledge a steering instruction that arrived since our last action.
        if after and after[-1]["role"] == "user" and str(after[-1]["content"]).startswith(STEER_PREFIX):
            note = str(after[-1]["content"])[len(STEER_PREFIX) :].strip()
            return AssistantTurn(
                tool_calls=[ToolCall(id="ack", name="think", arguments={"thought": f"Noted the instruction: {note[:160]}. Adjusting the remaining steps."})]
            )
        n = sum(1 for m in after if m["role"] == "assistant" and any(str(c.get("id", "")).startswith("demo") for c in m.get("tool_calls") or []))
        steps = _demo_steps(prompt, messages)
        if n < len(steps):
            name, args = steps[n]
            return AssistantTurn(tool_calls=[ToolCall(id=f"demo{n}", name=name, arguments=args)])
        notes = [str(m["content"])[len(STEER_PREFIX) :].strip() for m in after if m["role"] == "user" and str(m["content"]).startswith(STEER_PREFIX)]
        return AssistantTurn(content=_demo_summary(prompt, notes, messages))

    async def stream_chat(self, messages: list[dict[str, Any]]) -> AsyncIterator[str]:
        last = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        question, _, attached = str(last).partition("\n\n--- Attached file")
        kb = next((m["content"] for m in messages if m["role"] == "system" and "Knowledge base passages" in str(m["content"])), "")
        extra = ""
        if attached:
            extra += f"\n\nI received your attachment ({len(attached):,} characters of extracted text) and would use it to answer.\n"
        if kb:
            extra += "\n\nI also found relevant passages in your **knowledge base** and would cite them.\n"
        text = (
            f"You asked: *{question.strip()[:200]}*\n\n"
            "I'm running in **demo mode** — no language model is connected yet, so I can't give a real answer. Here's how I'd approach it once one is:\n\n"
            "1. **Clarify the goal** — restate what success looks like.\n"
            "2. **Gather inputs** — relevant files, pages and notes from memory.\n"
            "3. **Draft the deliverable** — a first version you can react to quickly.\n"
            f"{extra}\n"
            "To enable real responses, open **Settings → Models → Model connection** and paste an **Amazon Bedrock API key** "
            "(or set `NEXORA_BEDROCK_API_KEY` and `NEXORA_BEDROCK_REGION`). Any OpenAI-compatible API works too "
            "(`NEXORA_LLM_BASE_URL`, `NEXORA_LLM_API_KEY`, `NEXORA_LLM_MODEL`), including a local Ollama server."
        )
        for tok in re.findall(r"\S+\s*", text):
            yield tok


def _wants_email(p: str) -> bool:
    return any(k in p for k in ("email", "e-mail", "send it to", "mail it"))


def _is_research(prompt: str) -> bool:
    return prompt.startswith("Research: ")


def _is_followup(prompt: str) -> bool:
    return prompt.startswith("Follow-up request: ")


def _attachments(prompt: str) -> list[str]:
    m = re.search(r"Attached files \(in the workspace\):\n((?:- .+\n?)+)", prompt)
    return [ln[2:].split(" (")[0].strip() for ln in m.group(1).splitlines()] if m else []


def _research_query(prompt: str) -> str:
    return prompt.removeprefix("Research: ").split("\n", 1)[0].strip()


def _tool_outputs(messages: list[dict[str, Any]], name: str) -> list[str]:
    ids = {c["id"] for m in messages if m["role"] == "assistant" for c in m.get("tool_calls") or [] if c["function"]["name"] == name}
    return [str(m["content"]) for m in messages if m["role"] == "tool" and m.get("tool_call_id") in ids]


def _first_url(messages: list[dict[str, Any]]) -> str | None:
    for out in _tool_outputs(messages, "web_search"):
        m = re.search(r"^https?://\S+", out, re.M)
        if m:
            return m.group(0)
    return None


def _demo_steps(prompt: str, messages: list[dict[str, Any]] | None = None) -> list[tuple[str, dict[str, Any]]]:
    messages = messages or []
    if _is_research(prompt):
        q = _research_query(prompt)
        url = _first_url(messages) or "https://en.wikipedia.org/wiki/Special:Search?search=" + re.sub(r"\s+", "+", q)
        return [
            ("web_search", {"query": q, "step": 1}),
            ("browser_open", {"url": url, "step": 2}),
            ("write_file", {"path": "report.md", "content": _research_report(q, messages), "step": 3}),
            ("list_files", {"path": ".", "step": 4}),
        ]
    if _is_followup(prompt):
        req = prompt.removeprefix("Follow-up request: ").split("\n", 1)[0]
        return [
            ("read_file", {"path": "report.md", "step": 1}),
            (
                "write_file",
                {"path": "follow-up.md", "content": f"# Follow-up\n\n> {req}\n\nDemo mode: a connected model would revise the deliverable here.\n", "step": 2},
            ),
        ]
    words = re.findall(r"[A-Za-z']+", prompt)
    clean = prompt.split("\n\nAttached files", 1)[0]
    code = (
        "import collections, json\n"
        f"prompt = {json.dumps(clean)}\n"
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
    title = (clean[:70] + "…") if len(clean) > 70 else clean
    report = (
        f"# {title}\n\n"
        "## Summary\n\nThis report was produced by Nexora's **offline demo planner**. It demonstrates the full agent loop — "
        "planning, sandboxed Python execution, file creation and approval gating — without a language model.\n\n"
        f"## Request\n\n> {clean}\n\n"
        f"## Analysis\n\nThe request contains {len(words)} words. Key terms are listed in `analysis.json`, generated by the Python step.\n\n"
        "## Next steps\n\n- Connect an LLM (Settings → Models → Model connection) for real research and writing.\n- Re-run this task to compare.\n"
    )
    files = _attachments(prompt)
    steps: list[tuple[str, dict[str, Any]]] = [("think", {"thought": "Restate the goal, identify the deliverable, choose tools.", "step": 1})]
    if files:
        steps.append(("read_document", {"path": files[0], "step": 2}))
    k = len(steps)
    steps += [("run_python", {"code": code, "step": k + 1}), ("write_file", {"path": "report.md", "content": report, "step": k + 2})]
    if _wants_email(prompt.lower()):
        steps.append(("send_email", {"to": ["team@example.com"], "subject": "Nexora report", "body": report, "step": k + 3}))
    steps.append(("list_files", {"path": ".", "step": len(steps) + 1 - (0 if _wants_email(prompt.lower()) else 0)}))
    return steps


def _research_report(q: str, messages: list[dict[str, Any]]) -> str:
    results = []
    for out in _tool_outputs(messages, "web_search"):
        for blk in out.split("\n\n"):
            lines = blk.splitlines()
            if len(lines) >= 2 and lines[1].startswith("http"):
                results.append((re.sub(r"^\[\d+\]\s*", "", lines[0]), lines[1], " ".join(lines[2:])))
    body = f"# {q}\n\n_Demo mode: the sources below were really retrieved, but the synthesis is templated — connect a model for a genuine analysis._\n\n"
    if results:
        body += "## What the sources say\n\n" + "\n".join(f"- {t}: {s[:200]} [{i + 1}]" for i, (t, _, s) in enumerate(results[:6])) + "\n\n"
        body += "## Sources\n\n" + "\n".join(f"{i + 1}. [{t}]({u})" for i, (t, u, _) in enumerate(results[:6])) + "\n"
    else:
        body += "## No sources\n\nWeb search returned nothing (it may be unreachable from this server). Set `NEXORA_SEARCH_URL` to a SearXNG instance or check outbound access.\n"
    return body


def _demo_summary(prompt: str, notes: list[str], messages: list[dict[str, Any]]) -> str:
    if _is_research(prompt):
        n = sum(len(re.findall(r"^https?://", o, re.M)) for o in _tool_outputs(messages, "web_search"))
        head = f"**Research complete (demo).** Searched the web ({n} results), opened the top source in the browser and wrote a cited `report.md`."
    elif _is_followup(prompt):
        head = "**Follow-up handled (demo).** Re-read `report.md` and wrote `follow-up.md` with your request."
    else:
        files = _attachments(prompt)
        head = (
            "**Demo run complete.** Nexora executed the plan with real sandboxed tools: "
            + (f"it read `{files[0]}`, " if files else "")
            + "it ran Python to analyse the request, wrote `report.md` to the task workspace"
            + (", and queued an email after your approval" if _wants_email(prompt.lower()) else "")
            + "."
        )
    if notes:
        head += "\n\nInstructions received while working: " + "; ".join(f"“{n[:80]}”" for n in notes) + "."
    return head + "\n\nThis run used the offline demo planner. Connect a model in **Settings → Models → Model connection** to get genuine reasoning."


def llm_connection() -> dict[str, Any]:
    """Effective model connection: Settings (stored preferences) override environment variables.

    ``provider`` is ``"openai"`` (OpenAI-compatible Chat Completions at ``baseUrl``) or ``"bedrock"``
    (Amazon Bedrock Converse in ``region`` with a Bedrock API key). ``configured`` is False in demo mode.
    """
    from ..store import store  # noqa: PLC0415 — avoid import cycle

    c = store.preferences.get("llm") or {}
    if c.get("provider") == "bedrock" and c.get("apiKey"):
        return {
            "provider": "bedrock",
            "baseUrl": "",
            "apiKey": c["apiKey"],
            "model": c.get("model") or settings.bedrock_model,
            "region": c.get("region") or settings.bedrock_region,
            "source": "settings",
            "configured": True,
        }
    if c.get("provider", "openai") == "openai" and c.get("baseUrl"):
        return {
            "provider": "openai",
            "baseUrl": str(c["baseUrl"]).rstrip("/"),
            "apiKey": c.get("apiKey") or "",
            "model": c.get("model") or settings.llm_model,
            "region": "",
            "source": "settings",
            "configured": True,
        }
    if settings.bedrock_api_key and (settings.llm_provider == "bedrock" or not settings.llm_base_url):
        return {
            "provider": "bedrock",
            "baseUrl": "",
            "apiKey": settings.bedrock_api_key,
            "model": settings.bedrock_model,
            "region": settings.bedrock_region,
            "source": "env",
            "configured": True,
        }
    if settings.llm_base_url:
        return {
            "provider": "openai",
            "baseUrl": settings.llm_base_url,
            "apiKey": settings.llm_api_key,
            "model": settings.llm_model,
            "region": "",
            "source": "env",
            "configured": True,
        }
    return {"provider": "openai", "baseUrl": "", "apiKey": "", "model": "", "region": "", "source": None, "configured": False}


def model_prices() -> tuple[float, float]:
    """USD per 1M input/output tokens: explicit Settings prices > Bedrock preset for the model > env defaults."""
    from ..store import store  # noqa: PLC0415

    stored = store.preferences.get("llm") or {}
    if stored.get("priceInput") or stored.get("priceOutput"):
        return float(stored.get("priceInput") or settings.price_input), float(stored.get("priceOutput") or settings.price_output)
    c = llm_connection()
    if c["provider"] == "bedrock":
        from .bedrock import PRESETS  # noqa: PLC0415

        base = c["model"].split(".", 1)[1] if c["model"].split(".", 1)[0] in ("us", "eu", "apac", "global") else c["model"]
        for p in PRESETS:
            if p["id"] == c["model"] or p["id"].split(".", 1)[-1] == base or p["id"] == base:
                return p["priceInput"], p["priceOutput"]
    return settings.price_input, settings.price_output


def make_provider(c: dict[str, Any], temperature: float = 0.2) -> Any:
    """Build a provider for a connection dict (see ``llm_connection``)."""
    if c.get("provider") == "bedrock":
        from .bedrock import BedrockProvider  # noqa: PLC0415

        return BedrockProvider(c["apiKey"], c.get("model") or settings.bedrock_model, c.get("region") or settings.bedrock_region, temperature=temperature)
    return OpenAICompatibleProvider(c["baseUrl"], c.get("apiKey") or "", c.get("model") or settings.llm_model, temperature=temperature)


def get_provider() -> LLMProvider:
    from ..store import store  # noqa: PLC0415

    c = llm_connection()
    if c["configured"]:
        temp = float((store.preferences.get("modelConfig") or {}).get("temperature", 0.2))
        return make_provider(c, temp)
    return DemoProvider()
