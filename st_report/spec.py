"""Public document model: Report, Page, Section, and blocks."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Sequence, Union

from . import __version__
from .errors import DataError, RenderError, StReportError, ValidationError
from .format import FormatLike, is_missing
from .theme import Theme, get_theme

# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #


def format_date(value: Union[date, str, None]) -> str:
    if value is None:
        return ""
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    return str(value)


# --------------------------------------------------------------------------- #
# Page
# --------------------------------------------------------------------------- #


@dataclass
class Page:
    size: Union[str, tuple] = "A4"
    orientation: str = "portrait"
    margin: str = "20mm"
    header: str | None = "{title}"
    footer: str | None = "{page} / {pages}"
    header_align: str = "left"
    numbers_from: int = 1
    first_page_blank_header: bool = False


# --------------------------------------------------------------------------- #
# Blocks
# --------------------------------------------------------------------------- #


@dataclass
class Text:
    md: str
    style: str = "body"


@dataclass
class KPI:
    label: str
    value: Any
    delta: float | str | None = None
    fmt: FormatLike | None = None
    unit: str | None = None
    help: str | None = None


@dataclass
class KPIGrid:
    items: Sequence[KPI] = field(default_factory=list)
    columns: int = 4
    gap: str = "4mm"


@dataclass
class Column:
    name: str
    label: str | None = None
    width: str | None = None
    align: str | None = None
    fmt: FormatLike | None = None
    wrap: bool = True
    hidden: bool = False


@dataclass
class Table:
    data: Any
    columns: Sequence[Column] | None = None
    spanners: dict | None = None
    row_groups: str | None = None
    footnotes: Sequence[str] | None = None
    fmt: dict | None = None
    align: dict | None = None
    na_rep: str = "—"
    max_rows: int | None = None
    truncate: int | None = None
    repeat_header: bool = True
    avoid_row_split: bool = True
    zebra: bool = True
    density: str = "normal"
    caption: str | None = None
    width: str = "100%"


@dataclass
class PageBreak:
    pass


@dataclass
class Chart:
    kind: str = "bar"                 # bar | line
    data: Any = None                  # mapping[str, number] or [(label, value), ...]
    title: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    height: str = "60mm"
    width: str = "100%"
    caption: str | None = None


@dataclass
class Section:
    title: str
    blocks: Sequence[Any] = field(default_factory=list)
    level: int = 1
    page_break: bool = False
    id: str | None = None
    subtitle: str | None = None


Block = Union[Text, KPI, KPIGrid, Table, Chart, PageBreak]
Node = Union[Section, Block]

_BLOCK_TYPES = (Text, KPI, KPIGrid, Table, Chart, PageBreak)
_TEXT_STYLES = {"body", "small", "caption", "note", "mono"}
_ALIGNMENTS = {"left", "right", "center"}
_DENSITIES = {"compact", "normal", "comfortable"}
_CHART_KINDS = {"bar", "line"}


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #


def _validate_block(block: Node, index: int, where: str = "") -> None:
    location = f"{where}block #{index}"
    if isinstance(block, Section):
        if not str(block.title or "").strip():
            raise ValidationError("Section title is required.", block_index=index)
        if not isinstance(block.level, int) or block.level < 1:
            raise ValidationError(
                f"Section level must be an int >= 1, got {block.level!r}.",
                block_index=index,
            )
        for sub, child in enumerate(block.blocks):
            _validate_block(child, index, where=f"{location}/{block.title!r}: ")
    elif isinstance(block, Text):
        if not isinstance(block.md, str):
            raise ValidationError("Text.md must be a string.", block_index=index)
        if block.style not in _TEXT_STYLES:
            raise ValidationError(
                f"Unknown text style {block.style!r} "
                f"(available: {sorted(_TEXT_STYLES)}).",
                block_index=index,
            )
    elif isinstance(block, KPI):
        if not str(block.label or "").strip():
            raise ValidationError("KPI label is required.", block_index=index)
    elif isinstance(block, KPIGrid):
        if not block.items:
            raise ValidationError("KPIGrid needs at least one KPI.", block_index=index)
        if block.columns < 1:
            raise ValidationError("KPIGrid.columns must be >= 1.", block_index=index)
        for item in block.items:
            if not isinstance(item, KPI):
                raise ValidationError(
                    "KPIGrid items must be KPI instances.", block_index=index
                )
    elif isinstance(block, Table):
        _validate_table(block, index)
    elif isinstance(block, Chart):
        if block.kind not in _CHART_KINDS:
            raise ValidationError(
                f"Unknown chart kind {block.kind!r} "
                f"(available: {sorted(_CHART_KINDS)}).",
                block_index=index,
            )
        if block.data is None:
            raise ValidationError("Chart.data is required.", block_index=index)
    elif isinstance(block, PageBreak):
        pass
    else:  # pragma: no cover - guarded by Report.add
        raise ValidationError(
            f"Unsupported block type: {type(block).__name__}.", block_index=index
        )


def _validate_table(table: Table, index: int) -> None:
    from .data import to_grid

    if table.density not in _DENSITIES:
        raise ValidationError(
            f"Unknown density {table.density!r} "
            f"(available: {sorted(_DENSITIES)}).",
            block_index=index,
        )
    grid_columns, grid_rows = to_grid(table.data)
    known = set(grid_columns)
    if table.columns is not None:
        for col in table.columns:
            if not isinstance(col, Column):
                raise ValidationError(
                    "Table.columns must contain Column instances.",
                    block_index=index,
                )
            if col.name not in known:
                raise ValidationError(
                    f"column {col.name!r} not found in data "
                    f"(columns: {grid_columns}).",
                    block_index=index,
                )
            if col.align is not None and col.align not in _ALIGNMENTS:
                raise ValidationError(
                    f"Unknown alignment {col.align!r} for column {col.name!r}.",
                    block_index=index,
                )
    for key in list(table.fmt or {}) + list(table.align or {}):
        if key not in known:
            raise ValidationError(
                f"format/align key {key!r} not found in data "
                f"(columns: {grid_columns}).",
                block_index=index,
            )
    if table.max_rows is not None and len(grid_rows) > table.max_rows:
        raise DataError(
            f"Table has {len(grid_rows)} rows, above max_rows={table.max_rows}. "
            "Filter or paginate the data, or set max_rows=None."
        )


def validate_report(report: "Report") -> None:
    get_theme(report.theme)
    if not isinstance(report.page, Page):
        raise ValidationError("Report.page must be a Page instance.")
    for index, block in enumerate(report._blocks):
        _validate_block(block, index)
    for index, block in enumerate(_all_sections(report)):
        pass  # placeholder for future cross-section checks (ids, TOC)


def _all_sections(report: "Report"):
    for block in report._blocks:
        if isinstance(block, Section):
            yield block


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #


class Report:
    """A declarative PDF report."""

    def __init__(
        self,
        title: str,
        *,
        subtitle: str | None = None,
        author: str | None = None,
        date: date | str | None = None,
        lang: str = "en",
        page: Page | None = None,
        theme: str | Theme = "default",
        toc: bool = False,
        meta: dict[str, str] | None = None,
        deterministic: bool = True,
        max_pages_warn: int = 200,
    ) -> None:
        if not str(title or "").strip():
            raise ValidationError("Report title is required.")
        self.title = str(title)
        self.subtitle = subtitle
        self.author = author
        self.date = date
        self.lang = lang
        self.page = page if page is not None else Page()
        self.theme = theme
        self.toc = toc
        self.meta = dict(meta or {})
        self.deterministic = bool(deterministic)
        self.max_pages_warn = int(max_pages_warn)
        self._blocks: list[Node] = []

    # -- composition ------------------------------------------------------ #

    def add(self, *blocks: Node) -> "Report":
        for block in blocks:
            if not isinstance(block, (Section, *_BLOCK_TYPES)):
                raise ValidationError(
                    f"Unsupported block type: {type(block).__name__}. "
                    "Expected Section, Text, KPI, KPIGrid, Table, Chart, or PageBreak."
                )
            self._blocks.append(block)
        return self

    @property
    def blocks(self) -> tuple[Node, ...]:
        return tuple(self._blocks)

    # -- dates ------------------------------------------------------------ #

    def _resolved_date(self) -> date | None:
        if self.date is None:
            return date.today()
        if isinstance(self.date, date):
            return self.date
        return None  # a string was passed; kept verbatim in the model

    # -- rendering -------------------------------------------------------- #

    def render(
        self, format: str = "pdf", *, backend: Any = None
    ) -> bytes | str:
        fmt = str(format).lower()
        if fmt == "html":
            from .render.html import render_html

            validate_report(self)
            return render_html(self)
        if fmt != "pdf":
            raise ValidationError(
                f"Unsupported render format {format!r} (use 'pdf' or 'html')."
            )

        validate_report(self)
        from .backends.base import RenderOptions
        from .backends.reportlab_backend import ReportLabBackend

        if backend is None:
            backend = ReportLabBackend()
        elif isinstance(backend, str):
            backend = _load_backend(backend)

        options = RenderOptions(
            format="pdf",
            deterministic=self.deterministic,
            metadata=self._metadata(),
        )
        try:
            return backend.render(self, options)
        except StReportError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            raise RenderError(f"{type(exc).__name__}: {exc}", cause=exc) from exc

    def render_html(self) -> str:
        return self.render(format="html")  # type: ignore[return-value]

    def save(self, path: str | Path, **kw: Any) -> Path:
        target = Path(path)
        target.write_bytes(self.render(**kw))  # type: ignore[arg-type]
        return target

    # -- introspection ---------------------------------------------------- #

    def to_json(self, *, include_data: bool = False) -> str:
        from .model import report_jsonable

        payload = report_jsonable(self, include_data=include_data)
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2)

    def cache_key(self) -> str:
        from .backends.reportlab_backend import BACKEND_NAME

        payload = self.to_json(include_data=True).encode("utf-8")
        digest = hashlib.sha256()
        digest.update(__version__.encode("utf-8"))
        digest.update(b"|")
        digest.update(BACKEND_NAME.encode("utf-8"))
        digest.update(b"|")
        digest.update(payload)
        return digest.hexdigest()

    # -- internals -------------------------------------------------------- #

    def _metadata(self) -> dict[str, str]:
        resolved = self._resolved_date()
        return {
            "title": self.title,
            "author": self.author or "",
            "subject": self.subtitle or "",
            "creator": f"st-report {__version__}",
            "producer": f"st-report {__version__}",
            "date": format_date(resolved if resolved is not None else self.date),
        }


def _load_backend(name: str):
    if name == "reportlab":
        from .backends.reportlab_backend import ReportLabBackend

        return ReportLabBackend()
    raise ValidationError(f"Unknown backend {name!r}.")
