"""Number formatting (en-IN lakh/crore + USD) and view-model builders.

Every calculator returns a JSON-serialisable "view model" made with the helpers here so the
browser runtime can stay completely generic.
"""


# --------------------------------------------------------------------------- #
# numeric helpers
# --------------------------------------------------------------------------- #
def numval(v, default=0.0):
    """Coerce an input to float, returning ``default`` when it is not finite."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def clamp(v, lo, hi):
    return min(hi, max(lo, v))


def safe(fn, *args, **kwargs):
    """Call ``fn`` and swallow errors, returning ``None`` on failure (used by charts/optional bits)."""
    try:
        return fn(*args, **kwargs)
    except Exception:  # noqa: BLE001 - defensive: a bad optional figure must not break the page
        return None


def _indian_group(value, decimals=0):
    s = "{:.{d}f}".format(value, d=decimals)
    neg = s.startswith("-")
    if neg:
        s = s[1:]
    intpart, _, dec = s.partition(".")
    if len(intpart) > 3:
        last3 = intpart[-3:]
        rest = intpart[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        intpart = ",".join(groups + [last3])
    out = intpart + ("." + dec if dec else "")
    return ("-" + out) if neg else out


def _symbol(currency):
    return "$" if (currency or "INR") == "USD" else "₹"


def money(v, decimals=0, currency="INR"):
    x = numval(v, None)
    if x is None:
        return "—"
    sign = "-" if x < 0 else ""
    a = abs(x)
    if (currency or "INR") == "USD":
        body = "{:,.{d}f}".format(a, d=decimals)
    else:
        body = _indian_group(a, decimals)
    return "{}{}{}".format(sign, _symbol(currency), body)


def money2(v, currency="INR"):
    return money(v, 2, currency)


def short(v, currency="INR"):
    """Compact display: 1.99 Cr / 68.7 L / 12.5 K (INR) or 1.99M / 12.5K (USD)."""
    x = numval(v, None)
    if x is None:
        return "—"
    a = abs(x)
    sign = "-" if x < 0 else ""
    sym = _symbol(currency)
    if (currency or "INR") == "USD":
        if a >= 1e9:
            return "{}{}{:.2f}B".format(sign, sym, a / 1e9)
        if a >= 1e6:
            return "{}{}{:.2f}M".format(sign, sym, a / 1e6)
        if a >= 1e3:
            return "{}{}{:.1f}K".format(sign, sym, a / 1e3)
        return sign + sym + "{:,.0f}".format(a)
    if a >= 1e7:
        return "{}{}{:.2f} Cr".format(sign, sym, a / 1e7)
    if a >= 1e5:
        return "{}{}{:.2f} L".format(sign, sym, a / 1e5)
    if a >= 1e3:
        return "{}{}{:.1f} K".format(sign, sym, a / 1e3)
    return sign + sym + _indian_group(a)


def num(v, decimals=2):
    x = numval(v, None)
    if x is None:
        return "—"
    return _indian_group(x, decimals)


def num0(v):
    x = numval(v, None)
    if x is None:
        return "—"
    return _indian_group(x, 0)


def int_(v):
    x = numval(v, None)
    if x is None:
        return "—"
    return _indian_group(round(x), 0)


def pct(v, decimals=2):
    x = numval(v, None)
    if x is None:
        return "—"
    return "{}%".format(_indian_group(x, decimals))


def ratio(v, decimals=2):
    """e.g. 2.89 -> "2.89x"."""
    x = numval(v, None)
    if x is None:
        return "—"
    return "{}x".format(_indian_group(x, decimals))


# --------------------------------------------------------------------------- #
# view-model builders
# --------------------------------------------------------------------------- #
def summary(label, value, sub="", currency="INR", kind="currency"):
    display = _display(value, kind, currency)
    return {"label": label, "value": display, "sub": sub}


def card(label, value, sub="", currency="INR", kind="currency", tone=None, pct=None):
    return {
        "label": label,
        "value": _display(value, kind, currency),
        "sub": sub,
        "tone": tone,
        "pct": pct,
    }


def stat(label, value, sub="", currency="INR", kind="text"):
    return {"label": label, "value": _display(value, kind, currency), "sub": sub}


def _display(value, kind, currency):
    if kind == "text":
        return value
    if kind == "currency":
        return money(value, 0, currency)
    if kind == "currency2":
        return money(value, 2, currency)
    if kind == "short":
        return short(value, currency)
    if kind == "percent":
        return pct(value, 2)
    if kind == "int":
        return int_(value)
    if kind == "num":
        return num(value, 2)
    return "" if value is None else str(value)


def chart(chart_type, labels, datasets, currency=False, title=None, x_label=None, y_label=None):
    return {
        "type": chart_type,
        "labels": labels,
        "datasets": datasets,
        "currency": currency,
        "title": title,
        "xLabel": x_label,
        "yLabel": y_label,
    }


def table(columns, rows, title=None, align=None):
    return {"columns": columns, "rows": rows, "title": title, "align": align or []}


def milestone(label, sub="", pct=None, reached=True):
    return {"label": label, "sub": sub, "pct": pct, "reached": reached}


def note(text):
    return text
