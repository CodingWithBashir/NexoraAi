# Deploying Nexora

Nexora has two parts:

- **Web app** (`frontend/`): a static Vue build. It can go on Vercel, Netlify, any CDN, or the bundled nginx image.
- **API** (`backend/`): a long-running FastAPI process. It holds SSE streams, a scheduler, a headless browser and per-task workspaces, so it needs a **container host with a persistent disk**, such as Render, Railway, Fly.io, a VM, or Cloud Run with a volume. Serverless functions are not a good fit.

## Option A: everything on one machine (Docker Compose)

```bash
cp deploy/.env.example .env      # fill in NEXORA_BEDROCK_* (or NEXORA_LLM_*) at least
docker compose up --build -d     # → http://localhost:8080
```

`web` (nginx) serves the app and proxies `/api` to `api`, with buffering off so the live streams work. All data lives in the `nexora-data` volume: task workspaces, uploads, projects, the JSON state and the knowledge index.

## Option B: frontend on Vercel, API on a container host

### 1. Deploy the API

Build `backend/Dockerfile`. It installs Chromium for the browser tool, runs as a non-root user, honours `$PORT`, and exposes a health check at `/api/health`.

- Mount a persistent volume at **`/data`**, or set `NEXORA_DATABASE_URL` for Postgres. Uploads and workspaces still need the disk.
- Set the environment variables from `deploy/.env.example`, at least `NEXORA_BEDROCK_*` (or `NEXORA_LLM_*`). Also set **`NEXORA_CORS_ORIGINS=https://<your-app>.vercel.app`**, plus **`NEXORA_PUBLIC_URL=https://<your-api-host>`** (published-site links and the Google OAuth redirect) and **`NEXORA_FRONTEND_URL=https://<your-app>.vercel.app`** (links in notifications, return page after Google sign-in).
- For example, on Render: *New → Web Service → Docker*, root directory `backend`, add a Disk mounted at `/data`.

### 2. Deploy the web app on Vercel

Create a Vercel project from this repository with **Root Directory `frontend`**. `frontend/vercel.json` sets up the Vite build and the SPA fallback for client routes such as `/tasks/NX-1` and `/share/<token>`. Add one environment variable:

| Name | Value |
| --- | --- |
| `VITE_API_BASE` | `https://<your-api-host>` (no trailing slash, no `/api`) |

The browser then calls the API directly, including the SSE streams. Without `VITE_API_BASE`, the deployed app runs in **demo mode** with the bundled sample data.

### 3. Accounts (optional, Supabase)

1. In Supabase, enable Email (and any OAuth providers you want) under *Authentication → Providers*. Add your Vercel URL to *Authentication → URL Configuration → Redirect URLs*.
2. On the API, set `NEXORA_AUTH=supabase`, `NEXORA_SUPABASE_URL`, `NEXORA_SUPABASE_ANON_KEY` and `NEXORA_SUPABASE_JWT_SECRET` (*Project Settings → API → JWT secret*).
3. Optionally, set `NEXORA_DATABASE_URL` to the project's Postgres connection string. The API creates a `nexora_state` table on first start.

The frontend reads the Supabase URL and anon key from `GET /api/auth/config` at runtime, so the web app needs no Supabase build variables. Every record is scoped to its owner.

## Code execution and isolation

| Mode | Where code runs | Isolation |
| --- | --- | --- |
| `NEXORA_SANDBOX=local` (default) | A subprocess in the task folder | Working directory, path checks and a timeout. In the Docker image it is also confined by the unprivileged container. |
| `NEXORA_SANDBOX=docker` | A new container per call: `--network none`, 512 MB, 1 CPU, 256 PIDs, read-only root, all capabilities dropped, only the task folder mounted | Strong. Needs the API to run **directly on a Docker host** with the `docker` CLI available. |

The `docker` mode starts sibling containers and mounts the task folder by its path. If the API itself runs in a container, the workspace must be bind-mounted at the **same path** on the host, and the container needs the docker CLI and `/var/run/docker.sock`. That socket is root-equivalent on the host, so only do this on a machine dedicated to Nexora.

## CI

`.github/workflows/ci.yml` runs on every push and pull request:

- **backend**: `ruff check`, `ruff format --check`, `pytest`
- **frontend**: `npm ci` and `npm run build` (type-check and production build)
- **images**: builds both Docker images, without pushing them

## Checklist

- [ ] `NEXORA_BEDROCK_*` or `NEXORA_LLM_*` set, and **Settings → Models → Test connection** reports success
- [ ] `NEXORA_CORS_ORIGINS` matches the web app's origin (split deployments)
- [ ] Persistent `/data` volume, or `NEXORA_DATABASE_URL`
- [ ] Budgets set under **Settings → Models → Usage & limits**
- [ ] `NEXORA_AUTH=supabase` if the API is reachable by anyone other than you
- [ ] `NEXORA_PUBLIC_URL` / `NEXORA_FRONTEND_URL` set (split deployments), so site links, OAuth and notification links point at the right hosts
- [ ] Optional: Google OAuth client (redirect URI `<PUBLIC_URL>/api/connectors/google/callback`), SMTP for email notifications, and webhooks, under **Settings → Connectors / Notifications**
- [ ] Published sites are served from the API origin under `/api/sites/` with a sandbox CSP. For stronger isolation, put the API on its own domain, separate from the app.
