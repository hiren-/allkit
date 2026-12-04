"""Public pages: home, catalogue, category, search, saved and generated static assets."""
from flask import Blueprint, Response, abort, current_app, jsonify, render_template, request

from ..registry import registry

bp = Blueprint("main", __name__)

EXAMPLE_SLUGS = [
    "sip-calculator",
    "home-loan-emi-calculator",
    "income-tax-calculator",
    "bmi-calculator",
    "word-counter",
    "json-formatter",
    "case-converter",
]


def _defaults(schema):
    return {f["id"]: f.get("default") for f in schema.get("inputs", [])}


@bp.route("/")
def index():
    picked = [registry.get_by_slug(s) for s in EXAMPLE_SLUGS]
    examples = []
    for schema in picked:
        if not schema:
            continue
        fn = registry.engines.get(schema["engine"])
        vm = fn(_defaults(schema), schema) if fn else None
        examples.append({"schema": schema, "vm": vm})
    if not examples:
        examples = [{"schema": s, "vm": None} for s in registry.tools[:7]]
    return render_template(
        "home.html",
        examples=examples,
        categories=registry.categories,
        total=len(registry.tools),
    )


@bp.route("/catalog")
@bp.route("/tools")
def catalog():
    q = request.args.get("q", "").strip()
    cat_key = request.args.get("c")
    tools = registry.tools
    active = None
    if cat_key and registry.get_category(cat_key):
        active = registry.get_category(cat_key)
        tools = active["tools"]
    return render_template("catalog.html", tools=tools, q=q, active=active, categories=registry.categories)


@bp.route("/search")
def search():
    q = request.args.get("q", "").strip()
    results = registry.search(q, limit=40) if q else []
    return render_template("search.html", q=q, results=results)


@bp.route("/saved")
def saved():
    return render_template("saved.html")


@bp.route("/my-plan")
def my_plan():
    return render_template("my_plan.html")


@bp.route("/about")
def about():
    return render_template("about.html", total=len(registry.tools))


@bp.route("/<category_key>")
def category(category_key):
    cat = registry.get_category(category_key)
    if not cat:
        abort(404)
    return render_template("category.html", category=cat)


# --------------------------------------------------------------------------- #
# generated assets
# --------------------------------------------------------------------------- #
@bp.route("/search-index.json")
def search_index():
    return Response(
        registry.search_index_json(),
        mimetype="application/json",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@bp.route("/sitemap.xml")
def sitemap():
    root = current_app.config["SITE_URL"].rstrip("/")
    urls = ["{}/".format(root), "{}/catalog".format(root)]
    for c in registry.categories:
        urls.append("{}/{}".format(root, c["key"]))
        for s in c["tools"]:
            urls.append("{}{}".format(root, s["url"]))
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        parts.append("<url><loc>{}</loc></url>".format(u))
    parts.append("</urlset>")
    return Response("\n".join(parts), mimetype="application/xml")


@bp.route("/robots.txt")
def robots():
    root = current_app.config["SITE_URL"].rstrip("/")
    body = "User-agent: *\nAllow: /\n\nSitemap: {}/sitemap.xml\n".format(root)
    return Response(body, mimetype="text/plain")


@bp.route("/manifest.webmanifest")
def manifest():
    data = {
        "id": "/",
        "name": "{} — every tool in one kit".format(current_app.config["SITE_NAME"]),
        "short_name": current_app.config["SITE_NAME"],
        "description": "Thousands of calculators and utilities — money, health, code, text, design and more. All in your browser.",
        "start_url": "/?source=pwa",
        "scope": "/",
        "display": "standalone",
        "background_color": "#eee9df",
        "theme_color": "#eee9df",
        "lang": "en-IN",
        "icons": [
            {"src": "/static/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/img/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    return jsonify(data)


@bp.route("/sw.js")
def service_worker():
    js = """
const CACHE = 'allkit-v1';
self.addEventListener('install', (e) => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== location.origin) return;
  event.respondWith(
    caches.open(CACHE).then((cache) =>
      fetch(request).then((res) => { cache.put(request, res.clone()); return res; })
        .catch(() => cache.match(request))
    )
  );
});
"""
    return Response(js, mimetype="application/javascript")
