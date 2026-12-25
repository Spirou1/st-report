# st-report

Relatórios em PDF declarativos para **Streamlit** (e Python puro).

```python
import streamlit as st
from st_report import Report, KPI, Table, Column
from st_report.streamlit import download_button

df = ...  # pandas.DataFrame

rep = Report("Relatório de Vendas", author="Time X")
rep.add(
    KPI("Receita", 1_234_567, fmt="R${:,.0f}"),
    Table(df, columns=[Column("produto"), Column("receita", align="right")]),
)

download_button(rep, filename="vendas.pdf")
```

- Biblioteca Python pura: sem React, sem TS, sem custom component.
- `pip install` limpo, **sem libs de sistema** (backend reportlab).
- Core funciona sem Streamlit; `st_report.streamlit` é opcional.

A especificação viva está em [`SPEC.md`](SPEC.md).

## Desenvolvimento

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
```

## Status

`0.1.0` — esqueleto que gera PDF, com integração Streamlit via `st.download_button`.
