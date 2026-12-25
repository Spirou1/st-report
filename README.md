# st-report

Declarative PDF reports for Streamlit (and plain Python).

```python
from st_report import Report, KPI, Table, Column
from st_report.streamlit import download_button

df = ...  # pandas.DataFrame

report = Report("Sales Report", author="Data Team")
report.add(
    KPI("Revenue", 1_234_567),
    Table(df, columns=[Column("product"), Column("revenue", align="right")]),
)

download_button(report, filename="sales_report.pdf")
```

- Pure Python library — no React, no TS, no custom component.
- Clean `pip install`, no system libraries (reportlab backend).
- Core works without Streamlit; `st_report.streamlit` is optional.

See [`SPEC.md`](SPEC.md) for the design.

## Install

```bash
pip install st-report

# with Streamlit support
pip install "st-report[streamlit]"
```

## Run the examples

```bash
# plain Python: writes a PDF
python examples/sales_report.py

# Streamlit app: native download button
streamlit run examples/streamlit_app.py
```

## Development

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
```

## Status

`0.1.0` — early skeleton: blocks, PDF rendering, and a native Streamlit
download button.
