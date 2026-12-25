"""Visual theme.

Colors are stored as hex strings so the core stays free of any PDF-library
imports; the backend converts them. The default palette follows Streamlit.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

from .errors import ValidationError


@dataclass(frozen=True)
class Theme:
    name: str = "default"
    font: str = "Helvetica"
    font_bold: str = "Helvetica-Bold"
    mono: str = "Courier"
    base_size: float = 10.0
    primary: str = "#FF4B4B"
    text: str = "#262730"
    muted: str = "#808495"
    line: str = "#E6E8EC"
    zebra: str = "#F6F7F9"


DEFAULT = Theme()

_REGISTRY: dict[str, Theme] = {"default": DEFAULT}


def register_theme(theme: Theme) -> Theme:
    _REGISTRY[theme.name] = theme
    return theme


def get_theme(theme: str | Theme | None) -> Theme:
    if theme is None:
        return DEFAULT
    if isinstance(theme, Theme):
        return theme
    if isinstance(theme, str):
        try:
            return _REGISTRY[theme]
        except KeyError:
            known = ", ".join(sorted(_REGISTRY))
            raise ValidationError(
                f"Unknown theme {theme!r} (available: {known})."
            ) from None
    raise ValidationError(f"Unsupported theme type: {type(theme).__name__}")


__all__ = ["Theme", "DEFAULT", "register_theme", "get_theme", "fields"]
