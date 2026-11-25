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

With no model configured, the backend runs in **demo mode**. The planner is scripted, but the tools really run, so the whole agent loop works offline. Set `NEXORA_LLM_BASE_URL`, `NEXORA_LLM_API_KEY` and `NEXORA_LLM_MODEL` to use any OpenAI-compatible model. See [`backend/README.md`](backend/README.md).

The frontend also works without the backend: it falls back to seed data and simulated task runs.

## Repository

| Path | What's there |
| --- | --- |
| `frontend/` | Vue 3 + TypeScript app: dashboard, chat, agent tasks, browser, research, files, projects, memory, tools, automations, models, settings; dark and light themes; desktop, tablet and mobile layouts |
| `backend/` | FastAPI agent runtime, tools, approval gate, SSE streams, JSON persistence, tests |
| `design/` | Design system, component specs, reference index (`design/REFERENCE_INDEX.md`), original concept mockups and implementation captures |

## Checks

```bash
cd backend && .venv/bin/pytest -q && .venv/bin/ruff check app tests
cd frontend && npm run build      # vue-tsc type-check + production build
```

## License

See [LICENSE](LICENSE).
