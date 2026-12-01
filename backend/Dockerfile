# Nexora API — FastAPI + agent runtime + headless Chromium (Debian package, driven by Playwright).
#   docker build -t nexora-api backend
#   docker run -p 8000:8000 -v nexora-data:/data -e NEXORA_LLM_BASE_URL=... nexora-api
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    NEXORA_BROWSER_EXECUTABLE=/usr/bin/chromium \
    MPLCONFIGDIR=/tmp/matplotlib \
    NEXORA_WORKSPACE=/data/workspace \
    NEXORA_STATE_FILE=/data/state.json \
    PORT=8000

WORKDIR /app

COPY requirements.txt .
# Debian's Chromium, driven by the Playwright library (its bundled Node driver needs libatomic1).
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium libatomic1 fonts-liberation fonts-dejavu-core fonts-noto-color-emoji \
 && rm -rf /var/lib/apt/lists/*
RUN pip install -r requirements.txt "psycopg[binary]>=3.1"

COPY app ./app
COPY scripts ./scripts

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
