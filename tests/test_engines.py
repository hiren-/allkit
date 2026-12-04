"""Structural tests: every Allkit tool must render and compute."""
import json

import pytest

from app import create_app
from app.engine import format as f
from app.registry import registry

app = create_app()

TOOLS = registry.tools


def _defaults(schema):
    return {field["id"]: field.get("default") for field in schema.get("inputs", [])}


def test_registry_loaded():
    assert len(TOOLS) > 500
    assert len(registry.categories) >= 32


def test_formatting_indian_grouping():
    assert f.money(2323391) == "₹23,23,391"
    assert f.money(1200000) == "₹12,00,000"
    assert f.short(19888715) == "₹1.99 Cr"
    assert f.money(1000, 0, "USD") == "$1,000"


def test_search_index_matches_tools():
    idx = json.loads(registry.search_index_json())
    assert len(idx) == len(TOOLS)


@pytest.mark.parametrize("schema", TOOLS, ids=lambda s: s["category"] + "/" + s["slug"])
def test_engine_computes(schema):
    fn = registry.engines.get(schema["engine"])
    assert fn is not None, "missing engine for {}".format(schema["slug"])
    vm = fn(_defaults(schema), schema)
    assert isinstance(vm, dict) and vm
    assert any(k in vm for k in ("summary", "cards", "stats", "tables", "chart", "output"))


@pytest.mark.parametrize("schema", TOOLS, ids=lambda s: s["category"] + "/" + s["slug"])
def test_page_renders(schema):
    client = app.test_client()
    assert client.get(schema["url"]).status_code == 200


def test_api_and_export():
    client = app.test_client()
    schema = TOOLS[0]
    r = client.post(schema["api_url"], json={"inputs": {}})
    assert r.status_code == 200 and r.get_json()["ok"]
    r = client.post("/api/export/csv/{}/{}".format(schema["category"], schema["slug"]), json={"inputs": {}})
    assert r.status_code == 200
    r = client.post("/api/export/xlsx/{}/{}".format(schema["category"], schema["slug"]), json={"inputs": {}})
    assert r.status_code == 200


def test_core_pages():
    client = app.test_client()
    for url in ["/", "/catalog", "/about", "/search", "/saved", "/my-plan", "/search-index.json"]:
        assert client.get(url).status_code == 200
    assert client.get("/tools").status_code == 200  # alias for /catalog
