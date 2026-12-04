"""Build a fully static copy of Allkit for GitHub Pages.

- Renders every page with the Flask test client and writes it to ``_site/``.
- Rewrites root-absolute URLs to a configurable base path (for project Pages).
- Generates ``pybundle.json`` (the pure-Python engine source) so the browser can run the real
  Python engines via Pyodide on static hosting.

Usage:
    BASE_PATH=/my-repo/ OUT_DIR=_site .venv/bin/python build_static.py
"""
import json
import os
import re
import shutil

from app import create_app
from app.registry import registry

BASE = os.environ.get("BASE_PATH", "/")
if not BASE.startswith("/"):
    BASE = "/" + BASE
if not BASE.endswith("/"):
    BASE += "/"
OUT = os.path.abspath(os.environ.get("OUT_DIR", "_site"))

app = create_app()
client = app.test_client()


def all_urls():
    urls = ["/", "/about", "/catalog", "/search", "/saved", "/my-plan",
            "/search-index.json", "/sitemap.xml", "/robots.txt",
            "/manifest.webmanifest", "/sw.js"]
    for c in registry.categories:
        urls.append("/" + c["key"])
        for s in c["tools"]:
            urls.append(s["url"])
    return urls


def rewrite(html):
    if BASE != "/":
        # prefix root-absolute src/href/action and JS string literals, but not protocol-relative //
        html = re.sub(r'(["\'])/(?!/)', lambda m: m.group(1) + BASE, html)
    inject = '<script>window.__CE_BASE__={};</script>'.format(json.dumps(BASE))
    return html.replace("<head>", "<head>" + inject, 1)


def write_file(path, data):
    full = os.path.join(OUT, path.lstrip("/"))
    os.makedirs(os.path.dirname(full) or OUT, exist_ok=True)
    binary = isinstance(data, bytes)
    with open(full, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8"})) as fh:
        fh.write(data)


def build_pybundle():
    bundle = {"ce/__init__.py": ""}
    roots = [("app/engine", "ce/engine"), ("app/calculators", "ce/calculators"), ("app/toolbox", "ce/toolbox")]
    for src, dst in roots:
        for name in sorted(os.listdir(src)):
            if name.endswith(".py"):
                with open(os.path.join(src, name), encoding="utf-8") as fh:
                    bundle["{}/{}".format(dst, name)] = fh.read()
    write_file("pybundle.json", json.dumps(bundle, ensure_ascii=False))


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT, exist_ok=True)
    count = 0
    for url in all_urls():
        resp = client.get(url)
        if resp.status_code != 200:
            print("  skip {:4} {}".format(resp.status_code, url))
            continue
        if "text/html" in resp.headers.get("Content-Type", ""):
            path = url.strip("/")
            path = (path + "/index.html") if path else "index.html"
            write_file(path, rewrite(resp.get_data(as_text=True)))
        else:
            write_file(url.lstrip("/"), resp.get_data())
        count += 1
    shutil.copytree("app/static", os.path.join(OUT, "static"), dirs_exist_ok=True)
    build_pybundle()
    write_file(".nojekyll", "")
    print("Wrote {} pages to {} (base={})".format(count, OUT, BASE))


if __name__ == "__main__":
    main()
