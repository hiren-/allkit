"""Random tools — numbers, strings, pickers, dice, names, tokens and dates."""
import base64
import random
import string
import uuid
from datetime import datetime, timedelta

from ..engine import format as f


def _schema(slug, title, desc, keywords, inputs=None):
    return {
        "slug": slug, "engine": slug, "category": "random", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": [],
        "inputs": inputs or [],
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


def _int_input(inputs, key, default, lo, hi):
    n = int(f.numval(inputs.get(key), default))
    return max(lo, min(n, hi))


# --------------------------------------------------------------------------- #
def random_number(inputs, schema):
    lo = f.numval(inputs.get("min"), 1)
    hi = f.numval(inputs.get("max"), 100)
    if hi < lo:
        lo, hi = hi, lo
    count = _int_input(inputs, "count", 1, 1, 1000)
    decimals = _int_input(inputs, "decimals", 0, 0, 10)
    values = []
    for _ in range(count):
        x = random.uniform(lo, hi)
        if decimals <= 0:
            values.append(str(int(round(x))))
        else:
            values.append(("{:.%df}" % decimals).format(x))
    return _out("Random number" + ("s" if count > 1 else ""), "\n".join(values),
                summary_value="{} value(s)".format(count),
                cards=[f.card("Count", count, "", "INR", "int"),
                       f.card("Range", "{} – {}".format(f.num0(lo), f.num0(hi)), "", "INR", "text")])


CHARSETS = {
    "alphanumeric": string.ascii_letters + string.digits,
    "letters": string.ascii_letters,
    "lowercase": string.ascii_lowercase,
    "uppercase": string.ascii_uppercase,
    "digits": string.digits,
    "hex": "0123456789abcdef",
    "symbols": "!@#$%^&*()-_=+[]{};:,.<>/?",
}


def random_string(inputs, schema):
    length = _int_input(inputs, "length", 16, 1, 4096)
    mode = inputs.get("charset") or "alphanumeric"
    if mode == "custom":
        alphabet = (inputs.get("custom") or "").strip() or CHARSETS["alphanumeric"]
    else:
        alphabet = CHARSETS.get(mode, CHARSETS["alphanumeric"])
    result = "".join(random.choice(alphabet) for _ in range(length))
    return _out("Random string", result, summary_value="{} characters".format(length),
                cards=[f.card("Length", length, "", "INR", "int"),
                       f.card("Alphabet", len(alphabet), "", "INR", "int")])


def random_picker(inputs, schema):
    text = inputs.get("text") or ""
    items = [ln.strip() for ln in text.split("\n") if ln.strip()]
    count = _int_input(inputs, "count", 1, 0, 1000)
    unique = bool(inputs.get("unique", True))
    if not items:
        return _out("Picked", "", summary_value="0 items",
                    cards=[f.card("Items", 0, "", "INR", "int")])
    if unique:
        count = min(count, len(items))
        picked = random.sample(items, count)
    else:
        picked = [random.choice(items) for _ in range(count)]
    return _out("Picked", "\n".join(picked), summary_value="{} of {}".format(len(picked), len(items)),
                cards=[f.card("Picked", len(picked), "", "INR", "int"),
                       f.card("Items", len(items), "", "INR", "int")])


def dice_roller(inputs, schema):
    count = _int_input(inputs, "count", 2, 1, 100)
    sides = _int_input(inputs, "sides", 6, 2, 1000)
    rolls = [random.randint(1, sides) for _ in range(count)]
    total = sum(rolls)
    result = "Rolls: {}\nTotal: {}".format(" ".join(str(r) for r in rolls), total)
    return _out("Dice", result, summary_value="total {}".format(total),
                cards=[f.card("Total", total, "", "INR", "int"),
                       f.card("Dice", count, "", "INR", "int"),
                       f.card("Sides", sides, "", "INR", "int")],
                tables={"rolls": f.table(["Die", "Roll"],
                                         [[str(i + 1), str(r)] for i, r in enumerate(rolls)],
                                         "Rolls")})


FIRST_NAMES = [
    "Aarav", "Aditi", "Aisha", "Arjun", "Carlos", "Chloe", "Daniel", "Dia", "Elena",
    "Ethan", "Fatima", "Grace", "Hana", "Ibrahim", "Isla", "Jack", "Kavya", "Liam",
    "Lina", "Maya", "Mia", "Noah", "Omar", "Priya", "Rahul", "Ravi", "Sara", "Sofia",
    "Tara", "Yusuf", "Zara", "Zoe",
]
LAST_NAMES = [
    "Ahmed", "Andersen", "Brown", "Chen", "Das", "Fernandez", "Garcia", "Gupta",
    "Iyer", "Johnson", "Khan", "Kim", "Kumar", "Lee", "Martinez", "Mehta", "Nguyen",
    "Patel", "Rao", "Reddy", "Rossi", "Shah", "Sharma", "Singh", "Smith", "Tanaka",
    "Verma", "Wang", "Williams", "Zhang",
]


def random_name(inputs, schema):
    count = _int_input(inputs, "count", 1, 1, 100)
    firsts = [x.strip() for x in (inputs.get("first_names") or "").split(",") if x.strip()] or FIRST_NAMES
    lasts = [x.strip() for x in (inputs.get("last_names") or "").split(",") if x.strip()] or LAST_NAMES
    names = ["{} {}".format(random.choice(firsts), random.choice(lasts)) for _ in range(count)]
    return _out("Random name" + ("s" if count > 1 else ""), "\n".join(names),
                summary_value="{} name(s)".format(count),
                cards=[f.card("Count", count, "", "INR", "int")])


def random_base64(inputs, schema):
    nbytes = _int_input(inputs, "bytes", 16, 1, 4096)
    data = bytes(random.getrandbits(8) for _ in range(nbytes))
    result = base64.b64encode(data).decode("ascii")
    return _out("Base64 token", result, summary_value="{} bytes".format(nbytes),
                cards=[f.card("Bytes", nbytes, "", "INR", "int"),
                       f.card("Length", len(result), "", "INR", "int")])


def coin_flip(inputs, schema):
    count = _int_input(inputs, "count", 1, 1, 1000)
    flips = [random.choice(["Heads", "Tails"]) for _ in range(count)]
    heads = flips.count("Heads")
    return _out("Coin flip" + ("s" if count > 1 else ""), "\n".join(flips),
                summary_value="{} flip(s)".format(count),
                cards=[f.card("Heads", heads, "", "INR", "int"),
                       f.card("Tails", count - heads, "", "INR", "int")])


def _parse_date(value, default):
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d")
    except (TypeError, ValueError):
        return default


def random_date(inputs, schema):
    start = _parse_date(inputs.get("start"), datetime(2000, 1, 1))
    end = _parse_date(inputs.get("end"), datetime(2030, 12, 31))
    if end < start:
        start, end = end, start
    picked = start + timedelta(days=random.randint(0, (end - start).days))
    return _out("Random date", "{} ({})".format(picked.strftime("%Y-%m-%d"), picked.strftime("%A")),
                summary_value=picked.strftime("%Y-%m-%d"),
                cards=[f.card("Date", picked.strftime("%Y-%m-%d"), "", "INR", "text"),
                       f.card("Weekday", picked.strftime("%A"), "", "INR", "text")])


def random_uuid(inputs, schema):
    count = _int_input(inputs, "count", 1, 1, 100)
    uuids = [str(uuid.uuid4()) for _ in range(count)]
    return _out("UUID" + ("s" if count > 1 else ""), "\n".join(uuids),
                summary_value="{} UUID(s)".format(count),
                cards=[f.card("Count", count, "", "INR", "int")])


def lucky_number(inputs, schema):
    lo = int(f.numval(inputs.get("min"), 1))
    hi = int(f.numval(inputs.get("max"), 99))
    if hi < lo:
        lo, hi = hi, lo
    count = _int_input(inputs, "count", 1, 1, 100)
    nums = [random.randint(lo, hi) for _ in range(count)]
    return _out("Lucky number" + ("s" if count > 1 else ""), "\n".join(str(n) for n in nums),
                summary_value="{} number(s)".format(count),
                cards=[f.card("Count", count, "", "INR", "int"),
                       f.card("Range", "{} – {}".format(lo, hi), "", "INR", "text")])


# --------------------------------------------------------------------------- #
TOOLS = [
    _schema("random-number", "Random Number Generator",
            "Generate random numbers between a minimum and maximum.",
            "random number generator, rng",
            inputs=[{"id": "min", "label": "Minimum", "type": "number", "default": 1},
                    {"id": "max", "label": "Maximum", "type": "number", "default": 100},
                    {"id": "count", "label": "How many", "type": "number", "default": 1,
                     "min": 1, "max": 1000, "step": 1, "slider": True},
                    {"id": "decimals", "label": "Decimal places", "type": "number", "default": 0,
                     "min": 0, "max": 10, "step": 1}]),
    _schema("random-string", "Random String Generator",
            "Generate a random string from letters, digits, hex or symbols.",
            "random string generator, random password",
            inputs=[{"id": "length", "label": "Length", "type": "number", "default": 16,
                     "min": 1, "max": 4096, "step": 1},
                    {"id": "charset", "label": "Characters", "type": "select", "default": "alphanumeric",
                     "options": [{"value": "alphanumeric", "label": "Letters and digits"},
                                 {"value": "letters", "label": "Letters"},
                                 {"value": "lowercase", "label": "Lowercase"},
                                 {"value": "uppercase", "label": "Uppercase"},
                                 {"value": "digits", "label": "Digits"},
                                 {"value": "hex", "label": "Hexadecimal"},
                                 {"value": "symbols", "label": "Symbols"},
                                 {"value": "custom", "label": "Custom"}]},
                    {"id": "custom", "label": "Custom characters", "type": "text", "default": ""}]),
    _schema("random-picker", "Random Picker",
            "Pick one or more winners from a list, one entry per line.",
            "random picker, raffle, random choice",
            inputs=[{"id": "text", "label": "Entries (one per line)", "type": "textarea",
                     "default": "Alice\nBob\nCharlie\nDiana", "rows": 8,
                     "placeholder": "One entry per line…"},
                    {"id": "count", "label": "How many to pick", "type": "number", "default": 1,
                     "min": 1, "max": 1000, "step": 1},
                    {"id": "unique", "label": "Pick unique winners", "type": "checkbox", "default": True}]),
    _schema("dice-roller", "Dice Roller",
            "Roll dice and see every result plus the total.",
            "dice roller, roll dice, d20",
            inputs=[{"id": "count", "label": "Number of dice", "type": "number", "default": 2,
                     "min": 1, "max": 100, "step": 1},
                    {"id": "sides", "label": "Sides per die", "type": "number", "default": 6,
                     "min": 2, "max": 1000, "step": 1}]),
    _schema("random-name", "Random Name Generator",
            "Generate random first and last names, or supply your own lists.",
            "random name generator, fake name",
            inputs=[{"id": "count", "label": "How many", "type": "number", "default": 1,
                     "min": 1, "max": 100, "step": 1},
                    {"id": "first_names", "label": "First names (comma separated)", "type": "text", "default": ""},
                    {"id": "last_names", "label": "Last names (comma separated)", "type": "text", "default": ""}]),
    _schema("random-base64", "Random Base64 Generator",
            "Generate a random Base64-encoded token.",
            "random base64, random token",
            inputs=[{"id": "bytes", "label": "Random bytes", "type": "number", "default": 16,
                     "min": 1, "max": 4096, "step": 1}]),
    _schema("coin-flip", "Coin Flip",
            "Flip a coin one or more times.",
            "coin flip, heads or tails",
            inputs=[{"id": "count", "label": "Number of flips", "type": "number", "default": 1,
                     "min": 1, "max": 1000, "step": 1, "slider": True}]),
    _schema("random-date", "Random Date Generator",
            "Generate a random date between two dates.",
            "random date generator",
            inputs=[{"id": "start", "label": "Start date (YYYY-MM-DD)", "type": "text", "default": "2000-01-01"},
                    {"id": "end", "label": "End date (YYYY-MM-DD)", "type": "text", "default": "2030-12-31"}]),
    _schema("random-uuid", "UUID Generator",
            "Generate random version 4 UUIDs.",
            "uuid generator, guid generator",
            inputs=[{"id": "count", "label": "How many", "type": "number", "default": 1,
                     "min": 1, "max": 100, "step": 1}]),
    _schema("lucky-number", "Lucky Number Generator",
            "Pick a lucky number within a range.",
            "lucky number generator",
            inputs=[{"id": "min", "label": "Minimum", "type": "number", "default": 1},
                    {"id": "max", "label": "Maximum", "type": "number", "default": 99},
                    {"id": "count", "label": "How many", "type": "number", "default": 1,
                     "min": 1, "max": 100, "step": 1}]),
]

TOOL_ENGINES = {
    "random-number": random_number,
    "random-string": random_string,
    "random-picker": random_picker,
    "dice-roller": dice_roller,
    "random-name": random_name,
    "random-base64": random_base64,
    "coin-flip": coin_flip,
    "random-date": random_date,
    "random-uuid": random_uuid,
    "lucky-number": lucky_number,
}
