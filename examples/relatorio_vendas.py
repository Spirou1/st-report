"""Plain-Python example: build a sales report and write it to a PDF.

Run:  python examples/relatorio_vendas.py
"""

from __future__ import annotations

from datetime import date

from st_report import Column, Format, KPI, KPIGrid, Report, Section, Table, Text

ROWS = [
    {"produto": "Café", "região": "Sul", "receita": 48210.5, "pedidos": 312, "data": date(2026, 1, 5)},
    {"produto": "Café", "região": "Norte", "receita": 18740.0, "pedidos": 141, "data": date(2026, 1, 9)},
    {"produto": "Chá", "região": "Sul", "receita": 9250.75, "pedidos": 88, "data": date(2026, 1, 12)},
    {"produto": "Chá", "região": "Sudeste", "receita": 21430.0, "pedidos": 176, "data": date(2026, 1, 18)},
    {"produto": "Suco", "região": "Nordeste", "receita": 7300.0, "pedidos": 64, "data": date(2026, 1, 22)},
    {"produto": "Suco", "região": "Sul", "receita": 15320.25, "pedidos": 120, "data": date(2026, 1, 27)},
]


def build_report() -> Report:
    total = sum(r["receita"] for r in ROWS)
    pedidos = sum(r["pedidos"] for r in ROWS)
    ticket = total / pedidos

    rep = Report(
        "Relatório de Vendas",
        subtitle="Janeiro de 2026",
        author="Equipe de BI",
        date=date(2026, 2, 1),
        meta={"cliente": "ACME Ltda."},
    )
    rep.add(
        KPIGrid(
            [
                KPI("Receita", total, fmt=Format(decimals=2, prefix="R$ ")),
                KPI("Pedidos", pedidos, fmt="{:,.0f}"),
                KPI("Ticket médio", ticket, fmt=Format(decimals=2, prefix="R$ ")),
            ],
            columns=3,
        ),
        Section(
            "Resumo",
            [Text("Este relatório consolida as vendas do período por produto e região.")],
        ),
        Section(
            "Detalhamento",
            [
                Table(
                    ROWS,
                    columns=[
                        Column("produto", label="Produto"),
                        Column("região", label="Região"),
                        Column("receita", label="Receita", fmt=Format(decimals=2, prefix="R$ ")),
                        Column("pedidos", label="Pedidos", fmt="{:,.0f}"),
                        Column("data", label="Data"),
                    ],
                    caption="Vendas por produto, região e data.",
                    footnotes=["Valores em BRL, líquidos de impostos."],
                )
            ],
        ),
    )
    return rep


if __name__ == "__main__":
    report = build_report()
    path = report.save("relatorio_vendas.pdf")
    print(f"Wrote {path} ({len(path.read_bytes())} bytes)")
