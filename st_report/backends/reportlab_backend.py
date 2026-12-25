"""reportlab backend (v1).

Renders a :class:`~st_report.spec.Report` to PDF using reportlab's Platypus.
No system libraries are required. Header/footer chrome (with ``page / pages``)
is drawn by a two-pass canvas.
"""

from __future__ import annotations

import io
import xml.sax.saxutils as saxutils
from datetime import date, datetime
from typing import Any, Callable

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A3, A4, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing
from reportlab.platypus import (
    PageBreak as RLPageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table as RLTable,
    TableStyle,
)

from ..data import chart_pairs, to_grid
from ..errors import ValidationError
from ..format import format_value, is_missing
from ..spec import (
    Chart,
    Column,
    KPI,
    KPIGrid,
    PageBreak,
    Section,
    Table,
    Text,
    format_date,
)
from ..theme import get_theme
from .base import RenderOptions

BACKEND_NAME = "reportlab"

_SIZES = {"A4": A4, "A3": A3, "LETTER": letter}
_ALIGN = {"left": TA_LEFT, "right": TA_RIGHT, "center": TA_CENTER}
_DENSITY_PADDING = {"compact": (2, 3), "normal": (4, 5), "comfortable": (7, 8)}


# --------------------------------------------------------------------------- #
# Unit parsing
# --------------------------------------------------------------------------- #


def _len_pt(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    for unit, factor in (("mm", mm), ("cm", 10 * mm), ("in", 72.0), ("pt", 1.0), ("px", 0.75)):
        if text.endswith(unit):
            try:
                return float(text[: -len(unit)]) * factor
            except ValueError:
                return default
    try:
        return float(text)
    except ValueError:
        return default


def _parse_size(size: Any, orientation: str) -> tuple[float, float]:
    if isinstance(size, (tuple, list)) and len(size) == 2:
        width, height = float(size[0]) * mm, float(size[1]) * mm
    elif isinstance(size, str):
        key = size.strip().upper()
        if key not in _SIZES:
            raise ValidationError(
                f"Unknown page size {size!r} (use A4, A3, Letter, or (w_mm, h_mm))."
            )
        width, height = _SIZES[key]
    else:
        raise ValidationError(f"Invalid page size {size!r}.")
    orient = str(orientation).lower()
    if orient not in ("portrait", "landscape"):
        raise ValidationError(f"Invalid orientation {orientation!r}.")
    if orient == "landscape" and height > width:
        width, height = height, width
    elif orient == "portrait" and width > height:
        width, height = height, width
    return width, height


def _parse_margin(margin: Any) -> tuple[float, float, float, float]:
    if isinstance(margin, (int, float)):
        value = float(margin)
        return value, value, value, value
    parts = [_len_pt(p) for p in str(margin).split()]
    if len(parts) == 1:
        top = right = bottom = left = parts[0]
    elif len(parts) == 2:
        top = bottom = parts[0]
        right = left = parts[1]
    elif len(parts) == 3:
        top, right, bottom = parts
        left = right
    elif len(parts) == 4:
        top, right, bottom, left = parts
    else:
        raise ValidationError(f"Invalid margin {margin!r}.")
    return top, right, bottom, left


# --------------------------------------------------------------------------- #
# Two-pass canvas: draws header/footer with page numbers
# --------------------------------------------------------------------------- #


def _fill(template: str | None, ctx: dict[str, Any]) -> str | None:
    if not template:
        return None
    text = str(template)
    for key, value in ctx.items():
        text = text.replace("{" + str(key) + "}", str(value))
    return text


class _NumberedCanvas(rl_canvas.Canvas):
    def __init__(self, *args: Any, chrome: dict | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._chrome = chrome or {}
        self._saved_states: list[dict] = []
        meta = self._chrome.get("metadata") or {}
        if meta.get("title"):
            self.setTitle(meta["title"])
        if meta.get("author"):
            self.setAuthor(meta["author"])
        if meta.get("subject"):
            self.setSubject(meta["subject"])
        self.setCreator(meta.get("creator", "st-report"))

    def showPage(self) -> None:  # noqa: N802 - reportlab API
        self._saved_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._saved_states)
        for index, state in enumerate(self._saved_states):
            self.__dict__.update(state)
            self._draw_chrome(index + 1, total)
            rl_canvas.Canvas.showPage(self)
        rl_canvas.Canvas.save(self)

    def _draw_chrome(self, page_no: int, total: int) -> None:
        chrome = self._chrome
        if not chrome or (page_no == 1 and chrome.get("blank_first")):
            return
        width, height = self._pagesize
        top, right, bottom, left = chrome["margins"]
        theme = chrome["theme"]
        numbers_from = chrome.get("numbers_from", 1)
        ctx = dict(chrome.get("tokens") or {})
        ctx["page"] = page_no + numbers_from - 1
        ctx["pages"] = total + numbers_from - 1
        header = _fill(chrome.get("header"), ctx)
        footer = _fill(chrome.get("footer"), ctx)

        self.setFont(theme.font, 8)
        self.setFillColor(colors.HexColor(theme.muted))
        if header:
            y = height - top + 6
            align = chrome.get("header_align", "left")
            if align == "center":
                self.drawCentredString(width / 2, y, header)
            elif align == "right":
                self.drawRightString(width - right, y, header)
            else:
                self.drawString(left, y, header)
            self.setStrokeColor(colors.HexColor(theme.line))
            self.setLineWidth(0.5)
            self.line(left, height - top + 2, width - right, height - top + 2)
        if footer:
            self.drawCentredString(width / 2, bottom - 12, footer)


def _make_canvas(chrome: dict, deterministic: bool):
    class _Canvas(_NumberedCanvas):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            # reportlab passes its own default (0); force ours so the PDF
            # /ID and dates are stable across renders.
            kwargs["invariant"] = 1 if deterministic else 0
            super().__init__(*args, chrome=chrome, **kwargs)

    return _Canvas


# --------------------------------------------------------------------------- #
# Styles
# --------------------------------------------------------------------------- #


def _styles(theme) -> dict[str, ParagraphStyle]:
    base = float(theme.base_size)
    text = colors.HexColor(theme.text)
    muted = colors.HexColor(theme.muted)
    lines = colors.HexColor(theme.line)

    styles: dict[str, ParagraphStyle] = {
        "title": ParagraphStyle(
            "title", fontName=theme.font_bold, fontSize=18, leading=22,
            textColor=text, spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "subtitle", fontName=theme.font, fontSize=12, leading=16,
            textColor=muted, spaceAfter=2,
        ),
        "meta": ParagraphStyle(
            "meta", fontName=theme.font, fontSize=9, leading=12, textColor=muted,
        ),
        "h1": ParagraphStyle(
            "h1", fontName=theme.font_bold, fontSize=15, leading=19,
            textColor=text, spaceBefore=12, spaceAfter=6, keepWithNext=1,
        ),
        "h2": ParagraphStyle(
            "h2", fontName=theme.font_bold, fontSize=13, leading=17,
            textColor=text, spaceBefore=10, spaceAfter=5, keepWithNext=1,
        ),
        "h3": ParagraphStyle(
            "h3", fontName=theme.font_bold, fontSize=11.5, leading=15,
            textColor=text, spaceBefore=8, spaceAfter=4, keepWithNext=1,
        ),
        "body": ParagraphStyle(
            "body", fontName=theme.font, fontSize=base, leading=base * 1.45,
            textColor=text, spaceAfter=6,
        ),
        "small": ParagraphStyle(
            "small", fontName=theme.font, fontSize=base * 0.9,
            leading=base * 1.3, textColor=text,
        ),
        "caption": ParagraphStyle(
            "caption", fontName=theme.font, fontSize=base * 0.85,
            leading=base * 1.2, textColor=muted, spaceAfter=3,
        ),
        "note": ParagraphStyle(
            "note", fontName=theme.font, fontSize=base * 0.9, leading=base * 1.35,
            textColor=text, leftIndent=10, borderColor=lines, borderWidth=0,
            backColor=colors.HexColor("#F1F3F6"), borderPadding=6, spaceAfter=6,
        ),
        "mono": ParagraphStyle(
            "mono", fontName=theme.mono, fontSize=base * 0.9, leading=base * 1.3,
            textColor=text, backColor=colors.HexColor(theme.zebra), borderPadding=5,
        ),
        "kpi_label": ParagraphStyle(
            "kpi_label", fontName=theme.font, fontSize=8, leading=10, textColor=muted,
        ),
        "kpi_value": ParagraphStyle(
            "kpi_value", fontName=theme.font_bold, fontSize=16, leading=20, textColor=text,
        ),
        "kpi_delta": ParagraphStyle(
            "kpi_delta", fontName=theme.font, fontSize=8, leading=10, textColor=muted,
        ),
        "cell": ParagraphStyle(
            "cell", fontName=theme.font, fontSize=base * 0.9, leading=base * 1.2,
            textColor=text,
        ),
        "cell_head": ParagraphStyle(
            "cell_head", fontName=theme.font_bold, fontSize=base * 0.9,
            leading=base * 1.2, textColor=text,
        ),
    }
    for name in ("cell", "cell_head"):
        for align, ta in _ALIGN.items():
            styles[f"{name}::{align}"] = ParagraphStyle(
                f"{name}::{align}", parent=styles[name], alignment=ta
            )
    return styles


def _paragraph(text: str, styles: dict, name: str, align: str) -> Paragraph:
    return Paragraph(text, styles[f"{name}::{align}"])


# --------------------------------------------------------------------------- #
# Flow builders
# --------------------------------------------------------------------------- #


def _esc(value: Any) -> str:
    return saxutils.escape(str(value)).replace("\n", "<br/>")


def _kpi_value_text(kpi: KPI) -> str:
    text = format_value(kpi.value, kpi.fmt)
    if kpi.unit:
        text = f"{text} {kpi.unit}"
    return text


def _delta_text(delta: Any) -> str:
    if delta is None:
        return ""
    if isinstance(delta, str):
        return delta
    if isinstance(delta, (int, float)):
        sign = "+" if delta >= 0 else ""
        return f"{sign}{delta:g}"
    return str(delta)


def _gap_pt(value: Any) -> float:
    return _len_pt(value, 4.0 * mm)


def _kpigrid_flow(grid: KPIGrid, theme, styles, available_width: float) -> list:
    items = list(grid.items)
    ncol = max(1, int(grid.columns))
    gap = _gap_pt(grid.gap)
    flow: list = []
    for start in range(0, len(items), ncol):
        chunk = items[start : start + ncol]
        labels = [_esc(c.label) for c in chunk]
        values = [_esc(_kpi_value_text(c)) for c in chunk]
        deltas = [_esc(_delta_text(c.delta)) for c in chunk]
        has_delta = any(c.delta is not None for c in chunk)
        while len(labels) < ncol:
            labels.append("")
            values.append("")
            deltas.append("")
        rows = [
            [Paragraph(t, styles["kpi_label"]) if t else "" for t in labels],
            [Paragraph(t, styles["kpi_value"]) if t else "" for t in values],
        ]
        if has_delta:
            rows.append([Paragraph(t, styles["kpi_delta"]) if t else "" for t in deltas])
        table = RLTable(rows, colWidths=[available_width / ncol] * ncol, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), gap),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("LINEABOVE", (0, 0), (-1, 0), 2, colors.HexColor(theme.primary)),
                ]
            )
        )
        flow.append(table)
        flow.append(Spacer(1, gap))
    return flow


def _target_width(table_width: Any, available: float) -> float:
    if table_width is None:
        return available
    if isinstance(table_width, (int, float)):
        return float(table_width)
    text = str(table_width).strip()
    if text.endswith("%"):
        try:
            return float(text[:-1]) / 100.0 * available
        except ValueError:
            return available
    return _len_pt(text, available)


def _width_pt(value: Any, total: float) -> float:
    text = str(value).strip()
    if text.endswith("%"):
        try:
            return float(text[:-1]) / 100.0 * total
        except ValueError:
            return 0.0
    return _len_pt(text, 0.0)


def _column_widths(columns: list[Column], available: float, table_width: Any) -> list[float]:
    total = _target_width(table_width, available)
    explicit: dict[int, float] = {}
    flexible = 0
    for i, col in enumerate(columns):
        if col.width:
            explicit[i] = _width_pt(col.width, total)
        else:
            flexible += 1
    used = sum(explicit.values())
    share = max(0.0, (total - used) / flexible) if flexible else 0.0
    default = total / len(columns)
    return [explicit[i] if i in explicit else (share if flexible else default) for i in range(len(columns))]


def _spanner_row(columns: list[Column], spanners: dict, styles: dict) -> tuple[list, list]:
    names = [c.name for c in columns]
    label_for: dict[str, str] = {}
    for label, members in spanners.items():
        for member in members:
            label_for[member] = label
    cells: list = []
    commands: list = []
    i = 0
    while i < len(names):
        label = label_for.get(names[i], "")
        j = i
        while j + 1 < len(names) and label_for.get(names[j + 1], "") == label:
            j += 1
        cells.append(_paragraph(_esc(label), styles, "cell_head", "left") if label else "")
        for _ in range(i + 1, j + 1):
            cells.append("")
        if j > i:
            commands.append(("SPAN", (i, 0), (j, 0)))
        i = j + 1
    return cells, commands


def _data_table(table_spec: Table, theme, styles, available: float) -> RLTable:
    grid_columns, grid_rows = to_grid(table_spec.data)
    requested = list(table_spec.columns) if table_spec.columns else [
        Column(name=name) for name in grid_columns
    ]
    columns = [c for c in requested if not c.hidden]
    if not columns:
        raise ValidationError("Table has no visible columns.")
    index = {name: i for i, name in enumerate(grid_columns)}
    fmt_map = dict(table_spec.fmt or {})
    align_map = dict(table_spec.align or {})

    def resolve_align(col: Column) -> str:
        align = col.align or align_map.get(col.name)
        if align:
            return align
        for row in grid_rows:
            value = row[index[col.name]]
            if is_missing(value):
                continue
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return "right"
            if isinstance(value, (date, datetime)):
                return "right"
            return "left"
        return "left"

    def resolve_fmt(col: Column):
        return col.fmt if col.fmt is not None else fmt_map.get(col.name)

    head = [
        _paragraph(_esc(col.label or col.name), styles, "cell_head", resolve_align(col))
        for col in columns
    ]

    body: list[list] = []
    for row in grid_rows:
        cells = []
        for col in columns:
            value = row[index[col.name]]
            spec_fmt = resolve_fmt(col)
            if is_missing(value):
                text = table_spec.na_rep
            elif isinstance(value, (date, datetime)) and spec_fmt is None:
                text = format_date(value)
            else:
                text = format_value(value, spec_fmt, na_rep=table_spec.na_rep)
            if table_spec.truncate and len(text) > table_spec.truncate:
                text = text[: max(1, table_spec.truncate - 1)] + "…"
            cells.append(_paragraph(_esc(text), styles, "cell", resolve_align(col)))
        body.append(cells)

    data_rows: list[list] = []
    span_commands: list = []
    header_rows = 1
    if table_spec.spanners:
        top, span_commands = _spanner_row(columns, table_spec.spanners, styles)
        data_rows.append(top)
        header_rows = 2
    data_rows.append(head)
    data_rows.extend(body)

    col_widths = _column_widths(columns, available, table_spec.width)
    rl_table = RLTable(
        data_rows,
        colWidths=col_widths,
        repeatRows=header_rows if table_spec.repeat_header else 0,
        hAlign="LEFT",
    )
    rl_table.setStyle(
        _table_style(theme, table_spec, header_rows, len(body), span_commands)
    )
    return rl_table


def _table_style(theme, table_spec: Table, header_rows: int, n_body: int, span_commands: list) -> TableStyle:
    pad_v, pad_h = _DENSITY_PADDING[table_spec.density]
    commands: list = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
        ("LEFTPADDING", (0, 0), (-1, -1), pad_h),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad_h),
        ("BACKGROUND", (0, 0), (-1, header_rows - 1), colors.HexColor(theme.line)),
        ("LINEBELOW", (0, header_rows - 1), (-1, header_rows - 1), 0.7, colors.HexColor(theme.muted)),
        ("LINEBELOW", (0, header_rows), (-1, -1), 0.4, colors.HexColor(theme.line)),
    ]
    if table_spec.zebra:
        for i in range(n_body):
            if i % 2 == 1:
                commands.append(
                    ("BACKGROUND", (0, header_rows + i), (-1, header_rows + i), colors.HexColor(theme.zebra))
                )
    commands.extend(span_commands)
    return TableStyle(commands)


def _table_flow(table_spec: Table, theme, styles, available: float) -> list:
    flow: list = []
    if table_spec.caption:
        flow.append(Paragraph(_esc(table_spec.caption), styles["caption"]))
    flow.append(_data_table(table_spec, theme, styles, available))
    for note in table_spec.footnotes or []:
        flow.append(Paragraph(_esc(note), styles["small"]))
    flow.append(Spacer(1, 8))
    return flow


def _chart_flow(chart: Chart, theme, styles, available: float) -> list:
    labels, values = chart_pairs(chart.data)
    width = _target_width(chart.width, available)
    height = _len_pt(chart.height, 60 * mm)
    flow: list = []
    title = chart.title or chart.caption
    if title:
        flow.append(Paragraph(_esc(title), styles["caption"]))

    drawing = Drawing(width, height)
    color = colors.HexColor(theme.primary)
    if chart.kind == "bar":
        plot = VerticalBarChart()
        plot.data = [values]
        plot.categoryAxis.categoryNames = labels
        plot.bars[0].fillColor = color
    else:
        plot = HorizontalLineChart()
        plot.data = [values]
        plot.categoryAxis.categoryNames = labels
        plot.lines[0].strokeColor = color
        plot.lines[0].strokeWidth = 2
        plot.lines[0].symbol = None

    plot.x = 34
    plot.y = 26
    plot.width = max(10.0, width - 44)
    plot.height = max(10.0, height - 44)
    plot.categoryAxis.labels.fontName = theme.font
    plot.categoryAxis.labels.fontSize = 6
    plot.valueAxis.labels.fontName = theme.font
    plot.valueAxis.labels.fontSize = 6
    if len(labels) > 8:
        try:
            plot.categoryAxis.labels.angle = 45
            plot.categoryAxis.labels.boxAnchor = "ne"
        except AttributeError:  # older reportlab
            pass
    if chart.y_label:
        plot.valueAxis.title.text = chart.y_label
    drawing.add(plot)
    flow.append(drawing)
    flow.append(Spacer(1, 6))
    return flow


def _node_flow(node, theme, styles, available: float) -> list:
    if isinstance(node, Text):
        return [Paragraph(_esc(node.md), styles[node.style]), Spacer(1, 2)]
    if isinstance(node, KPI):
        return _kpigrid_flow(KPIGrid([node], columns=1), theme, styles, available)
    if isinstance(node, KPIGrid):
        return _kpigrid_flow(node, theme, styles, available)
    if isinstance(node, Table):
        return _table_flow(node, theme, styles, available)
    if isinstance(node, Chart):
        return _chart_flow(node, theme, styles, available)
    if isinstance(node, PageBreak):
        return [RLPageBreak()]
    if isinstance(node, Section):
        flow: list = []
        if node.page_break:
            flow.append(RLPageBreak())
        heading = styles["h1"] if node.level <= 1 else styles["h2"] if node.level == 2 else styles["h3"]
        flow.append(Paragraph(_esc(node.title), heading))
        if node.subtitle:
            flow.append(Paragraph(_esc(node.subtitle), styles["caption"]))
        for child in node.blocks:
            flow.extend(_node_flow(child, theme, styles, available))
        flow.append(Spacer(1, 4))
        return flow
    raise ValidationError(f"Unsupported block type: {type(node).__name__}")


def _build_flow(report, theme, styles, available: float) -> list:
    flow: list = [Paragraph(_esc(report.title), styles["title"])]
    if report.subtitle:
        flow.append(Paragraph(_esc(report.subtitle), styles["subtitle"]))
    resolved = report._resolved_date()
    meta_bits = []
    if report.author:
        meta_bits.append(_esc(report.author))
    label = format_date(resolved if resolved is not None else report.date)
    if label:
        meta_bits.append(_esc(label))
    if meta_bits:
        flow.append(Paragraph(" · ".join(meta_bits), styles["meta"]))
    flow.append(Spacer(1, 8))
    for node in report._blocks:
        flow.extend(_node_flow(node, theme, styles, available))
    return flow


# --------------------------------------------------------------------------- #
# Backend
# --------------------------------------------------------------------------- #


class ReportLabBackend:
    name = BACKEND_NAME

    def render(self, report, options: RenderOptions) -> bytes:
        theme = get_theme(report.theme)
        page = report.page
        page_w, page_h = _parse_size(page.size, page.orientation)
        top, right, bottom, left = _parse_margin(page.margin)
        styles = _styles(theme)
        available = page_w - left - right
        flow = _build_flow(report, theme, styles, available)

        resolved = report._resolved_date()
        tokens = {
            "title": report.title,
            "date": format_date(resolved if resolved is not None else report.date),
            "author": report.author or "",
        }
        for key, value in report.meta.items():
            tokens[f"meta.{key}"] = value

        chrome = {
            "margins": (top, right, bottom, left),
            "theme": theme,
            "header": page.header,
            "footer": page.footer,
            "header_align": page.header_align,
            "numbers_from": page.numbers_from,
            "blank_first": page.first_page_blank_header,
            "tokens": tokens,
            "metadata": options.metadata,
        }
        canvas_maker = _make_canvas(chrome, options.deterministic)
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=(page_w, page_h),
            leftMargin=left,
            rightMargin=right,
            topMargin=top,
            bottomMargin=bottom,
            title=options.metadata.get("title", ""),
            author=options.metadata.get("author", ""),
            subject=options.metadata.get("subject", ""),
            creator=options.metadata.get("creator", "st-report"),
        )
        # canvasmaker must be passed to build(): the constructor value is
        # overwritten by build()'s default argument.
        doc.build(flow, canvasmaker=canvas_maker)
        return buffer.getvalue()
