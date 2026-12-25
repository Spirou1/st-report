"""Approximate HTML preview of a report.

This is intentionally *not* the PDF template: it does not paginate and won't
match page breaks, running headers, or page numbers. It exists so a Streamlit
app can show a lightweight preview without paying the PDF cost. A faithful
preview (embedding the real PDF) is planned for 0.2.
"""

from __future__ import annotations

from datetime import date, datetime
from html import escape
from typing import Any

from ..data import to_grid
from ..format import format_value, is_missing
from ..spec import Chart, Column, KPI, KPIGrid, PageBreak, Section, Table, Text, format_date

_CSS = """
:root { color-scheme: light dark; }
body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
       margin: 0; padding: 4px 2px; color: #262730; }
h1 { font-size: 1.5rem; margin: 0 0 .25rem; }
h2 { font-size: 1.15rem; margin: 1.2rem 0 .4rem; }
h3 { font-size: 1rem; margin: 1rem 0 .3rem; }
.subtitle { color: #808495; margin: 0 0 .15rem; }
.meta { color: #808495; font-size: .85rem; margin: 0 0 .8rem; }
p { line-height: 1.45; margin: .3rem 0; }
.txt-caption, .txt-small { font-size: .85rem; color: #808495; }
.txt-note { background: #f1f3f6; border-left: 3px solid #d5d8de; padding: .5rem .75rem; }
.txt-mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            background: #f6f7f9; padding: .4rem .6rem; }
.kpi-grid { display: grid; grid-template-columns: repeat(var(--cols, 4), 1fr);
            gap: 1rem; margin: .6rem 0 1rem; }
.kpi { border-top: 2px solid #ff4b4b; padding-top: .3rem; }
.kpi-label { font-size: .75rem; color: #808495; }
.kpi-value { font-size: 1.25rem; font-weight: 700; }
.kpi-delta { font-size: .75rem; color: #808495; }
table { border-collapse: collapse; width: 100%; margin: .5rem 0 1rem; font-size: .85rem; }
th, td { text-align: left; padding: .4rem .5rem; border-bottom: 1px solid #e6e8ec; }
th { background: #e6e8ec; font-weight: 600; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
tr:nth-child(even) td { background: #f6f7f9; }
caption { text-align: left; color: #808495; font-size: .8rem; padding-bottom: .3rem; }
hr.page-break { border: none; border-top: 1px dashed #c7ccd4; margin: 1.5rem 0; }
.footnotes { font-size: .8rem; color: #808495; }
""".strip()


def _e(value: Any) -> str:
    return escape(str(value)).replace("\n", "<br>")


def _kpi_html(kpi: KPI) -> str:
    value = format_value(kpi.value, kpi.fmt)
    if kpi.unit:
        value = f"{value} {kpi.unit}"
    delta = ""
    if kpi.delta is not None:
        delta = f'<div class="kpi-delta">{_e(kpi.delta)}</div>'
    return (
        '<div class="kpi">'
        f'<div class="kpi-label">{_e(kpi.label)}</div>'
        f'<div class="kpi-value">{_e(value)}</div>'
        f"{delta}</div>"
    )


def _table_html(table: Table) -> str:
    grid_columns, grid_rows = to_grid(table.data)
    index = {name: i for i, name in enumerate(grid_columns)}
    columns = [c for c in (table.columns or [Column(name=n) for n in grid_columns]) if not c.hidden]
    fmt_map = dict(table.fmt or {})
    align_map = dict(table.align or {})

    def align_of(col: Column) -> str:
        return col.align or align_map.get(col.name, "left")

    parts = ["<table>"]
    if table.caption:
        parts.append(f"<caption>{_e(table.caption)}</caption>")
    parts.append("<thead><tr>")
    for col in columns:
        cls = "num" if align_of(col) == "right" else ""
        parts.append(f'<th class="{cls}">{_e(col.label or col.name)}</th>')
    parts.append("</tr></thead><tbody>")
    for row in grid_rows:
        parts.append("<tr>")
        for col in columns:
            value = row[index[col.name]]
            spec_fmt = col.fmt if col.fmt is not None else fmt_map.get(col.name)
            if is_missing(value):
                text = table.na_rep
            elif isinstance(value, (date, datetime)) and spec_fmt is None:
                text = format_date(value)
            else:
                text = format_value(value, spec_fmt, na_rep=table.na_rep)
            cls = "num" if align_of(col) == "right" else ""
            parts.append(f'<td class="{cls}">{_e(text)}</td>')
        parts.append("</tr>")
    parts.append("</tbody></table>")
    for note in table.footnotes or []:
        parts.append(f'<div class="footnotes">{_e(note)}</div>')
    return "".join(parts)


def _node_html(node: Any) -> str:
    if isinstance(node, Text):
        return f'<p class="txt-{node.style}">{_e(node.md)}</p>'
    if isinstance(node, KPI):
        return _kpi_html(node)
    if isinstance(node, KPIGrid):
        items = "".join(_kpi_html(item) for item in node.items)
        return f'<div class="kpi-grid" style="--cols:{max(1, node.columns)}">{items}</div>'
    if isinstance(node, Table):
        return _table_html(node)
    if isinstance(node, Chart):
        return f'<div class="chart">[chart: {_e(node.title or node.kind)}]</div>'
    if isinstance(node, PageBreak):
        return '<hr class="page-break">'
    if isinstance(node, Section):
        level = min(max(node.level, 1), 3) + 1  # report title is h1
        html = [f"<h{level}>{_e(node.title)}</h{level}>"]
        if node.subtitle:
            html.append(f'<p class="subtitle">{_e(node.subtitle)}</p>')
        html.extend(_node_html(child) for child in node.blocks)
        return "".join(html)
    raise TypeError(f"Cannot preview node of type {type(node).__name__}")


def render_html(report) -> str:
    resolved = report._resolved_date()
    parts = [
        "<!doctype html>",
        f'<html lang="{escape(str(report.lang))}">',
        "<head><meta charset='utf-8'>",
        f"<title>{_e(report.title)}</title>",
        f"<style>{_CSS}</style></head><body>",
        f"<h1>{_e(report.title)}</h1>",
    ]
    if report.subtitle:
        parts.append(f'<p class="subtitle">{_e(report.subtitle)}</p>')
    meta = []
    if report.author:
        meta.append(_e(report.author))
    label = format_date(resolved if resolved is not None else report.date)
    if label:
        meta.append(_e(label))
    if meta:
        parts.append(f'<p class="meta">{" · ".join(meta)}</p>')
    parts.extend(_node_html(node) for node in report._blocks)
    parts.append("</body></html>")
    return "\n".join(parts)
