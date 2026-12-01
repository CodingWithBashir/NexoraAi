# Nexora backend

A FastAPI service that runs the Nexora agent. It plans a task, calls tools in a per-task workspace, pauses for approval before risky actions, and streams every step to the Vue app over Server-Sent Events. It also serves chat, uploads and document parsing, a searchable knowledge base, a real headless browser, projects with a terminal, scheduled automations, usage and budgets, share links and optional accounts.

## Run

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/playwright install chromium     # optional: real browser (or set NEXORA_BROWSER_EXECUTABLE)
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The frontend dev server (`cd frontend && npm run dev`) proxies `/api` to `http://127.0.0.1:8000`. If the API runs elsewhere, set `NEXORA_API_URL` before starting Vite. If the API is unreachable, the frontend falls back to labelled demo data.

```bash
.venv/bin/pytest -q                      # 43 tests (1 skipped unless Chromium is configured)
.venv/bin/ruff check app tests && .venv/bin/ruff format --check app tests
```

Interactive API docs are served at `http://127.0.0.1:8000/docs`.

## Demo mode vs. a real model

With no model configured, the backend uses **`DemoProvider`**. It follows a fixed plan, but it runs the **real** tools: Python analysis, writing `report.md`, and a queued email that waits for approval. The whole loop (plan → timeline → approval → artifacts) therefore works offline.

To use a real model, point the backend at any **OpenAI-compatible** Chat Completions API (OpenAI, OpenRouter, Together, Ollama, vLLM, …). Either set environment variables, or use **Settings → Models → Model connection** in the app. That page saves the connection and has a **Test connection** button (`POST /api/llm/test`).

```bash
# Amazon Bedrock (API key):
export NEXORA_BEDROCK_API_KEY=ABSK...          # or AWS_BEARER_TOKEN_BEDROCK
export NEXORA_BEDROCK_REGION=us-east-1
export NEXORA_BEDROCK_MODEL=us.amazon.nova-pro-v1:0
# ...or any OpenAI-compatible API:
export NEXORA_LLM_BASE_URL=https://api.openai.com/v1   # or http://localhost:11434/v1 for Ollama
export NEXORA_LLM_API_KEY=sk-...
export NEXORA_LLM_MODEL=gpt-4o-mini
```

## Features

| Feature | How it works |
| --- | --- |
| **Steering and follow-ups** | `POST /tasks/{id}/messages`. While a task runs, the message is queued and injected before the next step (`mode: "queued"`). Once the task has finished, it starts a follow-up run on the same task, workspace and thread (`mode: "followup"`). |
| **Uploads and documents** | `POST /uploads` (25 MB cap) stores files under `workspace/_uploads/<id>/`. Attachments are copied into the task workspace. `read_document` and chat extract text from PDF (pypdf), DOCX (python-docx), XLSX (openpyxl), CSV, Markdown, JSON and HTML. `GET /files/{id}/preview` renders images, PDFs, tables, Markdown and code. |
| **Knowledge base** | Sources (uploads or pasted text) are chunked and indexed with BM25 (`knowledge.py`). `GET /knowledge/search` returns passages. Chat injects matching passages as `[K1]`, `[K2]`, … citations, and the agent has a `search_knowledge` tool. |
| **Real browser** | Playwright and Chromium (`browser.py`). The agent gets `browser_open`, `browser_click`, `browser_type` and `browser_scroll`, and its screenshots stream to the Computer panel. The Browser view drives its own session through `POST /browser/{sid}/{action}` (`open`, `click`, `type`, `scroll`, `back`, `forward`, `key`, `snapshot`, `close`). Private and loopback addresses are blocked. |
| **Web search** | A SearXNG instance if `NEXORA_SEARCH_URL` is set, otherwise DuckDuckGo's HTML endpoint. `POST /research` runs a research agent task that collects sources and writes `report.md`. |
| **Projects** | Each project is a folder in `workspace/projects/<id>`, with file tree, read/write/delete, and `POST /exec` for terminal commands. `POST /agent` runs a task on a *copy* of the project. `GET /changes/{task}` returns per-file unified diffs, and `POST /apply/{task}` copies the accepted files back. |
| **Automations** | Multi-step workflows. The text trigger ("Every Monday 09:00", "Weekdays 08:45", "Every 15 minutes") is parsed into a schedule, and a scheduler loop starts due runs every 30 s. Each run is a normal agent task, and run history is folded back into the automation. |
| **Usage and budgets** | Token usage and cost per task (`NEXORA_PRICE_INPUT` / `_OUTPUT` per 1M tokens), with month-to-date spend in `GET /usage`. The monthly and per-task USD budgets (Settings → Models) are enforced before each model call. |
| **Share links** | `POST /tasks/{id}/share` creates a token. `GET /share/{token}` is public and read-only: it returns the replay without approvals or owner data, and serves the task's files. `DELETE` revokes the link. |
| **Accounts** | `NEXORA_AUTH=supabase` verifies Supabase Auth JWTs (HS256 with the project's JWT secret). Every record is scoped to its owner: tasks, chats, uploads, files, knowledge, projects, automations, memory, tool runs and logs. SSE and download links accept `?access_token=`. With the default `none`, the server is single-user. |
| **Persistence** | A JSON file by default. Set `NEXORA_DATABASE_URL` (for example Supabase's Postgres connection string) to store state in a `nexora_state` table instead. This needs `psycopg[binary]`, which the Docker image includes. |
| **Code isolation** | `NEXORA_SANDBOX=docker` runs `run_python` and `run_shell` in a throwaway container per call (`--network none`, memory, CPU and PID limits, read-only root, with only the task folder mounted). The default `local` uses a subprocess confined by working directory and timeout, which is **not** a security boundary. |
| **Dashboard and search** | `GET /dashboard` returns spend, storage, sandboxes, counts, recent activity and files. `GET /search?q=` searches tasks, chats (including message text), files, projects, automations, memory and the knowledge base. |

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `NEXORA_BEDROCK_API_KEY` / `_REGION` / `_MODEL` | unset / `us-east-1` / `us.amazon.nova-pro-v1:0` | Amazon Bedrock via the Converse API with a Bedrock API key (`AWS_BEARER_TOKEN_BEDROCK` also works). No AWS SDK is needed. |
| `NEXORA_LLM_BASE_URL` / `_API_KEY` / `_MODEL` | unset / unset / `gpt-4o-mini` | OpenAI-compatible model. With neither model set, Nexora runs in demo mode. Both can also be set in the app. |
| `NEXORA_LLM_PROVIDER` | unset | `bedrock` makes Bedrock win when both are configured. |
| `NEXORA_PRICE_INPUT` / `_OUTPUT` | `0.15` / `0.60` | USD per 1M tokens, used for cost accounting |
| `NEXORA_AUTH` | `none` | `supabase` enables accounts |
| `NEXORA_SUPABASE_URL` / `_ANON_KEY` / `_JWT_SECRET` | unset | Supabase project settings. The URL and anon key are sent to the frontend via `/api/auth/config`. |
| `NEXORA_DATABASE_URL` | unset | Postgres connection string for persistence |
| `NEXORA_STATE_FILE` | `backend/data/state.json` | JSON persistence, used when no database is set |
| `NEXORA_WORKSPACE` | `backend/workspace` | Task workspaces, uploads and projects |
| `NEXORA_SANDBOX` | `local` | `docker` for container-isolated code execution |
| `NEXORA_DOCKER_IMAGE` / `_NETWORK` | `python:3.12-slim` / `none` | Image and network for the docker sandbox |
| `NEXORA_BROWSER` | `auto` | `off` disables Playwright (the agent falls back to `fetch_page`) |
| `NEXORA_BROWSER_EXECUTABLE` | unset | Path to a Chromium binary, if not using `playwright install` |
| `NEXORA_SEARCH_URL` | unset | SearXNG instance for `web_search` |
| `NEXORA_SCHEDULER` | `on` | Set to `off` to disable automation schedules (Run now still works) |
| `NEXORA_PYTHON_TIMEOUT` / `NEXORA_HTTP_TIMEOUT` | `20` / `15` | Tool timeouts in seconds |
| `NEXORA_MAX_AGENT_ITERATIONS` | `12` | Tool-calling steps per run |
| `NEXORA_DEMO_DELAY` | `0.8` | Pause between demo steps, so the UI can be watched |
| `NEXORA_CORS_ORIGINS` | `*` | Comma-separated allowed origins. Set this to the frontend URL in split deployments. |

`workspace/`, `data/` and `.env` are git-ignored. Delete `data/state.json` to reset to the seed data.

## Architecture

```
app/
  main.py            FastAPI app, CORS, auth middleware, router wiring, runtime + scheduler start-up
  config.py          NEXORA_* settings
  auth.py            Supabase JWT verification, current_user / actor
  schemas.py         Pydantic models; JSON is camelCase to match frontend/src/types
  store.py           In-memory state, owner scoping helpers, seeded from seed.json
  persistence.py     JSON file or Postgres (nexora_state) backend
  events.py          In-process pub/sub bus behind the SSE endpoints
  llm/provider.py    OpenAICompatibleProvider (usage-aware), DemoProvider, saved connection
  agent/runtime.py   Plan → steps → tool calls → approval gate → result; steering queue, follow-ups, budgets
  tools/base.py      Tool, ToolContext, ToolResult, safe_path (keeps paths inside the workspace)
  tools/builtin.py   think, write/read/list files, run_python, run_shell (local or docker), fetch_page,
                     web_search, http_request, send_email (.eml to outbox/), browser_*, read_document,
                     search_knowledge
  documents.py       Text extraction and previews (PDF, DOCX, XLSX, CSV, …)
  files.py           File ids (upload:, project:, <task>:), access checks, attachment filtering
  knowledge.py       Chunking + BM25 index (persisted next to the state)
  browser.py         Playwright sessions, element maps, screenshots, address guard
  automations.py     Trigger parsing, next-run calculation, scheduler loop
  routers/           tasks.py, chat.py, files.py, studio.py (research, projects, automations, browser), workspace.py
```

**Permissions.** Each tool maps to an entry in the Tools directory, and that entry's permission decides what happens. `auto` runs the tool, `ask` pauses the task with an approval card, and `blocked` or disabled refuses it. `send_email` always asks. "Always allow" on an approval card switches the tool to `auto`. Every run, denial and approval is written to the activity log and the tool history.

## API (all under `/api`)

| Area | Routes |
| --- | --- |
| Tasks | `GET/POST /tasks`, `GET/DELETE /tasks/{id}`, `POST /tasks/{id}/messages`, `/approve`, `/deny`, `/retry`, `/pause`, `/resume`, `/stop`, `POST/DELETE /tasks/{id}/share`, `GET /tasks/{id}/files/{path}`, `GET /tasks/{id}/stream` |
| Sharing (public) | `GET /share/{token}`, `GET /share/{token}/files/{path}` |
| Chat | `GET/POST /conversations`, `GET/DELETE /conversations/{id}`, `POST /conversations/{id}/messages` (SSE: `user`, `start`, `delta`, `done`, `error`), `PATCH /conversations/{id}/messages/{mid}` |
| Files | `POST /uploads`, `GET /files`, `GET /files/{id}/content`, `GET /files/{id}/preview`, `PATCH/DELETE /files/{id}` |
| Knowledge | `GET/POST /knowledge`, `DELETE /knowledge/{id}`, `GET /knowledge/search?q=` |
| Research | `GET/POST /research` |
| Projects | `GET/POST /projects`, `GET /projects/{id}/tree`, `GET/PUT/DELETE /projects/{id}/files/{path}`, `POST /projects/{id}/exec`, `POST /projects/{id}/agent`, `GET /projects/{id}/changes/{task}`, `POST /projects/{id}/apply/{task}` |
| Automations | `GET/POST /automations`, `GET/PUT/PATCH/DELETE /automations/{id}`, `POST /automations/{id}/run` |
| Browser | `GET /browser/status`, `POST /browser/{session}/{action}` |
| Models and usage | `GET/PUT /llm`, `POST /llm/test`, `GET /models`, `PATCH /models/{id}`, `GET /usage`, `GET/PUT /preferences` |
| Workspace | `GET /dashboard`, `GET /search?q=`, `/tools`, `/tool-runs`, `/memory`, `/notifications`, `/logs`, `/diagnostics` |
| Streams | `GET /events` (task and notification events, with a 15 s keep-alive) |
| Public | `GET /health`, `GET /auth/config` |
