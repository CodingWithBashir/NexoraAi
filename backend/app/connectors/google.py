"""Google connector: one OAuth connection powers Gmail, Drive, Docs and Calendar tools.

Setup: create an OAuth client (type *Web application*) in Google Cloud, add the redirect URI shown in
Settings → Connectors, then press *Connect Google*. Tokens are refreshed automatically. For quick tests an
access token (e.g. from the OAuth Playground) can be pasted instead.
"""

from __future__ import annotations

import base64
import secrets
import time
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlencode

from ..config import settings
from ..store import store
from ..tools.base import Tool, ToolContext, ToolError, ToolResult, clip, safe_path
from .http import client, fail

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com"
SERVICES = {
    "gmail": ["https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.send"],
    "drive": ["https://www.googleapis.com/auth/drive.readonly", "https://www.googleapis.com/auth/documents"],
    "calendar": ["https://www.googleapis.com/auth/calendar.events"],
}


def conf() -> dict[str, Any]:
    return store.integrations.setdefault("google", {})


def client_creds() -> tuple[str, str]:
    c = conf()
    return c.get("clientId") or settings.google_client_id, c.get("clientSecret") or settings.google_client_secret


def connected() -> bool:
    c = conf()
    return bool(c.get("accessToken") or c.get("refreshToken"))


def request_scope(scope: str) -> bool:
    """Ask for an extra scope on the next sign-in (e.g. BigQuery for its MCP server).
    Returns True when the current token already has it."""
    extra = conf().setdefault("extraScopes", [])
    if scope not in extra:
        extra.append(scope)
    return scope in (conf().get("scopes") or [])


def enabled_services() -> list[str]:
    c = conf()
    if not connected():
        return []
    on = c.get("services") or {}
    return [s for s in SERVICES if on.get(s, True)]


def authorize_url(redirect_uri: str) -> str:
    cid, _ = client_creds()
    if not cid:
        raise ToolError("Set the Google OAuth client id and secret first")
    state = secrets.token_urlsafe(24)
    conf()["state"] = state
    conf()["redirectUri"] = redirect_uri
    scopes = ["openid", "email"] + [s for svc in SERVICES.values() for s in svc] + list(conf().get("extraScopes") or [])
    q = {
        "client_id": cid,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "include_granted_scopes": "true",
    }
    return f"{AUTH_URL}?{urlencode(q)}"


async def exchange_code(code: str, state: str) -> dict[str, Any]:
    c = conf()
    if not state or state != c.get("state"):
        raise ToolError("OAuth state mismatch — start the connection again")
    cid, secret = client_creds()
    async with client() as http:
        r = await http.post(
            TOKEN_URL,
            data={"code": code, "client_id": cid, "client_secret": secret, "redirect_uri": c.get("redirectUri", ""), "grant_type": "authorization_code"},
        )
    if r.status_code != 200:
        raise fail("Google", r)
    _store_tokens(r.json())
    c.pop("state", None)
    await _fetch_identity()
    store.save()
    return c


def _store_tokens(tok: dict[str, Any]) -> None:
    c = conf()
    c["accessToken"] = tok["access_token"]
    c["expiresAt"] = time.time() + int(tok.get("expires_in", 3600)) - 60
    if tok.get("refresh_token"):
        c["refreshToken"] = tok["refresh_token"]
    if tok.get("scope"):
        c["scopes"] = tok["scope"].split()


async def set_access_token(token: str) -> dict[str, Any]:
    c = conf()
    c.update({"accessToken": token.strip(), "expiresAt": time.time() + 3300})
    c.pop("refreshToken", None)
    await _fetch_identity()
    store.save()
    return c


async def _fetch_identity() -> None:
    try:
        async with client() as http:
            r = await http.get(f"{API}/oauth2/v2/userinfo", headers={"Authorization": f"Bearer {conf()['accessToken']}"})
        if r.status_code == 200:
            conf()["email"] = r.json().get("email")
    except Exception:  # noqa: BLE001, S110 — identity is cosmetic
        pass


async def token() -> str:
    c = conf()
    if not connected():
        raise ToolError("Google is not connected — open Settings → Connectors")
    if c.get("accessToken") and time.time() < float(c.get("expiresAt", 0)):
        return c["accessToken"]
    if not c.get("refreshToken"):
        raise ToolError("The Google access token expired — reconnect in Settings → Connectors")
    cid, secret = client_creds()
    async with client() as http:
        r = await http.post(TOKEN_URL, data={"client_id": cid, "client_secret": secret, "refresh_token": c["refreshToken"], "grant_type": "refresh_token"})
    if r.status_code != 200:
        raise fail("Google", r)
    _store_tokens(r.json())
    store.save()
    return c["accessToken"]


async def _call(method: str, url: str, service: str = "Google", **kw: Any) -> Any:
    async with client() as http:
        r = await http.request(method, url, headers={"Authorization": f"Bearer {await token()}"}, **kw)
    if r.status_code >= 400:
        raise fail(service, r)
    ctype = r.headers.get("content-type", "")
    return r.json() if "json" in ctype else r


# ---------------------------------------------------------------- Gmail
def _header(msg: dict[str, Any], name: str) -> str:
    return next((h["value"] for h in msg.get("payload", {}).get("headers", []) if h["name"].lower() == name.lower()), "")


def _body_text(part: dict[str, Any]) -> str:
    if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(part["body"]["data"] + "===").decode("utf-8", "replace")
    for p in part.get("parts") or []:
        t = _body_text(p)
        if t:
            return t
    if part.get("mimeType") == "text/html" and part.get("body", {}).get("data"):
        from ..tools.builtin import html_to_text  # noqa: PLC0415

        return html_to_text(base64.urlsafe_b64decode(part["body"]["data"] + "===").decode("utf-8", "replace"))[1]
    return ""


async def _gmail_search(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    q = str(args.get("query") or "")
    n = max(1, min(int(args.get("max") or 10), 25))
    base = f"{API}/gmail/v1/users/me/messages"
    listing = await _call("GET", base, "Gmail", params={"q": q, "maxResults": n})
    rows = []
    for m in listing.get("messages") or []:
        msg = await _call("GET", f"{base}/{m['id']}", "Gmail", params={"format": "metadata", "metadataHeaders": ["Subject", "From", "Date"]})
        rows.append(
            f"- id {m['id']} · {_header(msg, 'Date')}\n  From: {_header(msg, 'From')}\n  Subject: {_header(msg, 'Subject')}\n  {msg.get('snippet', '')}"
        )
    return ToolResult(output=f"{len(rows)} message(s) for “{q}”:\n" + "\n".join(rows) if rows else f"No messages match “{q}”.", detail=q or "inbox")


async def _gmail_read(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    mid = str(args.get("id") or "")
    msg = await _call("GET", f"{API}/gmail/v1/users/me/messages/{mid}", "Gmail", params={"format": "full"})
    text = f"From: {_header(msg, 'From')}\nTo: {_header(msg, 'To')}\nDate: {_header(msg, 'Date')}\nSubject: {_header(msg, 'Subject')}\n\n{_body_text(msg.get('payload', {}))}"
    return ToolResult(output=clip(text), detail=_header(msg, "Subject")[:80])


async def _gmail_send(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    to = args.get("to") or []
    to = [to] if isinstance(to, str) else list(to)
    if not to:
        raise ToolError("No recipients")
    m = EmailMessage()
    m["To"] = ", ".join(to)
    m["Subject"] = str(args.get("subject") or "")
    m.set_content(str(args.get("body") or ""))
    raw = base64.urlsafe_b64encode(bytes(m)).decode()
    sent = await _call("POST", f"{API}/gmail/v1/users/me/messages/send", "Gmail", json={"raw": raw})
    return ToolResult(output=f"Sent from Gmail to {', '.join(to)} (message id {sent.get('id')}).", detail=f"{len(to)} recipient(s)")


# ---------------------------------------------------------------- Drive & Docs
EXPORTS = {
    "application/vnd.google-apps.document": ("text/plain", "txt"),
    "application/vnd.google-apps.spreadsheet": ("text/csv", "csv"),
    "application/vnd.google-apps.presentation": ("text/plain", "txt"),
}


async def _drive_search(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    q = str(args.get("query") or "").replace("'", "\\'")
    params = {
        "q": f"(name contains '{q}' or fullText contains '{q}') and trashed = false" if q else "trashed = false",
        "pageSize": min(int(args.get("max") or 10), 25),
        "fields": "files(id,name,mimeType,modifiedTime,webViewLink)",
        "orderBy": "modifiedTime desc" if not q else None,
    }
    res = await _call("GET", f"{API}/drive/v3/files", "Drive", params={k: v for k, v in params.items() if v})
    files = res.get("files") or []
    out = "\n".join(
        f"- {f['name']} · id {f['id']} · {f['mimeType'].split('.')[-1]} · {f.get('modifiedTime', '')[:10]} · {f.get('webViewLink', '')}" for f in files
    )
    return ToolResult(
        output=f"{len(files)} file(s):\n{out}" if files else "No files found.",
        detail=args.get("query") or "recent files",
        sources=[{"title": f["name"], "url": f["webViewLink"]} for f in files if f.get("webViewLink")],
    )


async def _drive_read(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    fid = str(args.get("file_id") or args.get("id") or "")
    meta = await _call("GET", f"{API}/drive/v3/files/{fid}", "Drive", params={"fields": "id,name,mimeType,size,webViewLink"})
    name = meta["name"]
    if meta["mimeType"] in EXPORTS:
        mime, ext = EXPORTS[meta["mimeType"]]
        r = await _call("GET", f"{API}/drive/v3/files/{fid}/export", "Drive", params={"mimeType": mime})
        data, name = r.content, f"{name}.{ext}"
    elif meta["mimeType"].startswith("application/vnd.google-apps"):
        raise ToolError(f"Cannot export {meta['mimeType']}")
    else:
        if int(meta.get("size") or 0) > 20 * 1024 * 1024:
            raise ToolError("File is larger than 20 MB")
        data = (await _call("GET", f"{API}/drive/v3/files/{fid}", "Drive", params={"alt": "media"})).content
    rel = "drive/" + "".join(ch if ch.isalnum() or ch in "._- " else "_" for ch in name)[:120]
    dest = safe_path(ctx.workdir, rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    from ..documents import DocumentError, extract_text  # noqa: PLC0415

    try:
        text = extract_text(dest, 40_000)
    except DocumentError as e:
        text = f"(saved, but no text could be extracted: {e})"
    src = [{"title": meta["name"], "url": meta["webViewLink"]}] if meta.get("webViewLink") else []
    return ToolResult(output=f"Saved {rel}.\n\n{clip(text)}", detail=meta["name"], artifacts=[rel], sources=src)


async def _docs_create(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    title = str(args.get("title") or "Untitled")
    content = str(args.get("content") or "")
    doc = await _call("POST", f"{API.replace('www', 'docs')}/v1/documents", "Docs", json={"title": title})
    if content:
        await _call(
            "POST",
            f"{API.replace('www', 'docs')}/v1/documents/{doc['documentId']}:batchUpdate",
            "Docs",
            json={"requests": [{"insertText": {"location": {"index": 1}, "text": content}}]},
        )
    url = f"https://docs.google.com/document/d/{doc['documentId']}/edit"
    return ToolResult(output=f"Created Google Doc “{title}”: {url}", detail=title, url=url, sources=[{"title": title, "url": url}])


# ---------------------------------------------------------------- Calendar
async def _calendar_list(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    from datetime import UTC, datetime, timedelta  # noqa: PLC0415

    start = datetime.now(UTC)
    days = max(1, min(int(args.get("days") or 7), 60))
    params = {
        "timeMin": start.isoformat(),
        "timeMax": (start + timedelta(days=days)).isoformat(),
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": 50,
    }
    if args.get("query"):
        params["q"] = str(args["query"])
    res = await _call("GET", f"{API}/calendar/v3/calendars/primary/events", "Calendar", params=params)
    items = res.get("items") or []
    lines = [
        f"- {e.get('start', {}).get('dateTime') or e.get('start', {}).get('date')} → {e.get('end', {}).get('dateTime') or e.get('end', {}).get('date')} · {e.get('summary', '(no title)')}"
        + (f" · {len(e['attendees'])} attendees" if e.get("attendees") else "")
        for e in items
    ]
    return ToolResult(
        output=f"{len(items)} event(s) in the next {days} days:\n" + "\n".join(lines) if items else f"No events in the next {days} days.",
        detail=f"next {days} days",
    )


async def _calendar_create(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    tz = str(args.get("timezone") or "UTC")
    if not args.get("start") or not args.get("end"):
        raise ToolError("start and end (ISO 8601) are required")
    body = {
        "summary": str(args.get("summary") or "Meeting"),
        "description": str(args.get("description") or ""),
        "start": {"dateTime": str(args["start"]), "timeZone": tz},
        "end": {"dateTime": str(args["end"]), "timeZone": tz},
        "attendees": [{"email": a} for a in (args.get("attendees") or [])],
    }
    ev = await _call(
        "POST", f"{API}/calendar/v3/calendars/primary/events", "Calendar", json=body, params={"sendUpdates": "all" if body["attendees"] else "none"}
    )
    return ToolResult(
        output=f"Created “{ev.get('summary')}” {args['start']} → {args['end']}: {ev.get('htmlLink', '')}", detail=str(ev.get("summary")), url=ev.get("htmlLink")
    )


def _s(props: dict[str, Any], req: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": req or []}


STR = {"type": "string"}
INT = {"type": "integer"}
LIST = {"type": "array", "items": {"type": "string"}}

TOOLS_BY_SERVICE: dict[str, list[Tool]] = {
    "gmail": [
        Tool(
            "gmail_search",
            "c-gmail",
            "email",
            "Searching Gmail",
            "Search the user's Gmail with Gmail query syntax (from:, subject:, newer_than:7d, is:unread…).",
            _s({"query": STR, "max": INT}),
            _gmail_search,
            summarize=lambda a: str(a.get("query", ""))[:80],
        ),
        Tool("gmail_read", "c-gmail", "email", "Reading email", "Read one Gmail message by id (from gmail_search).", _s({"id": STR}, ["id"]), _gmail_read),
        Tool(
            "gmail_send",
            "c-gmail",
            "email",
            "Sending email",
            "Send an email from the user's Gmail account. Always requires approval.",
            _s({"to": LIST, "subject": STR, "body": STR}, ["to", "subject", "body"]),
            _gmail_send,
            always_ask=True,
            risk="high",
            summarize=lambda a: f"{len(a.get('to') or [])} recipient(s) · {a.get('subject', '')}"[:80],
        ),
    ],
    "drive": [
        Tool(
            "drive_search",
            "c-gdrive",
            "app",
            "Searching Drive",
            "Search the user's Google Drive by name/content; empty query lists recent files.",
            _s({"query": STR, "max": INT}),
            _drive_search,
            summarize=lambda a: str(a.get("query") or "recent")[:80],
        ),
        Tool(
            "drive_read",
            "c-gdrive",
            "app",
            "Reading from Drive",
            "Download a Drive file (Google Docs/Sheets/Slides are exported) into the workspace and return its text.",
            _s({"file_id": STR}, ["file_id"]),
            _drive_read,
        ),
        Tool(
            "docs_create",
            "c-gdocs",
            "app",
            "Creating Google Doc",
            "Create a Google Doc in the user's Drive with plain-text content.",
            _s({"title": STR, "content": STR}, ["title"]),
            _docs_create,
            risk="medium",
            summarize=lambda a: str(a.get("title", ""))[:80],
        ),
    ],
    "calendar": [
        Tool(
            "calendar_list",
            "t7",
            "app",
            "Checking calendar",
            "List upcoming events on the user's primary Google Calendar.",
            _s({"days": INT, "query": STR}),
            _calendar_list,
            summarize=lambda a: f"next {a.get('days') or 7} days",
        ),
        Tool(
            "calendar_create",
            "t7",
            "app",
            "Creating event",
            "Create a calendar event (ISO 8601 start/end). Always requires approval; invites attendees.",
            _s({"summary": STR, "start": STR, "end": STR, "timezone": STR, "attendees": LIST, "description": STR}, ["summary", "start", "end"]),
            _calendar_create,
            always_ask=True,
            risk="high",
            summarize=lambda a: str(a.get("summary", ""))[:80],
        ),
    ],
}
DIRECTORY = [
    {
        "id": "c-gmail",
        "name": "Gmail",
        "description": "Search, read and send email from your Gmail account.",
        "category": "Communication",
        "permission": "ask",
        "icon": "Mail",
    },
    {
        "id": "c-gdrive",
        "name": "Google Drive",
        "description": "Search and read files in your Google Drive.",
        "category": "Files",
        "permission": "auto",
        "icon": "HardDrive",
    },
    {"id": "c-gdocs", "name": "Google Docs", "description": "Create Google Docs in your Drive.", "category": "Files", "permission": "ask", "icon": "FileText"},
]


def tools() -> list[Tool]:
    return [t for svc in enabled_services() for t in TOOLS_BY_SERVICE[svc]]


def public() -> dict[str, Any]:
    c = conf()
    cid, secret = client_creds()
    return {
        "connected": connected(),
        "email": c.get("email"),
        "hasClient": bool(cid and secret),
        "clientId": cid,
        "clientFromEnv": bool(settings.google_client_id and not c.get("clientId")),
        "refreshable": bool(c.get("refreshToken")),
        "services": {s: (c.get("services") or {}).get(s, True) for s in SERVICES},
        "tools": [t.name for t in tools()],
    }
