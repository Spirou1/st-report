# st-report — especificação v0.2 (fase 1)

Biblioteca Python pura para gerar **relatórios em PDF de forma declarativa**, com
integração **nativa** ao Streamlit. Não é um custom component: não há React, TS
nem `st.components`. O "botão de baixar PDF" é o widget nativo
`st.download_button`, embrulhado por um helper.

> Esta versão revisa a spec v0.1. As mudanças em relação a ela estão em
> [§9](#9-mudanças-em-relação-à-v01).

Nome no PyPI: `st-report`. Licença: MIT. Python ≥ 3.10.

---

## 1. Princípios (não negociáveis)

1. **Core sem Streamlit.** `st_report` funciona em script Python, FastAPI ou CLI.
   O import de Streamlit vive só em `st_report.streamlit`. `import st_report`
   nunca importa streamlit.
2. **Sem rede no render.** Imagens e fontes vêm de bytes/arquivo local. Nenhuma
   requisição HTTP durante `render()`.
3. **Determinístico por ambiente + versão.** Mesma entrada, mesmo ambiente e
   mesma versão → mesmos bytes. **Não** é garantido entre ambientes diferentes
   (ver [§5](#5-determinismo)).
4. **Falhar alto.** Bloco inválido levanta erro tipado com o índice e a causa;
   nunca gera PDF silenciosamente errado.
5. **Uma spec, dois renderizadores.** O modelo do documento é serializável
   (JSON) para que a tabela interativa da fase 2 consuma a mesma definição.

## 2. Escopo da fase 1

**Dentro:** biblioteca pip-instalável; `Report`/blocos; renderização de PDF via
reportlab; helper de download no Streamlit; erros tipados; teste de determinismo.

**Fora (roadmap):** sumário e temas (0.2–0.4); batch/preview/CLI (0.3); backend
Typst/WeasyPrint; editor visual; e-mail/agendamento; DOCX/XLSX; HTML com JS;
tabela interativa (fase 2, `st.components.v2`).

## 3. Arquitetura

```
st-report/
  pyproject.toml
  SPEC.md
  st_report/
    __init__.py            # API pública (não importa streamlit)
    errors.py              # StReportError, ValidationError, DataError, RenderError
    format.py              # Format + resolução de fmt (str|callable|Format)
    theme.py               # Theme (cores/fontes em valores neutros)
    spec.py                # Report, Page, Section, Text, KPI, KPIGrid, Table, Column, PageBreak
    data.py               # adaptador de dados -> (colunas, linhas)
    model.py               # report -> dict JSON-serializável
    backends/
      base.py              # Backend (Protocol) + RenderOptions
      reportlab_backend.py # backend v1 (reportlab)
    render/
      html.py              # prévia HTML aproximada (sem paginação)
    streamlit/
      api.py               # download_button(...) via st.download_button + cache
  examples/
  tests/
```

O `Backend` é um `Protocol`; trocar/adicionar backend não muda a API pública.

## 4. API pública (v0.1.0)

### 4.1 Report

```python
Report(title, *, subtitle=None, author=None, date=None, lang="pt-BR",
       page=None, theme="default", toc=False, meta=None,
       deterministic=True, max_pages_warn=200)

Report.add(*blocks) -> Report          # encadeável
Report.render(format="pdf"|"html", *, backend=None) -> bytes | str
Report.render_html() -> str
Report.save(path, **kw) -> Path
Report.to_json(*, include_data=False) -> str
Report.cache_key() -> str
Report.blocks -> tuple                 # blocos de topo
```

`render()` é idempotente. `format="html"` devolve prévia aproximada.

### 4.2 Página

```python
Page(size="A4", orientation="portrait", margin="20mm",
     header="{title}", footer="{page} / {pages}", header_align="left",
     numbers_from=1, first_page_blank_header=False)
```

`size`: `A4|A3|Letter` ou `(largura_mm, altura_mm)`. `margin`: CSS-like
(`"20mm"`, `"20mm 18mm 22mm 18mm"`). Tokens de header/footer: `{title}`,
`{date}`, `{author}`, `{page}`, `{pages}`, `{meta.<chave>}`.

### 4.3 Blocos (v0.1.0)

```python
Text(md, *, style="body")            # body|small|caption|note|mono
KPI(label, value, *, delta=None, fmt=None, unit=None, help=None)
KPIGrid(items, *, columns=4, gap="4mm")
Table(data, *, columns=None, spanners=None, footnotes=None, fmt=None,
      align=None, na_rep="—", max_rows=None, truncate=None,
      repeat_header=True, zebra=True, density="normal",
      caption=None, width="100%")
Column(name, *, label=None, width=None, align=None, fmt=None,
       wrap=True, hidden=False)
PageBreak()
Section(title, blocks, *, level=1, page_break=False, id=None, subtitle=None)
```

`data` aceita `pandas.DataFrame`, `list[dict]`, `dict[str, Sequence]` ou
`list[list]`.

### 4.4 FormatLike

```python
FormatLike = str | Callable[[Any], str] | Format

Format(*, thousands=".", decimal=",", decimals=None, prefix="", suffix="")
```

Regras: `str` com `{}` usa `str.format`; `str` sem `{}` usa `format(value, spec)`;
`callable` recebe o valor bruto; `None`/`NaN` → `na_rep`. Formatação aplicada
**antes** do escape.

## 5. Determinismo

- `render()` usa `invariant=1` do reportlab (data/IDs fixos) quando
  `deterministic=True`.
- Metadados fixos: `Title`, `Author`, `Producer`, `Creator`.
- Ordem estável em toda serialização (`sort_keys=True`).
- Fontes: Type1 embutidas no reportlab (Helvetica/Courier) no v1; TTF embutidas
  entram em 0.2.
- Limite honesto da garantia: estável **no mesmo ambiente + mesma versão**.
  Reportlab não depende de fontes do sistema, então o raio de variação é pequeno
  (versão do reportlab/zlib). Documentar isso.

## 6. Backend v1: reportlab

Motivo: `pip install` limpo, **sem libs de sistema**, licença BSD-3. Recursos
nativos: paginação, cabeçalho de tabela repetido (`repeatRows`), rodapé com
`página X / Y` (canvas de dois passes), TOC (0.2), fontes embutidas, saída
determinística (`invariant`).

WeasyPrint/Typst entram depois, atrás do mesmo `Backend`, como extras opcionais —
sem mudar a API.

## 7. Integração com Streamlit

```python
# st_report/streamlit/api.py
def download_button(rep, filename="relatorio.pdf", *, label="Baixar PDF",
                    format="pdf", mime="application/pdf", cache=True,
                    key=None, help=None) -> bool: ...
```

- **Eager + cache.** O botão nativo exige os bytes ao ser desenhado; então
  renderizamos e guardamos em `st.cache_data` com a chave `rep.cache_key()`.
  Reruns não regeneram.
- `streamlit` é extra opcional `[streamlit]`. Import lazy dentro de `api.py`.
- Sem `preview()`/`render_batch()` no v1 (0.3). Prévia HTML via `st.html` fica
  para 0.2 (nunca `components.html`, depreciado na 1.56).

## 8. Erros e testes

```python
StReportError
├── ValidationError   # bloco/coluna inválidos (índice do bloco)
├── DataError         # tabela grande demais, dado não representável
└── RenderError       # falha do backend (block_index + cause)
```

Testes v0.1: PDF estrutural (pypdf: `%PDF`, páginas, texto), determinismo
(dois renders → bytes iguais), `cache_key` estável, `ValidationError` para coluna
inexistente, `DataError` para `max_rows`, `import st_report` **não** importa
streamlit.

## 9. Mudanças em relação à v0.1

| # | v0.1 (Hermes) | v0.2 |
|---|---|---|
| 1 | Backend WeasyPrint (CSS Paged Media) | **reportlab** (pip-clean); WeasyPrint vira extra futuro |
| 2 | `templates/*.html.j2` + CSS (§5) | `render/layout.py` sobre reportlab |
| 3 | `format="png"` | removido (reportlab emite PDF) |
| 4 | `preview` via `components.html` | removido no v1; `render_html` aproximado |
| 5 | `st-present`/`st-table` acoplados (§12) | congelados para a fase 2 |
| 6 | determinismo "entre máquinas" | "mesmo ambiente + versão" |
| 7 | `render_batch` com threads | fora do v1 (0.3, por processos) |
| 8 | "gera só no clique" | eager + `st.cache_data` (botão nativo exige bytes) |
| 9 | correr para 1.0.0 | 1.0 só com usuários reais |

## 10. Roadmap

| versão | conteúdo |
|---|---|
| 0.1.0 | spec + blocos + PDF (reportlab) + `download_button` |
| 0.2.0 | sumário (TOC), cabeçalho corrente, TTF embutida, `Image`/`Callout`, prévia HTML |
| 0.3.0 | batch (processos) + CLI + `st.preview` |
| 0.4.0 | temas + backend alternativo (Typst/WeasyPrint) |
| 1.0.0 | docs completas + 3 exemplos + API congelada |
