"""Unit converters: length, weight, area, volume, time, speed, data, energy,
power, pressure, temperature, fuel economy, land area, currency and PPP."""
from ..engine import format as f


# --------------------------------------------------------------------------- #
# formatting
# --------------------------------------------------------------------------- #
def _fmt(x):
    """Human-friendly number: trims noise but keeps small values readable."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "—"
    if x != x or x in (float("inf"), float("-inf")):
        return "—"
    a = abs(x)
    if a == 0:
        return "0"
    if a >= 1e15 or a < 1e-9:
        return "{:.6e}".format(x)
    if a >= 1:
        return "{:,.6f}".format(x).rstrip("0").rstrip(".")
    return "{:.10f}".format(x).rstrip("0").rstrip(".")


# --------------------------------------------------------------------------- #
# unit tables: (key, label, factor to the table's base unit)
# --------------------------------------------------------------------------- #
LENGTH = [
    ("nm", "Nanometres (nm)", 1e-9),
    ("um", "Micrometres (µm)", 1e-6),
    ("mm", "Millimetres (mm)", 0.001),
    ("cm", "Centimetres (cm)", 0.01),
    ("m", "Metres (m)", 1.0),
    ("km", "Kilometres (km)", 1000.0),
    ("in", "Inches (in)", 0.0254),
    ("ft", "Feet (ft)", 0.3048),
    ("yd", "Yards (yd)", 0.9144),
    ("mi", "Miles (mi)", 1609.344),
    ("nmi", "Nautical miles (nmi)", 1852.0),
]

WEIGHT = [
    ("mg", "Milligrams (mg)", 1e-6),
    ("g", "Grams (g)", 0.001),
    ("kg", "Kilograms (kg)", 1.0),
    ("t", "Metric tonnes (t)", 1000.0),
    ("oz", "Ounces (oz)", 0.028349523125),
    ("lb", "Pounds (lb)", 0.45359237),
    ("st", "Stones (st)", 6.35029318),
    ("ct", "Carats (ct)", 0.0002),
    ("quintal", "Quintals (q)", 100.0),
]

AREA = [
    ("mm2", "Square millimetres (mm²)", 1e-6),
    ("cm2", "Square centimetres (cm²)", 1e-4),
    ("m2", "Square metres (m²)", 1.0),
    ("km2", "Square kilometres (km²)", 1e6),
    ("ha", "Hectares (ha)", 10000.0),
    ("acre", "Acres", 4046.8564224),
    ("ft2", "Square feet (ft²)", 0.09290304),
    ("yd2", "Square yards (yd²)", 0.83612736),
    ("mi2", "Square miles (mi²)", 2589988.110336),
    ("in2", "Square inches (in²)", 0.00064516),
]

VOLUME = [
    ("ml", "Millilitres (ml)", 0.001),
    ("l", "Litres (L)", 1.0),
    ("m3", "Cubic metres (m³)", 1000.0),
    ("cm3", "Cubic centimetres (cm³)", 0.001),
    ("ft3", "Cubic feet (ft³)", 28.316846592),
    ("in3", "Cubic inches (in³)", 0.016387064),
    ("gal", "US gallons (gal)", 3.785411784),
    ("qt", "US quarts (qt)", 0.946352946),
    ("pt", "US pints (pt)", 0.473176473),
    ("cup", "US cups", 0.2365882365),
    ("floz", "US fluid ounces (fl oz)", 0.0295735295625),
    ("tbsp", "US tablespoons (tbsp)", 0.01478676478125),
    ("tsp", "US teaspoons (tsp)", 0.00492892159375),
    ("ukgal", "Imperial gallons (UK gal)", 4.54609),
    ("bbl", "Oil barrels (bbl)", 158.987294928),
]

TIME = [
    ("ns", "Nanoseconds (ns)", 1e-9),
    ("us", "Microseconds (µs)", 1e-6),
    ("ms", "Milliseconds (ms)", 0.001),
    ("s", "Seconds (s)", 1.0),
    ("min", "Minutes (min)", 60.0),
    ("h", "Hours (h)", 3600.0),
    ("day", "Days", 86400.0),
    ("week", "Weeks", 604800.0),
    ("month", "Months (30.44 days)", 2629746.0),
    ("year", "Years (365.25 days)", 31557600.0),
    ("decade", "Decades", 315576000.0),
    ("century", "Centuries", 3155760000.0),
]

SPEED = [
    ("ms", "Metres per second (m/s)", 1.0),
    ("kmh", "Kilometres per hour (km/h)", 0.2777777777777778),
    ("mph", "Miles per hour (mph)", 0.44704),
    ("fts", "Feet per second (ft/s)", 0.3048),
    ("kn", "Knots (kn)", 0.5144444444444445),
    ("kms", "Kilometres per second (km/s)", 1000.0),
    ("mach", "Mach (sea level)", 340.29),
]

DATA_STORAGE = [
    ("bit", "Bits (b)", 0.125),
    ("byte", "Bytes (B)", 1.0),
    ("kb", "Kilobytes (kB, decimal)", 1000.0),
    ("mb", "Megabytes (MB, decimal)", 1e6),
    ("gb", "Gigabytes (GB, decimal)", 1e9),
    ("tb", "Terabytes (TB, decimal)", 1e12),
    ("pb", "Petabytes (PB, decimal)", 1e15),
    ("kib", "Kibibytes (KiB, binary)", 1024.0),
    ("mib", "Mebibytes (MiB, binary)", 1048576.0),
    ("gib", "Gibibytes (GiB, binary)", 1073741824.0),
    ("tib", "Tebibytes (TiB, binary)", 1099511627776.0),
]

ENERGY = [
    ("j", "Joules (J)", 1.0),
    ("kj", "Kilojoules (kJ)", 1000.0),
    ("cal", "Calories (cal)", 4.184),
    ("kcal", "Kilocalories (kcal)", 4184.0),
    ("wh", "Watt-hours (Wh)", 3600.0),
    ("kwh", "Kilowatt-hours (kWh)", 3600000.0),
    ("mwh", "Megawatt-hours (MWh)", 3.6e9),
    ("ev", "Electronvolts (eV)", 1.602176634e-19),
    ("btu", "British thermal units (BTU)", 1055.05585262),
    ("therm", "Therms", 105505585.262),
    ("ftlb", "Foot-pounds (ft·lb)", 1.3558179483314004),
]

POWER = [
    ("w", "Watts (W)", 1.0),
    ("kw", "Kilowatts (kW)", 1000.0),
    ("mw", "Megawatts (MW)", 1e6),
    ("gw", "Gigawatts (GW)", 1e9),
    ("hp", "Horsepower (metric)", 735.49875),
    ("hpi", "Horsepower (mechanical)", 745.6998715822702),
    ("btuh", "BTU per hour (BTU/h)", 0.29307107017222),
    ("ftlbps", "Foot-pounds per second (ft·lb/s)", 1.3558179483314004),
    ("cals", "Calories per second (cal/s)", 4.184),
]

PRESSURE = [
    ("pa", "Pascals (Pa)", 1.0),
    ("kpa", "Kilopascals (kPa)", 1000.0),
    ("mpa", "Megapascals (MPa)", 1e6),
    ("bar", "Bar", 100000.0),
    ("mbar", "Millibar (mbar)", 100.0),
    ("psi", "Pounds per square inch (psi)", 6894.757293168361),
    ("atm", "Atmospheres (atm)", 101325.0),
    ("torr", "Torr / mmHg", 133.32236842105263),
]

LAND_AREA = [
    ("ft2", "Square feet (ft²)", 0.09290304),
    ("yd2", "Square yards (yd²)", 0.83612736),
    ("m2", "Square metres (m²)", 1.0),
    ("sqkm", "Square kilometres (km²)", 1e6),
    ("acre", "Acres", 4046.8564224),
    ("hectare", "Hectares", 10000.0),
    ("guntha", "Gunthas", 101.17141056),
    ("cent", "Cents", 40.468564224),
    ("ground", "Grounds (2,400 ft²)", 222.967296),
    ("bigha", "Bighas (27,000 ft², North India)", 2508.38208),
    ("katha", "Kathas (Bihar)", 126.46),
    ("marla", "Marlas", 25.29285264),
    ("kanal", "Kanals (20 marla)", 505.8570528),
    ("sqmi", "Square miles (mi²)", 2589988.110336),
]

TEMP_UNITS = [
    ("c", "Celsius (°C)", None),
    ("f", "Fahrenheit (°F)", None),
    ("k", "Kelvin (K)", None),
    ("r", "Rankine (°R)", None),
]

FUEL_UNITS = [
    ("kmpl", "Kilometres per litre (km/L)", None),
    ("mpl", "Miles per litre (mi/L)", None),
    ("mpgus", "Miles per gallon — US (mpg)", None),
    ("mpguk", "Miles per gallon — UK (mpg)", None),
    ("l100km", "Litres per 100 km (L/100 km)", None),
]

CURRENCIES = [
    ("INR", "Indian Rupee (₹)", None),
    ("USD", "US Dollar ($)", None),
    ("EUR", "Euro (€)", None),
    ("GBP", "British Pound (£)", None),
    ("JPY", "Japanese Yen (¥)", None),
    ("AUD", "Australian Dollar (A$)", None),
    ("CAD", "Canadian Dollar (C$)", None),
    ("AED", "UAE Dirham (د.إ)", None),
    ("SGD", "Singapore Dollar (S$)", None),
    ("CHF", "Swiss Franc (CHF)", None),
]


# --------------------------------------------------------------------------- #
# generic factor converter
# --------------------------------------------------------------------------- #
def _factor_engine(units, default_from, default_to, base_label):
    factors = {k: fac for k, _lbl, fac in units}
    labels = {k: lbl for k, lbl, _fac in units}

    def engine(inputs, schema):
        value = f.numval(inputs.get("value"), 1)
        fr = inputs.get("from")
        to = inputs.get("to")
        if fr not in factors:
            fr = default_from
        if to not in factors:
            to = default_to
        base = value * factors[fr]
        result = base / factors[to] if factors[to] else 0.0
        rate = factors[fr] / factors[to] if factors[to] else 0.0
        rows = []
        for k, lbl, _fac in units:
            conv = value * factors[fr] / factors[k] if factors[k] else 0.0
            rows.append([lbl, _fmt(conv)])
        return {
            "summary": f.summary(
                "{} {}".format(_fmt(value), labels[fr]),
                "{} {}".format(_fmt(result), labels[to]),
                "1 {} = {} {}".format(labels[fr], _fmt(rate), labels[to]),
                "INR", "text",
            ),
            "cards": [
                f.card("You entered", "{} {}".format(_fmt(value), labels[fr]), "", "INR", "text"),
                f.card("Converted to", "{} {}".format(_fmt(result), labels[to]),
                       "= {} {}".format(_fmt(base), base_label), "INR", "text"),
                f.card("Conversion rate", "1 {} = {} {}".format(labels[fr], _fmt(rate), labels[to]),
                       "", "INR", "text"),
            ],
            "tables": {
                "all": f.table(["Unit", "Value"], rows, "{} in every unit".format(_fmt(value))),
            },
        }

    return engine


def _temp_to_c(v, u):
    if u == "c":
        return v
    if u == "f":
        return (v - 32.0) * 5.0 / 9.0
    if u == "k":
        return v - 273.15
    if u == "r":
        return (v - 491.67) * 5.0 / 9.0
    return v


def _temp_from_c(c, u):
    if u == "c":
        return c
    if u == "f":
        return c * 9.0 / 5.0 + 32.0
    if u == "k":
        return c + 273.15
    if u == "r":
        return (c + 273.15) * 9.0 / 5.0
    return c


def temperature(inputs, schema):
    value = f.numval(inputs.get("value"), 0)
    labels = {k: lbl for k, lbl, _ in TEMP_UNITS}
    keys = [k for k, _l, _f in TEMP_UNITS]
    fr = inputs.get("from")
    to = inputs.get("to")
    if fr not in keys:
        fr = "c"
    if to not in keys:
        to = "f"
    c = _temp_to_c(value, fr)
    result = _temp_from_c(c, to)
    rows = [[labels[k], _fmt(_temp_from_c(c, k))] for k in keys]
    return {
        "summary": f.summary(
            "{} {}".format(_fmt(value), labels[fr]),
            "{} {}".format(_fmt(result), labels[to]),
            "offset-based scales — 0 °C = 32 °F = 273.15 K",
            "INR", "text",
        ),
        "cards": [
            f.card("You entered", "{} {}".format(_fmt(value), labels[fr]), "", "INR", "text"),
            f.card("Converted to", "{} {}".format(_fmt(result), labels[to]), "", "INR", "text"),
            f.card("In Celsius", "{} °C".format(_fmt(c)), "SI reference scale", "INR", "text"),
        ],
        "tables": {
            "all": f.table(["Unit", "Value"], rows, "{} in every temperature scale".format(_fmt(value))),
        },
    }


def _fuel_to_kmpl(v, u):
    if u == "kmpl":
        return v
    if u == "mpl":
        return v * 1.609344
    if u == "mpgus":
        return v * 0.425143707
    if u == "mpguk":
        return v * 0.354006432
    if u == "l100km":
        return 100.0 / v if v else 0.0
    return v


def _fuel_from_kmpl(b, u):
    if u == "kmpl":
        return b
    if u == "mpl":
        return b / 1.609344
    if u == "mpgus":
        return b / 0.425143707
    if u == "mpguk":
        return b / 0.354006432
    if u == "l100km":
        return 100.0 / b if b else 0.0
    return b


def fuel_economy(inputs, schema):
    value = f.numval(inputs.get("value"), 15)
    labels = {k: lbl for k, lbl, _ in FUEL_UNITS}
    keys = [k for k, _l, _f in FUEL_UNITS]
    fr = inputs.get("from")
    to = inputs.get("to")
    if fr not in keys:
        fr = "kmpl"
    if to not in keys:
        to = "mpgus"
    base = _fuel_to_kmpl(value, fr)
    result = _fuel_from_kmpl(base, to)
    rows = [[labels[k], _fmt(_fuel_from_kmpl(base, k))] for k in keys]
    return {
        "summary": f.summary(
            "{} {}".format(_fmt(value), labels[fr]),
            "{} {}".format(_fmt(result), labels[to]),
            "efficiency units are inverted for L/100 km",
            "INR", "text",
        ),
        "cards": [
            f.card("You entered", "{} {}".format(_fmt(value), labels[fr]), "", "INR", "text"),
            f.card("Converted to", "{} {}".format(_fmt(result), labels[to]), "", "INR", "text"),
            f.card("In km per litre", "{} km/L".format(_fmt(base)), "common reference", "INR", "text"),
        ],
        "tables": {
            "all": f.table(["Unit", "Value"], rows, "{} in every fuel-economy unit".format(_fmt(value))),
        },
    }


def currency(inputs, schema):
    amount = f.numval(inputs.get("amount"), 100)
    rate = f.numval(inputs.get("rate"), 83.0)
    fr = inputs.get("from", "USD")
    to = inputs.get("to", "INR")
    result = amount if fr == to else amount * rate
    reverse = (1.0 / rate) if rate else 0.0
    amounts = [1, 5, 10, 50, 100, 500, 1000, 5000, 10000, 100000]
    rows = []
    for a in amounts:
        conv = a if fr == to else a * rate
        rows.append(["{} {}".format(_fmt(a), fr), "{} {}".format(_fmt(conv), to)])
    return {
        "summary": f.summary(
            "{} {}".format(_fmt(amount), fr),
            "{} {}".format(_fmt(result), to),
            "at 1 {} = {} {}".format(fr, _fmt(rate), to),
            "INR", "text",
        ),
        "cards": [
            f.card("Amount", "{} {}".format(_fmt(amount), fr), "", "INR", "text"),
            f.card("Converted", "{} {}".format(_fmt(result), to), "", "INR", "text"),
            f.card("Inverse rate", "1 {} = {} {}".format(to, _fmt(reverse), fr), "", "INR", "text"),
        ],
        "tables": {
            "common": f.table(["{} amount".format(fr), "{} value".format(to)], rows,
                              "{} to {} conversion table".format(fr, to)),
        },
        "note": "Rates are indicative. Edit the exchange-rate field with a live rate before relying on the result.",
    }


def ppp(inputs, schema):
    amount = f.numval(inputs.get("amount"), 1000)
    ppp_rate = f.numval(inputs.get("ppp_rate"), 24.0)
    market_rate = f.numval(inputs.get("market_rate"), 83.0)
    fr = inputs.get("from", "USD")
    to = inputs.get("to", "INR")
    ppp_value = amount * ppp_rate
    market_value = amount * market_rate
    gap = ((ppp_value - market_value) / market_value * 100.0) if market_value else 0.0
    col_index = (ppp_rate / market_rate * 100.0) if market_rate else 0.0
    amounts = [1, 10, 50, 100, 500, 1000, 5000, 10000]
    rows = []
    for a in amounts:
        rows.append(["{} {}".format(_fmt(a), fr),
                     "{} {}".format(_fmt(a * ppp_rate), to),
                     "{} {}".format(_fmt(a * market_rate), to)])
    return {
        "summary": f.summary(
            "{} {} in PPP terms".format(_fmt(amount), fr),
            "{} {}".format(_fmt(ppp_value), to),
            "same purchasing power using a PPP rate of {} {}/{}".format(_fmt(ppp_rate), to, fr),
            "INR", "text",
        ),
        "cards": [
            f.card("PPP equivalent", "{} {}".format(_fmt(ppp_value), to),
                   "1 {} = {} {}".format(fr, _fmt(ppp_rate), to), "INR", "text"),
            f.card("Market-rate equivalent", "{} {}".format(_fmt(market_value), to),
                   "1 {} = {} {}".format(fr, _fmt(market_rate), to), "INR", "text"),
            f.card("Purchasing-power gap", "{}%".format(_fmt(gap)),
                   "PPP vs market value", "INR", "text"),
            f.card("Cost-of-living index", "{}".format(_fmt(col_index)),
                   "PPP rate as % of market rate", "INR", "text"),
        ],
        "tables": {
            "compare": f.table(["Amount ({})".format(fr), "PPP value ({})".format(to),
                                "Market value ({})".format(to)], rows,
                               "PPP vs market exchange"),
        },
        "note": "A gap below 100 means the market rate buys more {to} than PPP implies — "
                "typically because prices are lower in the {to} economy.".format(to=to),
    }


# --------------------------------------------------------------------------- #
# engines
# --------------------------------------------------------------------------- #
ENGINES = {
    "length": _factor_engine(LENGTH, "m", "ft", "metre"),
    "weight": _factor_engine(WEIGHT, "kg", "lb", "kilogram"),
    "area": _factor_engine(AREA, "m2", "ft2", "square metre"),
    "volume": _factor_engine(VOLUME, "l", "gal", "litre"),
    "time": _factor_engine(TIME, "h", "min", "second"),
    "speed": _factor_engine(SPEED, "kmh", "mph", "metre per second"),
    "data-storage": _factor_engine(DATA_STORAGE, "gb", "mb", "byte"),
    "energy": _factor_engine(ENERGY, "kcal", "kj", "joule"),
    "power": _factor_engine(POWER, "kw", "hp", "watt"),
    "pressure": _factor_engine(PRESSURE, "bar", "psi", "pascal"),
    "temperature": temperature,
    "fuel-economy": fuel_economy,
    "land-area": _factor_engine(LAND_AREA, "ft2", "m2", "square metre"),
    "currency": currency,
    "ppp": ppp,
}


# --------------------------------------------------------------------------- #
# schema builders
# --------------------------------------------------------------------------- #
def _options(units):
    return [{"value": k, "label": lbl} for k, lbl, _fac in units]


def _conv_inputs(units, default_from, default_to, value_default, value_label="Value to convert",
                 min_=0):
    val = {"id": "value", "label": value_label, "type": "number", "default": value_default, "step": "any"}
    if min_ is not None:
        val["min"] = min_
    return [
        val,
        {"id": "from", "label": "From unit", "type": "select", "default": default_from, "options": _options(units)},
        {"id": "to", "label": "To unit", "type": "select", "default": default_to, "options": _options(units)},
    ]


def _schema(slug, engine, title, description, keywords, inputs, related, content, highlights=None):
    return {
        "slug": slug, "engine": engine, "category": "converters",
        "title": title, "h1": title,
        "description": description, "keywords": keywords,
        "highlights": highlights or [],
        "inputs": inputs,
        "related": related,
        "content": content,
    }


SCHEMAS = [
    _schema(
        "length-converter", "length", "Length Converter",
        "Convert between metres, feet, inches, kilometres, miles and nautical miles instantly.",
        "length converter, meters to feet, inches to cm, km to miles, unit converter",
        _conv_inputs(LENGTH, "m", "ft", 1, "Length"),
        ["weight-converter", "area-converter", "volume-converter", "speed-converter"],
        {
            "how_it_works": ["Every unit carries an exact factor to the metre, the SI base unit. "
                             "The value is multiplied by the source factor and divided by the target factor."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the length and choose the From and To units.",
                       "The table shows the same length in every supported unit."],
            "faq": [
                {"q": "How many feet are in a metre?", "a": "One metre is exactly 3.280839895 feet."},
                {"q": "Is a nautical mile the same as a mile?",
                 "a": "No. A nautical mile is exactly 1,852 m, while a statute mile is 1,609.344 m."},
            ],
        },
        ["11 length units", "Instant conversion table", "Metres, feet, miles, nautical miles"],
    ),
    _schema(
        "weight-converter", "weight", "Weight Converter",
        "Convert kilograms, pounds, ounces, grams, tonnes, stones and carats.",
        "weight converter, kg to lbs, grams to ounces, tonne to kg, unit converter",
        _conv_inputs(WEIGHT, "kg", "lb", 1, "Weight"),
        ["length-converter", "volume-converter", "energy-converter"],
        {
            "how_it_works": ["Mass units are defined by their factor to the kilogram, the SI base unit."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the weight, then pick From and To units.",
                       "Use the table for a full breakdown across all units."],
            "faq": [
                {"q": "How many pounds are in a kilogram?", "a": "One kilogram is about 2.20462 pounds."},
                {"q": "What is a quintal?", "a": "A quintal is 100 kilograms, commonly used for farm produce in India."},
            ],
        },
        ["Kilograms, pounds, ounces & stones", "Grams and tonnes", "Carats and quintals"],
    ),
    _schema(
        "area-converter", "area", "Area Converter",
        "Convert square metres, square feet, acres, hectares and square kilometres.",
        "area converter, square feet to square meters, acres to hectares, unit converter",
        _conv_inputs(AREA, "m2", "ft2", 1, "Area"),
        ["land-area-converter", "length-converter", "volume-converter"],
        {
            "how_it_works": ["Area units are expressed as factors to the square metre (m²)."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the area and pick the units you are converting between.",
                       "The full table lists the value in ten area units."],
            "faq": [
                {"q": "How many square feet are in a square metre?",
                 "a": "One square metre is about 10.7639 square feet."},
                {"q": "How many square metres are in an acre?",
                 "a": "One acre is about 4,046.86 square metres."},
            ],
        },
        ["Square metres & feet", "Acres and hectares", "Square kilometres"],
    ),
    _schema(
        "volume-converter", "volume", "Volume Converter",
        "Convert litres, millilitres, cubic metres, gallons, cups and barrels.",
        "volume converter, litres to gallons, ml to cups, cubic metres, unit converter",
        _conv_inputs(VOLUME, "l", "gal", 1, "Volume"),
        ["area-converter", "length-converter", "weight-converter"],
        {
            "how_it_works": ["Volume units are defined by their factor to the litre (L). "
                             "US and imperial gallons differ, so both are listed separately."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the volume and choose the From and To units.",
                       "Scroll the table to see the value in all supported units."],
            "faq": [
                {"q": "How many litres are in a US gallon?",
                 "a": "One US gallon is exactly 3.785411784 litres."},
                {"q": "How much is an oil barrel?", "a": "One oil barrel is about 158.99 litres."},
            ],
        },
        ["Litres & millilitres", "US and imperial gallons", "Cups, tablespoons & barrels"],
    ),
    _schema(
        "time-converter", "time", "Time Converter",
        "Convert seconds, minutes, hours, days, weeks, months and years.",
        "time converter, hours to minutes, days to hours, seconds to minutes, unit converter",
        _conv_inputs(TIME, "h", "min", 1, "Time"),
        ["speed-converter", "fuel-economy-converter"],
        {
            "how_it_works": ["Time units use the second as the base. A month is taken as 30.44 days "
                             "and a year as 365.25 days to average leap years."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the duration and choose the From and To units.",
                       "The table converts it into every time unit at once."],
            "faq": [
                {"q": "How many seconds are in a day?", "a": "There are 86,400 seconds in a day."},
                {"q": "How many hours are in a year?",
                 "a": "A 365.25-day year has about 8,766 hours."},
            ],
        },
        ["Seconds to centuries", "Weeks, months & years", "Instant conversion table"],
    ),
    _schema(
        "speed-converter", "speed", "Speed Converter",
        "Convert km/h, mph, m/s, knots, feet per second and Mach.",
        "speed converter, kmh to mph, m/s to kmh, knots, mach, unit converter",
        _conv_inputs(SPEED, "kmh", "mph", 100, "Speed"),
        ["length-converter", "time-converter", "fuel-economy-converter"],
        {
            "how_it_works": ["Speeds are expressed in metres per second (m/s). Mach is taken at "
                             "sea level (340.29 m/s)."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the speed and pick the From and To units.",
                       "The table lists the speed in all supported units."],
            "faq": [
                {"q": "How fast is 100 km/h in mph?", "a": "100 km/h is about 62.14 mph."},
                {"q": "What is a knot?", "a": "One knot is one nautical mile per hour, about 0.5144 m/s."},
            ],
        },
        ["km/h, mph & m/s", "Knots and feet per second", "Mach"],
    ),
    _schema(
        "data-storage-converter", "data-storage", "Data Storage Converter",
        "Convert bits, bytes, kilobytes, megabytes, gigabytes and binary KiB/MiB/GiB.",
        "data storage converter, mb to gb, gb to mb, bytes to kb, binary decimal units",
        _conv_inputs(DATA_STORAGE, "gb", "mb", 1, "Data size"),
        ["energy-converter", "power-converter"],
        {
            "how_it_works": ["Decimal units (kB, MB, GB) use powers of 1,000; binary units "
                             "(KiB, MiB, GiB) use powers of 1,024. This is why a 1 TB drive "
                             "shows less than 1 TB in an OS."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the data size and choose the From and To units.",
                       "Compare decimal and binary units in the same table."],
            "faq": [
                {"q": "Why is a 1 TB drive only about 931 GiB?",
                 "a": "Drive makers use 1 TB = 1,000⁴ bytes, while operating systems report 1 TiB = 1,024⁴ bytes."},
                {"q": "How many bits are in a byte?", "a": "There are 8 bits in one byte."},
            ],
        },
        ["Decimal (kB, MB, GB)", "Binary (KiB, MiB, GiB)", "Bits and bytes"],
    ),
    _schema(
        "energy-converter", "energy", "Energy Converter",
        "Convert joules, calories, kilocalories, watt-hours, kWh, BTU and electronvolts.",
        "energy converter, kcal to kj, kwh to joules, btu, unit converter",
        _conv_inputs(ENERGY, "kcal", "kj", 1, "Energy"),
        ["power-converter", "pressure-converter", "weight-converter"],
        {
            "how_it_works": ["Energy is measured in joules (J). One calorie is 4.184 J and one "
                             "kilowatt-hour is 3.6 million J."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the energy and choose the From and To units.",
                       "Food energy is usually shown in kcal (1 kcal = 1,000 cal)."],
            "faq": [
                {"q": "How many joules are in a calorie?", "a": "One calorie is exactly 4.184 joules."},
                {"q": "How many kWh is a megawatt-hour?",
                 "a": "One MWh equals 1,000 kWh."},
            ],
        },
        ["Joules & calories", "Watt-hours & kWh", "BTU and electronvolts"],
    ),
    _schema(
        "power-converter", "power", "Power Converter",
        "Convert watts, kilowatts, megawatts, horsepower, BTU/h and cal/s.",
        "power converter, kw to hp, watts to kw, horsepower, unit converter",
        _conv_inputs(POWER, "kw", "hp", 1, "Power"),
        ["energy-converter", "pressure-converter"],
        {
            "how_it_works": ["Power is energy per second, based on the watt (J/s). Metric and "
                             "mechanical horsepower differ, so both are listed."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the power and choose the From and To units.",
                       "Use the table to compare electrical and mechanical ratings."],
            "faq": [
                {"q": "How many watts is one horsepower?",
                 "a": "Mechanical horsepower is about 745.7 W; metric horsepower is 735.5 W."},
                {"q": "How many kW is 1 MW?", "a": "One megawatt equals 1,000 kilowatts."},
            ],
        },
        ["Watts & kilowatts", "Megawatts & gigawatts", "Horsepower variants"],
    ),
    _schema(
        "pressure-converter", "pressure", "Pressure Converter",
        "Convert pascals, bar, psi, atmospheres, millibar, MPa and torr.",
        "pressure converter, bar to psi, kpa to psi, atm to bar, unit converter",
        _conv_inputs(PRESSURE, "bar", "psi", 1, "Pressure"),
        ["energy-converter", "power-converter"],
        {
            "how_it_works": ["Pressure is force per area, based on the pascal (N/m²). One "
                             "atmosphere is 101,325 Pa and one bar is 100,000 Pa."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the pressure and choose the From and To units.",
                       "Tyre pressures are usually given in psi or bar."],
            "faq": [
                {"q": "How many psi are in a bar?", "a": "One bar is about 14.5038 psi."},
                {"q": "What is standard atmospheric pressure?",
                 "a": "One atmosphere is 101,325 Pa, 1.01325 bar or about 14.696 psi."},
            ],
        },
        ["Bar, psi & pascal", "Atmospheres and torr", "MPa and millibar"],
    ),
    _schema(
        "temperature-converter", "temperature", "Temperature Converter",
        "Convert Celsius, Fahrenheit, Kelvin and Rankine with correct offset maths.",
        "temperature converter, celsius to fahrenheit, fahrenheit to celsius, kelvin, unit converter",
        _conv_inputs(TEMP_UNITS, "c", "f", 25, "Temperature", min_=None),
        ["length-converter", "weight-converter"],
        {
            "how_it_works": ["Unlike other converters, temperature scales have different zero "
                             "points, so an offset is applied. Values are first converted to "
                             "Celsius, then to the target scale."],
            "formula": "°F = °C × 9/5 + 32     K = °C + 273.15     °R = (°C + 273.15) × 9/5",
            "how_to": ["Enter the temperature and choose the From and To scales.",
                       "Negative values are allowed — water freezes at 0 °C / 32 °F."],
            "faq": [
                {"q": "What is 100 °F in Celsius?", "a": "100 °F is about 37.78 °C."},
                {"q": "At what temperature are Celsius and Fahrenheit equal?",
                 "a": "−40 °C equals −40 °F."},
            ],
        },
        ["Celsius, Fahrenheit & Kelvin", "Rankine scale", "Offset-aware conversion"],
    ),
    _schema(
        "fuel-economy-converter", "fuel-economy", "Fuel Economy Converter",
        "Convert km/L, miles per gallon (US/UK), miles per litre and L/100 km.",
        "fuel economy converter, kmpl to mpg, mpg to l/100km, mileage converter",
        _conv_inputs(FUEL_UNITS, "kmpl", "mpgus", 15, "Fuel economy"),
        ["speed-converter", "volume-converter", "length-converter"],
        {
            "how_it_works": ["Distance-per-volume units (km/L, mpg) rise with efficiency, while "
                             "volume-per-distance units (L/100 km) fall. Values are converted "
                             "through km/L, inverting the consumption units."],
            "formula": "km/L = 100 ÷ (L/100 km)     US mpg = km/L × 2.35215",
            "how_to": ["Enter the mileage and choose the From and To units.",
                       "Compare Indian km/L figures with US or UK mpg."],
            "faq": [
                {"q": "Is US mpg the same as UK mpg?",
                 "a": "No. A UK gallon is larger, so UK mpg is about 20% higher than US mpg."},
                {"q": "How do I convert km/L to L/100 km?",
                 "a": "Divide 100 by the km/L figure. 20 km/L equals 5 L/100 km."},
            ],
        },
        ["km/L and L/100 km", "US and UK mpg", "Miles per litre"],
    ),
    _schema(
        "land-area-converter", "land-area", "Land Area Converter (India)",
        "Convert square feet, square yards, guntha, cent, ground, bigha, katha, marla and acres.",
        "land area converter, square feet to guntha, acre to bigha, cent to square feet, katha",
        _conv_inputs(LAND_AREA, "ft2", "m2", 1000, "Land area"),
        ["area-converter", "length-converter"],
        {
            "how_it_works": ["Standard units use exact metric factors. Traditional Indian units "
                             "such as bigha and katha vary by state; the values here use common "
                             "conventions (bigha ≈ 27,000 ft², katha ≈ 1/20 bigha in Bihar)."],
            "formula": "result = value × factor_from ÷ factor_to",
            "how_to": ["Enter the land area and choose the From and To units.",
                       "Confirm local bigha/katha definitions before any transaction."],
            "faq": [
                {"q": "Is bigha the same everywhere in India?",
                 "a": "No. A bigha ranges from about 27,000 to 43,560 ft² depending on the state."},
                {"q": "How many square feet is a guntha?",
                 "a": "One guntha is about 1,089 square feet (101.17 m²)."},
            ],
        },
        ["Indian land units", "Guntha, cent & ground", "Bigha, katha & marla"],
    ),
    _schema(
        "currency-converter", "currency", "Currency Converter",
        "Convert between major currencies with an editable exchange rate. Indicative rates only.",
        "currency converter, usd to inr, exchange rate, inr to usd, money converter",
        [
            {"id": "amount", "label": "Amount", "type": "number", "default": 100, "min": 0, "step": "any"},
            {"id": "from", "label": "From currency", "type": "select", "default": "USD",
             "options": _options(CURRENCIES)},
            {"id": "to", "label": "To currency", "type": "select", "default": "INR",
             "options": _options(CURRENCIES)},
            {"id": "rate", "label": "Exchange rate (1 From = ? To)", "type": "number", "default": 83,
             "min": 0, "step": "any",
             "help": "Edit this with a live rate. Example: for USD to INR enter about 83."},
        ],
        ["ppp-calculator", "length-converter"],
        {
            "how_it_works": ["The converter multiplies the amount by the rate you supply, where "
                             "the rate is how many units of the target currency one unit of the "
                             "source currency buys. No live feed is used — the rate is editable."],
            "formula": "converted = amount × rate",
            "how_to": ["Pick the From and To currencies.",
                       "Replace the rate with the current market rate.",
                       "Read the converted value and the reference table."],
            "faq": [
                {"q": "Are these rates live?", "a": "No. They are indicative; enter the current rate for accurate results."},
                {"q": "Which rate should I use?", "a": "Use the mid-market rate, or your bank's rate if you are checking a transfer cost."},
            ],
        },
        ["Editable exchange rate", "10 major currencies", "Reference conversion table"],
    ),
    _schema(
        "ppp-calculator", "ppp", "PPP Calculator (Purchasing Power Parity)",
        "Compare purchasing power using the PPP exchange rate against the market exchange rate.",
        "ppp calculator, purchasing power parity, cost of living, exchange rate comparison",
        [
            {"id": "amount", "label": "Amount", "type": "number", "default": 1000, "min": 0, "step": "any"},
            {"id": "from", "label": "From currency", "type": "select", "default": "USD",
             "options": _options(CURRENCIES)},
            {"id": "to", "label": "To currency", "type": "select", "default": "INR",
             "options": _options(CURRENCIES)},
            {"id": "ppp_rate", "label": "PPP rate (1 From = ? To)", "type": "number", "default": 24,
             "min": 0, "step": "any", "help": "Purchasing-power rate, e.g. about 24 INR per international dollar."},
            {"id": "market_rate", "label": "Market rate (1 From = ? To)", "type": "number", "default": 83,
             "min": 0, "step": "any", "help": "Nominal exchange rate, e.g. about 83 INR per US dollar."},
        ],
        ["currency-converter", "length-converter"],
        {
            "how_it_works": ["Purchasing power parity compares the cost of an identical basket of "
                             "goods in two economies. The PPP rate says how much local currency is "
                             "needed locally to match what the source amount buys at home. The "
                             "market rate is the nominal exchange rate. The gap shows whether a "
                             "currency looks cheap or expensive."],
            "formula": "PPP value = amount × PPP rate     gap % = (PPP − market) ÷ market × 100",
            "how_to": ["Enter an amount and pick the currencies.",
                       "Set the PPP rate and the market rate.",
                       "Compare the PPP and market values to judge relative cost of living."],
            "faq": [
                {"q": "What is a PPP exchange rate?",
                 "a": "The rate at which one currency would buy the same basket of goods as another, ignoring market pricing."},
                {"q": "Why is the PPP rate lower than the market rate for some countries?",
                 "a": "Non-traded goods such as services are often cheaper in lower-income economies, pulling the PPP rate below the market rate."},
            ],
        },
        ["PPP vs market rate", "Cost-of-living index", "Purchasing-power gap"],
    ),
]
