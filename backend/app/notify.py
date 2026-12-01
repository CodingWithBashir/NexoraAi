"""Outbound notifications: email (SMTP) and webhooks (generic JSON, Slack or Discord format).

Every in-app notification the agent raises is also offered to the configured channels; each channel picks
the events it wants. Generic webhooks are signed: ``X-Nexora-Signature: sha256=<HMAC of the body>`` with
the channel secret, so receivers can verify the sender.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import smtplib
import ssl
import time
from datetime import UTC, datetime
from email.message import EmailMessage
from typing import Any

import httpx

from .config import settings
from .store import store

EVENTS = {
    "task.completed": "Task completed",
    "task.failed": "Task failed",
    "approval.needed": "Approval needed",
    "memory.learned": "New memory learned",
    "site.published": "Website published",
}
KIND_TO_EVENT = {"success": "task.completed", "error": "task.failed", "approval": "approval.needed"}
TRANSPORT: httpx.AsyncBaseTransport | None = None  # tests inject a MockTransport
_pending: set[asyncio.Task] = set()


def conf() -> dict[str, Any]:
    c = store.integrations.setdefault("notify", {})
    c.setdefault("email", {"enabled": False, "to": [], "events": ["task.completed", "task.failed", "approval.needed"]})
    c.setdefault("webhooks", [])
    c.setdefault("log", [])
    return c


# ---------------------------------------------------------------- SMTP
def smtp_conf() -> dict[str, Any]:
    ui = conf()["email"].get("smtp") or {}
    return {
        "host": ui.get("host") or settings.smtp_host,
        "port": int(ui.get("port") or settings.smtp_port),
        "user": ui.get("user") if ui.get("host") else settings.smtp_user,
        "password": ui.get("password") if ui.get("host") else settings.smtp_password,
        "from": ui.get("from") or settings.smtp_from or ui.get("user") or settings.smtp_user,
        "tls": ui.get("tls") or settings.smtp_tls,
        "source": "settings" if ui.get("host") else ("env" if settings.smtp_host else None),
    }


def smtp_configured() -> bool:
    return bool(smtp_conf()["host"])


def _send_smtp(msg: EmailMessage) -> None:
    c = smtp_conf()
    if not c["host"]:
        raise RuntimeError("SMTP is not configured (Settings → Notifications, or NEXORA_SMTP_HOST)")
    if not msg.get("From"):
        msg["From"] = c["from"] or "nexora@localhost"
    ctx = ssl.create_default_context()
    timeout = max(settings.http_timeout, 20)
    if c["tls"] == "ssl":
        server: smtplib.SMTP = smtplib.SMTP_SSL(c["host"], c["port"], timeout=timeout, context=ctx)
    else:
        server = smtplib.SMTP(c["host"], c["port"], timeout=timeout)
    with server:
        if c["tls"] == "starttls":
            server.starttls(context=ctx)
        if c["user"]:
            server.login(c["user"], c["password"] or "")
        server.send_message(msg)


async def send_email(to: list[str], subject: str, body: str, html: str | None = None) -> None:
    msg = EmailMessage()
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg["Date"] = datetime.now(UTC).strftime("%a, %d %b %Y %H:%M:%S +0000")
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype="html")
    await asyncio.to_thread(_send_smtp, msg)


# ---------------------------------------------------------------- webhooks
def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def payload_for(hook: dict[str, Any], event: str, data: dict[str, Any]) -> dict[str, Any]:
    if hook.get("format") == "slack":
        link = data.get("link") or ""
        return {"text": f"*{data['title']}* — {data['body']}" + (f"\n<{link}|Open in Nexora>" if link.startswith("http") else "")}
    if hook.get("format") == "discord":
        return {"content": f"**{data['title']}** — {data['body']}" + (f"\n{data['link']}" if data.get("link") else "")}
    return {"event": event, **data}


async def post_webhook(hook: dict[str, Any], event: str, data: dict[str, Any]) -> tuple[bool, str]:
    body = json.dumps(payload_for(hook, event, data), ensure_ascii=False).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "Nexora-Webhooks/1.0", "X-Nexora-Event": event}
    if hook.get("secret") and hook.get("format", "json") == "json":
        headers["X-Nexora-Signature"] = sign(hook["secret"], body)
    async with httpx.AsyncClient(transport=TRANSPORT, timeout=max(settings.http_timeout, 10)) as http:
        r = await http.post(hook["url"], content=body, headers=headers)
    return r.status_code < 300, f"HTTP {r.status_code}"


# ---------------------------------------------------------------- dispatch
def _log(channel: str, event: str, ok: bool, detail: str) -> None:
    log = conf()["log"]
    log.insert(0, {"time": datetime.now().isoformat(timespec="seconds"), "channel": channel, "event": event, "ok": ok, "detail": detail[:200]})
    del log[40:]


def _link(path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith("http"):
        return path
    return f"{settings.frontend_url.rstrip('/')}{path}" if settings.frontend_url else path


async def _deliver(event: str, data: dict[str, Any]) -> None:
    c = conf()
    jobs: list[tuple[str, Any]] = []
    em = c["email"]
    if em.get("enabled") and em.get("to") and event in (em.get("events") or []) and smtp_configured():
        text = f"{data['body']}\n\n{data['link'] or ''}\n\n— Nexora"
        jobs.append(("email", send_email(list(em["to"]), f"[Nexora] {data['title']}", text)))
    for hook in c["webhooks"]:
        if hook.get("enabled", True) and event in (hook.get("events") or []):
            jobs.append((f"webhook:{hook.get('name') or hook['id']}", post_webhook(hook, event, data)))
    for name, coro in jobs:
        try:
            res = await coro
            ok, detail = res if isinstance(res, tuple) else (True, "sent")
        except Exception as e:  # noqa: BLE001 — a broken channel must not affect the agent
            ok, detail = False, f"{type(e).__name__}: {e}"
        _log(name, event, ok, detail)
    if jobs:
        store.save()


def dispatch(event: str, title: str, body: str, link: str | None = None, extra: dict[str, Any] | None = None) -> None:
    """Fire-and-forget delivery to every channel subscribed to ``event``."""
    c = conf()
    if not (c["email"].get("enabled") or any(h.get("enabled", True) for h in c["webhooks"])):
        return
    data = {"title": title, "body": body, "link": _link(link), "timestamp": int(time.time()), **(extra or {})}
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    job = loop.create_task(_deliver(event, data))
    _pending.add(job)
    job.add_done_callback(_pending.discard)


async def drain() -> None:
    """Wait for in-flight deliveries (tests)."""
    while _pending:
        await asyncio.gather(*list(_pending), return_exceptions=True)


def public() -> dict[str, Any]:
    c = conf()
    s = smtp_conf()
    return {
        "events": EVENTS,
        "email": {
            **{k: v for k, v in c["email"].items() if k != "smtp"},
            "smtp": {
                "host": s["host"],
                "port": s["port"],
                "user": s["user"],
                "from": s["from"],
                "tls": s["tls"],
                "hasPassword": bool(s["password"]),
                "source": s["source"],
            },
        },
        "webhooks": [{**{k: v for k, v in h.items() if k != "secret"}, "hasSecret": bool(h.get("secret"))} for h in c["webhooks"]],
        "log": c["log"][:20],
    }
