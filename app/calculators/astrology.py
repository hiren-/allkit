"""Vedic astrology, panchang and numerology calculators.

Everything here is a *traditional / for entertainment* approximation. The planetary
positions use simple mean-longitude formulae (no perturbation terms), so Rashi,
Nakshatra and dasha values can differ from a professional ephemeris by a degree or
two, and occasionally by a pada. That limitation is documented in each page's copy.
"""
import datetime as dt
import math

from ..engine import format as f


# --------------------------------------------------------------------------- #
# constants
# --------------------------------------------------------------------------- #
DEFAULT_DAY = dt.date(1990, 1, 1)

RASHIS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
          "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
RASHIS_SANSKRIT = ["Mesh", "Vrishabha", "Mithuna", "Karka", "Simha", "Kanya",
                   "Tula", "Vrishchika", "Dhanu", "Makara", "Kumbha", "Meena"]
RASHI_LORDS = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
               "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]

NAKSHATRAS = ["Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
              "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
              "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha",
              "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha",
              "Shravana", "Dhanishtha", "Shatabhisha", "Purva Bhadrapada",
              "Uttara Bhadrapada", "Revati"]

TITHI_NAMES = ["Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami",
               "Shashthi", "Saptami", "Ashtami", "Navami", "Dashami",
               "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi", "Purnima"]
YOGAS = ["Vishkambha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda",
         "Sukarma", "Dhriti", "Shula", "Ganda", "Vriddhi", "Dhruva", "Vyaghata",
         "Harshana", "Vajra", "Siddhi", "Vyatipata", "Variyana", "Parigha",
         "Shiva", "Siddha", "Sadhya", "Shubha", "Shukla", "Brahma", "Indra",
         "Vaidhriti"]
MOVABLE_KARANA = ["Bava", "Balava", "Kaulava", "Taitila", "Gara", "Vanija", "Vishti"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# nakshatra attribute tables (index aligned with NAKSHATRAS)
GANA = ["Deva", "Manushya", "Rakshasa", "Manushya", "Deva", "Manushya", "Deva",
        "Deva", "Rakshasa", "Rakshasa", "Manushya", "Manushya", "Deva", "Rakshasa",
        "Deva", "Rakshasa", "Deva", "Rakshasa", "Rakshasa", "Manushya", "Manushya",
        "Deva", "Rakshasa", "Rakshasa", "Manushya", "Manushya", "Deva"]
NADI = [1, 2, 3, 3, 2, 1, 1, 2, 3, 3, 2, 1, 1, 2, 3, 3, 2, 1, 1, 2, 3, 3, 2, 1, 1, 2, 3]
YONI_ANIMALS = ["Horse", "Elephant", "Sheep", "Serpent", "Serpent", "Dog", "Cat",
                "Goat", "Cat", "Rat", "Rat", "Cow", "Buffalo", "Tiger", "Buffalo",
                "Tiger", "Deer", "Deer", "Dog", "Monkey", "Mongoose", "Monkey",
                "Lion", "Horse", "Lion", "Cow", "Elephant"]

# Vimshottari dasha: (lord, years) in cycle order
DASHA_ORDER = [("Ketu", 7), ("Venus", 20), ("Sun", 6), ("Moon", 10), ("Mars", 7),
               ("Rahu", 18), ("Jupiter", 16), ("Saturn", 19), ("Mercury", 17)]

GEMSTONES = {
    "Sun": ("Ruby (Manik)", "Gold", "Sunday", "Ring finger"),
    "Moon": ("Pearl (Moti)", "Silver", "Monday", "Little finger"),
    "Mars": ("Red Coral (Moonga)", "Copper/Gold", "Tuesday", "Ring finger"),
    "Mercury": ("Emerald (Panna)", "Gold/Bronze", "Wednesday", "Little finger"),
    "Jupiter": ("Yellow Sapphire (Pukhraj)", "Gold", "Thursday", "Index finger"),
    "Venus": ("Diamond (Heera)", "Silver/Platinum", "Friday", "Middle finger"),
    "Saturn": ("Blue Sapphire (Neelam)", "Iron/Silver", "Saturday", "Middle finger"),
    "Rahu": ("Hessonite (Gomed)", "Silver", "Saturday", "Middle finger"),
    "Ketu": ("Cat's Eye (Lehsunia)", "Silver", "Tuesday", "Ring finger"),
}

# ruling planet cycle of the 27 nakshatras (Ketu -> ... -> Mercury, repeating)
NAK_LORDS = ["Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"]

DIGIT_MEANING = {
    1: ("Sun", "Leadership, independence, originality"),
    2: ("Moon", "Sensitivity, cooperation, intuition"),
    3: ("Jupiter", "Expression, optimism, creativity"),
    4: ("Rahu", "Discipline, structure, hard work"),
    5: ("Mercury", "Freedom, adaptability, communication"),
    6: ("Venus", "Love, responsibility, harmony"),
    7: ("Ketu", "Spirituality, analysis, introspection"),
    8: ("Saturn", "Ambition, endurance, material focus"),
    9: ("Mars", "Humanity, courage, completion"),
}

TAROT_MAJOR = ["The Fool", "The Magician", "The High Priestess", "The Empress",
               "The Emperor", "The Hierophant", "The Lovers", "The Chariot",
               "Strength", "The Hermit", "Wheel of Fortune", "Justice",
               "The Hanged Man", "Death", "Temperance", "The Devil", "The Tower",
               "The Star", "The Moon", "The Sun", "Judgement", "The World"]
TAROT_SUITS = ["Wands", "Cups", "Swords", "Pentacles"]
TAROT_RANKS = ["Ace", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight",
               "Nine", "Ten", "Page", "Knight", "Queen", "King"]

FESTIVALS = [
    (1, 14, "Makar Sankranti", "Sun enters Capricorn; harvest festival"),
    (1, 26, "Republic Day (national)", "Not a religious festival but widely observed"),
    (2, 15, "Maha Shivaratri", "Great night of Lord Shiva"),
    (3, 4, "Holika Dahan", "Bonfire before Holi"),
    (3, 5, "Holi", "Festival of colours"),
    (3, 20, "Chaitra Navratri begins", "Nine nights of the Goddess"),
    (3, 27, "Ram Navami", "Birth of Lord Rama"),
    (4, 2, "Hanuman Jayanti", "Birth of Lord Hanuman"),
    (4, 15, "Baisakhi", "Punjabi harvest new year"),
    (5, 1, "Akshaya Tritiya", "Auspicious day for new beginnings"),
    (7, 16, "Jagannath Rath Yatra", "Chariot festival of Puri"),
    (8, 9, "Raksha Bandhan", "Bond of protection between siblings"),
    (8, 16, "Krishna Janmashtami", "Birth of Lord Krishna"),
    (8, 27, "Ganesh Chaturthi", "Birth of Lord Ganesha"),
    (10, 2, "Gandhi Jayanti (national)", "National observance"),
    (10, 12, "Dussehra", "Victory of good over evil"),
    (10, 20, "Karwa Chauth", "Fasting for the spouse"),
    (11, 8, "Diwali", "Festival of lights"),
    (11, 10, "Bhai Dooj", "Sibling bond"),
    (11, 24, "Guru Nanak Jayanti", "Birth of Guru Nanak"),
]

SAMPLE_NAMES = ["Aarav", "Vivaan", "Aditya", "Ananya", "Diya", "Ishaan", "Kavya",
                "Reyansh", "Saanvi", "Vihaan", "Myra", "Aryan", "Anika", "Rudra",
                "Pari", "Krishna", "Sai", "Meera", "Rohan", "Nisha"]

PANCHANG_PURPOSES = ["Marriage", "Griha Pravesh", "Vehicle purchase", "Business start",
                     "Travel", "Naming ceremony"]

LAL_KITAB = {
    "Sun": "Offer water to the rising Sun; keep a copper coin in the kitchen.",
    "Moon": "Serve milk to the needy on Mondays; wear white.",
    "Mars": "Donate red lentils on Tuesdays; avoid anger.",
    "Mercury": "Feed green fodder to a cow; keep a silver item with you.",
    "Jupiter": "Apply saffron tilak; respect teachers and elders.",
    "Venus": "Donate white sweets on Fridays; keep a silver coin.",
    "Saturn": "Feed crows and the poor on Saturdays; serve the elderly.",
    "Rahu": "Donate blue/black items on Saturdays; keep a coconut at home.",
    "Ketu": "Feed stray dogs; donate a blanket in winter.",
}


# --------------------------------------------------------------------------- #
# date / time parsing
# --------------------------------------------------------------------------- #
def _parse_date(value, fallback=DEFAULT_DAY):
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = (value or "").strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except (ValueError, TypeError):
            continue
    return fallback


def _parse_time(value, fallback=6.0):
    text = (value or "").strip().upper()
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I %p"):
        try:
            t = dt.datetime.strptime(text, fmt)
            return t.hour + t.minute / 60.0 + t.second / 3600.0
        except (ValueError, TypeError):
            continue
    try:
        return float(text) % 24.0
    except (ValueError, TypeError):
        return fallback


def _digest_date(inputs, key="dob", fallback=DEFAULT_DAY):
    return _parse_date(inputs.get(key), fallback)


# --------------------------------------------------------------------------- #
# simplified ephemeris
# --------------------------------------------------------------------------- #
_J2000 = dt.datetime(2000, 1, 1, 12, 0, 0)


def _days(date, hour=12.0):
    moment = dt.datetime(date.year, date.month, date.day) + dt.timedelta(hours=hour)
    return (moment - _J2000).total_seconds() / 86400.0


def _moon_lon(d):
    return (218.316 + 13.176396 * d) % 360.0


def _sun_lon(d):
    return (280.460 + 0.9856474 * d) % 360.0


PLANET_MEAN = [
    ("Sun", 280.460, 0.9856474),
    ("Moon", 218.316, 13.176396),
    ("Mars", 355.453, 0.52402075),
    ("Mercury", 252.251, 4.09233445),
    ("Jupiter", 34.351, 0.08308529),
    ("Venus", 181.980, 1.60213034),
    ("Saturn", 50.077, 0.03345965),
    ("Rahu", 125.045, -0.05295377),
]


def _body_longitudes(d):
    out = []
    for name, base, rate in PLANET_MEAN:
        out.append((name, (base + rate * d) % 360.0))
    rahu = out[-1][1]
    out.append(("Ketu", (rahu + 180.0) % 360.0))
    return out


def _nakshatra(lon):
    span = 360.0 / 27
    x = lon % 360
    idx = int(x // span) % 27
    pada = int((x % span) // (span / 4.0)) + 1
    frac = (x % span) / span
    return idx, pada, frac


def _rashi(lon):
    return int((lon % 360) // 30) % 12


def _lagna(d, hour):
    """Very rough ascendant: Sun's sign at sunrise advances one sign every ~2 hours."""
    sun_sign = _rashi(_sun_lon(d))
    idx = int(round(sun_sign + (hour - 6.0) / 2.0)) % 12
    return idx


def _sun_times(date, lat=23.0):
    n = date.timetuple().tm_yday
    decl = 23.44 * math.sin(math.radians((360.0 / 365.0) * (n - 81)))
    lat_r = math.radians(lat)
    decl_r = math.radians(decl)
    cos_ha = -math.tan(lat_r) * math.tan(decl_r)
    cos_ha = max(-1.0, min(1.0, cos_ha))
    ha = math.degrees(math.acos(cos_ha))
    daylight = ha / 15.0 * 2.0
    sunrise = 12.0 - daylight / 2.0
    sunset = 12.0 + daylight / 2.0
    return sunrise, sunset


def _hms(hours):
    hours = hours % 24.0
    h = int(hours)
    m = int(round((hours - h) * 60))
    if m == 60:
        h = (h + 1) % 24
        m = 0
    return "{:02d}:{:02d}".format(h, m)


def _tithi(d):
    diff = (_moon_lon(d) - _sun_lon(d)) % 360.0
    num = int(diff // 12) % 30
    paksha = "Shukla" if num < 15 else "Krishna"
    name = TITHI_NAMES[num % 15]
    if num == 14:
        name = "Purnima"
    elif num == 29:
        name = "Amavasya"
    return num, paksha, name


def _yoga(d):
    total = (_moon_lon(d) + _sun_lon(d)) % 360.0
    return int(total // (360.0 / 27)) % 27


def _karana(d):
    diff = (_moon_lon(d) - _sun_lon(d)) % 360.0
    idx = int(diff // 6) % 60
    if idx == 0:
        return "Kimstughna"
    if idx >= 57:
        return ["Shakuni", "Chatushpada", "Naga"][idx - 57]
    return MOVABLE_KARANA[(idx - 1) % 7]


def _rahu_kaal(date, lat=23.0):
    sunrise, sunset = _sun_times(date, lat)
    segment = (sunset - sunrise) / 8.0
    # segment number (1-based) by weekday, Monday first
    table = [2, 7, 5, 6, 4, 3, 8]
    seg = table[date.weekday()]
    start = sunrise + (seg - 1) * segment
    return _hms(start), _hms(start + segment)


# --------------------------------------------------------------------------- #
# shared computation
# --------------------------------------------------------------------------- #
def _core(inputs, fallback=DEFAULT_DAY):
    dob = _parse_date(inputs.get("dob"), fallback)
    tob = _parse_time(inputs.get("tob"), 6.0)
    lat = f.numval(inputs.get("latitude"), 23.0)
    d = _days(dob, tob)
    moon = _moon_lon(d)
    sun = _sun_lon(d)
    nak, pada, frac = _nakshatra(moon)
    rashi = _rashi(moon)
    lagna = _lagna(d, tob)
    return {
        "dob": dob, "tob": tob, "lat": lat, "days": d,
        "moon": moon, "sun": sun, "nak": nak, "pada": pada, "frac": frac,
        "rashi": rashi, "lagna": lagna,
    }


def _planet_rows(core):
    rows = []
    for name, lon in _body_longitudes(core["days"]):
        sign = _rashi(lon)
        house = (sign - core["lagna"]) % 12 + 1
        nk, pd, _ = _nakshatra(lon)
        rows.append([name, RASHIS[sign] + " (" + RASHIS_SANSKRIT[sign] + ")",
                     f.num(lon % 30, 1) + "°", str(house),
                     NAKSHATRAS[nk] + " pada " + str(pd)])
    return rows


def _dasha_timeline(dob, moon):
    nak, _, frac = _nakshatra(moon)
    start_index = nak % 9
    remaining = (1.0 - frac) * DASHA_ORDER[start_index][1]
    rows = []
    cursor = dob
    for step in range(9):
        lord, years = DASHA_ORDER[(start_index + step) % 9]
        span = remaining if step == 0 else years
        end = cursor + dt.timedelta(days=span * 365.25)
        rows.append([lord, cursor.isoformat(), end.isoformat(), f.num(span, 1)])
        cursor = end
    return rows


def _ashtakoot(boy, girl):
    b_nak, b_pada, _ = _nakshatra(boy["moon"])
    g_nak, g_pada, _ = _nakshatra(girl["moon"])
    b_rashi = _rashi(boy["moon"])
    g_rashi = _rashi(girl["moon"])

    # 1. Varna (1)
    def varna(r):
        if r in (3, 7, 11):
            return 3  # water -> Brahmin
        if r in (0, 4, 8):
            return 2  # fire -> Kshatriya
        if r in (1, 5, 9):
            return 1  # earth -> Vaishya
        return 0      # air -> Shudra
    varna_score = 1 if varna(b_rashi) >= varna(g_rashi) else 0

    # 2. Vashya (2)
    groups = [0, 0, 1, 2, 3, 1, 1, 4, 0, 2, 1, 2]
    matrix = [[2, 1, 1, 0, 1], [1, 2, 0, 1, 1], [1, 0, 2, 1, 1],
              [0, 1, 1, 2, 1], [1, 1, 1, 1, 2]]
    vashya_score = matrix[groups[b_rashi]][groups[g_rashi]]

    # 3. Tara (3)
    def tara_good(count):
        return (count % 9) in (0, 2, 4, 6, 8)
    t1 = (b_nak - g_nak) % 27 + 1
    t2 = (g_nak - b_nak) % 27 + 1
    tara_score = (1.5 if tara_good(t1) else 0) + (1.5 if tara_good(t2) else 0)

    # 4. Yoni (4)
    animal = YONI_ANIMALS
    enemies = [{"Cow", "Tiger"}, {"Elephant", "Lion"}, {"Horse", "Buffalo"},
               {"Dog", "Deer"}, {"Cat", "Rat"}, {"Monkey", "Sheep"},
               {"Mongoose", "Serpent"}]
    a, b = animal[b_nak], animal[g_nak]
    if a == b:
        yoni_score = 4
    elif any(a in e and b in e for e in enemies):
        yoni_score = 0
    else:
        yoni_score = 2

    # 5. Graha Maitri (5)
    friends = {
        "Sun": {"Moon", "Mars", "Jupiter"}, "Moon": {"Sun", "Mercury"},
        "Mars": {"Sun", "Moon", "Jupiter"}, "Mercury": {"Sun", "Venus"},
        "Jupiter": {"Sun", "Moon", "Mars"}, "Venus": {"Mercury", "Saturn"},
        "Saturn": {"Mercury", "Venus"},
    }
    enemies_p = {
        "Sun": {"Venus", "Saturn"}, "Moon": set(), "Mars": {"Mercury"},
        "Mercury": {"Moon"}, "Jupiter": {"Mercury", "Venus"},
        "Venus": {"Sun", "Moon"}, "Saturn": {"Sun", "Moon", "Mars"},
    }

    def rel(x, y):
        if y in friends.get(x, set()):
            return 1
        if y in enemies_p.get(x, set()):
            return -1
        return 0
    bl, gl = RASHI_LORDS[b_rashi], RASHI_LORDS[g_rashi]
    r1, r2 = rel(bl, gl), rel(gl, bl)
    if r1 * r2 < 0:
        maitri_score = 1
    elif r1 == r2 == 0:
        maitri_score = 3
    else:
        maitri_score = {2: 5, 1: 4}.get(r1 + r2, 3)

    # 6. Gana (6)
    gb, gg = GANA[b_nak], GANA[g_nak]
    if gb == gg:
        gana_score = 6
    elif {gb, gg} == {"Deva", "Manushya"}:
        gana_score = 5
    elif {gb, gg} == {"Deva", "Rakshasa"}:
        gana_score = 1
    else:
        gana_score = 0

    # 7. Bhakoot (7)
    diff = (b_rashi - g_rashi) % 12 + 1
    bhakoot_score = 0 if diff in (2, 5, 6, 8, 9, 12) else 7

    # 8. Nadi (8)
    nadi_score = 8 if NADI[b_nak] != NADI[g_nak] else 0

    kootas = [
        ("Varna", "Ego & compatibility", varna_score, 1),
        ("Vashya", "Mutual attraction", vashya_score, 2),
        ("Tara", "Health & destiny", tara_score, 3),
        ("Yoni", "Physical compatibility", yoni_score, 4),
        ("Graha Maitri", "Mental affinity", maitri_score, 5),
        ("Gana", "Temperament", gana_score, 6),
        ("Bhakoot", "Emotional bond", bhakoot_score, 7),
        ("Nadi", "Health & progeny", nadi_score, 8),
    ]
    total = sum(k[2] for k in kootas)
    return kootas, total


def _verdict(total):
    if total >= 32:
        return "Excellent match"
    if total >= 24:
        return "Very good match"
    if total >= 18:
        return "Average match"
    return "Below average match"


def _manglik(core):
    mars = None
    for name, lon in _body_longitudes(core["days"]):
        if name == "Mars":
            mars = lon
            break
    mars_sign = _rashi(mars)
    house = (mars_sign - core["lagna"]) % 12 + 1
    moon_house = (mars_sign - _rashi(core["moon"])) % 12 + 1
    bad = (1, 4, 7, 8, 12)
    lagna_afflicted = house in bad
    moon_afflicted = moon_house in bad
    if lagna_afflicted and moon_afflicted:
        level = "Manglik (strong)"
    elif lagna_afflicted or moon_afflicted:
        level = "Partially Manglik"
    else:
        level = "Non-Manglik"
    return level, house, moon_house, mars


def _kaal_sarp(core):
    rahu = ketu = None
    planets = []
    for name, lon in _body_longitudes(core["days"]):
        if name == "Rahu":
            rahu = lon
        elif name == "Ketu":
            ketu = lon
        elif name != "Sun":
            planets.append((name, lon))
    start, end = sorted((rahu, ketu))
    inside = [n for n, lon in planets if start <= lon <= end]
    if len(inside) == len(planets):
        return True, "Kaal Sarp Yoga present", inside
    if len(inside) == 0:
        return False, "No Kaal Sarp Yoga", inside
    return False, "No Kaal Sarp Yoga (planets on both sides)", inside


def _nakshatra_syllables(idx):
    table = [
        ["Chu", "Che", "Cho", "La"], ["Li", "Lu", "Le", "Lo"],
        ["A", "I", "U", "E"], ["O", "Va", "Vi", "Vu"],
        ["Ve", "Vo", "Ka", "Ki"], ["Ku", "Gha", "Nga", "Chha"],
        ["Ke", "Ko", "Ha", "Hi"], ["Hu", "He", "Ho", "Da"],
        ["Di", "Du", "De", "Do"], ["Ma", "Mi", "Mu", "Me"],
        ["Mo", "Ta", "Ti", "Tu"], ["Te", "To", "Pa", "Pi"],
        ["Pu", "Sha", "Na", "Tha"], ["Pe", "Po", "Ra", "Ri"],
        ["Ru", "Re", "Ro", "Ta"], ["Ti", "Tu", "Te", "To"],
        ["Na", "Ni", "Nu", "Ne"], ["No", "Ya", "Yi", "Yu"],
        ["Ye", "Yo", "Bha", "Bhi"], ["Bhu", "Dha", "Pha", "Dha"],
        ["Bhe", "Bho", "Ja", "Ji"], ["Ju", "Je", "Jo", "Gha"],
        ["Ga", "Gi", "Gu", "Ge"], ["Go", "Sa", "Si", "Su"],
        ["Se", "So", "Da", "Di"], ["Du", "Tha", "Jha", "Na"],
        ["De", "Do", "Cha", "Chi"],
    ]
    return table[idx % 27]


# --------------------------------------------------------------------------- #
# engines
# --------------------------------------------------------------------------- #
def _planets_table(core, title="Planetary positions"):
    return f.table(["Planet", "Rashi", "Degree", "House", "Nakshatra"],
                   _planet_rows(core), title)


def kundli(inputs, schema):
    core = _core(inputs)
    nak_name = NAKSHATRAS[core["nak"]]
    rashi = RASHIS[core["rashi"]]
    return {
        "summary": f.summary(
            "Janma Rashi & Nakshatra",
            "{} · {} (pada {})".format(rashi, nak_name, core["pada"]),
            "Lagna: {} · Born {}".format(RASHIS[core["lagna"]], core["dob"].isoformat()),
            "INR", "text"),
        "cards": [
            f.card("Moon sign (Rashi)", rashi, RASHIS_SANSKRIT[core["rashi"]], "INR", "text"),
            f.card("Birth star (Nakshatra)", nak_name, "Pada {}".format(core["pada"]), "INR", "text"),
            f.card("Ascendant (Lagna)", RASHIS[core["lagna"]], "Approximate from birth time", "INR", "text"),
            f.card("Moon longitude", f.num(core["moon"], 2) + "°", "Sidereal approximation", "INR", "text"),
        ],
        "stats": [
            f.stat("Rashi lord", RASHI_LORDS[core["rashi"]]),
            f.stat("Nakshatra lord", NAK_LORDS[core["nak"] % 9]),
            f.stat("Gana", GANA[core["nak"]]),
        ],
        "tables": {"planets": _planets_table(core), "houses": _house_table(core)},
        "note": "Traditional/for entertainment: computed with a simplified mean ephemeris.",
    }


def _house_table(core):
    rows = []
    for h in range(1, 13):
        sign = (core["lagna"] + h - 1) % 12
        rows.append([str(h), RASHIS[sign], RASHI_LORDS[sign]])
    return f.table(["House", "Rashi", "Lord"], rows, "Whole-sign houses from Lagna")


def kundli_report(inputs, schema):
    core = _core(inputs)
    nak_name = NAKSHATRAS[core["nak"]]
    level, house, moon_house, _ = _manglik(core)
    ks, ks_note, _ = _kaal_sarp(core)
    dasha = _dasha_timeline(core["dob"], core["moon"])
    return {
        "summary": f.summary(
            "Kundli report for {}".format(core["dob"].isoformat()),
            "{} · {}".format(RASHIS[core["rashi"]], nak_name),
            "Lagna {} · Manglik: {}".format(RASHIS[core["lagna"]], level),
            "INR", "text"),
        "cards": [
            f.card("Rashi", RASHIS[core["rashi"]], RASHIS_SANSKRIT[core["rashi"]], "INR", "text"),
            f.card("Nakshatra", nak_name, "Pada {}".format(core["pada"]), "INR", "text"),
            f.card("Lagna", RASHIS[core["lagna"]], "Approximate", "INR", "text"),
            f.card("Manglik status", level, "Mars in house {}".format(house), "INR", "text"),
            f.card("Kaal Sarp", "Present" if ks else "Absent", ks_note, "INR", "text"),
            f.card("Current Mahadasha", dasha[0][0], "{} to {}".format(dasha[0][1], dasha[0][2]), "INR", "text"),
        ],
        "stats": [
            f.stat("Rashi lord", RASHI_LORDS[core["rashi"]]),
            f.stat("Nakshatra lord", NAK_LORDS[core["nak"] % 9]),
            f.stat("Gana", GANA[core["nak"]]),
            f.stat("Nadi", ["Adi", "Madhya", "Antya"][NADI[core["nak"]] - 1]),
        ],
        "tables": {
            "planets": _planets_table(core),
            "dasha": f.table(["Mahadasha", "From", "To", "Years"], dasha, "Vimshottari sequence"),
            "houses": _house_table(core),
        },
        "exportTables": ["planets", "dasha"],
        "note": "Traditional/for entertainment: a simplified Vedic report, not a substitute for a professional reading.",
    }


def kundli_matching(inputs, schema):
    boy = _core({"dob": inputs.get("boy_dob"), "tob": inputs.get("boy_tob")}, DEFAULT_DAY)
    girl = _core({"dob": inputs.get("girl_dob"), "tob": inputs.get("girl_tob")}, DEFAULT_DAY)
    kootas, total = _ashtakoot(boy, girl)
    rows = [[k[0], k[1], f.num(k[2], 1) + " / " + str(k[3])] for k in kootas]
    return {
        "summary": f.summary(
            "Ashtakoot Guna Milan", f.num(total, 1) + " / 36", _verdict(total), "INR", "text"),
        "cards": [
            f.card("Boy's Nakshatra", NAKSHATRAS[_nakshatra(boy["moon"])[0]], RASHIS[_rashi(boy["moon"])], "INR", "text"),
            f.card("Girl's Nakshatra", NAKSHATRAS[_nakshatra(girl["moon"])[0]], RASHIS[_rashi(girl["moon"])], "INR", "text"),
            f.card("Guna score", f.num(total, 1), "out of 36", "INR", "text"),
            f.card("Verdict", _verdict(total), "Traditional 36-point scale", "INR", "text"),
        ],
        "chart": f.chart("bar", [k[0] for k in kootas],
                         [{"label": "Gunas scored", "data": [round(k[2], 1) for k in kootas]}], False,
                         title="Koot-wise score"),
        "tables": {"koot": f.table(["Koot", "Signifies", "Score"], rows, "Ashtakoot breakdown")},
        "exportTables": ["koot"],
        "note": "Traditional/for entertainment: matching is indicative only; many factors are involved.",
    }


def nakshatra(inputs, schema):
    core = _core(inputs)
    nak_name = NAKSHATRAS[core["nak"]]
    syllables = _nakshatra_syllables(core["nak"])
    return {
        "summary": f.summary("Your birth star", nak_name, "Pada {}".format(core["pada"]), "INR", "text"),
        "cards": [
            f.card("Nakshatra", nak_name, "Rashi {}".format(RASHIS[core["rashi"]]), "INR", "text"),
            f.card("Pada", str(core["pada"]), "Quarter of the nakshatra", "INR", "text"),
            f.card("Lord", NAK_LORDS[core["nak"] % 9], "Vimshottari ruler", "INR", "text"),
            f.card("Deity / Gana", GANA[core["nak"]], "Temperament group", "INR", "text"),
        ],
        "stats": [
            f.stat("Nadi", ["Adi", "Madhya", "Antya"][NADI[core["nak"]] - 1]),
            f.stat("Yoni (animal)", YONI_ANIMALS[core["nak"]]),
            f.stat("Naming syllables", ", ".join(syllables)),
        ],
        "tables": {"syllables": f.table(
            ["Pada", "Naming syllable"], [[str(i + 1), syllables[i]] for i in range(4)],
            "Namakshar by pada")},
        "note": "Traditional/for entertainment: nakshatra derived from a simplified mean Moon.",
    }


def vimshottari_dasha(inputs, schema):
    core = _core(inputs)
    rows = _dasha_timeline(core["dob"], core["moon"])
    years = [f.numval(r[3], 0) for r in rows]
    return {
        "summary": f.summary("Vimshottari Mahadasha", rows[0][0],
                             "First period from {}".format(rows[0][1]), "INR", "text"),
        "cards": [
            f.card("Starting lord", rows[0][0], "Balance at birth", "INR", "text"),
            f.card("First period ends", rows[0][2], "Mahadasha change", "INR", "text"),
            f.card("Total cycle", "120 years", "Nine planetary periods", "INR", "text"),
        ],
        "chart": f.chart("bar", [r[0] for r in rows],
                         [{"label": "Years", "data": years}], False, title="Mahadasha lengths"),
        "tables": {"dasha": f.table(["Mahadasha", "From", "To", "Years"], rows, "Vimshottari timeline")},
        "exportTables": ["dasha"],
        "note": "Traditional/for entertainment: dates assume 365.25-day years and a mean Moon.",
    }


def dosha_checker(inputs, schema):
    core = _core(inputs)
    level, house, moon_house, _ = _manglik(core)
    ks, ks_note, inside = _kaal_sarp(core)
    rows = [
        ["Manglik (Mangal Dosha)", level, "Mars in house {} from Lagna, {} from Moon".format(house, moon_house)],
        ["Kaal Sarp Yoga", "Present" if ks else "Absent", ks_note],
    ]
    return {
        "summary": f.summary("Dosha check", level, ks_note, "INR", "text"),
        "cards": [
            f.card("Manglik", level, "Mars house {}".format(house), "INR", "text"),
            f.card("Kaal Sarp", "Yes" if ks else "No", "{} planets between Rahu-Ketu".format(len(inside)), "INR", "text"),
            f.card("Moon sign", RASHIS[core["rashi"]], RASHIS_SANSKRIT[core["rashi"]], "INR", "text"),
        ],
        "tables": {"dosha": f.table(["Dosha", "Status", "Basis"], rows, "Simplified dosha scan")},
        "note": "Traditional/for entertainment: doshas are evaluated with simple house rules only.",
    }


def sade_sati(inputs, schema):
    core = _core(inputs)
    today = dt.date.today()
    sat = None
    for name, lon in _body_longitudes(_days(today, 12.0)):
        if name == "Saturn":
            sat = _rashi(lon)
            break
    diff = (sat - core["rashi"]) % 12
    if diff == 11:
        phase = "First phase (rising) — Saturn over 12th from Moon"
    elif diff == 0:
        phase = "Second phase (peak) — Saturn over Moon sign"
    elif diff == 1:
        phase = "Third phase (setting) — Saturn over 2nd from Moon"
    else:
        phase = "Not under Sade Sati"
    active = diff in (11, 0, 1)
    rows = []
    for i, label in enumerate(["12th from Moon (rising)", "Over Moon (peak)", "2nd from Moon (setting)"]):
        rows.append([label, "Active" if diff == (11, 0, 1)[i] else "—"])
    return {
        "summary": f.summary("Sade Sati status", "Active" if active else "Not active",
                             phase, "INR", "text"),
        "cards": [
            f.card("Moon sign", RASHIS[core["rashi"]], "Natal", "INR", "text"),
            f.card("Saturn transit sign", RASHIS[sat], "Estimated", "INR", "text"),
            f.card("Phase", "Active" if active else "Clear", phase, "INR", "text"),
        ],
        "tables": {"phase": f.table(["Phase", "Status"], rows, "Sade Sati phases")},
        "note": "Traditional/for entertainment: Saturn position is a mean-longitude estimate.",
    }


def _panchang_block(date, lat):
    d = _days(date, 12.0)
    t_num, paksha, t_name = _tithi(d)
    nk, pada, _ = _nakshatra(_moon_lon(d))
    yg = _yoga(d)
    kr = _karana(d)
    sunrise, sunset = _sun_times(date, lat)
    rk_start, rk_end = _rahu_kaal(date, lat)
    return {
        "tithi": "{} {}".format(paksha, t_name),
        "nakshatra": "{} (pada {})".format(NAKSHATRAS[nk], pada),
        "yoga": YOGAS[yg],
        "karana": kr,
        "weekday": WEEKDAYS[date.weekday()],
        "sunrise": _hms(sunrise),
        "sunset": _hms(sunset),
        "rahu": (rk_start, rk_end),
    }


def panchang(inputs, schema):
    date = _parse_date(inputs.get("date"), dt.date.today())
    lat = f.numval(inputs.get("latitude"), 23.0)
    p = _panchang_block(date, lat)
    rows = [
        ["Weekday", p["weekday"]],
        ["Tithi", p["tithi"]],
        ["Nakshatra", p["nakshatra"]],
        ["Yoga", p["yoga"]],
        ["Karana", p["karana"]],
        ["Sunrise", p["sunrise"]],
        ["Sunset", p["sunset"]],
        ["Rahu Kaal", "{} to {}".format(p["rahu"][0], p["rahu"][1])],
    ]
    return {
        "summary": f.summary("Panchang for {}".format(date.isoformat()), p["tithi"],
                             "{} · {}".format(p["weekday"], p["nakshatra"]), "INR", "text"),
        "cards": [
            f.card("Nakshatra", p["nakshatra"], "", "INR", "text"),
            f.card("Yoga", p["yoga"], "", "INR", "text"),
            f.card("Karana", p["karana"], "", "INR", "text"),
            f.card("Rahu Kaal", "{}–{}".format(p["rahu"][0], p["rahu"][1]), "Avoid new starts", "INR", "text"),
        ],
        "tables": {"panchang": f.table(["Element", "Value"], rows, "Daily panchang")},
        "note": "Traditional/for entertainment: sunrise uses a simplified solar formula for the given latitude.",
    }


def navamsa_gemstone(inputs, schema):
    core = _core(inputs)
    span = 30.0 / 9.0
    nav_part = int((core["moon"] % 30) // span) % 9
    nav_sign = (core["rashi"] * 9 + nav_part) % 12
    lord = RASHI_LORDS[core["lagna"]]
    stone, metal, day, finger = GEMSTONES.get(lord, ("—", "—", "—", "—"))
    rows = []
    for planet, (gem, met, dy, fg) in GEMSTONES.items():
        rows.append([planet, gem, met, dy, fg])
    return {
        "summary": f.summary("Recommended gemstone", stone,
                             "For Lagna lord {}".format(lord), "INR", "text"),
        "cards": [
            f.card("Lagna", RASHIS[core["lagna"]], "Lord {}".format(lord), "INR", "text"),
            f.card("Navamsa sign", RASHIS[nav_sign], "9th divisional chart", "INR", "text"),
            f.card("Gemstone", stone, "for {}".format(lord), "INR", "text"),
            f.card("Wear on", "{} ({})".format(day, finger), metal, "INR", "text"),
        ],
        "tables": {"gems": f.table(["Planet", "Gemstone", "Metal", "Day", "Finger"], rows, "Gemstone reference")},
        "note": "Traditional/for entertainment: consult a qualified astrologer before wearing any gemstone.",
    }


def _digital_root(n):
    n = abs(int(n))
    while n > 9:
        n = sum(int(c) for c in str(n))
    return n


def numerology(inputs, schema):
    dob = _parse_date(inputs.get("dob"), DEFAULT_DAY)
    name = (inputs.get("name") or "").strip()
    mulank = _digital_root(dob.day)
    bhagyank = _digital_root(dob.day + dob.month + dob.year)
    rows = []
    for num in sorted(DIGIT_MEANING):
        planet, meaning = DIGIT_MEANING[num]
        rows.append([str(num), planet, meaning])
    cards = [
        f.card("Mulank (root number)", str(mulank), DIGIT_MEANING[mulank][1], "INR", "text"),
        f.card("Bhagyank (destiny number)", str(bhagyank), DIGIT_MEANING[bhagyank][1], "INR", "text"),
    ]
    if name:
        total = sum((ord(c.lower()) - 96) for c in name if c.isalpha())
        namank = _digital_root(total)
        cards.append(f.card("Namank (name number)", str(namank), DIGIT_MEANING[namank][1], "INR", "text"))
    return {
        "summary": f.summary("Numerology summary", "Mulank {} · Bhagyank {}".format(mulank, bhagyank),
                             "From date of birth {}".format(dob.isoformat()), "INR", "text"),
        "cards": cards,
        "stats": [
            f.stat("Ruling planet", DIGIT_MEANING[mulank][0]),
            f.stat("Lucky colour", ["Red", "White", "Yellow", "Grey", "Green",
                                    "Blue", "Purple", "Black", "Crimson"][mulank - 1]),
        ],
        "tables": {"numbers": f.table(["Number", "Planet", "Traits"], rows, "Number meanings")},
        "note": "Traditional/for entertainment: numerology is a belief system, not science.",
    }


def love_compatibility(inputs, schema):
    boy = _core({"dob": inputs.get("boy_dob"), "tob": inputs.get("boy_tob")}, DEFAULT_DAY)
    girl = _core({"dob": inputs.get("girl_dob"), "tob": inputs.get("girl_tob")}, DEFAULT_DAY)
    kootas, guna = _ashtakoot(boy, girl)
    gunna_pct = guna / 36.0 * 70.0

    def element(r):
        if r in (0, 4, 8):
            return "Fire"
        if r in (1, 5, 9):
            return "Earth"
        if r in (2, 6, 10):
            return "Air"
        return "Water"
    be, ge = element(boy["rashi"]), element(girl["rashi"])
    friendly = {("Fire", "Air"), ("Air", "Fire"), ("Earth", "Water"), ("Water", "Earth")}
    incompatible = {("Fire", "Water"), ("Water", "Fire"), ("Earth", "Air"), ("Air", "Earth")}
    if be == ge:
        elem_score = 30
        elem_note = "Same element — natural ease"
    elif (be, ge) in friendly:
        elem_score = 24
        elem_note = "Friendly elements — supportive"
    elif (be, ge) in incompatible:
        elem_score = 8
        elem_note = "Opposing elements — needs effort"
    else:
        elem_score = 15
        elem_note = "Neutral elements — balanced"
    total = round(gunna_pct + elem_score)
    return {
        "summary": f.summary("Love compatibility", str(total) + " / 100",
                             "{} · {} + {}".format(_verdict(guna), be, ge), "INR", "text"),
        "cards": [
            f.card("Guna Milan", f.num(guna, 1) + " / 36", _verdict(guna), "INR", "text"),
            f.card("Element match", "{}, {}".format(be, ge), elem_note, "INR", "text"),
            f.card("Overall score", str(total) + " %", "Guna + element blend", "INR", "text"),
        ],
        "chart": f.chart("bar", [k[0] for k in kootas],
                         [{"label": "Gunas", "data": [round(k[2], 1) for k in kootas]}], False,
                         title="Ashtakoot contribution"),
        "tables": {"koot": f.table(["Koot", "Score"], [[k[0], f.num(k[2], 1)] for k in kootas],
                                   "Koot scores")},
        "note": "Traditional/for entertainment: compatibility blends Ashtakoot gunas with Western-style elements.",
    }


def horoscope(inputs, schema):
    rashi = inputs.get("rashi") or RASHIS[0]
    if rashi not in RASHIS:
        rashi = RASHIS[0]
    idx = RASHIS.index(rashi)
    period = inputs.get("period") or "daily"
    seed = (dt.date.today().toordinal() // (7 if period == "weekly" else 30 if period == "monthly" else 1)) + idx * 7
    fields = ["Love", "Career", "Money", "Health"]
    preds = [
        "A conversation clears a long-standing doubt.",
        "Steady effort brings recognition from seniors.",
        "A small saving today prevents a future worry.",
        "Rest and routine keep your energy high.",
    ]
    cards = []
    for i, field in enumerate(fields):
        tone = ["positive", "positive", "neutral", "caution"][(seed + i) % 4]
        cards.append(f.card(field, tone.title(), preds[(seed + i) % len(preds)], "INR", "text"))
    lucky_num = (seed % 9) + 1
    colours = ["Red", "White", "Yellow", "Grey", "Green", "Blue", "Purple", "Black", "Crimson"]
    return {
        "summary": f.summary("{} Rashifal".format(rashi), preds[seed % len(preds)],
                             "{} outlook".format(period.title()), "INR", "text"),
        "cards": cards,
        "stats": [
            f.stat("Rashi", rashi, RASHI_LORDS[idx]),
            f.stat("Lucky number", str(lucky_num)),
            f.stat("Lucky colour", colours[(seed + idx) % 9]),
        ],
        "tables": {"signs": f.table(
            ["Rashi", "Lord", "Forecast"],
            [[RASHIS[i], RASHI_LORDS[i], preds[(seed + i) % len(preds)]] for i in range(12)],
            "All signs")},
        "note": "Traditional/for entertainment: forecasts are generated deterministically, not divined.",
    }


def baby_names(inputs, schema):
    core = _core(inputs)
    gender = inputs.get("gender") or "any"
    syllables = _nakshatra_syllables(core["nak"])
    chosen = syllables[core["pada"] - 1]
    pool = list(SAMPLE_NAMES)
    start = core["nak"] % len(pool)
    picks = [pool[(start + i) % len(pool)] for i in range(8)]
    rows = [[NAKSHATRAS[core["nak"]], "Pada {}".format(core["pada"]), chosen]]
    for i, s in enumerate(syllables):
        rows.append([NAKSHATRAS[core["nak"]], "Pada {}".format(i + 1), s])
    return {
        "summary": f.summary("Naming syllable (Namakshar)", chosen,
                             "For {} pada of {}".format(core["pada"], NAKSHATRAS[core["nak"]]),
                             "INR", "text"),
        "cards": [
            f.card("Nakshatra", NAKSHATRAS[core["nak"]], "Birth star", "INR", "text"),
            f.card("Pada", str(core["pada"]), "Recommended letter: {}".format(chosen), "INR", "text"),
            f.card("Gender", gender.title(), "For reference", "INR", "text"),
        ],
        "stats": [f.stat("Example name", picks[0], "using the pada syllable")],
        "tables": {
            "syllables": f.table(["Nakshatra", "Pada", "Syllable"], rows, "Naming syllables"),
            "names": f.table(["Example names"], [[n] for n in picks], "Name ideas (examples)"),
        },
        "exportTables": ["syllables"],
        "note": "Traditional/for entertainment: these are illustrative examples, not a name database.",
    }


def _deck():
    deck = list(TAROT_MAJOR)
    for suit in TAROT_SUITS:
        for rank in TAROT_RANKS:
            deck.append("{} of {}".format(rank, suit))
    return deck


def tarot(inputs, schema):
    date = _parse_date(inputs.get("date"), dt.date.today())
    spread = inputs.get("spread") or "three"
    deck = _deck()
    count = {"one": 1, "three": 3, "celtic": 5}.get(spread, 3)
    seed = date.toordinal()
    picks = []
    used = set()
    for i in range(count):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        idx = seed % len(deck)
        while idx in used:
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            idx = seed % len(deck)
        used.add(idx)
        reversed_ = (seed // 7) % 2 == 0
        picks.append((deck[idx], "Reversed" if reversed_ else "Upright"))
    rows = [[c, o] for c, o in picks]
    return {
        "summary": f.summary("Your tarot draw", picks[0][0], picks[0][1], "INR", "text"),
        "cards": [f.card("Card {}".format(i + 1), c, o, "INR", "text") for i, (c, o) in enumerate(picks)],
        "tables": {"draw": f.table(["Card", "Orientation"], rows, "Deterministic draw (seeded by date)")},
        "note": "Traditional/for entertainment: cards are drawn deterministically from the date, not randomly.",
    }


def festival_calendar(inputs, schema):
    year = int(f.numval(inputs.get("year"), dt.date.today().year))
    rows = []
    for month, day, name, note in FESTIVALS:
        rows.append([dt.date(year, month, day).isoformat(), name, note])
    return {
        "summary": f.summary("Festival calendar {}".format(year), str(len(rows)) + " festivals",
                             "Approximate dates for planning", "INR", "text"),
        "cards": [
            f.card("Year", str(year), "", "INR", "text"),
            f.card("Listed festivals", str(len(rows)), "Major observances", "INR", "text"),
        ],
        "tables": {"festivals": f.table(["Date", "Festival", "Significance"], rows, "Festival dates")},
        "exportTables": ["festivals"],
        "note": "Traditional/for entertainment: lunar festival dates vary by region and year; verify locally.",
    }


def panchak_dates(inputs, schema):
    year = int(f.numval(inputs.get("year"), dt.date.today().year))
    in_window = []
    for n in range(366):
        day = dt.date(year, 1, 1) + dt.timedelta(days=n)
        if day.year != year:
            break
        lon = _moon_lon(_days(day, 12.0))
        if 293.33 <= lon < 360.0:
            in_window.append(day)
    windows = []
    start = None
    prev = None
    for day in in_window:
        if prev is None or (day - prev).days > 1:
            if start is not None:
                windows.append((start, prev))
            start = day
        prev = day
    if start is not None:
        windows.append((start, prev))
    rows = [[s.isoformat(), e.isoformat(), str((e - s).days + 1) + " days"] for s, e in windows]
    if not rows:
        rows = [["—", "—", "No Panchak window found"]]
    return {
        "summary": f.summary("Panchak periods {}".format(year), str(len(windows)) + " windows",
                             "Moon in Aquarius/Pisces (Dhanishtha to Revati)", "INR", "text"),
        "cards": [
            f.card("Year", str(year), "", "INR", "text"),
            f.card("Panchak windows", str(len(windows)), "Approximate", "INR", "text"),
        ],
        "tables": {"windows": f.table(["From", "To", "Duration"], rows, "Panchak dates")},
        "exportTables": ["windows"],
        "note": "Traditional/for entertainment: computed from a simplified mean lunar longitude.",
    }


def _day_score(date):
    d = _days(date, 12.0)
    t_num, _, _ = _tithi(d)
    nk, _, _ = _nakshatra(_moon_lon(d))
    good_tithi = t_num not in (3, 7, 8, 13, 17, 22, 27, 29)
    good_nak = nk not in (0, 4, 8, 9, 15, 17, 18, 22, 23, 26)
    good_day = date.weekday() not in (1, 6)
    score = int(good_tithi) + int(good_nak) + int(good_day)
    return score, t_num, nk


def muhurat_finder(inputs, schema):
    start = _parse_date(inputs.get("start_date"), dt.date.today())
    purpose = inputs.get("purpose") or PANCHANG_PURPOSES[0]
    candidates = []
    for n in range(45):
        day = start + dt.timedelta(days=n)
        score, t_num, nk = _day_score(day)
        if score >= 2:
            sunrise, sunset = _sun_times(day, 23.0)
            abhijit_start = 12.0 - (sunset - sunrise) / 24.0
            candidates.append([day.isoformat(), "%s to %s" % (_hms(abhijit_start), _hms(abhijit_start + (sunset - sunrise) / 12.0)),
                               NAKSHATRAS[nk], "Score {}/3".format(score)])
        if len(candidates) >= 10:
            break
    if not candidates:
        candidates = [["—", "—", "—", "No strong muhurat in range"]]
    return {
        "summary": f.summary("Muhurat for {}".format(purpose), candidates[0][0],
                             "Abhijit window {} · {}".format(candidates[0][1], candidates[0][2]), "INR", "text"),
        "cards": [
            f.card("Purpose", purpose, "Selected activity", "INR", "text"),
            f.card("Best date", candidates[0][0], candidates[0][3], "INR", "text"),
            f.card("Window", candidates[0][1], "Abhijit muhurat (approx.)", "INR", "text"),
        ],
        "tables": {"muhurat": f.table(["Date", "Abhijit window", "Nakshatra", "Score"], candidates, "Favourable days")},
        "exportTables": ["muhurat"],
        "note": "Traditional/for entertainment: a simplified shubh-muhurat scan, not a full panchang.",
    }


def aaj_ka_panchang_rashifal(inputs, schema):
    date = _parse_date(inputs.get("date"), dt.date.today())
    lat = f.numval(inputs.get("latitude"), 23.0)
    p = _panchang_block(date, lat)
    seed = date.toordinal()
    preds = [
        "Favourable day for new initiatives.",
        "Patience pays; avoid hasty decisions.",
        "A helpful person appears when needed.",
        "Focus on health and family today.",
        "Unexpected gains through effort.",
        "Travel brings a pleasant surprise.",
    ]
    rows = []
    for i in range(12):
        rows.append([RASHIS[i], RASHI_LORDS[i], preds[(seed + i) % len(preds)]])
    return {
        "summary": f.summary("Aaj ka Panchang — {}".format(date.isoformat()), p["tithi"],
                             "{} · {}".format(p["weekday"], p["nakshatra"]), "INR", "text"),
        "cards": [
            f.card("Tithi", p["tithi"], "", "INR", "text"),
            f.card("Nakshatra", p["nakshatra"], "", "INR", "text"),
            f.card("Rahu Kaal", "{}–{}".format(p["rahu"][0], p["rahu"][1]), "Avoid auspicious work", "INR", "text"),
            f.card("Sunrise / Sunset", "{} / {}".format(p["sunrise"], p["sunset"]), "", "INR", "text"),
        ],
        "stats": [f.stat("Yoga", p["yoga"]), f.stat("Karana", p["karana"])],
        "tables": {
            "panchang": f.table(["Element", "Value"],
                                [["Yoga", p["yoga"]], ["Karana", p["karana"]],
                                 ["Sunrise", p["sunrise"]], ["Sunset", p["sunset"]],
                                 ["Rahu Kaal", "{}–{}".format(p["rahu"][0], p["rahu"][1])]],
                                "Panchang"),
            "rashifal": f.table(["Rashi", "Lord", "Rashifal"], rows, "Today's rashifal"),
        },
        "exportTables": ["rashifal"],
        "note": "Traditional/for entertainment: rashifal is generated deterministically from the date.",
    }


def gochar_alerts(inputs, schema):
    core = _core(inputs)
    today = dt.date.today()
    rows = []
    alerts = []
    for name, lon in _body_longitudes(_days(today, 12.0)):
        sign = _rashi(lon)
        house = (sign - core["rashi"]) % 12 + 1
        rows.append([name, RASHIS[sign], str(house)])
        if name in ("Saturn", "Jupiter", "Rahu", "Ketu") and house in (1, 7, 8, 12):
            alerts.append("{} transits house {} from your Moon — watch this period".format(name, house))
    if not alerts:
        alerts = ["No major transit alerts against your Moon sign right now."]
    return {
        "summary": f.summary("Gochar (transit) alerts", "{} alerts".format(len(alerts)),
                             "Relative to Moon sign {}".format(RASHIS[core["rashi"]]), "INR", "text"),
        "cards": [f.card("Alert", a, "", "INR", "text") for a in alerts[:4]],
        "tables": {"transits": f.table(["Planet", "Transit sign", "House from Moon"], rows, "Current transits")},
        "exportTables": ["transits"],
        "note": "Traditional/for entertainment: transits use mean longitudes for today's date.",
    }


def varshphal(inputs, schema):
    core = _core(inputs)
    today = dt.date.today()
    # find the solar-return date by comparing mean sun longitude to natal
    target = core["sun"]
    return_date = core["dob"].replace(year=today.year)
    if return_date < today:
        return_date = return_date.replace(year=today.year + 1)
    years_elapsed = today.year - core["dob"].year
    muntha = (core["lagna"] + years_elapsed) % 12
    year_lord = RASHI_LORDS[muntha]
    rows = [
        ["Solar return (approx.)", return_date.isoformat()],
        ["Age completing", str(years_elapsed)],
        ["Muntha rashi", RASHIS[muntha]],
        ["Year lord", year_lord],
        ["Natal Lagna", RASHIS[core["lagna"]]],
    ]
    return {
        "summary": f.summary("Varshphal {}".format(today.year), "Year lord " + year_lord,
                             "Muntha in {}".format(RASHIS[muntha]), "INR", "text"),
        "cards": [
            f.card("Muntha", RASHIS[muntha], "Progressed Lagna", "INR", "text"),
            f.card("Year lord", year_lord, "Ruler of the year", "INR", "text"),
            f.card("Solar return", return_date.isoformat(), "Approximate", "INR", "text"),
        ],
        "tables": {"year": f.table(["Element", "Value"], rows, "Annual chart")},
        "note": "Traditional/for entertainment: solar return is estimated from mean solar motion.",
    }


def lal_kitab(inputs, schema):
    core = _core(inputs)
    rows = []
    planets = []
    for name, lon in _body_longitudes(core["days"]):
        if name in ("Rahu", "Ketu"):
            planets.append((name, lon))
        else:
            planets.append((name, lon))
    for name, lon in planets:
        sign = _rashi(lon)
        house = (sign - core["lagna"]) % 12 + 1
        rows.append([name, str(house), RASHIS[sign], LAL_KITAB.get(name, "—")])
    return {
        "summary": f.summary("Lal Kitab remedies", "{} planets mapped".format(len(rows)),
                             "Based on house placement from Lagna", "INR", "text"),
        "cards": [
            f.card("Lagna", RASHIS[core["lagna"]], "Reference point", "INR", "text"),
            f.card("Moon sign", RASHIS[core["rashi"]], "", "INR", "text"),
        ],
        "tables": {"remedies": f.table(["Planet", "House", "Sign", "Remedy"], rows, "Lal Kitab remedies")},
        "exportTables": ["remedies"],
        "note": "Traditional/for entertainment: remedies are cultural suggestions, not medical or legal advice.",
    }


# --------------------------------------------------------------------------- #
# registry data
# --------------------------------------------------------------------------- #
def _s(content_how, content_formula, content_howto, content_faq):
    return {"how_it_works": content_how, "formula": content_formula,
            "how_to": content_howto, "faq": content_faq}


def _dob_inputs():
    return [
        {"id": "dob", "label": "Date of birth", "type": "date", "default": "1990-01-01"},
        {"id": "tob", "label": "Time of birth (HH:MM, 24h)", "type": "text", "default": "06:00",
         "help": "Optional. Used for the approximate Lagna."},
        {"id": "latitude", "label": "Latitude", "type": "number", "default": 23.0,
         "min": -90, "max": 90, "step": 0.5, "help": "Optional. Used for sunrise/sunset."},
    ]


ENGINES = {
    "kundli": kundli,
    "kundli-report": kundli_report,
    "kundli-matching": kundli_matching,
    "nakshatra": nakshatra,
    "vimshottari-dasha": vimshottari_dasha,
    "dosha-checker": dosha_checker,
    "sade-sati": sade_sati,
    "panchang": panchang,
    "navamsa-gemstone": navamsa_gemstone,
    "numerology": numerology,
    "love-compatibility": love_compatibility,
    "horoscope": horoscope,
    "baby-names": baby_names,
    "tarot": tarot,
    "festival-calendar": festival_calendar,
    "panchak-dates": panchak_dates,
    "muhurat-finder": muhurat_finder,
    "aaj-ka-panchang-rashifal": aaj_ka_panchang_rashifal,
    "gochar-alerts": gochar_alerts,
    "varshphal": varshphal,
    "lal-kitab": lal_kitab,
}


SCHEMAS = [
    {
        "slug": "kundli", "engine": "kundli", "category": "astrology",
        "title": "Kundli (Birth Chart) Calculator",
        "h1": "Kundli Calculator",
        "description": "Generate a simplified Vedic birth chart: Rashi, Nakshatra with pada, Lagna and planetary houses.",
        "keywords": "kundli, janam kundli, birth chart, rashi, nakshatra, lagna",
        "highlights": ["Rashi & Nakshatra with pada", "Approximate Lagna from birth time", "Planetary house table"],
        "inputs": _dob_inputs(),
        "related": ["kundli-report", "nakshatra", "vimshottari-dasha", "dosha-checker"],
        "content": _s(
            ["The chart is built from the Moon's longitude, calculated with a simplified mean-lunar formula. Rashi (12) and Nakshatra (27) are derived directly from that longitude; the Lagna is approximated from the birth time."],
            "Moon longitude = 218.316 + 13.176396 × days since J2000",
            ["Enter your date and time of birth.", "Add latitude for better sunrise estimates.", "Open the planetary table to see house placements."],
            [{"q": "Is this an exact kundli?", "a": "No. It uses a simplified ephemeris and is meant for learning and entertainment. For decisions, consult a professional astrologer."},
             {"q": "Why is the Lagna approximate?", "a": "A precise ascendant needs full sidereal time and longitude; here it is estimated from the Sun sign and birth hour."}]),
    },
    {
        "slug": "kundli-report", "engine": "kundli-report", "category": "astrology",
        "title": "Kundli Report (Detailed Birth Chart)",
        "h1": "Detailed Kundli Report",
        "description": "A combined report with planetary positions, Vimshottari dasha, Manglik and Kaal Sarp summary.",
        "keywords": "kundli report, detailed kundli, dasha, manglik, kaal sarp",
        "inputs": _dob_inputs(),
        "related": ["kundli", "vimshottari-dasha", "dosha-checker", "navamsa-gemstone"],
        "content": _s(
            ["This report brings together the birth chart, the Vimshottari dasha timeline and a simplified dosha scan in one place."],
            "Combined output of the kundli, dasha and dosha engines.",
            ["Fill in birth details.", "Review the planet and dasha tables.", "Check the dosha cards for a quick summary."],
            [{"q": "What is Vimshottari dasha?", "a": "A 120-year cycle of planetary periods that begins from the Moon's nakshatra at birth."},
             {"q": "Is the report personalised?", "a": "It is generated from your inputs but uses simplified rules, so treat it as educational."}]),
    },
    {
        "slug": "kundli-matching", "engine": "kundli-matching", "category": "astrology",
        "title": "Kundli Matching (Ashtakoot Guna Milan)",
        "h1": "Kundli Matching Calculator",
        "description": "Traditional 36-point Ashtakoot Guna Milan for marriage compatibility from both birth details.",
        "keywords": "kundli matching, guna milan, ashtakoot, marriage compatibility, 36 gunas",
        "highlights": ["All 8 koots scored out of 36", "Koot-wise bar chart", "Clear verdict"],
        "inputs": [
            {"id": "boy_dob", "label": "Boy's date of birth", "type": "date", "default": "1992-05-15"},
            {"id": "boy_tob", "label": "Boy's time of birth", "type": "text", "default": "06:00"},
            {"id": "girl_dob", "label": "Girl's date of birth", "type": "date", "default": "1994-08-20"},
            {"id": "girl_tob", "label": "Girl's time of birth", "type": "text", "default": "06:00"},
        ],
        "related": ["love-compatibility", "kundli", "nakshatra", "vimshottari-dasha"],
        "content": _s(
            ["The eight koots (Varna, Vashya, Tara, Yoni, Graha Maitri, Gana, Bhakoot, Nadi) are scored from both charts and summed to 36."],
            "Total gunas = Varna + Vashya + Tara + Yoni + Maitri + Gana + Bhakoot + Nadi",
            ["Enter both dates of birth.", "Read the koot table for the breakdown.", "Treat scores near 18–24 as average."],
            [{"q": "How many gunas are good?", "a": "Traditionally 18+ is considered acceptable, 24+ good and 32+ excellent, but matching is wider than the score."},
             {"q": "Does a low score mean no marriage?", "a": "No. Guna Milan is one traditional input; compatibility depends on much more."}]),
    },
    {
        "slug": "nakshatra", "engine": "nakshatra", "category": "astrology",
        "title": "Nakshatra Calculator (Birth Star)",
        "h1": "Nakshatra Calculator",
        "description": "Find your birth star, pada, ruling planet, gana and naming syllables from your birth details.",
        "keywords": "nakshatra calculator, birth star, janma nakshatra, pada, namakshar",
        "inputs": _dob_inputs(),
        "related": ["kundli", "baby-names", "vimshottari-dasha", "nakshatra"],
        "content": _s(
            ["The nakshatra is the 27-fold division of the zodiac that the Moon occupied at birth. Each nakshatra has four padas."],
            "Nakshatra index = floor(Moon longitude ÷ 13°20′)",
            ["Enter your birth date and time.", "Read the pada and naming syllables.", "Note the ruling planet for dasha."],
            [{"q": "Why do the naming syllables matter?", "a": "Traditionally a baby's name begins with the syllable of the birth nakshatra pada."},
             {"q": "Can two people share a nakshatra?", "a": "Yes. The pada and rashi also differ, which personalises the reading."}]),
    },
    {
        "slug": "vimshottari-dasha", "engine": "vimshottari-dasha", "category": "astrology",
        "title": "Vimshottari Dasha Calculator",
        "h1": "Vimshottari Dasha Calculator",
        "description": "See the 120-year Vimshottari mahadasha timeline computed from your Moon nakshatra.",
        "keywords": "vimshottari dasha, mahadasha, planetary periods, dasha timeline",
        "inputs": _dob_inputs(),
        "related": ["kundli-report", "nakshatra", "gochar-alerts", "kundli"],
        "content": _s(
            ["Vimshottari divides 120 years among nine planets. The sequence starts from the lord of the birth nakshatra and the first period is proportionally shortened by the part already elapsed."],
            "Balance = (1 − fraction of nakshatra traversed) × lord's years",
            ["Enter your birth details.", "See the mahadasha table with start and end dates.", "The bar chart shows period lengths."],
            [{"q": "What is a mahadasha?", "a": "A major planetary period that colours the years it covers."},
             {"q": "Why does the first period look uneven?", "a": "Because only the remaining part of that lord's period after birth is counted."}]),
    },
    {
        "slug": "dosha-checker", "engine": "dosha-checker", "category": "astrology",
        "title": "Manglik & Kaal Sarp Dosha Checker",
        "h1": "Dosha Checker",
        "description": "Check Manglik (Mangal) dosha and Kaal Sarp yoga with simple traditional house rules.",
        "keywords": "manglik dosha, mangal dosha, kaal sarp dosha, kundli dosha",
        "inputs": _dob_inputs(),
        "related": ["kundli-matching", "kundli-report", "sade-sati", "nakshatra"],
        "content": _s(
            ["Manglik dosha is checked when Mars sits in the 1st, 4th, 7th, 8th or 12th house from the Lagna or Moon. Kaal Sarp is noted when the planets fall on one side of the Rahu–Ketu axis."],
            "Manglik if Mars ∈ {1, 4, 7, 8, 12} from Lagna or Moon",
            ["Enter birth details.", "Read the dosha status table.", "Review the basis column for the rule used."],
            [{"q": "Is Manglik dosha permanent?", "a": "Traditionally it can be reduced by cancellation (bhanga) rules; this checker only applies the basic rule."},
             {"q": "What is Kaal Sarp yoga?", "a": "A configuration where all planets lie between Rahu and Ketu."}]),
    },
    {
        "slug": "sade-sati", "engine": "sade-sati", "category": "astrology",
        "title": "Sade Sati Calculator",
        "h1": "Sade Sati Calculator",
        "description": "Check whether Saturn's transit is currently over the 12th, 1st or 2nd sign from your Moon.",
        "keywords": "sade sati, saturn transit, shani sade sati, moon sign",
        "inputs": _dob_inputs(),
        "related": ["gochar-alerts", "kundli", "dosha-checker", "aaj-ka-panchang-rashifal"],
        "content": _s(
            ["Sade Sati runs while Saturn transits the 12th, 1st and 2nd signs from the natal Moon, roughly 7.5 years in total."],
            "Active when Saturn sign − Moon sign ∈ {11, 0, 1} (mod 12)",
            ["Enter your birth details.", "The phase card shows which part is active.", "Use the table to see all three phases."],
            [{"q": "Does Sade Sati mean bad luck?", "a": "It is traditionally seen as a testing period; experiences vary and it is not inherently negative."},
             {"q": "How long does each phase last?", "a": "About 2.5 years, so the full cycle is roughly 7.5 years."}]),
    },
    {
        "slug": "panchang", "engine": "panchang", "category": "astrology",
        "title": "Panchang Calculator (Tithi, Nakshatra, Yoga, Karana)",
        "h1": "Daily Panchang Calculator",
        "description": "Get tithi, nakshatra, yoga, karana, sunrise, sunset and Rahu Kaal for any date.",
        "keywords": "panchang, tithi, nakshatra, yoga, karana, rahu kaal, sunrise",
        "inputs": [
            {"id": "date", "label": "Date", "type": "date", "default": ""},
            {"id": "latitude", "label": "Latitude", "type": "number", "default": 23.0, "min": -90, "max": 90, "step": 0.5},
        ],
        "related": ["aaj-ka-panchang-rashifal", "muhurat-finder", "panchak-dates", "festival-calendar"],
        "content": _s(
            ["Panchang is the traditional Hindu almanac. Tithi is the Moon–Sun angular difference divided into 12° segments; yoga and karana are further divisions."],
            "Tithi index = floor(((Moon − Sun) mod 360) ÷ 12)",
            ["Pick a date.", "Adjust latitude for sunrise/sunset.", "Use Rahu Kaal to avoid starting important work."],
            [{"q": "What is Rahu Kaal?", "a": "An inauspicious daily window, one-eighth of the day, traditionally avoided for new beginnings."},
             {"q": "Why does sunrise differ from my city?", "a": "A simplified solar formula is used; for exact values use your local panchang."}]),
    },
    {
        "slug": "navamsa-gemstone", "engine": "navamsa-gemstone", "category": "astrology",
        "title": "Navamsa & Gemstone Recommendation",
        "h1": "Navamsa & Gemstone Calculator",
        "description": "Find the navamsa sign and a traditionally recommended gemstone for your Lagna lord.",
        "keywords": "navamsa, gemstone, ratna, lagna lord, birth stone astrology",
        "inputs": _dob_inputs(),
        "related": ["kundli", "kundli-report", "nakshatra", "lal-kitab"],
        "content": _s(
            ["The navamsa (D9) divides each 30° sign into nine 3°20′ parts. The Lagna lord traditionally suggests a suitable gemstone."],
            "Navamsa part = floor((Moon longitude mod 30) ÷ 3°20′)",
            ["Enter birth details.", "Read your Lagna lord and gemstone.", "Check the metal, day and finger in the table."],
            [{"q": "Should I wear the suggested gem?", "a": "Only after consulting a qualified astrologer; incorrect gemstones are traditionally considered harmful."},
             {"q": "What is navamsa used for?", "a": "It is a divisional chart studied for marriage, dharma and inner strength."}]),
    },
    {
        "slug": "numerology", "engine": "numerology", "category": "astrology",
        "title": "Numerology Calculator (Mulank & Bhagyank)",
        "h1": "Numerology Calculator",
        "description": "Calculate your mulank (root), bhagyank (destiny) and namank (name number) with meanings.",
        "keywords": "numerology, mulank, bhagyank, destiny number, name number",
        "inputs": [
            {"id": "dob", "label": "Date of birth", "type": "date", "default": "1990-01-01"},
            {"id": "name", "label": "Full name (optional)", "type": "text", "default": ""},
        ],
        "related": ["horoscope", "tarot", "love-compatibility", "baby-names"],
        "content": _s(
            ["Mulank is the digital root of the birth day. Bhagyank is the digital root of the full date. Namank converts name letters to numbers."],
            "Digital root = repeatedly sum digits until a single digit remains",
            ["Enter your date of birth.", "Optionally add your name for the namank.", "Read the traits table for each number."],
            [{"q": "Which number is most important?", "a": "Traditions vary; many give weight to both mulank and bhagyank."},
             {"q": "Is numerology scientific?", "a": "No. It is a traditional belief system and is presented for entertainment."}]),
    },
    {
        "slug": "love-compatibility", "engine": "love-compatibility", "category": "astrology",
        "title": "Love Compatibility Calculator",
        "h1": "Love Compatibility Calculator",
        "description": "Blend Ashtakoot gunas with Western-style element compatibility for an overall love score.",
        "keywords": "love compatibility, guna milan, zodiac compatibility, element match",
        "inputs": [
            {"id": "boy_dob", "label": "First person's date of birth", "type": "date", "default": "1992-05-15"},
            {"id": "boy_tob", "label": "First person's time of birth", "type": "text", "default": "06:00"},
            {"id": "girl_dob", "label": "Second person's date of birth", "type": "date", "default": "1994-08-20"},
            {"id": "girl_tob", "label": "Second person's time of birth", "type": "text", "default": "06:00"},
        ],
        "related": ["kundli-matching", "numerology", "horoscope", "nakshatra"],
        "content": _s(
            ["The score combines the 36-point Ashtakoot Guna Milan with an element (fire, earth, air, water) comparison of the two Moon signs."],
            "Overall = (gunas ÷ 36 × 70) + element score (max 30)",
            ["Enter both birth dates.", "See the koot chart and element note.", "Treat the percentage as a conversation starter."],
            [{"q": "What if we score low?", "a": "A low score is not a verdict; relationships depend on communication far more than charts."},
             {"q": "Why two systems?", "a": "Vedic gunas and Western elements are blended for a broader, friendlier view."}]),
    },
    {
        "slug": "horoscope", "engine": "horoscope", "category": "astrology",
        "title": "Daily, Weekly & Monthly Horoscope",
        "h1": "Horoscope Calculator",
        "description": "Read a daily, weekly or monthly outlook for your Moon sign across love, career, money and health.",
        "keywords": "horoscope, rashifal, daily horoscope, weekly horoscope, zodiac",
        "inputs": [
            {"id": "rashi", "label": "Rashi (Moon sign)", "type": "select", "default": "Aries", "options": RASHIS},
            {"id": "period", "label": "Period", "type": "radio", "default": "daily", "options": ["daily", "weekly", "monthly"]},
        ],
        "related": ["aaj-ka-panchang-rashifal", "numerology", "tarot", "gochar-alerts"],
        "content": _s(
            ["Forecasts are generated deterministically from the date and sign so the same day always gives the same reading — a stand-in for traditional rashifal."],
            "Seed = calendar date bucket + sign index",
            ["Choose your Moon sign.", "Pick daily, weekly or monthly.", "Read love, career, money and health notes."],
            [{"q": "Can one horoscope fit everyone born in a month?", "a": "No. A real reading needs the full birth chart and dasha."},
             {"q": "Is this random?", "a": "It is deterministic, not random, but still for entertainment only."}]),
    },
    {
        "slug": "baby-names", "engine": "baby-names", "category": "astrology",
        "title": "Baby Names by Nakshatra (Namakshar)",
        "h1": "Baby Names by Nakshatra",
        "description": "Find the traditional naming syllable for your baby's birth nakshatra pada, with example names.",
        "keywords": "baby names, nakshatra names, namakshar, vedic baby names",
        "inputs": [
            {"id": "dob", "label": "Baby's date of birth", "type": "date", "default": "2024-01-01"},
            {"id": "tob", "label": "Baby's time of birth", "type": "text", "default": "06:00"},
            {"id": "gender", "label": "Gender", "type": "radio", "default": "any", "options": ["any", "boy", "girl"]},
        ],
        "related": ["nakshatra", "numerology", "kundli", "horoscope"],
        "content": _s(
            ["Traditionally a baby is named with the syllable assigned to the pada of the birth nakshatra (Janma Nakshatra)."],
            "Pada = floor((position in nakshatra) ÷ (nakshatra span ÷ 4)) + 1",
            ["Enter the baby's birth details.", "Read the recommended syllable.", "Browse the example names."],
            [{"q": "Must the name start with the syllable?", "a": "It is a strong tradition, especially in South India, but many families choose freely."},
             {"q": "Are the examples exhaustive?", "a": "No, they are illustrations. A good baby-name book has many more."}]),
    },
    {
        "slug": "tarot", "engine": "tarot", "category": "astrology",
        "title": "Tarot Card Draw",
        "h1": "Tarot Card Draw",
        "description": "Draw a deterministic tarot spread for the day from the full 78-card deck.",
        "keywords": "tarot, tarot cards, daily tarot, three card spread",
        "inputs": [
            {"id": "date", "label": "Date", "type": "date", "default": ""},
            {"id": "question", "label": "Your question (optional)", "type": "text", "default": ""},
            {"id": "spread", "label": "Spread", "type": "radio", "default": "three", "options": ["one", "three", "celtic"]},
        ],
        "related": ["horoscope", "numerology", "love-compatibility", "aaj-ka-panchang-rashifal"],
        "content": _s(
            ["Cards are drawn from a shuffled 78-card deck seeded by the selected date, so the same date always gives the same draw."],
            "Seeded linear congruential generator over the 78-card deck",
            ["Pick a date.", "Choose a spread size.", "Read each card's orientation."],
            [{"q": "Is the draw random?", "a": "It is deterministic from the date — not truly random, and for reflection only."},
             {"q": "What does reversed mean?", "a": "Traditional readers treat reversed cards as blocked or internalised energy."}]),
    },
    {
        "slug": "festival-calendar", "engine": "festival-calendar", "category": "astrology",
        "title": "Hindu Festival Calendar",
        "h1": "Hindu Festival Calendar",
        "description": "A yearly list of major Hindu festivals with dates and significance.",
        "keywords": "hindu festival calendar, vrat, tyohar, festival dates",
        "inputs": [{"id": "year", "label": "Year", "type": "number", "default": 2026, "min": 2000, "max": 2100, "step": 1}],
        "related": ["panchang", "aaj-ka-panchang-rashifal", "muhurat-finder", "panchak-dates"],
        "content": _s(
            ["Major festivals are listed with approximate dates. Lunar festivals shift each year and can vary by region."],
            "Fixed calendar approximation for planning",
            ["Choose a year.", "Browse the festival table.", "Confirm exact dates with a local panchang."],
            [{"q": "Why can dates differ by a day?", "a": "Lunar festivals depend on tithi and local sunrise, which vary by region."},
             {"q": "Does the list cover all festivals?", "a": "It covers the most widely observed ones; many regional festivals exist."}]),
    },
    {
        "slug": "panchak-dates", "engine": "panchak-dates", "category": "astrology",
        "title": "Panchak Dates Calculator",
        "h1": "Panchak Dates Calculator",
        "description": "List the Panchak windows for a year — when the Moon transits Aquarius and Pisces.",
        "keywords": "panchak, panchak dates, dhanishtha, revati, inauspicious period",
        "inputs": [{"id": "year", "label": "Year", "type": "number", "default": 2026, "min": 2000, "max": 2100, "step": 1}],
        "related": ["panchang", "festival-calendar", "muhurat-finder", "aaj-ka-panchang-rashifal"],
        "content": _s(
            ["Panchak is the roughly four-day period when the Moon travels from the third pada of Dhanishtha to the end of Revati (Aquarius and Pisces)."],
            "Moon longitude between 293°20′ and 360°",
            ["Choose a year.", "See each Panchak window.", "Avoid southern-region rituals during Panchak if you follow them."],
            [{"q": "Is Panchak always bad?", "a": "It is considered unsuitable for some activities but fine for others, depending on tradition."},
             {"q": "How long is Panchak?", "a": "About 4 days, once every lunar month."}]),
    },
    {
        "slug": "muhurat-finder", "engine": "muhurat-finder", "category": "astrology",
        "title": "Shubh Muhurat Finder",
        "h1": "Muhurat Finder",
        "description": "Find favourable days and the Abhijit window for marriage, griha pravesh, travel and more.",
        "keywords": "muhurat, shubh muhurat, abhijit muhurat, auspicious time",
        "inputs": [
            {"id": "start_date", "label": "Start date", "type": "date", "default": ""},
            {"id": "purpose", "label": "Purpose", "type": "select", "default": "Marriage", "options": PANCHANG_PURPOSES},
        ],
        "related": ["panchang", "festival-calendar", "aaj-ka-panchang-rashifal", "panchak-dates"],
        "content": _s(
            ["Good days are scored from tithi, nakshatra and weekday. The Abhijit muhurat (midday) is offered as a universally auspicious window."],
            "Score = good tithi + good nakshatra + good weekday",
            ["Pick a start date and purpose.", "Review the favourable days.", "Use the Abhijit window for the event."],
            [{"q": "What is Abhijit muhurat?", "a": "A roughly 48-minute window around local noon considered auspicious for most activities."},
             {"q": "Can I rely on this alone?", "a": "For important events consult a panchang or astrologer for a full muhurat."}]),
    },
    {
        "slug": "aaj-ka-panchang-rashifal", "engine": "aaj-ka-panchang-rashifal", "category": "astrology",
        "title": "Aaj ka Panchang aur Rashifal",
        "h1": "Aaj ka Panchang & Rashifal",
        "description": "Today's panchang plus a rashifal for all twelve signs in one page.",
        "keywords": "aaj ka panchang, rashifal, today panchang, daily horoscope",
        "inputs": [
            {"id": "date", "label": "Date", "type": "date", "default": ""},
            {"id": "latitude", "label": "Latitude", "type": "number", "default": 23.0, "min": -90, "max": 90, "step": 0.5},
        ],
        "related": ["panchang", "horoscope", "festival-calendar", "muhurat-finder"],
        "content": _s(
            ["This page combines the daily panchang with a short rashifal for every Moon sign."],
            "Tithi, nakshatra, yoga, karana and Rahu Kaal for the day",
            ["Pick a date.", "Read the panchang cards.", "Scroll the rashifal table for your sign."],
            [{"q": "Is the rashifal personalised?", "a": "No, it is sign-based and generated deterministically for entertainment."},
             {"q": "What is Rahu Kaal?", "a": "An inauspicious window each day, traditionally avoided for new work."}]),
    },
    {
        "slug": "gochar-alerts", "engine": "gochar-alerts", "category": "astrology",
        "title": "Gochar (Transit) Alerts",
        "h1": "Gochar Transit Alerts",
        "description": "See current planetary transits relative to your Moon sign, with alerts for Saturn, Jupiter, Rahu and Ketu.",
        "keywords": "gochar, transit, planet transit, saturn transit, jupiter transit",
        "inputs": _dob_inputs(),
        "related": ["sade-sati", "vimshottari-dasha", "horoscope", "kundli-report"],
        "content": _s(
            ["Gochar tracks where the planets are transiting today compared with your natal Moon sign, expressed as houses."],
            "House = (transit sign − Moon sign) mod 12 + 1",
            ["Enter your birth details.", "See each planet's transit house.", "Read alerts for slow planets in sensitive houses."],
            [{"q": "Why only some planets alert?", "a": "Saturn, Jupiter and the nodes move slowly and their transits last months, so they matter most."},
             {"q": "How accurate is it?", "a": "Positions are mean-longitude estimates for the current date."}]),
    },
    {
        "slug": "varshphal", "engine": "varshphal", "category": "astrology",
        "title": "Varshphal (Annual Chart)",
        "h1": "Varshphal Calculator",
        "description": "Estimate your solar-return date, Muntha sign and year lord for the annual chart.",
        "keywords": "varshphal, annual horoscope, solar return, muntha, year lord",
        "inputs": _dob_inputs(),
        "related": ["kundli-report", "gochar-alerts", "vimshottari-dasha", "kundli"],
        "content": _s(
            ["Varshphal is the annual chart cast for the moment the Sun returns to its natal longitude. Muntha progresses one sign per year from the natal Lagna."],
            "Muntha sign = (natal Lagna + completed years) mod 12",
            ["Enter birth details.", "Review the solar-return date.", "Note the Muntha sign and year lord."],
            [{"q": "What is Muntha?", "a": "A sensitive point in the annual chart indicating the year's focus."},
             {"q": "Why is the return date approximate?", "a": "A mean solar motion is used instead of a precise ephemeris."}]),
    },
    {
        "slug": "lal-kitab", "engine": "lal-kitab", "category": "astrology",
        "title": "Lal Kitab Remedies",
        "h1": "Lal Kitab Remedies",
        "description": "Traditional Lal Kitab remedies based on the house placement of each planet from your Lagna.",
        "keywords": "lal kitab, remedies, upay, vedic astrology remedies",
        "inputs": _dob_inputs(),
        "related": ["navamsa-gemstone", "kundli-report", "dosha-checker", "kundli"],
        "content": _s(
            ["Lal Kitab is a traditional system that prescribes simple remedies based on where each planet sits from the ascendant."],
            "Planet house = (planet sign − Lagna sign) mod 12 + 1",
            ["Enter birth details.", "Read each planet's house and remedy.", "Adopt remedies that feel reasonable to you."],
            [{"q": "Are these remedies proven?", "a": "No. They are cultural practices; this page is for education and entertainment."},
             {"q": "Should I replace medical treatment?", "a": "Never. Remedies are not a substitute for professional care."}]),
    },
]
