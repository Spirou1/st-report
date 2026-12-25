"""Table data adapter.

Normalizes the supported input shapes into ``(columns, rows)`` where ``columns``
is a list of ``str`` and ``rows`` is a list of lists aligned to ``columns``.
pandas is imported lazily so the core package works without it.
"""

from __future__ import annotations

from typing import Any, Sequence

from .errors import DataError


def _is_dataframe(data: Any) -> bool:
    try:
        import pandas as pd  # type: ignore
    except Exception:  # pragma: no cover - pandas not installed
        return False
    return isinstance(data, pd.DataFrame)


def to_grid(data: Any) -> tuple[list[str], list[list[Any]]]:
    """Return ``(columns, rows)`` for a supported table-like object."""
    if _is_dataframe(data):
        columns = [str(c) for c in data.columns]
        rows = data.values.tolist()
        return columns, rows

    if isinstance(data, dict):
        columns = [str(k) for k in data.keys()]
        values = [list(v) for v in data.values()]
        n = max((len(v) for v in values), default=0)
        rows = [
            [v[i] if i < len(v) else None for v in values] for i in range(n)
        ]
        return columns, rows

    if isinstance(data, (list, tuple)):
        if not data:
            return [], []
        first = data[0]
        if isinstance(first, dict):
            columns: list[str] = []
            for row in data:
                for key in row.keys():
                    if str(key) not in columns:
                        columns.append(str(key))
            rows = [[row.get(c) for c in columns] for row in data]
            return columns, rows
        if isinstance(first, (list, tuple)):
            width = max(len(r) for r in data)
            columns = [str(i) for i in range(width)]
            rows = [list(r) + [None] * (width - len(r)) for r in data]
            return columns, rows

    raise DataError(
        "Unsupported table data type "
        f"{type(data).__name__}; expected DataFrame, list[dict], "
        "dict[str, Sequence], or list[list]."
    )
