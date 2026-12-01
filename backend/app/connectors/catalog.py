"""Connector catalog: one-click presets for the official MCP servers of popular apps.

Each preset becomes an ordinary MCP server record (see ``mcp.py``), so tools, approvals, logs and
removal work exactly like a hand-added server. Every URL / package below is the vendor's own server.

Auth methods:
  oauth   — "Sign in": MCP OAuth 2.1 with dynamic client registration + PKCE (``mcp_oauth.py``).
            Optional ``clientId``/``clientSecret`` for providers that only accept pre-registered apps.
  token   — API key / personal access token sent as HTTP headers.
  env     — local (stdio) server; secrets passed as environment variables.
  google  — reuses the Google connector's sign-in (BigQuery).
  cli     — local command that uses a CLI login already present on the Nexora host.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlencode

from ..tools.base import ToolError

HOST = r"^[A-Za-z0-9][A-Za-z0-9.-]*[A-Za-z0-9]$"
SEGMENT = r"^[A-Za-z0-9_$-]+$"


def _f(fid: str, label: str, **kw: Any) -> dict[str, Any]:
    return {"id": fid, "label": label, "secret": False, "required": True, **kw}


def _secret(fid: str, label: str, **kw: Any) -> dict[str, Any]:
    return _f(fid, label, secret=True, **kw)


OAUTH = {"id": "oauth", "label": "Sign in", "kind": "oauth"}


def _bearer(label: str, help_text: str, extra: dict[str, str] | None = None, required: bool = True) -> dict[str, Any]:
    return {
        "id": "token",
        "label": label,
        "kind": "token",
        "fields": [_secret("token", label, help=help_text, required=required)],
        "headers": {"Authorization": "Bearer {token}", **(extra or {})},
    }


PRESETS: list[dict[str, Any]] = [
    # ------------------------------------------------------------------ work & projects
    {
        "id": "notion",
        "name": "Notion",
        "category": "Productivity",
        "color": "#e9e9e7",
        "description": "Search, read and update pages and databases in your workspace.",
        "transport": "http",
        "url": "https://mcp.notion.com/mcp",
        "docs": "https://developers.notion.com/docs/mcp",
        "methods": [OAUTH],
    },
    {
        "id": "linear",
        "name": "Linear",
        "category": "Productivity",
        "color": "#5e6ad2",
        "description": "Find, create and update issues, projects and comments.",
        "transport": "http",
        "url": "https://mcp.linear.app/mcp",
        "docs": "https://linear.app/docs/mcp",
        "methods": [OAUTH, _bearer("API key", "Linear → Settings → Security & access → Personal API keys")],
    },
    {
        "id": "atlassian",
        "name": "Jira & Confluence",
        "category": "Productivity",
        "color": "#2684ff",
        "description": "Atlassian Rovo MCP: Jira issues and Confluence pages.",
        "transport": "http",
        "url": "https://mcp.atlassian.com/v2/mcp",
        "docs": "https://support.atlassian.com/atlassian-rovo-mcp-server/",
        "methods": [OAUTH],
    },
    {
        "id": "asana",
        "name": "Asana",
        "category": "Productivity",
        "color": "#f06a6a",
        "description": "Tasks, projects, goals and portfolios.",
        "transport": "http",
        "url": "https://mcp.asana.com/v2/mcp",
        "docs": "https://developers.asana.com/docs/using-asanas-mcp-server",
        "note": "If Asana refuses automatic registration, create an app in the Asana developer console and enter its client ID under Advanced.",
        "methods": [OAUTH],
    },
    {
        "id": "clickup",
        "name": "ClickUp",
        "category": "Productivity",
        "color": "#7b68ee",
        "description": "Tasks, docs, comments and time tracking.",
        "transport": "http",
        "url": "https://mcp.clickup.com/mcp",
        "docs": "https://developer.clickup.com/docs/connect-an-ai-assistant-to-clickups-mcp-server",
        "methods": [OAUTH],
    },
    {
        "id": "monday",
        "name": "monday.com",
        "category": "Productivity",
        "color": "#ff3d57",
        "description": "Boards, items, updates and workspaces.",
        "transport": "http",
        "url": "https://mcp.monday.com/mcp",
        "docs": "https://developer.monday.com/apps/docs/mondaycom-mcp-integration",
        "methods": [OAUTH],
    },
    {
        "id": "airtable",
        "name": "Airtable",
        "category": "Productivity",
        "color": "#fcb400",
        "description": "Bases, tables and records.",
        "transport": "http",
        "url": "https://mcp.airtable.com/mcp",
        "docs": "https://support.airtable.com/docs/using-the-airtable-mcp-server",
        "methods": [OAUTH, _bearer("Personal access token", "airtable.com/create/tokens — grant the scopes and bases you need")],
    },
    {
        "id": "hubspot",
        "name": "HubSpot",
        "category": "Sales",
        "color": "#ff7a59",
        "description": "CRM contacts, companies, deals and tickets.",
        "transport": "http",
        "url": "https://mcp.hubspot.com",
        "docs": "https://developers.hubspot.com/mcp",
        "note": "HubSpot only accepts its own MCP auth apps: create one in your HubSpot developer account (redirect URL below) and enter its client ID and secret under Advanced.",
        "methods": [OAUTH],
    },
    # ------------------------------------------------------------------ design
    {
        "id": "figma",
        "name": "Figma",
        "category": "Design",
        "color": "#a259ff",
        "description": "Read designs, components, variables and generate code from frames.",
        "transport": "http",
        "url": "https://mcp.figma.com/mcp",
        "docs": "https://developers.figma.com/docs/figma-mcp-server/",
        "note": "Figma's remote server only admits approved clients. If sign-in is refused, run the Figma desktop app's local server and add http://127.0.0.1:3845/mcp as a custom server.",
        "methods": [OAUTH],
    },
    {
        "id": "canva",
        "name": "Canva",
        "category": "Design",
        "color": "#00c4cc",
        "description": "Search, create and export Canva designs.",
        "transport": "http",
        "url": "https://mcp.canva.com/mcp",
        "docs": "https://www.canva.dev/docs/mcp/",
        "methods": [OAUTH],
    },
    # ------------------------------------------------------------------ build & deploy
    {
        "id": "github",
        "name": "GitHub (MCP)",
        "category": "Developer",
        "color": "#8b949e",
        "description": "GitHub's official server: repos, issues, PRs, Actions and code search.",
        "transport": "http",
        "url": "https://api.githubcopilot.com/mcp/",
        "docs": "https://github.com/github/github-mcp-server",
        "methods": [_bearer("Personal access token", "github.com/settings/personal-access-tokens — fine-grained token")],
    },
    {
        "id": "vercel",
        "name": "Vercel",
        "category": "Developer",
        "color": "#ededed",
        "description": "Projects, deployments, logs and docs search.",
        "transport": "http",
        "url": "https://mcp.vercel.com",
        "docs": "https://vercel.com/docs/mcp/vercel-mcp",
        "methods": [OAUTH],
    },
    {
        "id": "supabase",
        "name": "Supabase",
        "category": "Developer",
        "color": "#3ecf8e",
        "description": "Tables, SQL, migrations, edge functions, logs and branches.",
        "transport": "http",
        "url": "https://mcp.supabase.com/mcp",
        "docs": "https://supabase.com/docs/guides/getting-started/mcp",
        "fields": [
            _f("project_ref", "Project ref", required=False, pattern=SEGMENT, help="Limit access to one project (recommended). Leave empty for all projects."),
            _f("read_only", "Read-only", type="bool", default=True, required=False, help="Run queries as a read-only Postgres user."),
        ],
        "query": {"project_ref": "{project_ref}", "read_only": "{read_only}"},
        "methods": [OAUTH, _bearer("Personal access token", "supabase.com/dashboard/account/tokens")],
    },
    {
        "id": "neon",
        "name": "Neon",
        "category": "Developer",
        "color": "#00e599",
        "description": "Serverless Postgres: projects, branches, SQL and migrations.",
        "transport": "http",
        "url": "https://mcp.neon.tech/mcp",
        "docs": "https://neon.com/docs/ai/neon-mcp-server",
        "methods": [OAUTH, _bearer("API key", "Neon Console → Account settings → API keys")],
    },
    {
        "id": "cloudflare",
        "name": "Cloudflare",
        "category": "Developer",
        "color": "#f38020",
        "description": "Workers, DNS, R2, D1, KV and the whole Cloudflare API.",
        "transport": "http",
        "url": "https://mcp.cloudflare.com/mcp",
        "docs": "https://developers.cloudflare.com/agents/model-context-protocol/mcp-servers-for-cloudflare/",
        "methods": [OAUTH, _bearer("API token", "dash.cloudflare.com/profile/api-tokens")],
    },
    {
        "id": "netlify",
        "name": "Netlify",
        "category": "Developer",
        "color": "#32e6e2",
        "description": "Create, deploy and manage Netlify sites (runs locally via npx, Node 22+).",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@netlify/mcp"],
        "docs": "https://docs.netlify.com/welcome/build-with-ai/netlify-mcp-server/",
        "methods": [
            {
                "id": "env",
                "label": "Access token",
                "kind": "env",
                "fields": [_secret("token", "Personal access token", help="app.netlify.com/user/applications#personal-access-tokens")],
                "env": {"NETLIFY_PERSONAL_ACCESS_TOKEN": "{token}"},
            }
        ],
    },
    {
        "id": "railway",
        "name": "Railway",
        "category": "Developer",
        "color": "#c049ff",
        "description": "Projects, services, deployments, variables and logs.",
        "transport": "http",
        "url": "https://mcp.railway.com",
        "docs": "https://docs.railway.com/cli/mcp",
        "methods": [
            OAUTH,
            {
                "id": "cli",
                "label": "Railway CLI",
                "kind": "cli",
                "transport": "stdio",
                "command": "railway",
                "args": ["mcp"],
                "help": "Uses `railway login` on the machine running Nexora.",
            },
        ],
    },
    {
        "id": "render",
        "name": "Render",
        "category": "Developer",
        "color": "#8a05ff",
        "description": "Services, deploys, logs, metrics and Postgres.",
        "transport": "http",
        "url": "https://mcp.render.com/mcp",
        "docs": "https://render.com/docs/mcp-server",
        "note": "A Render API key covers every workspace your account can reach.",
        "methods": [_bearer("API key", "dashboard.render.com → Account settings → API keys")],
    },
    {
        "id": "aws",
        "name": "AWS",
        "category": "Developer",
        "color": "#ff9900",
        "description": "AWS MCP Server: docs, API calls and agent skills via your local AWS profile (SigV4).",
        "transport": "stdio",
        "command": "uvx",
        "args": ["mcp-proxy-for-aws@latest", "https://aws-mcp.us-east-1.api.aws/mcp", "--metadata", "AWS_REGION={region}"],
        "docs": "https://docs.aws.amazon.com/agent-toolkit/",
        "note": "Needs uv and an AWS CLI profile on the Nexora host (`aws login --profile <name>`).",
        "methods": [
            {
                "id": "cli",
                "label": "AWS profile",
                "kind": "cli",
                "fields": [
                    _f("profile", "Profile", default="default", pattern=SEGMENT),
                    _f("region", "Region", default="us-east-1", pattern=r"^[a-z]{2}(-[a-z]+)+-\d$"),
                ],
                "env": {"AWS_PROFILE": "{profile}", "AWS_MCP_PROXY_PROFILES": "{profile}"},
            }
        ],
    },
    {
        "id": "huggingface",
        "name": "Hugging Face",
        "category": "AI",
        "color": "#ffd21e",
        "description": "Search models, datasets, Spaces and papers; run Gradio Spaces.",
        "transport": "http",
        "url": "https://huggingface.co/mcp",
        "docs": "https://huggingface.co/settings/mcp",
        "methods": [OAUTH, _bearer("Access token", "huggingface.co/settings/tokens (optional — leave empty for anonymous, limited access)", required=False)],
    },
    {
        "id": "stripe",
        "name": "Stripe",
        "category": "Finance",
        "color": "#635bff",
        "description": "Customers, payments, invoices, subscriptions and docs.",
        "transport": "http",
        "url": "https://mcp.stripe.com",
        "docs": "https://docs.stripe.com/mcp",
        "methods": [OAUTH, _bearer("Restricted key", "dashboard.stripe.com/apikeys — use a restricted key (rk_…) with only the access you need")],
    },
    # ------------------------------------------------------------------ data
    {
        "id": "mongodb",
        "name": "MongoDB",
        "category": "Data",
        "color": "#00ed64",
        "description": "Query and manage databases and Atlas (runs locally via npx).",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "mongodb-mcp-server@latest"],
        "docs": "https://github.com/mongodb-js/mongodb-mcp-server",
        "methods": [
            {
                "id": "env",
                "label": "Connection",
                "kind": "env",
                "fields": [
                    _secret("conn", "Connection string", required=False, placeholder="mongodb+srv://user:pass@cluster.mongodb.net/db"),
                    _f("atlas_id", "Atlas service account client ID", required=False),
                    _secret("atlas_secret", "Atlas service account secret", required=False),
                    _f("read_only", "Read-only", type="bool", default=True, required=False),
                ],
                "env": {
                    "MDB_MCP_CONNECTION_STRING": "{conn}",
                    "MDB_MCP_API_CLIENT_ID": "{atlas_id}",
                    "MDB_MCP_API_CLIENT_SECRET": "{atlas_secret}",
                    "MDB_MCP_READ_ONLY": "{read_only}",
                },
                "requireOne": ["conn", "atlas_id"],
            }
        ],
    },
    {
        "id": "snowflake",
        "name": "Snowflake",
        "category": "Data",
        "color": "#29b5e8",
        "description": "Snowflake-managed MCP server: Cortex Search, Analyst and SQL.",
        "transport": "http",
        "url": "https://{account}.snowflakecomputing.com/api/v2/databases/{database}/schemas/{schema}/mcp-servers/{server}",
        "docs": "https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents-mcp",
        "fields": [
            _f("account", "Account identifier", placeholder="myorg-myaccount", pattern=HOST, help="Use hyphens, not underscores."),
            _f("database", "Database", pattern=SEGMENT),
            _f("schema", "Schema", pattern=SEGMENT),
            _f("server", "MCP server name", pattern=SEGMENT),
        ],
        "methods": [
            _bearer(
                "Programmatic access token",
                "Snowsight → your profile → Programmatic access tokens",
                {"X-Snowflake-Authorization-Token-Type": "PROGRAMMATIC_ACCESS_TOKEN"},
            ),
            OAUTH,
        ],
    },
    {
        "id": "bigquery",
        "name": "BigQuery",
        "category": "Data",
        "color": "#4285f4",
        "description": "Google's managed BigQuery MCP server: datasets, schemas and SQL.",
        "transport": "http",
        "url": "https://bigquery.googleapis.com/mcp",
        "docs": "https://cloud.google.com/bigquery/docs/use-bigquery-mcp",
        "note": "Uses your Google connection. Nexora adds the BigQuery permission — reconnect Google once to grant it.",
        "methods": [{"id": "google", "label": "Google account", "kind": "google", "scope": "https://www.googleapis.com/auth/bigquery"}],
    },
    {
        "id": "databricks",
        "name": "Databricks",
        "category": "Data",
        "color": "#ff3621",
        "description": "Databricks managed MCP: SQL, Unity Catalog functions, Genie and Vector Search.",
        "transport": "http",
        "url": "https://{host}/api/2.0/mcp/{path}",
        "docs": "https://docs.databricks.com/aws/en/generative-ai/mcp/managed-mcp",
        "fields": [
            _f("host", "Workspace host", placeholder="dbc-1234abcd-5678.cloud.databricks.com", pattern=HOST),
            _f(
                "path",
                "Server",
                default="sql",
                pattern=r"^(sql|(functions|vector-search)/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+|genie/[A-Za-z0-9_-]+)$",
                help="sql · functions/<catalog>/<schema> · vector-search/<catalog>/<schema> · genie/<space_id>",
            ),
        ],
        "methods": [_bearer("Access token", "Workspace → Settings → Developer → Access tokens")],
    },
]

BY_ID = {p["id"]: p for p in PRESETS}
OAUTH_CLIENT_FIELDS = [_f("clientId", "OAuth client ID", required=False), _secret("clientSecret", "OAuth client secret", required=False)]


def get(pid: str) -> dict[str, Any]:
    p = BY_ID.get(pid)
    if p is None:
        raise ToolError(f"Unknown connector preset: {pid}")
    return p


def method(preset: dict[str, Any], mid: str | None) -> dict[str, Any]:
    methods = preset["methods"]
    for m in methods:
        if m["id"] == (mid or methods[0]["id"]):
            return m
    raise ToolError(f"{preset['name']} has no '{mid}' connection method")


def fields(preset: dict[str, Any], m: dict[str, Any]) -> list[dict[str, Any]]:
    out = list(preset.get("fields") or []) + list(m.get("fields") or [])
    if m["kind"] == "oauth":
        out += [{**f, "advanced": True} for f in OAUTH_CLIENT_FIELDS]
    return out


def _values(preset: dict[str, Any], m: dict[str, Any], raw: dict[str, Any]) -> dict[str, str]:
    vals: dict[str, str] = {}
    for f in fields(preset, m):
        v = raw.get(f["id"], f.get("default"))
        if f.get("type") == "bool":
            vals[f["id"]] = "true" if (v is True or str(v).lower() in ("1", "true", "yes", "on")) else ""
            continue
        v = "" if v is None else str(v).strip()
        if f["id"] == "account":
            v = v.lower().replace("_", "-").removesuffix(".snowflakecomputing.com")
        if f["id"] == "host":
            v = re.sub(r"^https?://", "", v).rstrip("/")
        if f["required"] and not v:
            raise ToolError(f"{f['label']} is required")
        if v and f.get("pattern") and not re.match(f["pattern"], v):
            raise ToolError(f"{f['label']} doesn't look right")
        vals[f["id"]] = v
    need = m.get("requireOne")
    if need and not any(vals.get(k) for k in need):
        raise ToolError("Enter " + " or ".join(next(f["label"] for f in fields(preset, m) if f["id"] == k) for k in need))
    return vals


def _fill(template: str, vals: dict[str, str]) -> str:
    return re.sub(r"\{(\w+)\}", lambda mt: vals.get(mt.group(1), ""), template)


def build(pid: str, mid: str | None, raw: dict[str, Any]) -> dict[str, Any]:
    """Server record (``mcp.py`` shape) for a preset + method + the user's values."""
    preset = get(pid)
    m = method(preset, mid)
    vals = _values(preset, m, raw)
    transport = m.get("transport") or preset["transport"]
    srv: dict[str, Any] = {
        "name": str(raw.get("name") or preset["name"]).strip()[:60],
        "transport": transport,
        "preset": pid,
        "method": m["id"],
        "category": preset["category"],
        "description": preset["description"],
        "auth": m["kind"] if m["kind"] in ("oauth", "google") else None,
        "headers": {},
        "env": {},
    }
    if transport == "http":
        url = _fill(preset["url"], vals)
        q = {k: _fill(v, vals) for k, v in (preset.get("query") or {}).items()}
        q = {k: v for k, v in q.items() if v}
        srv["url"] = f"{url}{'&' if '?' in url else '?'}{urlencode(q)}" if q else url
    else:
        srv["command"] = m.get("command") or preset["command"]
        srv["args"] = [_fill(a, vals) for a in (m.get("args") if "command" in m else preset.get("args")) or []]
    for name, tpl in (m.get("headers") or {}).items():
        v = _fill(tpl, vals)
        if v.strip() and v.strip() != "Bearer":  # optional token left empty → no header
            srv["headers"][name] = v
    if "token" in vals and not vals["token"]:
        srv["headers"] = {}
    for name, tpl in (m.get("env") or {}).items():
        if v := _fill(tpl, vals):
            srv["env"][name] = v
    if m["kind"] == "oauth" and vals.get("clientId"):
        srv["oauth"] = {
            "client": {
                "client_id": vals["clientId"],
                "client_secret": vals.get("clientSecret") or None,
                "auth_method": "client_secret_basic" if vals.get("clientSecret") else "none",
                "manual": True,
            }
        }
    return srv


def public(preset: dict[str, Any], stdio_ok: bool) -> dict[str, Any]:
    methods = []
    for m in preset["methods"]:
        local = (m.get("transport") or preset["transport"]) == "stdio"
        methods.append(
            {
                "id": m["id"],
                "label": m["label"],
                "kind": m["kind"],
                "help": m.get("help"),
                "fields": [{k: v for k, v in f.items() if k != "pattern"} for f in fields(preset, m)],
                "available": stdio_ok or not local,
                "reason": None if stdio_ok or not local else "Local servers are disabled on this Nexora host (NEXORA_MCP_STDIO=0).",
            }
        )
    return {
        "id": preset["id"],
        "name": preset["name"],
        "category": preset["category"],
        "color": preset["color"],
        "description": preset["description"],
        "docs": preset["docs"],
        "note": preset.get("note"),
        "transport": preset["transport"],
        "endpoint": preset.get("url") or " ".join([preset["command"], *preset.get("args", [])]),
        "methods": methods,
    }
