"""Sites, playbooks, connectors (Google, GitHub, Slack, MCP) and notification channels."""

from __future__ import annotations

import secrets
from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse

from .. import notify, playbooks, search, sites
from ..auth import actor, current_user, require_user
from ..config import settings
from ..connectors import catalog, ensure_directory, github, google, mcp, mcp_oauth, overview, slack
from ..files import allowed_attachments
from ..schemas import Attachment, TaskCreate
from ..store import store
from ..tools.base import ToolError, assert_public_url
from .tasks import new_task

router = APIRouter(prefix="/api", tags=["extras"], dependencies=[Depends(require_user)])
public = APIRouter(prefix="/api", tags=["public"])


def _bad(e: Exception) -> HTTPException:
    return HTTPException(400, str(e))


# ---------------------------------------------------------------- published sites
@router.get("/sites")
def list_sites(request: Request) -> list[dict]:
    return [sites.public(s) for s in store.visible(store.sites, current_user(request))]


@router.delete("/sites/{sid}", status_code=204)
def delete_site(sid: str, request: Request) -> None:
    s = next((s for s in store.visible(store.sites, current_user(request)) if s["id"] == sid), None)
    if s is None:
        raise HTTPException(404, "Site not found")
    sites.unpublish(s)
    store.log("info", "sites", f"unpublished {s['slug']}", actor(request))


@public.get("/sites/{slug}")
def site_root(slug: str) -> RedirectResponse:
    return RedirectResponse(f"/api/sites/{slug}/", status_code=308)


@public.get("/sites/{slug}/{path:path}")
def serve_site(slug: str, path: str) -> FileResponse:
    p = sites.resolve_file(slug, path)
    if p is None:
        raise HTTPException(404, "Not found")
    if not path:
        rec = next((s for s in store.sites if s["slug"] == slug), None)
        if rec is not None:
            rec["visits"] = int(rec.get("visits", 0)) + 1
    headers = {"Content-Security-Policy": sites.SANDBOX_CSP, "X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache"}
    return FileResponse(p, headers=headers)


# ---------------------------------------------------------------- playbooks
@router.get("/playbooks")
def list_playbooks(request: Request) -> list[dict]:
    return playbooks.all_for(current_user(request))


@router.post("/playbooks", status_code=201)
def create_playbook(body: dict[str, Any], request: Request) -> dict:
    try:
        rec = playbooks.normalise(body, current_user(request))
    except ValueError as e:
        raise _bad(e) from e
    store.playbooks.insert(0, rec)
    store.save()
    return {**{k: v for k, v in rec.items() if k != "owner"}, "builtin": False}


@router.post("/playbooks/from-task/{task_id}", status_code=201)
def playbook_from_task(task_id: str, request: Request, body: dict[str, Any] | None = None) -> dict:
    t = store.task(task_id)
    if t is None or not store.owned(t, current_user(request)):
        raise HTTPException(404, "Task not found")
    body = body or {}
    prompt = body.get("prompt") or t.prompt.split("\n\nAttached files", 1)[0]
    mode = "research" if t.kind == "research" else "wide" if prompt.lower().startswith("wide research:") else "task"
    data = {
        "name": body.get("name") or t.title or "Saved task",
        "description": body.get("description") or f"Saved from {t.id}",
        "prompt": prompt,
        "mode": mode,
        "steps": body.get("steps") if "steps" in body else [s.title for s in t.steps][:8],
        "icon": "BookMarked",
        "category": "Saved",
    }
    return create_playbook(data, request)


@router.put("/playbooks/{pid}")
def update_playbook(pid: str, body: dict[str, Any], request: Request) -> dict:
    rec = next((p for p in store.visible(store.playbooks, current_user(request)) if p["id"] == pid), None)
    if rec is None:
        raise HTTPException(
            404 if not pid.startswith("pb-") else 403,
            "Built-in playbooks can't be edited — duplicate it instead" if pid.startswith("pb-") else "Playbook not found",
        )
    try:
        playbooks.normalise(body, rec.get("owner"), rec)
    except ValueError as e:
        raise _bad(e) from e
    store.save()
    return {**{k: v for k, v in rec.items() if k != "owner"}, "builtin": False}


@router.delete("/playbooks/{pid}", status_code=204)
def delete_playbook(pid: str, request: Request) -> None:
    rec = next((p for p in store.visible(store.playbooks, current_user(request)) if p["id"] == pid), None)
    if rec is None:
        raise HTTPException(404, "Playbook not found")
    store.playbooks.remove(rec)
    store.save()


@router.post("/playbooks/{pid}/run", status_code=201)
async def run_playbook(pid: str, request: Request, body: dict[str, Any] | None = None) -> dict:
    user = current_user(request)
    pb = playbooks.get(pid, user)
    if pb is None:
        raise HTTPException(404, "Playbook not found")
    body = body or {}
    try:
        prompt = playbooks.render(pb, body.get("values") or {})
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    atts = allowed_attachments([Attachment.model_validate(a) for a in body.get("attachments") or []], user)
    t = new_task(
        TaskCreate(prompt=prompt, tags=[pb.get("category") or "Playbook"], attachments=atts),
        user,
        actor(request),
        kind="research" if pb.get("mode") == "research" else None,
    )
    t.playbook_id = pid
    playbooks.count_use(pid)
    store.save()
    return t.dump()


# ---------------------------------------------------------------- connectors
def _public_base(request: Request) -> str:
    """Origin the browser sees: PUBLIC_URL, else the proxy's X-Forwarded-* headers, else the request URL.
    (Google only accepts redirect URIs registered for the client, so a spoofed header can't redirect elsewhere.)"""
    if settings.public_url:
        return settings.public_url.rstrip("/")
    host = request.headers.get("x-forwarded-host", "").split(",")[0].strip()
    if host:
        proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip() or request.url.scheme
        return f"{proto}://{host}"
    return str(request.base_url).rstrip("/")


def _redirect_uri(request: Request) -> str:
    return f"{_public_base(request)}/api/connectors/google/callback"


@router.get("/connectors")
def get_connectors(request: Request) -> dict:
    ensure_directory()
    return {**overview(), "googleRedirectUri": _redirect_uri(request)}


@router.put("/connectors/google/client")
def set_google_client(body: dict[str, Any], request: Request) -> dict:
    c = google.conf()
    if body.get("clientId") is not None:
        c["clientId"] = str(body["clientId"]).strip()
    if body.get("clientSecret"):
        c["clientSecret"] = str(body["clientSecret"]).strip()
    store.save()
    return get_connectors(request)


@router.post("/connectors/google/authorize")
def google_authorize(request: Request) -> dict:
    try:
        return {"url": google.authorize_url(_redirect_uri(request))}
    except ToolError as e:
        raise _bad(e) from e


@public.get("/connectors/mcp/oauth/callback")
async def mcp_oauth_callback(code: str = "", state: str = "", error: str = "", error_description: str = "") -> RedirectResponse:
    dest = f"{settings.frontend_url.rstrip('/')}/settings/connectors" if settings.frontend_url else "/settings/connectors"
    if error or not code:
        reason = (error_description or error or "no_code")[:120]
        return RedirectResponse(f"{dest}?{urlencode({'mcp': 'error', 'reason': reason})}")
    try:
        srv = await mcp_oauth.finish(state, code)
    except ToolError as e:
        store.log("warn", "connectors", f"MCP sign-in failed: {e}")
        return RedirectResponse(f"{dest}?{urlencode({'mcp': 'error', 'reason': str(e)[:120]})}")
    srv.pop("error", None)
    await _refresh(srv)
    store.ensure_tool_info(**mcp.directory_entry(srv))
    store.log("info", "connectors", f"{srv['name']} connected ({len(srv.get('tools') or [])} tools)")
    store.save()
    return RedirectResponse(f"{dest}?{urlencode({'mcp': 'connected', 'name': srv['name']})}")


@public.get("/connectors/google/callback")
async def google_callback(request: Request, code: str = "", state: str = "", error: str = "") -> RedirectResponse:
    dest = f"{settings.frontend_url.rstrip('/')}/settings/connectors" if settings.frontend_url else "/settings/connectors"
    if error or not code:
        return RedirectResponse(f"{dest}?google=error&reason={error or 'no_code'}")
    try:
        await google.exchange_code(code, state)
    except ToolError as e:
        store.log("warn", "connectors", f"Google OAuth failed: {e}")
        return RedirectResponse(f"{dest}?google=error&reason=exchange_failed")
    ensure_directory()
    store.log("info", "connectors", f"Google connected ({google.conf().get('email') or 'account'})")
    store.save()
    return RedirectResponse(f"{dest}?google=connected")


@router.post("/connectors/google/token")
async def google_token(body: dict[str, Any], request: Request) -> dict:
    tok = str(body.get("accessToken") or "").strip()
    if not tok:
        raise HTTPException(422, "accessToken is required")
    await google.set_access_token(tok)
    ensure_directory()
    store.log("info", "connectors", "Google access token added", actor(request))
    return get_connectors(request)


@router.put("/connectors/google/services")
def google_services(body: dict[str, Any], request: Request) -> dict:
    svc = google.conf().setdefault("services", {})
    for k in google.SERVICES:
        if k in body:
            svc[k] = bool(body[k])
    store.save()
    return get_connectors(request)


@router.post("/connectors/github")
async def connect_github(body: dict[str, Any], request: Request) -> dict:
    try:
        await github.verify(str(body.get("token") or ""))
    except ToolError as e:
        raise _bad(e) from e
    ensure_directory()
    store.log("info", "connectors", f"GitHub connected as {github.conf().get('login')}", actor(request))
    return get_connectors(request)


@router.post("/connectors/slack")
async def connect_slack(body: dict[str, Any], request: Request) -> dict:
    try:
        await slack.verify(str(body.get("token") or ""))
    except ToolError as e:
        raise _bad(e) from e
    ensure_directory()
    store.log("info", "connectors", f"Slack connected ({slack.conf().get('team')})", actor(request))
    return get_connectors(request)


@router.delete("/connectors/{name}")
def disconnect(name: str, request: Request) -> dict:
    if name not in ("google", "github", "slack"):
        raise HTTPException(404, "Unknown connector")
    keep = {"clientId", "clientSecret", "services", "extraScopes"} if name == "google" else set()
    store.integrations[name] = {k: v for k, v in (store.integrations.get(name) or {}).items() if k in keep}
    store.log("info", "connectors", f"{name} disconnected", actor(request))
    store.save()
    return get_connectors(request)


def _mcp_fields(body: dict[str, Any], srv: dict[str, Any]) -> None:
    transport = str(body.get("transport") or srv.get("transport") or "http")
    if transport not in ("http", "stdio"):
        raise HTTPException(422, "transport must be http or stdio")
    srv["transport"] = transport
    for k in ("name", "url", "command"):
        if k in body:
            srv[k] = str(body[k] or "").strip()
    if "args" in body:
        args = body["args"]
        srv["args"] = [str(a) for a in (args if isinstance(args, list) else str(args).split())]
    for k in ("headers", "env"):  # secrets: "••••" keeps the stored value
        if isinstance(body.get(k), dict):
            old = srv.get(k) or {}
            srv[k] = {str(n): (old.get(n, "") if v == "••••" else str(v)) for n, v in body[k].items() if str(n).strip()}
    for k in ("enabled", "requireApproval"):
        if k in body:
            srv[k] = bool(body[k])
    if not srv.get("name"):
        raise HTTPException(422, "name is required")
    if transport == "http":
        if not str(srv.get("url") or "").startswith(("http://", "https://")):
            raise HTTPException(422, "url must start with http:// or https://")
        if settings.auth and settings.auth != "none":
            try:
                assert_public_url(srv["url"])  # multi-user servers must not reach internal hosts
            except ToolError as e:
                raise _bad(e) from e
    elif not srv.get("command"):
        raise HTTPException(422, "command is required for stdio servers")


async def _refresh(srv: dict[str, Any]) -> None:
    try:
        await mcp.refresh_tools(srv)
    except Exception as e:  # noqa: BLE001 — keep the server, show the error
        srv["error"] = str(e)[:300]
        srv.setdefault("tools", [])


@router.post("/connectors/mcp", status_code=201)
async def add_mcp(body: dict[str, Any], request: Request) -> dict:
    srv: dict[str, Any] = {"id": secrets.token_hex(4), "enabled": True, "requireApproval": True, "tools": []}
    _mcp_fields(body, srv)
    mcp.servers().append(srv)
    await _refresh(srv)
    info = store.ensure_tool_info(**mcp.directory_entry(srv))
    info.permission = "ask" if srv["requireApproval"] else "auto"  # type: ignore[assignment]
    store.log("info", "connectors", f"MCP server added: {srv['name']} ({len(srv['tools'])} tools)", actor(request))
    store.save()
    return mcp.public(srv)


@router.put("/connectors/mcp/{sid}")
async def update_mcp(sid: str, body: dict[str, Any]) -> dict:
    srv = mcp.server(sid)
    if srv is None:
        raise HTTPException(404, "MCP server not found")
    _mcp_fields(body, srv)
    info = store.ensure_tool_info(**mcp.directory_entry(srv))
    if "requireApproval" in body:
        info.permission = "ask" if srv["requireApproval"] else "auto"  # type: ignore[assignment]
    if any(k in body for k in ("url", "command", "args", "headers", "env", "transport")):
        await _refresh(srv)
    store.save()
    return mcp.public(srv)


@router.post("/connectors/mcp/{sid}/refresh")
async def refresh_mcp(sid: str) -> dict:
    srv = mcp.server(sid)
    if srv is None:
        raise HTTPException(404, "MCP server not found")
    await _refresh(srv)
    store.save()
    return mcp.public(srv)


# ---------------------------------------------------------------- connector catalog (official MCP servers)
def _mcp_redirect(request: Request) -> str:
    return f"{_public_base(request)}/api/connectors/mcp/oauth/callback"


@router.get("/connectors/catalog")
def get_catalog(request: Request) -> dict:
    ok = mcp.stdio_allowed()
    added: dict[str, list[str]] = {}
    for s in mcp.servers():
        if s.get("preset"):
            added.setdefault(s["preset"], []).append(s["id"])
    return {
        "presets": [{**catalog.public(p, ok), "servers": added.get(p["id"], [])} for p in catalog.PRESETS],
        "redirectUri": _mcp_redirect(request),
        "googleConnected": google.connected(),
    }


@router.post("/connectors/catalog/{pid}", status_code=201)
async def add_from_catalog(pid: str, body: dict[str, Any], request: Request) -> dict:
    try:
        built = catalog.build(pid, body.get("method"), body.get("values") or {})
    except ToolError as e:
        raise _bad(e) from e
    if built["transport"] == "stdio" and not mcp.stdio_allowed():
        raise HTTPException(422, "Local (stdio) servers are disabled on this host. Set NEXORA_MCP_STDIO=1 to allow them.")
    srv: dict[str, Any] = {"id": secrets.token_hex(4), "enabled": True, "requireApproval": True, "tools": []}
    _mcp_fields({k: built[k] for k in ("name", "transport", "url", "command", "args", "headers", "env") if k in built}, srv)
    srv.update({k: built[k] for k in ("preset", "method", "category", "description", "auth", "oauth") if built.get(k)})
    mcp.servers().append(srv)
    out: dict[str, Any] = {}
    if srv.get("auth") == "oauth":
        try:
            out["authorizeUrl"] = await mcp_oauth.start(srv, _mcp_redirect(request))
        except ToolError as e:
            srv["error"] = str(e)[:300]
    else:
        if srv.get("auth") == "google":
            m = catalog.method(catalog.get(pid), srv.get("method"))
            if not google.connected() or not google.request_scope(m["scope"]):
                out["googleReconnect"] = True
                srv["error"] = "Reconnect Google in Settings → Connectors to grant BigQuery access."
        if not out.get("googleReconnect"):
            await _refresh(srv)
    info = store.ensure_tool_info(**mcp.directory_entry(srv))
    info.permission = "ask"  # type: ignore[assignment]
    store.log("info", "connectors", f"Connector added from catalog: {srv['name']}", actor(request))
    store.save()
    return {**out, "server": mcp.public(srv)}


@router.post("/connectors/mcp/{sid}/authorize")
async def authorize_mcp(sid: str, request: Request) -> dict:
    srv = mcp.server(sid)
    if srv is None:
        raise HTTPException(404, "MCP server not found")
    if srv.get("transport") != "http":
        raise HTTPException(422, "Only remote (http) servers use sign-in")
    srv["auth"] = "oauth"
    try:
        url = await mcp_oauth.start(srv, _mcp_redirect(request))
    except ToolError as e:
        srv["error"] = str(e)[:300]
        store.save()
        raise _bad(e) from e
    return {"url": url}


@router.delete("/connectors/mcp/{sid}", status_code=204)
def delete_mcp(sid: str) -> None:
    srv = mcp.server(sid)
    if srv is None:
        raise HTTPException(404, "MCP server not found")
    mcp.servers().remove(srv)
    store.tools = [t for t in store.tools if t.id != f"mcp-{sid}"]
    store.save()


# ---------------------------------------------------------------- web search engines
@router.get("/settings/search")
def get_search() -> dict:
    return {**search.public(), "chat": (store.preferences.get("search") or {}).get("chat", True) is not False}


@router.put("/settings/search")
def put_search(body: dict[str, Any], request: Request) -> dict:
    c = store.preferences.setdefault("search", {})
    if "provider" in body:
        p = str(body["provider"] or "auto").lower()
        if p != "auto" and p not in search.ENGINES:
            raise HTTPException(422, f"Unknown search engine: {p}")
        c["provider"] = p
    if isinstance(body.get("keys"), dict):
        keys = c.setdefault("keys", {})
        for k, v in body["keys"].items():
            if k not in search.KEYED or v == "••••":
                continue
            if v:
                keys[k] = str(v).strip()
            else:
                keys.pop(k, None)
    if "searxngUrl" in body:
        url = str(body["searxngUrl"] or "").strip().rstrip("/")
        if url and not url.startswith(("http://", "https://")):
            raise HTTPException(422, "SearXNG URL must start with http:// or https://")
        c["searxngUrl"] = url
    if "chat" in body:
        c["chat"] = bool(body["chat"])
    store.log("info", "search", "Search settings updated", actor(request))
    store.save()
    return get_search()


@router.post("/settings/search/test")
async def test_search(body: dict[str, Any]) -> dict:
    engine = body.get("engine")
    if engine and engine not in search.ENGINES:
        raise HTTPException(422, f"Unknown search engine: {engine}")
    try:
        results, used, notes = await search.search(str(body.get("query") or "latest AI news"), 5, [engine] if engine else None)
    except ToolError as e:
        return {"ok": False, "error": str(e), "results": []}
    return {"ok": True, "engine": used, "notes": notes, "results": results}


# ---------------------------------------------------------------- notification channels
@router.get("/notify")
def get_notify() -> dict:
    return {**notify.public(), "smtpConfigured": notify.smtp_configured()}


@router.put("/notify/email")
def put_notify_email(body: dict[str, Any]) -> dict:
    em = notify.conf()["email"]
    if "enabled" in body:
        em["enabled"] = bool(body["enabled"])
    if "to" in body:
        to = body["to"] if isinstance(body["to"], list) else str(body["to"]).replace(";", ",").split(",")
        em["to"] = [a.strip() for a in to if "@" in a.strip()][:20]
    if "events" in body:
        em["events"] = [e for e in body["events"] if e in notify.EVENTS]
    if isinstance(body.get("smtp"), dict):
        s = em.setdefault("smtp", {})
        for k in ("host", "port", "user", "from", "tls"):
            if k in body["smtp"]:
                s[k] = body["smtp"][k]
        if body["smtp"].get("password"):
            s["password"] = str(body["smtp"]["password"])
        if not s.get("host"):
            em.pop("smtp", None)
    store.save()
    return get_notify()


@router.post("/notify/webhooks", status_code=201)
def add_webhook(body: dict[str, Any]) -> dict:
    hook = {"id": secrets.token_hex(4), "enabled": True, "events": ["task.completed", "task.failed", "approval.needed"], "format": "json"}
    _hook_fields(body, hook)
    if not body.get("secret") and hook["format"] == "json":
        hook["secret"] = secrets.token_urlsafe(24)
    notify.conf()["webhooks"].append(hook)
    store.save()
    return {**get_notify(), "secret": hook.get("secret")}  # shown once so the receiver can verify signatures


def _hook_fields(body: dict[str, Any], hook: dict[str, Any]) -> None:
    if "url" in body:
        url = str(body["url"] or "").strip()
        if not url.startswith(("https://", "http://")):
            raise HTTPException(422, "Webhook URL must start with https://")
        if settings.auth and settings.auth != "none":
            try:
                assert_public_url(url)
            except ToolError as e:
                raise _bad(e) from e
        hook["url"] = url
    if not hook.get("url"):
        raise HTTPException(422, "url is required")
    if "name" in body:
        hook["name"] = str(body["name"] or "")[:60]
    if "format" in body:
        if body["format"] not in ("json", "slack", "discord"):
            raise HTTPException(422, "format must be json, slack or discord")
        hook["format"] = body["format"]
    if "events" in body:
        hook["events"] = [e for e in body["events"] if e in notify.EVENTS]
    if "enabled" in body:
        hook["enabled"] = bool(body["enabled"])
    if body.get("secret"):
        hook["secret"] = str(body["secret"])


@router.put("/notify/webhooks/{hid}")
def update_webhook(hid: str, body: dict[str, Any]) -> dict:
    hook = next((h for h in notify.conf()["webhooks"] if h["id"] == hid), None)
    if hook is None:
        raise HTTPException(404, "Webhook not found")
    _hook_fields(body, hook)
    store.save()
    return get_notify()


@router.delete("/notify/webhooks/{hid}", status_code=204)
def delete_webhook(hid: str) -> None:
    hooks = notify.conf()["webhooks"]
    hook = next((h for h in hooks if h["id"] == hid), None)
    if hook is None:
        raise HTTPException(404, "Webhook not found")
    hooks.remove(hook)
    store.save()


@router.post("/notify/test")
async def test_notify(body: dict[str, Any]) -> dict:
    target = str(body.get("channel") or "")
    data = {"title": "Test notification", "body": "Nexora can reach this channel. 🎉", "link": notify._link("/settings/notifications"), "timestamp": 0}
    try:
        if target == "email":
            to = notify.conf()["email"].get("to") or []
            if not to:
                return {"ok": False, "message": "Add at least one recipient first."}
            await notify.send_email(list(to), "[Nexora] Test notification", "Nexora can reach this inbox.\n\n— Nexora")
            ok, detail = True, f"Sent to {', '.join(to)}"
        else:
            hook = next((h for h in notify.conf()["webhooks"] if h["id"] == target), None)
            if hook is None:
                raise HTTPException(404, "Webhook not found")
            ok, detail = await notify.post_webhook(hook, "test", data)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001 — report delivery problems to the UI
        ok, detail = False, f"{type(e).__name__}: {e}"
    notify._log(target if target == "email" else f"webhook:{target}", "test", ok, detail)
    store.save()
    return {"ok": ok, "message": detail}
