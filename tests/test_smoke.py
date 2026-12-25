"""Smoke tests for the v0.1.0 skeleton."""

from __future__ import annotations

import io
import subprocess
import sys
from datetime import date

import pypdf
import pytest

from st_report import (
    Column,
    DataError,
    Format,
    KPI,
    KPIGrid,
    Report,
    Section,
    Table,
    Text,
    ValidationError,
)

ROWS = [
    {"produto": "Café", "receita": 48210.5, "data": date(2026, 1, 5)},
    {"produto": "Chá", "receita": 9250.75, "data": date(2026, 1, 12)},
    {"produto": "Suco", "receita": 15320.25, "data": date(2026, 1, 27)},
]


def build_report() -> Report:
    rep = Report(
        "Relatório de Vendas",
        subtitle="Janeiro de 2026",
        author="Equipe de BI",
        date=date(2026, 2, 1),
    )
    rep.add(
        KPIGrid(
            [
                KPI("Receita", 72781.5, fmt=Format(decimals=2, prefix="R$ ")),
                KPI("Pedidos", 344, fmt="{:,.0f}", delta=12.5),
            ],
            columns=2,
        ),
        Section("Resumo", [Text("Consolidado do período.")], level=1),
        Section(
            "Detalhamento",
            [
                Table(
                    ROWS,
                    columns=[
                        Column("produto", label="Produto"),
                        Column("receita", label="Receita", fmt=Format(decimals=2, prefix="R$ ")),
                        Column("data", label="Data"),
                    ],
                    caption="Vendas por produto.",
                    footnotes=["Valores em BRL."],
                )
            ],
            level=1,
        ),
    )
    return rep


def test_render_pdf_and_extract_text():
    pdf = build_report().render()
    assert isinstance(pdf, bytes)
    assert pdf[:5] == b"%PDF-"
    reader = pypdf.PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) >= 1
    text = reader.pages[0].extract_text()
    assert "Relatório de Vendas" in text
    assert "Resumo" in text


def test_render_is_deterministic():
    assert build_report().render() == build_report().render()


def test_cache_key_is_stable():
    assert build_report().cache_key() == build_report().cache_key()


def test_render_html_preview():
    html = build_report().render_html()
    assert html.startswith("<!doctype html>")
    assert "Relatório de Vendas" in html
    assert "<table>" in html


def test_missing_column_raises_validation_error_with_index():
    rep = Report("X")
    rep.add(Text("ok"))
    rep.add(Table(ROWS, columns=[Column("nao_existe")]))
    with pytest.raises(ValidationError) as info:
        rep.render()
    assert "block #1" in str(info.value)


def test_max_rows_raises_data_error():
    rep = Report("X")
    rep.add(Table(ROWS, max_rows=1))
    with pytest.raises(DataError):
        rep.render()


def test_unsupported_block_type():
    with pytest.raises(ValidationError):
        Report("X").add("not a block")


def test_header_and_footer_with_page_numbers():
    rep = Report("Titulo Unico", date=date(2026, 2, 1))
    rep.add(Text(" ".join(f"palavra{i}" for i in range(1500))))
    pdf = rep.render()
    reader = pypdf.PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) >= 2
    text = "".join(page.extract_text() for page in reader.pages)
    assert "Titulo Unico" in text
    total = len(reader.pages)
    assert f"{total} / {total}" in text


def test_core_import_does_not_import_streamlit():
    code = (
        "import sys, st_report; "
        "assert 'streamlit' not in sys.modules, 'streamlit was imported by st_report'"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
