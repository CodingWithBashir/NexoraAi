"""GitHub connector (personal access token): search, read files and issues; create issues and comments."""

from __future__ import annotations

import base64
from typing import Any

from ..store import store
from ..tools.base import Tool, ToolContext, ToolError, ToolResult, clip
from .http import client, fail

API = "https://api.github.com"


def conf() -> dict[str, Any]:
    return store.integrations.setdefault("github", {})


def connected() -> bool:
    return bool(conf().get("token"))


async def call(method: str, path: str, **kw: Any) -> Any:
    tok = conf().get("token") or ""
    if not tok:
        raise ToolError("GitHub is not connected — add a token in Settings → Connectors")
    headers = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    async with client() as http:
        r = await http.request(method, f"{API}{path}", headers=headers, **kw)
    if r.status_code >= 400:
        raise fail("GitHub", r)
    return r.json() if r.content else {}


async def verify(token: str) -> dict[str, Any]:
    conf()["token"] = token.strip()
    try:
        me = await call("GET", "/user")
    except ToolError:
        conf().pop("token", None)
        raise
    conf()["login"] = me.get("login")
    store.save()
    return conf()


def _repo(args: dict[str, Any]) -> str:
    repo = str(args.get("repo") or "").strip().removeprefix("https://github.com/").strip("/")
    if repo.count("/") != 1:
        raise ToolError("repo must be 'owner/name'")
    return repo


async def _search(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    kind = str(args.get("type") or "repositories")
    if kind not in ("repositories", "issues", "code"):
        raise ToolError("type must be repositories, issues or code")
    res = await call("GET", f"/search/{kind}", params={"q": str(args.get("query") or ""), "per_page": 10})
    items = res.get("items") or []
    if kind == "repositories":
        lines = [f"- {i['full_name']} ★{i['stargazers_count']} · {i.get('description') or ''} · {i['html_url']}" for i in items]
    elif kind == "issues":
        lines = [f"- {i['repository_url'].split('/repos/')[-1]}#{i['number']} [{i['state']}] {i['title']} · {i['html_url']}" for i in items]
    else:
        lines = [f"- {i['repository']['full_name']}:{i['path']} · {i['html_url']}" for i in items]
    return ToolResult(
        output=f"{res.get('total_count', len(items))} result(s):\n" + "\n".join(lines),
        detail=f"{kind}: {args.get('query', '')}"[:80],
        sources=[{"title": ln[2:80], "url": i["html_url"]} for ln, i in zip(lines, items, strict=False)][:5],
    )


async def _get_file(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    repo = _repo(args)
    params = {"ref": args["ref"]} if args.get("ref") else {}
    res = await call("GET", f"/repos/{repo}/contents/{str(args.get('path') or '').lstrip('/')}", params=params)
    if isinstance(res, list):
        return ToolResult(
            output="Directory:\n" + "\n".join(f"- {e['path']}{'/' if e['type'] == 'dir' else ''}" for e in res), detail=f"{repo}/{args.get('path', '')}"
        )
    text = base64.b64decode(res.get("content") or "").decode("utf-8", "replace")
    return ToolResult(
        output=clip(text, 30_000), detail=f"{repo}/{res.get('path')}", sources=[{"title": f"{repo}/{res.get('path')}", "url": res.get("html_url", "")}]
    )


async def _list_issues(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    repo = _repo(args)
    items = await call("GET", f"/repos/{repo}/issues", params={"state": str(args.get("state") or "open"), "per_page": 20})
    lines = [
        f"- #{i['number']} [{i['state']}] {i['title']} ({'PR' if i.get('pull_request') else 'issue'}, {i.get('comments', 0)} comments) · {i['html_url']}"
        for i in items
    ]
    return ToolResult(output="\n".join(lines) or "No issues.", detail=repo)


async def _create_issue(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    repo = _repo(args)
    i = await call(
        "POST", f"/repos/{repo}/issues", json={"title": str(args.get("title") or ""), "body": str(args.get("body") or ""), "labels": args.get("labels") or []}
    )
    return ToolResult(output=f"Created {repo}#{i['number']}: {i['html_url']}", detail=f"{repo}#{i['number']}", url=i["html_url"])


async def _comment(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: ARG001
    repo = _repo(args)
    c = await call("POST", f"/repos/{repo}/issues/{int(args.get('number') or 0)}/comments", json={"body": str(args.get("body") or "")})
    return ToolResult(output=f"Commented on {repo}#{args.get('number')}: {c.get('html_url')}", detail=f"{repo}#{args.get('number')}", url=c.get("html_url"))


S = {"type": "string"}
TOOLS = [
    Tool(
        "github_search",
        "c-github",
        "app",
        "Searching GitHub",
        "Search GitHub repositories, issues/PRs or code (GitHub search syntax).",
        {"type": "object", "properties": {"query": S, "type": {"type": "string", "enum": ["repositories", "issues", "code"]}}, "required": ["query"]},
        _search,
        summarize=lambda a: str(a.get("query", ""))[:80],
    ),
    Tool(
        "github_get_file",
        "c-github",
        "app",
        "Reading from GitHub",
        "Read a file (or list a directory) in a GitHub repository.",
        {"type": "object", "properties": {"repo": S, "path": S, "ref": S}, "required": ["repo"]},
        _get_file,
        summarize=lambda a: f"{a.get('repo', '')}/{a.get('path', '')}"[:80],
    ),
    Tool(
        "github_list_issues",
        "c-github",
        "app",
        "Listing issues",
        "List issues and pull requests of a repository.",
        {"type": "object", "properties": {"repo": S, "state": {"type": "string", "enum": ["open", "closed", "all"]}}, "required": ["repo"]},
        _list_issues,
        summarize=lambda a: str(a.get("repo", "")),
    ),
    Tool(
        "github_create_issue",
        "c-github",
        "app",
        "Creating issue",
        "Open a GitHub issue. Always requires approval.",
        {"type": "object", "properties": {"repo": S, "title": S, "body": S, "labels": {"type": "array", "items": S}}, "required": ["repo", "title"]},
        _create_issue,
        always_ask=True,
        risk="high",
        summarize=lambda a: f"{a.get('repo', '')} · {a.get('title', '')}"[:80],
    ),
    Tool(
        "github_comment",
        "c-github",
        "app",
        "Commenting",
        "Comment on a GitHub issue or PR. Always requires approval.",
        {"type": "object", "properties": {"repo": S, "number": {"type": "integer"}, "body": S}, "required": ["repo", "number", "body"]},
        _comment,
        always_ask=True,
        risk="high",
        summarize=lambda a: f"{a.get('repo', '')}#{a.get('number', '')}",
    ),
]
DIRECTORY = [
    {
        "id": "c-github",
        "name": "GitHub",
        "description": "Search code, read files and issues; open issues and comments.",
        "category": "Code",
        "permission": "auto",
        "icon": "Github",
    }
]


def tools() -> list[Tool]:
    return TOOLS if connected() else []


def public() -> dict[str, Any]:
    return {"connected": connected(), "login": conf().get("login"), "tools": [t.name for t in tools()]}
