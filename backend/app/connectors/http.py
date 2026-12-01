"""Shared HTTP plumbing for connectors (tests swap ``TRANSPORT`` for an ``httpx.MockTransport``)."""

from __future__ import annotations

from typing import Any

import httpx

from ..config import settings
from ..tools.base import ToolError, clip

TRANSPORT: httpx.AsyncBaseTransport | None = None


def client(**kw: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=TRANSPORT, timeout=max(settings.http_timeout, 20), follow_redirects=True, **kw)


def fail(service: str, r: httpx.Response) -> ToolError:
    try:
        body = r.json()
        msg = body.get("error", {}).get("message") if isinstance(body.get("error"), dict) else body.get("error") or body.get("message")
    except Exception:  # noqa: BLE001
        msg = None
    hint = {
        401: "the token is invalid or expired — reconnect in Settings → Connectors",
        403: "the token lacks permission for this action",
        404: "not found (check the id / name)",
    }.get(r.status_code, "")
    return ToolError(f"{service} error {r.status_code}: {clip(str(msg or r.text), 300)}" + (f" — {hint}" if hint else ""))
