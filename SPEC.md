# st-report — specification v0.2 (phase 1)

A pure-Python library for generating **declarative PDF reports**, with **native**
Streamlit integration. It is not a custom component: there is no React, no TS,
and no `st.components`. The "download PDF button" is the native
`st.download_button`, wrapped by a small helper.

> This version revises the v0.1 spec. The changes are listed in
> [§9](#9-changes-from-v01).

PyPI name: `st-report`. License: MIT. Python ≥ 3.10.

---

## 1. Principles (non-negotiable)

1. **Streamlit-free core.** `st_report` works in a plain script, FastAPI, or CLI.
   The Streamlit import lives only in `st_report.streamlit`. `import st_report`
   never imports streamlit.
2. **No network during render.** Images and fonts come from local bytes/files. No
   HTTP request inside `render()`.
3. **Deterministic per environment + version.** Same input, same environment,
   same version → same bytes. **Not** guaranteed across different environments
   (see [§5](#5-determinism)).
4. **Fail loudly.** An invalid block raises a typed error with the index and
   cause; it never emits a silently wrong PDF.
5. **One spec, two renderers.** The document model is serializable (JSON) so the
   phase-2 interactive table can consume the same definition.

## 2. Phase-1 scope

**In:** pip-installable library; `Report`/blocks; PDF rendering via reportlab; a
Streamlit download helper; typed errors; a determinism test.

**Out (roadmap):** table of contents and themes (0.2–0.4); batch/preview/CLI
(0.3); Typst/WeasyPrint backends; visual editor; email/scheduling; DOCX/XLSX;
HTML with JS; interactive table (phase 2, `st.components.v2`).

## 3. Architecture

```
st-report/
  pyproject.toml
  SPEC.md
  st_report/
    __init__.py            # public API (does not import streamlit)
    errors.py              # StReportError, ValidationError, DataError, RenderError
    format.py              # Format + fmt resolution (str|callable|Format)
    theme.py               # Theme (colors/fonts as neutral values)
    spec.py                # Report, Page, Section, Text, KPI, KPIGrid, Table, Column, PageBreak
    data.py                # data adapter -> (columns, rows)
    model.py               # report -> JSON-serializable dict
    backends/
      base.py              # Backend (Protocol) + RenderOptions
      reportlab_backend.py # v1 backend (reportlab)
    render/
      html.py              # approximate HTML preview
    streamlit/
      api.py               # download_button(...) via st.download_button + cache
  examples/
  tests/
```

`Backend` is a `Protocol`; swapping or adding a backend does not change the
public API.

## 4. Public API (v0.1.0)

### 4.1 Report

```python
Report(title, *, subtitle=None, author=None, date=None, lang="en",
       page=None, theme="default", toc=False, meta=None,
       deterministic=True, max_pages_warn=200)

Report.add(*blocks) -> Report          # chainable
Report.render(format="pdf"|"html", *, backend=None) -> bytes | str
Report.render_html() -> str
Report.save(path, **kw) -> Path
Report.to_json(*, include_data=False) -> str
Report.cache_key() -> str
Report.blocks -> tuple                 # top-level blocks
```

`render()` is idempotent. `format="html"` returns an approximate preview.

### 4.2 Page

```python
Page(size="A4", orientation="portrait", margin="20mm",
     header="{title}", footer="{page} / {pages}", header_align="left",
     numbers_from=1, first_page_blank_header=False)
```

`size`: `A4|A3|Letter` or `(width_mm, height_mm)`. `margin`: CSS-like
(`"20mm"`, `"20mm 18mm 22mm 18mm"`). Header/footer tokens: `{title}`, `{date}`,
`{author}`, `{page}`, `{pages}`, `{meta.<key>}`.

### 4.3 Blocks (v0.1.0)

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

`data` accepts `pandas.DataFrame`, `list[dict]`, `dict[str, Sequence]`, or
`list[list]`.

### 4.4 FormatLike

```python
FormatLike = str | Callable[[Any], str] | Format

Format(*, thousands=",", decimal=".", decimals=None, prefix="", suffix="")
```

Rules: a `str` containing `{}` uses `str.format`; a `str` without `{}` uses
`format(value, spec)`; a `callable` receives the raw value; `None`/`NaN` →
`na_rep`. Formatting is applied **before** escaping.

## 5. Determinism

- `render()` uses reportlab's `invariant=1` (fixed date/IDs) when
  `deterministic=True`.
- Fixed metadata: `Title`, `Author`, `Producer`, `Creator`.
- Stable ordering in every serialization (`sort_keys=True`).
- Fonts: reportlab's built-in Type1 fonts (Helvetica/Courier) in v1; embedded TTF
  arrives in 0.2.
- Honest limit of the guarantee: stable **in the same environment + version**.
  reportlab does not depend on system fonts, so the variation range is small
  (reportlab/zlib version). Document it.

## 6. V1 backend: reportlab

Reason: clean `pip install`, **no system libraries**, BSD-3 license. Native
features: pagination, repeated table headers (`repeatRows`), footer with
`page X / Y` (two-pass canvas), TOC (0.2), embedded fonts, deterministic output
(`invariant`).

WeasyPrint/Typst come later, behind the same `Backend`, as optional extras —
without changing the public API.

## 7. Streamlit integration

```python
# st_report/streamlit/api.py
def download_button(rep, filename="report.pdf", *, label="Download PDF",
                    format="pdf", mime="application/pdf", cache=True,
                    key=None, help=None) -> bool: ...
```

- **Eager + cache.** The native button needs the bytes at draw time, so we render
  and store them in `st.cache_data` under `rep.cache_key()`. Reruns do not
  regenerate.
- `streamlit` is an optional extra `[streamlit]`. Lazy import inside `api.py`.
- No `preview()`/`render_batch()` in v1 (0.3). HTML preview via `st.html` is
  0.2 (never `components.html`, deprecated in 1.56).

## 8. Errors and tests

```python
StReportError
├── ValidationError   # invalid block/column (block index)
├── DataError         # table too large, unsupported data
└── RenderError       # backend failure (block_index + cause)
```

v0.1 tests: PDF structure (pypdf: `%PDF`, pages, text), determinism (two renders
→ identical bytes), stable `cache_key`, `ValidationError` for a missing column,
`DataError` for `max_rows`, and `import st_report` does **not** import streamlit.

## 9. Changes from v0.1

| # | v0.1 (Hermes) | v0.2 |
|---|---|---|
| 1 | WeasyPrint backend (CSS Paged Media) | **reportlab** (pip-clean); WeasyPrint becomes a future extra |
| 2 | `templates/*.html.j2` + CSS (§5) | `render/layout.py` on top of reportlab |
| 3 | `format="png"` | removed (reportlab emits PDF) |
| 4 | `preview` via `components.html` | removed in v1; approximate `render_html` |
| 5 | `st-present`/`st-table` coupled (§12) | frozen for phase 2 |
| 6 | determinism "across machines" | "same environment + version" |
| 7 | `render_batch` with threads | out of v1 (0.3, process-based) |
| 8 | "generate only on click" | eager + `st.cache_data` (native button needs bytes) |
| 9 | rushing to 1.0.0 | 1.0 only with real users |

## 10. Roadmap

| version | content |
|---|---|
| 0.1.0 | spec + blocks + PDF (reportlab) + `download_button` |
| 0.2.0 | table of contents (TOC), running header, embedded TTF, `Image`/`Callout`, HTML preview |
| 0.3.0 | batch (processes) + CLI + `st.preview` |
| 0.4.0 | themes + alternative backend (Typst/WeasyPrint) |
| 1.0.0 | full docs + 3 examples + frozen API |
