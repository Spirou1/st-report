"""Streamlit helpers.

Importing this module does not import Streamlit until a helper is called, so
``import st_report`` stays clean and Streamlit remains an optional dependency.
"""

from __future__ import annotations

from typing import Any, Callable

from ..spec import Report


def _streamlit():
    try:
        import streamlit as st  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on install
        raise RuntimeError(
            "st_report.streamlit requires Streamlit. Install it with: "
            "pip install 'st-report[streamlit]'."
        ) from exc
    return st


_cached_render: Callable[..., bytes] | None = None


def _get_cached_render() -> Callable[..., bytes]:
    global _cached_render
    if _cached_render is None:
        st = _streamlit()
        if hasattr(st, "cache_data"):

            @st.cache_data(show_spinner=False)
            def _render_pdf(cache_key: str, _build: Callable[[], bytes]) -> bytes:
                # cache_key is hashed; _build is excluded from hashing by the
                # leading underscore and only runs on a cache miss.
                return _build()

            _cached_render = _render_pdf
        else:  # Streamlit < 1.18 has no st.cache_data; render without caching.

            def _render_pdf(cache_key: str, _build: Callable[[], bytes]) -> bytes:
                return _build()

            _cached_render = _render_pdf
    return _cached_render


def render_bytes(rep: Report, *, format: str = "pdf", cache: bool = True) -> bytes | str:
    """Render ``rep``, memoized by ``rep.cache_key()`` when ``cache=True``."""
    if not cache:
        return rep.render(format=format)
    return _get_cached_render()(rep.cache_key(), lambda: rep.render(format=format))


def download_button(
    rep: Report,
    filename: str = "relatorio.pdf",
    *,
    label: str = "Baixar PDF",
    format: str = "pdf",
    mime: str | None = None,
    cache: bool = True,
    key: str | None = None,
    help: str | None = None,
) -> bool:
    """Render ``rep`` and present a native ``st.download_button``.

    Because the native button needs the bytes at draw time, rendering happens
    eagerly and is memoized by the report's cache key, so reruns don't
    regenerate the PDF.
    """
    st = _streamlit()
    data = render_bytes(rep, format=format, cache=cache)
    if mime is None:
        mime = "application/pdf" if format == "pdf" else "text/html"
    return st.download_button(
        label=label,
        data=data,
        file_name=filename,
        mime=mime,
        key=key,
        help=help,
    )


__all__ = ["download_button", "render_bytes"]
