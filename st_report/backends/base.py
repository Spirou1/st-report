"""Backend interface.

A backend turns a :class:`~st_report.spec.Report` into bytes. Backends are
swappable and must not change the public API.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass
class RenderOptions:
    format: str = "pdf"
    deterministic: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class Backend(Protocol):
    name: str

    def render(self, report: Any, options: RenderOptions) -> bytes:  # pragma: no cover
        ...
