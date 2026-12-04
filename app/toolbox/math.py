"""Math tools — percentages, statistics, number theory, finance and more."""
import math
import re
import statistics
from fractions import Fraction

from ..engine import format as f


# --------------------------------------------------------------------------- #
# schema + output helpers
# --------------------------------------------------------------------------- #
def _schema(slug, title, desc, keywords, inputs=None, highlights=None):
    return {
        "slug": slug, "engine": slug, "category": "math", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": highlights or [],
        "inputs": inputs or [], "related": [], "content": {},
    }


def _num(fid, label, default=0, step=1, **kw):
    d = {"id": fid, "label": label, "type": "number", "default": default, "step": step}
    d.update(kw)
    return d


def _text(fid, label, default="", **kw):
    d = {"id": fid, "label": label, "type": "text", "default": default}
    d.update(kw)
    return d


def _area(fid, label, default="", rows=5, placeholder="", **kw):
    d = {"id": fid, "label": label, "type": "textarea", "default": default,
         "rows": rows, "placeholder": placeholder}
    d.update(kw)
    return d


def _select(fid, label, options, default=None):
    return {"id": fid, "label": label, "type": "select",
            "default": default if default is not None else options[0]["value"],
            "options": options}


def _out(label, text, hint=None):
    vm = {"summary": f.summary(label, text, "", "INR", "text"),
          "output": {"label": label, "text": text}}
    if hint:
        vm["output"]["hint"] = hint
    return vm


def _ival(v, default=0):
    try:
        return int(round(f.numval(v, default)))
    except (TypeError, ValueError, OverflowError):
        return default


def _parse_numbers(text):
    if isinstance(text, (list, tuple)):
        items = list(text)
    else:
        items = re.split(r"[,\s;]+", str(text or ""))
    out = []
    for it in items:
        it = str(it).strip()
        if not it:
            continue
        try:
            out.append(float(it))
        except ValueError:
            continue
    return out


def _num_cards(pairs):
    return [f.card(label, value, sub, "INR", kind) for label, value, sub, kind in pairs]


# --------------------------------------------------------------------------- #
# 1. percentage calculator
# --------------------------------------------------------------------------- #
def percentage_calculator(inputs, schema):
    p = f.numval(inputs.get("percent"), 15.0)
    n = f.numval(inputs.get("value"), 200.0)
    part = n * p / 100.0
    return {
        "summary": f.summary("{}% of {}".format(f.num(p, 2), f.num(n, 2)), part,
                             "{} \u00d7 {} \u00f7 100".format(f.num(p, 2), f.num(n, 2)), "INR", "num"),
        "cards": [
            f.card("{}% of {}".format(f.num(p, 2), f.num(n, 2)), part, "part", "INR", "num"),
            f.card("Increased by {}%".format(f.num(p, 2)), n * (1 + p / 100.0), "{} + {}".format(f.num(n, 2), f.num(part, 2)), "INR", "num"),
            f.card("Decreased by {}%".format(f.num(p, 2)), n * (1 - p / 100.0), "{} \u2212 {}".format(f.num(n, 2), f.num(part, 2)), "INR", "num"),
            f.card("Remaining after {}%".format(f.num(p, 2)), n - part, "the other part", "INR", "num"),
        ],
        "stats": [f.stat("Percentage", f.pct(p, 4)), f.stat("Base value", f.num(n, 4))],
    }


# --------------------------------------------------------------------------- #
# 2. percentage change
# --------------------------------------------------------------------------- #
def percentage_change(inputs, schema):
    old = f.numval(inputs.get("old_value"), 100.0)
    new = f.numval(inputs.get("new_value"), 125.0)
    diff = new - old
    if old == 0:
        return _out("Percentage change", "—", "The starting value must not be zero.")
    change = diff / abs(old) * 100.0
    verb = "increase" if diff >= 0 else "decrease"
    return {
        "summary": f.summary("Percentage change", change,
                             "{} from {} to {}".format(verb, f.num(old, 2), f.num(new, 2)), "INR", "num"),
        "cards": [
            f.card("Change", diff, "new \u2212 old", "INR", "num"),
            f.card("Percentage change", change, "%", "INR", "num"),
            f.card("Ratio (new / old)", (new / old) if old else None, "new \u00f7 old", "INR", "num"),
            f.card("Multiple", (new / old) if old else None, "x", "INR", "num"),
        ],
        "stats": [f.stat("Direction", verb.title()), f.stat("Absolute change", f.num(abs(diff), 4))],
    }


# --------------------------------------------------------------------------- #
# 3. average calculator
# --------------------------------------------------------------------------- #
def average_calculator(inputs, schema):
    nums = _parse_numbers(inputs.get("numbers"))
    if not nums:
        return _out("Average", "—", "Enter numbers separated by commas or spaces.")
    mean = sum(nums) / len(nums)
    return {
        "summary": f.summary("Average (mean)", mean, "of {} numbers".format(len(nums)), "INR", "num"),
        "cards": [
            f.card("Mean", mean, "sum \u00f7 count", "INR", "num"),
            f.card("Sum", sum(nums), "total", "INR", "num"),
            f.card("Count", len(nums), "numbers", "INR", "int"),
            f.card("Median", statistics.median(nums), "middle value", "INR", "num"),
            f.card("Minimum", min(nums), "", "INR", "num"),
            f.card("Maximum", max(nums), "", "INR", "num"),
        ],
    }


# --------------------------------------------------------------------------- #
# 4. percentile calculator
# --------------------------------------------------------------------------- #
def _percentile(sorted_vals, p):
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p / 100.0
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return sorted_vals[int(k)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def percentile_calculator(inputs, schema):
    nums = _parse_numbers(inputs.get("numbers"))
    p = f.numval(inputs.get("percentile"), 90.0)
    p = min(max(p, 0.0), 100.0)
    if not nums:
        return _out("Percentile", "—", "Enter numbers separated by commas or spaces.")
    sv = sorted(nums)
    val = _percentile(sv, p)
    return {
        "summary": f.summary("{}th percentile".format(f.num(p, 2)), val, "linear interpolation", "INR", "num"),
        "cards": [
            f.card("P{}".format(f.num(p, 0)), val, "requested", "INR", "num"),
            f.card("P25", _percentile(sv, 25), "Q1", "INR", "num"),
            f.card("P50", _percentile(sv, 50), "median", "INR", "num"),
            f.card("P75", _percentile(sv, 75), "Q3", "INR", "num"),
            f.card("Minimum", sv[0], "", "INR", "num"),
            f.card("Maximum", sv[-1], "", "INR", "num"),
        ],
        "stats": [f.stat("IQR", (_percentile(sv, 75) or 0) - (_percentile(sv, 25) or 0)), f.stat("Count", len(sv))],
    }


# --------------------------------------------------------------------------- #
# 5. prime checker
# --------------------------------------------------------------------------- #
def _is_prime(n):
    if n < 2:
        return False
    if n < 4:
        return True
    if n % 2 == 0:
        return False
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True


def _prime_factors(n):
    factors = []
    d = 2
    while d * d <= n:
        while n % d == 0:
            factors.append(d)
            n //= d
        d += 1 if d == 2 else 2
    if n > 1:
        factors.append(n)
    return factors


def prime_checker(inputs, schema):
    n = _ival(inputs.get("number"), 97)
    is_p = _is_prime(n)
    if n < 2:
        factors = []
    else:
        factors = _prime_factors(n)
    nxt = n + 1
    while not _is_prime(nxt):
        nxt += 1
    prev = n - 1
    while prev > 1 and not _is_prime(prev):
        prev -= 1
    return {
        "summary": f.summary("{} is".format(f.int_(n)), "Prime" if is_p else "Not prime",
                             "checked up to \u221a{n}".format(n=n), "INR", "text"),
        "cards": [
            f.card("Prime?", "Yes" if is_p else "No", "", "INR", "text"),
            f.card("Next prime", nxt, "after {}".format(f.int_(n)), "INR", "int"),
            f.card("Previous prime", prev if prev > 1 else None, "before {}".format(f.int_(n)), "INR", "int"),
            f.card("Divisors", len([d for d in range(1, n + 1) if n % d == 0]) if 0 < n else 0, "total divisors", "INR", "int"),
        ],
        "stats": [f.stat("Prime factorisation", " \u00d7 ".join(str(x) for x in factors) if factors else "—")],
    }


# --------------------------------------------------------------------------- #
# 6. factorial calculator
# --------------------------------------------------------------------------- #
def factorial_calculator(inputs, schema):
    n = _ival(inputs.get("number"), 10)
    if n < 0:
        return _out("Factorial", "—", "Factorial is defined for non-negative integers only.")
    if n > 1000:
        return _out("Factorial", "—", "Number is too large (limit 1000).")
    val = math.factorial(n)
    s = str(val)
    return {
        "summary": f.summary("{}!".format(n), s, "{} digits".format(len(s)), "INR", "text"),
        "cards": [
            f.card("Factorial", s, "n!", "INR", "text"),
            f.card("Digits", len(s), "", "INR", "int"),
            f.card("Trailing zeros", len(s) - len(s.rstrip("0")), "", "INR", "int"),
        ],
        "stats": [f.stat("Double factorial note", "n! = n \u00d7 (n\u22121) \u00d7 \u2026 \u00d7 1")],
    }


# --------------------------------------------------------------------------- #
# 7. GCD / LCM
# --------------------------------------------------------------------------- #
def gcd_lcm(inputs, schema):
    a = _ival(inputs.get("a"), 24)
    b = _ival(inputs.get("b"), 36)
    g = math.gcd(a, b)
    l = abs(a * b) // g if g else 0
    return {
        "summary": f.summary("GCD of {} and {}".format(f.int_(a), f.int_(b)), g, "greatest common divisor", "INR", "int"),
        "cards": [
            f.card("GCD", g, "greatest common divisor", "INR", "int"),
            f.card("LCM", l, "least common multiple", "INR", "int"),
            f.card("Product", a * b, "a \u00d7 b", "INR", "int"),
            f.card("Coprime?", "Yes" if g == 1 else "No", "gcd = 1", "INR", "text"),
        ],
        "stats": [f.stat("a \u00d7 b", f.int_(a * b)), f.stat("GCD \u00d7 LCM", f.int_(g * l))],
    }


# --------------------------------------------------------------------------- #
# 8. modulo calculator
# --------------------------------------------------------------------------- #
def modulo_calculator(inputs, schema):
    a = f.numval(inputs.get("dividend"), 17.0)
    b = f.numval(inputs.get("divisor"), 5.0)
    if b == 0:
        return _out("Modulo", "—", "The divisor must not be zero.")
    rem = math.fmod(a, b)
    q = (a - rem) / b
    return {
        "summary": f.summary("{} mod {}".format(f.num(a, 4), f.num(b, 4)), rem, "remainder", "INR", "num"),
        "cards": [
            f.card("Remainder", rem, "a mod b", "INR", "num"),
            f.card("Quotient", q, "integer part", "INR", "num"),
            f.card("Floored quotient", math.floor(a / b), "floor(a \u00f7 b)", "INR", "int"),
            f.card("Reconstructed", q * b + rem, "quotient \u00d7 b + remainder", "INR", "num"),
        ],
        "stats": [f.stat("Check", "{} = {} \u00d7 {} + {}".format(f.num(a, 4), f.num(b, 4), f.num(q, 4), f.num(rem, 4)))],
    }


# --------------------------------------------------------------------------- #
# 9. exponent calculator
# --------------------------------------------------------------------------- #
def exponent_calculator(inputs, schema):
    base = f.numval(inputs.get("base"), 2.0)
    exp = f.numval(inputs.get("exponent"), 10.0)
    try:
        result = base ** exp
        if isinstance(result, complex):
            ok = False
        else:
            ok = result == result and abs(result) != float("inf")
    except (ValueError, OverflowError, ZeroDivisionError):
        ok, result = False, None
    if base < 0 and exp != int(exp):
        ok = False
    if not ok:
        return _out("Power", "{}^{} is not a real number".format(f.num(base, 4), f.num(exp, 4)))
    return {
        "summary": f.summary("{}^{}".format(f.num(base, 4), f.num(exp, 4)), result, "base raised to exponent", "INR", "num"),
        "cards": [
            f.card("Power", result, "b\u1d49", "INR", "num"),
            f.card("Square", base ** 2, "b\u00b2", "INR", "num"),
            f.card("Cube", base ** 3, "b\u00b3", "INR", "num"),
            f.card("Square root", math.sqrt(base) if base >= 0 else None, "\u221ab", "INR", "num"),
            f.card("Reciprocal", (1 / base) if base else None, "1 \u00f7 b", "INR", "num"),
        ],
        "stats": [f.stat("Base", f.num(base, 4)), f.stat("Exponent", f.num(exp, 4))],
    }


# --------------------------------------------------------------------------- #
# 10. logarithm calculator
# --------------------------------------------------------------------------- #
def logarithm_calculator(inputs, schema):
    x = f.numval(inputs.get("value"), 1000.0)
    b = f.numval(inputs.get("base"), 10.0)
    if x <= 0 or b <= 0 or b == 1:
        return _out("Logarithm", "—", "Requires value > 0 and base > 0, base \u2260 1.")
    val = math.log(x, b)
    return {
        "summary": f.summary("log_{}({})".format(f.num(b, 4), f.num(x, 4)), val, "logarithm", "INR", "num"),
        "cards": [
            f.card("log base {}".format(f.num(b, 3)), val, "", "INR", "num"),
            f.card("Natural log (ln)", math.log(x), "base e", "INR", "num"),
            f.card("log base 10", math.log10(x), "", "INR", "num"),
            f.card("log base 2", math.log2(x), "", "INR", "num"),
        ],
        "stats": [f.stat("Value", f.num(x, 4)), f.stat("Base", f.num(b, 4)),
                  f.stat("Check b^result", f.num(b ** val, 4))],
    }


# --------------------------------------------------------------------------- #
# 11. fraction calculator
# --------------------------------------------------------------------------- #
def fraction_calculator(inputs, schema):
    a = _ival(inputs.get("n1"), 1)
    b = _ival(inputs.get("d1"), 2)
    c = _ival(inputs.get("n2"), 1)
    d = _ival(inputs.get("d2"), 3)
    op = inputs.get("operation", "add")
    if b == 0 or d == 0:
        return _out("Fraction", "—", "Denominators must not be zero.")
    x = Fraction(a, b)
    y = Fraction(c, d)
    if op == "add":
        r = x + y
        symbol = "+"
    elif op == "subtract":
        r = x - y
        symbol = "\u2212"
    elif op == "multiply":
        r = x * y
        symbol = "\u00d7"
    else:
        if y == 0:
            return _out("Fraction", "—", "Cannot divide by zero.")
        r = x / y
        symbol = "\u00f7"
    decimal = float(r)
    return {
        "summary": f.summary("{}/{} {} {}/{}".format(a, b, symbol, c, d), "{}/{}".format(r.numerator, r.denominator),
                             "simplified fraction", "INR", "text"),
        "cards": [
            f.card("Result", "{}/{}".format(r.numerator, r.denominator), "simplified", "INR", "text"),
            f.card("Numerator", r.numerator, "", "INR", "int"),
            f.card("Denominator", r.denominator, "", "INR", "int"),
            f.card("Decimal", decimal, "", "INR", "num"),
            f.card("Mixed number", "{} {}/{}".format(r.numerator // r.denominator,
                                                     abs(r.numerator) % r.denominator, r.denominator)
                   if abs(r.numerator) >= r.denominator else "{}/{}".format(r.numerator, r.denominator),
                   "whole + fraction", "INR", "text"),
        ],
        "stats": [f.stat("Percentage", f.pct(decimal * 100, 4))],
    }


# --------------------------------------------------------------------------- #
# 12. quadratic solver
# --------------------------------------------------------------------------- #
def quadratic_solver(inputs, schema):
    a = f.numval(inputs.get("a"), 1.0)
    b = f.numval(inputs.get("b"), -3.0)
    c = f.numval(inputs.get("c"), 2.0)
    if a == 0:
        if b == 0:
            return _out("Quadratic", "—", "Not an equation: a = b = 0.")
        root = -c / b
        return _out("Linear equation", "x = {}".format(f.num(root, 6)),
                    "a = 0, so this is a linear equation.")
    disc = b * b - 4 * a * c
    if disc > 0:
        r1 = (-b + math.sqrt(disc)) / (2 * a)
        r2 = (-b - math.sqrt(disc)) / (2 * a)
        nature = "Two distinct real roots"
        roots = "x\u2081 = {}, x\u2082 = {}".format(f.num(r1, 6), f.num(r2, 6))
    elif disc == 0:
        r1 = r2 = -b / (2 * a)
        nature = "One repeated real root"
        roots = "x = {}".format(f.num(r1, 6))
    else:
        re_ = -b / (2 * a)
        im_ = math.sqrt(-disc) / (2 * a)
        re_ = 0.0 if re_ == 0 else re_
        nature = "Two complex conjugate roots"
        roots = "x\u2081 = {} + {}i, x\u2082 = {} \u2212 {}i".format(
            f.num(re_, 6), f.num(abs(im_), 6), f.num(re_, 6), f.num(abs(im_), 6))
    return {
        "summary": f.summary("Discriminant", disc, nature, "INR", "num"),
        "cards": [
            f.card("Nature of roots", nature, "", "INR", "text"),
            f.card("Discriminant", disc, "b\u00b2 \u2212 4ac", "INR", "num"),
            f.card("Vertex x", -b / (2 * a), "\u2212b \u00f7 2a", "INR", "num"),
            f.card("Vertex y", c - b * b / (4 * a), "minimum/maximum", "INR", "num"),
        ],
        "stats": [f.stat("Equation", "{}x\u00b2 + {}x + {} = 0".format(f.num(a, 3), f.num(b, 3), f.num(c, 3))),
                  f.stat("Roots", roots)],
    }


# --------------------------------------------------------------------------- #
# 13. ratio calculator
# --------------------------------------------------------------------------- #
def _simplify_ratio(a, b):
    g = math.gcd(abs(a), abs(b))
    if g == 0:
        return a, b
    return a // g, b // g


def ratio_calculator(inputs, schema):
    a = f.numval(inputs.get("a"), 4.0)
    b = f.numval(inputs.get("b"), 6.0)
    if a == int(a) and b == int(b) and b != 0:
        sa, sb = _simplify_ratio(int(a), int(b))
        simple = "{} : {}".format(sa, sb)
    else:
        simple = "{} : {}".format(f.num(a, 3), f.num(b, 3))
    dec = (a / b) if b else None
    return {
        "summary": f.summary("Ratio {} : {}".format(f.num(a, 3), f.num(b, 3)), simple,
                             "simplified ratio", "INR", "text"),
        "cards": [
            f.card("Simplified", simple, "lowest terms", "INR", "text"),
            f.card("As fraction", "{}/{}".format(f.num(a, 3), f.num(b, 3)), "a : b = a/b", "INR", "text"),
            f.card("Decimal value", dec, "a \u00f7 b", "INR", "num"),
            f.card("Total parts", a + b, "a + b", "INR", "num"),
            f.card("Percentage a", (a / (a + b) * 100) if (a + b) else None, "a share", "INR", "num"),
            f.card("Percentage b", (b / (a + b) * 100) if (a + b) else None, "b share", "INR", "num"),
        ],
        "stats": [f.stat("Ratio", "{} : {}".format(f.num(a, 3), f.num(b, 3)))],
    }


# --------------------------------------------------------------------------- #
# 14. proportion calculator
# --------------------------------------------------------------------------- #
def proportion_calculator(inputs, schema):
    a = f.numval(inputs.get("a"), 3.0)
    b = f.numval(inputs.get("b"), 4.0)
    c = f.numval(inputs.get("c"), 9.0)
    if a == 0:
        return _out("Proportion", "—", "The first term a must not be zero.")
    x = b * c / a
    return {
        "summary": f.summary("{} : {} = {} : x".format(f.num(a, 3), f.num(b, 3), f.num(c, 3)), x,
                             "x = b \u00d7 c \u00f7 a", "INR", "num"),
        "cards": [
            f.card("x", x, "unknown fourth term", "INR", "num"),
            f.card("Check b\u00d7c", b * c, "", "INR", "num"),
            f.card("Check a\u00d7x", a * x, "should equal b\u00d7c", "INR", "num"),
            f.card("Cross ratio", b / a, "b \u00f7 a", "INR", "num"),
        ],
        "stats": [f.stat("Proportion", "{} : {} = {} : {}".format(f.num(a, 3), f.num(b, 3), f.num(c, 3), f.num(x, 3)))],
    }


# --------------------------------------------------------------------------- #
# 15. standard deviation
# --------------------------------------------------------------------------- #
def standard_deviation(inputs, schema):
    nums = _parse_numbers(inputs.get("numbers"))
    if not nums:
        return _out("Standard deviation", "—", "Enter numbers separated by commas or spaces.")
    mean = sum(nums) / len(nums)
    pop_var = sum((x - mean) ** 2 for x in nums) / len(nums)
    sample_var = sum((x - mean) ** 2 for x in nums) / (len(nums) - 1) if len(nums) > 1 else 0.0
    return {
        "summary": f.summary("Sample standard deviation", math.sqrt(sample_var),
                             "of {} numbers".format(len(nums)), "INR", "num"),
        "cards": [
            f.card("Sample SD (s)", math.sqrt(sample_var), "n \u2212 1", "INR", "num"),
            f.card("Population SD (\u03c3)", math.sqrt(pop_var), "n", "INR", "num"),
            f.card("Sample variance", sample_var, "s\u00b2", "INR", "num"),
            f.card("Population variance", pop_var, "\u03c3\u00b2", "INR", "num"),
            f.card("Mean", mean, "average", "INR", "num"),
            f.card("Count", len(nums), "", "INR", "int"),
        ],
    }


# --------------------------------------------------------------------------- #
# 16. statistics calculator
# --------------------------------------------------------------------------- #
def statistics_calculator(inputs, schema):
    nums = _parse_numbers(inputs.get("numbers"))
    if not nums:
        return _out("Statistics", "—", "Enter numbers separated by commas or spaces.")
    n = len(nums)
    mean = sum(nums) / n
    med = statistics.median(nums)
    try:
        modes = statistics.multimode(nums)
        mode_txt = ", ".join(f.num(m, 4) for m in modes) if modes else "—"
    except Exception:  # noqa: BLE001
        mode_txt = "—"
    pop_var = sum((x - mean) ** 2 for x in nums) / n
    sample_var = sum((x - mean) ** 2 for x in nums) / (n - 1) if n > 1 else 0.0
    return {
        "summary": f.summary("Mean", mean, "of {} numbers".format(n), "INR", "num"),
        "cards": [
            f.card("Count", n, "", "INR", "int"),
            f.card("Sum", sum(nums), "", "INR", "num"),
            f.card("Mean", mean, "", "INR", "num"),
            f.card("Median", med, "", "INR", "num"),
            f.card("Mode", mode_txt, "", "INR", "text"),
            f.card("Range", max(nums) - min(nums), "max \u2212 min", "INR", "num"),
        ],
        "stats": [
            f.stat("Minimum", f.num(min(nums), 4)),
            f.stat("Maximum", f.num(max(nums), 4)),
            f.stat("Sample variance", f.num(sample_var, 4)),
            f.stat("Population variance", f.num(pop_var, 4)),
            f.stat("Sample SD", f.num(math.sqrt(sample_var), 4)),
            f.stat("Population SD", f.num(math.sqrt(pop_var), 4)),
            f.stat("Geometric mean", f.num(math.exp(sum(math.log(x) for x in nums) / n), 4) if all(x > 0 for x in nums) else "—"),
        ],
    }


# --------------------------------------------------------------------------- #
# 17. weighted average
# --------------------------------------------------------------------------- #
def weighted_average(inputs, schema):
    vals = _parse_numbers(inputs.get("values"))
    weights = _parse_numbers(inputs.get("weights"))
    if not vals or not weights:
        return _out("Weighted average", "—", "Enter both values and weights.")
    k = min(len(vals), len(weights))
    vals, weights = vals[:k], weights[:k]
    total_w = sum(weights)
    if total_w == 0:
        return _out("Weighted average", "—", "Weights must not all be zero.")
    wa = sum(v * w for v, w in zip(vals, weights)) / total_w
    return {
        "summary": f.summary("Weighted average", wa, "{} items".format(k), "INR", "num"),
        "cards": [
            f.card("Weighted average", wa, "\u03a3wx \u00f7 \u03a3w", "INR", "num"),
            f.card("Sum of weights", total_w, "\u03a3w", "INR", "num"),
            f.card("Simple average", sum(vals) / k, "unweighted", "INR", "num"),
            f.card("Items", k, "", "INR", "int"),
        ],
        "stats": [f.stat("Weighted sum", f.num(sum(v * w for v, w in zip(vals, weights)), 4))],
    }


# --------------------------------------------------------------------------- #
# 18. rule of 72
# --------------------------------------------------------------------------- #
def rule_of_72(inputs, schema):
    rate = f.numval(inputs.get("rate"), 8.0)
    if rate <= 0:
        return _out("Rule of 72", "—", "The interest rate must be greater than zero.")
    years72 = 72.0 / rate
    years70 = 70.0 / rate
    years693 = 69.3 / rate
    exact = math.log(2) / math.log(1 + rate / 100.0)
    return {
        "summary": f.summary("Years to double at {}%".format(f.num(rate, 3)), years72,
                             "Rule of 72", "INR", "num"),
        "cards": [
            f.card("Rule of 72", years72, "72 \u00f7 rate", "INR", "num"),
            f.card("Rule of 70", years70, "70 \u00f7 rate", "INR", "num"),
            f.card("Rule of 69.3", years693, "69.3 \u00f7 rate", "INR", "num"),
            f.card("Exact doubling time", exact, "ln 2 \u00f7 ln(1+r)", "INR", "num"),
        ],
        "stats": [f.stat("Rate", f.pct(rate, 4)), f.stat("Months (rule of 72)", f.num(years72 * 12, 2))],
    }


# --------------------------------------------------------------------------- #
# 19. simple interest
# --------------------------------------------------------------------------- #
def simple_interest(inputs, schema):
    p = f.numval(inputs.get("principal"), 100000.0)
    r = f.numval(inputs.get("rate"), 8.0)
    t = f.numval(inputs.get("time"), 5.0)
    interest = p * r * t / 100.0
    total = p + interest
    return {
        "summary": f.summary("Simple interest", interest, "P \u00d7 R \u00d7 T \u00f7 100", "INR", "currency"),
        "cards": [
            f.card("Interest", interest, "", "INR", "currency"),
            f.card("Total amount", total, "principal + interest", "INR", "currency"),
            f.card("Principal", p, "", "INR", "currency"),
            f.card("Interest per year", p * r / 100.0, "", "INR", "currency"),
        ],
        "stats": [f.stat("Rate", f.pct(r, 4)), f.stat("Time", "{} years".format(f.num(t, 3)))],
    }


# --------------------------------------------------------------------------- #
# 20. compound interest
# --------------------------------------------------------------------------- #
def compound_interest(inputs, schema):
    p = f.numval(inputs.get("principal"), 100000.0)
    r = f.numval(inputs.get("rate"), 8.0)
    t = f.numval(inputs.get("time"), 5.0)
    n = f.numval(inputs.get("compounds"), 12.0)
    n = int(n) if n >= 1 else 1
    if p < 0 or t < 0:
        return _out("Compound interest", "—", "Principal and time must be non-negative.")
    amount = p * (1 + (r / 100.0) / n) ** (n * t)
    interest = amount - p
    simple = p * r * t / 100.0
    return {
        "summary": f.summary("Compound amount", amount, "compounded {} times a year".format(n), "INR", "currency"),
        "cards": [
            f.card("Maturity amount", amount, "A = P(1+r/n)\u207f\u1d57", "INR", "currency"),
            f.card("Compound interest", interest, "A \u2212 P", "INR", "currency"),
            f.card("Simple interest", simple, "for comparison", "INR", "currency"),
            f.card("Extra from compounding", interest - simple, "compound \u2212 simple", "INR", "currency"),
            f.card("Principal", p, "", "INR", "currency"),
        ],
        "stats": [f.stat("Rate", f.pct(r, 4)), f.stat("Time", "{} years".format(f.num(t, 3))),
                  f.stat("Compounds per year", f.int_(n))],
    }


# --------------------------------------------------------------------------- #
# 21-22. number / amount in words (Indian numbering for amounts)
# --------------------------------------------------------------------------- #
_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
         "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _two_words(n):
    if n < 20:
        return _ONES[n]
    t, o = divmod(n, 10)
    return _TENS[t] + (" " + _ONES[o] if o else "")


def _three_words(n):
    h, r = divmod(n, 100)
    out = _ONES[h] + " hundred" if h else ""
    if r:
        out = (out + " " + _two_words(r)).strip()
    return out


def _intl_words(n):
    if n < 100:
        return _two_words(n)
    if n < 1000:
        return _three_words(n)
    for scale, name in ((10 ** 12, "trillion"), (10 ** 9, "billion"),
                        (10 ** 6, "million"), (1000, "thousand")):
        if n >= scale:
            head, tail = divmod(n, scale)
            return _intl_words(head) + " " + name + (" " + _intl_words(tail) if tail else "")
    return _intl_words(n)


def _indian_words(n):
    if n < 100:
        return _two_words(n)
    if n < 1000:
        return _three_words(n)
    for scale, name in ((10 ** 7, "crore"), (10 ** 5, "lakh"), (1000, "thousand"), (100, "hundred")):
        if n >= scale:
            head, tail = divmod(n, scale)
            return _indian_words(head) + " " + name + (" " + _indian_words(tail) if tail else "")
    return _indian_words(n)


def number_to_words(inputs, schema):
    n = _ival(inputs.get("number"), 1234567)
    sign = "minus " if n < 0 else ""
    words = sign + _intl_words(abs(n))
    return {
        "summary": f.summary("In words", words, "international numbering", "INR", "text"),
        "output": {"label": "In words", "text": words},
        "cards": [f.card("Number", f.int_(n), "", "INR", "text"),
                  f.card("Digits", len(str(abs(n))), "", "INR", "int")],
    }


def amount_in_words(inputs, schema):
    amount = f.numval(inputs.get("amount"), 1234567.0)
    negative = amount < 0
    amount = abs(amount)
    rupees = int(math.floor(amount))
    paise = int(round((amount - rupees) * 100))
    if paise == 100:
        rupees += 1
        paise = 0
    words = "Rupees " + _indian_words(rupees)
    if paise:
        words += " and " + _two_words(paise) + " Paise"
    words += " Only"
    if negative:
        words = "Minus " + words
    return {
        "summary": f.summary("Amount in words", words, "Indian numbering (lakh/crore)", "INR", "text"),
        "output": {"label": "Amount in words", "text": words},
        "cards": [f.card("Amount", amount, "", "INR", "currency2"),
                  f.card("Rupees", rupees, "", "INR", "int"),
                  f.card("Paise", paise, "", "INR", "int")],
    }


# --------------------------------------------------------------------------- #
# 23. roman numerals
# --------------------------------------------------------------------------- #
_ROMAN_TABLE = [
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
    (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
]
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def _to_roman(n):
    if n <= 0 or n > 3999:
        return None
    out = []
    for val, sym in _ROMAN_TABLE:
        while n >= val:
            out.append(sym)
            n -= val
    return "".join(out)


def _from_roman(s):
    s = s.upper().strip()
    if not s or not re.fullmatch(r"[IVXLCDM]+", s):
        return None
    total = 0
    prev = 0
    for ch in reversed(s):
        val = _ROMAN_VALUES[ch]
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    # round-trip check rejects malformed numerals like IIII or VX
    if _to_roman(total) != s:
        return None
    return total


def roman_numerals(inputs, schema):
    mode = inputs.get("mode", "to-roman")
    value = inputs.get("value", "2024")
    if mode == "to-number":
        n = _from_roman(str(value))
        if n is None:
            return _out("Roman numerals", "—", "Enter a valid Roman numeral (I, V, X, L, C, D, M).")
        return {
            "summary": f.summary("Roman to number", f.int_(n), "value of {}".format(str(value).upper()), "INR", "text"),
            "output": {"label": "Value", "text": "{}\n{}".format(str(value).upper(), n)},
            "cards": [f.card("Value", n, "", "INR", "int")],
        }
    n = _ival(value, 2024)
    roman = _to_roman(n)
    if roman is None:
        return _out("Roman numerals", "—", "Enter a whole number between 1 and 3999.")
    return {
        "summary": f.summary("Number to Roman", roman, "{} in Roman numerals".format(f.int_(n)), "INR", "text"),
        "output": {"label": "Roman numeral", "text": roman},
        "cards": [f.card("Roman", roman, "", "INR", "text"), f.card("Decimal", n, "", "INR", "int")],
    }


# --------------------------------------------------------------------------- #
# 24-25. scientific calculators (restricted expression evaluation)
# --------------------------------------------------------------------------- #
_BASE_SAFE = (
    "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh",
    "sqrt", "log", "log10", "exp", "floor", "ceil", "fabs", "degrees",
    "radians", "pi", "e",
)
_PRO_SAFE = _BASE_SAFE + (
    "log2", "factorial", "gamma", "lgamma", "hypot", "atan2", "trunc",
    "copysign", "fmod", "gcd", "comb", "perm", "dist", "expm1", "log1p",
    "tau", "inf", "nan", "abs", "round", "min", "max", "pow",
)
_SAFE_CHARS = re.compile(r"^[0-9A-Za-z_+\-*/%().,\s]*$")
_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _namespace(pro=False):
    ns = {"__builtins__": {}}
    for name in (_PRO_SAFE if pro else _BASE_SAFE):
        fn = getattr(math, name, None)
        if fn is not None:
            ns[name] = fn
    ns["abs"] = abs
    ns["round"] = round
    ns["min"] = min
    ns["max"] = max
    ns["pow"] = pow
    return ns


def _eval_expr(expr, pro=False):
    expr = (expr or "").strip()
    if not expr:
        return None, "Enter an expression."
    expr = expr.replace("^", "**")
    if not _SAFE_CHARS.match(expr):
        return None, "Only numbers, operators and the listed functions are allowed."
    ns = _namespace(pro)
    allowed = set(ns) - {"__builtins__"}
    for tok in _NAME_RE.findall(expr):
        if tok not in allowed:
            return None, "Unknown name: '{}'".format(tok)
    try:
        code = compile(expr, "<expression>", "eval")
    except SyntaxError:
        return None, "Invalid expression syntax."
    try:
        val = eval(code, ns)  # noqa: S307 - restricted namespace, builtins removed
    except Exception as exc:  # noqa: BLE001
        return None, "Could not evaluate: {}".format(exc)
    return val, None


def _format_value(val):
    if isinstance(val, bool):
        return str(val)
    if isinstance(val, complex):
        return "{} + {}i".format(f.num(val.real, 6), f.num(val.imag, 6))
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        if val != val:
            return "nan"
        if val in (float("inf"), float("-inf")):
            return "inf" if val > 0 else "-inf"
        return f.num(val, 10)
    return str(val)


def _scientific(inputs, schema, pro):
    expr = inputs.get("expression", "2+3*4")
    val, err = _eval_expr(expr, pro)
    if err:
        return _out("Result", "—", err)
    text = _format_value(val)
    cards = []
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        try:
            cards = [
                f.card("Result", val, "", "INR", "num"),
                f.card("Rounded", round(val), "", "INR", "int"),
                f.card("Square", val ** 2, "", "INR", "num"),
            ]
        except (OverflowError, ValueError):
            cards = [f.card("Result", text, "", "INR", "text")]
    return {
        "summary": f.summary(expr, text, "scientific evaluation", "INR", "text"),
        "output": {"label": "Result", "text": text},
        "cards": cards,
        "stats": [f.stat("Expression", expr)],
    }


def scientific_calculator(inputs, schema):
    return _scientific(inputs, schema, pro=False)


def scientific_calculator_pro(inputs, schema):
    return _scientific(inputs, schema, pro=True)


# --------------------------------------------------------------------------- #
# schemas
# --------------------------------------------------------------------------- #
TOOLS = [
    _schema("percentage-calculator", "Percentage Calculator",
            "Find a percentage of a number and see the value increased or decreased by that percent.",
            "percentage calculator, percent of a number",
            [_num("percent", "Percentage (%)", 15, 0.1), _num("value", "Number", 200, 1)]),
    _schema("percentage-change", "Percentage Change Calculator",
            "Work out the percentage increase or decrease between two values.",
            "percentage change, percent increase, percent decrease",
            [_num("old_value", "Original value", 100, 0.1), _num("new_value", "New value", 125, 0.1)]),
    _schema("average-calculator", "Average Calculator",
            "Find the mean, sum, median and range of a list of numbers.",
            "average calculator, mean calculator",
            [_area("numbers", "Numbers", "10, 20, 30, 40, 50", placeholder="Comma or space separated")]),
    _schema("percentile-calculator", "Percentile Calculator",
            "Calculate any percentile of a data set plus the quartiles.",
            "percentile calculator, quartile, iqr",
            [_area("numbers", "Numbers", "12, 15, 18, 22, 25, 30, 35", placeholder="Comma or space separated"),
             _num("percentile", "Percentile (0\u2013100)", 90, 1, min=0, max=100)]),
    _schema("prime-checker", "Prime Number Checker",
            "Check whether a number is prime and list its nearest primes and factors.",
            "prime checker, is prime, prime factors",
            [_num("number", "Number", 97, 1, min=0)]),
    _schema("factorial-calculator", "Factorial Calculator",
            "Compute n! for any whole number up to 1000, with digit and trailing-zero counts.",
            "factorial calculator, n factorial",
            [_num("number", "Number n", 10, 1, min=0)]),
    _schema("gcd-lcm", "GCD and LCM Calculator",
            "Find the greatest common divisor and least common multiple of two integers.",
            "gcd calculator, lcm calculator, hcf",
            [_num("a", "First number", 24, 1), _num("b", "Second number", 36, 1)]),
    _schema("modulo-calculator", "Modulo Calculator",
            "Divide two numbers and get the remainder and quotient.",
            "modulo calculator, remainder, mod",
            [_num("dividend", "Dividend (a)", 17, 1), _num("divisor", "Divisor (b)", 5, 1)]),
    _schema("exponent-calculator", "Exponent Calculator",
            "Raise a base to any power and see related powers and roots.",
            "exponent calculator, power, raised to",
            [_num("base", "Base", 2, 1), _num("exponent", "Exponent", 10, 1)]),
    _schema("logarithm-calculator", "Logarithm Calculator",
            "Compute a logarithm in any base, plus natural, base-10 and base-2 logs.",
            "logarithm calculator, log base, natural log",
            [_num("value", "Value", 1000, 1), _num("base", "Base", 10, 1)]),
    _schema("fraction-calculator", "Fraction Calculator",
            "Add, subtract, multiply or divide fractions and get the simplified result.",
            "fraction calculator, add fractions, simplify fraction",
            [_num("n1", "First numerator", 1, 1), _num("d1", "First denominator", 2, 1),
             _select("operation", "Operation", [
                 {"value": "add", "label": "Add (+)"}, {"value": "subtract", "label": "Subtract (\u2212)"},
                 {"value": "multiply", "label": "Multiply (\u00d7)"}, {"value": "divide", "label": "Divide (\u00f7)"}]),
             _num("n2", "Second numerator", 1, 1), _num("d2", "Second denominator", 3, 1)]),
    _schema("quadratic-solver", "Quadratic Equation Solver",
            "Solve ax\u00b2 + bx + c = 0 and get real or complex roots with the discriminant.",
            "quadratic solver, quadratic formula, roots",
            [_num("a", "a", 1, 0.1), _num("b", "b", -3, 0.1), _num("c", "c", 2, 0.1)]),
    _schema("ratio-calculator", "Ratio Calculator",
            "Simplify a ratio and convert it to a fraction, decimal and percentages.",
            "ratio calculator, simplify ratio",
            [_num("a", "First term (a)", 4, 0.1), _num("b", "Second term (b)", 6, 0.1)]),
    _schema("proportion-calculator", "Proportion Calculator",
            "Solve a proportion a : b = c : x for the missing term.",
            "proportion calculator, solve proportion",
            [_num("a", "a", 3, 0.1), _num("b", "b", 4, 0.1), _num("c", "c", 9, 0.1)]),
    _schema("standard-deviation", "Standard Deviation Calculator",
            "Get the sample and population standard deviation and variance of a data set.",
            "standard deviation calculator, variance",
            [_area("numbers", "Numbers", "2, 4, 4, 4, 5, 5, 7, 9", placeholder="Comma or space separated")]),
    _schema("statistics-calculator", "Statistics Calculator",
            "A full summary of a data set: mean, median, mode, range, variance and standard deviation.",
            "statistics calculator, mean median mode",
            [_area("numbers", "Numbers", "12, 15, 11, 18, 22, 15, 9, 20", placeholder="Comma or space separated")]),
    _schema("weighted-average", "Weighted Average Calculator",
            "Compute a weighted mean from a list of values and their weights.",
            "weighted average calculator, weighted mean",
            [_area("values", "Values", "80, 90, 70", placeholder="Comma or space separated"),
             _area("weights", "Weights", "2, 3, 5", placeholder="Comma or space separated")]),
    _schema("rule-of-72", "Rule of 72 Calculator",
            "Estimate how long an investment takes to double at a given annual rate.",
            "rule of 72, doubling time",
            [_num("rate", "Annual interest rate (%)", 8, 0.1)]),
    _schema("simple-interest", "Simple Interest Calculator",
            "Calculate simple interest and the total amount from principal, rate and time.",
            "simple interest calculator, si",
            [_num("principal", "Principal", 100000, 1000, min=0),
             _num("rate", "Annual rate (%)", 8, 0.1, min=0),
             _num("time", "Time (years)", 5, 0.5, min=0)]),
    _schema("compound-interest", "Compound Interest Calculator",
            "Calculate the maturity amount and compound interest with any compounding frequency.",
            "compound interest calculator, ci",
            [_num("principal", "Principal", 100000, 1000, min=0),
             _num("rate", "Annual rate (%)", 8, 0.1, min=0),
             _num("time", "Time (years)", 5, 0.5, min=0),
             _select("compounds", "Compounding", [
                 {"value": "1", "label": "Annually (1)"}, {"value": "2", "label": "Half-yearly (2)"},
                 {"value": "4", "label": "Quarterly (4)"}, {"value": "12", "label": "Monthly (12)"},
                 {"value": "365", "label": "Daily (365)"}], default="12")]),
    _schema("number-to-words", "Number to Words Converter",
            "Convert any number into English words using the international numbering system.",
            "number to words, convert number to words",
            [_num("number", "Number", 1234567, 1)]),
    _schema("amount-in-words", "Amount in Words (Indian)",
            "Write a rupee amount in words using the Indian lakh and crore system.",
            "amount in words, rupees in words, cheque amount",
            [_num("amount", "Amount (\u20b9)", 1234567, 1, min=0)]),
    _schema("roman-numerals", "Roman Numerals Converter",
            "Convert between numbers and Roman numerals in both directions.",
            "roman numerals converter, roman to number",
            [_select("mode", "Direction", [
                {"value": "to-roman", "label": "Number \u2192 Roman"}, {"value": "to-number", "label": "Roman \u2192 Number"}]),
             _text("value", "Value", "2024", placeholder="e.g. 2024 or MMXXIV")]),
    _schema("scientific-calculator", "Scientific Calculator",
            "Evaluate a mathematical expression with parentheses, powers and common math functions.",
            "scientific calculator, expression evaluator",
            [_text("expression", "Expression", "2+3*4", placeholder="e.g. sqrt(2)*sin(pi/4)+log(100)")],
            highlights=["Supports + \u2212 \u00d7 \u00f7, powers (^ or **), % and parentheses",
                        "Functions: sin, cos, tan, sqrt, log, log10, exp, abs, floor, ceil, degrees, radians",
                        "Constants: pi, e"]),
    _schema("scientific-calculator-pro", "Scientific Calculator Pro",
            "An extended scientific calculator with factorial, combinations, permutations, gamma and more.",
            "scientific calculator pro, advanced math expression",
            [_text("expression", "Expression", "comb(10,3)+factorial(5)", placeholder="e.g. comb(10,3)+hypot(3,4)")],
            highlights=["Everything in the basic calculator",
                        "Extra functions: log2, factorial, gamma, hypot, atan2, gcd, comb, perm, dist",
                        "Constants: pi, e, tau"]),
]

TOOL_ENGINES = {
    "percentage-calculator": percentage_calculator,
    "percentage-change": percentage_change,
    "average-calculator": average_calculator,
    "percentile-calculator": percentile_calculator,
    "prime-checker": prime_checker,
    "factorial-calculator": factorial_calculator,
    "gcd-lcm": gcd_lcm,
    "modulo-calculator": modulo_calculator,
    "exponent-calculator": exponent_calculator,
    "logarithm-calculator": logarithm_calculator,
    "fraction-calculator": fraction_calculator,
    "quadratic-solver": quadratic_solver,
    "ratio-calculator": ratio_calculator,
    "proportion-calculator": proportion_calculator,
    "standard-deviation": standard_deviation,
    "statistics-calculator": statistics_calculator,
    "weighted-average": weighted_average,
    "rule-of-72": rule_of_72,
    "simple-interest": simple_interest,
    "compound-interest": compound_interest,
    "number-to-words": number_to_words,
    "amount-in-words": amount_in_words,
    "roman-numerals": roman_numerals,
    "scientific-calculator": scientific_calculator,
    "scientific-calculator-pro": scientific_calculator_pro,
}
