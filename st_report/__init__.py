"""st-report: declarative PDF reports for Streamlit and plain Python.

Importing this package never imports Streamlit. Use
``st_report.streamlit`` for the Streamlit helpers.
"""

from __future__ import annotations

__version__ = "0.1.0"

from .errors import DataError, RenderError, StReportError, ValidationError
from .format import Format
from .spec import (
    Chart,
    Column,
    KPI,
    KPIGrid,
    Page,
    PageBreak,
    Report,
    Section,
    Table,
    Text,
)
from .theme import Theme, register_theme

__all__ = [
    "Report",
    "Page",
    "Section",
    "Text",
    "KPI",
    "KPIGrid",
    "Table",
    "Column",
    "PageBreak",
    "Chart",
    "Format",
    "Theme",
    "register_theme",
    "StReportError",
    "ValidationError",
    "DataError",
    "RenderError",
    "__version__",
]
