"""Connector catalog: presets, token auth, and the full MCP OAuth 2.1 flow (discovery → DCR → PKCE → refresh)."""

import base64
import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import httpx

from app.connectors import catalog, mcp
from app.connectors import http as conn_http
from app.store import store
from app.tools.base import ToolContext
from app.tools.registry import available_tools

MCP_URL = "https://mcp.linear.app/mcp"
AUTH = "https://auth.linear.test"


def _mcp_reply(msg: dict) -> httpx.Response:
    if "id" not in msg:
        return httpx.Response(202)
    if msg["method"] == "initialize":
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": msg["id"], "result": {"serverInfo": {"name": "linear"}, "capabilities": {}}})
    if msg["method"] == "tools/list":
        tool = {"name": "list_issues", "description": "List issues", "inputSchema": {"type": "object", "properties": {}}}
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": msg["id"], "result": {"tools": [tool]}})
    if msg["method"] == "tools/call":
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": msg["id"], "result": {"content": [{"type": "text", "text": "3 issues"}]}})
    return httpx.Response(400)


def _oauth_server():
    seen: dict = {"challenge": None, "grants": [], "auth": []}
    tokens = {"tok1", "tok2"}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if request.method == "DELETE":
            return httpx.Response(204)
        if url.startswith(MCP_URL) and request.method == "POST":
            bearer = request.headers.get("authorization", "").removeprefix("Bearer ")
            seen["auth"].append(bearer)
            if bearer not in tokens:
                meta = "https://mcp.linear.app/.well-known/oauth-protected-resource/mcp"
                return httpx.Response(401, headers={"WWW-Authenticate": f'Bearer resource_metadata="{meta}"'})
            return _mcp_reply(json.loads(request.content))
        if url == "https://mcp.linear.app/.well-known/oauth-protected-resource/mcp":
            return httpx.Response(200, json={"resource": MCP_URL, "authorization_servers": [AUTH], "scopes_supported": ["read", "write"]})
        if url == f"{AUTH}/.well-known/oauth-authorization-server":
            return httpx.Response(
                200,
                json={
                    "issuer": AUTH,
                    "authorization_endpoint": f"{AUTH}/authorize",
                    "token_endpoint": f"{AUTH}/token",
                    "registration_endpoint": f"{AUTH}/register",
                    "code_challenge_methods_supported": ["S256"],
                },
            )
        if url == f"{AUTH}/register":
            body = json.loads(request.content)
            assert body["token_endpoint_auth_method"] == "none" and body["redirect_uris"]
            return httpx.Response(201, json={"client_id": "nexora-cid", "token_endpoint_auth_method": "none"})
        if url == f"{AUTH}/token":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            seen["grants"].append(form)
            assert form["client_id"] == "nexora-cid" and form["resource"] == MCP_URL
            if form["grant_type"] == "authorization_code":
                digest = base64.urlsafe_b64encode(hashlib.sha256(form["code_verifier"].encode()).digest()).rstrip(b"=").decode()
                if form["code"] != "good-code" or digest != seen["challenge"]:
                    return httpx.Response(400, json={"error": "invalid_grant"})
                return httpx.Response(200, json={"access_token": "tok1", "refresh_token": "r1", "expires_in": 3600, "token_type": "Bearer"})
            if form["grant_type"] == "refresh_token" and form["refresh_token"] == "r1":
                return httpx.Response(200, json={"access_token": "tok2", "expires_in": 3600, "token_type": "Bearer"})
            return httpx.Response(400, json={"error": "invalid_grant"})
        return httpx.Response(404)

    return httpx.MockTransport(handler), seen


async def test_catalog_lists_official_presets(client):
    data = (await client.get("/api/connectors/catalog")).json()
    ids = {p["id"] for p in data["presets"]}
    assert {"notion", "linear", "vercel", "supabase", "atlassian", "stripe", "aws", "bigquery", "databricks"} <= ids
    assert data["redirectUri"] == "http://test/api/connectors/mcp/oauth/callback"
    linear = next(p for p in data["presets"] if p["id"] == "linear")
    assert [m["id"] for m in linear["methods"]] == ["oauth", "token"]
    assert all("pattern" not in f for p in data["presets"] for m in p["methods"] for f in m["fields"])


async def test_catalog_oauth_flow_end_to_end(client, tmp_path):
    transport, seen = _oauth_server()
    conn_http.TRANSPORT = transport
    try:
        r = await client.post("/api/connectors/catalog/linear", json={"method": "oauth"})
        assert r.status_code == 201, r.text
        out = r.json()
        sid = out["server"]["id"]
        auth_url = urlsplit(out["authorizeUrl"])
        q = {k: v[0] for k, v in parse_qs(auth_url.query).items()}
        assert f"{auth_url.scheme}://{auth_url.netloc}{auth_url.path}" == f"{AUTH}/authorize"
        assert q["client_id"] == "nexora-cid" and q["code_challenge_method"] == "S256" and q["resource"] == MCP_URL
        assert q["redirect_uri"] == "http://test/api/connectors/mcp/oauth/callback" and q["scope"] == "read write"
        seen["challenge"] = q["code_challenge"]

        bad = await client.get("/api/connectors/mcp/oauth/callback", params={"code": "good-code", "state": "forged"})
        assert bad.status_code in (302, 307) and "mcp=error" in bad.headers["location"]

        cb = await client.get("/api/connectors/mcp/oauth/callback", params={"code": "good-code", "state": q["state"]})
        assert cb.status_code in (302, 307) and "mcp=connected" in cb.headers["location"]
        replay = await client.get("/api/connectors/mcp/oauth/callback", params={"code": "good-code", "state": q["state"]})
        assert "mcp=error" in replay.headers["location"]

        srv = mcp.server(sid)
        assert srv["oauth"]["access_token"] == "tok1" and [t["name"] for t in srv["tools"]] == ["list_issues"]
        pub = (await client.get("/api/connectors/catalog")).json()
        assert sid in next(p for p in pub["presets"] if p["id"] == "linear")["servers"]
        listed = (await client.get("/api/connectors")).json()
        assert "tok1" not in json.dumps(listed) and "r1" not in json.dumps(mcp.public(srv))
        assert mcp.public(srv)["oauth"]["connected"] is True

        srv["oauth"]["expires_at"] = 1  # expired → refresh before the call
        tool = next(t for t in available_tools() if t.name == "mcp_linear_list_issues")
        res = await tool.run({}, ToolContext(task_id="t-cat", workdir=tmp_path))
        assert "3 issues" in res.output
        assert seen["grants"][-1]["grant_type"] == "refresh_token" and seen["auth"][-1] == "tok2"
    finally:
        conn_http.TRANSPORT = None


async def test_catalog_token_method_and_validation(client):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "DELETE":
            return httpx.Response(204)
        calls.append((str(request.url), request.headers.get("authorization")))
        return _mcp_reply(json.loads(request.content))

    conn_http.TRANSPORT = httpx.MockTransport(handler)
    try:
        r = await client.post("/api/connectors/catalog/render", json={"method": "token", "values": {"token": "rnd_123"}})
        assert r.status_code == 201, r.text
        srv = r.json()["server"]
        assert srv["headers"] == {"Authorization": "••••"} and srv["preset"] == "render" and srv["tools"]
        assert calls[0] == ("https://mcp.render.com/mcp", "Bearer rnd_123")
        assert store.tool(f"mcp-{srv['id']}").name == "Render"

        missing = await client.post("/api/connectors/catalog/render", json={"method": "token", "values": {}})
        assert missing.status_code == 400 and "required" in missing.json()["detail"]
        bad = await client.post("/api/connectors/catalog/databricks", json={"values": {"host": "evil.com/x?", "token": "t"}})
        assert bad.status_code == 400
        assert (await client.post("/api/connectors/catalog/nope", json={})).status_code == 400
    finally:
        conn_http.TRANSPORT = None


def test_preset_urls_are_official_https():
    for p in catalog.PRESETS:
        if p["transport"] == "http":
            assert p["url"].startswith("https://"), p["id"]
        assert p["docs"].startswith("https://"), p["id"]
