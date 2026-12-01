# NexoraAi

A new generation of AI agent, like Manus, built with Vue 3 & TypeScript on the frontend and Python on the backend.

Nexora takes a request, writes a plan, and works through it with real tools: Python, files, shell, web and email. You can watch every step live in the **Nexora Computer** panel, and it asks before anything irreversible.

## Quick start

```bash
# 1. Backend (FastAPI)
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2. Frontend (Vue 3 + Vite), in a second terminal
cd frontend
npm install
npm run dev            # http://localhost:5173, proxies /api to the backend
```

`npm run dev` and `npm run preview` first check that every dependency in `package.json` is installed, and run `npm install` if one is missing. So after a `git pull` that adds a package (for example `@supabase/supabase-js`), you won't see a "Failed to resolve import" error.

With no model configured, the backend runs in **demo mode**. The planner is scripted, but the tools really run, so the whole agent loop works offline. To use a real model, paste an **Amazon Bedrock API key** in **Settings → Models**, or set `NEXORA_BEDROCK_API_KEY` and `NEXORA_BEDROCK_REGION`. Any OpenAI-compatible model also works via `NEXORA_LLM_BASE_URL`, `NEXORA_LLM_API_KEY` and `NEXORA_LLM_MODEL`. See [`backend/README.md`](backend/README.md).

The frontend also works without the backend. It falls back to labelled sample data and simulated task runs.

## What it does

- **Autonomous tasks**: plan → tool calls → approvals → files, streamed live. You can steer a running task or send follow-ups that continue it.
- **Real tools**: Python, shell, files, web search, page fetches, and a **headless Chromium browser** whose screenshots appear in the Computer panel. Code can run in throwaway **Docker containers**.
- **Your documents**: upload PDF, DOCX, XLSX or CSV files to a task or chat. A **knowledge base** with BM25 search gives cited answers (`[K1]`).
- **Research**: multi-source research runs that produce a cited `report.md`. **Wide research** fans out to parallel sub-agents, one per item, and merges their findings into a single report.
- **Slides, charts and documents**: the agent builds PowerPoint decks, charts and Word/PDF reports. Decks, PDFs, sheets and web pages preview right in the app.
- **Websites**: the agent builds a site and publishes it (after your approval) to a shareable link. Manage your sites under **Sites**.
- **Connectors**: Gmail, Google Drive/Docs, Calendar, GitHub, Slack and any MCP server become agent tools. Anything that sends or creates something asks first.
- **Web search everywhere**: chat, agent tasks and research search the web and cite sources. Add a free Tavily, Brave, Serper or Exa key in **Settings → Web search**; without a key Nexora falls back to DuckDuckGo, then Wikipedia.
- **App catalog**: one-click connections to the official MCP servers of 25 apps. Most use "Sign in" (MCP OAuth 2.1 with automatic client registration and PKCE); the rest take an API key or a local CLI login. The apps are Notion, Linear, Jira and Confluence, Asana, ClickUp, monday.com, Airtable, HubSpot, Figma, Canva, GitHub, Vercel, Supabase, Neon, Cloudflare, Netlify, Railway, Render, AWS, Hugging Face, Stripe, MongoDB, Snowflake, BigQuery and Databricks.
- **Playbooks**: reusable recipes with fill-in blanks (pitch deck, landing page, market report, weekly brief, GitHub triage…). Save any task as a playbook.
- **Memory that learns**: after each task Nexora remembers durable facts about you (it never stores credentials). You can review, edit or turn it off.
- **Notifications**: email (SMTP) and webhooks (Slack, Discord, signed JSON) when tasks finish, fail or need approval.
- **Projects**: an editor and terminal on real folders. Ask the agent for a change, review per-file diffs, then apply them.
- **Automations**: multi-step workflows on a schedule, run by a built-in scheduler.
- **Costs and safety**: tokens and cost per task, monthly and per-task budgets, per-tool permissions, and an audit log.
- **Sharing and accounts**: read-only replay links, plus optional Supabase sign-in with per-user data and Postgres persistence.
- Voice input, global search (⌘K), dark and light themes, and desktop, tablet and mobile layouts.

## Deploy

`docker compose up --build`, or put the frontend on Vercel and the API on a container host. See [`docs/DEPLOY.md`](docs/DEPLOY.md).

## Repository

| Path | What's there |
| --- | --- |
| `frontend/` | Vue 3 + TypeScript app: dashboard, chat, agent tasks, browser, research, files, projects, memory, tools, automations, models, settings; dark and light themes; desktop, tablet and mobile layouts |
| `backend/` | FastAPI agent runtime, tools, browser, knowledge base, scheduler, auth, persistence, tests |
| `docs/`, `deploy/`, `docker-compose.yml`, `.github/workflows/` | Deployment guide, env template, Compose stack, CI |
| `AGENTS.md`, `scripts/` | Rules for AI coding agents (Codex, OpenCode), including the AWS Agent Toolkit rules, and `scripts/setup-aws-agent-toolkit.sh` ([guide](docs/AWS_AGENT_TOOLKIT.md)) |
| `design/` | Design system, component specs, reference index (`design/REFERENCE_INDEX.md`), original concept mockups and implementation captures |

## Checks

```bash
cd backend && .venv/bin/pytest -q && .venv/bin/ruff check app tests && .venv/bin/ruff format --check app tests
cd frontend && npm run build      # vue-tsc type-check + production build
```

## License

See [LICENSE](LICENSE).
