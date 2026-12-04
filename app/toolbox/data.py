"""Data tools — CSV, JSON, XML, YAML and SQL formatters, validators and converters."""
import csv
import io
import json
import re
from xml.dom import minidom

from ..engine import format as f


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _input_text(inputs):
    return inputs.get("text") or ""


def _h(text):
    return text if isinstance(text, str) else str(text)


_DELIM_OPTS = [
    (",", "Comma ( , )"),
    (";", "Semicolon ( ; )"),
    ("\\t", "Tab"),
    ("|", "Pipe ( | )"),
    (" ", "Space"),
]

_DELIMS = [",", ";", "\\t", "|", " "]


def _sel(id_, label, options, default):
    return {"id": id_, "label": label, "type": "select", "default": default,
            "options": [{"value": v, "label": l} for v, l in options]}


def _chk(id_, label, default=True):
    return {"id": id_, "label": label, "type": "checkbox", "default": default}


def _txt(id_, label, default=""):
    return {"id": id_, "label": label, "type": "text", "default": default}


def _num(id_, label, default, mn=1, mx=100, step=1):
    return {"id": id_, "label": label, "type": "number", "default": default,
            "min": mn, "max": mx, "step": step}


def _delim(inputs, key="delimiter", default=","):
    v = inputs.get(key)
    if v in (None, ""):
        return default
    if v in ("\\t", "tab", "Tab", "\t"):
        return "\t"
    return v


def _parse(text, delimiter=","):
    if not text or not text.strip():
        return []
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    return [row for row in reader if row]


def _write(rows, delimiter=","):
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


def _schema(slug, title, desc, keywords, default="", extra_inputs=None, highlights=None):
    return {
        "slug": slug, "engine": slug, "category": "data", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": highlights or [],
        "inputs": ([{"id": "text", "label": "Your text", "type": "textarea", "default": default,
                     "rows": 8, "placeholder": "Paste or type here…"}] + (extra_inputs or [])),
        "related": [], "content": {},
    }


def _out(label, text, stats=None):
    vm = {"summary": f.summary(label, "{} chars".format(len(text)), "", "INR", "text"),
          "output": {"label": label, "text": text}}
    if stats:
        vm["stats"] = stats
    return vm


def _guard(fn):
    def wrapper(inputs, schema):
        try:
            return fn(inputs, schema)
        except Exception as exc:  # noqa: BLE001 - tools must never crash the page
            return _out("Error", "Could not process input: {}".format(exc))
    wrapper.__name__ = getattr(fn, "__name__", "tool")
    return wrapper


_SAMPLE = ("name,age,city\n"
           "Alice,30,London\n"
           "Bob,25,New York\n"
           "Carol,41,Paris\n")

_JSON_SAMPLE = ('[\n  {"name": "Alice", "age": 30, "city": "London"},\n'
                '  {"name": "Bob", "age": 25, "city": "New York"}\n]')

_XML_SAMPLE = "<note><to>Ada</to><from>Bob</from><body>Hello</body></note>"
_YAML_SAMPLE = "name: Alice\nage: 30\nroles:\n  - admin\n  - editor"
_SQL_SAMPLE = "select id, name from users where age > 18 order by name"
_CSS_SAMPLE = ".card{color:#fff;background:#111;padding:8px}.card:hover{opacity:.9}"
_HTML_SAMPLE = "<div class=\"card\"><h1>Title</h1><p>Hello <strong>world</strong></p></div>"


# --------------------------------------------------------------------------- #
# CSV: parsing / tabular helpers
# --------------------------------------------------------------------------- #
def _split_table(rows, has_header):
    if not rows:
        return [], []
    if has_header:
        return [str(c) for c in rows[0]], [list(r) for r in rows[1:]]
    width = max(len(r) for r in rows)
    return ["Column {}".format(i + 1) for i in range(width)], [list(r) for r in rows]


def _col_index(columns, spec):
    spec = (spec or "").strip()
    if not spec:
        return None
    if spec.isdigit():
        i = int(spec)
        return i if 0 <= i < len(columns) else None
    low = [str(c).strip().lower() for c in columns]
    if spec.lower() in low:
        return low.index(spec.lower())
    return None


def _dedupe_cols(cols):
    out, seen = [], {}
    for c in cols:
        c = str(c)
        if c in seen:
            seen[c] += 1
            out.append("{}_{}".format(c, seen[c]))
        else:
            seen[c] = 0
            out.append(c)
    return out


def _col_type(vals):
    vals = [v for v in vals if str(v).strip() != ""]
    if not vals:
        return "empty"

    def allmatch(pattern):
        return all(re.fullmatch(pattern, v) for v in vals)

    if allmatch(r"[-+]?\d+"):
        return "integer"
    if allmatch(r"[-+]?(\d+\.\d*|\.\d+|\d+)"):
        return "number"
    if all(v.lower() in ("true", "false", "yes", "no") for v in vals):
        return "boolean"
    if all(re.fullmatch(r"\d{4}-\d{2}-\d{2}([ T].*)?", v) for v in vals):
        return "date"
    return "text"


def _cell(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return v


def _json_rows(data):
    if isinstance(data, list):
        if not data:
            return []
        if all(isinstance(x, dict) for x in data):
            keys = []
            for x in data:
                for k in x.keys():
                    if k not in keys:
                        keys.append(k)
            return [keys] + [[_cell(x.get(k)) for k in keys] for x in data]
        return [[_cell(v) for v in row] if isinstance(row, (list, tuple)) else [_cell(row)]
                for row in data]
    if isinstance(data, dict):
        return [["key", "value"]] + [[k, _cell(v)] for k, v in data.items()]
    return [["value"], [_cell(data)]]


def _sql_type(vals):
    return {"integer": "INTEGER", "number": "REAL", "boolean": "BOOLEAN"}.get(_col_type(vals), "TEXT")


def _sql_quote(v):
    if v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"


# --------------------------------------------------------------------------- #
# CSV tools
# --------------------------------------------------------------------------- #
def csv_formatter(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    return _out("Formatted CSV", _write(rows, _delim(inputs)))


def csv_validator(inputs, schema):
    text = _input_text(inputs)
    if not text.strip():
        return _out("Validation", "No data to validate.")
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=_delim(inputs)))
    except csv.Error as exc:
        return _out("Invalid CSV", "Parse error: {}".format(exc))
    rows = [r for r in rows if r]
    if not rows:
        return _out("Validation", "No data rows found.")
    width = len(rows[0])
    problems = []
    for i, r in enumerate(rows, start=1):
        if len(r) != width:
            problems.append("Line {}: {} column(s), expected {}".format(i, len(r), width))
    lines = ["CSV is valid." if not problems else "CSV has {} issue(s):".format(len(problems)),
             "Rows: {}".format(len(rows)),
             "Columns: {}".format(width)]
    lines += problems
    return _out("Validation report", "\n".join(lines))


def csv_analyzer(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    if not rows:
        return {"summary": f.summary("Rows", "0", "", "INR", "text"),
                "output": {"label": "Analysis", "text": "No data."}}
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    ncol = len(cols)
    coldata = [[] for _ in cols]
    for r in data:
        for i in range(ncol):
            coldata[i].append(str(r[i]) if i < len(r) else "")
    nulls = [sum(1 for v in cd if v.strip() == "") for cd in coldata]
    types = [_col_type(cd) for cd in coldata]
    uniq = [len(set(cd)) for cd in coldata]
    colrows = []
    for i, c in enumerate(cols):
        mn = mx = ""
        if types[i] in ("integer", "number"):
            nums = []
            for v in coldata[i]:
                try:
                    nums.append(float(v))
                except ValueError:
                    pass
            if nums:
                mn, mx = min(nums), max(nums)
        colrows.append([c, types[i], str(nulls[i]), str(uniq[i]), str(mn), str(mx)])
    preview = [[_cell(v) for v in r] for r in data[:10]]
    return {
        "summary": f.summary("Rows", f.int_(len(data)), "{} columns".format(ncol), "INR", "text"),
        "cards": [f.card("Rows", len(data), "", "INR", "int"),
                  f.card("Columns", ncol, "", "INR", "int"),
                  f.card("Missing cells", sum(nulls), "", "INR", "int")],
        "tables": {"preview": f.table(cols, preview, "Preview"),
                   "columns": f.table(["Column", "Type", "Nulls", "Unique", "Min", "Max"],
                                      colrows, "Columns")},
    }


def csv_cleaner(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    trim = bool(inputs.get("trim", True))
    drop_empty = bool(inputs.get("drop_empty", True))
    dedupe = bool(inputs.get("dedupe", False))
    cleaned, seen = [], set()
    for r in data:
        row = [(str(c).strip() if trim else str(c)) for c in r]
        if drop_empty and all(c.strip() == "" for c in row):
            continue
        if dedupe:
            key = tuple(row)
            if key in seen:
                continue
            seen.add(key)
        cleaned.append(row)
    out = _write([cols] + cleaned)
    return {"summary": f.summary("Rows", f.int_(len(cleaned)), "of {} input".format(len(data)),
                                 "INR", "text"),
            "output": {"label": "Cleaned CSV", "text": out}}


def csv_to_json(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    if not rows:
        return _out("JSON", "[]")
    if bool(inputs.get("header", True)):
        keys = _dedupe_cols([str(c) for c in rows[0]])
        data = [dict(zip(keys, [_cell(v) for v in r] + [""] * (len(keys) - len(r)))) for r in rows[1:]]
    else:
        data = [[_cell(v) for v in r] for r in rows]
    pretty = bool(inputs.get("pretty", True))
    return _out("JSON", json.dumps(data, indent=2 if pretty else None, ensure_ascii=False))


def json_to_csv(inputs, schema):
    try:
        data = json.loads(_input_text(inputs) or "null")
    except Exception as exc:  # noqa: BLE001
        return _out("Error", "Invalid JSON: {}".format(exc))
    return _out("CSV", _write(_json_rows(data), _delim(inputs)))


def csv_to_tsv(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    return _out("TSV", _write(rows, "\t"))


def tsv_to_csv(inputs, schema):
    rows = _parse(_input_text(inputs), "\t")
    return _out("CSV", _write(rows, ","))


def csv_sort_filter(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    out = [list(r) for r in data]
    fi = _col_index(cols, inputs.get("filter_column"))
    fv = inputs.get("filter_value") or ""
    if fi is not None and fv != "":
        mode = inputs.get("filter_mode", "contains")

        def match(r):
            v = str(r[fi]) if fi < len(r) else ""
            if mode == "equals":
                return v == fv
            if mode == "startswith":
                return v.startswith(fv)
            if mode == "endswith":
                return v.endswith(fv)
            return fv.lower() in v.lower()
        out = [r for r in out if match(r)]
    si = _col_index(cols, inputs.get("sort_column"))
    if si is not None:
        def key(r):
            v = str(r[si]) if si < len(r) else ""
            try:
                return (0, float(v))
            except ValueError:
                return (1, v.lower())
        out.sort(key=key, reverse=(inputs.get("sort_order", "asc") == "desc"))
    return {"summary": f.summary("Rows", f.int_(len(out)), "", "INR", "text"),
            "output": {"label": "CSV", "text": _write([cols] + out)}}


def csv_split_column(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    sep = inputs.get("separator") or ","
    ci = _col_index(cols, inputs.get("column"))
    if ci is None:
        ci = 0
    into = [x.strip() for x in (inputs.get("into") or "").split(",") if x.strip()]
    parts = [(str(r[ci]).split(sep) if ci < len(r) else [""]) for r in data]
    width = max([len(p) for p in parts] + [1])
    base = cols[ci] if ci < len(cols) else "col"
    names = into[:width] + ["{}_{}".format(base, i + 1) for i in range(len(into), width)]
    newcols = cols[:ci] + names + cols[ci + 1:]
    out = []
    for r, p in zip(data, parts):
        p = p + [""] * (width - len(p))
        out.append(list(r)[:ci] + p + list(r)[ci + 1:])
    return {"summary": f.summary("Columns", f.int_(len(newcols)), "", "INR", "text"),
            "output": {"label": "CSV", "text": _write([newcols] + out)}}


def csv_merge_columns(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    spec = [x.strip() for x in (inputs.get("columns") or "").split(",") if x.strip()]
    sep = inputs.get("separator") or " "
    name = (inputs.get("new_name") or "merged").strip() or "merged"
    idxs = [i for i in (_col_index(cols, x) for x in spec) if i is not None]
    if not idxs:
        idxs = [0]
    keep = bool(inputs.get("keep", True))
    out = []
    for r in data:
        merged = sep.join(str(r[i]) if i < len(r) else "" for i in idxs)
        out.append(list(r) + [merged] if keep else [merged])
    newcols = cols + [name] if keep else [name]
    return {"summary": f.summary("Rows", f.int_(len(out)), "", "INR", "text"),
            "output": {"label": "CSV", "text": _write([newcols] + out)}}


def csv_missing(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    fill = inputs.get("fill") or ""
    ncol = len(cols)
    counts = [0] * ncol
    filled = []
    for r in data:
        row = list(r) + [""] * (ncol - len(r))
        for i in range(ncol):
            if str(row[i]).strip() == "":
                counts[i] += 1
                row[i] = fill
        filled.append(row)
    trows = [[cols[i], str(counts[i])] for i in range(ncol)]
    return {"summary": f.summary("Missing cells", f.int_(sum(counts)), "", "INR", "text"),
            "output": {"label": "Filled CSV", "text": _write([cols] + filled)},
            "tables": {"missing": f.table(["Column", "Missing"], trows, "Missing values")}}


def csv_duplicates(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    spec = [x.strip() for x in (inputs.get("columns") or "").split(",") if x.strip()]
    idxs = [i for i in (_col_index(cols, x) for x in spec) if i is not None] or None
    seen, unique, dups = set(), [], []
    for r in data:
        key = tuple(str(r[i]) if i < len(r) else "" for i in (idxs or range(len(r))))
        if key in seen:
            dups.append(r)
        else:
            seen.add(key)
            unique.append(r)
    action = inputs.get("action", "remove")
    out_rows = unique if action == "remove" else data
    return {"summary": f.summary("Duplicates", f.int_(len(dups)), "", "INR", "text"),
            "output": {"label": "CSV", "text": _write([cols] + out_rows)},
            "stats": [f.stat("Unique rows", str(len(unique))),
                      f.stat("Duplicate rows", str(len(dups)))]}


def csv_delimiter_converter(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs, "from_delimiter"))
    return _out("Converted CSV", _write(rows, _delim(inputs, "to_delimiter", ";")))


# --------------------------------------------------------------------------- #
# SQL tools
# --------------------------------------------------------------------------- #
def csv_to_sql(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    table = (inputs.get("table") or "my_table").strip() or "my_table"
    if not rows:
        return _out("SQL", "-- No data")
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    cols = _dedupe_cols(cols)
    lines = ["CREATE TABLE {} (".format(table)]
    defs = []
    for i, c in enumerate(cols):
        values = [str(r[i]) if i < len(r) else "" for r in data]
        defs.append('  "{}" {}'.format(c, _sql_type(values)))
    lines.append(",\n".join(defs))
    lines.append(");")
    lines.append("")
    collist = ", ".join('"{}"'.format(c) for c in cols)
    for r in data:
        vals = [_sql_quote(r[i] if i < len(r) else "") for i in range(len(cols))]
        lines.append("INSERT INTO {} ({}) VALUES ({});".format(table, collist, ", ".join(vals)))
    return _out("SQL", "\n".join(lines))


def json_to_sql(inputs, schema):
    try:
        data = json.loads(_input_text(inputs) or "null")
    except Exception as exc:  # noqa: BLE001
        return _out("Error", "Invalid JSON: {}".format(exc))
    table = (inputs.get("table") or "my_table").strip() or "my_table"
    rows = _json_rows(data)
    if not rows:
        return _out("SQL", "-- No data")
    cols = _dedupe_cols([str(c) for c in rows[0]])
    body = rows[1:]
    collist = ", ".join('"{}"'.format(c) for c in cols)
    lines = []
    for r in body:
        vals = [_sql_quote(r[i] if i < len(r) else None) for i in range(len(cols))]
        lines.append("INSERT INTO {} ({}) VALUES ({});".format(table, collist, ", ".join(vals)))
    return _out("SQL", "\n".join(lines) if lines else "-- No rows")


def json_to_typescript(inputs, schema):
    try:
        data = json.loads(_input_text(inputs) or "null")
    except Exception as exc:  # noqa: BLE001
        return _out("Error", "Invalid JSON: {}".format(exc))
    name = (inputs.get("name") or "Root").strip() or "Root"
    sample = data[0] if isinstance(data, list) and data else data
    if not isinstance(sample, dict):
        return _out("TypeScript", "export type {} = {};".format(name, _ts_type(sample)))
    lines = ["export interface {} {{".format(name)]
    for k, v in sample.items():
        lines.append("  {}: {};".format(_ts_key(k), _ts_type(v)))
    lines.append("}")
    return _out("TypeScript", "\n".join(lines))


def _ts_key(k):
    return k if re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", str(k)) else json.dumps(str(k))


def _ts_type(v):
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if v is None:
        return "any"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return _ts_type(v[0]) + "[]" if v else "any[]"
    if isinstance(v, dict):
        return "{" + "; ".join("{}: {}".format(_ts_key(k), _ts_type(val)) for k, val in v.items()) + "}"
    return "any"


def sql_formatter(inputs, schema):
    s = re.sub(r"\s+", " ", _input_text(inputs)).strip()
    if not s:
        return _out("SQL", "")
    majors = ["SELECT", "FROM", "WHERE", "GROUP BY", "ORDER BY", "HAVING", "LIMIT", "OFFSET",
              "UNION ALL", "UNION", "INSERT INTO", "VALUES", "UPDATE", "SET", "DELETE FROM",
              "CREATE TABLE", "DROP TABLE", "ALTER TABLE", "LEFT JOIN", "RIGHT JOIN",
              "INNER JOIN", "OUTER JOIN", "JOIN"]
    keywords = majors + ["ON", "AND", "OR", "AS", "IN", "NOT", "NULL", "IS"]
    for kw in sorted(keywords, key=len, reverse=True):
        s = re.sub(r"(?i)\b" + re.escape(kw) + r"\b", kw, s)
    for kw in majors:
        s = re.sub(r"\s+" + re.escape(kw) + r"\b", "\n" + kw, s)
    return _out("Formatted SQL", s.strip())


def sql_minifier(inputs, schema):
    s = _input_text(inputs)
    s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S)
    s = re.sub(r"--[^\n]*", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s*([(),;])\s*", r"\1", s)
    return _out("Minified SQL", s)


def sql_in_clause(inputs, schema):
    vals = [v.strip() for v in re.split(r"[\n,]+", _input_text(inputs)) if v.strip()]
    col = (inputs.get("column") or "id").strip() or "id"
    quote = bool(inputs.get("quote", True))

    def q(v):
        if quote or not re.fullmatch(r"[-+]?\d+(\.\d+)?", v):
            return "'" + v.replace("'", "''") + "'"
        return v

    out = "{} IN ({})".format(col, ", ".join(q(v) for v in vals))
    return _out("SQL IN clause", out)


def sql_insert_generator(inputs, schema):
    rows = _parse(_input_text(inputs), _delim(inputs))
    table = (inputs.get("table") or "my_table").strip() or "my_table"
    if not rows:
        return _out("SQL", "-- No data")
    cols, data = _split_table(rows, bool(inputs.get("header", True)))
    cols = _dedupe_cols(cols)
    collist = ", ".join('"{}"'.format(c) for c in cols)
    lines = []
    for r in data:
        vals = [_sql_quote(r[i] if i < len(r) else "") for i in range(len(cols))]
        lines.append("INSERT INTO {} ({}) VALUES ({});".format(table, collist, ", ".join(vals)))
    return _out("INSERT statements", "\n".join(lines))


# --------------------------------------------------------------------------- #
# mock data
# --------------------------------------------------------------------------- #
_NAMES = ["Alice Johnson", "Bob Smith", "Carol White", "David Brown", "Eve Davis",
          "Frank Miller", "Grace Lee", "Heidi Clark"]
_CITIES = ["London", "New York", "Paris", "Tokyo", "Berlin", "Sydney", "Toronto", "Mumbai"]
_COUNTRIES = ["United Kingdom", "United States", "France", "Japan", "Germany",
              "Australia", "Canada", "India"]


def _parse_schema(text):
    text = (text or "").strip()
    if not text:
        return [("name", "name"), ("email", "email"), ("age", "integer"),
                ("city", "city"), ("active", "boolean")]
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return [(str(k), str(v)) for k, v in obj.items()]
        if isinstance(obj, list):
            out = []
            for item in obj:
                if isinstance(item, dict) and "name" in item:
                    out.append((str(item["name"]), str(item.get("type", "string"))))
                elif isinstance(item, str):
                    out.append((item, "string"))
            if out:
                return out
    except (ValueError, TypeError):
        pass
    out = []
    for line in re.split(r"[\n,]+", text):
        line = line.strip()
        if not line:
            continue
        n, _, t = line.partition(":")
        n, t = n.strip(), (t.strip().lower() or "string")
        if n:
            out.append((n, t))
    return out or [("name", "string")]


def _sample(name, typ, i):
    typ = (typ or "string").lower()
    low = name.lower()
    if typ in ("int", "integer", "id"):
        return i + 1
    if typ in ("float", "decimal", "price", "amount", "number"):
        return round((i + 1) * 10.5, 2)
    if typ in ("bool", "boolean"):
        return i % 2 == 0
    if typ == "date":
        return "2024-01-{:02d}".format((i % 28) + 1)
    if typ == "email" or "email" in low:
        return "user{}@example.com".format(i + 1)
    if typ == "name" or low in ("name", "fullname", "full_name"):
        return _NAMES[i % len(_NAMES)]
    if typ == "uuid":
        return "00000000-0000-4000-8000-{:012d}".format(i + 1)
    if typ == "phone" or "phone" in low:
        return "+1-555-{:04d}".format(i + 1)
    if typ == "city":
        return _CITIES[i % len(_CITIES)]
    if typ == "country":
        return _COUNTRIES[i % len(_COUNTRIES)]
    if typ == "url":
        return "https://example.com/{}".format(i + 1)
    if typ in ("text", "description"):
        return "Sample text {}".format(i + 1)
    return "{}{}".format(name, i + 1)


def _mock_rows(inputs):
    fields = _parse_schema(_input_text(inputs))
    rows = max(1, int(f.numval(inputs.get("rows"), 5)))
    return fields, rows


def mock_json(inputs, schema):
    fields, rows = _mock_rows(inputs)
    data = [{n: _sample(n, t, i) for n, t in fields} for i in range(rows)]
    return _out("Mock JSON", json.dumps(data, indent=2, ensure_ascii=False))


def mock_csv(inputs, schema):
    fields, rows = _mock_rows(inputs)
    header = [n for n, _ in fields]
    data = [[_sample(n, t, i) for n, t in fields] for i in range(rows)]
    return _out("Mock CSV", _write([header] + data))


def mock_data_generator(inputs, schema):
    fields, rows = _mock_rows(inputs)
    data = [{n: _sample(n, t, i) for n, t in fields} for i in range(rows)]
    if inputs.get("format", "json") == "csv":
        header = [n for n, _ in fields]
        return _out("Mock CSV", _write([header] + [[d[n] for n, _ in fields] for d in data]))
    return _out("Mock JSON", json.dumps(data, indent=2, ensure_ascii=False))


# --------------------------------------------------------------------------- #
# XML
# --------------------------------------------------------------------------- #
def xml_formatter(inputs, schema):
    text = _input_text(inputs).strip()
    if not text:
        return _out("Formatted XML", "")
    try:
        dom = minidom.parseString(text)
    except Exception as exc:  # noqa: BLE001
        return _out("Invalid XML", "Not well-formed: {}".format(exc))
    out = dom.toprettyxml(indent="  ")
    out = "\n".join(line for line in out.split("\n") if line.strip())
    return _out("Formatted XML", out)


def xml_validator(inputs, schema):
    text = _input_text(inputs).strip()
    if not text:
        return _out("Validation", "No XML to validate.")
    try:
        minidom.parseString(text)
    except Exception as exc:  # noqa: BLE001
        return _out("Invalid XML", "Not well-formed: {}".format(exc))
    return _out("Validation", "XML is well-formed.")


# --------------------------------------------------------------------------- #
# YAML (minimal parser + emitter, no external libraries)
# --------------------------------------------------------------------------- #
def _yaml_scalar(s):
    s = s.strip()
    if s == "" or s in ("null", "~", "Null", "NULL"):
        return None
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    if re.fullmatch(r"[-+]?\d+", s):
        return int(s)
    if re.fullmatch(r"[-+]?(\d+\.\d*|\.\d+)", s):
        return float(s)
    return s


def _yaml_parse(text):
    rows = []
    for raw in (text or "").split("\n"):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        rows.append([indent, raw.strip()])

    def parse(idx, indent):
        if idx >= len(rows):
            return None, idx
        if rows[idx][1].startswith("-"):
            arr = []
            while idx < len(rows) and rows[idx][0] == indent and rows[idx][1].startswith("-"):
                content = rows[idx][1][1:].strip()
                if content == "":
                    nxt = idx + 1
                    if nxt < len(rows) and rows[nxt][0] > indent:
                        val, idx = parse(nxt, rows[nxt][0])
                    else:
                        val, idx = None, nxt
                    arr.append(val)
                elif ":" in content and content[0] not in "\"'":
                    d = {}
                    key, _, rest = content.partition(":")
                    key, rest = key.strip(), rest.strip()
                    if rest:
                        d[key] = _yaml_scalar(rest)
                        idx += 1
                    else:
                        nxt = idx + 1
                        if nxt < len(rows) and rows[nxt][0] > indent:
                            val, idx = parse(nxt, rows[nxt][0])
                        else:
                            val, idx = None, nxt
                        d[key] = val
                    while (idx < len(rows) and rows[idx][0] > indent and ":" in rows[idx][1]
                           and not rows[idx][1].startswith("-")):
                        k2, _, r2 = rows[idx][1].partition(":")
                        k2, r2 = k2.strip(), r2.strip()
                        if r2:
                            d[k2] = _yaml_scalar(r2)
                            idx += 1
                        else:
                            nxt = idx + 1
                            if nxt < len(rows) and rows[nxt][0] > indent:
                                v2, idx = parse(nxt, rows[nxt][0])
                            else:
                                v2, idx = None, nxt
                            d[k2] = v2
                    arr.append(d)
                else:
                    arr.append(_yaml_scalar(content))
                    idx += 1
            return arr, idx

        d = {}
        while idx < len(rows) and rows[idx][0] == indent and not rows[idx][1].startswith("-"):
            line = rows[idx][1]
            if ":" not in line:
                idx += 1
                continue
            key, _, rest = line.partition(":")
            key, rest = key.strip(), rest.strip()
            if rest:
                d[key] = _yaml_scalar(rest)
                idx += 1
            else:
                nxt = idx + 1
                if nxt < len(rows) and rows[nxt][0] > indent:
                    val, idx = parse(nxt, rows[nxt][0])
                else:
                    val, idx = None, nxt
                d[key] = val
        return d, idx

    if not rows:
        return {}
    val, _ = parse(0, rows[0][0])
    return val


def _yaml_scalar_dump(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    if s == "" or re.search(r"[:#\[\]{},&*!|>'\"%@`]", s) or s != s.strip():
        return json.dumps(s)
    return s


def _yaml_dump(obj, indent=0):
    pad = "  " * indent
    if isinstance(obj, dict):
        if not obj:
            return pad + "{}"
        lines = []
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                lines.append("{}{}:".format(pad, k))
                lines.append(_yaml_dump(v, indent + 1))
            else:
                lines.append("{}{}: {}".format(pad, k, _yaml_scalar_dump(v)))
        return "\n".join(lines)
    if isinstance(obj, list):
        if not obj:
            return pad + "[]"
        lines = []
        for v in obj:
            if isinstance(v, (dict, list)) and v:
                sub = _yaml_dump(v, indent + 1).split("\n")
                lines.append("{}- {}".format(pad, sub[0].strip()))
                lines.extend(sub[1:])
            else:
                lines.append("{}- {}".format(pad, _yaml_scalar_dump(v)))
        return "\n".join(lines)
    return pad + _yaml_scalar_dump(obj)


def yaml_formatter(inputs, schema):
    try:
        data = _yaml_parse(_input_text(inputs))
    except Exception as exc:  # noqa: BLE001
        return _out("Invalid YAML", "Could not parse: {}".format(exc))
    return _out("Formatted YAML", _yaml_dump(data))


def yaml_json(inputs, schema):
    text = _input_text(inputs)
    mode = inputs.get("mode", "yaml2json")
    if mode == "json2yaml":
        try:
            data = json.loads(text or "null")
        except Exception as exc:  # noqa: BLE001
            return _out("Error", "Invalid JSON: {}".format(exc))
        return _out("YAML", _yaml_dump(data))
    try:
        data = _yaml_parse(text)
    except Exception as exc:  # noqa: BLE001
        return _out("Invalid YAML", "Could not parse: {}".format(exc))
    return _out("JSON", json.dumps(data, indent=2, ensure_ascii=False))


# --------------------------------------------------------------------------- #
# CSS / HTML
# --------------------------------------------------------------------------- #
def css_formatter(inputs, schema):
    text = re.sub(r"\s+", " ", _input_text(inputs)).strip()
    if not text:
        return _out("Formatted CSS", "")
    text = re.sub(r"\s*\{\s*", " {\n", text)
    text = re.sub(r";\s*", ";\n", text)
    text = re.sub(r"\s*\}", "\n}\n", text)
    lines, depth = [], 0
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line == "}":
            depth = max(0, depth - 1)
        lines.append("  " * depth + line)
        if line.endswith("{"):
            depth += 1
    return _out("Formatted CSS", "\n".join(lines))


_HTML_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
              "meta", "param", "source", "track", "wbr"}


def html_formatter(inputs, schema):
    text = _input_text(inputs).strip()
    if not text:
        return _out("Formatted HTML", "")
    tokens = re.findall(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\/?[^>]+>|[^<]+", text, re.S)
    out, depth = [], 0
    for tok in tokens:
        tok = tok.strip()
        if not tok:
            continue
        if tok.startswith("</"):
            depth = max(0, depth - 1)
            out.append("  " * depth + tok)
        elif tok.startswith("<!") or tok.startswith("<?") or tok.endswith("/>"):
            out.append("  " * depth + tok)
        elif tok.startswith("<"):
            out.append("  " * depth + tok)
            m = re.match(r"<\s*([a-zA-Z0-9]+)", tok)
            if m and m.group(1).lower() not in _HTML_VOID:
                depth += 1
        else:
            out.append("  " * depth + tok)
    return _out("Formatted HTML", "\n".join(out))


# --------------------------------------------------------------------------- #
# schemas
# --------------------------------------------------------------------------- #
_D = _sel("delimiter", "Delimiter", _DELIM_OPTS, ",")
_H = _chk("header", "First row is a header", True)

TOOLS = [
    _schema("csv-formatter", "CSV Formatter", "Normalise CSV quoting, spacing and line endings.",
            "csv formatter, tidy csv", _SAMPLE, [_D, _H]),
    _schema("csv-validator", "CSV Validator", "Check a CSV file for inconsistent columns and parse errors.",
            "csv validator, check csv", _SAMPLE, [_D]),
    _schema("csv-analyzer", "CSV Analyzer", "Column types, null counts and basic statistics for a CSV.",
            "csv analyzer, csv stats", _SAMPLE, [_D, _H]),
    _schema("csv-cleaner", "CSV Cleaner", "Trim whitespace, drop blank lines and de-duplicate rows.",
            "csv cleaner, tidy csv", _SAMPLE,
            [_D, _H, _chk("trim", "Trim whitespace", True),
             _chk("drop_empty", "Drop empty rows", True),
             _chk("dedupe", "Remove duplicate rows", False)]),
    _schema("csv-to-json", "CSV to JSON", "Convert CSV rows into a JSON array.",
            "csv to json, csv converter", _SAMPLE,
            [_D, _H, _chk("pretty", "Pretty print", True)]),
    _schema("json-to-csv", "JSON to CSV", "Convert a JSON array of objects into CSV.",
            "json to csv, json converter", _JSON_SAMPLE, [_D]),
    _schema("csv-to-tsv", "CSV to TSV", "Convert comma-separated data to tab-separated data.",
            "csv to tsv", _SAMPLE, [_D]),
    _schema("tsv-to-csv", "TSV to CSV", "Convert tab-separated data to comma-separated data.",
            "tsv to csv", "name\tage\tcity\nAlice\t30\tLondon\nBob\t25\tNew York"),
    _schema("csv-sort-filter", "CSV Sort & Filter", "Sort and filter CSV rows by column.",
            "csv sort, csv filter", _SAMPLE,
            [_D, _H, _txt("sort_column", "Sort by column", "age"),
             _sel("sort_order", "Sort order", [("asc", "Ascending"), ("desc", "Descending")], "asc"),
             _txt("filter_column", "Filter column", "city"),
             _txt("filter_value", "Filter value", ""),
             _sel("filter_mode", "Filter mode",
                  [("contains", "Contains"), ("equals", "Equals"),
                   ("startswith", "Starts with"), ("endswith", "Ends with")], "contains")]),
    _schema("csv-split-column", "CSV Split Column", "Split one column into several by a separator.",
            "csv split column", "name,tags\nAlice,admin,editor\nBob,viewer",
            [_D, _H, _txt("column", "Column to split", "tags"),
             _txt("separator", "Separator", ","), _txt("into", "New column names", "tag1,tag2")]),
    _schema("csv-merge-columns", "CSV Merge Columns", "Join several columns into one.",
            "csv merge columns", _SAMPLE,
            [_D, _H, _txt("columns", "Columns to merge", "name,city"),
             _txt("separator", "Separator", " "), _txt("new_name", "New column name", "label"),
             _chk("keep", "Keep original columns", True)]),
    _schema("csv-missing", "CSV Missing Values", "Find empty cells and optionally fill them.",
            "csv missing values, fill blanks", _SAMPLE, [_D, _H, _txt("fill", "Fill empty cells with", "")]),
    _schema("csv-duplicates", "CSV Duplicates", "Find or remove duplicate rows.",
            "csv duplicates, dedupe csv", "id,name\n1,Alice\n2,Bob\n1,Alice",
            [_D, _H, _txt("columns", "Compare columns (blank = all)", ""),
             _sel("action", "Action", [("remove", "Remove duplicates"), ("report", "Keep all")], "remove")]),
    _schema("csv-delimiter-converter", "CSV Delimiter Converter", "Convert CSV between delimiters.",
            "csv delimiter converter", _SAMPLE,
            [_sel("from_delimiter", "From delimiter", _DELIM_OPTS, ","),
             _sel("to_delimiter", "To delimiter", _DELIM_OPTS, ";")]),
    _schema("csv-to-sql", "CSV to SQL", "Generate CREATE TABLE and INSERT statements from CSV.",
            "csv to sql, insert generator", _SAMPLE,
            [_D, _H, _txt("table", "Table name", "my_table")]),
    _schema("json-to-sql", "JSON to SQL", "Generate INSERT statements from a JSON array.",
            "json to sql", _JSON_SAMPLE, [_txt("table", "Table name", "my_table")]),
    _schema("json-to-typescript", "JSON to TypeScript", "Generate TypeScript interfaces from JSON.",
            "json to typescript, interface generator", _JSON_SAMPLE,
            [_txt("name", "Interface name", "Root")]),
    _schema("mock-json", "Mock JSON Generator", "Generate sample JSON from a schema of name:type pairs.",
            "mock json, sample json", "name:name,email:email,age:integer,city:city",
            [_num("rows", "Rows", 3, 1, 100)]),
    _schema("mock-csv", "Mock CSV Generator", "Generate sample CSV rows from a schema of name:type pairs.",
            "mock csv, sample csv", "name:name,email:email,age:integer,city:city",
            [_num("rows", "Rows", 5, 1, 100)]),
    _schema("mock-data-generator", "Mock Data Generator", "Generate sample data as JSON or CSV from a schema.",
            "mock data generator, sample data", "id:integer,name:name,email:email,price:float",
            [_num("rows", "Rows", 5, 1, 100),
             _sel("format", "Format", [("json", "JSON"), ("csv", "CSV")], "json")]),
    _schema("xml-formatter", "XML Formatter", "Pretty-print and indent XML.",
            "xml formatter, pretty xml", _XML_SAMPLE),
    _schema("xml-validator", "XML Validator", "Check that XML is well-formed.",
            "xml validator", _XML_SAMPLE),
    _schema("yaml-formatter", "YAML Formatter", "Normalise indentation and structure of simple YAML.",
            "yaml formatter", _YAML_SAMPLE),
    _schema("yaml-json", "YAML to JSON", "Convert between YAML and JSON.",
            "yaml to json, json to yaml", _YAML_SAMPLE,
            [_sel("mode", "Direction", [("yaml2json", "YAML to JSON"), ("json2yaml", "JSON to YAML")],
                  "yaml2json")]),
    _schema("sql-formatter", "SQL Formatter", "Format SQL with upper-case keywords and line breaks.",
            "sql formatter, pretty sql", _SQL_SAMPLE),
    _schema("sql-minifier", "SQL Minifier", "Collapse SQL onto one line.",
            "sql minifier, compress sql", _SQL_SAMPLE),
    _schema("sql-in-clause", "SQL IN Clause Builder", "Build an IN (...) list from values.",
            "sql in clause", "1\n2\n3",
            [_txt("column", "Column name", "id"), _chk("quote", "Quote values", True)]),
    _schema("sql-insert-generator", "SQL INSERT Generator", "Build INSERT statements from CSV rows.",
            "sql insert generator", _SAMPLE,
            [_D, _H, _txt("table", "Table name", "my_table")]),
    _schema("css-formatter", "CSS Formatter", "Indent and format CSS rules.",
            "css formatter, pretty css", _CSS_SAMPLE),
    _schema("html-formatter", "HTML Formatter", "Indent and format HTML markup.",
            "html formatter, pretty html", _HTML_SAMPLE),
]


TOOL_ENGINES = {
    "csv-formatter": _guard(csv_formatter),
    "csv-validator": _guard(csv_validator),
    "csv-analyzer": _guard(csv_analyzer),
    "csv-cleaner": _guard(csv_cleaner),
    "csv-to-json": _guard(csv_to_json),
    "json-to-csv": _guard(json_to_csv),
    "csv-to-tsv": _guard(csv_to_tsv),
    "tsv-to-csv": _guard(tsv_to_csv),
    "csv-sort-filter": _guard(csv_sort_filter),
    "csv-split-column": _guard(csv_split_column),
    "csv-merge-columns": _guard(csv_merge_columns),
    "csv-missing": _guard(csv_missing),
    "csv-duplicates": _guard(csv_duplicates),
    "csv-delimiter-converter": _guard(csv_delimiter_converter),
    "csv-to-sql": _guard(csv_to_sql),
    "json-to-sql": _guard(json_to_sql),
    "json-to-typescript": _guard(json_to_typescript),
    "mock-json": _guard(mock_json),
    "mock-csv": _guard(mock_csv),
    "mock-data-generator": _guard(mock_data_generator),
    "xml-formatter": _guard(xml_formatter),
    "xml-validator": _guard(xml_validator),
    "yaml-formatter": _guard(yaml_formatter),
    "yaml-json": _guard(yaml_json),
    "sql-formatter": _guard(sql_formatter),
    "sql-minifier": _guard(sql_minifier),
    "sql-in-clause": _guard(sql_in_clause),
    "sql-insert-generator": _guard(sql_insert_generator),
    "css-formatter": _guard(css_formatter),
    "html-formatter": _guard(html_formatter),
}
