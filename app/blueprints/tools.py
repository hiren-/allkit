"""Back-compatibility redirects from the old /tools/... URLs to the unified scheme."""
from flask import Blueprint, redirect

from ..registry import registry

bp = Blueprint("legacy_tools", __name__)


@bp.route("/tools/c/<cat_key>")
def tool_category(cat_key):
    cat = registry.get_category(cat_key)
    return redirect("/" + cat_key if cat else "/catalog", code=301)


@bp.route("/tools/<slug>")
def tool(slug):
    schema = registry.get_by_slug(slug)
    if schema:
        return redirect(schema["url"], code=301)
    return redirect("/catalog", code=302)
