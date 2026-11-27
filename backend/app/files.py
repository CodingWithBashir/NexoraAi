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


def copy_attachments(attachments: list[Attachment], workdir: Path) -> list[str]:
    """Copy uploaded attachments into ``workdir/uploads/`` so tools can read them. Returns relative paths."""
    out: list[str] = []
    for a in attachments:
        if not a.id or not a.id.startswith("upload:"):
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
