# Nexora backend

FastAPI service that runs the Nexora agent: it plans a task, calls tools in a per-task workspace, pauses for approval before risky actions, and streams every step to the Vue app over Server-Sent Events.

## Run

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The frontend dev server (`cd frontend && npm run dev`) proxies `/api` to `http://127.0.0.1:8000`. If the API runs somewhere else, set `NEXORA_API_URL` before starting Vite. If the API is unreachable, the frontend falls back to its built-in seed data and simulated runs.

```bash
.venv/bin/pytest -q        # 19 tests: API, approval flow, SSE bus, tools
.venv/bin/ruff check app tests
```

## Demo mode vs. a real model

With no model configured, the backend uses **`DemoProvider`**. It follows a fixed plan, but it runs the **real** tools: Python analysis, writing `report.md`, and a queued email that waits for approval. That way the whole loop (plan → timeline → approval → artifacts) works offline. Chat replies in demo mode explain how to connect a model.

To use a real model, point the backend at any **OpenAI-compatible** Chat Completions API (OpenAI, OpenRouter, a local Ollama or vLLM server, …):

```bash
export NEXORA_LLM_BASE_URL=https://api.openai.com/v1   # or http://localhost:11434/v1 for Ollama
export NEXORA_LLM_API_KEY=sk-...
export NEXORA_LLM_MODEL=gpt-4o-mini
```

The model plans the task, then runs a tool-calling loop. The loop is capped at `NEXORA_MAX_AGENT_ITERATIONS` iterations.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `NEXORA_LLM_BASE_URL` / `_API_KEY` / `_MODEL` | unset / unset / `gpt-4o-mini` | OpenAI-compatible model; unset means demo mode |
| `NEXORA_SEARCH_URL` | unset | SearXNG instance (JSON API) for the `web_search` tool |
| `NEXORA_WORKSPACE` | `backend/workspace` | Root folder for per-task workspaces (`<root>/<taskId>/`) |
| `NEXORA_STATE_FILE` | `backend/data/state.json` | JSON persistence for tasks, chats, memory and settings |
| `NEXORA_PYTHON_TIMEOUT` | `20` | Seconds before `run_python` / `run_shell` are killed |
| `NEXORA_HTTP_TIMEOUT` | `15` | Timeout for `fetch_page`, `http_request` and `web_search` |
| `NEXORA_MAX_AGENT_ITERATIONS` | `12` | Tool-calling steps per task |
| `NEXORA_DEMO_DELAY` | `0.8` | Pause between demo steps, so the UI can be watched |
| `NEXORA_CORS_ORIGINS` | `*` | Comma-separated allowed origins (the Vite proxy doesn't need CORS) |

`workspace/`, `data/` and `.env` are git-ignored. Delete `data/state.json` to reset to the seed data.

## Architecture

```
app/
  main.py            FastAPI app, CORS, router wiring, runtime start-up
  config.py          NEXORA_* settings
  schemas.py         Pydantic models; JSON is camelCase to match frontend/src/types
  store.py           In-memory state + JSON persistence, seeded from seed.json
  events.py          In-process pub/sub bus behind the SSE endpoints
  llm/provider.py    LLMProvider protocol, OpenAICompatibleProvider, DemoProvider
  agent/runtime.py   Task loop: plan → steps → tool calls → approval gate → result
  tools/base.py      Tool, ToolContext, ToolResult, safe_path (keeps paths inside the workspace)
  tools/builtin.py   write/read/list files, run_python, run_shell, fetch_page,
                     web_search, http_request, send_email (writes .eml to outbox/), think
  routers/           tasks.py, chat.py, workspace.py
```

**Permissions.** Each tool maps to a Tools-directory entry (`t1`–`t12`). The entry's permission decides what happens: `auto` runs the tool, `ask` pauses the task with an approval card, and `blocked`/disabled refuses it. `send_email` always asks. "Always allow" on an approval card switches that tool to `auto`. Every run, denial and approval is written to the activity log and tool history.

**Safety note.** `run_python` and `run_shell` are subprocesses confined to the task folder by working directory, path checks and a timeout. They are **not** a security sandbox. By default Shell asks for approval, but Python runs automatically. Only expose this server to trusted users, or run it inside a container.

## API

All routes are under `/api`.

| Area | Routes |
| --- | --- |
| Tasks | `GET/POST /tasks`, `GET/DELETE /tasks/{id}`, `POST /tasks/{id}/approve` (`{alwaysAllow}`), `/deny`, `/retry` (returns a new task), `/pause`, `/resume`, `/stop`, `GET /tasks/{id}/files/{path}` |
| Chat | `GET/POST /conversations`, `GET/DELETE /conversations/{id}`, `POST /conversations/{id}/messages` (SSE: `user`, `start`, `delta`, `done`, `error`), `PATCH /conversations/{id}/messages/{mid}` (feedback) |
| Streams | `GET /tasks/{id}/stream` (snapshot, then updates), `GET /events` (all `task` + `notification` events; 15 s keep-alive pings) |
| Workspace | `/models`, `/preferences`, `/files`, `/files/{id}/content`, `/tools`, `/tool-runs`, `/memory`, `/knowledge`, `/notifications`, `/notifications/read-all`, `/logs`, `/research`, `/automations`, `/projects` |
| Health | `GET /health` (provider, model status), `GET /diagnostics` |

Interactive docs are served at `http://127.0.0.1:8000/docs` while the server runs.
