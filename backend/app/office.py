"""Deliverable builders: slide decks (PPTX), charts (PNG/SVG), Word documents (DOCX) and PDF reports.

All builders take plain JSON-able specs (what the model sends as tool arguments) and write into the task
workspace. Markdown is the common content format for documents; a small block parser turns it into
headings, paragraphs, lists, tables, quotes, code and images, which each backend renders natively.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Nexora palette (matches the app's design tokens) — used for charts and slide themes.
PALETTE = ["#6e7bff", "#3ce0c8", "#f5b544", "#f2555a", "#3ccb7f", "#4cb3ff", "#c084fc", "#f97316"]
THEMES = {
    "dark": {"bg": "#0e0f13", "panel": "#171920", "text": "#eceef4", "muted": "#9aa0b4", "accent": "#6e7bff", "accent2": "#3ce0c8"},
    "light": {"bg": "#ffffff", "panel": "#f6f7f9", "text": "#14161c", "muted": "#5d6475", "accent": "#5563f0", "accent2": "#13a892"},
}
CHART_TYPES = ("bar", "column", "line", "area", "pie", "doughnut", "scatter")


class OfficeError(ValueError):
    """Bad spec — reported back to the model as a tool error."""


# --------------------------------------------------------------------------- markdown → blocks
@dataclass
class Block:
    kind: str  # heading | para | bullets | numbers | table | quote | code | image | rule
    text: str = ""
    level: int = 0
    items: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    src: str = ""


def parse_markdown(md: str) -> list[Block]:
    lines = md.replace("\r\n", "\n").split("\n")
    out: list[Block] = []
    i = 0
    para: list[str] = []

    def flush() -> None:
        if para:
            out.append(Block("para", " ".join(s.strip() for s in para)))
            para.clear()

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            flush()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            out.append(Block("code", "\n".join(code)))
            i += 1
            continue
        if not s:
            flush()
            i += 1
            continue
        if m := re.match(r"^(#{1,6})\s+(.*)$", s):
            flush()
            out.append(Block("heading", m.group(2).strip(), level=len(m.group(1))))
        elif re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", s):
            flush()
            out.append(Block("rule"))
        elif m := re.fullmatch(r"!\[([^\]]*)\]\(([^)\s]+)\)", s):
            flush()
            out.append(Block("image", m.group(1), src=m.group(2)))
        elif s.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(Block("quote", " ".join(quote)))
            continue
        elif s.startswith("|") and i + 1 < len(lines) and re.fullmatch(r"\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?", lines[i + 1].strip()):
            flush()
            rows = [_cells(s)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_cells(lines[i].strip()))
                i += 1
            out.append(Block("table", rows=rows))
            continue
        elif re.match(r"^[-*+]\s+", s) or re.match(r"^\d+[.)]\s+", s):
            flush()
            numbered = bool(re.match(r"^\d+[.)]\s+", s))
            items = []
            while i < len(lines) and (m2 := re.match(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$", lines[i])):
                items.append(m2.group(1).strip())
                i += 1
            out.append(Block("numbers" if numbered else "bullets", items=items))
            continue
        else:
            para.append(s)
        i += 1
    flush()
    return out


def _cells(row: str) -> list[str]:
    return [c.strip() for c in row.strip().strip("|").split("|")]


INLINE = re.compile(r"(\*\*[^*]+\*\*|__[^_]+__|\*[^*\s][^*]*\*|_[^_\s][^_]*_|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def inline_runs(text: str) -> list[tuple[str, str]]:
    """Split inline Markdown into (style, text) runs; style ∈ '', 'b', 'i', 'code', 'link:<url>'."""
    runs: list[tuple[str, str]] = []
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            runs.append(("", text[pos : m.start()]))
        tok = m.group(0)
        if tok.startswith(("**", "__")):
            runs.append(("b", tok[2:-2]))
        elif tok.startswith("`"):
            runs.append(("code", tok[1:-1]))
        elif tok.startswith("["):
            label, url = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", tok).groups()  # type: ignore[union-attr]
            runs.append((f"link:{url}", label))
        else:
            runs.append(("i", tok[1:-1]))
        pos = m.end()
    if pos < len(text):
        runs.append(("", text[pos:]))
    return runs


def plain(text: str) -> str:
    return "".join(t for _, t in inline_runs(text))


# --------------------------------------------------------------------------- charts
def _norm_chart(spec: dict[str, Any]) -> dict[str, Any]:
    kind = str(spec.get("type") or "bar").lower()
    if kind not in CHART_TYPES:
        raise OfficeError(f"Unknown chart type '{kind}'. Use one of: {', '.join(CHART_TYPES)}")
    labels = [str(x) for x in spec.get("labels") or []]
    series = spec.get("series") or []
    if isinstance(series, dict):
        series = [series]
    if not series and spec.get("values") is not None:
        series = [{"name": spec.get("title") or "Series 1", "values": spec["values"]}]
    clean = []
    for k, s in enumerate(series):
        try:
            vals = [float(v) for v in s.get("values") or []]
        except (TypeError, ValueError) as e:
            raise OfficeError(f"Series {k + 1} has non-numeric values") from e
        clean.append({"name": str(s.get("name") or f"Series {k + 1}"), "values": vals})
    if not clean or not any(s["values"] for s in clean):
        raise OfficeError("A chart needs at least one series with values")
    n = max(len(s["values"]) for s in clean)
    if not labels:
        labels = [str(i + 1) for i in range(n)]
    for s in clean:
        s["values"] = (s["values"] + [0.0] * len(labels))[: len(labels)]
    return {
        "type": kind,
        "labels": labels,
        "series": clean,
        "title": str(spec.get("title") or ""),
        "xLabel": str(spec.get("x_label") or spec.get("xLabel") or ""),
        "yLabel": str(spec.get("y_label") or spec.get("yLabel") or ""),
    }


def render_chart(spec: dict[str, Any], dest: Path, theme: str = "light") -> dict[str, Any]:
    """Render a chart with matplotlib to PNG or SVG (by ``dest`` suffix). Returns the normalised spec."""
    import matplotlib  # noqa: PLC0415 — heavy, import lazily

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    c = _norm_chart(spec)
    th = THEMES.get(theme, THEMES["light"])
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    fig.patch.set_facecolor(th["bg"])
    ax.set_facecolor(th["bg"])
    labels, series, kind = c["labels"], c["series"], c["type"]
    x = list(range(len(labels)))
    if kind in ("pie", "doughnut"):
        vals = series[0]["values"]
        wedges, *_ = ax.pie(
            vals,
            labels=labels,
            colors=PALETTE * (len(vals) // len(PALETTE) + 1),
            autopct="%1.0f%%",
            startangle=90,
            counterclock=False,
            wedgeprops={"width": 0.42 if kind == "doughnut" else 1, "edgecolor": th["bg"], "linewidth": 2},
            textprops={"color": th["text"], "fontsize": 9},
        )
        ax.axis("equal")
    else:
        width = 0.8 / max(1, len(series))
        for k, s in enumerate(series):
            col = PALETTE[k % len(PALETTE)]
            if kind in ("bar", "column"):
                pos = [i - 0.4 + width * (k + 0.5) for i in x]
                (ax.barh if kind == "bar" and len(labels) > 8 else ax.bar)(pos, s["values"], width * 0.92, label=s["name"], color=col)
            elif kind == "scatter":
                ax.scatter(x, s["values"], label=s["name"], color=col, s=36)
            else:
                ax.plot(x, s["values"], label=s["name"], color=col, linewidth=2.2, marker="o", markersize=3.5)
                if kind == "area":
                    ax.fill_between(x, s["values"], alpha=0.18, color=col)
        horizontal = kind == "bar" and len(labels) > 8
        (ax.set_yticks if horizontal else ax.set_xticks)(x)
        (ax.set_yticklabels if horizontal else ax.set_xticklabels)(
            labels, rotation=0 if horizontal or len(labels) <= 6 else 30, ha="right" if not horizontal and len(labels) > 6 else "center"
        )
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(th["muted"])
        ax.tick_params(colors=th["muted"], labelsize=9)
        ax.grid(axis="x" if horizontal else "y", color=th["muted"], alpha=0.2)
        ax.set_axisbelow(True)
        if c["xLabel"]:
            ax.set_xlabel(c["xLabel"], color=th["muted"])
        if c["yLabel"]:
            ax.set_ylabel(c["yLabel"], color=th["muted"])
        if len(series) > 1:
            ax.legend(frameon=False, labelcolor=th["text"], fontsize=9)
    if c["title"]:
        ax.set_title(c["title"], color=th["text"], fontsize=13, fontweight="bold", loc="left", pad=12)
    fig.tight_layout()
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, format=dest.suffix.lstrip(".").lower() or "png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return c


# --------------------------------------------------------------------------- slides (PPTX)
SLIDE_LAYOUTS = ("title", "section", "bullets", "two_column", "chart", "image", "quote", "table", "stats")


def _rgb(hex_: str):
    from pptx.dml.color import RGBColor  # noqa: PLC0415

    return RGBColor.from_string(hex_.lstrip("#").upper())


def build_slides(spec: dict[str, Any], dest: Path, workdir: Path) -> dict[str, Any]:
    """Build a 16:9 deck. Each slide: {layout, title, subtitle?, bullets?, left?, right?, chart?, image?,
    quote?, author?, table?, stats?, notes?}. Charts are native (editable) PowerPoint charts."""
    from pptx import Presentation  # noqa: PLC0415
    from pptx.chart.data import CategoryChartData  # noqa: PLC0415
    from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION  # noqa: PLC0415
    from pptx.util import Emu, Inches, Pt  # noqa: PLC0415

    slides = spec.get("slides") or []
    if not isinstance(slides, list) or not slides:
        raise OfficeError("Provide a non-empty 'slides' list")
    if len(slides) > 60:
        raise OfficeError("At most 60 slides per deck")
    th = THEMES.get(str(spec.get("theme") or "dark"), THEMES["dark"])
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    W, H = prs.slide_width, prs.slide_height
    blank = prs.slide_layouts[6]
    margin = Inches(0.7)

    def text_box(slide, x, y, w, h, text, size=18, color=None, bold=False, name=None, align=None):
        from pptx.enum.text import PP_ALIGN  # noqa: PLC0415

        tb = slide.shapes.add_textbox(x, y, w, h)
        if name:
            tb.name = name
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        _runs(p, str(text), size, color or th["text"], bold)
        if align == "center":
            p.alignment = PP_ALIGN.CENTER
        return tb

    def _runs(p, text, size, color, bold=False):
        for style, t in inline_runs(text):
            r = p.add_run()
            r.text = t
            r.font.size = Pt(size)
            r.font.color.rgb = _rgb(color)
            r.font.bold = bold or style == "b"
            r.font.italic = style == "i"
            if style == "code":
                r.font.name = "Consolas"
            if style.startswith("link:"):
                r.hyperlink.address = style[5:]

    def bullets(slide, x, y, w, h, items, size=20, name="Body"):
        tb = slide.shapes.add_textbox(x, y, w, h)
        tb.name = name
        tf = tb.text_frame
        tf.word_wrap = True
        for k, item in enumerate(items[:12]):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            sub = str(item).startswith(("  ", "\t"))
            p.level = 1 if sub else 0
            p.space_after = Pt(10)
            mark = p.add_run()
            mark.text = "–  " if sub else "●  "
            mark.font.size = Pt(size - 8 if not sub else size - 6)
            mark.font.color.rgb = _rgb(th["accent"])
            _runs(p, str(item).strip(), size - (3 if sub else 0), th["text"])
        return tb

    def background(slide, accent_bar=True):
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = _rgb(th["bg"])
        if accent_bar:
            bar = slide.shapes.add_shape(1, 0, 0, Inches(0.12), H)
            bar.fill.solid()
            bar.fill.fore_color.rgb = _rgb(th["accent"])
            bar.line.fill.background()

    def title(slide, text):
        text_box(slide, margin, Inches(0.45), W - 2 * margin, Inches(1.0), text, 30, bold=True, name="Title")

    count = 0
    for k, s in enumerate(slides):
        if not isinstance(s, dict):
            raise OfficeError(f"Slide {k + 1} must be an object")
        layout = str(s.get("layout") or ("chart" if s.get("chart") else "bullets" if s.get("bullets") else "title" if k == 0 else "bullets"))
        if layout not in SLIDE_LAYOUTS:
            raise OfficeError(f"Slide {k + 1}: unknown layout '{layout}' (use {', '.join(SLIDE_LAYOUTS)})")
        slide = prs.slides.add_slide(blank)
        if layout in ("title", "section"):
            background(slide, accent_bar=False)
            band = slide.shapes.add_shape(1, 0, H - Inches(0.18), W, Inches(0.18))
            band.fill.solid()
            band.fill.fore_color.rgb = _rgb(th["accent"])
            band.line.fill.background()
            text_box(
                slide,
                margin,
                Inches(2.4 if layout == "title" else 2.9),
                W - 2 * margin,
                Inches(1.5),
                s.get("title") or spec.get("title") or "Untitled",
                44 if layout == "title" else 36,
                bold=True,
                name="Title",
            )
            if s.get("subtitle"):
                text_box(slide, margin, Inches(3.9 if layout == "title" else 4.1), W - 2 * margin, Inches(1.0), s["subtitle"], 20, th["muted"], name="Subtitle")
        else:
            background(slide)
            title(slide, s.get("title") or "")
            top, body_h = Inches(1.55), H - Inches(2.1)
            if layout == "bullets":
                bullets(slide, margin, top, W - 2 * margin, body_h, s.get("bullets") or [])
            elif layout == "two_column":
                half = (W - 2 * margin - Inches(0.5)) // 2
                for col, (items, head) in enumerate(
                    ((s.get("left") or [], s.get("leftTitle") or s.get("left_title")), (s.get("right") or [], s.get("rightTitle") or s.get("right_title")))
                ):
                    x = margin + col * (half + Inches(0.5))
                    y = top
                    if head:
                        text_box(slide, x, y, half, Inches(0.6), head, 20, th["accent2"], bold=True, name=f"{('Left', 'Right')[col]}Title")
                        y += Inches(0.7)
                    bullets(slide, x, y, half, body_h - (y - top), items, 18, name=("Left", "Right")[col])
            elif layout == "chart":
                c = _norm_chart(s.get("chart") or {})
                data = CategoryChartData()
                data.categories = c["labels"]
                for ser in c["series"]:
                    data.add_series(ser["name"], ser["values"])
                xl = {
                    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
                    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
                    "line": XL_CHART_TYPE.LINE_MARKERS,
                    "area": XL_CHART_TYPE.AREA,
                    "pie": XL_CHART_TYPE.PIE,
                    "doughnut": XL_CHART_TYPE.DOUGHNUT,
                    "scatter": XL_CHART_TYPE.LINE_MARKERS,
                }[c["type"]]
                if c["type"] == "bar" and len(c["labels"]) <= 8:
                    xl = XL_CHART_TYPE.COLUMN_CLUSTERED
                side = s.get("bullets") or []
                cw = W - 2 * margin - (Inches(4.2) if side else 0)
                gf = slide.shapes.add_chart(xl, margin, top, cw, body_h, data)
                gf.name = "Chart"
                chart = gf.chart
                chart.font.size = Pt(12)
                chart.font.color.rgb = _rgb(th["muted"])
                chart.has_legend = len(c["series"]) > 1 or c["type"] in ("pie", "doughnut")
                if chart.has_legend:
                    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
                    chart.legend.include_in_layout = False
                plot = chart.plots[0]
                if c["type"] in ("pie", "doughnut"):
                    for idx, point in enumerate(plot.series[0].points):
                        point.format.fill.solid()
                        point.format.fill.fore_color.rgb = _rgb(PALETTE[idx % len(PALETTE)])
                else:
                    for idx, ser in enumerate(plot.series):
                        fmt = ser.format
                        if c["type"] in ("line", "scatter"):
                            fmt.line.color.rgb = _rgb(PALETTE[idx % len(PALETTE)])
                            fmt.line.width = Pt(2.5)
                        else:
                            fmt.fill.solid()
                            fmt.fill.fore_color.rgb = _rgb(PALETTE[idx % len(PALETTE)])
                if side:
                    bullets(slide, margin + cw + Inches(0.3), top, Inches(3.9), body_h, side, 16)
            elif layout == "image":
                img = s.get("image")
                if not img:
                    raise OfficeError(f"Slide {k + 1}: 'image' needs a workspace path")
                p = _ws_file(workdir, img)
                pic = slide.shapes.add_picture(str(p), margin, top, height=body_h)
                pic.name = f"Picture:{img}"
                if pic.width > W - 2 * margin:  # keep it on the slide
                    ratio = (W - 2 * margin) / pic.width
                    pic.width, pic.height = int(pic.width * ratio), int(pic.height * ratio)
                pic.left = int((W - pic.width) / 2)
                if s.get("caption"):
                    text_box(slide, margin, H - Inches(0.6), W - 2 * margin, Inches(0.4), s["caption"], 12, th["muted"], align="center", name="Caption")
            elif layout == "quote":
                text_box(slide, Inches(1.5), Inches(2.3), W - Inches(3), Inches(2.4), f"“{s.get('quote') or s.get('text') or ''}”", 32, bold=True, name="Quote")
                if s.get("author"):
                    text_box(slide, Inches(1.5), Inches(4.9), W - Inches(3), Inches(0.6), f"— {s['author']}", 18, th["accent2"], name="Author")
            elif layout == "table":
                rows = s.get("table") or []
                if not rows or not isinstance(rows, list):
                    raise OfficeError(f"Slide {k + 1}: 'table' must be a list of rows")
                rows = [[str(c) for c in r] for r in rows[:14]]
                ncol = max(len(r) for r in rows)
                shape = slide.shapes.add_table(len(rows), ncol, margin, top, W - 2 * margin, Emu(min(body_h, Inches(0.5) * len(rows))))
                shape.name = "Table"
                tbl = shape.table
                for ri, r in enumerate(rows):
                    for ci in range(ncol):
                        cell = tbl.cell(ri, ci)
                        cell.text = plain(r[ci]) if ci < len(r) else ""
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = _rgb(th["accent"] if ri == 0 else (th["panel"] if ri % 2 else th["bg"]))
                        para = cell.text_frame.paragraphs[0]
                        for run in para.runs:
                            run.font.size = Pt(14)
                            run.font.bold = ri == 0
                            run.font.color.rgb = _rgb("#ffffff" if ri == 0 else th["text"])
            elif layout == "stats":
                stats = (s.get("stats") or [])[:4]
                if not stats:
                    raise OfficeError(f"Slide {k + 1}: 'stats' needs [{{value, label}}]")
                cw = (W - 2 * margin - Inches(0.4) * (len(stats) - 1)) // len(stats)
                for i, st in enumerate(stats):
                    x = margin + i * (cw + Inches(0.4))
                    card = slide.shapes.add_shape(1, x, Inches(2.3), cw, Inches(2.6))
                    card.fill.solid()
                    card.fill.fore_color.rgb = _rgb(th["panel"])
                    card.line.color.rgb = _rgb(th["accent"])
                    text_box(
                        slide, x, Inches(2.6), cw, Inches(1.2), st.get("value", ""), 44, PALETTE[i % len(PALETTE)], bold=True, align="center", name="StatValue"
                    )
                    text_box(slide, x, Inches(3.8), cw, Inches(0.9), st.get("label", ""), 16, th["muted"], align="center", name="StatLabel")
        if s.get("notes"):
            slide.notes_slide.notes_text_frame.text = str(s["notes"])
        count += 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(dest))
    return {"slides": count}


def read_slides(path: Path) -> dict[str, Any]:
    """Structure of a deck for the in-app viewer: titles, text, tables, chart data, pictures, notes."""
    from pptx import Presentation  # noqa: PLC0415
    from pptx.util import Emu  # noqa: PLC0415

    prs = Presentation(str(path))
    out = []
    bg_dark = None
    for slide in prs.slides:
        item: dict[str, Any] = {"title": "", "subtitle": "", "bullets": [], "text": []}
        try:
            fill = slide.background.fill
            if fill.type == 1:
                rgb = str(fill.fore_color.rgb)
                item["bg"] = "#" + rgb
                if bg_dark is None:
                    bg_dark = sum(int(rgb[i : i + 2], 16) for i in (0, 2, 4)) < 384
        except Exception:  # noqa: BLE001, S110 — background is cosmetic
            pass
        for sh in slide.shapes:
            name = sh.name or ""
            if sh.has_chart if hasattr(sh, "has_chart") else False:
                ch = sh.chart
                try:
                    plot = ch.plots[0]
                    cats = [str(c) for c in plot.categories]
                    series = [{"name": s.name, "values": [float(v or 0) for v in s.values]} for s in plot.series]
                    ctype = str(ch.chart_type).split(" ")[0].lower()
                    kind = (
                        "pie"
                        if "pie" in ctype
                        else "doughnut"
                        if "doughnut" in ctype
                        else "line"
                        if "line" in ctype
                        else "area"
                        if "area" in ctype
                        else "bar"
                        if ctype.startswith("bar")
                        else "column"
                    )
                    item["chart"] = {"type": kind, "labels": cats, "series": series}
                except Exception:  # noqa: BLE001
                    item["chart"] = {"type": "column", "labels": [], "series": []}
            elif getattr(sh, "has_table", False) and sh.has_table:
                item["table"] = [[c.text for c in r.cells] for r in sh.table.rows]
            elif sh.shape_type == 13:  # picture
                item["picture"] = name.split(":", 1)[1] if name.startswith("Picture:") else True
            elif sh.has_text_frame and sh.text_frame.text.strip():
                text = sh.text_frame.text.strip()
                if name == "Title" and not item["title"]:
                    item["title"] = text
                elif name == "Subtitle":
                    item["subtitle"] = text
                elif name in ("Body", "Left", "Right"):
                    key = {"Body": "bullets", "Left": "left", "Right": "right"}[name]
                    item.setdefault(key, [])
                    item[key] += [re.sub(r"^[●–\s]+", "", ln).strip() for ln in text.split("\n") if ln.strip()]
                elif name in ("LeftTitle", "RightTitle", "Caption", "Author"):
                    item[name[0].lower() + name[1:]] = text.removeprefix("— ")
                elif name == "Quote":
                    item["quote"] = text.strip("“”")
                elif name == "StatValue":
                    item.setdefault("stats", []).append({"value": text, "label": ""})
                elif name == "StatLabel" and item.get("stats"):
                    item["stats"][-1]["label"] = text
                elif not item["title"] and sh.top is not None and sh.top < Emu(prs.slide_height // 5):
                    item["title"] = text
                else:
                    item["text"].append(text)
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                item["notes"] = notes
        out.append(item)
    return {"slides": out, "dark": bool(bg_dark)}


# --------------------------------------------------------------------------- DOCX
def build_docx(markdown: str, dest: Path, workdir: Path, title: str = "") -> dict[str, Any]:
    from docx import Document  # noqa: PLC0415
    from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: PLC0415
    from docx.shared import Inches, Pt, RGBColor  # noqa: PLC0415

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    accent = RGBColor.from_string("4F5BD5")

    def add_runs(p, text):
        for st, t in inline_runs(text):
            r = p.add_run(t)
            r.bold = st == "b"
            r.italic = st == "i"
            if st == "code":
                r.font.name = "Consolas"
                r.font.size = Pt(10)
            if st.startswith("link:"):
                r.font.color.rgb = accent
                r.underline = True

    if title:
        h = doc.add_heading(title, 0)
        h.runs[0].font.color.rgb = accent
    blocks = parse_markdown(markdown)
    n_img = 0
    for b in blocks:
        if b.kind == "heading":
            if title and b.level == 1 and plain(b.text) == title:
                continue
            doc.add_heading(plain(b.text), min(b.level, 4))
        elif b.kind == "para":
            add_runs(doc.add_paragraph(), b.text)
        elif b.kind in ("bullets", "numbers"):
            for it in b.items:
                add_runs(doc.add_paragraph(style="List Bullet" if b.kind == "bullets" else "List Number"), it)
        elif b.kind == "quote":
            p = doc.add_paragraph(style="Intense Quote")
            add_runs(p, b.text)
        elif b.kind == "code":
            p = doc.add_paragraph()
            r = p.add_run(b.text)
            r.font.name = "Consolas"
            r.font.size = Pt(9.5)
        elif b.kind == "table" and b.rows:
            ncol = max(len(r) for r in b.rows)
            t = doc.add_table(rows=len(b.rows), cols=ncol)
            t.style = "Light Grid Accent 1"
            for ri, row in enumerate(b.rows):
                for ci in range(ncol):
                    cell = t.cell(ri, ci)
                    cell.text = ""
                    add_runs(cell.paragraphs[0], row[ci] if ci < len(row) else "")
                    if ri == 0:
                        for r in cell.paragraphs[0].runs:
                            r.bold = True
        elif b.kind == "image":
            try:
                p = _ws_file(workdir, b.src)
            except OfficeError:
                doc.add_paragraph(f"[missing image: {b.src}]")
                continue
            doc.add_picture(str(p), width=Inches(6))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            if b.text:
                cap = doc.add_paragraph(b.text)
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap.runs[0].italic = True
            n_img += 1
        elif b.kind == "rule":
            doc.add_paragraph("―" * 30).alignment = WD_ALIGN_PARAGRAPH.CENTER
    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(dest))
    return {"blocks": len(blocks), "images": n_img}


# --------------------------------------------------------------------------- PDF
def _unicode_font() -> Path | None:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    try:
        import matplotlib  # noqa: PLC0415

        candidates.append(str(Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans.ttf"))
    except ImportError:
        pass
    return next((Path(c) for c in candidates if Path(c).is_file()), None)


def build_pdf(markdown: str, dest: Path, workdir: Path, title: str = "") -> dict[str, Any]:
    from fpdf import FPDF  # noqa: PLC0415

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(20, 18, 20)
    font = _unicode_font()
    family = "Helvetica"
    if font:
        family = "NX"
        bold = font.with_name(font.name.replace("Sans.ttf", "Sans-Bold.ttf").replace("Regular", "Bold"))
        pdf.add_font(family, "", str(font))
        pdf.add_font(family, "B", str(bold if bold.is_file() else font))
        pdf.add_font(family, "I", str(font))
        pdf.add_font(family, "BI", str(bold if bold.is_file() else font))

    def safe(t: str) -> str:
        return t if font else t.encode("latin-1", "replace").decode("latin-1")

    pdf.add_page()
    epw = pdf.w - pdf.l_margin - pdf.r_margin
    accent = (85, 99, 240)
    if title:
        pdf.set_font(family, "B", 22)
        pdf.set_text_color(*accent)
        pdf.multi_cell(epw, 10, safe(title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*accent)
        pdf.set_line_width(0.6)
        pdf.line(pdf.l_margin, pdf.get_y() + 1, pdf.l_margin + 30, pdf.get_y() + 1)
        pdf.ln(6)

    def md_inline(text: str) -> str:
        # fpdf2's markdown mode understands **bold**, __underline__ and --strike--; map *italic* to bold-free text.
        parts = []
        for st, t in inline_runs(text):
            t = safe(t).replace("**", "").replace("__", "").replace("--", "–")
            parts.append(f"**{t}**" if st == "b" else t)
        return "".join(parts)

    blocks = parse_markdown(markdown)
    pdf.set_text_color(25, 28, 36)
    for b in blocks:
        if b.kind == "heading":
            if title and b.level == 1 and plain(b.text) == title:
                continue
            pdf.ln(3)
            pdf.set_font(family, "B", {1: 18, 2: 15, 3: 13}.get(b.level, 12))
            pdf.set_text_color(*accent) if b.level <= 2 else pdf.set_text_color(25, 28, 36)
            pdf.multi_cell(epw, 8, safe(plain(b.text)), new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(25, 28, 36)
            pdf.ln(1)
        elif b.kind == "para":
            pdf.set_font(family, "", 11)
            pdf.multi_cell(epw, 6, md_inline(b.text), markdown=True, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        elif b.kind in ("bullets", "numbers"):
            pdf.set_font(family, "", 11)
            for i, it in enumerate(b.items):
                mark = f"{i + 1}." if b.kind == "numbers" else "•"
                pdf.cell(7, 6, safe(mark))
                pdf.multi_cell(epw - 7, 6, md_inline(it), markdown=True, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        elif b.kind == "quote":
            pdf.set_font(family, "I", 11)
            pdf.set_text_color(93, 100, 117)
            y0 = pdf.get_y()
            pdf.set_x(pdf.l_margin + 5)
            pdf.multi_cell(epw - 5, 6, safe(plain(b.text)), new_x="LMARGIN", new_y="NEXT")
            pdf.set_draw_color(*accent)
            pdf.set_line_width(0.8)
            pdf.line(pdf.l_margin + 1, y0, pdf.l_margin + 1, pdf.get_y())
            pdf.set_text_color(25, 28, 36)
            pdf.ln(2)
        elif b.kind == "code":
            pdf.set_font("Courier", "", 9)
            pdf.set_fill_color(242, 243, 247)
            pdf.multi_cell(epw, 5, b.text.encode("latin-1", "replace").decode("latin-1"), fill=True, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        elif b.kind == "table" and b.rows:
            pdf.set_font(family, "", 9.5)
            ncol = max(len(r) for r in b.rows)
            rows = [[safe(plain(r[c])) if c < len(r) else "" for c in range(ncol)] for r in b.rows]
            from fpdf.fonts import FontFace  # noqa: PLC0415

            head = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=accent)
            with pdf.table(col_widths=[epw / ncol] * ncol, headings_style=head, line_height=6, first_row_as_headings=True) as table:
                for r in rows:
                    row = table.row()
                    for cell in r:
                        row.cell(cell)
            pdf.ln(3)
        elif b.kind == "image":
            try:
                p = _ws_file(workdir, b.src)
                if p.suffix.lower() == ".svg":
                    pdf.image(str(p), w=epw)
                else:
                    pdf.image(str(p), w=min(epw, 160), x=pdf.l_margin + (epw - min(epw, 160)) / 2)
                if b.text:
                    pdf.set_font(family, "I", 9)
                    pdf.multi_cell(epw, 5, safe(b.text), align="C", new_x="LMARGIN", new_y="NEXT")
                pdf.ln(2)
            except Exception:  # noqa: BLE001 — a bad image must not lose the whole report
                pdf.set_font(family, "", 9)
                pdf.multi_cell(epw, 5, safe(f"[missing image: {b.src}]"), new_x="LMARGIN", new_y="NEXT")
        elif b.kind == "rule":
            pdf.set_draw_color(220, 222, 230)
            pdf.line(pdf.l_margin, pdf.get_y() + 2, pdf.w - pdf.r_margin, pdf.get_y() + 2)
            pdf.ln(5)
    dest.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(dest))
    return {"pages": pdf.page_no(), "blocks": len(blocks)}


def _ws_file(workdir: Path, rel: str) -> Path:
    from .tools.base import ToolError, safe_path  # noqa: PLC0415

    try:
        p = safe_path(workdir, rel)
    except ToolError as e:
        raise OfficeError(str(e)) from e
    if not p.is_file():
        raise OfficeError(f"File not found in the workspace: {rel}")
    return p
