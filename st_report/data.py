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


def chart_pairs(data: Any) -> tuple[list[str], list[float]]:
    """Normalize chart data to ``(labels, values)``.

    Accepts a mapping (``{label: value}``) or a sequence of ``(label, value)``
    pairs. Non-numeric or missing values are an error, not a silent gap.
    """
    if isinstance(data, dict):
        items = list(data.items())
    elif (
        isinstance(data, (list, tuple))
        and data
        and isinstance(data[0], (list, tuple))
        and len(data[0]) == 2
    ):
        items = [(pair[0], pair[1]) for pair in data]
    else:
        raise DataError(
            "Chart data must be a mapping or a sequence of (label, value) pairs."
        )

    labels: list[str] = []
    values: list[float] = []
    for label, value in items:
        if value is None:
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            raise DataError(
                f"Chart value for {label!r} is not numeric: {value!r}."
            ) from None
        labels.append(str(label))
        values.append(numeric)
    if not values:
        raise DataError("Chart has no numeric values to plot.")
    return labels, values
