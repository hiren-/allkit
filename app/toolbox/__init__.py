"""Jellykit-style toolbox: registry, categories and loader.

Tools reuse the same schema + view-model contract as the calculators, but live under
``/tools/<slug>`` and are grouped into their own categories.
"""
from importlib import import_module

from .categories import TOOLBOX_CATEGORIES

TOOL_CATEGORY_BY_KEY = {c["key"]: c for c in TOOLBOX_CATEGORIES}


def load_tools():
    tools = []
    engines = {}
    for cat in TOOLBOX_CATEGORIES:
        module = cat.get("module")
        if not module:
            continue
        try:
            mod = import_module("." + module, __package__)
        except ModuleNotFoundError:
            continue
        for schema in getattr(mod, "TOOLS", []):
            schema = dict(schema)
            schema.setdefault("category", cat["key"])
            tools.append(schema)
        for name, fn in getattr(mod, "TOOL_ENGINES", {}).items():
            engines[name] = fn
    return tools, engines
