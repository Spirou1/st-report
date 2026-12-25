"""Backend registry."""

from __future__ import annotations

from .base import Backend, RenderOptions
from .reportlab_backend import BACKEND_NAME, ReportLabBackend

__all__ = ["Backend", "RenderOptions", "ReportLabBackend", "BACKEND_NAME"]
