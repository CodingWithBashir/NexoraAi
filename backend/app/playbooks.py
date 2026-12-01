"""Templates / playbooks: reusable task recipes with fill-in variables.

A playbook is a prompt with ``{{variable}}`` placeholders, optional fixed steps the agent should follow,
and a mode (``task``, ``research`` or ``wide`` for parallel sub-agents). Built-in playbooks ship in code;
users create their own (or save any finished task as one).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from .store import store

VAR = re.compile(r"\{\{\s*([a-zA-Z_][\w]*)\s*\}\}")

BUILTIN: list[dict[str, Any]] = [
    {
        "id": "pb-wide-compare",
        "name": "Wide research: compare options",
        "description": "Parallel sub-agents research every option at once, then merge a comparison table and a recommendation.",
        "icon": "Network",
        "category": "Research",
        "mode": "wide",
        "prompt": "Wide research: {{items}}\nFor each item find: {{criteria}}. Merge all findings into a comparison table with a clear recommendation, saved as a Word report.",
        "variables": [
            {"name": "items", "label": "Options to compare", "placeholder": "Notion, Coda, Confluence", "required": True},
            {"name": "criteria", "label": "What to find for each", "default": "pricing, key features, integrations, pros and cons"},
        ],
    },
    {
        "id": "pb-pitch-deck",
        "name": "Pitch deck",
        "description": "A investor-ready slide deck with problem, solution, market, traction and ask — including charts.",
        "icon": "Presentation",
        "category": "Slides",
        "mode": "task",
        "prompt": "Create a {{slides}}-slide pitch deck for {{company}}: {{description}}. Cover problem, solution, market size, traction, business model, team and the ask, with at least one chart. Save it as deck.pptx.",
        "variables": [
            {"name": "company", "label": "Company", "placeholder": "Acme Robotics", "required": True},
            {"name": "description", "label": "One-line description", "placeholder": "warehouse robots that pick any item", "required": True},
            {"name": "slides", "label": "Number of slides", "default": "10"},
        ],
    },
    {
        "id": "pb-landing-page",
        "name": "Landing page website",
        "description": "Builds a responsive landing page in the sandbox and publishes it at a shareable link.",
        "icon": "Rocket",
        "category": "Websites",
        "mode": "task",
        "prompt": "Build a responsive landing page website for {{product}} — {{pitch}}. Visual style: {{style}}. Include a hero, features, social proof and a call to action. Publish it and give me the link.",
        "variables": [
            {"name": "product", "label": "Product", "placeholder": "Nexora", "required": True},
            {"name": "pitch", "label": "Pitch", "placeholder": "an AI agent that finishes your busywork", "required": True},
            {"name": "style", "label": "Style", "default": "dark, minimal, modern"},
        ],
    },
    {
        "id": "pb-market-report",
        "name": "Market research report",
        "description": "Cited research on a market or topic, with a chart and a PDF report.",
        "icon": "FileText",
        "category": "Research",
        "mode": "research",
        "prompt": "Research: {{topic}}\nFocus on {{focus}}. Produce a cited PDF report with at least one chart.",
        "variables": [
            {"name": "topic", "label": "Topic", "placeholder": "Solar mini-grids in East Africa", "required": True},
            {"name": "focus", "label": "Focus", "default": "market size, key players, growth drivers and risks"},
        ],
    },
    {
        "id": "pb-weekly-brief",
        "name": "Weekly brief from Gmail & Calendar",
        "description": "Summarises important email and upcoming meetings into action items (needs the Google connector).",
        "icon": "Mail",
        "category": "Productivity",
        "mode": "task",
        "prompt": "Using my Gmail and Google Calendar, summarise the past {{days}} days of important email and my meetings for the next {{days}} days. List action items with owners. Write it as a PDF brief. Do not send any email.",
        "variables": [{"name": "days", "label": "Days", "default": "7"}],
        "requires": ["google"],
    },
    {
        "id": "pb-github-triage",
        "name": "GitHub issue triage",
        "description": "Groups a repository's open issues by theme and priority (needs the GitHub connector).",
        "icon": "Github",
        "category": "Engineering",
        "mode": "task",
        "prompt": "List the open issues in {{repo}}, group them by theme and priority, flag duplicates, and write a triage report as a Word document. Do not comment on or change any issue.",
        "variables": [{"name": "repo", "label": "Repository (owner/name)", "placeholder": "vuejs/core", "required": True}],
        "requires": ["github"],
    },
    {
        "id": "pb-data-analysis",
        "name": "Analyse a dataset",
        "description": "Attach a CSV or Excel file; get charts and a PDF with the findings.",
        "icon": "Sheet",
        "category": "Data",
        "mode": "task",
        "prompt": "Analyse the attached dataset to answer: {{question}}. Clean the data with Python, create clear charts, and write a PDF report with the findings and caveats.",
        "variables": [{"name": "question", "label": "Question", "placeholder": "What drives churn?", "required": True}],
    },
]


def variables_of(prompt: str) -> list[str]:
    return list(dict.fromkeys(VAR.findall(prompt)))


def all_for(user: str | None) -> list[dict[str, Any]]:
    stats = store.preferences.get("playbookUses") or {}
    built = [{**p, "builtin": True, "uses": stats.get(p["id"], 0)} for p in BUILTIN]
    mine = [{**p, "builtin": False} for p in store.visible(store.playbooks, user)]
    return [{k: v for k, v in p.items() if k != "owner"} for p in mine + built]


def get(pid: str, user: str | None) -> dict[str, Any] | None:
    return next((p for p in all_for(user) if p["id"] == pid), None)


def render(pb: dict[str, Any], values: dict[str, Any]) -> str:
    specs = {v["name"]: v for v in pb.get("variables") or []}
    missing = []

    def repl(m: re.Match) -> str:
        name = m.group(1)
        val = str(values.get(name) or "").strip() or str(specs.get(name, {}).get("default") or "").strip()
        if not val:
            missing.append(specs.get(name, {}).get("label") or name)
        return val

    prompt = VAR.sub(repl, pb["prompt"])
    if missing:
        raise ValueError(f"Fill in: {', '.join(dict.fromkeys(missing))}")
    steps = [s for s in pb.get("steps") or [] if str(s).strip()]
    if steps:
        prompt += "\n\nFollow this playbook:\n" + "\n".join(f"{i + 1}. {VAR.sub(lambda m: str(values.get(m.group(1)) or ''), s)}" for i, s in enumerate(steps))
    return prompt


def normalise(body: dict[str, Any], owner: str | None, existing: dict[str, Any] | None = None) -> dict[str, Any]:
    name = str(body.get("name") or (existing or {}).get("name") or "").strip()
    prompt = str(body.get("prompt") or (existing or {}).get("prompt") or "").strip()
    if not name or not prompt:
        raise ValueError("A playbook needs a name and a prompt")
    declared = {v["name"]: v for v in body.get("variables") or (existing or {}).get("variables") or [] if isinstance(v, dict) and v.get("name")}
    variables = [declared.get(n) or {"name": n, "label": n.replace("_", " ").capitalize()} for n in variables_of(prompt)]
    mode = str(body.get("mode") or (existing or {}).get("mode") or "task")
    if mode not in ("task", "research", "wide"):
        raise ValueError("mode must be task, research or wide")
    rec = existing or {"id": store.next_id("pb"), "createdAt": datetime.now().isoformat(timespec="seconds"), "owner": owner, "uses": 0}
    rec.update(
        {
            "name": name[:80],
            "description": str(body.get("description") if "description" in body else rec.get("description", ""))[:300],
            "prompt": prompt[:8000],
            "variables": variables,
            "steps": [str(s)[:200] for s in (body.get("steps") if "steps" in body else rec.get("steps")) or []][:12],
            "mode": mode,
            "icon": str(body.get("icon") or rec.get("icon") or "BookMarked"),
            "category": str(body.get("category") or rec.get("category") or "Custom")[:40],
        }
    )
    return rec


def count_use(pid: str) -> None:
    rec = next((p for p in store.playbooks if p["id"] == pid), None)
    if rec is not None:
        rec["uses"] = int(rec.get("uses", 0)) + 1
    else:
        stats = store.preferences.setdefault("playbookUses", {})
        stats[pid] = int(stats.get(pid, 0)) + 1
