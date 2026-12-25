"""Value formatting.

A "format spec" (``FormatLike``) can be a ``str`` template, a ``callable`` that
receives the raw value, or a :class:`Format` object. Missing values (``None`` and
NaN) always become ``na_rep`` so tables read cleanly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Union


def is_missing(value: Any) -> bool:
    """True for ``None``, NaN, and NaT (pandas/numpy missing values)."""
    if value is None:
        return True
    if isinstance(value, float):
        return math.isnan(value)
    try:
        return bool(value != value)  # NaN / NaT and similar sentinels
    except Exception:
        return False


@dataclass(frozen=True)
class Format:
    """Numeric formatting with configurable separators.

    Defaults are US-style. Example: ``Format(decimals=2, prefix="$ ")``
    renders ``1234.5`` as ``$ 1,234.50``.
    """

    thousands: str = ","
    decimal: str = "."
    decimals: int | None = None
    prefix: str = ""
    suffix: str = ""

    def __call__(self, value: Any) -> str:
        return _apply(self, value)


FormatLike = Union[str, Callable[[Any], str], Format]


def _apply(spec: Format, value: Any) -> str:
    if isinstance(value, bool):
        body = str(value)
    elif isinstance(value, (int, float)):
        decimals = spec.decimals
        if decimals is None:
            decimals = 0 if isinstance(value, int) else 2
        body = f"{value:,.{decimals}f}"
        # reportlab/Python format uses "," thousands and "." decimals; remap.
        body = (
            body.replace(",", "\x00")
            .replace(".", spec.decimal)
            .replace("\x00", spec.thousands)
        )
    else:
        body = str(value)
    return f"{spec.prefix}{body}{spec.suffix}"


def format_value(value: Any, spec: FormatLike | None, *, na_rep: str = "—") -> str:
    """Render ``value`` to a string according to ``spec``."""
    if is_missing(value):
        return na_rep
    if spec is None:
        return str(value)
    if isinstance(spec, Format):
        return _apply(spec, value)
    if callable(spec):
        return str(spec(value))
    if isinstance(spec, str):
        if "{" in spec:
            return spec.format(value)
        return format(value, spec)
    raise TypeError(f"Unsupported format specifier: {spec!r}")
