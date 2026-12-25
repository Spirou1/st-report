"""Serializable document model.

Turns a :class:`~st_report.spec.Report` into a plain, JSON-friendly ``dict``.
With ``include_data=False`` table rows are omitted, so the output describes the
document's shape without carrying the data — the contract the phase-2
interactive table will consume.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from typing import Any

from . import spec as S
from .data import chart_pairs, to_grid
from .format import Format, is_missing
from .theme import Theme

SCHEMA = "st-report/1"


def _safe(value: Any) -> Any:
    if is_missing(value):
        return None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _format_json(spec: Any) -> Any:
    if spec is None or isinstance(spec, str):
        return spec
    if isinstance(spec, Format):
        return {"__format__": asdict(spec)}
    return {"__callable__": getattr(spec, "__qualname__", repr(spec))}


def _column_json(col: S.Column) -> dict:
    return {
        "name": col.name,
        "label": col.label,
        "width": col.width,
        "align": col.align,
        "fmt": _format_json(col.fmt),
        "wrap": col.wrap,
        "hidden": col.hidden,
    }


def _node_json(node: Any, include_data: bool) -> dict:
    if isinstance(node, S.Section):
        return {
            "type": "section",
            "title": node.title,
            "subtitle": node.subtitle,
            "level": node.level,
            "page_break": node.page_break,
            "id": node.id,
            "blocks": [_node_json(b, include_data) for b in node.blocks],
        }
    if isinstance(node, S.Text):
        return {"type": "text", "style": node.style, "md": node.md}
    if isinstance(node, S.KPI):
        return {
            "type": "kpi",
            "label": node.label,
            "value": _safe(node.value),
            "delta": _safe(node.delta),
            "unit": node.unit,
            "fmt": _format_json(node.fmt),
        }
    if isinstance(node, S.KPIGrid):
        return {
            "type": "kpi_grid",
            "columns": node.columns,
            "gap": node.gap,
            "items": [_node_json(i, include_data) for i in node.items],
        }
    if isinstance(node, S.Table):
        payload: dict[str, Any] = {
            "type": "table",
            "columns": [_column_json(c) for c in (node.columns or [])],
            "spanners": dict(node.spanners) if node.spanners else None,
            "footnotes": list(node.footnotes) if node.footnotes else None,
            "fmt": {k: _format_json(v) for k, v in (node.fmt or {}).items()},
            "align": dict(node.align or {}),
            "na_rep": node.na_rep,
            "max_rows": node.max_rows,
            "truncate": node.truncate,
            "repeat_header": node.repeat_header,
            "zebra": node.zebra,
            "density": node.density,
            "caption": node.caption,
            "width": node.width,
        }
        if include_data:
            columns, rows = to_grid(node.data)
            payload["data"] = {
                "columns": columns,
                "row_count": len(rows),
                "rows": [[_safe(v) for v in row] for row in rows],
            }
        return payload
    if isinstance(node, S.Chart):
        payload: dict[str, Any] = {
            "type": "chart",
            "kind": node.kind,
            "title": node.title,
            "x_label": node.x_label,
            "y_label": node.y_label,
            "height": node.height,
            "width": node.width,
            "caption": node.caption,
        }
        if include_data:
            labels, values = chart_pairs(node.data)
            payload["data"] = {"labels": labels, "values": values}
        return payload
    if isinstance(node, S.PageBreak):
        return {"type": "page_break"}
    raise TypeError(f"Cannot serialize node of type {type(node).__name__}")


def report_jsonable(report: S.Report, *, include_data: bool) -> dict:
    theme = report.theme.name if isinstance(report.theme, Theme) else report.theme
    return {
        "schema": SCHEMA,
        "title": report.title,
        "subtitle": report.subtitle,
        "author": report.author,
        "date": _safe(report.date) if report.date is not None else _safe(
            report._resolved_date()
        ),
        "lang": report.lang,
        "page": asdict(report.page),
        "theme": theme,
        "toc": bool(report.toc),
        "meta": dict(report.meta),
        "content": [_node_json(b, include_data) for b in report._blocks],
    }
