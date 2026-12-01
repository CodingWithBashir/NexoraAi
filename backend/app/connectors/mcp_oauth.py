"""OAuth 2.1 for remote MCP servers (MCP authorization spec).

Flow, all automatic: the server answers 401 with ``WWW-Authenticate: Bearer resource_metadata=…`` →
protected-resource metadata names the authorization server → its metadata gives the endpoints →
Nexora registers itself as a public client (dynamic client registration, RFC 7591) → the user signs in
with PKCE (S256) → tokens are stored on the server record and refreshed when they expire.

Tokens never leave the backend: ``mcp.public()`` strips them, and the agent only sees tool results.
"""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import time
from typing import Any
from urllib.parse import urlencode, urlsplit, urlunsplit

from ..config import settings
from ..store import store
from ..tools.base import ToolError, assert_public_url
from .http import client

PENDING_TTL = 15 * 60


def _origin(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def resource_uri(url: str) -> str:
    """Canonical MCP server URI for the RFC 8707 ``resource`` parameter (no query or fragment)."""
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "", "", ""))


def _check(url: str) -> None:
    """Endpoints come from server-provided metadata: require https, and public hosts when multi-user."""
    if not url.startswith("https://") and not url.startswith(("http://localhost", "http://127.0.0.1")):
        raise ToolError(f"Refusing a non-HTTPS OAuth endpoint: {url[:120]}")
    if settings.auth and settings.auth != "none":
        assert_public_url(url)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


async def _get_json(c: Any, url: str) -> dict[str, Any] | None:
    try:
        r = await c.get(url, headers={"Accept": "application/json", "MCP-Protocol-Version": "2025-06-18"})
    except Exception:  # noqa: BLE001 — try the next candidate
        return None
    if r.status_code != 200:
        return None
    try:
        data = r.json()
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


async def discover(url: str) -> dict[str, Any]:
    """Authorization endpoints and scopes for an MCP server URL."""
    origin = _origin(url)
    path = urlsplit(url).path.rstrip("/")
    async with client() as c:
        meta_url = None
        try:
            r = await c.post(
                url,
                json={
                    "jsonrpc": "2.0",
                    "id": 0,
                    "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "nexora", "version": "1.0"}},
                },
                headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
            )
            m = re.search(r'resource_metadata="([^"]+)"', r.headers.get("www-authenticate", ""))
            meta_url = m.group(1) if m else None
        except Exception:  # noqa: BLE001, S110 — fall back to well-known locations
            pass
        prm = None
        for cand in [meta_url, f"{origin}/.well-known/oauth-protected-resource{path}", f"{origin}/.well-known/oauth-protected-resource"]:
            if cand and (prm := await _get_json(c, cand)) and prm.get("authorization_servers"):
                break
            prm = None
        issuer = str((prm or {}).get("authorization_servers", [origin])[0]).rstrip("/")
        io, ipath = _origin(issuer), urlsplit(issuer).path.rstrip("/")
        cands = (
            [
                f"{io}/.well-known/oauth-authorization-server{ipath}",
                f"{io}/.well-known/openid-configuration{ipath}",
                f"{issuer}/.well-known/openid-configuration",
            ]
            if ipath
            else [f"{io}/.well-known/oauth-authorization-server", f"{io}/.well-known/openid-configuration"]
        )
        meta = None
        for cand in cands:
            if (meta := await _get_json(c, cand)) and meta.get("authorization_endpoint") and meta.get("token_endpoint"):
                break
            meta = None
    if meta is None:  # 2025-03-26 spec fallback: default endpoints on the server's origin
        meta = {"authorization_endpoint": f"{io}/authorize", "token_endpoint": f"{io}/token", "registration_endpoint": f"{io}/register"}
    return {
        "authorization_endpoint": meta["authorization_endpoint"],
        "token_endpoint": meta["token_endpoint"],
        "registration_endpoint": meta.get("registration_endpoint"),
        "scopes": (prm or {}).get("scopes_supported") or [],
        "pkce": meta.get("code_challenge_methods_supported") or ["S256"],
    }


async def register(meta: dict[str, Any], redirect_uri: str) -> dict[str, Any]:
    reg = meta.get("registration_endpoint")
    if not reg:
        raise ToolError("This server doesn't support automatic sign-in for new apps. Connect it with an API key or token instead.")
    body = {
        "client_name": "Nexora",
        "redirect_uris": [redirect_uri],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    }
    async with client() as c:
        r = await c.post(reg, json=body, headers={"Accept": "application/json"})
    if r.status_code >= 400:
        raise ToolError(
            f"Client registration was refused ({r.status_code}): {r.text[:200]}. This server may only allow approved apps; use a token if it offers one."
        )
    data = r.json()
    if not data.get("client_id"):
        raise ToolError("Client registration returned no client_id")
    return {
        "client_id": data["client_id"],
        "client_secret": data.get("client_secret"),
        "auth_method": data.get("token_endpoint_auth_method") or ("client_secret_basic" if data.get("client_secret") else "none"),
        "redirect_uri": redirect_uri,
    }


def _pending() -> dict[str, Any]:
    p = store.integrations.setdefault("mcpOAuthPending", {})
    now = time.time()
    for k in [k for k, v in p.items() if now - v.get("created", 0) > PENDING_TTL]:
        p.pop(k, None)
    return p


async def start(srv: dict[str, Any], redirect_uri: str) -> str:
    """Authorization URL the browser should open to connect ``srv``."""
    oauth = srv.setdefault("oauth", {})
    meta = await discover(srv["url"])
    oauth["meta"] = meta
    for k in ("authorization_endpoint", "token_endpoint", "registration_endpoint"):
        if meta.get(k):
            _check(meta[k])
    cl = oauth.get("client")
    if cl and cl.get("manual"):
        cl["redirect_uri"] = redirect_uri  # user-registered app: the redirect URL must match theirs
    elif not cl or cl.get("redirect_uri") != redirect_uri:
        cl = oauth["client"] = await register(meta, redirect_uri)
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(24)
    _pending()[state] = {"sid": srv["id"], "verifier": verifier, "created": time.time()}
    q = {
        "response_type": "code",
        "client_id": cl["client_id"],
        "redirect_uri": redirect_uri,
        "code_challenge": _b64url(hashlib.sha256(verifier.encode()).digest()),
        "code_challenge_method": "S256",
        "state": state,
        "resource": resource_uri(srv["url"]),
    }
    if meta.get("scopes"):
        q["scope"] = " ".join(meta["scopes"])
    store.save()
    sep = "&" if "?" in meta["authorization_endpoint"] else "?"
    return f"{meta['authorization_endpoint']}{sep}{urlencode(q)}"


async def _token_request(srv: dict[str, Any], form: dict[str, str]) -> None:
    oauth = srv.get("oauth") or {}
    cl, meta = oauth.get("client") or {}, oauth.get("meta") or {}
    form = {**form, "client_id": cl.get("client_id", ""), "resource": resource_uri(srv["url"])}
    auth = None
    if cl.get("client_secret"):
        if cl.get("auth_method") == "client_secret_post":
            form["client_secret"] = cl["client_secret"]
        else:
            auth = (cl["client_id"], cl["client_secret"])
    async with client() as c:
        r = await c.post(meta["token_endpoint"], data=form, auth=auth, headers={"Accept": "application/json"})
    if r.status_code >= 400:
        raise ToolError(f"Token request failed ({r.status_code}): {r.text[:200]}")
    tok = r.json()
    if not tok.get("access_token"):
        raise ToolError("The server returned no access token")
    oauth["access_token"] = tok["access_token"]
    if tok.get("refresh_token"):
        oauth["refresh_token"] = tok["refresh_token"]
    exp = tok.get("expires_in")
    oauth["expires_at"] = time.time() + float(exp) - 60 if exp else None
    oauth.pop("needs_auth", None)
    srv["oauth"] = oauth


async def finish(state: str, code: str) -> dict[str, Any]:
    pend = _pending().pop(state, None)
    if not pend:
        raise ToolError("Sign-in link expired or was already used. Start again.")
    from .mcp import server  # noqa: PLC0415 — avoid an import cycle

    srv = server(pend["sid"])
    if srv is None:
        raise ToolError("The MCP server was removed")
    cl = (srv.get("oauth") or {}).get("client") or {}
    await _token_request(srv, {"grant_type": "authorization_code", "code": code, "redirect_uri": cl.get("redirect_uri", ""), "code_verifier": pend["verifier"]})
    store.save()
    return srv


async def bearer(srv: dict[str, Any], force_refresh: bool = False) -> str | None:
    """Current access token for ``srv`` (refreshing it when expired), or None if it has none."""
    oauth = srv.get("oauth") or {}
    if not oauth.get("access_token"):
        return None
    expired = oauth.get("expires_at") and time.time() > oauth["expires_at"]
    if (expired or force_refresh) and oauth.get("refresh_token"):
        try:
            await _token_request(srv, {"grant_type": "refresh_token", "refresh_token": oauth["refresh_token"]})
            store.save()
        except ToolError:
            oauth["needs_auth"] = True
            store.save()
            raise ToolError(f"{srv.get('name', 'MCP server')}: sign-in expired. Reconnect it in Settings → Connectors.") from None
    return oauth["access_token"]


def status(srv: dict[str, Any]) -> dict[str, Any] | None:
    oauth = srv.get("oauth")
    if not oauth:
        return None
    return {
        "connected": bool(oauth.get("access_token")),
        "needsAuth": bool(oauth.get("needs_auth")),
        "expiresAt": oauth.get("expires_at"),
        "refreshable": bool(oauth.get("refresh_token")),
    }
