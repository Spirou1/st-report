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
st.title("Relatório de Vendas")

receita = st.slider("Receita simulada (R$)", 10_000, 1_000_000, 250_000, step=10_000)
pedidos = st.slider("Pedidos", 10, 5_000, 820, step=10)
regiao = st.selectbox("Região", ["Sul", "Sudeste", "Nordeste", "Norte"])

rows = [
    {"região": regiao, "receita": receita, "pedidos": pedidos, "data": date(2026, 1, 31)},
]

rep = Report(
    "Relatório de Vendas",
    subtitle="Gerado no Streamlit",
    author="Equipe de BI",
    date=date(2026, 2, 1),
)
rep.add(
    KPIGrid(
        [
            KPI("Receita", receita, fmt=Format(decimals=2, prefix="R$ ")),
            KPI("Pedidos", pedidos, fmt="{:,.0f}"),
            KPI("Ticket médio", receita / pedidos, fmt=Format(decimals=2, prefix="R$ ")),
        ],
        columns=3,
    ),
    Section("Resumo", [Text(f"Consolidado da região **{regiao}** no período.")]),
    Section("Detalhamento", [Table(rows, caption="Vendas do período.")]),
)

with st.expander("Prévia (HTML aproximada)"):
    st.html(rep.render_html())

download_button(rep, filename="vendas.pdf")
