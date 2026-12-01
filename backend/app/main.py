"""Nexora API — FastAPI application entry point.

uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import contextlib
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .automations import scheduler_loop
from .config import settings
from .routers import chat, extras, files, studio, tasks, workspace
from .store import store


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.workspace.mkdir(parents=True, exist_ok=True)
    from .connectors import ensure_directory

    ensure_directory()  # connector & MCP entries in the Tools directory (permissions live there)
    store.log("info", "api", f"Nexora API started (auth={settings.auth}, sandbox={settings.sandbox})", "system")
    sched = asyncio.create_task(scheduler_loop(), name="scheduler") if settings.scheduler else None
    yield
    if sched:
        sched.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sched
    from .browser import get_browser

    await get_browser().shutdown()
    store.save()


app = FastAPI(title="Nexora API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(workspace.public)
app.include_router(tasks.router)
app.include_router(tasks.events_router)
app.include_router(tasks.share_router)
app.include_router(chat.router)
app.include_router(files.router)
app.include_router(studio.router)
app.include_router(workspace.router)
app.include_router(extras.router)
app.include_router(extras.public)
