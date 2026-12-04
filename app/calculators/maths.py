"""Maths calculators: graphing, geometry, calculus, matrices, probability and simulations.

Every engine evaluates user formulas in a *restricted* namespace: ``__builtins__`` is
emptied and only an allow-list of ``math`` functions is exposed. There is no way to reach
file/OS/attribute machinery from a formula string.
"""
import math
import re
import random as _random

from ..engine import format as f

# --------------------------------------------------------------------------- #
# restricted formula evaluation
# --------------------------------------------------------------------------- #
_SAFE = (
    "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh",
    "sqrt", "log", "log10", "exp", "floor", "ceil", "fabs", "degrees",
    "radians", "atan2", "hypot", "factorial", "gamma", "pi", "e",
)


def _namespace():
    ns = {"__builtins__": {}}
    for name in _SAFE:
        ns[name] = getattr(math, name, None)
    ns.update({"abs": abs, "round": round, "min": min, "max": max, "pow": pow})
    return ns


def _clean_expr(expr):
    expr = (expr or "").strip()
    if not expr:
        return ""
    expr = expr.replace("^", "**")
    low = expr.lower()
    for pre in ("y=", "z=", "f(x)=", "f(y)=", "f="):
        if low.startswith(pre):
            return expr[len(pre):]
    return expr


def _compile(expr):
    cleaned = _clean_expr(expr)
    if not cleaned:
        return None
    try:
        return compile(cleaned, "<formula>", "eval")
    except SyntaxError:
        return None


def _eval(code, **vars_):
    if code is None:
        return None
    ns = _namespace()
    ns.update(vars_)
    try:
        val = eval(code, ns)  # noqa: S307 - restricted namespace, __builtins__ emptied
    except Exception:  # noqa: BLE001 - any bad formula yields no point
        return None
    try:
        val = float(val)
    except (TypeError, ValueError):
        return None
    if val != val or val in (float("inf"), float("-inf")):
        return None
    return val


def _round_or_none(v, nd=4):
    return None if v is None else round(v, nd)


def _sample(code, xmin, xmax, n, var="x", nd=4):
    """Sample f over [xmin, xmax]; invalid points become None."""
    n = max(int(n), 2)
    step = (xmax - xmin) / (n - 1)
    labels, data = [], []
    for i in range(n):
        x = xmin + i * step
        labels.append(str(round(x, 3)))
        data.append(_round_or_none(_eval(code, **{var: x}), nd))
    return labels, data


def _central_diff(code, x, h=None):
    if h is None:
        h = 1e-5 * max(1.0, abs(x))
    f1 = _eval(code, x=x + h)
    f2 = _eval(code, x=x - h)
    if f1 is None or f2 is None:
        return None
    return (f1 - f2) / (2 * h)


def _trapezoid(code, a, b, n=1000):
    if a == b:
        return 0.0
    n = max(int(n), 2)
    h = (b - a) / n
    total = 0.0
    for i in range(n + 1):
        y = _eval(code, x=a + i * h)
        if y is None:
            return None
        total += y * (0.5 if i in (0, n) else 1.0)
    return total * h


# --------------------------------------------------------------------------- #
# small linear-algebra helpers
# --------------------------------------------------------------------------- #
def _det(m):
    n = len(m)
    if n == 1:
        return m[0][0]
    if n == 2:
        return m[0][0] * m[1][1] - m[0][1] * m[1][0]
    total = 0.0
    for c in range(n):
        sub = [row[:c] + row[c + 1:] for row in m[1:]]
        total += ((-1) ** c) * m[0][c] * _det(sub)
    return total


def _inverse(m):
    n = len(m)
    aug = [list(row) + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(m)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-12:
            return None
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [v / pv for v in aug[col]]
        for r in range(n):
            if r != col and abs(aug[r][col]) > 1e-15:
                fac = aug[r][col]
                aug[r] = [a - fac * b for a, b in zip(aug[r], aug[col])]
    return [row[n:] for row in aug]


def _matmul(a, b):
    n, m, p = len(a), len(b), len(b[0])
    out = [[0.0] * p for _ in range(n)]
    for i in range(n):
        for j in range(p):
            out[i][j] = sum(a[i][k] * b[k][j] for k in range(m))
    return out


def _mat_table(m):
    return f.table(["—"] + ["Col {}".format(j + 1) for j in range(len(m[0]))],
                   [["Row {}".format(i + 1)] + [f.num(v, 4) for v in row] for i, row in enumerate(m)],
                   "Matrix")


def _parse_matrix(text, n):
    nums = re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", text or "")
    try:
        vals = [float(x) for x in nums]
    except ValueError:
        return None
    if len(vals) < n * n:
        return None
    vals = vals[:n * n]
    return [vals[i * n:(i + 1) * n] for i in range(n)]


def _fmt_matrix(m, nd=4):
    return "; ".join(", ".join(f.num(v, nd) for v in row) for row in m)


# --------------------------------------------------------------------------- #
# 1. formula visualiser
# --------------------------------------------------------------------------- #
def formula_visualiser(inputs, schema):
    expr = inputs.get("formula", "x^2")
    code = _compile(expr)
    xmin = f.numval(inputs.get("xmin"), -10.0)
    xmax = f.numval(inputs.get("xmax"), 10.0)
    if xmax <= xmin:
        xmax = xmin + 1.0
    n = int(f.numval(inputs.get("points"), 80))
    labels, data = _sample(code, xmin, xmax, n)
    valid = [v for v in data if v is not None]
    show_d = bool(inputs.get("show_derivative"))
    datasets = [{"label": "f(x) = {}".format(_clean_expr(expr) or "—"), "data": data, "fill": True}]
    if show_d:
        d = [_round_or_none(_central_diff(code, xmin + i * (xmax - xmin) / (n - 1))) for i in range(n)]
        datasets.append({"label": "f'(x)", "data": d, "dashed": True})
    rows = [[labels[i], f.num(data[i], 4), f.num(datasets[1]["data"][i], 4) if show_d else ""]
            for i in range(0, n, max(1, n // 20))]
    return {
        "summary": f.summary("Maximum on [xmin, xmax]", max(valid) if valid else None,
                             "sampled at {} points".format(n), kind="num"),
        "cards": [
            f.card("Minimum", min(valid) if valid else None, "on the interval", kind="num"),
            f.card("Maximum", max(valid) if valid else None, "on the interval", kind="num"),
            f.card("f(0)", _eval(code, x=0.0), "value at x = 0", kind="num"),
        ],
        "stats": [
            f.stat("Formula", "f(x) = {}".format(_clean_expr(expr) or "—")),
            f.stat("Sampled points", f.int_(n)),
        ],
        "chart": f.chart("line", labels, datasets, False, "Graph of f(x)", "x", "f(x)"),
        "tables": {"samples": f.table(["x", "f(x)", "f'(x)"], rows, "Sample points")},
    }


# --------------------------------------------------------------------------- #
# 2. graphing calculator
# --------------------------------------------------------------------------- #
def graphing_calculator(inputs, schema):
    e1 = inputs.get("formula1", "sin(x)")
    e2 = inputs.get("formula2", "")
    c1, c2 = _compile(e1), _compile(e2)
    xmin = f.numval(inputs.get("xmin"), -6.2832)
    xmax = f.numval(inputs.get("xmax"), 6.2832)
    if xmax <= xmin:
        xmax = xmin + 1.0
    n = int(f.numval(inputs.get("points"), 120))
    labels, d1 = _sample(c1, xmin, xmax, n)
    _, d2 = _sample(c2, xmin, xmax, n) if c2 else (labels, [])
    datasets = [{"label": "y = {}".format(_clean_expr(e1) or "—"), "data": d1, "fill": True}]
    if c2:
        datasets.append({"label": "y = {}".format(_clean_expr(e2)), "data": d2, "dashed": True})
    v1 = [v for v in d1 if v is not None]
    return {
        "summary": f.summary("Value of function 1 at x = 0", _eval(c1, x=0.0), "on the plotted range", kind="num"),
        "cards": [
            f.card("Function 1 min", min(v1) if v1 else None, "", kind="num"),
            f.card("Function 1 max", max(v1) if v1 else None, "", kind="num"),
            f.card("Zeros in range", f.int_(sum(1 for i in range(1, n) if d1[i] is not None and d1[i - 1] is not None and d1[i] * d1[i - 1] < 0)), "sign changes"),
        ],
        "stats": [
            f.stat("Functions plotted", f.int_(2 if c2 else 1)),
            f.stat("Range", "[{}, {}]".format(f.num(xmin, 3), f.num(xmax, 3))),
        ],
        "chart": f.chart("line", labels, datasets, False, "Function graph", "x", "y"),
        "tables": {"samples": f.table(["x", "f1(x)", "f2(x)"],
                                      [[labels[i], f.num(d1[i], 4), f.num(d2[i], 4) if c2 else ""] for i in range(0, n, max(1, n // 20))],
                                      "Sample points")},
    }


# --------------------------------------------------------------------------- #
# 3. trigonometry calculator
# --------------------------------------------------------------------------- #
def trigonometry_calculator(inputs, schema):
    angle = f.numval(inputs.get("angle"), 30.0)
    unit = inputs.get("unit", "deg")
    rad = math.radians(angle) if unit == "deg" else angle
    s, c = math.sin(rad), math.cos(rad)
    t = None if abs(c) < 1e-12 else s / c

    def inv(fn, v):
        if v is None or abs(v) < 1e-12:
            return None
        return fn(v)

    key_angles = [0, 30, 45, 60, 90, 120, 135, 150, 180, 270, 360]
    tr = []
    for d in key_angles:
        r = math.radians(d)
        ct = math.cos(r)
        tr.append([str(d) + "\u00b0", f.num(math.sin(r), 4), f.num(ct, 4),
                   "undefined" if abs(ct) < 1e-12 else f.num(math.tan(r), 4)])
    labels = [str(d) for d in range(0, 361, 15)]
    sin_data = [round(math.sin(math.radians(d)), 4) for d in range(0, 361, 15)]
    cos_data = [round(math.cos(math.radians(d)), 4) for d in range(0, 361, 15)]
    return {
        "summary": f.summary("sin({})".format(f.num(angle, 4)), s, "angle in {}".format("degrees" if unit == "deg" else "radians"), kind="num"),
        "cards": [
            f.card("sin", s, "", kind="num"),
            f.card("cos", c, "", kind="num"),
            f.card("tan", t, "undefined at 90\u00b0 + n\u00b7180\u00b0", kind="num"),
        ],
        "stats": [
            f.stat("cosec", f.num(inv(lambda v: 1 / v, s), 4)),
            f.stat("sec", f.num(inv(lambda v: 1 / v, c), 4)),
            f.stat("cot", f.num(inv(lambda v: 1 / v, t), 4)),
            f.stat("Angle in radians", f.num(rad, 4)),
        ],
        "chart": f.chart("line", labels,
                         [{"label": "sin x", "data": sin_data, "fill": True},
                          {"label": "cos x", "data": cos_data, "dashed": True}],
                         False, "Sine and cosine", "degrees", "value"),
        "tables": {"values": f.table(["Angle", "sin", "cos", "tan"], tr, "Standard angles")},
    }


# --------------------------------------------------------------------------- #
# 4. triangle calculator
# --------------------------------------------------------------------------- #
def _angle_from_cos(v):
    return math.degrees(math.acos(max(-1.0, min(1.0, v))))


def triangle_calculator(inputs, schema):
    mode = inputs.get("mode", "sss")
    a = f.numval(inputs.get("a"), 3.0)
    b = f.numval(inputs.get("b"), 4.0)
    c = f.numval(inputs.get("c"), 5.0)
    A = f.numval(inputs.get("A"), 0.0)
    B = f.numval(inputs.get("B"), 0.0)
    C = f.numval(inputs.get("C"), 0.0)
    valid = True
    note = ""

    if mode == "sss":
        if a + b <= c or a + c <= b or b + c <= a:
            valid, note = False, "Sides do not form a triangle."
        else:
            A = _angle_from_cos((b * b + c * c - a * a) / (2 * b * c))
            B = _angle_from_cos((a * a + c * c - b * b) / (2 * a * c))
            C = 180.0 - A - B
    elif mode == "sas":
        if C <= 0 or C >= 180:
            valid, note = False, "Included angle C must be between 0 and 180 degrees."
        else:
            c = math.sqrt(max(a * a + b * b - 2 * a * b * math.cos(math.radians(C)), 0.0))
            A = _angle_from_cos((b * b + c * c - a * a) / (2 * b * c)) if c else 0.0
            B = 180.0 - A - C
    else:  # asa
        if A + B >= 180 or A <= 0 or B <= 0:
            valid, note = False, "Angles A and B must be positive and sum to less than 180 degrees."
        else:
            C = 180.0 - A - B
            sC = math.sin(math.radians(C))
            sA = math.sin(math.radians(A))
            sB = math.sin(math.radians(B))
            if abs(sC) < 1e-12:
                valid, note = False, "Degenerate triangle."
            else:
                a = c * sA / sC
                b = c * sB / sC

    if not valid:
        return {
            "summary": f.summary("Invalid triangle", "—", note, kind="text"),
            "cards": [f.card("Check inputs", "—", note, kind="text")],
        }

    s = (a + b + c) / 2.0
    area = math.sqrt(max(s * (s - a) * (s - b) * (s - c), 0.0))
    sides = sorted([a, b, c])

    def close(x, y, tol=1e-4):
        return abs(x - y) <= tol * max(1.0, abs(y))

    if close(sides[0], sides[2]):
        ttype = "Equilateral"
    elif close(sides[0], sides[1]) or close(sides[1], sides[2]):
        ttype = "Isosceles"
    elif close(sides[0] ** 2 + sides[1] ** 2, sides[2] ** 2, 1e-6):
        ttype = "Right-angled"
    else:
        ttype = "Scalene"

    return {
        "summary": f.summary("Area", area, "{} triangle".format(ttype.lower()), kind="num"),
        "cards": [
            f.card("Perimeter", a + b + c, "a + b + c", kind="num"),
            f.card("Area", area, "Heron's formula", kind="num"),
            f.card("Type", ttype, "classified by sides/angles", kind="text"),
        ],
        "stats": [
            f.stat("Angle A", f.pct(A, 2).replace("%", "\u00b0")),
            f.stat("Angle B", f.pct(B, 2).replace("%", "\u00b0")),
            f.stat("Angle C", f.pct(C, 2).replace("%", "\u00b0")),
        ],
        "tables": {"sides": f.table(["Element", "Value"],
                                    [["Side a", f.num(a, 4)], ["Side b", f.num(b, 4)], ["Side c", f.num(c, 4)],
                                     ["Angle A", f.num(A, 3) + "\u00b0"], ["Angle B", f.num(B, 3) + "\u00b0"],
                                     ["Angle C", f.num(C, 3) + "\u00b0"], ["Area", f.num(area, 4)]],
                                    "Solved triangle")},
    }


# --------------------------------------------------------------------------- #
# 5. circle calculator
# --------------------------------------------------------------------------- #
def circle_calculator(inputs, schema):
    mode = inputs.get("mode", "radius")
    v = f.numval(inputs.get("value"), 5.0)
    if mode == "diameter":
        r = v / 2.0
    elif mode == "circumference":
        r = v / (2.0 * math.pi)
    elif mode == "area":
        r = math.sqrt(max(v, 0.0) / math.pi)
    else:
        r = v
    r = max(r, 0.0)
    area = math.pi * r * r
    circ = 2.0 * math.pi * r
    diam = 2.0 * r
    return {
        "summary": f.summary("Area of the circle", area, "radius r = {}".format(f.num(r, 4)), kind="num"),
        "cards": [
            f.card("Radius", r, "", kind="num"),
            f.card("Diameter", diam, "2r", kind="num"),
            f.card("Circumference", circ, "2\u03c0r", kind="num"),
            f.card("Area", area, "\u03c0r\u00b2", kind="num"),
        ],
        "stats": [
            f.stat("Input mode", str(mode).title()),
            f.stat("Area / Circumference", f.num(area / circ if circ else 0, 4), "= r / 2"),
        ],
        "tables": {"values": f.table(["Quantity", "Formula", "Value"],
                                     [["Radius", "r", f.num(r, 4)], ["Diameter", "2r", f.num(diam, 4)],
                                      ["Circumference", "2\u03c0r", f.num(circ, 4)], ["Area", "\u03c0r\u00b2", f.num(area, 4)]],
                                     "Circle measurements")},
    }


# --------------------------------------------------------------------------- #
# 6. calculus calculator
# --------------------------------------------------------------------------- #
def calculus_calculator(inputs, schema):
    expr = inputs.get("formula", "x^2")
    code = _compile(expr)
    x0 = f.numval(inputs.get("x"), 2.0)
    a = f.numval(inputs.get("a"), 0.0)
    b = f.numval(inputs.get("b"), 3.0)
    n = int(f.numval(inputs.get("points"), 60))
    d1 = _central_diff(code, x0)
    d2 = None
    if d1 is not None:
        h = 1e-4 * max(1.0, abs(x0))
        f1 = _eval(code, x=x0 + h)
        fm = _eval(code, x=x0)
        f0 = _eval(code, x=x0 - h)
        if None not in (f1, fm, f0):
            d2 = (f1 - 2 * fm + f0) / (h * h)
    integral = _trapezoid(code, a, b, 1000)

    xmin = min(a, x0) - 2.0
    xmax = max(b, x0) + 2.0
    labels, data = _sample(code, xmin, xmax, n)
    ddata = [_round_or_none(_central_diff(code, xmin + i * (xmax - xmin) / (n - 1))) for i in range(n)]
    return {
        "summary": f.summary("f'({})".format(f.num(x0, 4)), d1, "numeric central difference", kind="num"),
        "cards": [
            f.card("f({})".format(f.num(x0, 4)), _eval(code, x=x0), "", kind="num"),
            f.card("f'({})".format(f.num(x0, 4)), d1, "first derivative", kind="num"),
            f.card("f''({})".format(f.num(x0, 4)), d2, "second derivative", kind="num"),
            f.card("\u222b from {} to {}".format(f.num(a, 3), f.num(b, 3)), integral, "trapezoidal rule", kind="num"),
        ],
        "stats": [
            f.stat("Formula", "f(x) = {}".format(_clean_expr(expr) or "—")),
            f.stat("Evaluation point", f.num(x0, 4)),
        ],
        "chart": f.chart("line", labels,
                         [{"label": "f(x)", "data": data, "fill": True},
                          {"label": "f'(x)", "data": ddata, "dashed": True}],
                         False, "Function and derivative", "x", "y"),
        "tables": {"samples": f.table(["x", "f(x)", "f'(x)"],
                                      [[labels[i], f.num(data[i], 4), f.num(ddata[i], 4)] for i in range(0, n, max(1, n // 20))],
                                      "Numerical samples")},
    }


# --------------------------------------------------------------------------- #
# 7. 3D graph calculator
# --------------------------------------------------------------------------- #
def graph_3d_calculator(inputs, schema):
    expr = inputs.get("formula", "sin(x)*cos(y)")
    code = _compile(expr)
    xmin = f.numval(inputs.get("xmin"), -3.0)
    xmax = f.numval(inputs.get("xmax"), 3.0)
    ymin = f.numval(inputs.get("ymin"), -3.0)
    ymax = f.numval(inputs.get("ymax"), 3.0)
    lines = max(int(f.numval(inputs.get("lines"), 5)), 1)
    xn = max(int(f.numval(inputs.get("points"), 25)), 2)
    if xmax <= xmin:
        xmax = xmin + 1.0
    if ymax <= ymin:
        ymax = ymin + 1.0
    labels = [str(round(xmin + i * (xmax - xmin) / (xn - 1), 3)) for i in range(xn)]
    datasets = []
    zmin, zmax = None, None
    grid_rows = []
    for k in range(lines):
        y = ymin + k * (ymax - ymin) / (lines - 1 if lines > 1 else 1)
        data = []
        for i in range(xn):
            x = xmin + i * (xmax - xmin) / (xn - 1)
            z = _eval(code, x=x, y=y)
            data.append(_round_or_none(z, 4))
            if z is not None:
                zmin = z if zmin is None else min(zmin, z)
                zmax = z if zmax is None else max(zmax, z)
        datasets.append({"label": "y = {}".format(f.num(y, 2)), "data": data})
        grid_rows.append(["y = {}".format(f.num(y, 2))] + [f.num(v, 3) for v in data])
    return {
        "summary": f.summary("Peak surface value", zmax, "z = {}".format(_clean_expr(expr) or "—"), kind="num"),
        "cards": [
            f.card("Minimum z", zmin, "sampled grid", kind="num"),
            f.card("Maximum z", zmax, "sampled grid", kind="num"),
            f.card("Y slices", f.int_(lines), "shown as separate lines", kind="text"),
        ],
        "stats": [f.stat("Function", "z = {}".format(_clean_expr(expr) or "—"))],
        "chart": f.chart("line", labels, datasets, False, "3D surface cross-sections", "x", "z"),
        "tables": {"grid": f.table(["y \\ x"] + labels, grid_rows, "Surface sample grid")},
    }


# --------------------------------------------------------------------------- #
# 8. simultaneous equations
# --------------------------------------------------------------------------- #
def simultaneous_equations(inputs, schema):
    mode = str(inputs.get("mode", "2"))
    a1, b1 = f.numval(inputs.get("a1"), 2.0), f.numval(inputs.get("b1"), 3.0)
    a2, b2 = f.numval(inputs.get("a2"), 4.0), f.numval(inputs.get("b2"), -1.0)
    d1, d2 = f.numval(inputs.get("d1"), 13.0), f.numval(inputs.get("d2"), 5.0)

    if mode == "3":
        c1, c2 = f.numval(inputs.get("c1"), 1.0), f.numval(inputs.get("c2"), 1.0)
        a3, b3, c3 = f.numval(inputs.get("a3"), 1.0), f.numval(inputs.get("b3"), 0.0), f.numval(inputs.get("c3"), 1.0)
        d3 = f.numval(inputs.get("d3"), 3.0)
        M = [[a1, b1, c1], [a2, b2, c2], [a3, b3, c3]]
        D = _det(M)
        if abs(D) < 1e-12:
            return {"summary": f.summary("No unique solution", "—", "The system is singular (parallel or dependent).", kind="text"),
                    "cards": [f.card("Determinant", 0.0, "system has no unique solution", kind="num")]}
        Dx = _det([[d1, b1, c1], [d2, b2, c2], [d3, b3, c3]])
        Dy = _det([[a1, d1, c1], [a2, d2, c2], [a3, d3, c3]])
        Dz = _det([[a1, b1, d1], [a2, b2, d2], [a3, b3, d3]])
        x, y, z = Dx / D, Dy / D, Dz / D
        rows = [["x", f.num(x, 4)], ["y", f.num(y, 4)], ["z", f.num(z, 4)]]
        eqs = f.table(["Equation"],
                      [["{}x + {}y + {}z = {}".format(f.num(a1, 3), f.num(b1, 3), f.num(c1, 3), f.num(d1, 3))],
                       ["{}x + {}y + {}z = {}".format(f.num(a2, 3), f.num(b2, 3), f.num(c2, 3), f.num(d2, 3))],
                       ["{}x + {}y + {}z = {}".format(f.num(a3, 3), f.num(b3, 3), f.num(c3, 3), f.num(d3, 3))]],
                      "System")
        return {
            "summary": f.summary("Solution (x, y, z)", "x = {}, y = {}, z = {}".format(f.num(x, 4), f.num(y, 4), f.num(z, 4)),
                                 "solved with Cramer's rule", kind="text"),
            "cards": [f.card("x", x, "", kind="num"), f.card("y", y, "", kind="num"), f.card("z", z, "", kind="num")],
            "stats": [f.stat("Determinant", f.num(D, 4))],
            "tables": {"solution": f.table(["Variable", "Value"], rows, "Solution"), "system": eqs},
        }

    D = a1 * b2 - a2 * b1
    if abs(D) < 1e-12:
        return {"summary": f.summary("No unique solution", "—", "The two lines are parallel or coincident.", kind="text"),
                "cards": [f.card("Determinant", 0.0, "no unique intersection", kind="num")]}
    x = (d1 * b2 - d2 * b1) / D
    y = (a1 * d2 - a2 * d1) / D
    return {
        "summary": f.summary("Solution (x, y)", "x = {}, y = {}".format(f.num(x, 4), f.num(y, 4)),
                             "solved with Cramer's rule", kind="text"),
        "cards": [f.card("x", x, "", kind="num"), f.card("y", y, "", kind="num"), f.card("Determinant", D, "non-zero", kind="num")],
        "tables": {
            "solution": f.table(["Variable", "Value"], [["x", f.num(x, 4)], ["y", f.num(y, 4)]], "Solution"),
            "system": f.table(["Equation"],
                              [["{}x + {}y = {}".format(f.num(a1, 3), f.num(b1, 3), f.num(d1, 3))],
                               ["{}x + {}y = {}".format(f.num(a2, 3), f.num(b2, 3), f.num(d2, 3))]], "System"),
        },
    }


# --------------------------------------------------------------------------- #
# 9. matrix calculator
# --------------------------------------------------------------------------- #
def matrix_calculator(inputs, schema):
    n = 3 if str(inputs.get("size", "2")) == "3" else 2
    op = inputs.get("operation", "determinant")
    A = _parse_matrix(inputs.get("matrix_a"), n)
    B = _parse_matrix(inputs.get("matrix_b"), n)
    if A is None:
        return {"summary": f.summary("Invalid matrix A", "—", "Enter {} numbers, comma or space separated.".format(n * n), kind="text"),
                "cards": [f.card("Matrix A", "—", "needs {} values".format(n * n), kind="text")]}
    cards = []
    tables = {"matrix_a": _mat_table(A)}
    summary = None
    if op == "determinant":
        det = _det(A)
        summary = f.summary("Determinant of A", det, "{}x{} matrix".format(n, n), kind="num")
        cards = [f.card("Determinant", det, "det(A)", kind="num"),
                 f.card("Singular?", "Yes" if abs(det) < 1e-12 else "No", "|det| < 1e-12", kind="text")]
    elif op == "inverse":
        inv = _inverse(A)
        if inv is None:
            summary = f.summary("Inverse does not exist", "—", "det(A) = 0", kind="text")
            cards = [f.card("Determinant", _det(A), "zero — not invertible", kind="num")]
        else:
            summary = f.summary("Inverse of A", _fmt_matrix(inv), "A\u207b\u00b9", kind="text")
            cards = [f.card("Determinant", _det(A), "non-zero", kind="num")]
            tables["result"] = _mat_table(inv)
    elif op == "transpose":
        T = [[A[i][j] for i in range(n)] for j in range(n)]
        summary = f.summary("Transpose of A", _fmt_matrix(T), "A\u1d40", kind="text")
        tables["result"] = _mat_table(T)
    else:  # multiply / add
        if B is None:
            return {"summary": f.summary("Invalid matrix B", "—", "Enter {} numbers for matrix B.".format(n * n), kind="text"),
                    "cards": [f.card("Matrix B", "—", "needs {} values".format(n * n), kind="text")]}
        tables["matrix_b"] = _mat_table(B)
        if op == "add":
            R = [[A[i][j] + B[i][j] for j in range(n)] for i in range(n)]
            summary = f.summary("A + B", _fmt_matrix(R), "{}x{} sum".format(n, n), kind="text")
        else:
            R = _matmul(A, B)
            summary = f.summary("A \u00d7 B", _fmt_matrix(R), "{}x{} product".format(n, n), kind="text")
        tables["result"] = _mat_table(R)
    return {"summary": summary, "cards": cards, "tables": tables}


# --------------------------------------------------------------------------- #
# 10. probability calculator
# --------------------------------------------------------------------------- #
def _ncr(n, r):
    if r < 0 or n < 0 or r > n:
        return 0
    return math.factorial(n) // (math.factorial(r) * math.factorial(n - r))


def _npr(n, r):
    if r < 0 or n < 0 or r > n:
        return 0
    return math.factorial(n) // math.factorial(n - r)


def probability_calculator(inputs, schema):
    n = int(f.numval(inputs.get("n"), 10))
    r = int(f.numval(inputs.get("r"), 3))
    p = f.numval(inputs.get("p"), 0.5)
    p = min(max(p, 0.0), 1.0)
    k = int(f.numval(inputs.get("k"), 5))
    n = max(n, 0)
    ncr = _ncr(n, r)
    npr = _npr(n, r)

    def binom(kk):
        if kk < 0 or kk > n:
            return 0.0
        return _ncr(n, kk) * (p ** kk) * ((1 - p) ** (n - kk))

    pk = binom(k)
    cumulative = sum(binom(i) for i in range(0, k + 1))
    rows = []
    for i in range(0, n + 1):
        rows.append([str(i), f.num(binom(i), 6)])
    labels = [str(i) for i in range(0, n + 1)]
    dist = [round(binom(i), 6) for i in range(0, n + 1)]
    return {
        "summary": f.summary("P(X = {})".format(k), pk, "Binomial, n = {}, p = {}".format(n, f.num(p, 4)), kind="num"),
        "cards": [
            f.card("nCr ({}C{})".format(n, r), ncr, "combinations", kind="num"),
            f.card("nPr ({}P{})".format(n, r), npr, "permutations", kind="num"),
            f.card("P(X = {})".format(k), pk, "exact binomial probability", kind="num"),
            f.card("P(X \u2264 {})".format(k), cumulative, "cumulative probability", kind="num"),
        ],
        "stats": [
            f.stat("Expected value np", f.num(n * p, 4)),
            f.stat("Variance np(1-p)", f.num(n * p * (1 - p), 4)),
        ],
        "chart": f.chart("line", labels, [{"label": "P(X = x)", "data": dist, "fill": True}],
                         False, "Binomial distribution", "x", "probability"),
        "tables": {"dist": f.table(["x", "P(X = x)"], rows, "Binomial distribution")},
    }


# --------------------------------------------------------------------------- #
# 11. probability lab simulator
# --------------------------------------------------------------------------- #
def probability_lab_simulator(inputs, schema):
    experiment = inputs.get("experiment", "coin")
    trials = max(int(f.numval(inputs.get("trials"), 1000)), 1)
    rng = _random.Random(20240101)
    if experiment == "dice":
        sides = max(int(f.numval(inputs.get("dice_sides"), 6)), 2)
        counts = {i: 0 for i in range(1, sides + 1)}
        for _ in range(trials):
            counts[rng.randint(1, sides)] += 1
        labels = [str(i) for i in range(1, sides + 1)]
        counts_list = [counts[i] for i in range(1, sides + 1)]
        expected = trials / float(sides)
    else:
        coins = max(int(f.numval(inputs.get("coins"), 2)), 1)
        counts = {i: 0 for i in range(0, coins + 1)}
        for _ in range(trials):
            heads = sum(1 for _ in range(coins) if rng.random() < 0.5)
            counts[heads] += 1
        labels = [str(i) for i in range(0, coins + 1)]
        counts_list = [counts[i] for i in range(0, coins + 1)]
        expected = trials * (_ncr(coins, 0) * (0.5 ** coins))  # expected per exact outcome index 0 baseline
    freqs = [round(c / float(trials) * 100.0, 3) for c in counts_list]
    rows = [[labels[i], f.int_(counts_list[i]), f.pct(freqs[i], 3)] for i in range(len(labels))]
    return {
        "summary": f.summary("Simulated trials", f.int_(trials), "{} experiment".format(experiment), kind="text"),
        "cards": [
            f.card("Most frequent", labels[counts_list.index(max(counts_list))], "outcome", kind="text"),
            f.card("Least frequent", labels[counts_list.index(min(counts_list))], "outcome", kind="text"),
            f.card("Outcomes", f.int_(len(labels)), "possible results", kind="text"),
        ],
        "stats": [f.stat("Expected per outcome", f.num(expected, 2), "theoretical mean count")],
        "chart": f.chart("line", labels,
                         [{"label": "Observed count", "data": counts_list, "fill": True}],
                         False, "Frequency of outcomes", "outcome", "count"),
        "tables": {"freq": f.table(["Outcome", "Count", "Frequency"], rows, "Observed frequencies")},
    }


# --------------------------------------------------------------------------- #
# 12. fractal explorer
# --------------------------------------------------------------------------- #
def _mandelbrot(x, y, c=None, max_iter=60):
    if c is None:
        zr, zi = 0.0, 0.0
        cr, ci = x, y
    else:
        zr, zi = x, y
        cr, ci = c
    for i in range(max_iter):
        zr2, zi2 = zr * zr, zi * zi
        if zr2 + zi2 > 4.0:
            return i
        zr, zi = zr2 - zi2 + cr, 2 * zr * zi + ci
    return max_iter


def fractal_explorer(inputs, schema):
    kind = inputs.get("fractal", "mandelbrot")
    max_iter = max(int(f.numval(inputs.get("iterations"), 60)), 5)
    n = max(int(f.numval(inputs.get("resolution"), 80)), 10)
    xmin = f.numval(inputs.get("xmin"), -2.0)
    xmax = f.numval(inputs.get("xmax"), 0.5)
    y = f.numval(inputs.get("y"), 0.0)
    cre = f.numval(inputs.get("c_real"), -0.7)
    cim = f.numval(inputs.get("c_imag"), 0.27015)
    if xmax <= xmin:
        xmax = xmin + 1.0
    labels, data = [], []
    c = (cre, cim) if kind == "julia" else None
    for i in range(n):
        x = xmin + i * (xmax - xmin) / (n - 1)
        labels.append(str(round(x, 4)))
        data.append(_mandelbrot(x, y, c, max_iter))
    inside = sum(1 for v in data if v >= max_iter)
    return {
        "summary": f.summary("Escape iterations (max)", f.int_(max(data)), "on the sampled slice y = {}".format(f.num(y, 3)), kind="text"),
        "cards": [
            f.card("Points inside set", f.int_(inside), "reached maximum iterations", kind="text"),
            f.card("Sampled points", f.int_(n), "", kind="text"),
            f.card("Fractal", kind.title(), "{} iterations".format(max_iter), kind="text"),
        ],
        "stats": [f.stat("Slice", "y = {}".format(f.num(y, 4)))],
        "chart": f.chart("line", labels, [{"label": "Escape count", "data": data, "fill": True}],
                         False, "{} escape-time slice".format(kind.title()), "real axis", "iterations"),
        "tables": {"slice": f.table(["Re(z)", "Iterations"], [[labels[i], str(data[i])] for i in range(0, n, max(1, n // 25))], "Escape-time sampling")},
    }


# --------------------------------------------------------------------------- #
# 13. epidemic / population SIR simulator
# --------------------------------------------------------------------------- #
def epidemic_population_simulator(inputs, schema):
    pop = max(f.numval(inputs.get("population"), 1000000.0), 1.0)
    i0 = min(max(f.numval(inputs.get("initial_infected"), 10.0), 1.0), pop)
    beta = max(f.numval(inputs.get("beta"), 0.3), 0.0)
    gamma = max(f.numval(inputs.get("gamma"), 0.1), 1e-9)
    days = max(int(f.numval(inputs.get("days"), 160)), 1)
    s = float(pop - i0)
    i = float(i0)
    r = 0.0
    labels, S, I, R = [], [], [], []
    peak_i, peak_day = i, 0
    rows = []
    for t in range(days):
        if i > peak_i:
            peak_i, peak_day = i, t
        labels.append(str(t))
        S.append(round(s, 2))
        I.append(round(i, 2))
        R.append(round(r, 2))
        if t % 10 == 0 or t == days - 1:
            rows.append([str(t), f.int_(round(s)), f.int_(round(i)), f.int_(round(r))])
        new_inf = beta * s * i / pop
        new_rec = gamma * i
        s -= new_inf
        i += new_inf - new_rec
        r += new_rec
        if i < 0:
            i = 0.0
    r0 = beta / gamma if gamma else 0.0
    total_infected = pop - s
    return {
        "summary": f.summary("Peak infected", f.int_(round(peak_i)), "on day {} of {}".format(peak_day, days), kind="text"),
        "cards": [
            f.card("Basic reproduction number R\u2080", r0, "beta / gamma", kind="num"),
            f.card("Peak day", f.int_(peak_day), "day of maximum infections", kind="text"),
            f.card("Total ever infected", total_infected, "cumulative cases", kind="num"),
            f.card("Final recovered", r, "end of simulation", kind="num"),
        ],
        "stats": [f.stat("Population", f.int_(pop)), f.stat("Simulation length", "{} days".format(days))],
        "chart": f.chart("line", labels,
                         [{"label": "Susceptible", "data": S},
                          {"label": "Infected", "data": I, "fill": True},
                          {"label": "Recovered", "data": R, "dashed": True}],
                         False, "SIR epidemic model", "day", "people"),
        "tables": {"series": f.table(["Day", "Susceptible", "Infected", "Recovered"], rows, "SIR trajectory")},
    }


# --------------------------------------------------------------------------- #
# engines
# --------------------------------------------------------------------------- #
ENGINES = {
    "formula-visualiser": formula_visualiser,
    "graphing-calculator": graphing_calculator,
    "trigonometry-calculator": trigonometry_calculator,
    "triangle-calculator": triangle_calculator,
    "circle-calculator": circle_calculator,
    "calculus-calculator": calculus_calculator,
    "3d-graph-calculator": graph_3d_calculator,
    "simultaneous-equations-calculator": simultaneous_equations,
    "matrix-calculator": matrix_calculator,
    "probability-calculator": probability_calculator,
    "probability-lab-simulator": probability_lab_simulator,
    "fractal-explorer": fractal_explorer,
    "epidemic-population-simulator": epidemic_population_simulator,
}


# --------------------------------------------------------------------------- #
# schemas
# --------------------------------------------------------------------------- #
SCHEMAS = [
    {
        "slug": "formula-visualiser", "engine": "formula-visualiser", "category": "maths",
        "title": "Formula Visualiser",
        "h1": "Formula Visualiser",
        "description": "Plot any formula of x instantly and inspect its values, minimum, maximum and numeric derivative.",
        "keywords": "formula visualiser, plot function, graph equation, function plotter",
        "highlights": ["Type any f(x), including sin, cos, sqrt, log and exp", "Optional numeric derivative overlay", "Sample table of values"],
        "inputs": [
            {"id": "formula", "label": "Formula f(x)", "type": "text", "default": "x^2", "help": "Use ^ for powers, e.g. x^2 + 3*x - 1."},
            {"id": "xmin", "label": "x minimum", "type": "number", "default": -10, "step": 1},
            {"id": "xmax", "label": "x maximum", "type": "number", "default": 10, "step": 1},
            {"id": "points", "label": "Sample points", "type": "number", "default": 80, "min": 2, "max": 500, "step": 1},
            {"id": "show_derivative", "label": "Overlay numeric derivative f'(x)", "type": "checkbox", "default": False},
        ],
        "related": ["graphing-calculator", "calculus-calculator", "3d-graph-calculator"],
        "content": {
            "how_it_works": ["The formula is compiled once in a restricted namespace and evaluated at evenly spaced x values over the chosen range."],
            "formula": "f'(x) \u2248 [f(x + h) \u2212 f(x \u2212 h)] \u00f7 (2h)",
            "how_to": ["Enter a function of x such as x^2, sin(x) or sqrt(x).", "Set the x-range and number of sample points.", "Enable the derivative overlay to compare slopes."],
            "faq": [
                {"q": "Which functions can I use?", "a": "sin, cos, tan, asin, acos, atan, sqrt, log, log10, exp, abs, floor, ceil, pi and e. Use ^ for powers."},
                {"q": "Why do some points disappear?", "a": "Points outside the function's domain (for example sqrt of a negative number) are skipped."},
            ],
        },
    },
    {
        "slug": "graphing-calculator", "engine": "graphing-calculator", "category": "maths",
        "title": "Graphing Calculator",
        "h1": "Graphing Calculator",
        "description": "Graph up to two functions of x on the same axes and find their zeros and extremes.",
        "keywords": "graphing calculator, plot two functions, function graph, online grapher",
        "highlights": ["Plot two functions together", "Automatic zero detection", "Adjustable range and resolution"],
        "inputs": [
            {"id": "formula1", "label": "First function y =", "type": "text", "default": "sin(x)"},
            {"id": "formula2", "label": "Second function y = (optional)", "type": "text", "default": "cos(x)"},
            {"id": "xmin", "label": "x minimum", "type": "number", "default": -6.2832, "step": 0.5},
            {"id": "xmax", "label": "x maximum", "type": "number", "default": 6.2832, "step": 0.5},
            {"id": "points", "label": "Sample points", "type": "number", "default": 120, "min": 2, "max": 800, "step": 1},
        ],
        "related": ["formula-visualiser", "trigonometry-calculator", "calculus-calculator"],
        "content": {
            "how_it_works": ["Both formulas are evaluated over the same x samples and plotted on shared axes."],
            "how_to": ["Type the first function of x.", "Optionally type a second function to compare.", "Narrow the range to zoom in on a feature."],
            "faq": [{"q": "How are zeros found?", "a": "The sign of the function is checked between consecutive samples; a sign change marks a zero."}],
        },
    },
    {
        "slug": "trigonometry-calculator", "engine": "trigonometry-calculator", "category": "maths",
        "title": "Trigonometry Calculator",
        "h1": "Trigonometry Calculator",
        "description": "Find sin, cos, tan, cosec, sec and cot for any angle in degrees or radians, with a full sine/cosine graph.",
        "keywords": "trigonometry calculator, sin cos tan, unit circle, radians degrees",
        "highlights": ["Degrees or radians", "All six trigonometric ratios", "Standard-angle value table"],
        "inputs": [
            {"id": "angle", "label": "Angle", "type": "number", "default": 30, "step": 1},
            {"id": "unit", "label": "Unit", "type": "radio", "default": "deg", "options": [{"value": "deg", "label": "Degrees"}, {"value": "rad", "label": "Radians"}]},
        ],
        "related": ["triangle-calculator", "circle-calculator", "formula-visualiser"],
        "content": {
            "how_it_works": ["The angle is converted to radians when needed, then the six standard ratios are derived from sin and cos."],
            "formula": "tan \u03b8 = sin \u03b8 \u00f7 cos \u03b8;  cosec \u03b8 = 1 \u00f7 sin \u03b8;  sec \u03b8 = 1 \u00f7 cos \u03b8",
            "how_to": ["Enter the angle and choose degrees or radians.", "Read the six ratios and the graph of sin and cos."],
            "faq": [{"q": "Why is tan 90\u00b0 undefined?", "a": "cos 90\u00b0 = 0, so the tangent (sin \u00f7 cos) is undefined at that angle."}],
        },
    },
    {
        "slug": "triangle-calculator", "engine": "triangle-calculator", "category": "maths",
        "title": "Triangle Calculator",
        "h1": "Triangle Calculator",
        "description": "Solve any triangle from SSS, SAS or ASA data using the law of sines and cosines, with area and type.",
        "keywords": "triangle calculator, sss sas asa, law of sines, law of cosines, area of triangle",
        "highlights": ["SSS, SAS and ASA modes", "Angles, sides, perimeter and area", "Automatic triangle-type classification"],
        "inputs": [
            {"id": "mode", "label": "Known data", "type": "select", "default": "sss", "options": [
                {"value": "sss", "label": "SSS \u2014 three sides"},
                {"value": "sas", "label": "SAS \u2014 two sides + included angle"},
                {"value": "asa", "label": "ASA \u2014 two angles + included side"}]},
            {"id": "a", "label": "Side a", "type": "number", "default": 3, "step": 0.1},
            {"id": "b", "label": "Side b", "type": "number", "default": 4, "step": 0.1},
            {"id": "c", "label": "Side c", "type": "number", "default": 5, "step": 0.1},
            {"id": "A", "label": "Angle A (deg)", "type": "number", "default": 36.87, "step": 0.1},
            {"id": "B", "label": "Angle B (deg)", "type": "number", "default": 53.13, "step": 0.1},
            {"id": "C", "label": "Angle C (deg)", "type": "number", "default": 90, "step": 0.1},
        ],
        "related": ["trigonometry-calculator", "circle-calculator", "formula-visualiser"],
        "content": {
            "how_it_works": ["Degrees are converted to radians internally. The law of cosines finds a missing side or angle from three known parts."],
            "formula": "c\u00b2 = a\u00b2 + b\u00b2 \u2212 2ab\u00b7cos C;   a \u00f7 sin A = b \u00f7 sin B = c \u00f7 sin C",
            "how_to": ["Choose the combination you know.", "Fill only the fields relevant to that mode.", "Read the solved sides, angles and area."],
            "faq": [{"q": "What is the area formula?", "a": "The calculator uses Heron's formula, area = \u221a[s(s\u2212a)(s\u2212b)(s\u2212c)] with s the semi-perimeter."}],
        },
    },
    {
        "slug": "circle-calculator", "engine": "circle-calculator", "category": "maths",
        "title": "Circle Calculator",
        "h1": "Circle Calculator",
        "description": "Enter a radius, diameter, circumference or area and get all the other circle measurements.",
        "keywords": "circle calculator, area of circle, circumference, diameter, radius",
        "highlights": ["Start from any single measurement", "Area, circumference and diameter", "Exact \u03c0-based formulas"],
        "inputs": [
            {"id": "mode", "label": "I know the", "type": "select", "default": "radius", "options": [
                {"value": "radius", "label": "Radius"},
                {"value": "diameter", "label": "Diameter"},
                {"value": "circumference", "label": "Circumference"},
                {"value": "area", "label": "Area"}]},
            {"id": "value", "label": "Value", "type": "number", "default": 5, "min": 0, "step": 0.1},
        ],
        "related": ["triangle-calculator", "trigonometry-calculator", "formula-visualiser"],
        "content": {
            "how_it_works": ["The chosen measurement is converted to the radius, from which every other quantity is derived."],
            "formula": "Area = \u03c0r\u00b2;   Circumference = 2\u03c0r;   Diameter = 2r",
            "how_to": ["Pick the measurement you already know.", "Enter its value.", "Read the radius, diameter, circumference and area."],
            "faq": [{"q": "What value of \u03c0 is used?", "a": "The full-precision value from Python's math library, so results are accurate to many decimal places."}],
        },
    },
    {
        "slug": "calculus-calculator", "engine": "calculus-calculator", "category": "maths",
        "title": "Calculus Calculator (Derivative & Integral)",
        "h1": "Derivative and Integral Calculator",
        "description": "Numeric first and second derivatives at a point and a definite integral over a range, with the graph of f and f'.",
        "keywords": "derivative calculator, integral calculator, calculus, trapezoidal rule, numerical differentiation",
        "highlights": ["First and second derivative at a point", "Definite integral by the trapezoidal rule", "Graph of f(x) and f'(x)"],
        "inputs": [
            {"id": "formula", "label": "Function f(x)", "type": "text", "default": "x^2"},
            {"id": "x", "label": "Evaluate derivative at x =", "type": "number", "default": 2, "step": 0.1},
            {"id": "a", "label": "Integrate from a =", "type": "number", "default": 0, "step": 0.1},
            {"id": "b", "label": "Integrate to b =", "type": "number", "default": 3, "step": 0.1},
            {"id": "points", "label": "Graph sample points", "type": "number", "default": 60, "min": 2, "max": 500, "step": 1},
        ],
        "related": ["formula-visualiser", "graphing-calculator", "3d-graph-calculator"],
        "content": {
            "how_it_works": ["The derivative uses a central difference. The integral sums trapezoids between a and b."],
            "formula": "f'(x) \u2248 [f(x+h) \u2212 f(x\u2212h)] \u00f7 2h;   \u222b\u2090\u1d47 f \u2248 \u03a3 \u00bd(f\u1d62 + f\u1d62\u208a\u2081)\u0394x",
            "how_to": ["Enter the function of x.", "Set the point for derivatives and the bounds for the integral.", "Compare f(x) with its slope on the graph."],
            "faq": [{"q": "Is this exact or numeric?", "a": "It is numeric. The central difference and trapezoidal rule converge to the exact answer as the step size shrinks."}],
        },
    },
    {
        "slug": "3d-graph-calculator", "engine": "3d-graph-calculator", "category": "maths",
        "title": "3D Graph Calculator",
        "h1": "3D Surface Graph Calculator",
        "description": "Sample a surface z = f(x, y) and view its cross-sections as line plots with a full sample grid.",
        "keywords": "3d graph calculator, surface plot, z=f(x,y), multivariable function",
        "highlights": ["Any z = f(x, y)", "Cross-section lines for several y values", "Exportable sample grid"],
        "inputs": [
            {"id": "formula", "label": "Surface z =", "type": "text", "default": "sin(x)*cos(y)"},
            {"id": "xmin", "label": "x minimum", "type": "number", "default": -3, "step": 0.5},
            {"id": "xmax", "label": "x maximum", "type": "number", "default": 3, "step": 0.5},
            {"id": "ymin", "label": "y minimum", "type": "number", "default": -3, "step": 0.5},
            {"id": "ymax", "label": "y maximum", "type": "number", "default": 3, "step": 0.5},
            {"id": "lines", "label": "Number of y slices", "type": "number", "default": 5, "min": 1, "max": 12, "step": 1},
            {"id": "points", "label": "Points per slice", "type": "number", "default": 25, "min": 2, "max": 200, "step": 1},
        ],
        "related": ["formula-visualiser", "graphing-calculator", "calculus-calculator"],
        "content": {
            "how_it_works": ["The surface is evaluated on a grid. Each fixed y becomes one line whose x values run across the domain."],
            "formula": "z = f(x, y)",
            "how_to": ["Enter a surface such as sin(x)*cos(y) or x^2 - y^2.", "Choose the x and y ranges.", "Increase y slices for a denser view."],
            "faq": [{"q": "Why line plots instead of a rotating surface?", "a": "Cross-sections render reliably in every browser and are easy to read on mobile."}],
        },
    },
    {
        "slug": "simultaneous-equations-calculator", "engine": "simultaneous-equations-calculator", "category": "maths",
        "title": "Simultaneous Equations Calculator",
        "h1": "Simultaneous Equations Solver",
        "description": "Solve systems of two or three linear equations in two or three unknowns using Cramer's rule.",
        "keywords": "simultaneous equations, linear system solver, cramer's rule, 2 variables, 3 variables",
        "highlights": ["Two and three unknowns", "Determinant-checked for a unique solution", "Shows the system and the solution"],
        "inputs": [
            {"id": "mode", "label": "Number of unknowns", "type": "radio", "default": "2", "options": [{"value": "2", "label": "2 variables"}, {"value": "3", "label": "3 variables"}]},
            {"id": "a1", "label": "Equation 1: x coefficient", "type": "number", "default": 2, "step": 0.1},
            {"id": "b1", "label": "Equation 1: y coefficient", "type": "number", "default": 3, "step": 0.1},
            {"id": "c1", "label": "Equation 1: z coefficient", "type": "number", "default": 1, "step": 0.1},
            {"id": "d1", "label": "Equation 1: constant", "type": "number", "default": 13, "step": 0.1},
            {"id": "a2", "label": "Equation 2: x coefficient", "type": "number", "default": 4, "step": 0.1},
            {"id": "b2", "label": "Equation 2: y coefficient", "type": "number", "default": -1, "step": 0.1},
            {"id": "c2", "label": "Equation 2: z coefficient", "type": "number", "default": 1, "step": 0.1},
            {"id": "d2", "label": "Equation 2: constant", "type": "number", "default": 5, "step": 0.1},
            {"id": "a3", "label": "Equation 3: x coefficient", "type": "number", "default": 1, "step": 0.1},
            {"id": "b3", "label": "Equation 3: y coefficient", "type": "number", "default": 0, "step": 0.1},
            {"id": "c3", "label": "Equation 3: z coefficient", "type": "number", "default": 1, "step": 0.1},
            {"id": "d3", "label": "Equation 3: constant", "type": "number", "default": 3, "step": 0.1},
        ],
        "related": ["matrix-calculator", "formula-visualiser", "graphing-calculator"],
        "content": {
            "how_it_works": ["Cramer's rule replaces one column of the coefficient matrix with the constants and divides by the system determinant."],
            "formula": "x = D\u2093 \u00f7 D,  y = D\u1d67 \u00f7 D,  z = D_z \u00f7 D",
            "how_to": ["Choose two or three variables.", "Enter each equation's coefficients and constant.", "A zero determinant means no unique solution."],
            "faq": [{"q": "What if the determinant is zero?", "a": "The lines or planes are parallel or dependent, so there is either no solution or infinitely many."}],
        },
    },
    {
        "slug": "matrix-calculator", "engine": "matrix-calculator", "category": "maths",
        "title": "Matrix Calculator",
        "h1": "Matrix Calculator",
        "description": "Find the determinant, inverse, transpose, sum or product of 2x2 and 3x3 matrices.",
        "keywords": "matrix calculator, determinant, inverse matrix, matrix multiplication, 2x2, 3x3",
        "highlights": ["Determinant, inverse, transpose, add, multiply", "2x2 and 3x3", "Accepts commas, spaces or semicolons"],
        "inputs": [
            {"id": "size", "label": "Matrix size", "type": "radio", "default": "2", "options": [{"value": "2", "label": "2 \u00d7 2"}, {"value": "3", "label": "3 \u00d7 3"}]},
            {"id": "operation", "label": "Operation", "type": "select", "default": "determinant", "options": [
                {"value": "determinant", "label": "Determinant of A"},
                {"value": "inverse", "label": "Inverse of A"},
                {"value": "transpose", "label": "Transpose of A"},
                {"value": "multiply", "label": "A \u00d7 B"},
                {"value": "add", "label": "A + B"}]},
            {"id": "matrix_a", "label": "Matrix A", "type": "text", "default": "1, 2; 3, 4", "help": "Row-major values, e.g. 1, 2; 3, 4"},
            {"id": "matrix_b", "label": "Matrix B (for A\u00d7B or A+B)", "type": "text", "default": "5, 6; 7, 8"},
        ],
        "related": ["simultaneous-equations-calculator", "3d-graph-calculator", "formula-visualiser"],
        "content": {
            "how_it_works": ["Values are read in row-major order. Determinants use cofactor expansion; the inverse uses Gauss-Jordan elimination."],
            "formula": "2\u00d72: det = ad \u2212 bc;  A\u207b\u00b9 = (1 \u00f7 det) \u00d7 [[d, \u2212b], [\u2212c, a]]",
            "how_to": ["Choose 2\u00d72 or 3\u00d73.", "Type row-major values for A (and B if needed).", "Pick the operation to run."],
            "faq": [{"q": "How do I enter a matrix?", "a": "List the values row by row, separated by commas or spaces; separate rows with a semicolon."}],
        },
    },
    {
        "slug": "probability-calculator", "engine": "probability-calculator", "category": "maths",
        "title": "Probability Calculator (nCr, nPr, Binomial)",
        "h1": "Probability Calculator",
        "description": "Compute combinations, permutations and binomial probabilities, with the full distribution plotted.",
        "keywords": "probability calculator, ncr, npr, binomial probability, combinations, permutations",
        "highlights": ["nCr and nPr", "Exact and cumulative binomial probability", "Full distribution chart"],
        "inputs": [
            {"id": "n", "label": "Number of trials n", "type": "number", "default": 10, "min": 0, "max": 200, "step": 1},
            {"id": "r", "label": "Choose r", "type": "number", "default": 3, "min": 0, "max": 200, "step": 1},
            {"id": "p", "label": "Probability of success p", "type": "number", "default": 0.5, "min": 0, "max": 1, "step": 0.01},
            {"id": "k", "label": "Exact successes k", "type": "number", "default": 5, "min": 0, "max": 200, "step": 1},
        ],
        "related": ["probability-lab-simulator", "fractal-explorer", "epidemic-population-simulator"],
        "content": {
            "how_it_works": ["Combinations count unordered selections; permutations count ordered ones. The binomial probability uses both the combination and the success/failure probabilities."],
            "formula": "nCr = n! \u00f7 [r!(n\u2212r)!];  P(X=k) = nCk \u00b7 p\u1d4f \u00b7 (1\u2212p)\u207f\u207b\u1d4f",
            "how_to": ["Set n and r for combinations/permutations.", "Set p and k for the binomial probability.", "Read the cumulative probability and the distribution."],
            "faq": [{"q": "What is the difference between nCr and nPr?", "a": "nCr ignores order (combinations); nPr counts order (permutations)."}],
        },
    },
    {
        "slug": "probability-lab-simulator", "engine": "probability-lab-simulator", "category": "maths",
        "title": "Probability Lab Simulator",
        "h1": "Probability Lab Simulator",
        "description": "Run virtual coin and dice experiments and compare observed frequencies with theory.",
        "keywords": "probability simulator, dice simulator, coin flip simulator, law of large numbers",
        "highlights": ["Coin and dice experiments", "Up to thousands of trials", "Observed counts and frequencies"],
        "inputs": [
            {"id": "experiment", "label": "Experiment", "type": "radio", "default": "coin", "options": [{"value": "coin", "label": "Coin flips"}, {"value": "dice", "label": "Dice rolls"}]},
            {"id": "trials", "label": "Number of trials", "type": "number", "default": 1000, "min": 1, "max": 100000, "step": 100},
            {"id": "coins", "label": "Coins per trial", "type": "number", "default": 2, "min": 1, "max": 10, "step": 1},
            {"id": "dice_sides", "label": "Dice sides", "type": "number", "default": 6, "min": 2, "max": 20, "step": 1},
        ],
        "related": ["probability-calculator", "epidemic-population-simulator", "fractal-explorer"],
        "content": {
            "how_it_works": ["A fixed pseudo-random generator runs the experiment many times and tallies how often each outcome appears."],
            "formula": "Relative frequency = count \u00f7 trials \u2192 theoretical probability",
            "how_to": ["Choose coin or dice.", "Set the number of trials.", "For coins, count how many coins are flipped per trial."],
            "faq": [{"q": "Why is the result the same every time?", "a": "The simulator uses a fixed seed so results are reproducible for teaching and comparison."}],
        },
    },
    {
        "slug": "fractal-explorer", "engine": "fractal-explorer", "category": "maths",
        "title": "Fractal Explorer (Mandelbrot & Julia)",
        "h1": "Fractal Explorer",
        "description": "Explore Mandelbrot and Julia escape-time slices and see the self-similar boundary as a plotted curve.",
        "keywords": "fractal explorer, mandelbrot, julia set, escape time, complex dynamics",
        "highlights": ["Mandelbrot and Julia sets", "Adjustable iteration count and range", "Escape-time chart of a slice"],
        "inputs": [
            {"id": "fractal", "label": "Fractal", "type": "radio", "default": "mandelbrot", "options": [{"value": "mandelbrot", "label": "Mandelbrot"}, {"value": "julia", "label": "Julia"}]},
            {"id": "iterations", "label": "Maximum iterations", "type": "number", "default": 60, "min": 5, "max": 400, "step": 5},
            {"id": "resolution", "label": "Sample points", "type": "number", "default": 80, "min": 10, "max": 400, "step": 10},
            {"id": "xmin", "label": "Real axis minimum", "type": "number", "default": -2, "step": 0.1},
            {"id": "xmax", "label": "Real axis maximum", "type": "number", "default": 0.5, "step": 0.1},
            {"id": "y", "label": "Imaginary slice y", "type": "number", "default": 0, "step": 0.05},
            {"id": "c_real", "label": "Julia c (real)", "type": "number", "default": -0.7, "step": 0.01},
            {"id": "c_imag", "label": "Julia c (imag)", "type": "number", "default": 0.27015, "step": 0.01},
        ],
        "related": ["formula-visualiser", "probability-calculator", "epidemic-population-simulator"],
        "content": {
            "how_it_works": ["Each point is iterated under z \u2192 z\u00b2 + c. The count of iterations before |z| exceeds 2 estimates the escape time; points that never escape lie in the set."],
            "formula": "z\u2099\u208a\u2081 = z\u2099\u00b2 + c,  starting from z\u2080 = 0 (Mandelbrot) or z\u2080 = point (Julia)",
            "how_to": ["Choose Mandelbrot or Julia.", "Adjust the real-axis range and the imaginary slice.", "Raise the iteration cap for finer detail."],
            "faq": [{"q": "Why does the chart show a slice rather than the whole image?", "a": "A slice along one imaginary row is drawn as a line chart so the detail renders quickly and works on any device."}],
        },
    },
    {
        "slug": "epidemic-population-simulator", "engine": "epidemic-population-simulator", "category": "maths",
        "title": "Epidemic Population Simulator (SIR Model)",
        "h1": "Epidemic / SIR Simulator",
        "description": "Run the classic SIR model over 160 days and see susceptible, infected and recovered populations.",
        "keywords": "sir model, epidemic simulator, disease spread, r0, population model",
        "highlights": ["160-day SIR simulation", "Peak infections and R\u2080", "Susceptible / infected / recovered curves"],
        "inputs": [
            {"id": "population", "label": "Population", "type": "number", "default": 1000000, "min": 100, "step": 1000},
            {"id": "initial_infected", "label": "Initial infected", "type": "number", "default": 10, "min": 1, "step": 1},
            {"id": "beta", "label": "Transmission rate \u03b2", "type": "number", "default": 0.3, "min": 0, "step": 0.01},
            {"id": "gamma", "label": "Recovery rate \u03b3", "type": "number", "default": 0.1, "min": 0.001, "step": 0.01},
            {"id": "days", "label": "Days to simulate", "type": "number", "default": 160, "min": 1, "max": 1000, "step": 1},
        ],
        "related": ["probability-lab-simulator", "probability-calculator", "fractal-explorer"],
        "content": {
            "how_it_works": ["At each daily step new infections are \u03b2\u00b7S\u00b7I \u00f7 N and recoveries are \u03b3\u00b7I. Susceptible, infected and recovered counts update accordingly."],
            "formula": "dS/dt = \u2212\u03b2SI \u00f7 N,  dI/dt = \u03b2SI \u00f7 N \u2212 \u03b3I,  dR/dt = \u03b3I,  R\u2080 = \u03b2 \u00f7 \u03b3",
            "how_to": ["Set the population and initial cases.", "Tune \u03b2 (contact) and \u03b3 (recovery).", "Read the epidemic peak and the final recovered count."],
            "faq": [{"q": "What does R\u2080 mean?", "a": "The average number of new infections one case causes in a fully susceptible population. Above 1 the outbreak grows."}],
        },
    },
]
