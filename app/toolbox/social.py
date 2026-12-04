"""Social tools — character limits, captions, hashtags and styled Unicode text."""
import re
import string

from ..engine import format as f


def _schema(slug, title, desc, keywords, default="", extra_inputs=None):
    return {
        "slug": slug, "engine": slug, "category": "social", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": [],
        "inputs": ([{"id": "text", "label": "Your text", "type": "textarea", "default": default,
                     "rows": 8, "placeholder": "Paste or type here…"}] + (extra_inputs or [])),
        "related": [], "content": {},
    }


def _out(label, text, summary_value=None, cards=None, stats=None, tables=None):
    vm = {"summary": f.summary(label, "{} chars".format(len(text)) if summary_value is None else summary_value,
                               "", "INR", "text"),
          "output": {"label": label, "text": text}}
    if cards:
        vm["cards"] = cards
    if stats:
        vm["stats"] = stats
    if tables:
        vm["tables"] = tables
    return vm


# --------------------------------------------------------------------------- #
# platform limits
# --------------------------------------------------------------------------- #
PLATFORMS = [
    ("X (Twitter)", 280),
    ("Instagram", 2200),
    ("LinkedIn", 3000),
    ("TikTok", 2200),
    ("YouTube", 5000),
    ("SMS", 160),
]


def social_character_counter(inputs, schema):
    text = inputs.get("text") or ""
    n = len(text)
    rows = []
    for name, limit in PLATFORMS:
        remaining = limit - n
        status = "OK" if remaining >= 0 else "Over by {}".format(-remaining)
        rows.append([name, str(limit), str(n), str(remaining), status])
    return {
        "summary": f.summary("Characters", f.int_(n), "", "INR", "int"),
        "cards": [f.card("Characters", n, "", "INR", "int"),
                  f.card("Without spaces", len(re.sub(r"\s", "", text)), "", "INR", "int"),
                  f.card("Words", len(re.findall(r"\S+", text)), "", "INR", "int")],
        "tables": {"limits": f.table(
            ["Platform", "Limit", "Your count", "Remaining", "Status"], rows,
            "Platform character limits")},
    }


# --------------------------------------------------------------------------- #
# caption / hashtag / line-break / thread
# --------------------------------------------------------------------------- #
def caption_formatter(inputs, schema):
    text = (inputs.get("text") or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in text.split("\n")]
    cleaned, blanks = [], 0
    for ln in lines:
        if ln == "":
            blanks += 1
            if blanks <= 1:
                cleaned.append("")
        else:
            blanks = 0
            cleaned.append(ln)
    result = "\n".join(cleaned).strip("\n")
    # keep hashtags from gluing to the preceding word
    result = re.sub(r"(\w)(#\w+)", r"\1 \2", result)
    result = re.sub(r"[ \t]{2,}", " ", result)
    return _out("Formatted caption", result)


def _pascal_tag(tag):
    tag = re.sub(r"[^0-9A-Za-z]+", " ", tag).strip()
    if not tag:
        return ""
    words = []
    for part in tag.split():
        pieces = re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", part)
        words.extend(pieces or [part])
    return "#" + "".join(w[:1].upper() + w[1:].lower() for w in words)


def hashtag_formatter(inputs, schema):
    text = inputs.get("text") or ""
    raw = re.findall(r"#([A-Za-z0-9_]+)", text)
    if not raw:
        raw = re.split(r"[\s,]+", text)
    seen, out = set(), []
    for item in raw:
        tag = _pascal_tag(item)
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    result = " ".join(out)
    return _out("Hashtags", result, summary_value="{} hashtags".format(len(out)),
                cards=[f.card("Hashtags", len(out), "", "INR", "int")])


def line_break_formatter(inputs, schema):
    text = (inputs.get("text") or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    return _out("With blank lines", "\n\n".join(lines))


def thread_splitter(inputs, schema):
    text = (inputs.get("text") or "").strip()
    limit = int(f.numval(inputs.get("max_chars"), 280))
    limit = max(20, limit)
    if not text:
        chunks = [""]
    else:
        chunks, cur = [], ""
        for word in text.split():
            if cur and len(cur) + 1 + len(word) > limit:
                chunks.append(cur)
                cur = word
            else:
                cur = (cur + " " + word).strip()
        if cur:
            chunks.append(cur)
    total = len(chunks)
    result = "\n\n".join("{}/{}  {}".format(i + 1, total, c) for i, c in enumerate(chunks))
    return _out("Thread ({} parts)".format(total), result,
                summary_value="{} parts".format(total),
                cards=[f.card("Parts", total, "", "INR", "int"),
                       f.card("Limit", limit, "", "INR", "int")])


# --------------------------------------------------------------------------- #
# styled Unicode text
# --------------------------------------------------------------------------- #
def _math_map(upper_base, lower_base, digit_base=None,
              upper_exc=None, lower_exc=None, digit_exc=None):
    upper_exc, lower_exc, digit_exc = upper_exc or {}, lower_exc or {}, digit_exc or {}
    mapping = {}
    for i in range(26):
        up, lo = chr(65 + i), chr(97 + i)
        mapping[up] = upper_exc.get(up, chr(upper_base + i))
        mapping[lo] = lower_exc.get(lo, chr(lower_base + i))
    if digit_base is not None:
        for i in range(10):
            mapping[str(i)] = digit_exc.get(str(i), chr(digit_base + i))
    return mapping


BOLD = _math_map(0x1D400, 0x1D41A, 0x1D7CE)
ITALIC = _math_map(0x1D434, 0x1D44E, lower_exc={"h": "\u210e"})
FANCY = _math_map(0x1D4D0, 0x1D4EA)  # mathematical bold script
CURSIVE = _math_map(
    0x1D49C, 0x1D4B6,
    upper_exc={"B": "\u212c", "E": "\u2130", "F": "\u2131", "H": "\u210b",
               "I": "\u2110", "L": "\u2112", "M": "\u2133", "R": "\u211b"},
    lower_exc={"e": "\u212f", "g": "\u210a", "o": "\u2134"},
)

SMALL_CAPS = {
    "a": "\u1d00", "b": "\u0299", "c": "\u1d04", "d": "\u1d05", "e": "\u1d07",
    "f": "\ua730", "g": "\u0262", "h": "\u029c", "i": "\u026a", "j": "\u1d0a",
    "k": "\u1d0b", "l": "\u029f", "m": "\u1d0d", "n": "\u0274", "o": "\u1d0f",
    "p": "\u1d18", "q": "\u01eb", "r": "\u0280", "s": "\ua731", "t": "\u1d1b",
    "u": "\u1d1c", "v": "\u1d20", "w": "\u1d21", "x": "x", "y": "\u028f",
    "z": "\u1d22",
}
SMALL_CAPS.update({k.upper(): v for k, v in list(SMALL_CAPS.items())})

UPSIDE_DOWN = {
    "a": "\u0250", "b": "q", "c": "\u0254", "d": "p", "e": "\u01dd", "f": "\u025f",
    "g": "\u0183", "h": "\u0265", "i": "\u1d09", "j": "\u027e", "k": "\u029e",
    "l": "l", "m": "\u026f", "n": "u", "o": "o", "p": "d", "q": "b", "r": "\u0279",
    "s": "s", "t": "\u0287", "u": "n", "v": "\u028c", "w": "\u028d", "x": "x",
    "y": "\u028e", "z": "z",
    "A": "\u2200", "B": "\u15fa", "C": "\u0186", "D": "\u15e1", "E": "\u018e",
    "F": "\u2132", "G": "\u05e4", "H": "H", "I": "I", "J": "\u017f", "K": "\u029e",
    "L": "\u02e5", "M": "W", "N": "N", "O": "O", "P": "\u0500", "Q": "\u038c",
    "R": "\u1d1a", "S": "S", "T": "\u22a5", "U": "\u2229", "V": "\u039b",
    "W": "M", "X": "X", "Y": "\u2144", "Z": "Z",
    "0": "0", "1": "\u0196", "2": "\u1105", "3": "\u0190", "4": "\u3123",
    "5": "\u03db", "6": "9", "7": "\u3125", "8": "8", "9": "6",
    ".": "\u02d9", ",": "'", "?": "\u00bf", "!": "\u00a1", "'": ",", '"': "\u201e",
    ";": "\u061b", "(": ")", ")": "(", "[": "]", "]": "[", "{": "}", "}": "{",
    "<": ">", ">": "<", "&": "\u214b", "_": "\u203e",
}

BUBBLE = {}
for _i, _c in enumerate(string.ascii_uppercase):
    BUBBLE[_c] = chr(0x24B6 + _i)
for _i, _c in enumerate(string.ascii_lowercase):
    BUBBLE[_c] = chr(0x24D0 + _i)
BUBBLE["0"] = "\u24ea"
for _i in range(1, 10):
    BUBBLE[str(_i)] = chr(0x2460 + _i - 1)


def _translate(text, mapping):
    return "".join(mapping.get(ch, ch) for ch in text)


def _styled(label, mapping):
    def fn(inputs, schema):
        return _out(label, _translate(inputs.get("text") or "", mapping))
    return fn


def strikethrough_text(inputs, schema):
    text = inputs.get("text") or ""
    result = "".join(ch if ch in " \n" else ch + "\u0336" for ch in text)
    return _out("Strikethrough", result)


def upside_down_text(inputs, schema):
    text = inputs.get("text") or ""
    return _out("Upside down", _translate(text, UPSIDE_DOWN)[::-1])


def smart_quotes(inputs, schema):
    text = inputs.get("text") or ""
    result, prev = [], ""
    openers = "([{<\u2014\u2013-"
    for ch in text:
        if ch == '"':
            result.append("\u201c" if prev == "" or prev.isspace() or prev in openers else "\u201d")
        elif ch == "'":
            result.append("\u2018" if prev == "" or prev.isspace() or prev in openers else "\u2019")
        else:
            result.append(ch)
        prev = ch
    return _out("Smart quotes", "".join(result))


# --------------------------------------------------------------------------- #
TOOLS = [
    _schema("social-character-counter", "Social Character Counter",
            "Count characters against the limits of X, Instagram, LinkedIn, TikTok, YouTube and SMS.",
            "character counter, twitter 280, instagram caption limit", "Hello world!"),
    _schema("caption-formatter", "Caption Formatter",
            "Tidy line breaks, spacing and glued-on hashtags in a caption.",
            "caption formatter, clean caption"),
    _schema("hashtag-formatter", "Hashtag Formatter",
            "Normalise hashtags to PascalCase and remove duplicates.",
            "hashtag formatter, hashtag generator", "my cool tag #another_tag #mycooltag"),
    _schema("line-break-formatter", "Line Break Formatter",
            "Insert blank lines between lines for a cleaner post.",
            "line break formatter, add blank lines"),
    _schema("thread-splitter", "Thread Splitter",
            "Split long text into numbered chunks that fit a character limit.",
            "thread splitter, tweet splitter, thread generator", "",
            extra_inputs=[{"id": "max_chars", "label": "Max characters per part", "type": "number",
                           "default": 280, "min": 20, "max": 5000, "step": 1}]),
    _schema("bold-text-generator", "Bold Text Generator",
            "Turn text into Unicode bold characters you can paste anywhere.",
            "bold text generator, unicode bold", "Hello World"),
    _schema("italic-text-generator", "Italic Text Generator",
            "Turn text into Unicode italic characters.",
            "italic text generator, unicode italic", "Hello World"),
    _schema("strikethrough-text", "Strikethrough Text",
            "Add a strike-through line to every character.",
            "strikethrough text generator", "Hello World"),
    _schema("small-caps-text", "Small Caps Text",
            "Convert text into Unicode small capitals.",
            "small caps text generator", "Hello World"),
    _schema("fancy-text-generator", "Fancy Text Generator",
            "Turn text into a fancy bold-script Unicode style.",
            "fancy text generator, stylish text", "Hello World"),
    _schema("cursive-text-generator", "Cursive Text Generator",
            "Turn text into a cursive script Unicode style.",
            "cursive text generator, script text", "Hello World"),
    _schema("upside-down-text", "Upside Down Text",
            "Flip text upside down using mirrored Unicode characters.",
            "upside down text, flip text", "Hello World"),
    _schema("bubble-text", "Bubble Text Generator",
            "Wrap every character in a circle with enclosed alphanumerics.",
            "bubble text, circled text", "Hello World"),
    _schema("smart-quotes", "Smart Quotes Converter",
            "Convert straight quotes to typographic curly quotes.",
            "smart quotes, curly quotes", '"Hello", she said. It\'s a \'test\'.'),
]

TOOL_ENGINES = {
    "social-character-counter": social_character_counter,
    "caption-formatter": caption_formatter,
    "hashtag-formatter": hashtag_formatter,
    "line-break-formatter": line_break_formatter,
    "thread-splitter": thread_splitter,
    "bold-text-generator": _styled("Bold", BOLD),
    "italic-text-generator": _styled("Italic", ITALIC),
    "strikethrough-text": strikethrough_text,
    "small-caps-text": _styled("Small caps", SMALL_CAPS),
    "fancy-text-generator": _styled("Fancy", FANCY),
    "cursive-text-generator": _styled("Cursive", CURSIVE),
    "upside-down-text": upside_down_text,
    "bubble-text": _styled("Bubble", BUBBLE),
    "smart-quotes": smart_quotes,
}
