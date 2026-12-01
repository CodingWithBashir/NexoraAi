"""Pydantic models mirroring ``frontend/src/types/index.ts``.

JSON on the wire is camelCase (``createdAt``, ``stepId``…) to match the TypeScript
contract; Python code uses snake_case attributes.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class Model(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, use_enum_values=True)

    def dump(self) -> dict:
        return self.model_dump(by_alias=True, exclude_none=True)


TaskStatus = Literal["planning", "running", "awaiting_approval", "completed", "failed", "queued", "paused"]
StepStatus = Literal["done", "active", "pending", "failed", "skipped"]
ToolKind = Literal["browser", "terminal", "editor", "search", "file", "email", "python", "think", "http", "slides", "chart", "site", "agents", "app"]
Permission = Literal["auto", "ask", "blocked"]


class PlanStep(Model):
    id: str
    title: str
    status: StepStatus = "pending"


class TaskEvent(Model):
    id: str
    step_id: str
    kind: ToolKind
    label: str
    detail: str | None = None
    time: str
    status: Literal["done", "active", "failed"] = "active"
    output: str | None = None  # tool output (terminal text, file content…) for the Computer panel
    image: str | None = None  # workspace-relative screenshot (browser tools)
    url: str | None = None  # page the browser was on


class ApprovalRequest(Model):
    title: str
    description: str
    tool: str
    risk: Literal["low", "medium", "high"] = "medium"
    payload: str


class Artifact(Model):
    name: str
    type: str
    size: str


class TaskResult(Model):
    summary: str
    artifacts: list[Artifact] = Field(default_factory=list)


class TaskError(Model):
    message: str
    detail: str = ""


class Usage(Model):
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0  # USD


class Source(Model):
    """A web source the agent read; rendered as a citation card (frontend ``Citation``)."""

    id: int
    title: str
    domain: str
    url: str
    snippet: str = ""
    relevance: float = 0.8
    color: str = "#6e7bff"


class Attachment(Model):
    id: str | None = None  # upload id (``POST /api/uploads``); absent for legacy/demo attachments
    name: str
    type: str
    size: str


class TaskMessage(Model):
    """Conversation inside a task: steering instructions, follow-ups and the agent's replies."""

    id: str
    role: Literal["user", "assistant"]
    content: str
    time: str
    kind: Literal["instruction", "followup", "summary"] = "instruction"
    attachments: list[Attachment] | None = None
    at: int = 0  # number of task events when the message was posted (lets the UI interleave it with the timeline)


class Task(Model):
    id: str
    title: str
    prompt: str
    status: TaskStatus = "queued"
    tags: list[str] = Field(default_factory=list)
    model: str = "nexora-pro"
    created_at: str
    updated_at: str
    duration: str | None = None
    steps: list[PlanStep] = Field(default_factory=list)
    events: list[TaskEvent] = Field(default_factory=list)
    approval: ApprovalRequest | None = None
    error: TaskError | None = None
    result: TaskResult | None = None
    live: bool | None = None
    kind: Literal["task", "research", "automation", "subagent"] | None = None
    thread: list[TaskMessage] = Field(default_factory=list)
    attachments: list[Attachment] | None = None
    sources: list[Source] | None = None
    usage: Usage | None = None
    share_token: str | None = None
    automation_id: str | None = None
    owner: str | None = None
    parent_id: str | None = None  # set on sub-agent tasks
    children: list[str] | None = None  # sub-agent task ids spawned by this task
    playbook_id: str | None = None
    learned: list[str] | None = None  # memory fact ids learned from this task


class TaskCreate(Model):
    prompt: str = Field(min_length=1, max_length=20_000)
    model: str = "nexora-pro"
    tags: list[str] = Field(default_factory=list)
    attachments: list[Attachment] = Field(default_factory=list)


class TaskMessageIn(Model):
    content: str = Field(min_length=1, max_length=20_000)
    attachments: list[Attachment] = Field(default_factory=list)


class ApprovalDecision(Model):
    always_allow: bool = False
    payload: str | None = None  # edited payload (the "Edit" button)


class ChatTool(Model):
    kind: ToolKind
    label: str


class ChatMessage(Model):
    id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: str
    thought_for: int | None = None
    tools: list[ChatTool] | None = None
    attachments: list[Attachment] | None = None
    streaming: bool | None = None
    feedback: Literal["up", "down"] | None = None
    sources: list[Source] | None = None


class Conversation(Model):
    id: str
    title: str
    model: str
    updated_at: str
    group: Literal["Today", "Yesterday", "Previous 7 days", "Older"] = "Today"
    pinned: bool | None = None
    messages: list[ChatMessage] = Field(default_factory=list)
    owner: str | None = None


class ChatSend(Model):
    content: str = Field(min_length=1, max_length=50_000)
    model: str | None = None
    attachments: list[Attachment] = Field(default_factory=list)
    web_search: bool = True  # let the model search the web / read pages before answering


class ConversationCreate(Model):
    title: str = "New chat"
    model: str = "nexora-pro"


class Feedback(Model):
    feedback: Literal["up", "down"] | None = None


class ModelInfo(Model):
    id: str
    name: str
    provider: str
    tier: Literal["fast", "balanced", "reasoning", "local"]
    description: str
    context: str
    speed: int
    quality: int
    cost: str
    capabilities: list[str]
    enabled: bool = True


class FileItem(Model):
    id: str
    name: str
    type: str
    size: str
    modified: str
    source: str
    folder: str = ""
    starred: bool | None = None
    owner: str | None = None


class ToolInfo(Model):
    id: str
    name: str
    description: str
    category: Literal["Web", "Code", "Files", "Communication", "Data", "Media"]
    permission: Permission
    uses: int = 0
    enabled: bool = True
    icon: str


class ToolUpdate(Model):
    permission: Permission | None = None
    enabled: bool | None = None


class ToolRun(Model):
    id: str
    tool: str
    action: str
    task: str
    status: Literal["success", "error", "running", "denied"]
    duration: str
    time: str


class MemoryFact(Model):
    id: str
    text: str
    category: Literal["Preference", "Profile", "Project", "Contact", "Workflow"]
    source: str
    confidence: float = 0.9
    scope: Literal["Global", "Project"] = "Global"
    enabled: bool = True
    updated: str
    owner: str | None = None


class MemoryFactIn(Model):
    text: str = Field(min_length=1, max_length=2_000)
    category: Literal["Preference", "Profile", "Project", "Contact", "Workflow"] = "Preference"
    scope: Literal["Global", "Project"] = "Global"
    enabled: bool = True


class NotificationItem(Model):
    id: str
    kind: Literal["approval", "success", "error", "info"]
    title: str
    body: str
    time: str
    read: bool = False
    to: str | None = None
    owner: str | None = None


class ActivityLog(Model):
    id: str
    time: str
    level: Literal["info", "warn", "error", "debug"]
    source: str
    message: str
    actor: str
