"""Color tools — generating, converting, extracting and checking colours."""
import colorsys
import random
import re
from urllib.parse import quote

from ..engine import format as f


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _schema(slug, title, desc, keywords, inputs=None, default=""):
    return {
        "slug": slug, "engine": slug, "category": "color", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": [],
        "inputs": inputs if inputs is not None else [],
        "related": [], "content": {},
    }


def _out(label, text, summary=None):
    s = summary if summary is not None else (text if len(text) <= 80 else text[:77] + "…")
    return {"summary": f.summary(label, s, "", "INR", "text"),
            "output": {"label": label, "text": text}}


def _int(v, default=0):
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return default


def _parse(value, default=(59, 130, 246)):
    """Coerce a hex/rgb colour string into an ``(r, g, b)`` tuple of ints 0-255."""
    s = str(value or "").strip().lower()
    if not s:
        return default
    m = re.match(r"rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})", s)
    if m:
        return tuple(min(255, max(0, int(x))) for x in m.groups())
    h = s.lstrip("#")
    if re.fullmatch(r"[0-9a-f]{3}", h):
        h = "".join(c * 2 for c in h)
    m = re.search(r"([0-9a-f]{6})", h)
    if m:
        h = m.group(1)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return default


def _hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*[min(255, max(0, _int(c))) for c in rgb])


def _hsl(rgb):
    r, g, b = [c / 255.0 for c in rgb]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return h, l, s


def _hsl_str(rgb):
    h, l, s = _hsl(rgb)
    return "hsl({:.0f}, {:.0f}%, {:.0f}%)".format(h * 360, s * 100, l * 100)


def _from_hls(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, min(1.0, max(0.0, l)), min(1.0, max(0.0, s)))
    return _hex((round(r * 255), round(g * 255), round(b * 255)))


def _line(rgb, extra=None):
    txt = "{}  rgb({}, {}, {})  {}".format(_hex(rgb), rgb[0], rgb[1], rgb[2], _hsl_str(rgb))
    return txt + (("  " + extra) if extra else "")


# --------------------------------------------------------------------------- #
# generators
# --------------------------------------------------------------------------- #
def random_color(inputs, schema):
    rgb = (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))
    text = "{}\nrgb({}, {}, {})\n{}".format(_hex(rgb), rgb[0], rgb[1], rgb[2], _hsl_str(rgb))
    return _out("Random colour", text, summary=_hex(rgb))


def random_hex(inputs, schema):
    h = "#{:06x}".format(random.randint(0, 0xFFFFFF))
    return _out("Random hex", h, summary=h)


def palette_generator(inputs, schema):
    base = _parse(inputs.get("color"), (59, 130, 246))
    scheme = str(inputs.get("scheme") or "complementary")
    h, l, s = _hsl(base)
    rows = []
    if scheme == "complementary":
        rows = [("Base", h, l, s), ("Complement", h + 0.5, l, s)]
    elif scheme == "analogous":
        rows = [("Analogous −30°", h - 1 / 12.0, l, s), ("Base", h, l, s),
                ("Analogous +30°", h + 1 / 12.0, l, s)]
    elif scheme == "triadic":
        rows = [("Base", h, l, s), ("Triad +120°", h + 1 / 3.0, l, s),
                ("Triad +240°", h + 2 / 3.0, l, s)]
    else:  # monochromatic
        for frac, name in ((0.2, "Shade 20%"), (0.35, "Shade 35%"), (0.5, "Base"),
                           (0.65, "Tint 65%"), (0.8, "Tint 80%")):
            rows.append((name, h, frac, s))
    out = ["{} palette from {}".format(scheme.capitalize(), _hex(base)), ""]
    for name, hh, ll, ss in rows:
        out.append("{:<16} {}".format(name, _from_hls(hh, ll, ss)))
    return _out("{} palette".format(scheme.capitalize()), "\n".join(out),
                summary="{} colours".format(len(rows)))


def color_extractor(inputs, schema):
    text = str(inputs.get("text") or "")
    found = []
    for m in re.findall(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", text):
        h = m.lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        found.append("#" + h.lower())
    for m in re.findall(r"rgba?\(\s*\d{1,3}\s*[, ]\s*\d{1,3}\s*[, ]\s*\d{1,3}", text):
        nums = re.findall(r"\d{1,3}", m)
        if len(nums) >= 3:
            found.append(_hex(tuple(int(x) for x in nums[:3])))
    seen, uniq = set(), []
    for c in found:
        if c not in seen:
            seen.add(c)
            uniq.append(c)
    if not uniq:
        return _out("Colours found: 0", "No colours found. Paste CSS or a list of hex codes.",
                    summary="0 colours")
    return _out("Colours found: {}".format(len(uniq)), "\n".join(uniq),
                summary="{} colours".format(len(uniq)))


_MATRICES = {
    "protanopia": [[0.567, 0.433, 0.0], [0.558, 0.442, 0.0], [0.0, 0.242, 0.758]],
    "deuteranopia": [[0.625, 0.375, 0.0], [0.70, 0.30, 0.0], [0.0, 0.30, 0.70]],
    "tritanopia": [[0.95, 0.05, 0.0], [0.0, 0.433, 0.567], [0.0, 0.475, 0.525]],
}


def color_blindness_simulator(inputs, schema):
    rgb = _parse(inputs.get("color"), (59, 130, 246))
    kind = str(inputs.get("type") or "deuteranopia")
    m = _MATRICES.get(kind, _MATRICES["deuteranopia"])
    sim = tuple(min(255, max(0, round(m[i][0] * rgb[0] + m[i][1] * rgb[1] + m[i][2] * rgb[2])))
                for i in range(3))
    text = ("Original   {}\n"
            "{}   {}").format(_line(rgb), kind.capitalize(), _line(sim))
    return _out("{} simulation".format(kind.capitalize()), text, summary=_hex(sim))


def duotone_generator(inputs, schema):
    shadow = _parse(inputs.get("shadow"), (30, 30, 120))
    highlight = _parse(inputs.get("highlight"), (250, 200, 90))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg"><filter id="duotone" '
           'color-interpolation-filters="sRGB">'
           '<feColorMatrix type="matrix" values="0.2126 0.7152 0.0722 0 0 '
           '0.2126 0.7152 0.0722 0 0 0.2126 0.7152 0.0722 0 0 0 0 0 1 0"/>'
           '<feComponentTransfer>'
           '<feFuncR type="table" tableValues="{r1:.3f} {r2:.3f}"/>'
           '<feFuncG type="table" tableValues="{g1:.3f} {g2:.3f}"/>'
           '<feFuncB type="table" tableValues="{b1:.3f} {b2:.3f}"/>'
           '</feComponentTransfer></filter></svg>').format(
        r1=shadow[0] / 255.0, r2=highlight[0] / 255.0,
        g1=shadow[1] / 255.0, g2=highlight[1] / 255.0,
        b1=shadow[2] / 255.0, b2=highlight[2] / 255.0)
    css = (".duotone {{\n"
           "  filter: url('data:image/svg+xml;utf8,{}');\n"
           "}}").format(quote(svg, safe=""))
    text = ("/* Shadow {} · Highlight {} */\n\n{}").format(_hex(shadow), _hex(highlight), css)
    return _out("Duotone CSS filter", text, summary="{} → {}".format(_hex(shadow), _hex(highlight)))


def hue_shift(inputs, schema):
    rgb = _parse(inputs.get("color"), (59, 130, 246))
    deg = f.clamp(f.numval(inputs.get("degrees"), 30), -360, 360)
    h, l, s = _hsl(rgb)
    nh = (h + deg / 360.0) % 1.0
    shifted = _from_hls(nh, l, s)
    ramp = [_from_hls(nh, l, s) for _ in (0,)]
    text = ("Base     {}\n"
            "Shifted  {}  ({}°)\n\n"
            "Ramp\n{}\n{}").format(
        _line(rgb), _line(_parse(shifted)), deg,
        ", ".join(_from_hls(nh, min(1.0, max(0.05, l + d / 100.0)), s) for d in (-20, -10, 0, 10, 20)),
        shifted)
    return _out("Hue shifted {}°".format(deg), text, summary=shifted)


# --------------------------------------------------------------------------- #
# contrast
# --------------------------------------------------------------------------- #
def _luminance(rgb):
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def color_contrast(inputs, schema):
    fg = _parse(inputs.get("foreground"), (17, 24, 39))
    bg = _parse(inputs.get("background"), (255, 255, 255))
    l1, l2 = _luminance(fg), _luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    ratio = (hi + 0.05) / (lo + 0.05)

    def mark(ok):
        return "Pass" if ok else "Fail"

    text = ("Foreground  {}\n"
            "Background  {}\n\n"
            "Contrast ratio  {:.2f}:1\n\n"
            "WCAG AA   normal text (≥ 4.5)  {}\n"
            "WCAG AA   large text  (≥ 3.0)  {}\n"
            "WCAG AAA  normal text (≥ 7.0)  {}\n"
            "WCAG AAA  large text  (≥ 4.5)  {}").format(
        _hex(fg), _hex(bg), ratio,
        mark(ratio >= 4.5), mark(ratio >= 3.0), mark(ratio >= 7.0), mark(ratio >= 4.5))
    return _out("Contrast {:.2f}:1".format(ratio), text, summary="{:.2f}:1".format(ratio))


# --------------------------------------------------------------------------- #
TOOLS = [
    _schema("random-color", "Random Color Generator", "Generate a random colour with HEX, RGB and HSL values.",
            "random color, random colour generator"),
    _schema("random-hex", "Random Hex Code Generator", "Generate a random #RRGGBB hex colour.",
            "random hex, hex code generator"),
    _schema("palette-generator", "Color Palette Generator",
            "Build complementary, analogous, triadic or monochromatic palettes from a base colour.",
            "color palette generator, complementary, analogous, triadic, monochromatic",
            inputs=[{"id": "color", "label": "Base colour", "type": "text", "default": "#3b82f6"},
                    {"id": "scheme", "label": "Scheme", "type": "select", "default": "complementary",
                     "options": [{"value": "complementary", "label": "Complementary"},
                                 {"value": "analogous", "label": "Analogous"},
                                 {"value": "triadic", "label": "Triadic"},
                                 {"value": "monochromatic", "label": "Monochromatic"}]}]),
    _schema("color-extractor", "Color Extractor", "Pull every colour out of pasted CSS or a list of hex codes.",
            "color extractor, css colors, hex extractor",
            inputs=[{"id": "text", "label": "CSS or colour list", "type": "textarea", "rows": 8,
                     "default": "#3b82f6\nbackground: #ffffff;\ncolor: rgb(17, 24, 39);",
                     "placeholder": "Paste CSS or hex codes…"}]),
    _schema("color-blindness-simulator", "Color Blindness Simulator",
            "Simulate how a colour looks with protanopia, deuteranopia or tritanopia.",
            "color blindness simulator, protanopia, deuteranopia, tritanopia",
            inputs=[{"id": "color", "label": "Colour", "type": "text", "default": "#e11d48"},
                    {"id": "type", "label": "Type", "type": "select", "default": "deuteranopia",
                     "options": [{"value": "protanopia", "label": "Protanopia (red)"},
                                 {"value": "deuteranopia", "label": "Deuteranopia (green)"},
                                 {"value": "tritanopia", "label": "Tritanopia (blue)"}]}]),
    _schema("duotone-generator", "Duotone Generator", "Emit a CSS filter that maps luminance to a two-colour duotone.",
            "duotone generator, css duotone filter",
            inputs=[{"id": "shadow", "label": "Shadow colour", "type": "text", "default": "#1e1e78"},
                    {"id": "highlight", "label": "Highlight colour", "type": "text", "default": "#facc15"}]),
    _schema("hue-shift", "Hue Shift", "Rotate a colour's hue by a number of degrees.",
            "hue shift, colour rotation",
            inputs=[{"id": "color", "label": "Colour", "type": "text", "default": "#3b82f6"},
                    {"id": "degrees", "label": "Degrees", "type": "number", "default": 30,
                     "min": -360, "max": 360, "step": 1, "slider": True}]),
    _schema("color-contrast", "Color Contrast Checker", "Check the WCAG contrast ratio between two colours.",
            "color contrast, wcag contrast, accessibility",
            inputs=[{"id": "foreground", "label": "Foreground", "type": "text", "default": "#111827"},
                    {"id": "background", "label": "Background", "type": "text", "default": "#ffffff"}]),
]

TOOL_ENGINES = {
    "random-color": random_color,
    "random-hex": random_hex,
    "palette-generator": palette_generator,
    "color-extractor": color_extractor,
    "color-blindness-simulator": color_blindness_simulator,
    "duotone-generator": duotone_generator,
    "hue-shift": hue_shift,
    "color-contrast": color_contrast,
}
