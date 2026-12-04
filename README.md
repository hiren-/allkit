# Allkit

**Every tool you need, in one kit.** A private, in-browser collection of **590 tools across 32
categories** — money & tax calculators, health, engineering, maths and astrology, plus developer,
text, data, design, colour, security, math, time, web, business, social and random utilities.

Built with **Flask**, styled with a warm **neo-brutalist** design system ported from jellykit.site.

- **One catalogue, one URL scheme:** `/<category>` and `/<category>/<slug>` — no separate
  “calculators vs tools” split.
- **Schema-driven:** each tool is defined once (inputs, copy, FAQ, related) and rendered by one
  shared runtime with live results, charts, tables, CSV/Excel export and share links.
- **Python engines are the single source of truth** — the live UI, the JSON API and exports all
  use the same maths.
- **Static-hosting ready:** on GitHub Pages the same Python engines run in the browser via **Pyodide**.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python wsgi.py          # http://127.0.0.1:5000
```

## Layout

```
app/
  __init__.py            # app factory
  registry.py            # loads every tool -> routes, search index, sitemap
  engine/                # formatting, finance maths, input coercion
  calculators/           # domain tool modules (wealth, health, tax, engineering, ...)
  toolbox/               # utility tool modules (text, developer, data, design, ...)
  blueprints/            # main pages, tool pages, catalog (legacy redirects), JSON API
  templates/             # base, home, catalog, category, calculator, embed, partials
  static/
    css/                 # tokens.css (jellykit port), components.css, calculator.css
    js/                  # runtime.js, pages.js (Pyodide), search.js, theme.js, saved.js, icons.js
    vendor/chart-4.4.6.umd.min.js
build_static.py          # static export + pybundle.json for GitHub Pages
Dockerfile
.github/workflows/       # ci.yml, pages.yml, docker.yml
tests/
```

## Routes

| Path | What |
|---|---|
| `/` | home |
| `/catalog` | all tools (filterable); `/tools` is an alias |
| `/<category>` | category |
| `/<category>/<slug>` | tool |
| `/api/compute/<category>/<slug>` | live compute |
| `/api/export/<csv\|xlsx>/<category>/<slug>` | exports |
| `/search-index.json`, `/sitemap.xml`, `/robots.txt`, `/manifest.webmanifest`, `/sw.js` | generated |

## Adding a tool

Add a schema + engine to any module (see `app/toolbox/text.py` for the simplest example):

```python
TOOLS = [{
    "slug": "my-tool", "engine": "my-tool", "category": "text",
    "title": "...", "h1": "...", "description": "...", "keywords": "...",
    "inputs": [{"id": "text", "label": "Text", "type": "textarea", "default": ""}],
    "related": [], "content": {"faq": [{"q": "?", "a": "!"}]},
}]

def my_tool(inputs, schema):
    from ..engine import format as f
    return {"summary": f.summary("Result", "…", "", "INR", "text"),
            "output": {"label": "Result", "text": inputs["text"].upper()}}

TOOL_ENGINES = {"my-tool": my_tool}
```

Routes, search, sitemap and JSON-LD are generated automatically. To add a whole category, append
it to `app/toolbox/categories.py` (with an `icon`) or `app/calculators/categories.py`.

## Deployment

### GitHub Pages (static + in-browser Python)

`build_static.py` exports every page to `_site/` and writes `pybundle.json` (the pure Python
engine packages). On Pages, `runtime.js` falls back to `pages.js`, which loads **Pyodide** and runs
the real Python engines in the browser — so live calculation works without a server.

`pages.yml` builds with `BASE_PATH=/<repo>/` (root-absolute URLs are rewritten and
`window.__CE_BASE__` is injected) and deploys to Pages. Enable **Settings → Pages → Source: GitHub Actions**.

### Docker / any host (full Flask app)

```bash
docker build -t allkit .
docker run -p 8000:8000 allkit           # gunicorn, http://localhost:8000
```

`docker.yml` pushes the image to GitHub Container Registry (`ghcr.io/<owner>/<repo>`).

### CI

`ci.yml` runs `pytest` and a static-build smoke test on every push/PR.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```
