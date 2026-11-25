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


def now_hms() -> str:
    return datetime.now().strftime("%H:%M:%S")


class Store:
    def __init__(self, state_file: str | None = None) -> None:
        self._lock = threading.RLock()
        self._state_file = Path(state_file) if state_file else None
        self._seq: dict[str, int] = {}
        self.load()

    # ------------------------------------------------------------------ load/save
    def load(self) -> None:
        raw: dict[str, Any] = json.loads(SEED.read_text())
        if self._state_file and self._state_file.exists():
            try:
                raw.update(json.loads(self._state_file.read_text()))
            except (OSError, json.JSONDecodeError):
                pass  # corrupt snapshot: fall back to seed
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
        self.knowledge_sources: list[dict] = raw["knowledgeSources"]
        self.automations: list[dict] = raw["automations"]
        self.projects: list[dict] = raw["projects"]
        self.preferences: dict[str, Any] = raw.get("preferences", {"defaultModel": "nexora-pro"})

    def save(self) -> None:
        if not self._state_file:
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
                "preferences": self.preferences,
            }
            self._state_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._state_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=1))
            tmp.replace(self._state_file)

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

    def log(self, level: str, source: str, message: str, actor: str = "system") -> ActivityLog:
        entry = ActivityLog(id=self.next_id("l"), time=datetime.now().strftime("%H:%M:%S.%f")[:-3], level=level, source=source, message=message, actor=actor)  # type: ignore[arg-type]
        with self._lock:
            self.logs.insert(0, entry)
            del self.logs[500:]
        return entry


store = Store(settings.state_file or None)
