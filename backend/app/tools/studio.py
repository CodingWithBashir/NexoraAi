"""Deliverable tools: slide decks, charts, Word/PDF reports and published websites."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from ..office import CHART_TYPES, SLIDE_LAYOUTS, OfficeError, build_docx, build_pdf, build_slides, render_chart
from .base import Tool, ToolContext, ToolError, ToolResult, human_size, safe_path


def _dest(ctx: ToolContext, path: str, default: str, exts: tuple[str, ...]) -> tuple[Path, str]:
    rel = (path or default).strip().lstrip("/")
    if not rel.lower().endswith(exts):
        rel = rel.rsplit(".", 1)[0] + exts[0] if "." in Path(rel).name else rel + exts[0]
    return safe_path(ctx.workdir, rel), rel


async def _create_slides(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    dest, rel = _dest(ctx, str(args.get("path") or ""), "slides.pptx", (".pptx",))
    try:
        info = await asyncio.to_thread(build_slides, args, dest, ctx.workdir)
    except OfficeError as e:
        raise ToolError(str(e)) from e
    n = info["slides"]
    outline = "\n".join(f"{i + 1}. {s.get('title') or s.get('layout', '')}" for i, s in enumerate(args.get("slides") or []))
    return ToolResult(
        output=f"Created {rel}: {n} slides ({human_size(dest.stat().st_size)}).\n{outline}", detail=f"{rel} · {n} slides", artifacts=[rel], preview=outline
    )


async def _create_chart(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    dest, rel = _dest(ctx, str(args.get("path") or ""), "chart.png", (".png", ".svg"))
    try:
        c = await asyncio.to_thread(render_chart, args, dest, str(args.get("theme") or "light"))
    except OfficeError as e:
        raise ToolError(str(e)) from e
    return ToolResult(
        output=f"Rendered a {c['type']} chart with {len(c['series'])} series × {len(c['labels'])} points to {rel}. Embed it in documents with ![{c['title'] or 'Chart'}]({rel}).",
        detail=rel,
        artifacts=[rel],
        image=rel,
    )


async def _create_document(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    fmt = str(args.get("format") or "").lower().lstrip(".")
    path = str(args.get("path") or "")
    if not fmt:
        fmt = path.rsplit(".", 1)[-1].lower() if "." in path else "docx"
    if fmt not in ("docx", "pdf", "md"):
        raise ToolError("format must be docx, pdf or md")
    dest, rel = _dest(ctx, path, f"report.{fmt}", (f".{fmt}",))
    md = str(args.get("content") or "")
    if not md.strip():
        raise ToolError("content (Markdown) is empty")
    title = str(args.get("title") or "")
    try:
        if fmt == "docx":
            await asyncio.to_thread(build_docx, md, dest, ctx.workdir, title)
        elif fmt == "pdf":
            await asyncio.to_thread(build_pdf, md, dest, ctx.workdir, title)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text((f"# {title}\n\n" if title and not md.lstrip().startswith("# ") else "") + md, encoding="utf-8")
    except OfficeError as e:
        raise ToolError(str(e)) from e
    return ToolResult(output=f"Created {rel} ({human_size(dest.stat().st_size)}).", detail=rel, artifacts=[rel], preview=md[:20_000])


async def _publish_site(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    from ..sites import publish  # noqa: PLC0415 — imports the store

    rec = await asyncio.to_thread(
        publish, ctx.workdir, str(args.get("dir") or "."), str(args.get("name") or "Site"), ctx.task_id, ctx.owner, str(args.get("entry") or "index.html")
    )
    return ToolResult(
        output=f"Published “{rec['name']}” ({rec['files']} files, {rec['size']}) at {rec['url']} — anyone with the link can open it. Re-run publish_site on the same folder to update it.",
        detail=rec["url"],
        url=rec["url"],
    )


STUDIO_TOOLS: list[Tool] = [
    Tool(
        "create_slides",
        "t13",
        "slides",
        "Creating slides",
        "Create a 16:9 PowerPoint deck (.pptx) with native, editable charts. Layouts: "
        + ", ".join(SLIDE_LAYOUTS)
        + ". Keep 3–6 bullets per slide; use speaker notes for detail. Images must be workspace files (e.g. from create_chart).",
        {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "e.g. deck.pptx"},
                "title": {"type": "string"},
                "theme": {"type": "string", "enum": ["dark", "light"]},
                "slides": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "layout": {"type": "string", "enum": list(SLIDE_LAYOUTS)},
                            "title": {"type": "string"},
                            "subtitle": {"type": "string"},
                            "bullets": {"type": "array", "items": {"type": "string"}},
                            "left": {"type": "array", "items": {"type": "string"}},
                            "right": {"type": "array", "items": {"type": "string"}},
                            "leftTitle": {"type": "string"},
                            "rightTitle": {"type": "string"},
                            "chart": {"type": "object", "description": "{type, labels[], series:[{name, values[]}]}"},
                            "image": {"type": "string"},
                            "caption": {"type": "string"},
                            "quote": {"type": "string"},
                            "author": {"type": "string"},
                            "table": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
                            "stats": {"type": "array", "items": {"type": "object", "properties": {"value": {"type": "string"}, "label": {"type": "string"}}}},
                            "notes": {"type": "string"},
                        },
                    },
                },
            },
            "required": ["slides"],
        },
        _create_slides,
        summarize=lambda a: f"{a.get('path') or 'slides.pptx'} · {len(a.get('slides') or [])} slides",
    ),
    Tool(
        "create_chart",
        "t13",
        "chart",
        "Creating chart",
        f"Render a chart image (.png or .svg). Types: {', '.join(CHART_TYPES)}.",
        {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "e.g. charts/revenue.png"},
                "type": {"type": "string", "enum": list(CHART_TYPES)},
                "title": {"type": "string"},
                "labels": {"type": "array", "items": {"type": "string"}},
                "series": {
                    "type": "array",
                    "items": {"type": "object", "properties": {"name": {"type": "string"}, "values": {"type": "array", "items": {"type": "number"}}}},
                },
                "x_label": {"type": "string"},
                "y_label": {"type": "string"},
                "theme": {"type": "string", "enum": ["light", "dark"]},
            },
            "required": ["type", "series"],
        },
        _create_chart,
        summarize=lambda a: f"{a.get('type', 'bar')} · {a.get('path') or 'chart.png'}",
    ),
    Tool(
        "create_document",
        "t13",
        "file",
        "Writing document",
        "Write a formatted report from Markdown as Word (.docx), PDF or .md. Supports headings, lists, tables, quotes, code and images (![caption](chart.png) from the workspace).",
        {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "format": {"type": "string", "enum": ["docx", "pdf", "md"]},
                "title": {"type": "string"},
                "content": {"type": "string", "description": "Markdown body"},
            },
            "required": ["content"],
        },
        _create_document,
        summarize=lambda a: str(a.get("path") or f"report.{a.get('format') or 'docx'}"),
    ),
    Tool(
        "publish_site",
        "t14",
        "site",
        "Publishing site",
        "Publish a static website folder from the workspace (e.g. site/ or dist/ after a build) at a public, shareable URL. "
        "Use relative asset paths. Re-publishing the same folder updates the same URL.",
        {
            "type": "object",
            "properties": {"dir": {"type": "string", "description": "Folder with index.html"}, "name": {"type": "string"}, "entry": {"type": "string"}},
            "required": ["dir", "name"],
        },
        _publish_site,
        risk="medium",
        summarize=lambda a: f"{a.get('name') or 'site'} · {a.get('dir') or '.'}",
    ),
]
