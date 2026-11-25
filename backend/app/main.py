"""Nexora API — FastAPI application entry point.

uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .routers import chat, tasks, workspace
from .store import store


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.workspace.mkdir(parents=True, exist_ok=True)
    store.log("info", "api", "Nexora API started", "system")
    yield
    store.save()


app = FastAPI(title="Nexora API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(tasks.router)
app.include_router(tasks.events_router)
app.include_router(chat.router)
app.include_router(workspace.router)
