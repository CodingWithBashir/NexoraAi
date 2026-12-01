"""In-memory application state with optional JSON persistence.

The demo dataset in ``seed.json`` is generated from ``frontend/src/data/mock.ts`` so
the UI looks identical whether it runs against the backend or standalone.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import settings
from .persistence import StateBackend, make_backend
from .schemas import (
    ActivityLog,
    Conversation,
    FileItem,
    MemoryFact,
    ModelInfo,
    NotificationItem,
    Task,
    ToolInfo,
    ToolRun,
)

SEED = Path(__file__).with_name("seed.json")

# Directory entries for capabilities added after the seed was generated.
EXTRA_TOOLS: list[dict[str, Any]] = [
    {
        "id": "t13",
        "name": "Slides & documents",
        "description": "Create PowerPoint decks, charts, Word and PDF reports.",
        "category": "Media",
        "permission": "auto",
        "icon": "Presentation",
    },
    {
        "id": "t14",
        "name": "Website publishing",
        "description": "Publish a website from the sandbox at a public, shareable URL.",
        "category": "Web",
        "permission": "ask",
        "icon": "Rocket",
    },
    {
        "id": "t15",
        "name": "Sub-agents",
        "description": "Split work across parallel sub-agents (wide research) and merge their findings.",
        "category": "Code",
        "permission": "auto",
        "icon": "Network",
    },
]


def now_hms() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _owner(item: Any) -> str | None:
    """Owner of a record: pydantic models carry ``.owner``; automations are plain dicts."""
    return item.get("owner") if isinstance(item, dict) else getattr(item, "owner", None)


class Store:
    def __init__(self, state_file: str | None = None, backend: StateBackend | None = None) -> None:
        self._lock = threading.RLock()
        self._backend: StateBackend | None = backend or (make_backend("", state_file) if state_file else None)
        self._seq: dict[str, int] = {}
        self.load()

    # ------------------------------------------------------------------ load/save
    def load(self) -> None:
        raw: dict[str, Any] = json.loads(SEED.read_text())
        saved = self._backend.read() if self._backend else None
        if saved:
            raw.update(saved)
        self.models = [ModelInfo.model_validate(m) for m in raw["models"]]
        self.tasks = [Task.model_validate(t) for t in raw["tasks"]]
        self.conversations = [Conversation.model_validate(c) for c in raw["conversations"]]
        self.files = [FileItem.model_validate(f) for f in raw["files"]]
        self.tools = [ToolInfo.model_validate(t) for t in raw["tools"]]
        self.tool_runs = [ToolRun.model_validate(r) for r in raw["toolRuns"]]
        self.memory = [MemoryFact.model_validate(m) for m in raw["memoryFacts"]]
        self.notifications = [NotificationItem.model_validate(n) for n in raw["notifications"]]
        self.logs = [ActivityLog.model_validate(a) for a in raw["activityLogs"]]
        # Loosely-typed collections rendered as-is by the UI.
        self.citations: list[dict] = raw["citations"]
        self.research_report: str = raw["researchReport"]
        self.research_history: list[dict] = raw["researchHistory"]
        # Only real (indexed) sources: the seed's sample sources have no content the agent could search.
        self.knowledge_sources: list[dict] = (saved or {}).get("knowledgeSources", [])
        self.automations: list[dict] = raw["automations"]
        self.projects: list[dict] = raw["projects"]
        self.preferences: dict[str, Any] = raw.get("preferences", {"defaultModel": "nexora-pro"})
        # Published websites ({id, slug, name, taskId, files, size, createdAt, owner}).
        self.sites: list[dict] = (saved or {}).get("sites", [])
        # User playbooks; built-in ones live in code (app/playbooks.py) and are merged on read.
        self.playbooks: list[dict] = (saved or {}).get("playbooks", [])
        # Secrets & integration config (connectors, MCP servers, notification channels). Never returned raw.
        self.integrations: dict[str, Any] = (saved or {}).get("integrations", {})
        for info in EXTRA_TOOLS:
            self.ensure_tool_info(**info)

    def ensure_tool_info(self, id: str, name: str, description: str, category: str, permission: str, icon: str, enabled: bool = True) -> ToolInfo:  # noqa: A002
        """Add a Tools-directory entry (where permissions live) if it is missing."""
        info = self.tool(id)
        if info is None:
            info = ToolInfo(id=id, name=name, description=description, category=category, permission=permission, icon=icon, enabled=enabled)  # type: ignore[arg-type]
            self.tools.append(info)
        return info

    def save(self) -> None:
        if not self._backend:
            return
        with self._lock:
            data = {
                "models": [m.dump() for m in self.models],
                "tasks": [t.dump() for t in self.tasks],
                "conversations": [c.dump() for c in self.conversations],
                "files": [f.dump() for f in self.files],
                "tools": [t.dump() for t in self.tools],
                "toolRuns": [r.dump() for r in self.tool_runs],
                "memoryFacts": [m.dump() for m in self.memory],
                "notifications": [n.dump() for n in self.notifications],
                "activityLogs": [a.dump() for a in self.logs],
                "automations": self.automations,
                "knowledgeSources": self.knowledge_sources,
                "projects": self.projects,
                "preferences": self.preferences,
                "sites": self.sites,
                "playbooks": self.playbooks,
                "integrations": self.integrations,
            }
            self._backend.write(data)

    # ------------------------------------------------------------------ helpers
    def next_id(self, prefix: str) -> str:
        with self._lock:
            n = self._seq.get(prefix, 0) + 1
            self._seq[prefix] = n
            return f"{prefix}{int(datetime.now().timestamp() * 1000)}{n}"

    def next_task_id(self) -> str:
        with self._lock:
            nums = [int(t.id.split("-")[1]) for t in self.tasks if t.id.startswith("NX-") and t.id[3:].isdigit()]
            return f"NX-{max(nums, default=140) + 1}"

    def task(self, task_id: str) -> Task | None:
        return next((t for t in self.tasks if t.id == task_id), None)

    def conversation(self, cid: str) -> Conversation | None:
        return next((c for c in self.conversations if c.id == cid), None)

    def tool(self, tool_id: str) -> ToolInfo | None:
        return next((t for t in self.tools if t.id == tool_id), None)

    def model_name(self, model_id: str) -> str:
        m = next((m for m in self.models if m.id == model_id), None)
        return m.name if m else model_id

    # ------------------------------------------------------------------ multi-user scoping
    @staticmethod
    def visible(items: list, user: str | None) -> list:
        """Single-user mode (``user is None``) sees everything; signed-in users see only their own records."""
        return items if user is None else [i for i in items if _owner(i) == user]

    def owned(self, item: Any, user: str | None) -> bool:
        return user is None or _owner(item) == user

    def log(self, level: str, source: str, message: str, actor: str = "system") -> ActivityLog:
        entry = ActivityLog(id=self.next_id("l"), time=datetime.now().strftime("%H:%M:%S.%f")[:-3], level=level, source=source, message=message, actor=actor)  # type: ignore[arg-type]
        with self._lock:
            self.logs.insert(0, entry)
            del self.logs[500:]
        return entry


store = Store(backend=make_backend(settings.database_url, settings.state_file))
