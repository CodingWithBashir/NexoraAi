"""File ids → paths, and upload storage.

File ids used across the API:

* ``NX-148:report.md`` — a file a task produced (``<workspace>/NX-148/report.md``)
* ``upload:<uid>/<name>`` — a user upload (``<workspace>/_uploads/<uid>/<name>``)
* ``project:<pid>/<path>`` — a file inside a project (``<workspace>/projects/<pid>/<path>``)
"""

from __future__ import annotations

import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from .config import settings
from .documents import ext_of
from .schemas import Attachment, FileItem
from .tools.base import ToolError, human_size, safe_path

MAX_UPLOAD = 25 * 1024 * 1024


def uploads_root() -> Path:
    return settings.workspace / "_uploads"


def projects_root() -> Path:
    return settings.workspace / "projects"


def clean_name(name: str) -> str:
    name = Path(name or "file").name
    name = re.sub(r"[^\w.\- ()]+", "_", name).strip(" .") or "file"
    return name[:120]


def resolve(file_id: str) -> Path:
    """Path for a file id; raises ``ToolError`` for ids that escape their root or have no stored content."""
    if file_id.startswith("upload:"):
        return safe_path(uploads_root(), file_id[len("upload:") :])
    if file_id.startswith("project:"):
        return safe_path(projects_root(), file_id[len("project:") :])
    if ":" in file_id:
        task_id, rel = file_id.split(":", 1)
        if not re.fullmatch(r"[A-Za-z0-9_-]+", task_id):
            raise ToolError("Bad file id")
        return safe_path(settings.workspace / task_id, rel)
    raise ToolError("Demo file has no stored content")


def save_upload(filename: str, data: bytes, owner: str | None) -> FileItem:
    if len(data) > MAX_UPLOAD:
        raise ToolError(f"File too large ({human_size(len(data))}; limit {human_size(MAX_UPLOAD)})")
    uid = uuid.uuid4().hex[:12]
    name = clean_name(filename)
    dest = uploads_root() / uid / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return FileItem(
        id=f"upload:{uid}/{name}",
        name=name,
        type=ext_of(name) or "txt",
        size=human_size(len(data)),
        modified=datetime.now().strftime("Today %H:%M"),
        source="Upload",
        folder="Uploads",
        owner=owner,
    )


def can_access(file_id: str, user: str | None) -> bool:
    """Uploads must belong to the user, task outputs to one of the user's tasks, project files to their project.

    Single-user mode (``user is None``) can access everything.
    """
    from .store import store  # noqa: PLC0415 — avoid an import cycle

    if user is None:
        return True
    if file_id.startswith("project:"):
        pid = file_id[len("project:") :].split("/", 1)[0]
        p = next((p for p in store.projects if p.get("id") == pid), None)
        return bool(p and store.owned(p, user))
    if file_id.startswith("upload:"):
        f = next((f for f in store.files if f.id == file_id), None)
        return bool(f and store.owned(f, user))
    t = store.task(file_id.split(":", 1)[0])
    return bool(t and t.owner == user)


def allowed_attachments(attachments: list[Attachment] | None, user: str | None) -> list[Attachment]:
    """Drop attachments the user may not read (ids are client-supplied)."""
    return [a for a in attachments or [] if not a.id or can_access(a.id, user)]


def copy_attachments(attachments: list[Attachment], workdir: Path) -> list[str]:
    """Copy attached files (uploads or other task outputs) into ``workdir/uploads/`` so tools can read them. Returns relative paths."""
    out: list[str] = []
    for a in attachments:
        if not a.id or ":" not in a.id:
            continue
        try:
            src = resolve(a.id)
        except ToolError:
            continue
        if not src.is_file():
            continue
        dest = workdir / "uploads" / src.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        out.append(f"uploads/{src.name}")
    return out
