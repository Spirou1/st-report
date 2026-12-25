"""Streamlit example: a native download button for a generated PDF.

Run:  streamlit run examples/streamlit_app.py

Requires: pip install 'st-report[streamlit]'
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from st_report import Format, KPI, KPIGrid, Report, Section, Table, Text
from st_report.streamlit import download_button

st.set_page_config(page_title="st-report demo", page_icon="📄")
st.title("Sales Report")

revenue = st.slider("Simulated revenue ($)", 10_000, 1_000_000, 250_000, step=10_000)
orders = st.slider("Orders", 10, 5_000, 820, step=10)
region = st.selectbox("Region", ["South", "Southeast", "Northeast", "North"])

rows = [
    {"region": region, "revenue": revenue, "orders": orders, "date": date(2026, 1, 31)},
]

report = Report(
    "Sales Report",
    subtitle="Generated in Streamlit",
    author="BI Team",
    date=date(2026, 2, 1),
)
report.add(
    KPIGrid(
        [
            KPI("Revenue", revenue, fmt=Format(decimals=2, prefix="$ ")),
            KPI("Orders", orders, fmt="{:,.0f}"),
            KPI("Avg. order value", revenue / orders, fmt=Format(decimals=2, prefix="$ ")),
        ],
        columns=3,
    ),
    Section("Summary", [Text(f"Consolidated for the **{region}** region in the period.")]),
    Section("Details", [Table(rows, caption="Sales for the period.")]),
)

with st.expander("Preview (approximate HTML)"):
    st.html(report.render_html())

download_button(report, filename="sales_report.pdf")
