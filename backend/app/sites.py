"""Published websites: the agent builds a static site in its sandbox and publishes a snapshot of it.

A published site is copied to ``<workspace>/_sites/<slug>/`` and served publicly (no sign-in) at
``/api/sites/<slug>/``. Responses carry a ``Content-Security-Policy: sandbox`` header so site scripts run
in an opaque origin and can never call the Nexora API with the visitor's credentials.
"""

from __future__ import annotations

import re
import secrets
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import settings
from .store import store
from .tools.base import ToolError, human_size, safe_path

MAX_FILES = 2_000
MAX_BYTES = 50 * 1024 * 1024
SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", ".cache"}
SANDBOX_CSP = "sandbox allow-scripts allow-forms allow-popups allow-modals allow-downloads; frame-ancestors *"


def sites_root() -> Path:
    return settings.workspace / "_sites"


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "site"
    return f"{s}-{secrets.token_hex(3)}"


def site_url(slug: str) -> str:
    base = settings.public_url.rstrip("/") if settings.public_url else ""
    return f"{base}/api/sites/{slug}/"


def _rewrite_root_paths(html: str, slug: str) -> str:
    """Root-relative asset URLs (``/assets/x.js``, Vite's default) would escape the site's sub-path."""
    prefix = f"/api/sites/{slug}/"
    return re.sub(r'((?:src|href|action)\s*=\s*["\'])/(?!/|api/sites/)', lambda m: m.group(1) + prefix, html)


def publish(workdir: Path, rel_dir: str, name: str, task_id: str, owner: str | None, entry: str = "index.html", slug: str | None = None) -> dict[str, Any]:
    src = safe_path(workdir, rel_dir or ".")
    if src.is_file():
        entry, src = src.name, src.parent
    if not src.is_dir():
        raise ToolError(f"Folder not found in the workspace: {rel_dir}")
    files = [p for p in src.rglob("*") if p.is_file() and not (set(p.relative_to(src).parts) & SKIP_DIRS)]
    if not files:
        raise ToolError("Nothing to publish: the folder is empty")
    if not (src / entry).is_file():
        htmls = [p for p in files if p.suffix.lower() in (".html", ".htm")]
        if not htmls:
            raise ToolError(f"No {entry} (or any HTML file) in {rel_dir or 'the workspace'}. Build the site first.")
        entry = str(htmls[0].relative_to(src))
    if len(files) > MAX_FILES:
        raise ToolError(f"Too many files ({len(files)} > {MAX_FILES}); publish the build output folder (e.g. dist/)")
    total = sum(p.stat().st_size for p in files)
    if total > MAX_BYTES:
        raise ToolError(f"Site is too large ({human_size(total)} > {human_size(MAX_BYTES)})")

    existing = next((s for s in store.sites if s["slug"] == slug), None) if slug else None
    if existing is None:  # re-publishing from the same task + folder updates the site in place
        existing = next((s for s in store.sites if s.get("taskId") == task_id and s.get("sourceDir") == (rel_dir or ".")), None)
    slug = existing["slug"] if existing else slugify(name)
    dest = sites_root() / slug
    tmp = sites_root() / f".{slug}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    for p in files:
        rel = p.relative_to(src)
        out = tmp / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix.lower() in (".html", ".htm"):
            out.write_text(_rewrite_root_paths(p.read_text(encoding="utf-8", errors="replace"), slug), encoding="utf-8")
        else:
            shutil.copy2(p, out)
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)

    now = datetime.now().isoformat(timespec="seconds")
    rec = existing or {"id": store.next_id("site"), "slug": slug, "createdAt": now, "owner": owner, "visits": 0}
    rec.update(
        {"name": name or slug, "taskId": task_id, "sourceDir": rel_dir or ".", "entry": entry, "files": len(files), "size": human_size(total), "updatedAt": now}
    )
    if existing is None:
        store.sites.insert(0, rec)
    store.save()
    return {**rec, "url": site_url(slug)}


def public(site: dict[str, Any]) -> dict[str, Any]:
    return {**{k: v for k, v in site.items() if k != "owner"}, "url": site_url(site["slug"])}


def unpublish(site: dict[str, Any]) -> None:
    shutil.rmtree(sites_root() / site["slug"], ignore_errors=True)
    store.sites.remove(site)
    store.save()


def resolve_file(slug: str, path: str) -> Path | None:
    site = next((s for s in store.sites if s["slug"] == slug), None)
    if site is None:
        return None
    root = sites_root() / slug
    try:
        p = safe_path(root, path or site.get("entry", "index.html"))
    except ToolError:
        return None
    if p.is_dir():
        p = p / "index.html"
    if not p.is_file() and "." not in Path(path).name:  # SPA fallback for client-side routes
        p = root / site.get("entry", "index.html")
    return p if p.is_file() else None
