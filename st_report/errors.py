"""Typed exceptions for st-report.

Every error carries enough context to locate the offending block. The render
pipeline never emits a partial PDF: it either returns complete bytes or raises.
"""

from __future__ import annotations


class StReportError(Exception):
    """Base class for all st-report errors."""


class ValidationError(StReportError):
    """A block, column, or option is invalid.

    Parameters
    ----------
    message:
        Human-readable description of what is wrong.
    block_index:
        Zero-based index of the offending top-level block, when known.
    """

    def __init__(self, message: str, *, block_index: int | None = None) -> None:
        self.block_index = block_index
        prefix = f"block #{block_index}: " if block_index is not None else ""
        super().__init__(prefix + message)


class DataError(StReportError):
    """Data cannot be represented safely (too large, unsupported type)."""


class RenderError(StReportError):
    """The backend failed to render the document."""

    def __init__(
        self,
        message: str,
        *,
        block_index: int | None = None,
        cause: BaseException | None = None,
    ) -> None:
        self.block_index = block_index
        self.cause = cause
        prefix = f"block #{block_index}: " if block_index is not None else ""
        super().__init__(prefix + message)
