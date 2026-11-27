# Nexora API — FastAPI + agent runtime + headless Chromium (Playwright).
#   docker build -t nexora-api backend
#   docker run -p 8000:8000 -v nexora-data:/data -e NEXORA_LLM_BASE_URL=... nexora-api
# Debian bookworm: an OS Playwright officially supports for `install --with-deps`.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    NEXORA_WORKSPACE=/data/workspace \
    NEXORA_STATE_FILE=/data/state.json \
    PORT=8000

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt "psycopg[binary]>=3.1"
RUN python -m playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*

COPY app ./app

# Run unprivileged; /data holds task workspaces, uploads, projects and the JSON state (mount a volume).
RUN useradd --create-home --uid 10001 nexora \
 && mkdir -p /data \
 && chown -R nexora:nexora /data
USER nexora
VOLUME ["/data"]

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/api/health', timeout=4)"

# $PORT is honoured so the image runs unchanged on Render, Railway, Fly.io, Cloud Run…
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
