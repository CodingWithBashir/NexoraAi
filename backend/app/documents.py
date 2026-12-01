"""Text and table extraction for uploaded documents (PDF, Word, Excel, CSV, text, HTML).

Used by the ``read_document`` tool, chat attachments, the knowledge base and file previews.
Parsers are imported lazily so a missing optional library only disables that one format.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

TEXT_EXT = {
    "txt",
    "md",
    "markdown",
    "py",
    "js",
    "ts",
    "vue",
    "json",
    "yaml",
    "yml",
    "toml",
    "ini",
    "log",
    "sh",
    "sql",
    "css",
    "html",
    "htm",
    "xml",
    "eml",
    "rst",
}
IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp", "svg"}
TABLE_EXT = {"csv", "tsv", "xlsx", "xlsm"}


class DocumentError(Exception):
    pass


def ext_of(path: Path | str) -> str:
    return Path(path).suffix.lstrip(".").lower()


def extract_text(path: Path, limit: int = 200_000) -> str:
    """Best-effort plain text of a document, clipped to ``limit`` characters."""
    ext = ext_of(path)
    if ext == "pdf":
        text = _pdf_text(path)
    elif ext == "docx":
        text = _docx_text(path)
    elif ext == "pptx":
        from .office import read_slides  # noqa: PLC0415

        parts = []
        for i, s in enumerate(read_slides(path)["slides"], 1):
            body = s.get("bullets", []) + s.get("left", []) + s.get("right", []) + s.get("text", []) + ([s["quote"]] if s.get("quote") else [])
            parts.append(f"## Slide {i}: {s.get('title') or ''}\n" + "\n".join(f"- {b}" for b in body) + (f"\nNotes: {s['notes']}" if s.get("notes") else ""))
        text = "\n\n".join(parts)
    elif ext in TABLE_EXT:
        rows = read_table(path, max_rows=2_000)
        text = "\n".join("\t".join(r) for r in rows["rows"])
        if rows.get("sheets") and len(rows["sheets"]) > 1:
            text = f"(sheet {rows['sheet']} of {', '.join(rows['sheets'])})\n" + text
    elif ext in ("html", "htm"):
        from .tools.builtin import html_to_text  # noqa: PLC0415 — avoid import cycle

        title, body = html_to_text(path.read_text(encoding="utf-8", errors="replace"))
        text = f"# {title}\n\n{body}" if title else body
    elif ext in TEXT_EXT or not ext:
        text = path.read_text(encoding="utf-8", errors="replace")
    elif ext in IMAGE_EXT:
        raise DocumentError("Images have no text layer (OCR is not available)")
    else:
        raw = path.read_bytes()[:limit]
        if b"\x00" in raw[:4096]:
            raise DocumentError(f"Unsupported binary format: .{ext}")
        text = raw.decode("utf-8", errors="replace")
    return text[:limit] + ("\n…[truncated]" if len(text) > limit else "")


def _pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader  # noqa: PLC0415
    except ImportError as e:  # pragma: no cover
        raise DocumentError("PDF support needs pypdf") from e
    reader = PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages[:300]):
        pages.append(f"--- page {i + 1} ---\n{(page.extract_text() or '').strip()}")
    return "\n\n".join(pages)


def _docx_text(path: Path) -> str:
    try:
        import docx  # noqa: PLC0415
    except ImportError as e:  # pragma: no cover
        raise DocumentError("Word support needs python-docx") from e
    d = docx.Document(str(path))
    parts: list[str] = []
    for p in d.paragraphs:
        if not p.text.strip():
            continue
        style = (p.style.name or "").lower() if p.style is not None else ""
        if style.startswith("heading"):
            level = "".join(ch for ch in style if ch.isdigit()) or "1"
            parts.append("#" * min(int(level), 6) + " " + p.text)
        else:
            parts.append(p.text)
    for t in d.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n\n".join(parts)


def read_table(path: Path, sheet: str | None = None, max_rows: int = 200) -> dict[str, Any]:
    """Rows of a CSV/TSV/XLSX as lists of strings: ``{"rows", "sheets", "sheet", "truncated"}``."""
    ext = ext_of(path)
    if ext in ("csv", "tsv"):
        text = path.read_text(encoding="utf-8", errors="replace")
        dialect = "excel-tab" if ext == "tsv" else csv.Sniffer().sniff(text[:4096], delimiters=",;\t|") if text.strip() else "excel"
        rows = list(csv.reader(io.StringIO(text), dialect))
        return {"rows": rows[:max_rows], "sheets": [], "sheet": None, "truncated": len(rows) > max_rows}
    if ext in ("xlsx", "xlsm"):
        try:
            from openpyxl import load_workbook  # noqa: PLC0415
        except ImportError as e:  # pragma: no cover
            raise DocumentError("Excel support needs openpyxl") from e
        wb = load_workbook(str(path), read_only=True, data_only=True)
        name = sheet if sheet in wb.sheetnames else wb.sheetnames[0]
        ws = wb[name]
        rows: list[list[str]] = []
        truncated = False
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i >= max_rows:
                truncated = True
                break
            rows.append(["" if v is None else str(v) for v in row])
        wb.close()
        return {"rows": rows, "sheets": wb.sheetnames, "sheet": name, "truncated": truncated}
    raise DocumentError(f"Not a table: .{ext}")


def preview(path: Path) -> dict[str, Any]:
    """What the Files preview pane renders for a stored file."""
    ext = ext_of(path)
    size = path.stat().st_size
    if ext in IMAGE_EXT:
        return {"kind": "image", "size": size}
    if ext == "pdf":
        out: dict[str, Any] = {"kind": "pdf", "size": size}
        try:
            from pypdf import PdfReader  # noqa: PLC0415

            reader = PdfReader(str(path))
            out["pages"] = len(reader.pages)
            out["text"] = extract_text(path, 60_000)
        except Exception as e:  # noqa: BLE001 — preview must not fail on a malformed PDF
            out["error"] = str(e)
        return out
    if ext == "pptx":
        try:
            from .office import read_slides  # noqa: PLC0415

            return {"kind": "slides", "size": size, **read_slides(path)}
        except Exception as e:  # noqa: BLE001
            return {"kind": "binary", "size": size, "error": f"Could not read the deck: {e}"}
    if ext in ("html", "htm"):
        return {"kind": "html", "size": size, "text": path.read_text(encoding="utf-8", errors="replace")[:60_000], "lang": "html"}
    if ext in TABLE_EXT:
        try:
            return {"kind": "table", "size": size, **read_table(path)}
        except Exception as e:  # noqa: BLE001
            return {"kind": "binary", "size": size, "error": str(e)}
    try:
        text = extract_text(path, 60_000)
    except DocumentError as e:
        return {"kind": "binary", "size": size, "error": str(e)}
    kind = "markdown" if ext in ("md", "markdown") or ext == "docx" else "code" if ext in TEXT_EXT - {"txt", "log", "eml"} else "text"
    if ext == "json":
        try:
            text = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            pass
    return {"kind": kind, "size": size, "text": text, "lang": ext}
