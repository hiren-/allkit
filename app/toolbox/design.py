"""Design & CSS tools — generators for shadows, gradients, radius, layout and colour.

Every generator takes numeric/colour inputs and returns production-ready CSS in the
standard tool view-model output box. A few also expose extra figures as cards/stats.
"""
import colorsys
import math
import random
import re

from ..engine import format as f


PHI = (1.0 + math.sqrt(5.0)) / 2.0
TAU = math.pi * 2.0


# --------------------------------------------------------------------------- #
# schema / view-model helpers
# --------------------------------------------------------------------------- #
def _schema(slug, title, desc, keywords, inputs=None, highlights=None):
    return {
        "slug": slug, "engine": slug, "category": "design", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": highlights or [],
        "inputs": inputs or [], "related": [], "content": {},
    }


def _field(fid, label, ftype="number", default=0, **kw):
    d = {"id": fid, "label": label, "type": ftype, "default": default}
    d.update(kw)
    return d


def _color_field(fid, label, default):
    return _field(fid, label, "text", default, placeholder="#000000")


def _select(fid, label, options, default):
    opts = [{"value": v, "label": l} for v, l in options]
    return _field(fid, label, "select", default, options=opts)


def _vm(label, css, value=None, hint="", cards=None, stats=None, note=None):
    vm = {
        "summary": f.summary(label, value if value is not None else "ready", "", "INR", "text"),
        "output": {"label": "CSS", "text": css},
    }
    if hint:
        vm["output"]["hint"] = hint
    if cards:
        vm["cards"] = cards
    if stats:
        vm["stats"] = stats
    if note:
        vm["note"] = note
    return vm


def _n(value, dec=2):
    """Format a number for CSS, trimming trailing zeros."""
    x = f.numval(value, 0.0)
    s = ("{:." + str(dec) + "f}").format(x)
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s in ("", "-0"):
        s = "0"
    return s


def _clamp(v, lo, hi):
    return min(hi, max(lo, v))


# --------------------------------------------------------------------------- #
# colour helpers
# --------------------------------------------------------------------------- #
_NAMED = {
    "white": (255, 255, 255), "black": (0, 0, 0), "red": (255, 0, 0),
    "green": (0, 128, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0),
    "cyan": (0, 255, 255), "magenta": (255, 0, 255), "gray": (128, 128, 128),
    "grey": (128, 128, 128), "orange": (255, 165, 0), "purple": (128, 0, 128),
}


def _hsl_to_rgb(h, s, l):
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360.0, _clamp(l, 0, 100) / 100.0,
                                  _clamp(s, 0, 100) / 100.0)
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def _rgb_to_hsl(rgb):
    r, g, b = [c / 255.0 for c in rgb]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return (round(h * 360) % 360, round(s * 100), round(l * 100))


def _rgb_to_hex(rgb):
    return "#" + "".join("{:02x}".format(int(_clamp(round(c), 0, 255))) for c in rgb)


def _parse_color(value):
    """Parse #hex, rgb()/rgba(), hsl()/hsla() or a few named colours -> (r, g, b)."""
    if value is None:
        return None
    s = str(value).strip().lower().rstrip(";")
    if s in _NAMED:
        return _NAMED[s]
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) == 4:
            h = "".join(c * 2 for c in h[:3])
        if len(h) != 6:
            return None
        try:
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            return None
    m = re.match(r"rgba?\(([^)]+)\)", s)
    if m:
        parts = [p for p in re.split(r"[,\s/]+", m.group(1).strip()) if p]
        try:
            return (int(float(parts[0])), int(float(parts[1])), int(float(parts[2])))
        except (ValueError, IndexError):
            return None
    m = re.match(r"hsla?\(([^)]+)\)", s)
    if m:
        parts = [p for p in re.split(r"[,\s/]+", m.group(1).strip()) if p]
        try:
            h = float(parts[0])
            sl = float(parts[1].rstrip("%"))
            l = float(parts[2].rstrip("%"))
            return _hsl_to_rgb(h, sl, l)
        except (ValueError, IndexError):
            return None
    return None


def _rgba(value, alpha):
    rgb = _parse_color(value) or (0, 0, 0)
    a = _clamp(f.numval(alpha, 1.0), 0.0, 1.0)
    return "rgba({}, {}, {}, {})".format(rgb[0], rgb[1], rgb[2], _n(a))


def _shade(rgb, amount):
    """Lighten (amount > 0) or darken (amount < 0) an RGB colour."""
    h, s, l = _rgb_to_hsl(rgb)
    l = _clamp(l + amount, 0, 100)
    return _hsl_to_rgb(h, s, l)


def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(rgb):
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _contrast_ratio(rgb1, rgb2):
    l1, l2 = _luminance(rgb1), _luminance(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


# =========================================================================== #
# radius
# =========================================================================== #
def border_radius(inputs, schema):
    r = f.numval(inputs.get("radius"), 16)
    unit = inputs.get("unit", "px")
    if unit not in ("px", "%", "rem", "em"):
        unit = "px"
    val = "{}{}".format(_n(r), unit)
    css = (
        ".rounded {{\n"
        "  border-radius: {};\n"
        "}}".format(val)
    )
    return _vm("border-radius", css, value=val,
               cards=[f.card("Radius", val, "", "INR", "text")],
               hint="Use 50% for a perfect circle, or 9999px for a pill.")


def rounded_corners(inputs, schema):
    unit = inputs.get("unit", "px")
    if unit not in ("px", "%", "rem", "em"):
        unit = "px"
    tl = f.numval(inputs.get("tl"), 16)
    tr = f.numval(inputs.get("tr"), 16)
    br = f.numval(inputs.get("br"), 16)
    bl = f.numval(inputs.get("bl"), 16)
    if tl == tr == br == bl:
        shorthand = "{}{}".format(_n(tl), unit)
    else:
        shorthand = "{}{} {}{} {}{} {}{}".format(
            _n(tl), unit, _n(tr), unit, _n(br), unit, _n(bl), unit)
    css = (
        ".rounded {{\n"
        "  border-radius: {};\n"
        "}}".format(shorthand)
    )
    return _vm("Rounded corners", css, value=shorthand,
               cards=[f.card("Top-left", "{}{}".format(_n(tl), unit), "", "INR", "text"),
                      f.card("Top-right", "{}{}".format(_n(tr), unit), "", "INR", "text"),
                      f.card("Bottom-right", "{}{}".format(_n(br), unit), "", "INR", "text"),
                      f.card("Bottom-left", "{}{}".format(_n(bl), unit), "", "INR", "text")])


# =========================================================================== #
# shadows
# =========================================================================== #
def css_shadow(inputs, schema):
    x = f.numval(inputs.get("x"), 0)
    y = f.numval(inputs.get("y"), 8)
    blur = f.numval(inputs.get("blur"), 24)
    spread = f.numval(inputs.get("spread"), 0)
    rgba = _rgba(inputs.get("color") or "#000000", inputs.get("opacity") if inputs.get("opacity") is not None else 0.25)
    inset = "inset " if str(inputs.get("inset")).lower() in ("true", "1", "on", "yes") else ""
    value = "{}{}px {}px {}px {}px {}".format(inset, _n(x), _n(y), _n(blur), _n(spread), rgba)
    css = (
        ".shadow {{\n"
        "  box-shadow: {};\n"
        "}}".format(value)
    )
    return _vm("box-shadow", css, value=value,
               cards=[f.card("Offset", "{}px, {}px".format(_n(x), _n(y)), "", "INR", "text"),
                      f.card("Blur", "{}px".format(_n(blur)), "", "INR", "text"),
                      f.card("Spread", "{}px".format(_n(spread)), "", "INR", "text")])


def shadow(inputs, schema):
    x = f.numval(inputs.get("x"), 0)
    y = f.numval(inputs.get("y"), 1)
    blur = f.numval(inputs.get("blur"), 2)
    spread = f.numval(inputs.get("spread"), 0)
    color = inputs.get("color") or "#0f172a"
    opacity = f.numval(inputs.get("opacity"), 0.08)
    layers = int(_clamp(f.numval(inputs.get("layers"), 4), 1, 6))
    parts = []
    for i in range(layers):
        mult = i + 1
        parts.append("{}px {}px {}px {}px {}".format(
            _n(x * mult), _n(y * mult), _n(blur * mult), _n(spread * mult),
            _rgba(color, opacity * (1.0 - i * (1.0 / (layers + 1))))))
    value = ",\n    ".join(parts)
    css = (
        ".shadow-layers {{\n"
        "  box-shadow:\n"
        "    {};\n"
        "}}".format(value)
    )
    return _vm("Layered shadow", css, value="{} layers".format(layers),
               stats=[f.stat("Layers", str(layers))],
               hint="Stacked shadows mimic natural, multi-source light.")


def text_shadow_generator(inputs, schema):
    x = f.numval(inputs.get("x"), 0)
    y = f.numval(inputs.get("y"), 2)
    blur = f.numval(inputs.get("blur"), 4)
    color = inputs.get("color") or "#000000"
    opacity = f.numval(inputs.get("opacity"), 0.35)
    value = "{}px {}px {}px {}".format(_n(x), _n(y), _n(blur), _rgba(color, opacity))
    css = (
        ".text-shadow {{\n"
        "  text-shadow: {};\n"
        "}}".format(value)
    )
    return _vm("text-shadow", css, value=value)


# =========================================================================== #
# gradients
# =========================================================================== #
def gradient_generator(inputs, schema):
    gtype = inputs.get("type", "linear")
    angle = f.numval(inputs.get("angle"), 135)
    px = f.numval(inputs.get("px"), 50)
    py = f.numval(inputs.get("py"), 50)
    c1 = inputs.get("color1") or "#3554f5"
    c2 = inputs.get("color2") or "#8b5cf6"
    c3 = (inputs.get("color3") or "").strip()
    s1 = f.numval(inputs.get("stop1"), 0)
    s2 = f.numval(inputs.get("stop2"), 100)
    stops = "{} {}%, {} {}%".format(c1, _n(s1, 0), c2, _n(s2, 0))
    if c3:
        s3 = f.numval(inputs.get("stop3"), 50)
        stops += ", {} {}%".format(c3, _n(s3, 0))
    if gtype == "radial":
        fn = "radial-gradient(circle at {}% {}%, {})".format(_n(px, 0), _n(py, 0), stops)
    elif gtype == "conic":
        fn = "conic-gradient(from {}deg at {}% {}%, {})".format(_n(angle, 0), _n(px, 0), _n(py, 0), stops)
    else:
        fn = "linear-gradient({}deg, {})".format(_n(angle, 0), stops)
    css = (
        ".gradient {{\n"
        "  background-color: {};\n"
        "  background-image: {};\n"
        "}}".format(c1, fn)
    )
    return _vm("Gradient", css, value=gtype.title(),
               cards=[f.card("Type", gtype.title(), "", "INR", "text"),
                      f.card("From", c1, "", "INR", "text"),
                      f.card("To", c2, "", "INR", "text")])


def mesh_gradient_generator(inputs, schema):
    base = inputs.get("base") or "#0f172a"
    seed = int(f.numval(inputs.get("seed"), 7))
    blobs = int(_clamp(f.numval(inputs.get("blobs"), 5), 2, 8))
    spread = f.numval(inputs.get("spread"), 60)
    rng = random.Random(seed)
    hues = [rng.random() * 360 for _ in range(blobs)]
    parts = ["radial-gradient(at {}% {}%, {} 0px, transparent 55%)".format(
        round(rng.random() * 100), round(rng.random() * 100),
        _hsl_to_hex(hues[i])) for i in range(blobs)]
    css = (
        ".mesh {{\n"
        "  background-color: {};\n"
        "  background-image:\n    {};\n"
        "  background-size: {}% {}%;\n"
        "}}".format(base, ",\n    ".join(parts), _n(100 + spread, 0), _n(100 + spread, 0))
    )
    return _vm("Mesh gradient", css, value="{} blobs".format(blobs),
               stats=[f.stat("Blobs", str(blobs))],
               hint="Layer several radial-gradients for a soft mesh background.")


def _hsl_to_hex(hsl):
    h, s, l = hsl if isinstance(hsl, tuple) else (hsl, 80, 60)
    return _rgb_to_hex(_hsl_to_rgb(h, s, l))


# =========================================================================== #
# glass / neumorphism / neo-brutalism
# =========================================================================== #
def glassmorphism_generator(inputs, schema):
    tint = inputs.get("tint") or "#ffffff"
    opacity = f.numval(inputs.get("opacity"), 0.15)
    blur = f.numval(inputs.get("blur"), 12)
    border_op = f.numval(inputs.get("border"), 0.3)
    radius = f.numval(inputs.get("radius"), 20)
    shadow = f.numval(inputs.get("shadow"), 0.1)
    css = (
        ".glass {{\n"
        "  background: {};\n"
        "  backdrop-filter: blur({}px);\n"
        "  -webkit-backdrop-filter: blur({}px);\n"
        "  border: 1px solid {};\n"
        "  border-radius: {}px;\n"
        "  box-shadow: 0 8px 32px {};\n"
        "}}".format(_rgba(tint, opacity), _n(blur), _n(blur),
                    _rgba(tint, border_op), _n(radius), _rgba("#0f172a", shadow))
    )
    return _vm("Glassmorphism", css, value="blur {}px".format(_n(blur)),
               cards=[f.card("Opacity", _n(opacity), "", "INR", "text"),
                      f.card("Blur", "{}px".format(_n(blur)), "", "INR", "text"),
                      f.card("Radius", "{}px".format(_n(radius)), "", "INR", "text")])


def neumorphism_generator(inputs, schema):
    base = inputs.get("base") or "#e0e5ec"
    rgb = _parse_color(base) or (224, 229, 236)
    size = f.numval(inputs.get("size"), 16)
    blur = f.numval(inputs.get("blur"), 32)
    intensity = f.numval(inputs.get("intensity"), 0.18)
    shape = inputs.get("shape", "flat")
    light = _rgba(_rgb_to_hex(_shade(rgb, 18)), min(1.0, 0.7 * intensity + 0.25))
    dark = _rgba(_rgb_to_hex(_shade(rgb, -22)), min(1.0, 0.7 * intensity + 0.25))
    if shape == "pressed":
        shadow = "inset {}px {}px {}px {}, inset -{}px -{}px {}px {}".format(
            _n(size), _n(size), _n(blur), dark, _n(size), _n(size), _n(blur), light)
        bg = base
    elif shape == "concave":
        shadow = "inset -{}px -{}px {}px {}, inset {}px {}px {}px {}".format(
            _n(size), _n(size), _n(blur), light, _n(size), _n(size), _n(blur), dark)
        bg = base
    elif shape == "convex":
        shadow = "inset {}px {}px {}px {}, inset -{}px -{}px {}px {}".format(
            _n(size), _n(size), _n(blur), light, _n(size), _n(size), _n(blur), dark)
        bg = base
    else:
        shadow = "{}px {}px {}px {}, -{}px -{}px {}px {}".format(
            _n(size), _n(size), _n(blur), dark, _n(size), _n(size), _n(blur), light)
        bg = base
    css = (
        ".neu {{\n"
        "  background: {};\n"
        "  border-radius: {}px;\n"
        "  box-shadow: {};\n"
        "}}".format(bg, _n(f.numval(inputs.get("radius"), 24)), shadow)
    )
    return _vm("Neumorphism", css, value=shape.title(),
               hint="Keep the surface colour close to the background for the soft UI look.")


def neo_brutalism_generator(inputs, schema):
    bg = inputs.get("bg") or "#ffe066"
    fg = inputs.get("fg") or "#111111"
    accent = inputs.get("accent") or "#111111"
    offset = f.numval(inputs.get("offset"), 6)
    border = f.numval(inputs.get("border"), 3)
    radius = f.numval(inputs.get("radius"), 0)
    css = (
        ".brutal {{\n"
        "  background: {};\n"
        "  color: {};\n"
        "  border: {}px solid {};\n"
        "  border-radius: {}px;\n"
        "  box-shadow: {}px {}px 0 0 {};\n"
        "  font-weight: 800;\n"
        "  transition: transform .12s ease, box-shadow .12s ease;\n"
        "}}\n"
        ".brutal:hover {{\n"
        "  transform: translate({}px, {}px);\n"
        "  box-shadow: 0 0 0 0 {};\n"
        "}}".format(bg, fg, _n(border, 0), accent, _n(radius, 0),
                    _n(offset, 0), _n(offset, 0), accent,
                    _n(offset, 0), _n(offset, 0), accent)
    )
    return _vm("Neo-brutalism", css, value="{}px hard shadow".format(_n(offset, 0)))


# =========================================================================== #
# blobs / buttons / patterns / noise
# =========================================================================== #
def css_blob_generator(inputs, schema):
    seed = int(f.numval(inputs.get("seed"), 3))
    smoothing = f.numval(inputs.get("smoothing"), 30)
    rng = random.Random(seed)
    vals = [_clamp(round(50 + (rng.random() * 2 - 1) * smoothing), 5, 95) for _ in range(4)]
    vals2 = [_clamp(round(50 + (rng.random() * 2 - 1) * smoothing), 5, 95) for _ in range(4)]
    short = "{}% {}% {}% {}%".format(*vals)
    full = "{}% {}% {}% {}% / {}% {}% {}% {}%".format(*(vals + vals2))
    morph = "{}% {}% {}% {}% / {}% {}% {}% {}%".format(*(vals2 + vals))
    css = (
        ".blob {{\n"
        "  border-radius: {};\n"
        "}}\n"
        "@keyframes blob {{\n"
        "  0%, 100% {{ border-radius: {}; }}\n"
        "  50% {{ border-radius: {}; }}\n"
        "}}".format(full, full, morph)
    )
    return _vm("CSS blob", css, value=short,
               hint="Tweak the two keyframe shapes for an organic morph.")


def css_button_generator(inputs, schema):
    bg = inputs.get("bg") or "#3554f5"
    fg = inputs.get("fg") or "#ffffff"
    hover = inputs.get("hover") or "#2440d8"
    px = f.numval(inputs.get("px"), 24)
    py = f.numval(inputs.get("py"), 12)
    radius = f.numval(inputs.get("radius"), 10)
    size = f.numval(inputs.get("size"), 16)
    weight = f.numval(inputs.get("weight"), 600)
    css = (
        ".btn {{\n"
        "  display: inline-flex;\n"
        "  align-items: center;\n"
        "  justify-content: center;\n"
        "  gap: 8px;\n"
        "  padding: {}px {}px;\n"
        "  font-size: {}px;\n"
        "  font-weight: {};\n"
        "  line-height: 1;\n"
        "  color: {};\n"
        "  background: {};\n"
        "  border: 0;\n"
        "  border-radius: {}px;\n"
        "  cursor: pointer;\n"
        "  transition: background .15s ease, transform .05s ease;\n"
        "}}\n"
        ".btn:hover {{ background: {}; }}\n"
        ".btn:active {{ transform: translateY(1px); }}\n"
        ".btn:focus-visible {{ outline: 2px solid {}; outline-offset: 2px; }}".format(
            _n(py), _n(px), _n(size), _n(weight, 0), fg, bg, _n(radius), hover, bg)
    )
    return _vm("Button", css, value="{}px / {}px".format(_n(py), _n(px)))


def _pattern_css(kind, size, color, thickness):
    c = color
    s = _n(size, 0)
    t = _n(thickness)
    if kind == "dots":
        img = "radial-gradient({} {}px, transparent {}px)".format(c, t, t)
        bgsize = "{}px {}px".format(s, s)
    elif kind == "grid":
        img = ("linear-gradient({} {}px, transparent {}px), "
               "linear-gradient(90deg, {} {}px, transparent {}px)").format(c, t, t, c, t, t)
        bgsize = "{}px {}px".format(s, s)
    elif kind == "checker":
        img = ("linear-gradient(45deg, {} 25%, transparent 25%, transparent 75%, {} 75%), "
               "linear-gradient(45deg, {} 25%, transparent 25%, transparent 75%, {} 75%)").format(c, c, c, c)
        bgsize = "{}px {}px".format(s, s)
    elif kind == "diagonal":
        img = "repeating-linear-gradient(45deg, {} 0, {} {}px, transparent {}px, transparent {}px)".format(
            c, c, t, t, _n(f.numval(size) / 2))
        bgsize = "auto"
    elif kind == "zigzag":
        img = ("linear-gradient(135deg, {} 25%, transparent 25%), "
               "linear-gradient(225deg, {} 25%, transparent 25%), "
               "linear-gradient(45deg, {} 25%, transparent 25%), "
               "linear-gradient(315deg, {} 25%, transparent 25%)").format(c, c, c, c)
        bgsize = "{}px {}px".format(s, s)
    else:  # stripes
        img = "repeating-linear-gradient(45deg, {} 0, {} {}px, transparent {}px, transparent {}px)".format(
            c, c, t, t, _n(f.numval(size) / 2))
        bgsize = "auto"
    return img, bgsize


def _pattern_tool(default_kind):
    def fn(inputs, schema):
        kind = inputs.get("kind") or default_kind
        size = f.numval(inputs.get("size"), 24)
        color = inputs.get("color") or "#3554f5"
        bg = inputs.get("bg") or "#ffffff"
        thickness = f.numval(inputs.get("thickness"), 2)
        img, bgsize = _pattern_css(kind, size, color, thickness)
        css = (
            ".pattern {{\n"
            "  background-color: {};\n"
            "  background-image: {};\n"
            "  background-size: {};\n"
            "}}".format(bg, img, bgsize)
        )
        return _vm("Pattern", css, value=kind.title(),
                   cards=[f.card("Pattern", kind.title(), "", "INR", "text"),
                          f.card("Tile", bgsize if bgsize != "auto" else "—", "", "INR", "text")])
    return fn


def css_noise_generator(inputs, schema):
    opacity = f.numval(inputs.get("opacity"), 0.4)
    frequency = f.numval(inputs.get("frequency"), 0.8)
    color = inputs.get("color") or "#000000"
    svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E"
        "%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='{}' "
        "numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E"
        "%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='{}'/%3E%3C/svg%3E"
    ).format(_n(frequency, 3), _n(opacity))
    css = (
        ".noise::after {{\n"
        "  content: \"\";\n"
        "  position: absolute;\n"
        "  inset: 0;\n"
        "  pointer-events: none;\n"
        "  background-image: url(\"{}\");\n"
        "  mix-blend-mode: multiply;\n"
        "  opacity: {};\n"
        "}}".format(svg, _n(f.numval(inputs.get("layer"), 0.5)))
    )
    return _vm("Noise overlay", css, value="freq {}".format(_n(frequency, 2)),
               hint="SVG turbulence needs no image file and scales cleanly.")


# =========================================================================== #
# typography / spacing
# =========================================================================== #
def clamp_generator(inputs, schema):
    mn = f.numval(inputs.get("min"), 16)
    mx = f.numval(inputs.get("max"), 24)
    vmin = f.numval(inputs.get("vmin"), 320)
    vmax = f.numval(inputs.get("vmax"), 1200)
    unit = inputs.get("unit", "px")
    if unit not in ("px", "rem"):
        unit = "px"
    value, slope_vw, intercept = _fluid_value(mn, mx, vmin, vmax, unit)
    css = (
        "h1 {{\n"
        "  font-size: {};\n"
        "  /* fallback */\n"
        "  font-size: {};\n"
        "}}".format("{}{}".format(_n(mx), unit), value)
    )
    return _vm("clamp()", css, value=value,
               cards=[f.card("Min", "{}{}".format(_n(mn), unit), "", "INR", "text"),
                      f.card("Max", "{}{}".format(_n(mx), unit), "", "INR", "text"),
                      f.card("Slope", "{}vw".format(_n(slope_vw, 3)), "", "INR", "text")])


def _fluid_value(mn, mx, vmin, vmax, unit):
    vmin = vmin or 320
    vmax = vmax if vmax > vmin else vmin + 1
    slope = (mx - mn) / (vmax - vmin) * 100.0  # per vw
    intercept = mn - slope * vmin / 100.0
    value = "clamp({mn}{u}, {i}{u} + {s}vw, {mx}{u})".format(
        u=unit, mn=_n(mn), i=_n(intercept), s=_n(slope, 3), mx=_n(mx))
    return value, slope, intercept


def responsive_font_calculator(inputs, schema):
    mn = f.numval(inputs.get("min"), 16)
    mx = f.numval(inputs.get("max"), 28)
    vmin = f.numval(inputs.get("vmin"), 360)
    vmax = f.numval(inputs.get("vmax"), 1440)
    unit = inputs.get("unit", "px")
    if unit not in ("px", "rem"):
        unit = "px"
    value, slope, intercept = _fluid_value(mn, mx, vmin, vmax, unit)
    css = (
        ":root {{\n"
        "  font-size: {};\n"
        "}}\n\n"
        "h1 {{ font-size: calc({}{} + {}vw); }}".format(value, _n(intercept), unit, _n(slope, 3))
    )
    return _vm("Responsive font", css, value=value,
               stats=[f.stat("Viewport range", "{}–{}px".format(_n(vmin, 0), _n(vmax, 0))),
                      f.stat("Slope", "{}vw".format(_n(slope, 3)))])


def px_to_rem(inputs, schema):
    px = f.numval(inputs.get("px"), 16)
    root = f.numval(inputs.get("root"), 16) or 16
    rem = px / root
    value = "{}rem".format(_n(rem, 4))
    css = (
        ":root {{ font-size: {}px; }}\n\n"
        ".element {{\n"
        "  /* {}px at a {}px root */\n"
        "  width: {};\n"
        "}}".format(_n(root, 0), _n(px), _n(root, 0), value)
    )
    return _vm("px → rem", css, value=value,
               cards=[f.card("Pixels", "{}px".format(_n(px)), "", "INR", "text"),
                      f.card("Rem", value, "", "INR", "text"),
                      f.card("Root", "{}px".format(_n(root, 0)), "", "INR", "text")])


_RATIOS = {
    "1.067": "Minor second", "1.125": "Major second", "1.2": "Minor third",
    "1.25": "Major third", "1.333": "Perfect fourth", "1.414": "Augmented fourth",
    "1.5": "Perfect fifth", "1.618": "Golden ratio", "2": "Octave",
}


def type_scale(inputs, schema):
    base = f.numval(inputs.get("base"), 16)
    ratio = f.numval(inputs.get("ratio"), 1.25)
    steps = int(_clamp(f.numval(inputs.get("steps"), 5), 1, 10))
    unit = inputs.get("unit", "rem")
    if unit not in ("px", "rem"):
        unit = "rem"
    rows = []
    for i in range(steps, -steps - 1, -1):
        size = base * (ratio ** i)
        val = _size_value(size, base, unit)
        rows.append(["{}".format(i if i <= 0 else "+{}".format(i)), val])
    name = _RATIOS.get(_n(ratio, 3), "Custom")
    vars_css = "\n".join(
        "  --step-{}: {};".format(r[0].replace("+", ""), r[1]) for r in rows)
    css = ":root {\n" + vars_css + "\n}"
    return _vm("Type scale", css, value="{} · {}".format(name, _n(ratio, 3)),
               cards=[f.card("Base", "{}{}".format(_n(base), unit), "", "INR", "text"),
                      f.card("Ratio", _n(ratio, 3), "", "INR", "text"),
                      f.card("Steps", str(len(rows)), "", "INR", "text")],
               )


def _size_value(size, base, unit):
    if unit == "rem":
        return "{}rem".format(_n(size / base, 4))
    return "{}px".format(_n(size))


def spacing_calculator(inputs, schema):
    base = f.numval(inputs.get("base"), 4)
    count = int(_clamp(f.numval(inputs.get("count"), 8), 2, 24))
    unit = inputs.get("unit", "px")
    if unit not in ("px", "rem"):
        unit = "px"
    vars_css = []
    for i in range(count + 1):
        size = base * i
        if unit == "rem":
            vars_css.append("  --space-{}: {}rem;".format(i, _n(size / 16, 4)))
        else:
            vars_css.append("  --space-{}: {}px;".format(i, _n(size, 0)))
    css = ":root {\n" + "\n".join(vars_css) + "\n}"
    return _vm("Spacing scale", css, value="{} steps".format(count + 1),
               cards=[f.card("Base", "{}{}".format(_n(base), unit), "", "INR", "text"),
                      f.card("Largest", vars_css[-1].split(":")[1].strip() if vars_css else "—", "", "INR", "text")])


def golden_ratio(inputs, schema):
    value = f.numval(inputs.get("value"), 100)
    unit = inputs.get("unit", "px")
    if unit not in ("px", "rem"):
        unit = "px"
    up = value * PHI
    down = value / PHI
    css = (
        ":root {{\n"
        "  --golden: {};\n"
        "  --golden-sm: {down}{u};\n"
        "  --golden-md: {value}{u};\n"
        "  --golden-lg: {up}{u};\n"
        "}}".format(_n(PHI, 6), u=unit, down=_n(down), value=_n(value), up=_n(up))
    )
    return _vm("Golden ratio", css, value="φ = {}".format(_n(PHI, 6)),
               cards=[f.card("Base", "{}{}".format(_n(value), unit), "", "INR", "text"),
                      f.card("÷ φ", "{}{}".format(_n(down), unit), "", "INR", "text"),
                      f.card("× φ", "{}{}".format(_n(up), unit), "", "INR", "text")])


# =========================================================================== #
# layout / screens
# =========================================================================== #
def aspect_ratio(inputs, schema):
    w = f.numval(inputs.get("width"), 16)
    h = f.numval(inputs.get("height"), 9) or 1
    css = (
        ".media {{\n"
        "  aspect-ratio: {} / {};\n"
        "  width: 100%;\n"
        "  object-fit: cover;\n"
        "}}".format(_n(w), _n(h))
    )
    return _vm("Aspect ratio", css, value="{}:{}".format(_n(w), _n(h)),
               cards=[f.card("Ratio", "{}:{}".format(_n(w / math.gcd(int(w) or 1, int(h) or 1), 0),
                                                    _n(h / math.gcd(int(w) or 1, int(h) or 1), 0)), "", "INR", "text"),
                      f.card("Decimal", _n(w / h, 3), "", "INR", "num")])


def grid_calculator(inputs, schema):
    mode = inputs.get("mode", "auto-fit")
    columns = int(_clamp(f.numval(inputs.get("columns"), 3), 1, 24))
    gap = f.numval(inputs.get("gap"), 16)
    minimum = f.numval(inputs.get("min"), 240)
    maxw = f.numval(inputs.get("max"), 1200)
    if mode == "fixed":
        cols = "repeat({}, 1fr)".format(columns)
        display = "grid"
    else:
        cols = "repeat({}, minmax({}px, 1fr))".format(mode, _n(minimum, 0))
        display = "grid"
    css = (
        ".grid {{\n"
        "  display: {};\n"
        "  grid-template-columns: {};\n"
        "  gap: {}px;\n"
        "  max-width: {}px;\n"
        "  margin-inline: auto;\n"
        "}}".format(display, cols, _n(gap), _n(maxw, 0))
    )
    return _vm("CSS grid", css, value=mode,
               cards=[f.card("Columns", "repeat({}, …)".format(columns) if mode == "fixed" else mode, "", "INR", "text"),
                      f.card("Gap", "{}px".format(_n(gap)), "", "INR", "text"),
                      f.card("Min track", "{}px".format(_n(minimum, 0)), "", "INR", "text")])


def resolution_calculator(inputs, schema):
    w = f.numval(inputs.get("width"), 1920)
    h = f.numval(inputs.get("height"), 1080)
    diag = f.numval(inputs.get("diagonal"), 24) or 1
    ppi = math.sqrt(w * w + h * h) / diag
    mp = (w * h) / 1_000_000.0
    css = (
        "/* {w}×{h} on a {d}\" display */\n"
        ":root {{\n"
        "  --ppi: {ppi};\n"
        "  --megapixels: {mp};\n"
        "}}".format(w=_n(w, 0), h=_n(h, 0), d=_n(diag, 1), ppi=_n(ppi), mp=_n(mp, 2))
    )
    return _vm("Resolution", css, value="{} PPI".format(_n(ppi, 1)),
               cards=[f.card("Pixels", "{} × {}".format(_n(w, 0), _n(h, 0)), "", "INR", "text"),
                      f.card("Megapixels", "{} MP".format(_n(mp, 2)), "", "INR", "num"),
                      f.card("PPI", _n(ppi, 1), "", "INR", "num")])


def dpi_calculator(inputs, schema):
    w = f.numval(inputs.get("width"), 1920)
    h = f.numval(inputs.get("height"), 1080)
    diag = f.numval(inputs.get("diagonal"), 24) or 1
    dpi = math.sqrt(w * w + h * h) / diag
    css = (
        ":root {{\n"
        "  --dpi: {dpi};\n"
        "  --dot-pitch-mm: {pitch};\n"
        "}}".format(dpi=_n(dpi), pitch=_n(25.4 / dpi, 4))
    )
    return _vm("DPI", css, value="{} DPI".format(_n(dpi, 1)),
               cards=[f.card("DPI", _n(dpi, 1), "", "INR", "num"),
                      f.card("Dot pitch", "{} mm".format(_n(25.4 / dpi, 4)), "", "INR", "num"),
                      f.card("Diagonal", "{}\"".format(_n(diag, 1)), "", "INR", "num")])


def viewport_calculator(inputs, schema):
    px = f.numval(inputs.get("px"), 24)
    vw = f.numval(inputs.get("vw"), 1440) or 1
    vh = f.numval(inputs.get("vh"), 900) or 1
    x = px / vw * 100.0
    y = px / vh * 100.0
    css = (
        ".fluid {{\n"
        "  width: {}px;\n"
        "  width: {}vw;\n"
        "  height: {}px;\n"
        "  height: {}vh;\n"
        "}}".format(_n(px), _n(x, 4), _n(px), _n(y, 4))
    )
    return _vm("Viewport units", css, value="{}vw / {}vh".format(_n(x, 3), _n(y, 3)),
               cards=[f.card("Target", "{}px".format(_n(px)), "", "INR", "text"),
                      f.card("vw", _n(x, 4), "", "INR", "num"),
                      f.card("vh", _n(y, 4), "", "INR", "num")])


# =========================================================================== #
# colour tools
# =========================================================================== #
def color_tools(inputs, schema):
    raw = inputs.get("color") or "#3554f5"
    rgb = _parse_color(raw) or (53, 84, 245)
    h, s, l = _rgb_to_hsl(rgb)
    hexv = _rgb_to_hex(rgb)
    css_vars = []
    rows = []
    for step in (-40, -30, -20, -10, 0, 10, 20, 30, 40):
        shade = _shade(rgb, step)
        sh = _rgb_to_hex(shade)
        css_vars.append("  --color-{}: {};".format(100 + step * 2, sh))
        rows.append(["{}%".format(step), sh, "rgb({}, {}, {})".format(*shade)])
    css = ":root {\n" + "\n".join(css_vars) + "\n}"
    return _vm("Colour", css, value=hexv,
               cards=[f.card("HEX", hexv, "", "INR", "text"),
                      f.card("RGB", "rgb({}, {}, {})".format(*rgb), "", "INR", "text"),
                      f.card("HSL", "hsl({}, {}%, {}%)".format(h, s, l), "", "INR", "text")],
               stats=[f.stat("Hue", "{}°".format(h)), f.stat("Saturation", "{}%".format(s)),
                      f.stat("Lightness", "{}%".format(l))])


def contrast_checker(inputs, schema):
    fg = _parse_color(inputs.get("foreground") or "#000000") or (0, 0, 0)
    bg = _parse_color(inputs.get("background") or "#ffffff") or (255, 255, 255)
    ratio = _contrast_ratio(fg, bg)
    aa_normal = ratio >= 4.5
    aa_large = ratio >= 3.0
    aaa_normal = ratio >= 7.0
    aaa_large = ratio >= 4.5
    fg_hex = _rgb_to_hex(fg)
    bg_hex = _rgb_to_hex(bg)
    css = (
        ".text {{\n"
        "  color: {};\n"
        "  background: {};\n"
        "  /* contrast ratio: {}:1 */\n"
        "}}".format(fg_hex, bg_hex, _n(ratio, 2))
    )
    return _vm("Contrast", css, value="{}:1".format(_n(ratio, 2)),
               cards=[f.card("AA normal (4.5)", "Pass" if aa_normal else "Fail", "", "INR", "text"),
                      f.card("AAA normal (7)", "Pass" if aaa_normal else "Fail", "", "INR", "text"),
                      f.card("AA large (3)", "Pass" if aa_large else "Fail", "", "INR", "text"),
                      f.card("AAA large (4.5)", "Pass" if aaa_large else "Fail", "", "INR", "text")],
               )


# =========================================================================== #
# schemas + engine map
# =========================================================================== #
def _unit_select(fid, label, default="px"):
    return _select(fid, label, [("px", "Pixels (px)"), ("rem", "Rem"), ("%", "Percent (%)"), ("em", "Em")], default)


TOOLS = [
    _schema("border-radius", "Border Radius Generator", "Generate a CSS border-radius and preview the rounded shape.",
            "border radius, rounded corners css",
            [_field("radius", "Radius", "number", 16, min=0, max=400, step=1, slider=True),
             _unit_select("unit", "Unit", "px")]),
    _schema("rounded-corners", "Rounded Corners Generator", "Set each corner radius independently and get the CSS shorthand.",
            "rounded corners, border-radius shorthand",
            [_field("tl", "Top-left", "number", 16, min=0, max=400, step=1),
             _field("tr", "Top-right", "number", 16, min=0, max=400, step=1),
             _field("br", "Bottom-right", "number", 16, min=0, max=400, step=1),
             _field("bl", "Bottom-left", "number", 16, min=0, max=400, step=1),
             _unit_select("unit", "Unit", "px")]),
    _schema("css-shadow", "CSS box-shadow Generator", "Build a box-shadow from offset, blur, spread and colour.",
            "box shadow, css shadow generator",
            [_field("x", "Offset X", "number", 0, min=-100, max=100, step=1),
             _field("y", "Offset Y", "number", 8, min=-100, max=100, step=1),
             _field("blur", "Blur", "number", 24, min=0, max=200, step=1, slider=True),
             _field("spread", "Spread", "number", 0, min=-100, max=100, step=1),
             _color_field("color", "Shadow colour", "#000000"),
             _field("opacity", "Opacity", "number", 0.25, min=0, max=1, step=0.01, slider=True),
             _field("inset", "Inset", "checkbox", False)]),
    _schema("shadow", "Layered Shadow Generator", "Stack multiple shadows for depth, like the popular shadow libraries.",
            "layered shadow, depth shadow css",
            [_field("x", "Offset X", "number", 0, min=0, max=20, step=1),
             _field("y", "Offset Y", "number", 1, min=0, max=20, step=1),
             _field("blur", "Base blur", "number", 2, min=0, max=40, step=1),
             _field("spread", "Spread", "number", 0, min=-20, max=20, step=1),
             _color_field("color", "Shadow colour", "#0f172a"),
             _field("opacity", "Opacity", "number", 0.08, min=0, max=0.5, step=0.01),
             _field("layers", "Layers", "number", 4, min=1, max=6, step=1, slider=True)]),
    _schema("text-shadow-generator", "Text Shadow Generator", "Add depth or a soft glow to text with text-shadow.",
            "text shadow generator",
            [_field("x", "Offset X", "number", 0, min=-50, max=50, step=1),
             _field("y", "Offset Y", "number", 2, min=-50, max=50, step=1),
             _field("blur", "Blur", "number", 4, min=0, max=60, step=1, slider=True),
             _color_field("color", "Shadow colour", "#000000"),
             _field("opacity", "Opacity", "number", 0.35, min=0, max=1, step=0.01, slider=True)]),
    _schema("gradient-generator", "CSS Gradient Generator", "Create linear, radial and conic gradients with multiple colour stops.",
            "css gradient, linear gradient, radial gradient, conic gradient",
            [_select("type", "Type", [("linear", "Linear"), ("radial", "Radial"), ("conic", "Conic")], "linear"),
             _field("angle", "Angle (deg)", "number", 135, min=0, max=360, step=1, slider=True),
             _field("px", "Centre X %", "number", 50, min=0, max=100, step=1),
             _field("py", "Centre Y %", "number", 50, min=0, max=100, step=1),
             _color_field("color1", "Colour 1", "#3554f5"),
             _color_field("color2", "Colour 2", "#8b5cf6"),
             _color_field("color3", "Colour 3 (optional)", ""),
             _field("stop1", "Stop 1 %", "number", 0, min=0, max=100, step=1),
             _field("stop2", "Stop 2 %", "number", 100, min=0, max=100, step=1),
             _field("stop3", "Stop 3 %", "number", 50, min=0, max=100, step=1)]),
    _schema("mesh-gradient-generator", "Mesh Gradient Generator", "Layered radial gradients that blend into a soft mesh background.",
            "mesh gradient, aurora background css",
            [_color_field("base", "Base colour", "#0f172a"),
             _field("blobs", "Blobs", "number", 5, min=2, max=8, step=1, slider=True),
             _field("spread", "Spread %", "number", 60, min=0, max=200, step=5),
             _field("seed", "Seed", "number", 7, min=0, max=9999, step=1)]),
    _schema("glassmorphism-generator", "Glassmorphism Generator", "Frosted glass panels with backdrop-filter blur and translucency.",
            "glassmorphism, frosted glass css, backdrop-filter",
            [_color_field("tint", "Tint colour", "#ffffff"),
             _field("opacity", "Fill opacity", "number", 0.15, min=0, max=1, step=0.01, slider=True),
             _field("blur", "Blur", "number", 12, min=0, max=40, step=1, slider=True),
             _field("border", "Border opacity", "number", 0.3, min=0, max=1, step=0.01),
             _field("radius", "Radius", "number", 20, min=0, max=60, step=1),
             _field("shadow", "Shadow opacity", "number", 0.1, min=0, max=0.6, step=0.01)]),
    _schema("neumorphism-generator", "Neumorphism Generator", "Soft UI surfaces with paired light and dark shadows.",
            "neumorphism, soft ui css",
            [_color_field("base", "Surface colour", "#e0e5ec"),
             _field("size", "Distance", "number", 16, min=2, max=60, step=1, slider=True),
             _field("blur", "Blur", "number", 32, min=4, max=120, step=1, slider=True),
             _field("intensity", "Intensity", "number", 0.18, min=0, max=0.5, step=0.01),
             _field("radius", "Radius", "number", 24, min=0, max=80, step=1),
             _select("shape", "Shape", [("flat", "Flat"), ("concave", "Concave"), ("convex", "Convex"), ("pressed", "Pressed")], "flat")]),
    _schema("neo-brutalism-generator", "Neo-Brutalism Generator", "Bold blocks, hard offset shadows and thick borders.",
            "neo brutalism css, hard shadow",
            [_color_field("bg", "Background", "#ffe066"),
             _color_field("fg", "Text", "#111111"),
             _color_field("accent", "Border / shadow", "#111111"),
             _field("offset", "Shadow offset", "number", 6, min=0, max=24, step=1, slider=True),
             _field("border", "Border width", "number", 3, min=0, max=12, step=1),
             _field("radius", "Radius", "number", 0, min=0, max=30, step=1)]),
    _schema("css-blob-generator", "CSS Blob Generator", "Organic blob shapes from eight-value border-radius.",
            "css blob, blob shape generator",
            [_field("smoothing", "Smoothing %", "number", 30, min=5, max=45, step=1, slider=True),
             _field("seed", "Seed", "number", 3, min=0, max=9999, step=1)]),
    _schema("css-button-generator", "CSS Button Generator", "Style a reusable button with hover and focus states.",
            "css button generator, button style",
            [_color_field("bg", "Background", "#3554f5"),
             _color_field("fg", "Text", "#ffffff"),
             _color_field("hover", "Hover background", "#2440d8"),
             _field("px", "Padding X", "number", 24, min=4, max=80, step=1, slider=True),
             _field("py", "Padding Y", "number", 12, min=2, max=40, step=1),
             _field("radius", "Radius", "number", 10, min=0, max=40, step=1),
             _field("size", "Font size", "number", 16, min=10, max=32, step=1),
             _field("weight", "Font weight", "number", 600, min=100, max=900, step=100)]),
    _schema("css-pattern-generator", "CSS Pattern Generator", "Seamless background patterns built from gradients.",
            "css pattern, background pattern generator",
            [_select("kind", "Pattern", [("stripes", "Stripes"), ("dots", "Dots"), ("grid", "Grid"),
                                         ("checker", "Checker"), ("diagonal", "Diagonal"), ("zigzag", "Zigzag")], "stripes"),
             _field("size", "Tile size", "number", 24, min=4, max=120, step=1, slider=True),
             _field("thickness", "Line width", "number", 2, min=1, max=20, step=1),
             _color_field("color", "Pattern colour", "#3554f5"),
             _color_field("bg", "Background", "#ffffff")]),
    _schema("pattern-generator", "Pattern Generator", "Generate seamless CSS background patterns in one click.",
            "background pattern generator, css pattern",
            [_select("kind", "Pattern", [("dots", "Dots"), ("stripes", "Stripes"), ("grid", "Grid"),
                                         ("checker", "Checker"), ("diagonal", "Diagonal"), ("zigzag", "Zigzag")], "dots"),
             _field("size", "Tile size", "number", 24, min=4, max=120, step=1, slider=True),
             _field("thickness", "Line width", "number", 2, min=1, max=20, step=1),
             _color_field("color", "Pattern colour", "#3554f5"),
             _color_field("bg", "Background", "#ffffff")]),
    _schema("css-noise-generator", "CSS Noise Generator", "Grainy noise overlay via inline SVG turbulence.",
            "css noise, grain overlay, svg noise",
            [_field("opacity", "Noise opacity", "number", 0.4, min=0.05, max=1, step=0.05, slider=True),
             _field("frequency", "Base frequency", "number", 0.8, min=0.1, max=2, step=0.05),
             _field("layer", "Layer opacity", "number", 0.5, min=0.05, max=1, step=0.05),
             _color_field("color", "Tint", "#000000")]),
    _schema("clamp-generator", "CSS clamp() Generator", "Fluid values that scale between two viewport sizes.",
            "css clamp generator, fluid typography",
            [_field("min", "Minimum", "number", 16, min=1, max=200, step=1),
             _field("max", "Maximum", "number", 24, min=1, max=400, step=1),
             _field("vmin", "Viewport min (px)", "number", 320, min=200, max=2000, step=10),
             _field("vmax", "Viewport max (px)", "number", 1200, min=320, max=4000, step=10),
             _select("unit", "Unit", [("px", "px"), ("rem", "rem")], "px")]),
    _schema("px-to-rem", "px to rem Converter", "Convert pixels to rem against a configurable root font size.",
            "px to rem, rem converter",
            [_field("px", "Pixels", "number", 16, min=0, max=2000, step=1, slider=True),
             _field("root", "Root font size", "number", 16, min=1, max=64, step=1)]),
    _schema("type-scale", "Modular Type Scale", "Build a harmonious type scale from a base size and ratio.",
            "type scale, modular scale, typography",
            [_field("base", "Base size", "number", 16, min=6, max=48, step=1),
             _select("ratio", "Ratio", [(k, "{} — {}".format(k, v)) for k, v in _RATIOS.items()], "1.25"),
             _field("steps", "Steps each way", "number", 5, min=1, max=10, step=1, slider=True),
             _select("unit", "Unit", [("rem", "rem"), ("px", "px")], "rem")]),
    _schema("spacing-calculator", "Spacing Scale Calculator", "Generate a consistent spacing scale as CSS variables.",
            "spacing scale, spacing calculator, css variables",
            [_field("base", "Base unit", "number", 4, min=1, max=32, step=1, slider=True),
             _field("count", "Steps", "number", 8, min=2, max=24, step=1, slider=True),
             _select("unit", "Unit", [("px", "px"), ("rem", "rem")], "px")]),
    _schema("responsive-font-calculator", "Responsive Font Calculator", "Fluid font sizing with clamp() and a vw slope.",
            "responsive font, fluid typography calculator",
            [_field("min", "Min font (px)", "number", 16, min=8, max=80, step=1),
             _field("max", "Max font (px)", "number", 28, min=8, max=200, step=1),
             _field("vmin", "Min viewport", "number", 360, min=200, max=2000, step=10),
             _field("vmax", "Max viewport", "number", 1440, min=320, max=4000, step=10),
             _select("unit", "Unit", [("px", "px"), ("rem", "rem")], "px")]),
    _schema("aspect-ratio", "Aspect Ratio Calculator", "Get a CSS aspect-ratio and the simplified ratio.",
            "aspect ratio calculator, css aspect-ratio",
            [_field("width", "Width", "number", 16, min=1, max=4000, step=1, slider=True),
             _field("height", "Height", "number", 9, min=1, max=4000, step=1, slider=True)]),
    _schema("grid-calculator", "CSS Grid Calculator", "Build a responsive grid template with auto-fit or fixed columns.",
            "css grid calculator, grid template, responsive grid",
            [_select("mode", "Mode", [("auto-fit", "Auto-fit"), ("auto-fill", "Auto-fill"), ("fixed", "Fixed columns")], "auto-fit"),
             _field("columns", "Columns", "number", 3, min=1, max=24, step=1, slider=True),
             _field("min", "Min track width", "number", 240, min=40, max=600, step=10, slider=True),
             _field("gap", "Gap", "number", 16, min=0, max=80, step=1, slider=True),
             _field("max", "Max width", "number", 1200, min=320, max=2400, step=20)]),
    _schema("resolution-calculator", "Resolution Calculator", "Pixels, megapixels and PPI for any screen size.",
            "resolution calculator, ppi, megapixels",
            [_field("width", "Width (px)", "number", 1920, min=1, max=16000, step=1),
             _field("height", "Height (px)", "number", 1080, min=1, max=16000, step=1),
             _field("diagonal", "Diagonal (inches)", "number", 24, min=1, max=120, step=0.1)]),
    _schema("dpi-calculator", "DPI Calculator", "Calculate dots per inch and dot pitch for a display.",
            "dpi calculator, dots per inch",
            [_field("width", "Width (px)", "number", 1920, min=1, max=16000, step=1),
             _field("height", "Height (px)", "number", 1080, min=1, max=16000, step=1),
             _field("diagonal", "Diagonal (inches)", "number", 24, min=1, max=120, step=0.1)]),
    _schema("viewport-calculator", "Viewport Unit Calculator", "Convert pixels to vw and vh for fluid layouts.",
            "viewport calculator, vw vh converter",
            [_field("px", "Value (px)", "number", 24, min=1, max=2000, step=1, slider=True),
             _field("vw", "Viewport width", "number", 1440, min=200, max=4000, step=10),
             _field("vh", "Viewport height", "number", 900, min=200, max=4000, step=10)]),
    _schema("golden-ratio", "Golden Ratio Calculator", "Derive a scale from the golden ratio φ.",
            "golden ratio calculator, phi",
            [_field("value", "Base value", "number", 100, min=1, max=10000, step=1),
             _select("unit", "Unit", [("px", "px"), ("rem", "rem")], "px")]),
    _schema("color-tools", "Color Converter & Shades", "Convert HEX, RGB and HSL and preview lighter and darker shades.",
            "color converter, hex to rgb, hsl, shades",
            [_color_field("color", "Colour", "#3554f5")]),
    _schema("contrast-checker", "WCAG Contrast Checker", "Measure the contrast ratio between two colours and check AA/AAA.",
            "contrast checker, wcag, accessibility contrast",
            [_color_field("foreground", "Foreground", "#000000"),
             _color_field("background", "Background", "#ffffff")]),
]


TOOL_ENGINES = {
    "border-radius": border_radius,
    "rounded-corners": rounded_corners,
    "css-shadow": css_shadow,
    "shadow": shadow,
    "text-shadow-generator": text_shadow_generator,
    "gradient-generator": gradient_generator,
    "mesh-gradient-generator": mesh_gradient_generator,
    "glassmorphism-generator": glassmorphism_generator,
    "neumorphism-generator": neumorphism_generator,
    "neo-brutalism-generator": neo_brutalism_generator,
    "css-blob-generator": css_blob_generator,
    "css-button-generator": css_button_generator,
    "css-pattern-generator": _pattern_tool("stripes"),
    "pattern-generator": _pattern_tool("dots"),
    "css-noise-generator": css_noise_generator,
    "clamp-generator": clamp_generator,
    "px-to-rem": px_to_rem,
    "type-scale": type_scale,
    "spacing-calculator": spacing_calculator,
    "responsive-font-calculator": responsive_font_calculator,
    "aspect-ratio": aspect_ratio,
    "grid-calculator": grid_calculator,
    "resolution-calculator": resolution_calculator,
    "dpi-calculator": dpi_calculator,
    "viewport-calculator": viewport_calculator,
    "golden-ratio": golden_ratio,
    "color-tools": color_tools,
    "contrast-checker": contrast_checker,
}
