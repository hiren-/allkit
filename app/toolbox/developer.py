"""Developer tools — JSON, encoders, regex, diffs, IDs and everyday dev utilities.

The module follows the same schema + view-model contract as ``app.toolbox.text``:
``TOOLS`` is a list of schemas and ``TOOL_ENGINES`` maps each slug to its engine.
"""
import base64
import difflib
import html
import json
import re
import secrets
import shlex
import urllib.parse
import uuid

from ..engine import format as f

# --------------------------------------------------------------------------- #
# schema / view-model helpers
# --------------------------------------------------------------------------- #


def _ta(fid, label, default="", rows=8, placeholder="Paste or type here…"):
    return {"id": fid, "label": label, "type": "textarea", "default": default,
            "rows": rows, "placeholder": placeholder}


def _text(fid, label, default="", placeholder=""):
    return {"id": fid, "label": label, "type": "text", "default": default,
            "placeholder": placeholder}


def _num(fid, label, default=0, minv=None, maxv=None, step=1):
    d = {"id": fid, "label": label, "type": "number", "default": default, "step": step}
    if minv is not None:
        d["min"] = minv
    if maxv is not None:
        d["max"] = maxv
    return d


def _sel(fid, label, options, default=None):
    if default is None and options:
        first = options[0]
        default = first["value"] if isinstance(first, dict) else first
    return {"id": fid, "label": label, "type": "select", "options": options, "default": default}


def _radio(fid, label, options, default=None):
    d = _sel(fid, label, options, default)
    d["type"] = "radio"
    return d


def _check(fid, label, default=False):
    return {"id": fid, "label": label, "type": "checkbox", "default": default}


def _content(title, description, how_it_works=None, how_to=None, faq=None, formula=None):
    content = {
        "how_it_works": how_it_works or [
            description,
            "The input is processed on the server and a copy-ready result is returned.",
            "Nothing is stored — every request is handled on its own.",
        ],
        "how_to": how_to or [
            "Type or paste your input into the field above.",
            "Change any options if the tool shows them.",
            "Read the result and copy it with the copy button.",
        ],
        "faq": faq or [
            {"q": "Is my data stored?", "a": "No. Your input is used only to compute this result and is never saved."},
            {"q": "Does {} work offline?".format(title), "a": "The result is computed in this app; no third-party service is called."},
        ],
    }
    if formula:
        content["formula"] = formula
    return content


def _schema(slug, title, description, keywords, inputs, highlights=None,
            related=None, formula=None, how_it_works=None, how_to=None, faq=None):
    return {
        "slug": slug, "engine": slug, "category": "developer",
        "title": title, "h1": title, "description": description,
        "keywords": keywords, "highlights": highlights or [],
        "inputs": inputs, "related": related or [],
        "content": _content(title, description, how_it_works, how_to, faq, formula),
    }


def _out(label, text):
    return {"summary": f.summary(label, "{} chars".format(len(text)), "", "INR", "text"),
            "output": {"label": label, "text": text}}


def _err(message):
    return _out("Error", message)


def _pretty(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False)


# --------------------------------------------------------------------------- #
# JSON tools
# --------------------------------------------------------------------------- #
def _load_json(text):
    if not text or not text.strip():
        return None, "No JSON provided."
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001 - report parse errors to the user
        return None, str(exc)


def json_formatter(inputs, schema):
    obj, err = _load_json(inputs.get("text"))
    if err:
        return _err(err)
    indent = int(f.numval(inputs.get("indent"), 2))
    return _out("Formatted JSON", json.dumps(obj, indent=indent if indent > 0 else None,
                                             ensure_ascii=False))


def json_minifier(inputs, schema):
    obj, err = _load_json(inputs.get("text"))
    if err:
        return _err(err)
    return _out("Minified JSON", json.dumps(obj, separators=(",", ":"), ensure_ascii=False))


def _type_name(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, dict):
        return "object"
    if isinstance(v, list):
        return "array"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    return "string"


def json_validator(inputs, schema):
    obj, err = _load_json(inputs.get("text"))
    if err:
        return _err("Invalid JSON: {}".format(err))
    depth = _depth(obj)
    return _out("Valid JSON", "✓ Valid JSON\nType: {}\nDepth: {}".format(_type_name(obj), depth))


def _depth(obj):
    if isinstance(obj, dict):
        return 1 + max([_depth(v) for v in obj.values()] or [0])
    if isinstance(obj, list):
        return 1 + max([_depth(v) for v in obj] or [0])
    return 0


def _short(v):
    if isinstance(v, (dict, list)):
        return ""
    return json.dumps(v, ensure_ascii=False)


def _walk(obj, prefix, rows):
    if isinstance(obj, dict):
        for k in obj:
            p = "{}.{}".format(prefix, k) if prefix else str(k)
            rows.append([p, _type_name(obj[k]), _short(obj[k])])
            _walk(obj[k], p, rows)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            p = "{}[{}]".format(prefix, i)
            rows.append([p, _type_name(v), _short(v)])
            _walk(v, p, rows)
    return rows


def json_viewer(inputs, schema):
    obj, err = _load_json(inputs.get("text"))
    if err:
        return _err(err)
    rows = _walk(obj, "", [])
    return {
        "summary": f.summary("Nodes", f.int_(len(rows)), "", "INR", "text"),
        "tables": {"tree": f.table(["Path", "Type", "Value"], rows, "JSON tree")},
        "output": {"label": "Pretty JSON", "text": _pretty(obj)},
    }


def _sort_keys(obj):
    if isinstance(obj, dict):
        return {k: _sort_keys(obj[k]) for k in sorted(obj.keys())}
    if isinstance(obj, list):
        return [_sort_keys(v) for v in obj]
    return obj


def json_sort_keys(inputs, schema):
    obj, err = _load_json(inputs.get("text"))
    if err:
        return _err(err)
    return _out("Sorted JSON", _pretty(_sort_keys(obj)))


def _flatten(obj, prefix, out, sep):
    if isinstance(obj, dict) and obj:
        for k in obj:
            key = "{}{}{}".format(prefix, sep, k) if prefix else str(k)
            _flatten(obj[k], key, out, sep)
    elif isinstance(obj, list) and obj:
        for i, v in enumerate(obj):
            key = "{}{}{}".format(prefix, sep, i) if prefix else str(i)
            _flatten(v, key, out, sep)
    else:
        out[prefix] = obj


def json_flatten(inputs, schema):
    obj, err = _load_json(inputs.get("text"))
    if err:
        return _err(err)
    sep = inputs.get("delimiter") or "."
    out = {}
    _flatten(obj, "", out, sep)
    return _out("Flattened JSON", _pretty(out))


def _unflatten_into(root, key, value, sep):
    parts = [p for p in key.split(sep) if p != ""]
    node = root
    for p in parts[:-1]:
        nxt = node.get(p)
        if not isinstance(nxt, dict):
            nxt = {}
            node[p] = nxt
        node = nxt
    if parts:
        node[parts[-1]] = value


def json_unflatten(inputs, schema):
    text = inputs.get("text") or ""
    sep = inputs.get("delimiter") or "."
    pairs = []
    flat = None
    if text.strip():
        try:
            flat = json.loads(text)
        except Exception:  # noqa: BLE001
            flat = None
    if isinstance(flat, dict):
        pairs = list(flat.items())
    else:
        for line in text.split("\n"):
            if not line.strip():
                continue
            for d in ("=", ":"):
                if d in line:
                    k, _, v = line.partition(d)
                    pairs.append((k.strip(), v.strip()))
                    break
    root = {}
    for k, v in pairs:
        _unflatten_into(root, str(k), v, sep)
    return _out("Nested JSON", _pretty(root))


def json_escape(inputs, schema):
    text = inputs.get("text") or ""
    return _out("Escaped", json.dumps(text)[1:-1])


def json_unescape(inputs, schema):
    text = inputs.get("text") or ""
    try:
        decoded = json.loads('"' + text.replace('"', '\\"') + '"')
    except Exception:  # noqa: BLE001
        decoded = re.sub(r"\\(.)", r"\1", text)
    return _out("Unescaped", decoded)


def _diff(a, b, path, out):
    if type(a) != type(b):
        out.append("~ {}: {} -> {}".format(path or "(root)", json.dumps(a), json.dumps(b)))
        return
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            p = "{}.{}".format(path, k) if path else k
            if k not in a:
                out.append("+ {} = {}".format(p, json.dumps(b[k], ensure_ascii=False)))
            elif k not in b:
                out.append("- {} = {}".format(p, json.dumps(a[k], ensure_ascii=False)))
            else:
                _diff(a[k], b[k], p, out)
    elif isinstance(a, list):
        for i in range(max(len(a), len(b))):
            p = "{}[{}]".format(path, i)
            if i >= len(a):
                out.append("+ {} = {}".format(p, json.dumps(b[i], ensure_ascii=False)))
            elif i >= len(b):
                out.append("- {} = {}".format(p, json.dumps(a[i], ensure_ascii=False)))
            else:
                _diff(a[i], b[i], p, out)
    elif a != b:
        out.append("~ {}: {} -> {}".format(path, json.dumps(a, ensure_ascii=False),
                                           json.dumps(b, ensure_ascii=False)))


def json_diff(inputs, schema):
    a, ea = _load_json(inputs.get("a"))
    b, eb = _load_json(inputs.get("b"))
    if ea or eb:
        return _err((ea or "") + (" " if ea and eb else "") + (eb or ""))
    out = []
    _diff(a, b, "", out)
    if not out:
        return _out("JSON diff", "No differences.")
    return _out("JSON diff ({} changes)".format(len(out)), "\n".join(out))


def _path_tokens(path):
    tokens = []
    for m in re.finditer(r"[^.\[\]]+|\[(\d+)\]", path):
        if m.group(1) is not None:
            tokens.append(int(m.group(1)))
        else:
            tokens.append(m.group(0))
    return tokens


def json_path(inputs, schema):
    obj, err = _load_json(inputs.get("text"))
    if err:
        return _err(err)
    path = (inputs.get("path") or "").strip()
    if not path:
        return _err("Enter a path such as user.address.city or items[0].name")
    cur = obj
    try:
        for tok in _path_tokens(path):
            cur = cur[tok] if isinstance(tok, int) else cur[tok]
    except (KeyError, IndexError, TypeError):
        return _out("Not found", "No value at '{}'.".format(path))
    return _out("Value at {}".format(path), _pretty(cur))


# --------------------------------------------------------------------------- #
# base encoders
# --------------------------------------------------------------------------- #
def base64_encode(inputs, schema):
    text = inputs.get("text") or ""
    raw = base64.b64encode(text.encode("utf-8"))
    if inputs.get("urlsafe"):
        return _out("Base64 (URL-safe)", base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii"))
    return _out("Base64", raw.decode("ascii"))


def base64_decode(inputs, schema):
    text = (inputs.get("text") or "").strip()
    if not text:
        return _out("Decoded", "")
    try:
        pad = text + "=" * (-len(text) % 4)
        raw = base64.urlsafe_b64decode(pad) if inputs.get("urlsafe") else base64.b64decode(pad)
        return _out("Decoded", raw.decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        return _err("Invalid Base64: {}".format(exc))


def base32_encoder(inputs, schema):
    text = inputs.get("text") or ""
    return _out("Base32", base64.b32encode(text.encode("utf-8")).decode("ascii"))


def url_encoder(inputs, schema):
    text = inputs.get("text") or ""
    mode = inputs.get("mode", "component")
    if mode == "form":
        out = urllib.parse.quote_plus(text)
    elif mode == "full":
        out = urllib.parse.quote(text, safe="/:?&=#[]@!$&'()*+,;")
    else:
        out = urllib.parse.quote(text, safe=inputs.get("safe") or "")
    return _out("Encoded URL", out)


def url_decoder(inputs, schema):
    text = inputs.get("text") or ""
    mode = inputs.get("mode", "component")
    out = urllib.parse.unquote_plus(text) if mode == "form" else urllib.parse.unquote(text)
    return _out("Decoded URL", out)


def url_parser(inputs, schema):
    raw = (inputs.get("text") or "").strip()
    if not raw:
        return _err("Enter a URL to parse.")
    parts = urllib.parse.urlsplit(raw if "://" in raw else "//" + raw, scheme="")
    q = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    rows = [["Scheme", parts.scheme or "(none)"],
            ["Host", parts.hostname or ""],
            ["Port", str(parts.port) if parts.port else "(default)"],
            ["Path", parts.path or "/"],
            ["Fragment", parts.fragment or ""],
            ["Query", parts.query or ""]]
    return {
        "summary": f.summary("Host", parts.hostname or "—", "", "INR", "text"),
        "tables": {"parts": f.table(["Component", "Value"], rows, "URL components"),
                   "query": f.table(["Key", "Value"], [[k, v] for k, v in q], "Query parameters")},
    }


_TRACKING = ("utm_", "fbclid", "gclid", "dclid", "msclkid", "mc_cid", "mc_eid",
             "igshid", "ref", "ref_src", "yclid", "_ga")


def url_cleaner(inputs, schema):
    raw = (inputs.get("text") or "").strip()
    if not raw:
        return _err("Enter a URL to clean.")
    parts = urllib.parse.urlsplit(raw)
    q = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    cleaned = [(k, v) for k, v in q
               if not any(k.lower() == t or k.lower().startswith(t) for t in _TRACKING)]
    if inputs.get("sort"):
        cleaned.sort()
    query = urllib.parse.urlencode(cleaned)
    fragment = "" if inputs.get("drop_fragment") else parts.fragment
    out = urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, query, fragment))
    return _out("Cleaned URL", out)


def html_entities(inputs, schema):
    text = inputs.get("text") or ""
    return _out("HTML entities", html.escape(text, quote=True))


def html_decode(inputs, schema):
    text = inputs.get("text") or ""
    return _out("Decoded HTML", html.unescape(text))


def _bytes_of(text):
    return text.encode("utf-8")


def hex_encoder(inputs, schema):
    text = inputs.get("text") or ""
    sep = inputs.get("separator") or " "
    h = _bytes_of(text).hex()
    if inputs.get("uppercase"):
        h = h.upper()
    if sep:
        h = sep.join(h[i:i + 2] for i in range(0, len(h), 2))
    return _out("Hex", h)


def hex_decoder(inputs, schema):
    text = inputs.get("text") or ""
    clean = re.sub(r"[^0-9a-fA-F]", "", text)
    if not clean:
        return _out("Decoded", "")
    if len(clean) % 2:
        clean = "0" + clean
    try:
        return _out("Decoded", bytes.fromhex(clean).decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        return _err("Invalid hex: {}".format(exc))


# --------------------------------------------------------------------------- #
# number bases
# --------------------------------------------------------------------------- #
def _parse_int(value, base):
    v = (value or "").strip().replace("_", "").replace(" ", "")
    if not v:
        return None, "Empty value."
    neg = v.startswith("-")
    if neg:
        v = v[1:]
    prefixes = {2: ("0b",), 8: ("0o",), 16: ("0x",)}
    low = v.lower()
    for p in prefixes.get(base, ()):
        if low.startswith(p):
            v = v[2:]
            break
    try:
        n = int(v, base)
    except ValueError:
        return None, "Not a valid base-{} number: {}".format(base, value)
    return (-n if neg else n), None


def _base_rows(n):
    return [["Decimal", str(n)],
            ["Binary", format(n, "b")],
            ["Octal", format(n, "o")],
            ["Hexadecimal", format(n, "X")],
            ["Base-36", _to_base(n, 36)]]


def _to_base(n, base):
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    if n == 0:
        return "0"
    neg = n < 0
    n = abs(n)
    out = ""
    while n:
        out = digits[n % base] + out
        n //= base
    return ("-" + out) if neg else out


def _single_base_converter(base, label):
    def fn(inputs, schema):
        n, err = _parse_int(inputs.get("value"), base)
        if err:
            return _err(err)
        return {
            "summary": f.summary(label, str(n), "", "INR", "text"),
            "tables": {"bases": f.table(["Base", "Value"], _base_rows(n), "Conversions")},
        }
    return fn


def number_base_converter(inputs, schema):
    value = inputs.get("value") or ""
    from_base = int(f.numval(inputs.get("from_base"), 10))
    to_base = int(f.numval(inputs.get("to_base"), 2))
    if from_base < 2 or from_base > 36 or to_base < 2 or to_base > 36:
        return _err("Bases must be between 2 and 36.")
    n, err = _parse_int(value, from_base)
    if err:
        return _err(err.replace("{}".format(from_base), str(from_base)))
    result = _to_base(n, to_base)
    return {
        "summary": f.summary("Result (base {})".format(to_base), result, "", "INR", "text"),
        "tables": {"bases": f.table(["Base", "Value"], _base_rows(n), "Conversions")},
    }


def ascii_converter(inputs, schema):
    text = inputs.get("text") or ""
    mode = inputs.get("mode", "encode")
    if mode == "decode":
        codes = re.findall(r"-?\d+", text)
        try:
            out = "".join(chr(int(c)) for c in codes)
        except ValueError as exc:  # noqa: PERF203
            return _err("Invalid code: {}".format(exc))
        return _out("Decoded text", out)
    sep = inputs.get("separator") or " "
    return _out("ASCII codes", sep.join(str(ord(c)) for c in text))


def rot13(inputs, schema):
    text = inputs.get("text") or ""
    lower = "abcdefghijklmnopqrstuvwxyz"
    upper = lower.upper()
    table = {}
    for i, ch in enumerate(lower):
        table[ord(ch)] = ord(lower[(i + 13) % 26])
    for i, ch in enumerate(upper):
        table[ord(ch)] = ord(upper[(i + 13) % 26])
    return _out("ROT13", text.translate(table))


def unicode_converter(inputs, schema):
    text = inputs.get("text") or ""
    mode = inputs.get("mode", "escape")
    if mode == "unescape":
        try:
            return _out("Decoded", text.encode("utf-8").decode("unicode_escape"))
        except Exception as exc:  # noqa: BLE001
            return _err("Invalid escape: {}".format(exc))
    escape_all = bool(inputs.get("escape_all"))
    out = []
    for ch in text:
        cp = ord(ch)
        if cp < 128 and not escape_all:
            out.append(ch)
        elif cp <= 0xFFFF:
            out.append("\\u{:04x}".format(cp))
        else:
            out.append("\\U{:08x}".format(cp))
    return _out("Escaped unicode", "".join(out))


def unicode_inspector(inputs, schema):
    text = inputs.get("text") or ""
    rows = []
    for ch in text:
        cp = ord(ch)
        try:
            utf8 = ch.encode("utf-8").hex(" ")
        except Exception:  # noqa: BLE001
            utf8 = ""
        rows.append([ch if ch.strip() else "(space)" if ch == " " else repr(ch),
                     "U+{:04X}".format(cp), str(cp), utf8])
    return {
        "summary": f.summary("Characters", f.int_(len(text)), "", "INR", "text"),
        "tables": {"chars": f.table(["Character", "Code point", "Decimal", "UTF-8"], rows,
                                    "Unicode characters")},
    }


# --------------------------------------------------------------------------- #
# IDs
# --------------------------------------------------------------------------- #
def uuid_generator(inputs, schema):
    count = int(f.clamp(int(f.numval(inputs.get("count"), 5)), 1, 1000))
    version = inputs.get("version", "4")
    out = []
    for _ in range(count):
        u = uuid.uuid1() if str(version) == "1" else uuid.uuid4()
        s = str(u)
        if inputs.get("uppercase"):
            s = s.upper()
        if inputs.get("no_dashes"):
            s = s.replace("-", "")
        out.append(s)
    return _out("UUIDs", "\n".join(out))


_NANOID_DEFAULT = "_-0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def nanoid_generator(inputs, schema):
    count = int(f.clamp(int(f.numval(inputs.get("count"), 5)), 1, 1000))
    size = int(f.clamp(int(f.numval(inputs.get("size"), 21)), 1, 100))
    alphabet = inputs.get("alphabet") or _NANOID_DEFAULT
    if len(alphabet) < 2:
        return _err("The alphabet needs at least two characters.")
    out = ["".join(secrets.choice(alphabet) for _ in range(size)) for _ in range(count)]
    return _out("Nano IDs", "\n".join(out))


# --------------------------------------------------------------------------- #
# regex
# --------------------------------------------------------------------------- #
def _regex_flags(spec):
    mapping = {"i": re.I, "m": re.M, "s": re.S, "x": re.X, "a": re.A, "u": re.U, "l": re.L}
    flags = 0
    for ch in spec or "":
        flags |= mapping.get(ch, 0)
    return flags


def regex_tester(inputs, schema):
    pattern = inputs.get("pattern") or ""
    text = inputs.get("text") or ""
    if not pattern:
        return _err("Enter a regular expression.")
    try:
        rx = re.compile(pattern, _regex_flags(inputs.get("flags")))
    except re.error as exc:
        return _err("Invalid pattern: {}".format(exc))
    rows = []
    for m in rx.finditer(text):
        groups = " | ".join(g if g is not None else "" for g in m.groups())
        rows.append([str(m.start()), str(m.end()), m.group(0), groups])
    return {
        "summary": f.summary("Matches", f.int_(len(rows)), "", "INR", "text"),
        "tables": {"matches": f.table(["Start", "End", "Match", "Groups"], rows, "Matches")},
    }


def regex_escape(inputs, schema):
    text = inputs.get("text") or ""
    return _out("Escaped pattern", re.escape(text))


def regex_match_extractor(inputs, schema):
    pattern = inputs.get("pattern") or ""
    text = inputs.get("text") or ""
    if not pattern:
        return _err("Enter a regular expression.")
    try:
        rx = re.compile(pattern, _regex_flags(inputs.get("flags")))
    except re.error as exc:
        return _err("Invalid pattern: {}".format(exc))
    group = int(f.numval(inputs.get("group"), 0))
    values = []
    for m in rx.finditer(text):
        try:
            values.append(m.group(group))
        except IndexError:
            return _err("Group {} does not exist.".format(group))
    return _out("Extracted", "\n".join(v if v is not None else "" for v in values))


def regex_splitter(inputs, schema):
    pattern = inputs.get("pattern") or ""
    text = inputs.get("text") or ""
    maxsplit = int(f.numval(inputs.get("maxsplit"), 0))
    if not pattern:
        return _err("Enter a regular expression.")
    try:
        parts = re.split(pattern, text, maxsplit=maxsplit)
    except re.error as exc:
        return _err("Invalid pattern: {}".format(exc))
    return _out("Split parts", "\n".join(
        "{}: {}".format(i, p) for i, p in enumerate(parts)))


# text helpers for diffs
def _unified(a, b, from_name, to_name):
    return "\n".join(difflib.unified_diff(a.splitlines(), b.splitlines(),
                                          fromfile=from_name, tofile=to_name, lineterm=""))


def diff_checker(inputs, schema):
    a = inputs.get("a") or ""
    b = inputs.get("b") or ""
    diff = _unified(a, b, "a", "b")
    added = sum(1 for l in diff.split("\n") if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in diff.split("\n") if l.startswith("-") and not l.startswith("---"))
    if not diff:
        return {
            "summary": f.summary("Diff", "identical", "", "INR", "text"),
            "cards": [f.card("Added", 0, "", "INR", "int"), f.card("Removed", 0, "", "INR", "int")],
        }
    return {
        "summary": f.summary("Changed lines", f.int_(added + removed), "", "INR", "text"),
        "cards": [f.card("Added", added, "", "INR", "int"), f.card("Removed", removed, "", "INR", "int")],
        "output": {"label": "Unified diff", "text": diff},
    }


def text_diff(inputs, schema):
    a = inputs.get("a") or ""
    b = inputs.get("b") or ""
    out = []
    for line in difflib.ndiff(a.splitlines(), b.splitlines()):
        prefix = line[:2]
        mark = "  "
        if prefix == "- ":
            mark = "- "
        elif prefix == "+ ":
            mark = "+ "
        elif prefix == "? ":
            mark = "? "
        out.append(mark + line[2:])
    if not out:
        return _out("Diff", "No differences.")
    return _out("Line diff", "\n".join(out))


# --------------------------------------------------------------------------- #
# semver / git
# --------------------------------------------------------------------------- #
_SEMVER_RE = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?(?:\+(?P<build>[0-9A-Za-z.-]+))?$")


def _parse_semver(text):
    m = _SEMVER_RE.match((text or "").strip())
    if not m:
        return None
    d = m.groupdict()
    return {
        "major": int(d["major"]), "minor": int(d["minor"]), "patch": int(d["patch"]),
        "pre": d["pre"] or "", "build": d["build"] or "",
    }


def semver_parser(inputs, schema):
    v = _parse_semver(inputs.get("text"))
    if not v:
        return _err("Not a valid semantic version (expected MAJOR.MINOR.PATCH).")
    rows = [["Major", str(v["major"])], ["Minor", str(v["minor"])], ["Patch", str(v["patch"])],
            ["Prerelease", v["pre"] or "(none)"], ["Build", v["build"] or "(none)"]]
    return {
        "summary": f.summary("Version", "{}.{}.{}".format(v["major"], v["minor"], v["patch"]), "", "INR", "text"),
        "tables": {"parts": f.table(["Part", "Value"], rows, "Semver parts")},
    }


def semver_calculator(inputs, schema):
    v = _parse_semver(inputs.get("text"))
    if not v:
        return _err("Not a valid semantic version.")
    action = inputs.get("action", "patch")
    major, minor, patch = v["major"], v["minor"], v["patch"]
    if action == "major":
        major, minor, patch = major + 1, 0, 0
    elif action == "minor":
        minor, patch = minor + 1, 0
    elif action == "patch":
        patch += 1
    nxt = "{}.{}.{}".format(major, minor, patch)
    other = _parse_semver(inputs.get("compare_to"))
    lines = ["Current: {}.{}.{}".format(v["major"], v["minor"], v["patch"]),
             "Next ({}): {}".format(action, nxt)]
    if other:
        a = (v["major"], v["minor"], v["patch"], v["pre"])
        b = (other["major"], other["minor"], other["patch"], other["pre"])
        lines.append("Compared to {}.{}.{}: {}".format(
            other["major"], other["minor"], other["patch"],
            "greater" if a > b else "less" if a < b else "equal"))
    return _out("Semver result", "\n".join(lines))


def _slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def git_branch_name(inputs, schema):
    btype = inputs.get("type", "feature")
    title = inputs.get("title") or ""
    ticket = (inputs.get("ticket") or "").strip()
    prefix = {"feature": "feature", "bugfix": "fix", "hotfix": "hotfix",
              "release": "release", "chore": "chore"}.get(btype, btype)
    slug = _slugify(title)
    parts = [prefix]
    if ticket:
        parts.append(ticket)
    if slug:
        parts.append(slug)
    return _out("Branch name", "/".join(parts))


def conventional_commit(inputs, schema):
    ctype = inputs.get("type", "feat")
    scope = (inputs.get("scope") or "").strip()
    desc = (inputs.get("description") or "").strip()
    body = (inputs.get("body") or "").strip()
    header = ctype
    if scope:
        header += "({})".format(scope)
    header += ": " + desc
    if inputs.get("breaking"):
        header += "!"
    msg = header
    if inputs.get("breaking"):
        msg += "\n\nBREAKING CHANGE: " + (body or desc)
    elif body:
        msg += "\n\n" + body
    return _out("Commit message", msg)


_GITIGNORE = {
    "node": ["node_modules/", "npm-debug.log*", "yarn-debug.log*", "yarn-error.log*",
             ".npm/", "dist/", ".env.local"],
    "python": ["__pycache__/", "*.py[cod]", ".venv/", "venv/", "*.egg-info/",
               ".pytest_cache/", ".mypy_cache/", "build/", "dist/"],
    "macos": [".DS_Store", ".AppleDouble", ".LSOverride", "._*"],
    "windows": ["Thumbs.db", "ehthumbs.db", "Desktop.ini", "$RECYCLE.BIN/"],
    "vscode": [".vscode/*", "!.vscode/settings.json", "!.vscode/extensions.json"],
    "java": ["*.class", "*.jar", "target/", ".gradle/", "build/", "*.war"],
    "go": ["/bin/", "/pkg/", "*.exe", "*.test", "vendor/"],
    "rust": ["/target/", "Cargo.lock", "**/*.rs.bk"],
}


def gitignore_generator(inputs, schema):
    lines = []
    for key, patterns in _GITIGNORE.items():
        if inputs.get(key):
            lines.append("# {}".format(key.title()))
            lines.extend(patterns)
            lines.append("")
    extra = (inputs.get("extra") or "").strip()
    if extra:
        lines.append("# Custom")
        lines.append(extra)
        lines.append("")
    if not lines:
        return _out("gitignore", "# Select at least one stack.")
    return _out(".gitignore", "\n".join(lines).rstrip() + "\n")


def github_url_parser(inputs, schema):
    raw = (inputs.get("text") or "").strip()
    m = re.match(r"^(?:https?://)?(?:www\.)?github\.com/(?P<owner>[^/]+)/(?P<repo>[^/?#]+)"
                 r"(?:/(?P<kind>tree|blob|issues|pull|commit|releases)/(?P<rest>.*))?/?$", raw)
    if not m:
        return _err("Not a recognised GitHub URL.")
    d = m.groupdict()
    rows = [["Owner", d["owner"]], ["Repository", d["repo"]],
            ["Type", d["kind"] or "repository"], ["Reference", d["rest"] or ""]]
    return {
        "summary": f.summary("Repository", "{}/{}".format(d["owner"], d["repo"]), "", "INR", "text"),
        "tables": {"parts": f.table(["Field", "Value"], rows, "GitHub URL")},
    }


# --------------------------------------------------------------------------- #
# cron / http / mime
# --------------------------------------------------------------------------- #
def _describe_cron(field, unit):
    if field == "*":
        return "every {}".format(unit)
    if field.startswith("*/"):
        return "every {} {}".format(field[2:], unit)
    if "," in field:
        return "at {}".format(", ".join(field.split(",")))
    if "/" in field:
        base, _, step = field.partition("/")
        return "every {} {} from {}".format(step, unit, base)
    if "-" in field:
        a, _, b = field.partition("-")
        return "from {} through {}".format(a, b)
    return "at {}".format(field)


_CRON_UNITS = ["minute", "hour", "day of month", "month", "day of week"]
_CRON_NAMES = ["minute", "hour", "day-of-month", "month", "day-of-week"]


def cron_helper(inputs, schema):
    expr = (inputs.get("text") or "").strip()
    if not expr:
        return _err("Enter a cron expression such as */5 * * * *.")
    fields = expr.split()
    if len(fields) != 5:
        return _err("Expected 5 fields (minute hour day-of-month month day-of-week), got {}.".format(len(fields)))
    rows = []
    for name, field, unit in zip(_CRON_NAMES, fields, _CRON_UNITS):
        rows.append([name, field, _describe_cron(field, unit)])
    summary = "At {} — {}, {}, {}, {}.".format(
        _describe_cron(fields[0], "minute"), _describe_cron(fields[1], "hour"),
        _describe_cron(fields[2], "day of month"), _describe_cron(fields[3], "month"),
        _describe_cron(fields[4], "day of week"))
    return {
        "summary": f.summary("Schedule", summary, "", "INR", "text"),
        "tables": {"fields": f.table(["Field", "Value", "Meaning"], rows, "Cron fields")},
    }


_HTTP_STATUS = {
    100: ("Continue", "Informational"), 101: ("Switching Protocols", "Informational"),
    200: ("OK", "Success"), 201: ("Created", "Success"), 202: ("Accepted", "Success"),
    204: ("No Content", "Success"), 206: ("Partial Content", "Success"),
    301: ("Moved Permanently", "Redirection"), 302: ("Found", "Redirection"),
    303: ("See Other", "Redirection"), 304: ("Not Modified", "Redirection"),
    307: ("Temporary Redirect", "Redirection"), 308: ("Permanent Redirect", "Redirection"),
    400: ("Bad Request", "Client Error"), 401: ("Unauthorized", "Client Error"),
    403: ("Forbidden", "Client Error"), 404: ("Not Found", "Client Error"),
    405: ("Method Not Allowed", "Client Error"), 409: ("Conflict", "Client Error"),
    410: ("Gone", "Client Error"), 418: ("I'm a teapot", "Client Error"),
    422: ("Unprocessable Entity", "Client Error"), 429: ("Too Many Requests", "Client Error"),
    500: ("Internal Server Error", "Server Error"), 501: ("Not Implemented", "Server Error"),
    502: ("Bad Gateway", "Server Error"), 503: ("Service Unavailable", "Server Error"),
    504: ("Gateway Timeout", "Server Error"),
}


def http_status(inputs, schema):
    code = int(f.numval(inputs.get("code"), 200))
    name, group = _HTTP_STATUS.get(code, ("Unknown Status", _group_for(code)))
    rows = [[str(c), v[0], v[1]] for c, v in sorted(_HTTP_STATUS.items())]
    return {
        "summary": f.summary("Status", "{} {}".format(code, name), "", "INR", "text"),
        "cards": [f.card("Class", group, "", "INR", "text")],
        "tables": {"all": f.table(["Code", "Name", "Class"], rows, "Common HTTP status codes")},
    }


def _group_for(code):
    if 100 <= code < 200:
        return "Informational"
    if 200 <= code < 300:
        return "Success"
    if 300 <= code < 400:
        return "Redirection"
    if 400 <= code < 500:
        return "Client Error"
    if 500 <= code < 600:
        return "Server Error"
    return "Unknown"


_MIME = {
    "html": "text/html", "htm": "text/html", "css": "text/css", "js": "text/javascript",
    "mjs": "text/javascript", "json": "application/json", "xml": "application/xml",
    "txt": "text/plain", "csv": "text/csv", "md": "text/markdown",
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif",
    "svg": "image/svg+xml", "webp": "image/webp", "ico": "image/x-icon", "avif": "image/avif",
    "pdf": "application/pdf", "zip": "application/zip", "gz": "application/gzip",
    "tar": "application/x-tar", "7z": "application/x-7z-compressed",
    "mp3": "audio/mpeg", "wav": "audio/wav", "ogg": "audio/ogg", "flac": "audio/flac",
    "mp4": "video/mp4", "webm": "video/webm", "mov": "video/quicktime",
    "woff": "font/woff", "woff2": "font/woff2", "ttf": "font/ttf", "otf": "font/otf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ppt": "application/vnd.ms-powerpoint",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


def mime_lookup(inputs, schema):
    raw = (inputs.get("text") or "").strip().lower()
    key = raw.rsplit(".", 1)[-1].strip()
    rows = [[k, v] for k, v in sorted(_MIME.items())]
    if not key:
        return {
            "summary": f.summary("MIME type", "—", "", "INR", "text"),
            "tables": {"all": f.table(["Extension", "MIME type"], rows, "Common MIME types")},
        }
    mime = _MIME.get(key, "application/octet-stream")
    return {
        "summary": f.summary("MIME type", mime, "", "INR", "text"),
        "cards": [f.card("Extension", "." + key, "", "INR", "text")],
        "tables": {"all": f.table(["Extension", "MIME type"], rows, "Common MIME types")},
    }


# --------------------------------------------------------------------------- #
# query strings
# --------------------------------------------------------------------------- #
def query_string_parser(inputs, schema):
    raw = (inputs.get("text") or "").strip().lstrip("?")
    if not raw:
        return _err("Enter a query string such as a=1&b=2.")
    pairs = urllib.parse.parse_qsl(raw, keep_blank_values=True)
    rows = [[k, v] for k, v in pairs]
    return {
        "summary": f.summary("Parameters", f.int_(len(rows)), "", "INR", "text"),
        "tables": {"params": f.table(["Key", "Value"], rows, "Query parameters")},
    }


def query_string_builder(inputs, schema):
    text = inputs.get("text") or ""
    pairs = []
    parsed = None
    if text.strip():
        try:
            parsed = json.loads(text)
        except Exception:  # noqa: BLE001
            parsed = None
    if isinstance(parsed, dict):
        pairs = [(k, v) for k, v in parsed.items()]
    else:
        for line in text.split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            k, _, v = line.partition("=")
            pairs.append((k.strip(), v.strip()))
    encoded = urllib.parse.urlencode([(str(k), str(v)) for k, v in pairs])
    return _out("Query string", encoded)


def user_agent(inputs, schema):
    ua = (inputs.get("text") or "").strip()
    if not ua:
        return _err("Paste a User-Agent string.")
    browser = "Unknown"
    for token, name in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Chrome/", "Chrome"),
                        ("Firefox/", "Firefox"), ("Safari/", "Safari")):
        if token in ua and not (token == "Safari/" and "Chrome/" in ua):
            browser = name
            break
    os_name = "Unknown"
    for token, name in (("Windows", "Windows"), ("Mac OS X", "macOS"), ("Macintosh", "macOS"),
                        ("Android", "Android"), ("iPhone", "iOS"), ("iPad", "iPadOS"),
                        ("Linux", "Linux")):
        if token in ua:
            os_name = name
            break
    if "Mobile" in ua or "Android" in ua or "iPhone" in ua:
        device = "Mobile"
    elif "Tablet" in ua or "iPad" in ua:
        device = "Tablet"
    else:
        device = "Desktop"
    rows = [["Browser", browser], ["OS", os_name], ["Device", device], ["Raw", ua]]
    return {
        "summary": f.summary("Browser", browser, "", "INR", "text"),
        "tables": {"ua": f.table(["Field", "Value"], rows, "Parsed User-Agent")},
    }


def curl_converter(inputs, schema):
    raw = (inputs.get("text") or "").strip()
    if not raw:
        return _err("Paste a curl command.")
    raw = raw.replace("\\\n", " ")
    try:
        tokens = shlex.split(raw)
    except ValueError as exc:
        return _err("Could not parse command: {}".format(exc))
    method = "GET"
    url = ""
    headers = []
    data = []
    i = 1 if tokens and tokens[0] == "curl" else 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("-X", "--request") and i + 1 < len(tokens):
            method = tokens[i + 1].upper()
            i += 2
            continue
        if tok in ("-H", "--header") and i + 1 < len(tokens):
            headers.append(tokens[i + 1])
            i += 2
            continue
        if tok in ("-d", "--data", "--data-raw", "--data-binary", "--data-urlencode") and i + 1 < len(tokens):
            data.append(tokens[i + 1])
            if method == "GET":
                method = "POST"
            i += 2
            continue
        if not url and not tok.startswith("-"):
            url = tok
        i += 1
    payload = "&".join(data)
    py = ["import requests", "", "url = {!r}".format(url)]
    if headers:
        py.append("headers = {")
        for h in headers:
            k, _, v = h.partition(":")
            py.append("    {!r}: {!r},".format(k.strip(), v.strip()))
        py.append("}")
    if payload:
        py.append("data = {!r}".format(payload))
    args = ["url"]
    if headers:
        args.append("headers=headers")
    if payload:
        args.append("data=data")
    py.append("response = requests.{}({})".format(method.lower(), ", ".join(args)))
    py.append("print(response.status_code)")
    py.append("print(response.text)")

    js_headers = ", ".join("{!r}: {!r}".format(h.partition(":")[0].strip(), h.partition(":")[2].strip())
                           for h in headers)
    js = ["const response = await fetch({!r}, {{".format(url),
          "  method: {!r},".format(method)]
    if js_headers:
        js.append("  headers: {{{}}},".format(js_headers))
    if payload:
        js.append("  body: {!r},".format(payload))
    js.append("});")
    js.append("const text = await response.text();")
    result = "Python (requests)\n{sep}\n{py}\n\nJavaScript (fetch)\n{sep}\n{js}".format(
        sep="-" * 40, py="\n".join(py), js="\n".join(js))
    return _out("Converted request", result)


# --------------------------------------------------------------------------- #
# schemas
# --------------------------------------------------------------------------- #
TOOLS = [
    _schema("json-formatter", "JSON Formatter", "Pretty-print JSON with indentation.",
            "json formatter, prettify json", [_ta("text", "JSON")],
            highlights=["Configurable indent", "Keeps unicode readable"],
            related=["json-minifier", "json-validator", "json-viewer"]),
    _schema("json-minifier", "JSON Minifier", "Compress JSON by removing whitespace.",
            "json minify, compress json", [_ta("text", "JSON")],
            highlights=["Smallest output", "Valid JSON result"],
            related=["json-formatter", "json-validator"]),
    _schema("json-validator", "JSON Validator", "Check whether text is valid JSON and report its shape.",
            "json validator, validate json", [_ta("text", "JSON")],
            highlights=["Line-independent errors", "Type and depth report"],
            related=["json-formatter", "json-viewer"]),
    _schema("json-viewer", "JSON Viewer", "Explore JSON as a path/type/value table.",
            "json viewer, json tree", [_ta("text", "JSON")],
            highlights=["Flattened paths", "Types at a glance"],
            related=["json-formatter", "json-path"]),
    _schema("json-sort-keys", "JSON Sort Keys", "Recursively sort object keys alphabetically.",
            "json sort keys, alphabetical json", [_ta("text", "JSON")],
            highlights=["Recursive sorting", "Arrays untouched"],
            related=["json-formatter"]),
    _schema("json-flatten", "JSON Flatten", "Flatten nested JSON into dot-notation keys.",
            "json flatten, dot notation", [_ta("text", "JSON"),
            _text("delimiter", "Key delimiter", ".")],
            highlights=["Custom delimiter", "Arrays indexed"],
            related=["json-unflatten"]),
    _schema("json-unflatten", "JSON Unflatten", "Rebuild nested JSON from flattened keys.",
            "json unflatten, nest json", [_ta("text", "Flattened JSON or key=value lines"),
            _text("delimiter", "Key delimiter", ".")],
            highlights=["Accepts JSON or lines", "Rebuilds objects"],
            related=["json-flatten"]),
    _schema("json-escape", "JSON Escape", "Escape a string for safe use inside JSON.",
            "json escape, escape string", [_ta("text", "Text")],
            highlights=["Quotes and newlines escaped", "Copy straight into JSON"]),
    _schema("json-unescape", "JSON Unescape", "Turn JSON escape sequences back into text.",
            "json unescape, decode escape", [_ta("text", "Escaped text")],
            highlights=["Handles \\u escapes", "Safe fallback"]),
    _schema("json-diff", "JSON Diff", "Compare two JSON documents and list every change.",
            "json diff, compare json", [_ta("a", "Original JSON"), _ta("b", "Changed JSON")],
            highlights=["Deep comparison", "Added, removed and changed paths"],
            related=["json-validator", "text-diff"]),
    _schema("json-path", "JSON Path", "Read a value from JSON with a simple path expression.",
            "json path, json query", [_ta("text", "JSON"), _text("path", "Path", "user.address.city")],
            highlights=["Dot and [index] syntax", "Shows the matching value"],
            related=["json-viewer"]),
    _schema("base64", "Base64 Encoder", "Encode text to Base64.",
            "base64 encode, base64", [_ta("text", "Text"),
            _check("urlsafe", "URL-safe alphabet")],
            highlights=["Standard or URL-safe", "UTF-8 input"]),
    _schema("base64-decode", "Base64 Decoder", "Decode Base64 back to text.",
            "base64 decode", [_ta("text", "Base64"), _check("urlsafe", "URL-safe input")],
            highlights=["Padding fixed automatically", "Readable error messages"]),
    _schema("base32-encoder", "Base32 Encoder", "Encode text to Base32.",
            "base32 encode", [_ta("text", "Text")],
            highlights=["RFC 4648 alphabet", "Uppercase output"]),
    _schema("url-encoder", "URL Encoder", "Percent-encode text for URLs.",
            "url encode, percent encode", [_ta("text", "Text"),
            _sel("mode", "Mode", [{"value": "component", "label": "Component (all reserved)"},
                                  {"value": "full", "label": "Full URL (keep :/?#)"},
                                  {"value": "form", "label": "Form data (+ for spaces)"}]),
            _text("safe", "Extra safe characters", "")],
            highlights=["Component, full URL and form modes", "Custom safe set"]),
    _schema("url-decoder", "URL Decoder", "Decode percent-encoded URLs.",
            "url decode", [_ta("text", "Encoded URL"),
            _sel("mode", "Mode", [{"value": "component", "label": "Component"},
                                  {"value": "form", "label": "Form data (+ means space)"}])],
            highlights=["Percent and plus decoding", "UTF-8 aware"]),
    _schema("url-parser", "URL Parser", "Break a URL into scheme, host, path and query parameters.",
            "url parser, parse url", [_ta("text", "URL", "https://example.com/path?a=1&b=2#top")],
            highlights=["All components", "Query table"]),
    _schema("url-cleaner", "URL Cleaner", "Remove tracking parameters and normalise a URL.",
            "url cleaner, remove utm", [_ta("text", "URL"),
            _check("sort", "Sort query parameters"), _check("drop_fragment", "Remove fragment")],
            highlights=["Strips utm/gclid/fbclid", "Optional sorting"],
            related=["url-parser", "query-string-parser"]),
    _schema("html-entities", "HTML Entities Encoder", "Escape text into HTML entities.",
            "html encode, escape html", [_ta("text", "Text")],
            highlights=["Escapes <, >, & and quotes", "Safe for HTML output"]),
    _schema("html-decode", "HTML Entities Decoder", "Turn HTML entities back into plain text.",
            "html decode, unescape html", [_ta("text", "HTML")],
            highlights=["Named and numeric entities", "UTF-8 aware"]),
    _schema("hex-encoder", "Hex Encoder", "Encode text to hexadecimal bytes.",
            "hex encode, text to hex", [_ta("text", "Text"),
            _check("uppercase", "Uppercase"), _text("separator", "Byte separator", " ")],
            highlights=["UTF-8 bytes", "Custom separator"]),
    _schema("hex-decoder", "Hex Decoder", "Decode hexadecimal bytes back to text.",
            "hex decode, hex to text", [_ta("text", "Hex")],
            highlights=["Ignores separators", "UTF-8 output"]),
    _schema("binary-converter", "Binary Converter", "Convert a binary number to decimal, octal and hex.",
            "binary converter, base 2", [_text("value", "Binary number", "1010")],
            highlights=["Decimal, octal, hex and base-36", "Handles 0b prefix"],
            related=["octal-converter", "number-base-converter"]),
    _schema("octal-converter", "Octal Converter", "Convert an octal number to decimal, binary and hex.",
            "octal converter, base 8", [_text("value", "Octal number", "755")],
            highlights=["All common bases", "Handles 0o prefix"],
            related=["binary-converter", "number-base-converter"]),
    _schema("number-base-converter", "Number Base Converter", "Convert a number between any two bases (2–36).",
            "base converter, radix", [_text("value", "Value", "255"),
            _num("from_base", "From base", 10, 2, 36), _num("to_base", "To base", 2, 2, 36)],
            highlights=["Bases 2 to 36", "All conversions listed"],
            related=["binary-converter", "octal-converter"]),
    _schema("ascii-converter", "ASCII Converter", "Convert text to ASCII codes and back.",
            "ascii converter, char codes", [_ta("text", "Text or codes"),
            _sel("mode", "Direction", [{"value": "encode", "label": "Text → ASCII codes"},
                                       {"value": "decode", "label": "ASCII codes → Text"}]),
            _text("separator", "Separator", " ")],
            highlights=["Both directions", "Custom separator"]),
    _schema("rot13", "ROT13", "Apply the ROT13 letter substitution.",
            "rot13, caesar cipher", [_ta("text", "Text")],
            highlights=["Letters only", "Reversible"]),
    _schema("unicode-converter", "Unicode Converter", "Escape text to \\u sequences or decode them.",
            "unicode escape, unicode converter", [_ta("text", "Text"),
            _sel("mode", "Direction", [{"value": "escape", "label": "Text → escapes"},
                                       {"value": "unescape", "label": "Escapes → text"}]),
            _check("escape_all", "Escape ASCII too")],
            highlights=["\\uXXXX and \\UXXXXXXXX", "Optional full escaping"]),
    _schema("unicode-inspector", "Unicode Inspector", "Show the code point and UTF-8 bytes for every character.",
            "unicode inspector, code point", [_ta("text", "Text")],
            highlights=["Code point per character", "UTF-8 byte values"]),
    _schema("uuid-generator", "UUID Generator", "Generate random UUIDs.",
            "uuid generator, guid", [_num("count", "How many", 5, 1, 1000),
            _sel("version", "Version", [{"value": "4", "label": "Version 4 (random)"},
                                        {"value": "1", "label": "Version 1 (time-based)"}]),
            _check("uppercase", "Uppercase"), _check("no_dashes", "Without dashes")],
            highlights=["Bulk generation", "v1 or v4"]),
    _schema("nanoid-generator", "NanoID Generator", "Generate short, URL-friendly unique IDs.",
            "nanoid generator, short id", [_num("count", "How many", 5, 1, 1000),
            _num("size", "Length", 21, 1, 100), _text("alphabet", "Alphabet", _NANOID_DEFAULT)],
            highlights=["Cryptographically random", "Custom length and alphabet"]),
    _schema("regex-tester", "Regex Tester", "Test a pattern and list every match with groups.",
            "regex tester, regular expression", [_text("pattern", "Pattern", r"\d+"),
            _ta("text", "Test text", "Order 123, item 456"), _text("flags", "Flags", "gims")],
            highlights=["Match positions", "Capture groups"]),
    _schema("regex-escape", "Regex Escape", "Escape text so it matches literally in a pattern.",
            "regex escape, escape pattern", [_ta("text", "Text")],
            highlights=["Escapes metacharacters", "Ready for re.compile"]),
    _schema("regex-match-extractor", "Regex Match Extractor", "Extract one capture group from every match.",
            "regex extract, capture group", [_text("pattern", "Pattern", r"(\w+)@(\w+)"),
            _ta("text", "Text"), _num("group", "Group number", 1, 0, 20), _text("flags", "Flags", "")],
            highlights=["Pick a group", "One result per match"]),
    _schema("regex-splitter", "Regex Splitter", "Split text on a regular expression.",
            "regex split", [_text("pattern", "Pattern", r"\s+"), _ta("text", "Text"),
            _num("maxsplit", "Max splits (0 = all)", 0, 0, 100)],
            highlights=["Unlimited or limited splits", "Numbered parts"]),
    _schema("diff-checker", "Diff Checker", "Compare two texts and show a unified diff.",
            "diff checker, compare text", [_ta("a", "Original"), _ta("b", "Changed")],
            highlights=["Unified diff output", "Added/removed counts"],
            related=["text-diff", "json-diff"]),
    _schema("text-diff", "Text Diff", "Show a line-by-line difference between two texts.",
            "text diff, line diff", [_ta("a", "Original"), _ta("b", "Changed")],
            highlights=["Line markers", "Character hints"],
            related=["diff-checker"]),
    _schema("semver-parser", "Semver Parser", "Break a semantic version into its parts.",
            "semver parser, version", [_text("text", "Version", "1.2.3-beta.1+build.5")],
            highlights=["Major, minor, patch", "Prerelease and build"]),
    _schema("semver-calculator", "Semver Calculator", "Bump a version and compare it with another.",
            "semver calculator, bump version", [_text("text", "Version", "1.2.3"),
            _sel("action", "Bump", [{"value": "major", "label": "Major"}, {"value": "minor", "label": "Minor"},
                                    {"value": "patch", "label": "Patch"}], "patch"),
            _text("compare_to", "Compare with", "")],
            highlights=["Major/minor/patch bump", "Optional comparison"]),
    _schema("git-branch-name", "Git Branch Name", "Build a clean branch name from a type and title.",
            "git branch name, branch generator", [_sel("type", "Type",
            [{"value": "feature", "label": "feature"}, {"value": "bugfix", "label": "bugfix"},
             {"value": "hotfix", "label": "hotfix"}, {"value": "release", "label": "release"},
             {"value": "chore", "label": "chore"}]),
            _text("title", "Title", "Add dark mode"), _text("ticket", "Ticket (optional)", "PROJ-123")],
            highlights=["Slugified title", "Optional ticket id"]),
    _schema("conventional-commit", "Conventional Commit", "Compose a Conventional Commits message.",
            "conventional commit, commit message", [_sel("type", "Type",
            [{"value": "feat", "label": "feat"}, {"value": "fix", "label": "fix"},
             {"value": "docs", "label": "docs"}, {"value": "style", "label": "style"},
             {"value": "refactor", "label": "refactor"}, {"value": "test", "label": "test"},
             {"value": "chore", "label": "chore"}]),
            _text("scope", "Scope", "api"), _text("description", "Description", "add JSON diff endpoint"),
            _ta("body", "Body (optional)", ""), _check("breaking", "Breaking change")],
            highlights=["Type and scope", "Breaking-change footer"]),
    _schema("gitignore-generator", "gitignore Generator", "Build a .gitignore from common stacks.",
            "gitignore generator, ignore file", [
            _check("node", "Node.js"), _check("python", "Python"), _check("macos", "macOS"),
            _check("windows", "Windows"), _check("vscode", "VS Code"), _check("java", "Java"),
            _check("go", "Go"), _check("rust", "Rust"), _ta("extra", "Extra patterns", "")],
            highlights=["Popular stacks", "Custom patterns"]),
    _schema("github-url-parser", "GitHub URL Parser", "Extract owner, repository and path from a GitHub URL.",
            "github url, parse repository", [_ta("text", "GitHub URL", "https://github.com/user/repo/tree/main/src")],
            highlights=["Owner and repo", "Branch and path"]),
    _schema("cron-helper", "Cron Helper", "Explain a 5-field cron expression in plain English.",
            "cron helper, cron expression", [_text("text", "Cron expression", "*/5 * * * *")],
            highlights=["Field-by-field meaning", "Plain-English schedule"]),
    _schema("http-status", "HTTP Status Codes", "Look up an HTTP status code and browse common ones.",
            "http status, status code", [_num("code", "Status code", 200, 100, 599)],
            highlights=["Name and class", "Reference table"]),
    _schema("mime-lookup", "MIME Type Lookup", "Find the MIME type for a file extension.",
            "mime lookup, content type", [_text("text", "Extension or filename", "image.png")],
            highlights=["Common types", "Fallback to octet-stream"]),
    _schema("query-string-parser", "Query String Parser", "Parse a query string into a parameter table.",
            "query string parser", [_ta("text", "Query string", "a=1&b=hello%20world&c=")],
            highlights=["Decoded values", "Blank values kept"],
            related=["query-string-builder", "url-parser"]),
    _schema("query-string-builder", "Query String Builder", "Build an encoded query string from key/value lines.",
            "query string builder", [_ta("text", "key=value per line", "a=1\nb=hello world")],
            highlights=["Accepts JSON or lines", "Proper URL encoding"],
            related=["query-string-parser"]),
    _schema("user-agent", "User-Agent Parser", "Detect browser, OS and device from a User-Agent string.",
            "user agent parser, ua", [_ta("text", "User-Agent", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")],
            highlights=["Browser, OS and device", "No network calls"]),
    _schema("curl-converter", "cURL Converter", "Turn a curl command into Python and JavaScript code.",
            "curl converter, curl to code", [_ta("text", "curl command", "curl -X POST https://api.example.com -H 'Content-Type: application/json' -d '{\"a\":1}'")],
            highlights=["Python requests output", "JavaScript fetch output"]),
]

TOOL_ENGINES = {
    "json-formatter": json_formatter,
    "json-minifier": json_minifier,
    "json-validator": json_validator,
    "json-viewer": json_viewer,
    "json-sort-keys": json_sort_keys,
    "json-flatten": json_flatten,
    "json-unflatten": json_unflatten,
    "json-escape": json_escape,
    "json-unescape": json_unescape,
    "json-diff": json_diff,
    "json-path": json_path,
    "base64": base64_encode,
    "base64-decode": base64_decode,
    "base32-encoder": base32_encoder,
    "url-encoder": url_encoder,
    "url-decoder": url_decoder,
    "url-parser": url_parser,
    "url-cleaner": url_cleaner,
    "html-entities": html_entities,
    "html-decode": html_decode,
    "hex-encoder": hex_encoder,
    "hex-decoder": hex_decoder,
    "binary-converter": _single_base_converter(2, "Decimal"),
    "octal-converter": _single_base_converter(8, "Decimal"),
    "number-base-converter": number_base_converter,
    "ascii-converter": ascii_converter,
    "rot13": rot13,
    "unicode-converter": unicode_converter,
    "unicode-inspector": unicode_inspector,
    "uuid-generator": uuid_generator,
    "nanoid-generator": nanoid_generator,
    "regex-tester": regex_tester,
    "regex-escape": regex_escape,
    "regex-match-extractor": regex_match_extractor,
    "regex-splitter": regex_splitter,
    "diff-checker": diff_checker,
    "text-diff": text_diff,
    "semver-parser": semver_parser,
    "semver-calculator": semver_calculator,
    "git-branch-name": git_branch_name,
    "conventional-commit": conventional_commit,
    "gitignore-generator": gitignore_generator,
    "github-url-parser": github_url_parser,
    "cron-helper": cron_helper,
    "http-status": http_status,
    "mime-lookup": mime_lookup,
    "query-string-parser": query_string_parser,
    "query-string-builder": query_string_builder,
    "user-agent": user_agent,
    "curl-converter": curl_converter,
}
