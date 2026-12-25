"""Smoke tests for the v0.1.0 skeleton."""

from __future__ import annotations

import io
import subprocess
import sys
from datetime import date

import pypdf
import pytest

from st_report import (
    Chart,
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
    {"product": "Coffee", "revenue": 48210.5, "date": date(2026, 1, 5)},
    {"product": "Tea", "revenue": 9250.75, "date": date(2026, 1, 12)},
    {"product": "Juice", "revenue": 15320.25, "date": date(2026, 1, 27)},
]


def build_report() -> Report:
    rep = Report(
        "Sales Report",
        subtitle="January 2026",
        author="BI Team",
        date=date(2026, 2, 1),
    )
    rep.add(
        KPIGrid(
            [
                KPI("Revenue", 72781.5, fmt=Format(decimals=2, prefix="$ ")),
                KPI("Orders", 344, fmt="{:,.0f}", delta=12.5),
            ],
            columns=2,
        ),
        Section("Summary", [Text("Consolidated for the period.")], level=1),
        Section(
            "Details",
            [
                Table(
                    ROWS,
                    columns=[
                        Column("product", label="Product"),
                        Column("revenue", label="Revenue", fmt=Format(decimals=2, prefix="$ ")),
                        Column("date", label="Date"),
                    ],
                    caption="Sales by product.",
                    footnotes=["Amounts in USD."],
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
    assert "Sales Report" in text
    assert "Summary" in text


def test_render_is_deterministic():
    assert build_report().render() == build_report().render()


def test_cache_key_is_stable():
    assert build_report().cache_key() == build_report().cache_key()


def test_render_html_preview():
    html = build_report().render_html()
    assert html.startswith("<!doctype html>")
    assert "Sales Report" in html
    assert "<table>" in html


def test_missing_column_raises_validation_error_with_index():
    rep = Report("Report")
    rep.add(Text("ok"))
    rep.add(Table(ROWS, columns=[Column("missing_column")]))
    with pytest.raises(ValidationError) as info:
        rep.render()
    assert "block #1" in str(info.value)


def test_max_rows_raises_data_error():
    rep = Report("Report")
    rep.add(Table(ROWS, max_rows=1))
    with pytest.raises(DataError):
        rep.render()


def test_unsupported_block_type():
    with pytest.raises(ValidationError):
        Report("Report").add("not a block")


def test_header_and_footer_with_page_numbers():
    rep = Report("Unique Title", date=date(2026, 2, 1))
    rep.add(Text(" ".join(f"word{i}" for i in range(1500))))
    pdf = rep.render()
    reader = pypdf.PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) >= 2
    text = "".join(page.extract_text() for page in reader.pages)
    assert "Unique Title" in text
    total = len(reader.pages)
    assert f"{total} / {total}" in text


def test_chart_renders():
    rep = Report("Chart Report", date=date(2026, 2, 1))
    rep.add(Chart("bar", {"A": 3, "B": 5, "C": 2}, title="Counts by category"))
    rep.add(Chart("line", [("Jan", 1), ("Feb", 3), ("Mar", 2)], title="Trend"))
    pdf = rep.render()
    reader = pypdf.PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) >= 1
    text = reader.pages[0].extract_text()
    assert "Counts by category" in text
    assert "Trend" in text


def test_nat_and_nan_render_as_na():
    import numpy as np
    import pandas as pd

    df = pd.DataFrame(
        {"when": [pd.Timestamp("2026-01-01"), pd.NaT], "value": [1.0, np.nan]}
    )
    rep = Report("Missing values", date=date(2026, 2, 1))
    rep.add(Table(df))
    pdf = rep.render()
    text = pypdf.PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
    assert "Missing values" in text
    assert "—" in text


def test_core_import_does_not_import_streamlit():
    code = (
        "import sys, st_report; "
        "assert 'streamlit' not in sys.modules, 'streamlit was imported by st_report'"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
