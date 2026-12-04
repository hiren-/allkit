"""Health, fitness & medical-estimate calculators.

Every engine returns a JSON-serialisable view model built with the shared helpers in
``app.engine.format`` so the browser runtime stays completely generic. Values that are
not money use the ``num`` / ``int`` / ``text`` kinds instead of ``currency``.
"""
import math
from datetime import date, datetime, timedelta

from ..engine import format as f

KG_PER_LB = 0.45359237
CM_PER_IN = 2.54


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def _num(inp, key, default=0.0):
    return f.numval(inp.get(key), default)


def _is_imperial(inp):
    return inp.get("units") == "imperial"


def _weight_kg(inp, key="weight", default=70.0):
    w = f.numval(inp.get(key), default)
    if _is_imperial(inp):
        w *= KG_PER_LB
    return w


def _height_cm(inp, key="height", default=170.0):
    h = f.numval(inp.get(key), default)
    if _is_imperial(inp):
        h *= CM_PER_IN
    return h


def _len_cm(inp, key, default=0.0):
    v = f.numval(inp.get(key), default)
    if _is_imperial(inp):
        v *= CM_PER_IN
    return v


def _parse_date(value, default=None):
    if isinstance(value, date):
        return value
    if not value:
        return default
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return default


def _fmt(d):
    if d is None:
        return "—"
    return d.strftime("%d %b %Y")


def _n1(v):
    return f.num(v, 1)


def _n2(v):
    return f.num(v, 2)


def _norm_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def _interp(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return ys[-1]


def _bmi(kg, cm):
    m = cm / 100.0
    if m <= 0:
        return 0.0
    return kg / (m * m)


def _bmi_cat(bmi):
    if bmi < 16:
        return "Severe thinness", "danger"
    if bmi < 17:
        return "Moderate thinness", "danger"
    if bmi < 18.5:
        return "Mild thinness", "warn"
    if bmi < 25:
        return "Normal weight", "good"
    if bmi < 30:
        return "Overweight", "warn"
    if bmi < 35:
        return "Obese class I", "danger"
    if bmi < 40:
        return "Obese class II", "danger"
    return "Obese class III", "danger"


def _mifflin(kg, cm, age, sex):
    base = 10.0 * kg + 6.25 * cm - 5.0 * age
    return base + (5.0 if sex == "male" else -161.0)


ACTIVITY = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


def _units_input():
    return {"id": "units", "label": "Units", "type": "radio", "default": "metric",
            "options": ["metric", "imperial"]}


def _gender_input():
    return {"id": "gender", "label": "Gender", "type": "radio", "default": "male",
            "options": ["male", "female"]}


def _weight_input(default=70.0, sid="weight"):
    return {"id": sid, "label": "Weight", "type": "number", "default": default, "unit": "kg",
            "min": 20, "max": 300, "step": 0.5, "slider": True,
            "help": "kg in metric, lb in imperial"}


def _height_input(default=170.0, sid="height"):
    return {"id": sid, "label": "Height", "type": "number", "default": default, "unit": "cm",
            "min": 100, "max": 250, "step": 1, "slider": True,
            "help": "cm in metric, inches in imperial"}


def _age_input(default=30):
    return {"id": "age", "label": "Age", "type": "number", "default": default, "unit": "years",
            "min": 2, "max": 120, "step": 1, "slider": True}


def _activity_input(default="moderate"):
    return {"id": "activity", "label": "Activity level", "type": "select", "default": default,
            "options": [
                {"value": "sedentary", "label": "Sedentary (little exercise)"},
                {"value": "light", "label": "Light (1-3 days/week)"},
                {"value": "moderate", "label": "Moderate (3-5 days/week)"},
                {"value": "active", "label": "Active (6-7 days/week)"},
                {"value": "very_active", "label": "Very active (athlete)"},
            ]}


def _content(how, formula, how_to, faq):
    return {"how_it_works": how, "formula": formula, "how_to": how_to, "faq": faq}


# --------------------------------------------------------------------------- #
# 1. BMI
# --------------------------------------------------------------------------- #
def bmi(inputs, schema):
    kg = _weight_kg(inputs)
    cm = _height_cm(inputs)
    bmi_v = _bmi(kg, cm)
    cat, tone = _bmi_cat(bmi_v)
    low = 18.5 * (cm / 100.0) ** 2
    high = 24.9 * (cm / 100.0) ** 2
    prime = bmi_v / 25.0 if bmi_v else 0
    rows = [
        ["Underweight", "< 18.5", "Low"],
        ["Normal", "18.5 - 24.9", "Healthy"],
        ["Overweight", "25 - 29.9", "Increased"],
        ["Obese class I", "30 - 34.9", "High"],
        ["Obese class II", "35 - 39.9", "Very high"],
        ["Obese class III", "40 +", "Extremely high"],
    ]
    return {
        "summary": f.summary("Your BMI", bmi_v, "{}: {}".format(cat, "healthy range 18.5-24.9"), "INR", "num"),
        "cards": [
            f.card("Category", cat, "WHO classification", "INR", "text", tone),
            f.card("Healthy weight for your height", "{}-{} kg".format(_n1(low), _n1(high)), "", "INR", "text"),
            f.card("BMI prime", prime, "BMI / 25 upper limit", "INR", "num"),
        ],
        "tables": {"bands": f.table(["Category", "BMI range", "Risk"], rows, "WHO BMI bands")},
    }


# --------------------------------------------------------------------------- #
# 2. Body fat (US Navy)
# --------------------------------------------------------------------------- #
def body_fat(inputs, schema):
    sex = inputs.get("gender", "male")
    kg = _weight_kg(inputs)
    cm = _height_cm(inputs)
    neck = _len_cm(inputs, "neck", 37.0)
    waist = _len_cm(inputs, "waist", 85.0)
    hip = _len_cm(inputs, "hip", 95.0)
    if sex == "male":
        d = waist - neck
        if d > 0 and cm > 0:
            bf = 495.0 / (1.0324 - 0.19077 * math.log10(d) + 0.15456 * math.log10(cm)) - 450.0
        else:
            bf = 0.0
    else:
        d = waist + hip - neck
        if d > 0 and cm > 0:
            bf = 495.0 / (1.29579 - 0.35004 * math.log10(d) + 0.22100 * math.log10(cm)) - 450.0
        else:
            bf = 0.0
    bf = f.clamp(bf, 2.0, 70.0)
    fat_mass = kg * bf / 100.0
    lean = kg - fat_mass
    if sex == "male":
        cats = [("Essential", 2, 5), ("Athletes", 6, 13), ("Fitness", 14, 17), ("Average", 18, 24), ("Obese", 25, 100)]
    else:
        cats = [("Essential", 10, 13), ("Athletes", 14, 20), ("Fitness", 21, 24), ("Average", 25, 31), ("Obese", 32, 100)]
    label = "Average"
    for name, lo, hi in cats:
        if lo <= bf <= hi:
            label = name
    rows = [[name, "{} - {}%".format(lo, hi)] for name, lo, hi in cats]
    return {
        "summary": f.summary("Estimated body fat", bf, "US Navy method - {}".format(label), "INR", "num"),
        "cards": [
            f.card("Body fat category", label, sex.capitalize(), "INR", "text"),
            f.card("Fat mass", fat_mass, "kg", "INR", "num"),
            f.card("Lean body mass", lean, "kg", "INR", "num"),
        ],
        "stats": [
            f.stat("Weight", _n1(kg) + " kg"),
            f.stat("Fat-free mass index", _n1(lean / ((cm / 100.0) ** 2)) if cm else "—", "kg/m2"),
        ],
        "tables": {"ranges": f.table(["Category", "Body fat range"], rows, "ACE body fat ranges")},
    }


# --------------------------------------------------------------------------- #
# 3. TDEE
# --------------------------------------------------------------------------- #
def tdee(inputs, schema):
    kg = _weight_kg(inputs)
    cm = _height_cm(inputs)
    age = _num(inputs, "age", 30)
    sex = inputs.get("gender", "male")
    bmr = _mifflin(kg, cm, age, sex)
    factor = ACTIVITY.get(inputs.get("activity", "moderate"), 1.55)
    total = bmr * factor
    rows = [
        ["Extreme weight loss", "-1.0 kg/week", total - 1100],
        ["Weight loss", "-0.5 kg/week", total - 550],
        ["Mild weight loss", "-0.25 kg/week", total - 275],
        ["Maintain weight", "0", total],
        ["Mild weight gain", "+0.25 kg/week", total + 275],
        ["Weight gain", "+0.5 kg/week", total + 550],
    ]
    return {
        "summary": f.summary("Maintenance calories (TDEE)", total, "{} at {} activity".format("BMR {}".format(f.int_(bmr)), inputs.get("activity", "moderate")), "INR", "int"),
        "cards": [
            f.card("BMR (Mifflin-St Jeor)", bmr, "calories/day at rest", "INR", "int"),
            f.card("Activity multiplier", factor, inputs.get("activity", "moderate"), "INR", "num"),
            f.card("Weight loss", total - 550, "about 0.5 kg/week", "INR", "int"),
            f.card("Weight gain", total + 550, "about 0.5 kg/week", "INR", "int"),
        ],
        "tables": {"goals": f.table(["Goal", "Rate", "Calories/day"], rows, "Calorie targets")},
    }


# --------------------------------------------------------------------------- #
# 4. Pregnancy due date (Naegele's rule)
# --------------------------------------------------------------------------- #
def pregnancy_due_date(inputs, schema):
    lmp = _parse_date(inputs.get("lmp"), date.today() - timedelta(days=60))
    cycle = _num(inputs, "cycle", 28)
    adjust = int(round(cycle - 28))
    due = lmp + timedelta(days=280 + adjust)
    conception = lmp + timedelta(days=14 + adjust)
    today = date.today()
    gest_days = max((today - lmp).days, 0)
    weeks, days = divmod(gest_days, 7)
    if weeks < 13:
        trimester = "First trimester"
    elif weeks < 28:
        trimester = "Second trimester"
    else:
        trimester = "Third trimester"
    days_left = max((due - today).days, 0)
    t1 = lmp + timedelta(days=int(13.5 * 7))
    t2 = lmp + timedelta(days=int(27.5 * 7))
    rows = [
        ["End of first trimester", _fmt(lmp + timedelta(days=13 * 7 + 6))],
        ["End of second trimester", _fmt(lmp + timedelta(days=27 * 7 + 6))],
        ["Full term (39 weeks)", _fmt(due - timedelta(days=7))],
        ["Estimated due date (40 weeks)", _fmt(due)],
        ["Estimated conception", _fmt(conception)],
    ]
    return {
        "summary": f.summary("Estimated due date", _fmt(due), "Naegele's rule from LMP {}".format(_fmt(lmp)), "INR", "text"),
        "cards": [
            f.card("Gestational age", "{}w {}d".format(weeks, days), trimester, "INR", "text"),
            f.card("Days to go", days_left, "until due date", "INR", "int"),
            f.card("Conception date", _fmt(conception), "approx.", "INR", "text"),
        ],
        "stats": [
            f.stat("Cycle length", f.int_(cycle) + " days"),
            f.stat("Trimester", trimester),
        ],
        "tables": {"dates": f.table(["Milestone", "Date"], rows, "Key pregnancy dates")},
    }


# --------------------------------------------------------------------------- #
# 5. Ideal weight
# --------------------------------------------------------------------------- #
def ideal_weight(inputs, schema):
    sex = inputs.get("gender", "male")
    cm = _height_cm(inputs)
    inches = cm / CM_PER_IN
    over = max(inches - 60.0, 0.0)
    if sex == "male":
        devine = 50.0 + 2.3 * over
        robinson = 52.0 + 1.9 * over
        miller = 56.2 + 1.41 * over
        hamwi = 48.0 + 2.7 * over
    else:
        devine = 45.5 + 2.3 * over
        robinson = 49.0 + 1.7 * over
        miller = 53.1 + 1.36 * over
        hamwi = 45.5 + 2.2 * over
    vals = [devine, robinson, miller, hamwi]
    lo, hi = min(vals), max(vals)
    rows = [
        ["Devine (1974)", _n1(devine) + " kg"],
        ["Robinson (1983)", _n1(robinson) + " kg"],
        ["Miller (1983)", _n1(miller) + " kg"],
        ["Hamwi (1964)", _n1(hamwi) + " kg"],
    ]
    bmi_low = 18.5 * (cm / 100.0) ** 2
    bmi_high = 24.9 * (cm / 100.0) ** 2
    return {
        "summary": f.summary("Ideal body weight", "{}-{} kg".format(_n1(lo), _n1(hi)),
                             "average {:.1f} kg across four formulas".format(sum(vals) / 4.0), "INR", "text"),
        "cards": [
            f.card("Devine", devine, "most widely used", "INR", "num"),
            f.card("Robinson", robinson, "", "INR", "num"),
            f.card("Healthy BMI range", "{}-{} kg".format(_n1(bmi_low), _n1(bmi_high)), "BMI 18.5-24.9", "INR", "text"),
        ],
        "tables": {"formulas": f.table(["Formula", "Ideal weight"], rows, "Ideal weight formulas")},
    }


# --------------------------------------------------------------------------- #
# 6. Weight loss
# --------------------------------------------------------------------------- #
def weight_loss(inputs, schema):
    kg = _weight_kg(inputs)
    goal = _weight_kg(inputs, "goal_weight", 65.0)
    deficit = _num(inputs, "deficit", 500)
    to_lose = max(kg - goal, 0.0)
    if deficit <= 0:
        days = None
    else:
        days = to_lose * 7700.0 / deficit
    per_week = deficit * 7.0 / 7700.0
    weeks = days / 7.0 if days is not None else None
    rows = []
    if weeks:
        for w in range(0, int(weeks) + 2):
            remain = max(to_lose - per_week * w, 0.0)
            rows.append(["Week {}".format(w), _n1(kg - (to_lose - remain)), _n1(remain)])
    return {
        "summary": f.summary("Time to reach goal", "{} weeks".format(_n1(weeks)) if weeks is not None else "—",
                             "losing {:.2f} kg/week at a {} kcal deficit".format(per_week, f.int_(deficit)), "INR", "text"),
        "cards": [
            f.card("Weight to lose", to_lose, "kg", "INR", "num"),
            f.card("Weekly loss", per_week, "kg/week", "INR", "num"),
            f.card("Estimated time", ("%.0f days" % days) if days is not None else "—", "at this deficit", "INR", "text"),
        ],
        "stats": [
            f.stat("Daily deficit", f.int_(deficit) + " kcal"),
            f.stat("Energy equivalent", "7700 kcal per kg of fat"),
        ],
        "tables": {"weekly": f.table(["Week", "Weight (kg)", "Remaining (kg)"], rows[:60], "Weekly projection")},
    }


# --------------------------------------------------------------------------- #
# 7. Water intake
# --------------------------------------------------------------------------- #
def water_intake(inputs, schema):
    kg = _weight_kg(inputs)
    exercise = _num(inputs, "exercise", 30)
    climate = inputs.get("climate", "temperate")
    base = kg * 0.033
    ex = exercise / 30.0 * 0.35
    extra = {"hot": 0.5, "temperate": 0.0, "cold": -0.2}.get(climate, 0.0)
    total = max(base + ex + extra, 0.5)
    glasses = total / 0.25
    return {
        "summary": f.summary("Recommended water intake", total, "liters per day ({} glasses of 250 ml)".format(int(round(glasses))), "INR", "num"),
        "cards": [
            f.card("Base need", base, "liters, from body weight", "INR", "num"),
            f.card("Exercise top-up", ex, "liters for {} min".format(f.int_(exercise)), "INR", "num"),
            f.card("Glasses (250 ml)", glasses, "per day", "INR", "num"),
            f.card("Climate", climate.capitalize(), "adjustment {:.1f} L".format(extra), "INR", "text"),
        ],
    }


# --------------------------------------------------------------------------- #
# 8. Protein intake
# --------------------------------------------------------------------------- #
def protein_intake(inputs, schema):
    kg = _weight_kg(inputs)
    goal = inputs.get("goal", "active")
    ranges = {
        "sedentary": (0.8, 1.0, "Essential minimum"),
        "active": (1.2, 1.6, "Regular exercise"),
        "muscle": (1.6, 2.2, "Muscle building"),
        "weight_loss": (1.6, 2.4, "Preserve muscle on a deficit"),
    }
    lo_g, hi_g, label = ranges.get(goal, ranges["active"])
    lo = kg * lo_g
    hi = kg * hi_g
    rows = [
        ["Sedentary adult", "0.8 - 1.0", "RDA"],
        ["Recreational exercise", "1.2 - 1.6", "Active"],
        ["Muscle building", "1.6 - 2.2", "Hypertrophy"],
        ["Weight loss", "1.6 - 2.4", "Muscle retention"],
    ]
    return {
        "summary": f.summary("Daily protein", "{}-{} g".format(f.int_(lo), f.int_(hi)),
                             "{} g per kg - {}".format("{:.1f}-{:.1f}".format(lo_g, hi_g), label), "INR", "text"),
        "cards": [
            f.card("Minimum", lo, "grams/day", "INR", "int"),
            f.card("Optimal", hi, "grams/day", "INR", "int"),
            f.card("Per meal (4 meals)", "{}-{} g".format(f.int_(lo / 4), f.int_(hi / 4)), "", "INR", "text"),
        ],
        "tables": {"guide": f.table(["Goal", "g per kg", "Note"], rows, "Protein reference")},
    }


# --------------------------------------------------------------------------- #
# 9. Waist-to-hip ratio
# --------------------------------------------------------------------------- #
def waist_hip(inputs, schema):
    sex = inputs.get("gender", "male")
    waist = _len_cm(inputs, "waist", 85.0)
    hip = _len_cm(inputs, "hip", 95.0)
    ratio = waist / hip if hip else 0.0
    if sex == "male":
        if ratio < 0.90:
            risk = "Low"
        elif ratio < 1.0:
            risk = "Moderate"
        else:
            risk = "High"
    else:
        if ratio < 0.80:
            risk = "Low"
        elif ratio < 0.85:
            risk = "Moderate"
        else:
            risk = "High"
    rows = [
        ["Men", "Below 0.90", "0.90 - 0.99", "1.0 and above"],
        ["Women", "Below 0.80", "0.80 - 0.84", "0.85 and above"],
    ]
    return {
        "summary": f.summary("Waist-to-hip ratio", ratio, "WHO risk category: {}".format(risk), "INR", "num"),
        "cards": [
            f.card("Risk level", risk, sex.capitalize(), "INR", "text"),
            f.card("Waist", _n1(waist) + " cm", "", "INR", "text"),
            f.card("Hip", _n1(hip) + " cm", "", "INR", "text"),
        ],
        "tables": {"who": f.table(["Group", "Low", "Moderate", "High"], rows, "WHO abdominal obesity cut-offs")},
    }


# --------------------------------------------------------------------------- #
# 10. Heart rate zones
# --------------------------------------------------------------------------- #
def heart_rate_zone(inputs, schema):
    age = _num(inputs, "age", 30)
    rest = _num(inputs, "resting_hr", 65)
    method = inputs.get("maxhr", "standard")
    if method == "tanaka":
        max_hr = 208.0 - 0.7 * age
    else:
        max_hr = 220.0 - age
    zones = [
        ("Zone 1", "Very light / recovery", 0.50, 0.60),
        ("Zone 2", "Light / fat burn", 0.60, 0.70),
        ("Zone 3", "Moderate / aerobic", 0.70, 0.80),
        ("Zone 4", "Hard / anaerobic", 0.80, 0.90),
        ("Zone 5", "Maximum", 0.90, 1.00),
    ]
    rows = []
    labels = []
    data = []
    for name, desc, lo, hi in zones:
        lo_bpm = (max_hr - rest) * lo + rest
        hi_bpm = (max_hr - rest) * hi + rest
        rows.append([name, desc, "{:.0f} - {:.0f} bpm".format(lo_bpm, hi_bpm), "{}% - {}%".format(int(lo * 100), int(hi * 100))])
        labels.append(name)
        data.append(round(hi_bpm - lo_bpm))
    return {
        "summary": f.summary("Maximum heart rate", max_hr, "Karvonen zones using resting HR {}".format(f.int_(rest)), "INR", "int"),
        "cards": [
            f.card("Max HR", max_hr, "bpm ({})".format(method), "INR", "int"),
            f.card("Resting HR", rest, "bpm", "INR", "int"),
            f.card("Heart rate reserve", max_hr - rest, "bpm", "INR", "int"),
        ],
        "tables": {"zones": f.table(["Zone", "Intensity", "Heart rate", "% of HRR"], rows, "Training zones")},
        "chart": f.chart("bar", labels, [{"label": "Zone width (bpm)", "data": data}]),
    }


# --------------------------------------------------------------------------- #
# 11. Calories burned
# --------------------------------------------------------------------------- #
def calories_burned(inputs, schema):
    kg = _weight_kg(inputs)
    minutes = _num(inputs, "minutes", 30)
    met = _num(inputs, "activity", 7.0)
    kcal = met * 3.5 * kg / 200.0 * minutes
    rows = [
        ["Walking (5 km/h)", 3.5], ["Jogging", 7.0], ["Running (10 km/h)", 9.8],
        ["Cycling (moderate)", 6.8], ["Swimming", 8.0], ["Yoga", 2.5],
        ["Strength training", 5.0], ["HIIT", 8.0], ["Aerobics", 7.3], ["Hiking", 6.0],
    ]
    return {
        "summary": f.summary("Calories burned", kcal, "{} min at {} METs".format(f.int_(minutes), _n1(met)), "INR", "int"),
        "cards": [
            f.card("Weight", _n1(kg) + " kg", "", "INR", "text"),
            f.card("Duration", minutes, "minutes", "INR", "int"),
            f.card("MET value", met, "", "INR", "num"),
        ],
        "tables": {"met": f.table(["Activity", "MET"], [[a, str(m)] for a, m in rows], "MET reference")},
    }


# --------------------------------------------------------------------------- #
# 12. Sleep calculator
# --------------------------------------------------------------------------- #
def _parse_time(value, default):
    try:
        return datetime.strptime(str(value).strip(), "%H:%M")
    except (ValueError, TypeError):
        return datetime.strptime(default, "%H:%M")


def sleep_calculator(inputs, schema):
    mode = inputs.get("mode", "wake")
    cycles_opts = [6, 5, 4, 3]
    rows = []
    if mode == "wake":
        wake = _parse_time(inputs.get("time"), "07:00")
        for c in cycles_opts:
            bed = wake - timedelta(minutes=90 * c + 15)
            rows.append([str(c), bed.strftime("%I:%M %p"), wake.strftime("%I:%M %p")])
        summary_label = "Bedtimes for a {} wake-up".format(wake.strftime("%I:%M %p"))
    else:
        bed = _parse_time(inputs.get("time"), "23:00")
        for c in cycles_opts:
            wake = bed + timedelta(minutes=90 * c + 15)
            rows.append([str(c), bed.strftime("%I:%M %p"), wake.strftime("%I:%M %p")])
        summary_label = "Wake-up times from a {} bedtime".format(bed.strftime("%I:%M %p"))
    return {
        "summary": f.summary(summary_label, "{} options".format(len(rows)), "90-minute cycles plus 15 minutes to fall asleep", "INR", "text"),
        "cards": [
            f.card("Sleep cycle", "90 min", "one full cycle", "INR", "text"),
            f.card("Time to fall asleep", "15 min", "added to each option", "INR", "text"),
        ],
        "tables": {"times": f.table(["Cycles", "Bedtime", "Wake time"], rows, "Suggested sleep window")},
    }


# --------------------------------------------------------------------------- #
# 13. Ovulation
# --------------------------------------------------------------------------- #
def ovulation(inputs, schema):
    lmp = _parse_date(inputs.get("lmp"), date.today() - timedelta(days=14))
    cycle = _num(inputs, "cycle", 28)
    ovu = lmp + timedelta(days=int(round(cycle - 14)))
    fertile_start = ovu - timedelta(days=5)
    fertile_end = ovu + timedelta(days=1)
    next_period = lmp + timedelta(days=int(round(cycle)))
    rows = [
        ["Fertile window starts", _fmt(fertile_start)],
        ["Ovulation (most fertile)", _fmt(ovu)],
        ["Fertile window ends", _fmt(fertile_end)],
        ["Next period due", _fmt(next_period)],
    ]
    return {
        "summary": f.summary("Estimated ovulation", _fmt(ovu), "fertile window {} to {}".format(_fmt(fertile_start), _fmt(fertile_end)), "INR", "text"),
        "cards": [
            f.card("Ovulation day", _fmt(ovu), "cycle day {}".format(int(round(cycle - 14)) + 1), "INR", "text"),
            f.card("Fertile window", "{} days".format((fertile_end - fertile_start).days + 1), "", "INR", "text"),
            f.card("Next period", _fmt(next_period), "", "INR", "text"),
        ],
        "tables": {"dates": f.table(["Event", "Date"], rows, "Fertility dates")},
    }


# --------------------------------------------------------------------------- #
# 14. Period calculator
# --------------------------------------------------------------------------- #
def period_calculator(inputs, schema):
    lmp = _parse_date(inputs.get("lmp"), date.today())
    cycle = _num(inputs, "cycle", 28)
    length = _num(inputs, "period_length", 5)
    rows = []
    chart_labels = []
    for i in range(6):
        start = lmp + timedelta(days=int(round(cycle * i)))
        end = start + timedelta(days=int(round(length)) - 1)
        ovu = start + timedelta(days=int(round(cycle - 14)))
        rows.append(["Cycle {}".format(i + 1), _fmt(start), _fmt(end), _fmt(ovu)])
        chart_labels.append(_fmt(start))
    return {
        "summary": f.summary("Next period due", _fmt(lmp + timedelta(days=int(round(cycle)))),
                             "based on a {} day cycle".format(f.int_(cycle)), "INR", "text"),
        "cards": [
            f.card("Cycle length", cycle, "days", "INR", "int"),
            f.card("Period length", length, "days", "INR", "int"),
            f.card("Next 6 cycles", "predicted", "", "INR", "text"),
        ],
        "tables": {"cycles": f.table(["Cycle", "Period starts", "Period ends", "Ovulation"], rows, "Next six cycles")},
    }


# --------------------------------------------------------------------------- #
# 15. HbA1c
# --------------------------------------------------------------------------- #
def hba1c(inputs, schema):
    mode = inputs.get("mode", "a1c")
    if mode == "glucose":
        glucose = _num(inputs, "glucose", 100)
        a1c = (glucose + 46.7) / 28.7
        eag = glucose
    else:
        a1c = _num(inputs, "a1c", 5.7)
        eag = 28.7 * a1c - 46.7
    eag_mmol = eag / 18.0
    if a1c < 5.7:
        cat = "Normal"
    elif a1c < 6.5:
        cat = "Prediabetes"
    else:
        cat = "Diabetes"
    rows = [
        ["Normal", "below 5.7%", "below 117 mg/dL"],
        ["Prediabetes", "5.7 - 6.4%", "117 - 137 mg/dL"],
        ["Diabetes", "6.5% and above", "140 mg/dL and above"],
    ]
    return {
        "summary": f.summary("Estimated average glucose", "{:.0f} mg/dL".format(eag), "HbA1c {:.1f}% ({})".format(a1c, cat), "INR", "text"),
        "cards": [
            f.card("HbA1c", a1c, "%", "INR", "num"),
            f.card("Average glucose", eag, "mg/dL", "INR", "num"),
            f.card("Average glucose", eag_mmol, "mmol/L", "INR", "num"),
            f.card("Category", cat, "", "INR", "text"),
        ],
        "tables": {"ranges": f.table(["Category", "HbA1c", "eAG"], rows, "Reference ranges")},
    }


# --------------------------------------------------------------------------- #
# 16. Blood pressure
# --------------------------------------------------------------------------- #
def blood_pressure(inputs, schema):
    sys = _num(inputs, "systolic", 120)
    dia = _num(inputs, "diastolic", 80)
    if sys > 180 or dia > 120:
        cat = "Hypertensive crisis"
    elif sys >= 140 or dia >= 90:
        cat = "Stage 2 hypertension"
    elif sys >= 130 or dia >= 80:
        cat = "Stage 1 hypertension"
    elif sys >= 120:
        cat = "Elevated"
    else:
        cat = "Normal"
    map_v = (sys + 2 * dia) / 3.0
    pulse = sys - dia
    rows = [
        ["Normal", "below 120", "and below 80"],
        ["Elevated", "120 - 129", "and below 80"],
        ["Stage 1 hypertension", "130 - 139", "or 80 - 89"],
        ["Stage 2 hypertension", "140 and above", "or 90 and above"],
        ["Hypertensive crisis", "above 180", "or above 120"],
    ]
    return {
        "summary": f.summary("Blood pressure", "{}/{} mmHg".format(f.int_(sys), f.int_(dia)), cat, "INR", "text"),
        "cards": [
            f.card("Category", cat, "AHA classification", "INR", "text"),
            f.card("Mean arterial pressure", map_v, "mmHg", "INR", "num"),
            f.card("Pulse pressure", pulse, "mmHg", "INR", "int"),
        ],
        "tables": {"aha": f.table(["Category", "Systolic", "Diastolic"], rows, "AHA blood pressure categories")},
    }


# --------------------------------------------------------------------------- #
# 17. BMR
# --------------------------------------------------------------------------- #
def bmr_calc(inputs, schema):
    kg = _weight_kg(inputs)
    cm = _height_cm(inputs)
    age = _num(inputs, "age", 30)
    sex = inputs.get("gender", "male")
    mifflin = _mifflin(kg, cm, age, sex)
    if sex == "male":
        harris = 88.362 + 13.397 * kg + 4.799 * cm - 5.677 * age
    else:
        harris = 447.593 + 9.247 * kg + 3.098 * cm - 4.330 * age
    factor = ACTIVITY.get(inputs.get("activity", "moderate"), 1.55)
    rows = [[name, f.int_(mifflin * m), "cal/day"] for name, m in
            [("Sedentary", 1.2), ("Light", 1.375), ("Moderate", 1.55), ("Active", 1.725), ("Very active", 1.9)]]
    return {
        "summary": f.summary("Basal metabolic rate", mifflin, "Mifflin-St Jeor, calories/day", "INR", "int"),
        "cards": [
            f.card("Mifflin-St Jeor", mifflin, "calories/day", "INR", "int"),
            f.card("Harris-Benedict", harris, "calories/day", "INR", "int"),
            f.card("TDEE", mifflin * factor, "at {} activity".format(inputs.get("activity", "moderate")), "INR", "int"),
        ],
        "tables": {"tdee": f.table(["Activity", "Calories/day", "Unit"], rows, "TDEE by activity")},
    }


# --------------------------------------------------------------------------- #
# 18. Macro calculator
# --------------------------------------------------------------------------- #
def macro(inputs, schema):
    calories = _num(inputs, "calories", 2000)
    goal = inputs.get("goal", "balanced")
    splits = {
        "balanced": (0.30, 0.40, 0.30, "Balanced"),
        "lowcarb": (0.30, 0.25, 0.45, "Low carb"),
        "highprotein": (0.40, 0.35, 0.25, "High protein"),
        "keto": (0.25, 0.05, 0.70, "Keto"),
    }
    p, c, fat, label = splits.get(goal, splits["balanced"])
    pg = calories * p / 4.0
    cg = calories * c / 4.0
    fg = calories * fat / 9.0
    rows = [
        ["Protein", "{}%".format(int(p * 100)), f.int_(pg) + " g", f.int_(calories * p) + " kcal"],
        ["Carbs", "{}%".format(int(c * 100)), f.int_(cg) + " g", f.int_(calories * c) + " kcal"],
        ["Fat", "{}%".format(int(fat * 100)), f.int_(fg) + " g", f.int_(calories * fat) + " kcal"],
    ]
    return {
        "summary": f.summary("Daily macros", label, "{} calories split by {} plan".format(f.int_(calories), label.lower()), "INR", "text"),
        "cards": [
            f.card("Protein", pg, "grams/day", "INR", "int"),
            f.card("Carbs", cg, "grams/day", "INR", "int"),
            f.card("Fat", fg, "grams/day", "INR", "int"),
        ],
        "tables": {"macros": f.table(["Macro", "Share", "Grams", "Calories"], rows, "Macro split")},
        "chart": f.chart("pie", ["Protein", "Carbs", "Fat"],
                         [{"label": "Calories", "data": [round(calories * p), round(calories * c), round(calories * fat)]}]),
    }


# --------------------------------------------------------------------------- #
# 19. Weight-loss timeline simulator
# --------------------------------------------------------------------------- #
def weight_loss_timeline(inputs, schema):
    kg = _weight_kg(inputs)
    cm = _height_cm(inputs)
    age = _num(inputs, "age", 30)
    sex = inputs.get("gender", "male")
    factor = ACTIVITY.get(inputs.get("activity", "moderate"), 1.55)
    intake = _num(inputs, "intake", 1800)
    weeks = int(_num(inputs, "weeks", 26))
    weight = kg
    rows = []
    chart = []
    labels = []
    print_deficit = 7700.0
    for w in range(1, weeks + 1):
        bmr = _mifflin(weight, cm, age, sex)
        tdee = bmr * factor
        deficit = tdee - intake
        weight -= deficit * 7.0 / print_deficit
        weight = max(weight, 35.0)
        if w % 2 == 1 or w == weeks:
            rows.append(["Week {}".format(w), _n1(weight), _n1(tdee - intake)])
            labels.append("W{}".format(w))
            chart.append(round(weight, 1))
    loss = kg - weight
    return {
        "summary": f.summary("Projected weight after {} weeks".format(weeks), weight, "{} kg lost from {} kg".format(_n1(loss), _n1(kg)), "INR", "num"),
        "cards": [
            f.card("Starting weight", kg, "kg", "INR", "num"),
            f.card("Ending weight", weight, "kg", "INR", "num"),
            f.card("Total loss", loss, "kg", "INR", "num"),
        ],
        "chart": f.chart("line", labels, [{"label": "Weight (kg)", "data": chart, "fill": True}]),
        "tables": {"timeline": f.table(["Week", "Weight (kg)", "Daily deficit"], rows, "Weight projection")},
    }


# --------------------------------------------------------------------------- #
# 20. Lean body mass
# --------------------------------------------------------------------------- #
def lean_body_mass(inputs, schema):
    kg = _weight_kg(inputs)
    cm = _height_cm(inputs)
    bf = f.clamp(_num(inputs, "body_fat", 20), 0, 70)
    fat = kg * bf / 100.0
    lean = kg - fat
    ln = math.log10(cm) if cm > 0 else 0
    boer_male = 0.407 * kg + 0.267 * cm - 19.2
    boer_female = 0.252 * kg + 0.473 * cm - 48.3
    boer = boer_male if inputs.get("gender", "male") == "male" else boer_female
    return {
        "summary": f.summary("Lean body mass", lean, "from {} kg at {}% body fat".format(_n1(kg), _n1(bf)), "INR", "num"),
        "cards": [
            f.card("Lean mass", lean, "kg", "INR", "num"),
            f.card("Fat mass", fat, "kg", "INR", "num"),
            f.card("Boer formula", boer, "kg (estimate from height)", "INR", "num"),
        ],
        "stats": [
            f.stat("Body fat", _n1(bf) + " %"),
            f.stat("Lean mass index", _n1(lean / ((cm / 100.0) ** 2)) if cm else "—", "kg/m2"),
        ],
    }


# --------------------------------------------------------------------------- #
# 21. Body surface area
# --------------------------------------------------------------------------- #
def body_surface_area(inputs, schema):
    kg = _weight_kg(inputs)
    cm = _height_cm(inputs)
    mosteller = math.sqrt(cm * kg / 3600.0) if cm > 0 and kg > 0 else 0.0
    dubois = 0.007184 * (cm ** 0.725) * (kg ** 0.425) if cm > 0 and kg > 0 else 0.0
    haycock = 0.024265 * (cm ** 0.3964) * (kg ** 0.5378) if cm > 0 and kg > 0 else 0.0
    rows = [["Mosteller", _n2(mosteller) + " m2"], ["Du Bois", _n2(dubois) + " m2"], ["Haycock", _n2(haycock) + " m2"]]
    return {
        "summary": f.summary("Body surface area", mosteller, "m2 (Mosteller)", "INR", "num"),
        "cards": [
            f.card("Mosteller", mosteller, "m2", "INR", "num"),
            f.card("Du Bois", dubois, "m2", "INR", "num"),
            f.card("Haycock", haycock, "m2", "INR", "num"),
        ],
        "tables": {"formulas": f.table(["Formula", "BSA"], rows, "BSA formulas")},
    }


# --------------------------------------------------------------------------- #
# 22. One-rep max
# --------------------------------------------------------------------------- #
def one_rep_max(inputs, schema):
    weight = _num(inputs, "weight", 60)
    reps = int(max(_num(inputs, "reps", 5), 1))
    epley = weight * (1 + reps / 30.0)
    brzycki = weight * 36.0 / (37.0 - reps) if reps < 37 else weight
    lombardi = weight * (reps ** 0.10)
    oconner = weight * (1 + 0.025 * reps)
    avg = (epley + brzycki + lombardi + oconner) / 4.0
    rows = []
    for pct in range(100, 45, -5):
        est_reps = round(30 * (100.0 / pct - 1)) if pct < 100 else 1
        rows.append(["{}%".format(pct), f.int_(avg * pct / 100.0) + " kg", str(max(est_reps, 1))])
    return {
        "summary": f.summary("Estimated one-rep max", avg, "kg (average of four formulas)", "INR", "num"),
        "cards": [
            f.card("Epley", epley, "kg", "INR", "num"),
            f.card("Brzycki", brzycki, "kg", "INR", "num"),
            f.card("Lombardi", lombardi, "kg", "INR", "num"),
            f.card("O'Conner", oconner, "kg", "INR", "num"),
        ],
        "tables": {"percent": f.table(["% of 1RM", "Weight", "Target reps"], rows, "Training percentages")},
    }


# --------------------------------------------------------------------------- #
# 23. Running pace
# --------------------------------------------------------------------------- #
def running_pace(inputs, schema):
    distance = _num(inputs, "distance", 5)
    unit = inputs.get("distance_unit", "km")
    hours = _num(inputs, "hours", 0)
    minutes = _num(inputs, "minutes", 25)
    seconds = _num(inputs, "seconds", 0)
    total_min = hours * 60 + minutes + seconds / 60.0
    dist_km = distance * 1.609344 if unit == "mi" else distance
    dist_mi = dist_km / 1.609344
    pace_km = total_min / dist_km if dist_km else 0.0
    pace_mi = total_min / dist_mi if dist_mi else 0.0
    speed_kmh = dist_km / (total_min / 60.0) if total_min else 0.0
    speed_mph = dist_mi / (total_min / 60.0) if total_min else 0.0

    def mmss(v):
        m = int(v)
        s = int(round((v - m) * 60))
        if s == 60:
            m, s = m + 1, 0
        return "{}:{:02d}".format(m, s)

    rows = []
    for km in range(1, int(math.floor(dist_km)) + 1):
        rows.append(["{} km".format(km), mmss(pace_km * km)])
    return {
        "summary": f.summary("Average pace", mmss(pace_km) + " /km", "{} over {}".format(mmss(pace_mi) + " /mi", _n2(dist_km) + " km"), "INR", "text"),
        "cards": [
            f.card("Pace", mmss(pace_km) + " /km", "", "INR", "text"),
            f.card("Pace", mmss(pace_mi) + " /mi", "", "INR", "text"),
            f.card("Speed", speed_kmh, "km/h", "INR", "num"),
            f.card("Speed", speed_mph, "mph", "INR", "num"),
        ],
        "tables": {"splits": f.table(["Distance", "Cumulative time"], rows, "Even splits")},
    }


# --------------------------------------------------------------------------- #
# 24. Pregnancy weight gain
# --------------------------------------------------------------------------- #
def pregnancy_weight_gain(inputs, schema):
    kg = _weight_kg(inputs, "pre_weight", 60.0)
    cm = _height_cm(inputs)
    week = f.clamp(_num(inputs, "week", 20), 1, 42)
    bmi_v = _bmi(kg, cm)
    if bmi_v < 18.5:
        cat, total_lo, total_hi, rate = "Underweight", 12.5, 18.0, 0.51
    elif bmi_v < 25:
        cat, total_lo, total_hi, rate = "Normal weight", 11.5, 16.0, 0.42
    elif bmi_v < 30:
        cat, total_lo, total_hi, rate = "Overweight", 7.0, 11.5, 0.28
    else:
        cat, total_lo, total_hi, rate = "Obese", 5.0, 9.0, 0.22
    if week <= 13:
        cur_lo, cur_hi = 0.5, 2.0
    else:
        extra = (week - 13) * rate
        cur_lo, cur_hi = 0.5 + extra * 0.85, 2.0 + extra
    return {
        "summary": f.summary("Recommended weight gain by week {}".format(int(week)), "{}-{} kg".format(_n1(cur_lo), _n1(cur_hi)),
                             "pre-pregnancy BMI {:.1f} ({})".format(bmi_v, cat), "INR", "text"),
        "cards": [
            f.card("Pre-pregnancy BMI", bmi_v, cat, "INR", "num"),
            f.card("Total recommended gain", "{}-{} kg".format(_n1(total_lo), _n1(total_hi)), "over the pregnancy", "INR", "text"),
            f.card("Rate (2nd/3rd trimester)", rate, "kg per week", "INR", "num"),
        ],
        "tables": {"guidelines": f.table(["Category", "BMI", "Total gain", "Rate/week"], [
            ["Underweight", "below 18.5", "12.5 - 18 kg", "0.44 - 0.58 kg"],
            ["Normal", "18.5 - 24.9", "11.5 - 16 kg", "0.35 - 0.50 kg"],
            ["Overweight", "25 - 29.9", "7 - 11.5 kg", "0.23 - 0.33 kg"],
            ["Obese", "30 and above", "5 - 9 kg", "0.17 - 0.27 kg"],
        ], "IOM weight-gain guidelines")},
    }


# --------------------------------------------------------------------------- #
# 25. eGFR (CKD-EPI 2021, race-free)
# --------------------------------------------------------------------------- #
def egfr_calc(inputs, schema):
    age = _num(inputs, "age", 40)
    sex = inputs.get("gender", "male")
    creat = _num(inputs, "creatinine", 1.0)
    unit = inputs.get("creatinine_unit", "mgdl")
    scr = creat / 88.4 if unit == "umol" else creat
    if sex == "female":
        kappa, alpha, female = 0.7, -0.241, 1.012
    else:
        kappa, alpha, female = 0.9, -0.302, 1.0
    ratio = scr / kappa if kappa else 0
    egfr = 142.0 * (min(ratio, 1.0) ** alpha) * (max(ratio, 1.0) ** -1.200) * (0.9938 ** age) * female
    if egfr >= 90:
        stage = "G1 (normal or high)"
    elif egfr >= 60:
        stage = "G2 (mildly decreased)"
    elif egfr >= 45:
        stage = "G3a (mild to moderate)"
    elif egfr >= 30:
        stage = "G3b (moderate to severe)"
    elif egfr >= 15:
        stage = "G4 (severely decreased)"
    else:
        stage = "G5 (kidney failure)"
    rows = [
        ["G1", "90 and above", "Normal"],
        ["G2", "60 - 89", "Mild decrease"],
        ["G3a", "45 - 59", "Mild-moderate"],
        ["G3b", "30 - 44", "Moderate-severe"],
        ["G4", "15 - 29", "Severe decrease"],
        ["G5", "below 15", "Kidney failure"],
    ]
    return {
        "summary": f.summary("Estimated GFR", egfr, "mL/min/1.73m2 - {}".format(stage), "INR", "num"),
        "cards": [
            f.card("eGFR", egfr, "mL/min/1.73m2", "INR", "num"),
            f.card("CKD stage", stage, "KDIGO", "INR", "text"),
            f.card("Creatinine", scr, "mg/dL", "INR", "num"),
        ],
        "tables": {"stages": f.table(["Stage", "eGFR", "Description"], rows, "CKD stages")},
    }


# --------------------------------------------------------------------------- #
# 26. Cholesterol ratio
# --------------------------------------------------------------------------- #
def cholesterol_ratio(inputs, schema):
    total = _num(inputs, "total", 180)
    hdl = _num(inputs, "hdl", 50)
    ldl = _num(inputs, "ldl", 110)
    tg = _num(inputs, "triglycerides", 120)
    tc_hdl = total / hdl if hdl else 0.0
    ldl_hdl = ldl / hdl if hdl else 0.0
    tg_hdl = tg / hdl if hdl else 0.0
    risk = "Low" if tc_hdl < 3.5 else "Moderate" if tc_hdl < 5.0 else "High"
    return {
        "summary": f.summary("Total cholesterol / HDL ratio", tc_hdl, "cardiovascular risk: {}".format(risk), "INR", "num"),
        "cards": [
            f.card("TC / HDL", tc_hdl, risk + " risk", "INR", "num"),
            f.card("LDL / HDL", ldl_hdl, "", "INR", "num"),
            f.card("Triglycerides / HDL", tg_hdl, "", "INR", "num"),
            f.card("Non-HDL cholesterol", total - hdl, "mg/dL", "INR", "num"),
        ],
        "tables": {"risk": f.table(["TC/HDL ratio", "Risk (men)", "Risk (women)"], [
            ["below 3.5", "Low", "Low"],
            ["3.5 - 5.0", "Moderate", "Moderate"],
            ["above 5.0", "High", "High"],
        ], "Ratio interpretation")},
    }


# --------------------------------------------------------------------------- #
# 27. Smoking cost
# --------------------------------------------------------------------------- #
def smoking_cost(inputs, schema):
    cur = inputs.get("currency", "INR")
    ppd = _num(inputs, "packs_per_day", 1)
    price = _num(inputs, "price_per_pack", 350)
    years = _num(inputs, "years", 10)
    cigs_per_pack = _num(inputs, "cigarettes_per_pack", 20)
    yearly_cost = ppd * price * 365
    total_cost = yearly_cost * years
    cigarettes = ppd * cigs_per_pack * 365 * years
    life_minutes = cigarettes * 11
    life_days = life_minutes / 60.0 / 24.0
    rows = [[str(int(y)), f.money(yearly_cost * y, 0, cur)] for y in range(1, int(max(years, 1)) + 1)]
    return {
        "summary": f.summary("Total cost of smoking", total_cost, "over {} years".format(f.int_(years)), cur),
        "cards": [
            f.card("Cost per year", yearly_cost, "", cur),
            f.card("Cost per day", ppd * price, "", cur),
            f.card("Cigarettes smoked", cigarettes, "", cur, "int"),
            f.card("Life lost", life_days, "days (~11 min per cigarette)", cur, "num"),
        ],
        "tables": {"yearly": f.table(["Year", "Cumulative cost"], rows[:60], "Cumulative spend")},
    }


# --------------------------------------------------------------------------- #
# 28. Blood alcohol content (Widmark)
# --------------------------------------------------------------------------- #
def blood_alcohol(inputs, schema):
    sex = inputs.get("gender", "male")
    kg = _weight_kg(inputs)
    drinks = _num(inputs, "drinks", 2)
    abv = _num(inputs, "abv", 5)
    volume = _num(inputs, "volume", 330)
    hours = _num(inputs, "hours", 1)
    r = 0.68 if sex == "male" else 0.55
    grams = volume * (abv / 100.0) * 0.789 * drinks
    bac = grams / (kg * 1000.0 * r) * 100.0 - 0.015 * hours if kg > 0 else 0.0
    bac = max(bac, 0.0)
    if bac == 0:
        status = "Sober"
    elif bac < 0.03:
        status = "Below legal limit (India 0.03%)"
    elif bac < 0.08:
        status = "Impaired (over India limit)"
    else:
        status = "Over common legal limit (0.08%)"
    sober_hours = bac / 0.015 if bac else 0.0
    return {
        "summary": f.summary("Estimated blood alcohol", bac, "% - {}".format(status), "INR", "num"),
        "cards": [
            f.card("BAC", bac, "%", "INR", "num"),
            f.card("Alcohol consumed", grams, "grams", "INR", "num"),
            f.card("Time to sober", sober_hours, "hours", "INR", "num"),
            f.card("Widmark factor", r, sex, "INR", "num"),
        ],
        "note": "Estimates only. Never drive after drinking; individual tolerance varies widely.",
    }


# --------------------------------------------------------------------------- #
# 29. Sleep debt
# --------------------------------------------------------------------------- #
def sleep_debt(inputs, schema):
    actual = _num(inputs, "sleep", 6.5)
    required = _num(inputs, "required", 8)
    days = int(_num(inputs, "days", 7))
    debt_per_night = required - actual
    total_debt = debt_per_night * days
    recovery_nights = abs(total_debt) / 2.0 if total_debt > 0 else 0.0
    rows = [[str(d), _n1(actual), _n1(debt_per_night * (d + 1))] for d in range(days)]
    return {
        "summary": f.summary("Accumulated sleep debt", total_debt, "hours over {} days".format(days), "INR", "num"),
        "cards": [
            f.card("Sleep per night", actual, "hours", "INR", "num"),
            f.card("Target", required, "hours", "INR", "num"),
            f.card("Debt per night", debt_per_night, "hours", "INR", "num"),
            f.card("Recovery time", recovery_nights, "nights (+2 h/night)", "INR", "num"),
        ],
        "tables": {"daily": f.table(["Day", "Slept", "Cumulative debt"], rows, "Sleep debt build-up")},
    }


# --------------------------------------------------------------------------- #
# 30. Child growth chart
# --------------------------------------------------------------------------- #
WHO_W_AGE = {
    "male": [0, 1, 2, 3, 4, 5, 6, 9, 12, 18, 24, 36, 48, 60],
    "female": [0, 1, 2, 3, 4, 5, 6, 9, 12, 18, 24, 36, 48, 60],
}
WHO_W = {
    "male": [3.3, 4.5, 5.6, 6.4, 7.0, 7.5, 7.9, 8.9, 9.6, 10.9, 12.2, 14.3, 16.3, 18.3],
    "female": [3.2, 4.2, 5.1, 5.8, 6.4, 6.9, 7.3, 8.2, 8.9, 10.2, 11.5, 13.9, 16.1, 18.2],
}
WHO_H = {
    "male": [49.9, 54.7, 58.4, 61.4, 63.9, 65.9, 67.6, 72.0, 75.7, 82.3, 87.1, 96.1, 103.3, 110.0],
    "female": [49.1, 53.7, 57.1, 59.8, 62.1, 64.0, 65.7, 70.1, 74.0, 80.7, 85.7, 95.1, 102.7, 109.4],
}


def child_growth_chart(inputs, schema):
    sex = inputs.get("gender", "male")
    months = f.clamp(_num(inputs, "age_months", 24), 0, 60)
    kg = _num(inputs, "weight", 12.0)
    cm = _num(inputs, "height", 85.0)
    xs = WHO_W_AGE[sex]
    w_med = _interp(months, xs, WHO_W[sex])
    h_med = _interp(months, xs, WHO_H[sex])
    w_sd = w_med * 0.12
    h_sd = h_med * 0.04
    w_z = (kg - w_med) / w_sd if w_sd else 0.0
    h_z = (cm - h_med) / h_sd if h_sd else 0.0
    w_pct = _norm_cdf(w_z) * 100.0
    h_pct = _norm_cdf(h_z) * 100.0
    rows = [
        ["Weight", _n1(kg) + " kg", _n1(w_med) + " kg", "{:.0f}th".format(w_pct), "{:.1f}".format(w_z)],
        ["Height", _n1(cm) + " cm", _n1(h_med) + " cm", "{:.0f}th".format(h_pct), "{:.1f}".format(h_z)],
    ]
    return {
        "summary": f.summary("Growth percentile (weight-for-age)", "{:.0f}th".format(w_pct),
                             "{} months, {} (WHO reference)".format(int(months), sex), "INR", "text"),
        "cards": [
            f.card("Weight percentile", "{:.0f}th".format(w_pct), "median {} kg".format(_n1(w_med)), "INR", "text"),
            f.card("Height percentile", "{:.0f}th".format(h_pct), "median {} cm".format(_n1(h_med)), "INR", "text"),
            f.card("Weight z-score", w_z, "", "INR", "num"),
            f.card("Height z-score", h_z, "", "INR", "num"),
        ],
        "tables": {"growth": f.table(["Measure", "Your child", "Median", "Percentile", "Z-score"], rows, "WHO growth reference")},
        "note": "Based on a simplified WHO median/SD reference for ages 0-5 years. Consult a paediatrician for clinical assessment.",
    }


# --------------------------------------------------------------------------- #
# 31. Vaccination schedule
# --------------------------------------------------------------------------- #
VACC_SCHEDULE = [
    ("At birth", 0, "BCG, OPV-0, Hepatitis B-1"),
    ("6 weeks", 42, "DTwP/DTaP-1, OPV-1, Hep B-2, Hib-1, PCV-1, Rotavirus-1"),
    ("10 weeks", 70, "DTwP/DTaP-2, OPV-2, Hib-2, PCV-2, Rotavirus-2"),
    ("14 weeks", 98, "DTwP/DTaP-3, OPV-3, Hib-3, PCV-3, Rotavirus-3"),
    ("6 months", 182, "Influenza-1, Hepatitis B-3"),
    ("9 months", 273, "Measles/MR-1, Vitamin A-1, JE-1"),
    ("12 months", 365, "Hepatitis A-1, PCV booster"),
    ("15 months", 456, "MMR-2, Varicella-1, PCV booster"),
    ("18 months", 548, "DTwP/DTaP booster-1, OPV booster, Hib booster"),
    ("2 years", 730, "Typhoid conjugate, Hepatitis A-2"),
    ("4-6 years", 1825, "DTwP/DTaP booster-2, MMR-3, OPV-4, Varicella-2"),
]


def vaccination_schedule(inputs, schema):
    dob = _parse_date(inputs.get("dob"), date.today() - timedelta(days=180))
    today = date.today()
    rows = []
    upcoming = 0
    for label, days, vaccines in VACC_SCHEDULE:
        due = dob + timedelta(days=days)
        status = "Done" if due <= today else "Upcoming"
        if due > today:
            upcoming += 1
        rows.append([label, _fmt(due), vaccines, status])
    return {
        "summary": f.summary("Next vaccination", "See schedule", "{} doses still upcoming from DOB {}".format(upcoming, _fmt(dob)), "INR", "text"),
        "cards": [
            f.card("Date of birth", _fmt(dob), "", "INR", "text"),
            f.card("Age today", "{} days".format(max((today - dob).days, 0)), "", "INR", "text"),
            f.card("Upcoming doses", upcoming, "from the schedule", "INR", "int"),
        ],
        "tables": {"schedule": f.table(["Age", "Due date", "Vaccines", "Status"], rows, "Immunisation schedule (IAP/WHO style)")},
        "note": "Indicative schedule. Follow your paediatrician and national immunisation programme.",
    }


# --------------------------------------------------------------------------- #
# 32. Diabetes diet planner
# --------------------------------------------------------------------------- #
def diabetes_diet_planner(inputs, schema):
    kg = _weight_kg(inputs)
    cm = _height_cm(inputs)
    age = _num(inputs, "age", 45)
    sex = inputs.get("gender", "male")
    factor = ACTIVITY.get(inputs.get("activity", "sedentary"), 1.2)
    diet = inputs.get("diet", "balanced")
    bmr = _mifflin(kg, cm, age, sex)
    tdee = bmr * factor
    target = tdee - 400 if kg > 0 else tdee
    splits = {
        "balanced": (0.25, 0.45, 0.30),
        "lowcarb": (0.30, 0.30, 0.40),
        "highcarb": (0.20, 0.55, 0.25),
    }
    p, c, fat = splits.get(diet, splits["balanced"])
    meals = [("Breakfast", 0.25), ("Mid-morning", 0.10), ("Lunch", 0.30), ("Evening snack", 0.10), ("Dinner", 0.25)]
    rows = []
    for name, share in meals:
        kcal = target * share
        rows.append([name, f.int_(kcal) + " kcal", f.int_(kcal * c / 4.0) + " g", f.int_(kcal * p / 4.0) + " g", f.int_(kcal * fat / 9.0) + " g"])
    return {
        "summary": f.summary("Daily calorie target", target, "for diabetes-friendly eating (TDEE {})".format(f.int_(tdee)), "INR", "int"),
        "cards": [
            f.card("BMR", bmr, "calories/day", "INR", "int"),
            f.card("TDEE", tdee, "calories/day", "INR", "int"),
            f.card("Protein target", target * p / 4.0, "g/day", "INR", "int"),
            f.card("Carb target", target * c / 4.0, "g/day", "INR", "int"),
        ],
        "tables": {"meals": f.table(["Meal", "Calories", "Carbs", "Protein", "Fat"], rows, "Meal plan")},
        "note": "General guidance only. People with diabetes should follow a plan set by their doctor or dietitian.",
    }


# --------------------------------------------------------------------------- #
# 33. Pregnancy week by week
# --------------------------------------------------------------------------- #
PREGNANCY_WEEKS = {
    4: ("Poppy seed", "Implantation complete; neural tube forming."),
    8: ("Raspberry", "Heart beating; limb buds appear."),
    12: ("Lime", "All major organs formed; reflexes begin."),
    16: ("Avocado", "Baby can hear; movements starting."),
    20: ("Banana", "Halfway; anatomy scan window."),
    24: ("Corn cob", "Lungs developing; viability milestone."),
    28: ("Eggplant", "Eyes open; third trimester begins."),
    32: ("Squash", "Rapid weight gain; practising breathing."),
    36: ("Honeydew", "Head often moves down for birth."),
    40: ("Watermelon", "Full term; due date."),
}


def pregnancy_week_by_week(inputs, schema):
    lmp = _parse_date(inputs.get("lmp"), date.today() - timedelta(days=112))
    cycle = _num(inputs, "cycle", 28)
    today = date.today()
    gest_days = max((today - lmp).days - int(round(cycle - 28)), 0)
    week = gest_days // 7
    week = f.clamp(week, 0, 42)
    due = lmp + timedelta(days=280 + int(round(cycle - 28)))
    days_left = max((due - today).days, 0)
    trimester = "First" if week < 13 else "Second" if week < 28 else "Third"
    rows = []
    for wk in sorted(PREGNANCY_WEEKS):
        size, note = PREGNANCY_WEEKS[wk]
        rows.append(["Week {}".format(wk), size, note, "Current" if wk == week else ""])
    return {
        "summary": f.summary("You are in week {}".format(week), "{} trimester".format(trimester),
                             "{} days until your due date ({})".format(days_left, _fmt(due)), "INR", "text"),
        "cards": [
            f.card("Gestational week", week, "of 40", "INR", "int"),
            f.card("Trimester", trimester, "", "INR", "text"),
            f.card("Due date", _fmt(due), "Naegele's rule", "INR", "text"),
            f.card("Days remaining", days_left, "", "INR", "int"),
        ],
        "tables": {"growth": f.table(["Week", "Size", "Development", ""], rows, "Week-by-week development")},
    }


# --------------------------------------------------------------------------- #
# registry
# --------------------------------------------------------------------------- #
ENGINES = {
    "bmi": bmi,
    "body-fat": body_fat,
    "tdee": tdee,
    "pregnancy-due-date": pregnancy_due_date,
    "ideal-weight": ideal_weight,
    "weight-loss": weight_loss,
    "water-intake": water_intake,
    "protein-intake": protein_intake,
    "waist-hip": waist_hip,
    "heart-rate-zone": heart_rate_zone,
    "calories-burned": calories_burned,
    "sleep-calculator": sleep_calculator,
    "ovulation": ovulation,
    "period": period_calculator,
    "hba1c": hba1c,
    "blood-pressure": blood_pressure,
    "bmr": bmr_calc,
    "macro": macro,
    "weight-loss-timeline": weight_loss_timeline,
    "lean-body-mass": lean_body_mass,
    "body-surface-area": body_surface_area,
    "one-rep-max": one_rep_max,
    "running-pace": running_pace,
    "pregnancy-weight-gain": pregnancy_weight_gain,
    "egfr": egfr_calc,
    "cholesterol-ratio": cholesterol_ratio,
    "smoking-cost": smoking_cost,
    "blood-alcohol": blood_alcohol,
    "sleep-debt": sleep_debt,
    "child-growth": child_growth_chart,
    "vaccination": vaccination_schedule,
    "diabetes-diet": diabetes_diet_planner,
    "pregnancy-week": pregnancy_week_by_week,
}


def _schema(slug, engine, title, description, keywords, inputs, related, content, highlights=None, h1=None):
    s = {
        "slug": slug,
        "engine": engine,
        "category": "health",
        "title": title,
        "h1": h1 or title,
        "description": description,
        "keywords": keywords,
        "inputs": inputs,
        "related": related,
        "content": content,
    }
    if highlights:
        s["highlights"] = highlights
    return s


SCHEMAS = [
    _schema(
        "bmi-calculator", "bmi", "BMI Calculator",
        "Calculate your Body Mass Index with WHO categories and the healthy weight range for your height.",
        "bmi calculator, body mass index, who bmi, healthy weight",
        [_units_input(), _weight_input(), _height_input()],
        ["body-fat-calculator", "ideal-weight-calculator", "bmr-calculator", "tdee-calorie-calculator"],
        _content(
            ["BMI compares your weight with your height to estimate whether you are underweight, normal, overweight or obese.",
             "The WHO band is only a screening tool and does not distinguish muscle from fat."],
            "BMI = weight (kg) / height (m)^2",
            ["Choose metric or imperial units.", "Enter your weight and height.", "Read your BMI and WHO category."],
            [{"q": "Is BMI accurate for athletes?", "a": "No. Muscular people can have a high BMI with low body fat, so pair it with a body-fat measure."},
             {"q": "What is a healthy BMI?", "a": "For most adults 18.5 to 24.9 is considered healthy."}],
        ),
        ["Metric and imperial units", "WHO classification", "Healthy weight range"],
    ),
    _schema(
        "body-fat-calculator", "body-fat", "Body Fat Calculator (US Navy)",
        "Estimate body fat percentage from neck, waist and hip measurements using the US Navy method.",
        "body fat calculator, us navy method, body fat percentage, lean mass",
        [_gender_input(), _units_input(), _weight_input(), _height_input(),
         {"id": "neck", "label": "Neck", "type": "number", "default": 37, "unit": "cm", "min": 20, "max": 80, "step": 0.5},
         {"id": "waist", "label": "Waist", "type": "number", "default": 85, "unit": "cm", "min": 40, "max": 200, "step": 0.5},
         {"id": "hip", "label": "Hip (women)", "type": "number", "default": 95, "unit": "cm", "min": 50, "max": 200, "step": 0.5}],
        ["bmi-calculator", "lean-body-mass-calculator", "ideal-weight-calculator"],
        _content(
            ["The US Navy method uses circumference measurements and a logarithmic formula to estimate body fat percentage."],
            "Men: 495 / (1.0324 - 0.19077*log10(waist-neck) + 0.15456*log10(height)) - 450",
            ["Measure the neck below the larynx and the waist at the navel.", "Women also measure the hip at its widest point.", "Enter the values in cm or inches."],
            [{"q": "How accurate is the Navy method?", "a": "It is typically within 3-4% of DEXA for most people when measurements are taken correctly."}],
        ),
        ["US Navy circumference method", "Fat mass and lean mass", "ACE reference ranges"],
    ),
    _schema(
        "tdee-calorie-calculator", "tdee", "TDEE Calculator",
        "Find your Total Daily Energy Expenditure from BMR and activity level, plus calorie targets for your goals.",
        "tdee calculator, total daily energy expenditure, maintenance calories, mifflin st jeor",
        [_gender_input(), _age_input(), _units_input(), _weight_input(), _height_input(), _activity_input()],
        ["bmr-calculator", "macro-calculator", "weight-loss-calculator", "protein-intake-calculator"],
        _content(
            ["TDEE is your basal metabolic rate multiplied by an activity factor that reflects how much you move each day.",
             "Subtract 500 kcal a day for roughly 0.5 kg of loss per week."],
            "TDEE = BMR x activity factor, where BMR is from the Mifflin-St Jeor equation",
            ["Enter your details and pick the activity level closest to your week.", "Use the maintenance figure as your baseline.", "Adjust up or down by 300-500 kcal to gain or lose."],
            [{"q": "Why did my TDEE change?", "a": "TDEE falls as you lose weight and rises with activity, so recheck it every few kilograms."}],
        ),
        ["Mifflin-St Jeor BMR", "Five activity levels", "Goal calorie table"],
    ),
    _schema(
        "pregnancy-due-date-calculator", "pregnancy-due-date", "Pregnancy Due Date Calculator",
        "Estimate your baby's due date from your last menstrual period using Naegele's rule.",
        "pregnancy due date calculator, naegele rule, lmp, gestational age",
        [{"id": "lmp", "label": "First day of last period", "type": "date", "default": "2026-09-01"},
         {"id": "cycle", "label": "Average cycle length", "type": "number", "default": 28, "unit": "days", "min": 20, "max": 45, "step": 1}],
        ["pregnancy-week-by-week", "ovulation-calculator", "pregnancy-weight-gain-calculator"],
        _content(
            ["Naegele's rule adds 280 days (40 weeks) to the first day of your last menstrual period.",
             "If your cycle is longer or shorter than 28 days, the due date shifts by the difference."],
            "Due date = LMP + 280 days + (cycle length - 28 days)",
            ["Enter the first day of your last period.", "Adjust the cycle length if it is not 28 days.", "Read your gestational age and key milestone dates."],
            [{"q": "How accurate is the due date?", "a": "Only about 4% of babies arrive exactly on the due date; most arrive within two weeks either side."}],
        ),
        ["Naegele's rule", "Gestational age and trimester", "Milestone dates"],
    ),
    _schema(
        "ideal-weight-calculator", "ideal-weight", "Ideal Weight Calculator",
        "Compare four classic ideal-body-weight formulas: Devine, Robinson, Miller and Hamwi.",
        "ideal weight calculator, devine formula, robinson formula, healthy weight",
        [_gender_input(), _units_input(), _height_input()],
        ["bmi-calculator", "lean-body-mass-calculator", "body-fat-calculator"],
        _content(
            ["Ideal body weight formulas were originally developed for medication dosing and estimate weight from height and sex.",
             "They do not account for muscle mass, so treat the range as a rough guide."],
            "Devine: 50 + 2.3 x (inches over 5 ft) for men",
            ["Select your gender and units.", "Enter your height.", "Compare the four formulas and the healthy BMI range."],
            [{"q": "Which formula is best?", "a": "Devine is the most widely used, but the healthy BMI range is often more practical."}],
        ),
        ["Four formulas", "Metric and imperial", "Healthy BMI range"],
    ),
    _schema(
        "weight-loss-calculator", "weight-loss", "Weight Loss Calculator",
        "See how long it will take to reach your goal weight at a given daily calorie deficit.",
        "weight loss calculator, calorie deficit, how long to lose weight, 7700 kcal",
        [_units_input(), _weight_input(), _weight_input(65, "goal_weight"),
         {"id": "deficit", "label": "Daily calorie deficit", "type": "number", "default": 500, "unit": "kcal", "min": 100, "max": 1500, "step": 50, "slider": True}],
        ["tdee-calorie-calculator", "weight-loss-timeline-simulator", "bmr-calculator"],
        _content(
            ["A kilogram of body fat stores roughly 7700 kcal, so a daily deficit translates directly into weekly weight change."],
            "Weekly loss = daily deficit x 7 / 7700 kg",
            ["Enter your current and goal weight.", "Set a sustainable daily deficit (300-600 kcal).", "Review the projected weekly timeline."],
            [{"q": "Is a 1000 kcal deficit safe?", "a": "It can be for some people but is hard to sustain; 300-600 kcal is usually more realistic."}],
        ),
        ["Time-to-goal estimate", "Weekly projection", "Energy-balance maths"],
    ),
    _schema(
        "water-intake-calculator", "water-intake", "Water Intake Calculator",
        "Calculate how much water you should drink each day from your weight, exercise and climate.",
        "water intake calculator, daily water, hydration, how much water",
        [_units_input(), _weight_input(),
         {"id": "exercise", "label": "Daily exercise", "type": "number", "default": 30, "unit": "minutes", "min": 0, "max": 300, "step": 5, "slider": True},
         {"id": "climate", "label": "Climate", "type": "radio", "default": "temperate", "options": ["cold", "temperate", "hot"]}],
        ["protein-intake-calculator", "bmi-calculator"],
        _content(
            ["A common guideline is about 33 ml of water per kilogram of body weight, with extra for exercise and hot weather."],
            "Water (L) = weight x 0.033 + exercise/30 x 0.35 + climate adjustment",
            ["Enter your weight in kg or lb.", "Add your typical daily exercise minutes.", "Choose your climate for an adjustment."],
            [{"q": "Does tea or coffee count?", "a": "Yes, most fluids count towards hydration; plain water is simply the best choice."}],
        ),
        ["Weight-based baseline", "Exercise and climate top-ups", "Glasses per day"],
    ),
    _schema(
        "protein-intake-calculator", "protein-intake", "Protein Intake Calculator",
        "Find your daily protein target in grams based on body weight and goal.",
        "protein intake calculator, daily protein, grams per kg, muscle building",
        [_units_input(), _weight_input(),
         {"id": "goal", "label": "Goal", "type": "select", "default": "active", "options": [
             {"value": "sedentary", "label": "Sedentary"}, {"value": "active", "label": "Active / exercise"},
             {"value": "muscle", "label": "Build muscle"}, {"value": "weight_loss", "label": "Lose fat, keep muscle"}]}],
        ["tdee-calorie-calculator", "macro-calculator", "water-intake-calculator"],
        _content(
            ["Protein needs scale with body weight and activity. The RDA is a minimum, not an optimum for active people."],
            "Protein (g) = body weight (kg) x grams per kg (0.8 to 2.4)",
            ["Enter your weight.", "Choose the goal that matches your training.", "Spread the total across your meals."],
            [{"q": "Can I eat too much protein?", "a": "Healthy kidneys handle high protein, but very high intakes offer little extra benefit."}],
        ),
        ["Goal-based ranges", "Per-meal targets", "Reference table"],
    ),
    _schema(
        "waist-to-hip-ratio-calculator", "waist-hip", "Waist-to-Hip Ratio Calculator",
        "Measure abdominal obesity risk with the WHO waist-to-hip ratio.",
        "waist to hip ratio calculator, whr, abdominal obesity, who",
        [_gender_input(), _units_input(),
         {"id": "waist", "label": "Waist", "type": "number", "default": 85, "unit": "cm", "min": 40, "max": 200, "step": 0.5, "slider": True},
         {"id": "hip", "label": "Hip", "type": "number", "default": 95, "unit": "cm", "min": 50, "max": 200, "step": 0.5, "slider": True}],
        ["bmi-calculator", "body-fat-calculator"],
        _content(
            ["Waist-to-hip ratio compares fat stored around the abdomen with fat around the hips and predicts metabolic risk."],
            "WHR = waist circumference / hip circumference",
            ["Measure the waist at the navel and the hip at its widest point.", "Enter both values.", "Read your risk category."],
            [{"q": "Why is belly fat worse?", "a": "Visceral fat around the organs is more strongly linked to heart disease and diabetes than fat elsewhere."}],
        ),
        ["WHO cut-offs", "Risk category", "Metric and imperial"],
    ),
    _schema(
        "heart-rate-zone-calculator", "heart-rate-zone", "Heart Rate Zone Calculator",
        "Compute your five training zones using the Karvonen method from age and resting heart rate.",
        "heart rate zone calculator, karvonen, max heart rate, training zones",
        [_age_input(), {"id": "resting_hr", "label": "Resting heart rate", "type": "number", "default": 65, "unit": "bpm", "min": 30, "max": 120, "step": 1, "slider": True},
         {"id": "maxhr", "label": "Max HR formula", "type": "radio", "default": "standard", "options": [{"value": "standard", "label": "220 - age"}, {"value": "tanaka", "label": "Tanaka (208 - 0.7 x age)"}]}],
        ["calories-burned-calculator", "bmr-calculator"],
        _content(
            ["Heart rate reserve is your maximum heart rate minus your resting heart rate; zones are percentages of that reserve."],
            "Target HR = (max HR - resting HR) x intensity + resting HR",
            ["Enter your age and resting heart rate.", "Choose a maximum heart-rate formula.", "Use the zone table to plan workouts."],
            [{"q": "What is Zone 2 training?", "a": "Sustainable aerobic work at 60-70% of heart-rate reserve, ideal for building endurance."}],
        ),
        ["Karvonen method", "Five zones", "Tanaka option"],
    ),
    _schema(
        "calories-burned-calculator", "calories-burned", "Calories Burned Calculator",
        "Estimate calories burned during any activity using MET values, weight and duration.",
        "calories burned calculator, met calculator, exercise calories",
        [{"id": "activity", "label": "Activity", "type": "select", "default": 7, "options": [
             {"value": 2.5, "label": "Yoga"}, {"value": 3.5, "label": "Walking (5 km/h)"},
             {"value": 5.0, "label": "Strength training"}, {"value": 6.0, "label": "Hiking"},
             {"value": 6.8, "label": "Cycling (moderate)"}, {"value": 7.0, "label": "Jogging"},
             {"value": 8.0, "label": "Swimming / HIIT"}, {"value": 9.8, "label": "Running (10 km/h)"}]},
         _units_input(), _weight_input(),
         {"id": "minutes", "label": "Duration", "type": "number", "default": 30, "unit": "minutes", "min": 1, "max": 300, "step": 1, "slider": True}],
        ["tdee-calorie-calculator", "heart-rate-zone-calculator", "weight-loss-calculator"],
        _content(
            ["MET (metabolic equivalent) values express how many times harder an activity is than sitting still."],
            "Calories = MET x 3.5 x weight (kg) / 200 x minutes",
            ["Pick an activity.", "Enter your weight and the duration.", "Read the calories burned."],
            [{"q": "Why do estimates differ from my watch?", "a": "Watches add heart-rate and movement data; MET tables give a population average."}],
        ),
        ["MET-based estimate", "Ten activities", "Weight and duration"],
    ),
    _schema(
        "sleep-calculator", "sleep-calculator", "Sleep Calculator",
        "Find the best bedtime or wake-up time based on 90-minute sleep cycles.",
        "sleep calculator, sleep cycle, bedtime, wake up time",
        [{"id": "mode", "label": "I want to", "type": "radio", "default": "wake", "options": [{"value": "wake", "label": "Wake up at"}, {"value": "bed", "label": "Sleep at"}]},
         {"id": "time", "label": "Time (HH:MM)", "type": "text", "default": "07:00"}],
        ["sleep-debt-calculator", "bmr-calculator"],
        _content(
            ["Sleep runs in roughly 90-minute cycles. Waking between cycles feels fresher, so the calculator adds 15 minutes to fall asleep."],
            "Bedtime = wake time - (cycles x 90 min) - 15 min",
            ["Choose whether you know your wake time or bedtime.", "Enter the time in 24-hour HH:MM format.", "Pick an option with 5-6 cycles."],
            [{"q": "How many cycles do I need?", "a": "Most adults do best with five or six cycles, about 7.5 to 9 hours."}],
        ),
        ["90-minute cycles", "Bedtime and wake-time modes", "Four options"],
    ),
    _schema(
        "ovulation-calculator", "ovulation", "Ovulation Calculator",
        "Predict your ovulation day and fertile window from your last period and cycle length.",
        "ovulation calculator, fertile window, ovulation day, conception",
        [{"id": "lmp", "label": "First day of last period", "type": "date", "default": "2026-11-20"},
         {"id": "cycle", "label": "Cycle length", "type": "number", "default": 28, "unit": "days", "min": 20, "max": 45, "step": 1, "slider": True}],
        ["period-calculator", "pregnancy-due-date-calculator", "pregnancy-week-by-week"],
        _content(
            ["Ovulation usually happens about 14 days before the next period, so the day shifts with your cycle length."],
            "Ovulation day = LMP + cycle length - 14 days",
            ["Enter the first day of your last period.", "Set your usual cycle length.", "Use the fertile window to plan conception."],
            [{"q": "How long is the fertile window?", "a": "Sperm survive up to five days, so pregnancy is possible from about five days before ovulation."}],
        ),
        ["Ovulation day", "Six-day fertile window", "Next period date"],
    ),
    _schema(
        "period-calculator", "period", "Period Calculator",
        "Predict your next six periods and ovulation dates.",
        "period calculator, next period, menstrual cycle, ovulation",
        [{"id": "lmp", "label": "First day of last period", "type": "date", "default": "2026-11-20"},
         {"id": "cycle", "label": "Cycle length", "type": "number", "default": 28, "unit": "days", "min": 20, "max": 45, "step": 1, "slider": True},
         {"id": "period_length", "label": "Period length", "type": "number", "default": 5, "unit": "days", "min": 1, "max": 12, "step": 1}],
        ["ovulation-calculator", "pregnancy-due-date-calculator"],
        _content(
            ["Regular cycles make periods predictable: each one starts a fixed number of days after the last."],
            "Next period = previous period start + cycle length",
            ["Enter your last period and cycle length.", "Review the next six predicted cycles.", "Note the ovulation dates."],
            [{"q": "What if my cycle is irregular?", "a": "Predictions are less reliable; tracking symptoms and basal temperature helps."}],
        ),
        ["Next six cycles", "Ovulation per cycle", "Adjustable cycle length"],
    ),
    _schema(
        "hba1c-calculator", "hba1c", "HbA1c Calculator",
        "Convert HbA1c to estimated average glucose (eAG) and back, with reference ranges.",
        "hba1c calculator, average glucose, eag, diabetes, a1c conversion",
        [{"id": "mode", "label": "I have", "type": "radio", "default": "a1c", "options": [{"value": "a1c", "label": "HbA1c (%)"}, {"value": "glucose", "label": "Avg glucose (mg/dL)"}]},
         {"id": "a1c", "label": "HbA1c", "type": "number", "default": 5.7, "unit": "%", "min": 3, "max": 20, "step": 0.1, "slider": True},
         {"id": "glucose", "label": "Average glucose", "type": "number", "default": 100, "unit": "mg/dL", "min": 30, "max": 600, "step": 1}],
        ["diabetes-diet-planner", "bmi-calculator"],
        _content(
            ["HbA1c reflects average blood sugar over the last two to three months; it converts to an estimated average glucose."],
            "eAG (mg/dL) = 28.7 x HbA1c - 46.7",
            ["Choose whether you have HbA1c or average glucose.", "Enter the value.", "Read the conversion and category."],
            [{"q": "What is a normal HbA1c?", "a": "Below 5.7% is normal, 5.7-6.4% is prediabetes and 6.5% or above suggests diabetes."}],
        ),
        ["Two-way conversion", "mg/dL and mmol/L", "Reference ranges"],
    ),
    _schema(
        "blood-pressure-calculator", "blood-pressure", "Blood Pressure Calculator",
        "Category your blood pressure reading using the AHA scale, with MAP and pulse pressure.",
        "blood pressure calculator, hypertension, aha categories, map",
        [{"id": "systolic", "label": "Systolic", "type": "number", "default": 120, "unit": "mmHg", "min": 70, "max": 260, "step": 1, "slider": True},
         {"id": "diastolic", "label": "Diastolic", "type": "number", "default": 80, "unit": "mmHg", "min": 40, "max": 160, "step": 1, "slider": True}],
        ["bmi-calculator", "cholesterol-ratio-calculator", "heart-rate-zone-calculator"],
        _content(
            ["Blood pressure is written as systolic over diastolic. The higher category of the two determines your classification."],
            "MAP = (systolic + 2 x diastolic) / 3",
            ["Enter your systolic and diastolic readings.", "Read the AHA category.", "Repeat at rest for a reliable average."],
            [{"q": "When should I see a doctor?", "a": "Seek urgent care for a reading above 180/120, especially with chest pain or headache."}],
        ),
        ["AHA categories", "Mean arterial pressure", "Pulse pressure"],
    ),
    _schema(
        "bmr-calculator", "bmr", "BMR Calculator",
        "Calculate your basal metabolic rate with the Mifflin-St Jeor and Harris-Benedict equations.",
        "bmr calculator, basal metabolic rate, mifflin st jeor, harris benedict",
        [_gender_input(), _age_input(), _units_input(), _weight_input(), _height_input(), _activity_input()],
        ["tdee-calorie-calculator", "macro-calculator", "weight-loss-calculator"],
        _content(
            ["BMR is the energy your body uses at complete rest to maintain vital functions."],
            "Mifflin-St Jeor: 10 x weight + 6.25 x height - 5 x age + s (s = +5 men, -161 women)",
            ["Enter your details.", "Compare the two equations.", "Multiply by activity to get TDEE."],
            [{"q": "BMR or TDEE?", "a": "BMR is at rest; TDEE includes all movement and is the number to eat around."}],
        ),
        ["Mifflin-St Jeor", "Harris-Benedict", "TDEE by activity"],
    ),
    _schema(
        "macro-calculator", "macro", "Macro Calculator",
        "Split your daily calories into protein, carbohydrate and fat for your chosen diet.",
        "macro calculator, macros, protein carbs fat, iifym, keto macros",
        [{"id": "calories", "label": "Daily calories", "type": "number", "default": 2000, "unit": "kcal", "min": 800, "max": 6000, "step": 50, "slider": True},
         {"id": "goal", "label": "Diet plan", "type": "select", "default": "balanced", "options": [
             {"value": "balanced", "label": "Balanced (30/40/30)"},
             {"value": "lowcarb", "label": "Low carb (30/25/45)"},
             {"value": "highprotein", "label": "High protein (40/35/25)"},
             {"value": "keto", "label": "Keto (25/5/70)"}]}],
        ["tdee-calorie-calculator", "protein-intake-calculator", "weight-loss-calculator"],
        _content(
            ["Macros are set as percentages of calories. Protein and carbohydrate have 4 kcal per gram, fat has 9."],
            "Grams = calories x share / kcal per gram (4 for protein and carbs, 9 for fat)",
            ["Enter your daily calorie target.", "Pick a diet plan.", "Read your daily grams of each macro."],
            [{"q": "Do macros matter more than calories?", "a": "Calories drive weight change; macros shape body composition, energy and satiety."}],
        ),
        ["Four diet plans", "Grams and calories", "Pie chart"],
    ),
    _schema(
        "weight-loss-timeline-simulator", "weight-loss-timeline", "Weight Loss Timeline Simulator",
        "Simulate week-by-week weight change as your TDEE falls with the weight you lose.",
        "weight loss simulator, timeline, calorie deficit, projected weight",
        [_gender_input(), _age_input(), _units_input(), _weight_input(), _height_input(), _activity_input(),
         {"id": "intake", "label": "Daily calorie intake", "type": "number", "default": 1800, "unit": "kcal", "min": 800, "max": 5000, "step": 50, "slider": True},
         {"id": "weeks", "label": "Weeks to simulate", "type": "number", "default": 26, "unit": "weeks", "min": 4, "max": 104, "step": 1}],
        ["weight-loss-calculator", "tdee-calorie-calculator", "bmr-calculator"],
        _content(
            ["Each week the simulator recomputes your BMR and TDEE from the new weight, so weight loss slows over time."],
            "Weight change (kg) = (TDEE - intake) x 7 / 7700",
            ["Enter your details and daily intake.", "Set how many weeks to project.", "Watch the weight curve flatten."],
            [{"q": "Why does loss slow down?", "a": "A lighter body burns fewer calories, so the same intake creates a smaller deficit."}],
        ),
        ["Dynamic TDEE", "Weekly chart", "Projection table"],
    ),
    _schema(
        "lean-body-mass-calculator", "lean-body-mass", "Lean Body Mass Calculator",
        "Calculate lean body mass and fat mass from weight and body fat, with the Boer formula.",
        "lean body mass calculator, lbm, fat mass, boer formula",
        [_gender_input(), _units_input(), _weight_input(), _height_input(),
         {"id": "body_fat", "label": "Body fat", "type": "number", "default": 20, "unit": "%", "min": 2, "max": 70, "step": 0.5, "slider": True}],
        ["body-fat-calculator", "bmi-calculator", "ideal-weight-calculator"],
        _content(
            ["Lean body mass is everything that is not fat: muscle, bone, organs and water."],
            "Lean mass = weight x (1 - body fat / 100)",
            ["Enter your weight and body fat percentage.", "Read lean and fat mass.", "Compare with the Boer height-based estimate."],
            [{"q": "Why track lean mass?", "a": "It shows whether weight change comes from fat or muscle, especially on a diet."}],
        ),
        ["Lean and fat mass", "Boer formula", "Lean mass index"],
    ),
    _schema(
        "body-surface-area-calculator", "body-surface-area", "Body Surface Area Calculator",
        "Calculate BSA in square metres using the Mosteller, Du Bois and Haycock formulas.",
        "body surface area calculator, bsa, mosteller, dubois, haycock",
        [_units_input(), _weight_input(), _height_input()],
        ["bmi-calculator", "lean-body-mass-calculator"],
        _content(
            ["Body surface area is used for dosing some drugs and estimating burn extent."],
            "Mosteller: BSA = sqrt(height (cm) x weight (kg) / 3600)",
            ["Enter height and weight.", "Compare the three formulas.", "Use BSA in m2."],
            [{"q": "Which BSA formula is standard?", "a": "Mosteller is the most common because it is simple and accurate."}],
        ),
        ["Three formulas", "Square metres", "Metric and imperial"],
    ),
    _schema(
        "one-rep-max-calculator", "one-rep-max", "One Rep Max Calculator",
        "Estimate your one-rep max from a set and plan training percentages.",
        "one rep max calculator, 1rm, epley, brzycki, strength",
        [{"id": "weight", "label": "Weight lifted", "type": "number", "default": 60, "unit": "kg", "min": 1, "max": 500, "step": 2.5, "slider": True},
         {"id": "reps", "label": "Reps completed", "type": "number", "default": 5, "unit": "reps", "min": 1, "max": 20, "step": 1, "slider": True}],
        ["calories-burned-calculator", "protein-intake-calculator"],
        _content(
            ["One-rep-max formulas extrapolate from a lighter set to the maximum weight you could lift once."],
            "Epley: 1RM = weight x (1 + reps / 30)",
            ["Enter the weight and the reps you completed.", "Read the average 1RM.", "Use the percentage table to set working weights."],
            [{"q": "How many reps should I use?", "a": "Two to six reps give the most accurate estimate; the formulas drift at high rep counts."}],
        ),
        ["Four formulas averaged", "Training percentages", "Rep targets"],
    ),
    _schema(
        "running-pace-calculator", "running-pace", "Running Pace Calculator",
        "Turn a run time and distance into pace per kilometre and mile, with even splits.",
        "running pace calculator, pace per km, split times, marathon pace",
        [{"id": "distance", "label": "Distance", "type": "number", "default": 5, "unit": "km", "min": 0.1, "max": 200, "step": 0.1, "slider": True},
         {"id": "distance_unit", "label": "Distance unit", "type": "radio", "default": "km", "options": ["km", "mi"]},
         {"id": "hours", "label": "Hours", "type": "number", "default": 0, "unit": "h", "min": 0, "max": 48, "step": 1},
         {"id": "minutes", "label": "Minutes", "type": "number", "default": 25, "unit": "min", "min": 0, "max": 59, "step": 1},
         {"id": "seconds", "label": "Seconds", "type": "number", "default": 0, "unit": "s", "min": 0, "max": 59, "step": 1}],
        ["heart-rate-zone-calculator", "calories-burned-calculator"],
        _content(
            ["Pace is total time divided by distance; speed is distance divided by time."],
            "Pace = total time / distance",
            ["Enter your distance and finish time.", "Read pace in minutes per km and per mile.", "Check the cumulative split table."],
            [{"q": "How do I convert pace to speed?", "a": "Speed (km/h) = 60 / pace in minutes per km."}],
        ),
        ["Pace per km and mile", "Speed in km/h and mph", "Split table"],
    ),
    _schema(
        "pregnancy-weight-gain-calculator", "pregnancy-weight-gain", "Pregnancy Weight Gain Calculator",
        "See the recommended weight-gain range for your stage of pregnancy based on pre-pregnancy BMI.",
        "pregnancy weight gain calculator, iom guidelines, pregnancy bmi",
        [_units_input(), _weight_input(60, "pre_weight"), _height_input(),
         {"id": "week", "label": "Current week", "type": "number", "default": 20, "unit": "weeks", "min": 1, "max": 42, "step": 1, "slider": True}],
        ["pregnancy-due-date-calculator", "pregnancy-week-by-week", "bmi-calculator"],
        _content(
            ["The Institute of Medicine recommends total weight gain from pre-pregnancy BMI, with slower gain in the first trimester."],
            "Recommended gain = BMI category range, e.g. 11.5-16 kg for normal BMI",
            ["Enter your pre-pregnancy weight and height.", "Set your current week.", "Compare your gain with the recommended range."],
            [{"q": "Should I eat for two?", "a": "No. Most women need only about 340 extra calories a day in the second trimester."}],
        ),
        ["IOM guidelines", "Week-specific range", "Metric and imperial"],
    ),
    _schema(
        "egfr-calculator", "egfr", "eGFR Calculator (CKD-EPI 2021)",
        "Estimate kidney function with the race-free CKD-EPI 2021 creatinine equation.",
        "egfr calculator, kidney function, ckd-epi 2021, gfr",
        [_age_input(40), _gender_input(),
         {"id": "creatinine", "label": "Serum creatinine", "type": "number", "default": 1.0, "unit": "", "min": 0.1, "max": 20, "step": 0.01},
         {"id": "creatinine_unit", "label": "Creatinine unit", "type": "radio", "default": "mgdl", "options": [{"value": "mgdl", "label": "mg/dL"}, {"value": "umol", "label": "umol/L"}]}],
        ["bmi-calculator", "blood-pressure-calculator"],
        _content(
            ["eGFR estimates how well the kidneys filter waste and is used to stage chronic kidney disease."],
            "eGFR = 142 x min(Scr/k, 1)^a x max(Scr/k, 1)^-1.200 x 0.9938^age x 1.012 (if female)",
            ["Enter age, sex and serum creatinine.", "Pick the creatinine unit.", "Read the eGFR and CKD stage."],
            [{"q": "What is a normal eGFR?", "a": "Above 90 is normal; below 60 for three months or more suggests chronic kidney disease."}],
        ),
        ["CKD-EPI 2021", "Race-free", "KDIGO staging"],
    ),
    _schema(
        "cholesterol-ratio-calculator", "cholesterol-ratio", "Cholesterol Ratio Calculator",
        "Calculate total/HDL, LDL/HDL and triglyceride/HDL ratios and interpret cardiac risk.",
        "cholesterol ratio calculator, tc hdl, ldl hdl, cardiac risk",
        [{"id": "total", "label": "Total cholesterol", "type": "number", "default": 180, "unit": "mg/dL", "min": 50, "max": 500, "step": 1, "slider": True},
         {"id": "hdl", "label": "HDL cholesterol", "type": "number", "default": 50, "unit": "mg/dL", "min": 10, "max": 150, "step": 1, "slider": True},
         {"id": "ldl", "label": "LDL cholesterol", "type": "number", "default": 110, "unit": "mg/dL", "min": 20, "max": 400, "step": 1, "slider": True},
         {"id": "triglycerides", "label": "Triglycerides", "type": "number", "default": 120, "unit": "mg/dL", "min": 20, "max": 1000, "step": 1, "slider": True}],
        ["blood-pressure-calculator", "bmi-calculator"],
        _content(
            ["Cholesterol ratios compare protective HDL with total, LDL and triglyceride levels."],
            "TC/HDL = total cholesterol / HDL cholesterol",
            ["Enter your lipid panel numbers.", "Read the three ratios.", "Compare with the risk table."],
            [{"q": "What is a good TC/HDL ratio?", "a": "Below 3.5 is considered low risk for most adults."}],
        ),
        ["Three ratios", "Non-HDL cholesterol", "Risk table"],
    ),
    _schema(
        "smoking-cost-calculator", "smoking-cost", "Smoking Cost Calculator",
        "See the money and life you lose to smoking over any number of years.",
        "smoking cost calculator, cost of smoking, quit smoking, life lost",
        [{"id": "packs_per_day", "label": "Packs per day", "type": "number", "default": 1, "unit": "packs", "min": 0.1, "max": 10, "step": 0.1, "slider": True},
         {"id": "price_per_pack", "label": "Price per pack", "type": "number", "default": 350, "unit": "", "min": 1, "max": 10000, "step": 5},
         {"id": "years", "label": "Years smoking", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 70, "step": 1, "slider": True},
         {"id": "cigarettes_per_pack", "label": "Cigarettes per pack", "type": "number", "default": 20, "unit": "", "min": 1, "max": 30, "step": 1},
         {"id": "currency", "label": "Currency", "type": "radio", "default": "INR", "options": ["INR", "USD"]}],
        ["blood-pressure-calculator", "calories-burned-calculator"],
        _content(
            ["Smoking costs money every day and shortens life by an estimated eleven minutes per cigarette."],
            "Total cost = packs/day x price x 365 x years",
            ["Enter your habit and the local pack price.", "Set how long you have smoked.", "Change the currency if needed."],
            [{"q": "How does quitting help?", "a": "Risk of heart disease starts falling within a year of quitting, and lung function improves."}],
        ),
        ["Money spent", "Cigarettes smoked", "Estimated life lost"],
    ),
    _schema(
        "blood-alcohol-calculator", "blood-alcohol", "Blood Alcohol Calculator",
        "Estimate blood alcohol concentration with the Widmark formula and time to sober up.",
        "blood alcohol calculator, bac, widmark, drink driving",
        [_gender_input(), _units_input(), _weight_input(),
         {"id": "drinks", "label": "Standard drinks", "type": "number", "default": 2, "unit": "drinks", "min": 1, "max": 30, "step": 1, "slider": True},
         {"id": "volume", "label": "Volume per drink", "type": "number", "default": 330, "unit": "ml", "min": 30, "max": 1000, "step": 10},
         {"id": "abv", "label": "Alcohol by volume", "type": "number", "default": 5, "unit": "%", "min": 0.5, "max": 60, "step": 0.5},
         {"id": "hours", "label": "Hours since first drink", "type": "number", "default": 1, "unit": "hours", "min": 0, "max": 24, "step": 0.5}],
        ["bmi-calculator", "calories-burned-calculator"],
        _content(
            ["The Widmark formula estimates BAC from the alcohol consumed, body weight, sex and elapsed time."],
            "BAC% = alcohol (g) / (weight x r) x 100 - 0.015 x hours",
            ["Enter your weight, sex and drinks.", "Set the volume and strength of each drink.", "Add the hours since you started."],
            [{"q": "Can I drive?", "a": "Never use a calculator to decide. Any alcohol can impair driving; arrange another way home."}],
        ),
        ["Widmark formula", "Time to sober", "Legal-limit context"],
    ),
    _schema(
        "sleep-debt-calculator", "sleep-debt", "Sleep Debt Calculator",
        "Measure the sleep you have lost over a period and how long it takes to recover.",
        "sleep debt calculator, sleep deprivation, recovery sleep",
        [{"id": "sleep", "label": "Average sleep per night", "type": "number", "default": 6.5, "unit": "hours", "min": 3, "max": 12, "step": 0.25, "slider": True},
         {"id": "required", "label": "Sleep you need", "type": "number", "default": 8, "unit": "hours", "min": 5, "max": 12, "step": 0.25},
         {"id": "days", "label": "Days", "type": "number", "default": 7, "unit": "days", "min": 1, "max": 60, "step": 1, "slider": True}],
        ["sleep-calculator", "bmr-calculator"],
        _content(
            ["Sleep debt is the gap between the sleep you need and the sleep you actually get, accumulated over time."],
            "Sleep debt = (required sleep - actual sleep) x days",
            ["Enter your average night and your target.", "Choose the number of days.", "See the debt and recovery time."],
            [{"q": "Can I catch up at the weekend?", "a": "Partly, but consistent sleep is better than large weekend recoveries."}],
        ),
        ["Accumulated debt", "Recovery estimate", "Daily build-up"],
    ),
    _schema(
        "child-growth-chart", "child-growth", "Child Growth Chart Calculator",
        "Estimate weight-for-age and height-for-age percentiles for children aged 0-5 against WHO reference data.",
        "child growth chart, who percentile, weight for age, height for age",
        [_gender_input(),
         {"id": "age_months", "label": "Age", "type": "number", "default": 24, "unit": "months", "min": 0, "max": 60, "step": 1, "slider": True},
         {"id": "weight", "label": "Weight", "type": "number", "default": 12, "unit": "kg", "min": 1, "max": 40, "step": 0.1, "slider": True},
         {"id": "height", "label": "Height", "type": "number", "default": 85, "unit": "cm", "min": 30, "max": 130, "step": 0.5, "slider": True}],
        ["vaccination-schedule", "bmi-calculator"],
        _content(
            ["Growth percentiles compare a child with the WHO reference population of the same age and sex."],
            "Z-score = (measurement - median) / standard deviation",
            ["Enter your child's age in months, weight and height.", "Read the percentiles and z-scores.", "Track changes over time rather than a single reading."],
            [{"q": "What percentile is normal?", "a": "Any percentile from 3 to 97 can be healthy if growth is steady along the curve."}],
        ),
        ["WHO reference", "Weight and height percentiles", "Z-scores"],
    ),
    _schema(
        "vaccination-schedule", "vaccination", "Vaccination Schedule Calculator",
        "Generate an immunisation schedule with due dates from a child's date of birth.",
        "vaccination schedule calculator, immunisation, baby vaccines, due dates",
        [{"id": "dob", "label": "Date of birth", "type": "date", "default": "2026-06-01"}],
        ["child-growth-chart", "pregnancy-week-by-week"],
        _content(
            ["The schedule lists recommended vaccines at fixed ages from birth, with each due date calculated from the date of birth."],
            "Due date = date of birth + recommended age offset",
            ["Enter the child's date of birth.", "Review each due date and vaccine.", "Mark doses as they are given."],
            [{"q": "Can vaccines be delayed?", "a": "Minor delays are usually fine, but follow your paediatrician's catch-up guidance."}],
        ),
        ["Due dates from DOB", "IAP/WHO style schedule", "Upcoming dose count"],
    ),
    _schema(
        "diabetes-diet-planner", "diabetes-diet", "Diabetes Diet Planner",
        "Build a daily meal plan with calorie and macro targets for diabetes-friendly eating.",
        "diabetes diet planner, diabetic meal plan, carb counting, calorie target",
        [_gender_input(), _age_input(45), _units_input(), _weight_input(), _height_input(), _activity_input("sedentary"),
         {"id": "diet", "label": "Carb level", "type": "select", "default": "balanced", "options": [
             {"value": "balanced", "label": "Balanced"}, {"value": "lowcarb", "label": "Low carb"}, {"value": "highcarb", "label": "Higher carb"}]}],
        ["hba1c-calculator", "macro-calculator", "bmi-calculator"],
        _content(
            ["The planner estimates your calorie needs and splits them into meals with a controlled carbohydrate load."],
            "Meal calories = daily target x meal share",
            ["Enter your details and activity level.", "Choose a carb level.", "Use the meal table to plan portions."],
            [{"q": "How many carbs should I eat?", "a": "Many people with diabetes aim for 45-60 g of carbohydrate per meal, but your target may differ."}],
        ),
        ["Calorie estimate", "Meal-by-meal macros", "Carb-controlled"],
    ),
    _schema(
        "pregnancy-week-by-week", "pregnancy-week", "Pregnancy Week by Week",
        "Track your pregnancy week by week with size comparisons and development milestones.",
        "pregnancy week by week, fetal development, pregnancy timeline, trimester",
        [{"id": "lmp", "label": "First day of last period", "type": "date", "default": "2026-09-01"},
         {"id": "cycle", "label": "Cycle length", "type": "number", "default": 28, "unit": "days", "min": 20, "max": 45, "step": 1}],
        ["pregnancy-due-date-calculator", "pregnancy-weight-gain-calculator", "ovulation-calculator"],
        _content(
            ["Gestational age counts from the last menstrual period, so week one begins about two weeks before conception."],
            "Gestational age = today - LMP (adjusted for cycle length)",
            ["Enter the first day of your last period.", "Adjust the cycle length if needed.", "Follow the weekly development table."],
            [{"q": "When does each trimester start?", "a": "The first trimester runs to week 13, the second to week 27 and the third to birth."}],
        ),
        ["Current week and trimester", "Size comparisons", "Development milestones"],
    ),
]
