"""Plain-Python example: build a sales report and write it to a PDF.

Run:  python examples/sales_report.py
"""

from __future__ import annotations

from datetime import date

from st_report import Chart, Column, Format, KPI, KPIGrid, Report, Section, Table, Text

ROWS = [
    {"product": "Coffee", "region": "South", "revenue": 48210.5, "orders": 312, "date": date(2026, 1, 5)},
    {"product": "Coffee", "region": "North", "revenue": 18740.0, "orders": 141, "date": date(2026, 1, 9)},
    {"product": "Tea", "region": "South", "revenue": 9250.75, "orders": 88, "date": date(2026, 1, 12)},
    {"product": "Tea", "region": "Southeast", "revenue": 21430.0, "orders": 176, "date": date(2026, 1, 18)},
    {"product": "Juice", "region": "Northeast", "revenue": 7300.0, "orders": 64, "date": date(2026, 1, 22)},
    {"product": "Juice", "region": "South", "revenue": 15320.25, "orders": 120, "date": date(2026, 1, 27)},
]


def build_report() -> Report:
    total = sum(row["revenue"] for row in ROWS)
    orders = sum(row["orders"] for row in ROWS)
    avg_order = total / orders

    revenue_by_region: dict[str, float] = {}
    for row in ROWS:
        revenue_by_region[row["region"]] = revenue_by_region.get(row["region"], 0.0) + row["revenue"]

    report = Report(
        "Sales Report",
        subtitle="January 2026",
        author="BI Team",
        date=date(2026, 2, 1),
        meta={"client": "ACME Inc."},
    )
    report.add(
        KPIGrid(
            [
                KPI("Revenue", total, fmt=Format(decimals=2, prefix="$ ")),
                KPI("Orders", orders, fmt="{:,.0f}"),
                KPI("Avg. order value", avg_order, fmt=Format(decimals=2, prefix="$ ")),
            ],
            columns=3,
        ),
        Section(
            "Charts",
            [
                Chart(
                    "bar",
                    revenue_by_region,
                    title="Revenue by region",
                    height="55mm",
                )
            ],
        ),
        Section(
            "Summary",
            [Text("This report consolidates sales by product and region for the period.")],
        ),
        Section(
            "Details",
            [
                Table(
                    ROWS,
                    columns=[
                        Column("product", label="Product"),
                        Column("region", label="Region"),
                        Column("revenue", label="Revenue", fmt=Format(decimals=2, prefix="$ ")),
                        Column("orders", label="Orders", fmt="{:,.0f}"),
                        Column("date", label="Date"),
                    ],
                    caption="Sales by product, region and date.",
                    footnotes=["Amounts in USD, net of tax."],
                )
            ],
        ),
    )
    return report


if __name__ == "__main__":
    path = build_report().save("sales_report.pdf")
    print(f"Wrote {path} ({len(path.read_bytes())} bytes)")
