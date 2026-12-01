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
    # "openai" (any OpenAI-compatible API, above) or "bedrock" (Amazon Bedrock with a Bedrock API key).
    # Public base URL of this API (e.g. https://api.example.com) — used to print absolute share/site links.
    public_url: str = field(default_factory=lambda: _env("PUBLIC_URL", ""))
    max_subagents: int = field(default_factory=lambda: int(_env("MAX_SUBAGENTS", "8")))
    subagent_concurrency: int = field(default_factory=lambda: int(_env("SUBAGENT_CONCURRENCY", "4")))
    # Outgoing email (notifications and the send_email tool). Unset = emails are written to the task outbox.
    smtp_host: str = field(default_factory=lambda: _env("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(_env("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: _env("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: _env("SMTP_PASSWORD", ""))
    smtp_from: str = field(default_factory=lambda: _env("SMTP_FROM", ""))
    smtp_tls: str = field(default_factory=lambda: _env("SMTP_TLS", "starttls"))  # starttls | ssl | none
    # Google connector OAuth client (Gmail, Drive, Docs, Calendar). Can also be set in Settings → Connectors.
    google_client_id: str = field(default_factory=lambda: _env("GOOGLE_CLIENT_ID", ""))
    google_client_secret: str = field(default_factory=lambda: _env("GOOGLE_CLIENT_SECRET", ""))
    # Where OAuth callbacks send the browser back to (the frontend), e.g. https://nexora.vercel.app
    frontend_url: str = field(default_factory=lambda: _env("FRONTEND_URL", ""))
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "").lower())
    bedrock_api_key: str = field(default_factory=lambda: _env("BEDROCK_API_KEY", os.environ.get("AWS_BEARER_TOKEN_BEDROCK", "")))
    bedrock_region: str = field(default_factory=lambda: _env("BEDROCK_REGION", os.environ.get("AWS_REGION", "us-east-1")))
    bedrock_model: str = field(default_factory=lambda: _env("BEDROCK_MODEL", "us.amazon.nova-pro-v1:0"))

    # Tool limits
    python_timeout: float = field(default_factory=lambda: float(_env("PYTHON_TIMEOUT", "20")))
    http_timeout: float = field(default_factory=lambda: float(_env("HTTP_TIMEOUT", "15")))
    max_agent_iterations: int = field(default_factory=lambda: int(_env("MAX_AGENT_ITERATIONS", "12")))

    # Demo pacing (seconds between simulated steps). 0 in tests.
    demo_delay: float = field(default_factory=lambda: float(_env("DEMO_DELAY", "0.8")))
    cors_origins: list[str] = field(default_factory=lambda: [o for o in _env("CORS_ORIGINS", "*").split(",") if o])

    # Code execution: "local" (subprocess in the task folder) or "docker" (one throwaway container per call).
    sandbox: str = field(default_factory=lambda: _env("SANDBOX", "local").lower())
    docker_image: str = field(default_factory=lambda: _env("DOCKER_IMAGE", "python:3.12-slim"))
    docker_network: str = field(default_factory=lambda: _env("DOCKER_NETWORK", "none"))

    # Real browser (Playwright/Chromium). "off" disables it; the agent then falls back to plain page fetches.
    browser: str = field(default_factory=lambda: _env("BROWSER", "auto").lower())
    browser_executable: str = field(default_factory=lambda: _env("BROWSER_EXECUTABLE", ""))

    # Web search: SearXNG if set, otherwise DuckDuckGo's HTML endpoint.
    search_url: str = field(default_factory=lambda: _env("SEARCH_URL", "").rstrip("/"))

    # Accounts: "none" (single user) or "supabase" (verify Supabase Auth JWTs).
    auth: str = field(default_factory=lambda: _env("AUTH", "none").lower())
    supabase_url: str = field(default_factory=lambda: _env("SUPABASE_URL", "").rstrip("/"))
    supabase_anon_key: str = field(default_factory=lambda: _env("SUPABASE_ANON_KEY", ""))
    supabase_jwt_secret: str = field(default_factory=lambda: _env("SUPABASE_JWT_SECRET", ""))

    # Persistence: Postgres (e.g. Supabase) instead of the JSON file when set.
    database_url: str = field(default_factory=lambda: _env("DATABASE_URL", ""))

    # Automations scheduler
    scheduler: bool = field(default_factory=lambda: _env("SCHEDULER", "on").lower() not in ("0", "off", "false"))

    # Cost accounting (USD per 1M tokens) for the configured model.
    price_input: float = field(default_factory=lambda: float(_env("PRICE_INPUT", "0.15")))
    price_output: float = field(default_factory=lambda: float(_env("PRICE_OUTPUT", "0.60")))

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url) or bool(self.bedrock_api_key)


settings = Settings()
