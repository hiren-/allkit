"""Load every category module and expose its ``SCHEMAS`` and ``ENGINES``."""
from importlib import import_module

from .categories import CATEGORIES, CATEGORY_BY_KEY, CATEGORY_TITLE, MODULES  # noqa: F401


def load_calculators():
    schemas = []
    engines = {}
    for mod_name in MODULES:
        try:
            module = import_module("." + mod_name, __package__)
        except ModuleNotFoundError:
            # A category that is not implemented yet is simply skipped.
            continue
        for schema in getattr(module, "SCHEMAS", []):
            schemas.append(dict(schema))
        for name, fn in getattr(module, "ENGINES", {}).items():
            engines[name] = fn
    return schemas, engines
