"""Allkit unified registry: every calculator and tool is just a "tool".

Loads the calculator modules (app/calculators) and the toolbox modules (app/toolbox) into a
single catalogue with one URL scheme: ``/<category>`` and ``/<category>/<slug>``.
"""
import json
import re

from .calculators import CATEGORIES as CALC_CATEGORIES, load_calculators
from .toolbox import TOOLBOX_CATEGORIES, load_tools


class Registry:
    def __init__(self):
        self.tools = []
        self.by_key = {}
        self.by_slug = {}
        self.engines = {}
        self.categories = []
        self.category_by_key = {}
        self.search_index = []
        self._loaded = False

    # ------------------------------------------------------------------ #
    def load(self):
        calcs, calc_engines = load_calculators()
        tools, tool_engines = load_tools()
        self.engines = {}
        self.engines.update(calc_engines)
        self.engines.update(tool_engines)

        items = [(s, "calculator") for s in calcs] + [(s, "tool") for s in tools]

        self.tools = []
        self.by_key = {}
        self.by_slug = {}
        for s, suite in items:
            s.setdefault("category", "utility")
            s.setdefault("currency", "INR")
            s.setdefault("engine", s.get("slug", ""))
            s.setdefault("title", s.get("h1") or s.get("slug"))
            s.setdefault("h1", s.get("title"))
            s.setdefault("description", "")
            s.setdefault("keywords", "")
            s.setdefault("inputs", [])
            s.setdefault("content", {})
            s.setdefault("related", [])
            s["suite"] = suite
            s["url"] = "/{}/{}".format(s["category"], s["slug"])
            s["api_url"] = "/api/compute/{}/{}".format(s["category"], s["slug"])
            self._normalize_inputs(s)
            key = (s["category"], s["slug"])
            if key in self.by_key:
                continue
            self.by_key[key] = s
            self.by_slug.setdefault(s["slug"], s)
            self.tools.append(s)

        catdefs = list(CALC_CATEGORIES) + list(TOOLBOX_CATEGORIES)
        self.category_by_key = {}
        self.categories = []
        for c in catdefs:
            entry = dict(c)
            entry["url"] = "/" + c["key"]
            entry["tools"] = []
            self.category_by_key[c["key"]] = entry
            self.categories.append(entry)
        for s in self.tools:
            entry = self.category_by_key.get(s["category"])
            if entry is not None:
                entry["tools"].append(s)

        self._build_search_index()
        self.schemas = self.tools  # backwards-compatible alias
        self._loaded = True

    # ------------------------------------------------------------------ #
    @staticmethod
    def _normalize_inputs(schema):
        for f in schema.get("inputs", []):
            if f.get("type") in ("radio", "select") and f.get("options"):
                norm = []
                for o in f["options"]:
                    if isinstance(o, dict):
                        norm.append({"value": o.get("value"), "label": o.get("label", str(o.get("value")))})
                    else:
                        norm.append({"value": o, "label": str(o).replace("_", " ").title()})
                f["options"] = norm

    def _build_search_index(self):
        index = []
        for s in self.tools:
            cat = self.category_by_key.get(s["category"], {})
            index.append({
                "n": s["title"],
                "u": s["url"],
                "c": cat.get("title", s["category"]),
                "k": s.get("keywords", ""),
                "s": s.get("description", ""),
            })
        self.search_index = index

    # ------------------------------------------------------------------ #
    def get(self, category, slug):
        return self.by_key.get((category, slug))

    def get_by_slug(self, slug):
        return self.by_slug.get(slug)

    def get_category(self, key):
        return self.category_by_key.get(key)

    def search(self, query, limit=12):
        q = (query or "").strip().lower()
        if not q:
            return []
        tokens = [t for t in re.split(r"\s+", q) if t]
        scored = []
        for item in self.search_index:
            name = item["n"].lower()
            name_words = re.findall(r"[a-z0-9]+", name)
            haystack = "{} {} {} {}".format(item["n"], item["k"], item["s"], item["c"]).lower()
            score = 0
            for t in tokens:
                if t in name_words:
                    score += 12
                elif any(w.startswith(t) for w in name_words):
                    score += 8
                elif t in haystack:
                    score += 2
            if score:
                score += max(0, 6 - len(item["n"]) // 20)
                scored.append((score, item))
        scored.sort(key=lambda x: (-x[0], x[1]["n"]))
        return [item for _, item in scored[:limit]]

    def search_index_json(self):
        return json.dumps(self.search_index, ensure_ascii=False, separators=(",", ":"))


registry = Registry()
