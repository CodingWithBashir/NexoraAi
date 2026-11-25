"""Runtime configuration, read from environment variables (prefix ``NEXORA_``)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str = "") -> str:
    return os.environ.get(f"NEXORA_{name}", default)


@dataclass(frozen=True)
class Settings:
    # Where agent tools may read/write. Everything outside is off-limits.
    workspace: Path = field(default_factory=lambda: Path(_env("WORKSPACE", str(Path(__file__).resolve().parent.parent / "workspace"))))
    # JSON snapshot of app state (tasks, chats, memory…). Empty string disables persistence.
    state_file: str = field(default_factory=lambda: _env("STATE_FILE", str(Path(__file__).resolve().parent.parent / "data" / "state.json")))

    # Any OpenAI-compatible Chat Completions endpoint (OpenAI, OpenRouter, Together, vLLM, Ollama…).
    llm_base_url: str = field(default_factory=lambda: _env("LLM_BASE_URL", "").rstrip("/"))
    llm_api_key: str = field(default_factory=lambda: _env("LLM_API_KEY", ""))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "gpt-4o-mini"))

    # Tool limits
    python_timeout: float = field(default_factory=lambda: float(_env("PYTHON_TIMEOUT", "20")))
    http_timeout: float = field(default_factory=lambda: float(_env("HTTP_TIMEOUT", "15")))
    max_agent_iterations: int = field(default_factory=lambda: int(_env("MAX_AGENT_ITERATIONS", "12")))

    # Demo pacing (seconds between simulated steps). 0 in tests.
    demo_delay: float = field(default_factory=lambda: float(_env("DEMO_DELAY", "0.8")))
    cors_origins: list[str] = field(default_factory=lambda: [o for o in _env("CORS_ORIGINS", "*").split(",") if o])

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url)


settings = Settings()
