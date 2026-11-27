"""Uploads, the file library (uploads + task outputs + demo files), previews, and the knowledge base."""

from __future__ import annotations

import asyncio
import shutil
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from ..auth import current_user, require_user
from ..documents import DocumentError, ext_of, extract_text, preview
from ..files import can_access, resolve, save_upload, uploads_root
from ..knowledge import allowed_sources, get_index
from ..schemas import FileItem
from ..store import store
from ..tools.base import ToolError, human_size

router = APIRouter(prefix="/api", tags=["files"], dependencies=[Depends(require_user)])


def _item(file_id: str, request: Request) -> FileItem:
    f = next((f for f in store.files if f.id == file_id), None)
    if not f or not store.owned(f, current_user(request)):
        raise HTTPException(404, "File not found")
    return f


def _authorize(file_id: str, request: Request) -> None:
    if not can_access(file_id, current_user(request)):
        raise HTTPException(404, "File not found")


def _path(file_id: str):
    try:
        p = resolve(file_id)
    except ToolError as e:
        raise HTTPException(404, str(e)) from e
    if not p.is_file():
        raise HTTPException(404, "File content not found")
    return p


@router.post("/uploads", status_code=201)
async def upload(request: Request, file: UploadFile = File(...)) -> dict:
    """Store a file; returns an attachment ``{id, name, type, size}`` usable in chat, tasks and the knowledge base."""
    data = await file.read()
    try:
        item = save_upload(file.filename or "file", data, current_user(request))
    except ToolError as e:
        raise HTTPException(413, str(e)) from e
    store.files.insert(0, item)
    store.save()
    return item.dump()


@router.get("/files")
def list_files(request: Request) -> list[dict]:
    out = []
    for f in store.visible(store.files, current_user(request)):
        d = f.dump()
        d["stored"] = ":" in f.id  # has real content (upload or task output), vs. demo entry
        out.append(d)
    return out


@router.get("/files/{file_id:path}/content")
def file_content(file_id: str, request: Request, download: bool = False) -> FileResponse:
    """Raw bytes. ``?download=1`` forces a download; otherwise images/PDFs render inline."""
    _authorize(file_id, request)
    p = _path(file_id)
    return FileResponse(p, filename=p.name, content_disposition_type="attachment" if download else "inline")


@router.get("/files/{file_id:path}/preview")
async def file_preview(file_id: str, request: Request) -> dict:
    _authorize(file_id, request)
    p = _path(file_id)
    return await asyncio.to_thread(preview, p)


@router.patch("/files/{file_id:path}")
def update_file(file_id: str, body: dict, request: Request) -> dict:
    f = _item(file_id, request)
    if "starred" in body:
        f.starred = bool(body["starred"]) or None
    if "folder" in body:
        f.folder = str(body["folder"] or "")
    store.save()
    return f.dump()


@router.delete("/files/{file_id:path}", status_code=204)
def delete_file(file_id: str, request: Request) -> None:
    f = _item(file_id, request)
    store.files.remove(f)
    if file_id.startswith("upload:"):
        try:
            shutil.rmtree(resolve(file_id).parent, ignore_errors=True)
        except ToolError:
            pass
    store.save()


# ---------------------------------------------------------------- knowledge base
@router.get("/knowledge")
def knowledge(request: Request) -> list[dict]:
    return [{k: v for k, v in s.items() if k != "owner"} for s in store.visible(store.knowledge_sources, current_user(request))]


@router.post("/knowledge", status_code=201)
async def add_knowledge(body: dict, request: Request) -> dict:
    """Index an uploaded file (``{"fileId": "upload:…"}``) or pasted text (``{"name", "text"}``)."""
    if body.get("fileId"):
        fid = str(body["fileId"])
        _authorize(fid, request)
        p = _path(fid)
        try:
            text = await asyncio.to_thread(extract_text, p, 2_000_000)
        except DocumentError as e:
            raise HTTPException(422, str(e)) from e
        name, kind = p.name, (ext_of(p) or "text").upper()
    elif body.get("text"):
        text, name, kind = str(body["text"]), str(body.get("name") or "Note"), "Note"
    else:
        raise HTTPException(422, "Send fileId or text")
    sid = store.next_id("k")
    n = await asyncio.to_thread(get_index().add, sid, name, text)
    src = {
        "id": sid,
        "name": name,
        "type": "PDF" if kind == "PDF" else kind if kind in ("Note", "DOCX", "XLSX", "CSV", "MD") else "File",
        "docs": 1,
        "chunks": n,
        "status": "Indexed",
        "updated": datetime.now().strftime("Today %H:%M"),
        "size": human_size(len(text.encode())),
        "fileId": body.get("fileId"),
        "owner": current_user(request),
    }
    store.knowledge_sources.insert(0, src)
    store.save()
    return {k: v for k, v in src.items() if k != "owner"}


@router.delete("/knowledge/{sid}", status_code=204)
def delete_knowledge(sid: str, request: Request) -> None:
    src = next((s for s in store.knowledge_sources if s.get("id") == sid), None)
    if not src or not store.owned(src, current_user(request)):
        raise HTTPException(404, "Source not found")
    store.knowledge_sources.remove(src)
    get_index().remove(sid)
    store.save()


@router.get("/knowledge/search")
def search_knowledge(q: str, request: Request, k: int = 6) -> list[dict]:
    hits = get_index().search(q, k=k, allowed=allowed_sources(current_user(request)))
    return [{"sourceId": h.source_id, "source": h.source, "chunk": h.chunk, "text": h.text, "score": h.score} for h in hits]


__all__ = ["router", "uploads_root"]
