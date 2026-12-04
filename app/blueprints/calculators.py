"""Unified tool pages: ``/<category>/<slug>`` for every calculator and tool."""
import json

from flask import Blueprint, abort, render_template

from ..registry import registry

bp = Blueprint("calculators", __name__)


def _ce_config(schema):
    return {
        "slug": schema["slug"],
        "engine": schema["engine"],
        "category": schema["category"],
        "currency": schema.get("currency", "INR"),
        "inputs": schema.get("inputs", []),
        "api": schema["api_url"],
    }


def _default_inputs(schema):
    return {field["id"]: field.get("default") for field in schema.get("inputs", [])}


def _run(schema, values):
    fn = registry.engines.get(schema["engine"])
    return fn(values, schema) if fn else None


def _related(schema):
    out = []
    for slug in schema.get("related", []):
        s = registry.get_by_slug(slug)
        if s:
            out.append(s)
    if not out:
        cat = registry.get_category(schema["category"])
        if cat:
            out = [t for t in cat["tools"] if t["slug"] != schema["slug"]][:4]
    return out[:6]


@bp.route("/<category_key>/<slug>")
def calculator(category_key, slug):
    schema = registry.get(category_key, slug)
    if not schema:
        abort(404)
    values = _default_inputs(schema)
    vm = _run(schema, values)
    cat = registry.get_category(schema["category"])
    return render_template(
        "calculator.html",
        schema=schema,
        vm=vm,
        vm_json=json.dumps(vm),
        config=_ce_config(schema),
        config_json=json.dumps(_ce_config(schema)),
        values=values,
        related=_related(schema),
        category=cat,
        category_url=cat["url"] if cat else "/catalog",
        export_base="/api/export",
    )


@bp.route("/<category_key>/<slug>/embed")
def embed(category_key, slug):
    schema = registry.get(category_key, slug)
    if not schema:
        abort(404)
    values = _default_inputs(schema)
    vm = _run(schema, values)
    return render_template(
        "embed.html",
        schema=schema,
        vm=vm,
        vm_json=json.dumps(vm),
        config=_ce_config(schema),
        config_json=json.dumps(_ce_config(schema)),
        values=values,
    )
