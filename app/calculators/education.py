"""Education & exam calculators: CGPA/GPA, marks, grades, attendance, ranks and MBA/loan math."""
import math

from ..engine import format as f
from ..engine.finance import emi, amortization


# --------------------------------------------------------------------------- #
# shared helpers
# --------------------------------------------------------------------------- #
def _parse_floats(text):
    """Parse a comma / semicolon separated string into a list of floats."""
    out = []
    for part in str(text or "").replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(float(part))
        except ValueError:
            continue
    return out


def _parse_words(text):
    """Parse a comma / semicolon / newline separated string into a list of words."""
    out = []
    for part in str(text or "").replace(";", ",").replace("\n", ",").split(","):
        part = part.strip()
        if part:
            out.append(part)
    return out


def _grade_band(pct):
    if pct >= 90:
        return ("A+", "Outstanding")
    if pct >= 80:
        return ("A", "Excellent")
    if pct >= 70:
        return ("B+", "Very Good")
    if pct >= 60:
        return ("B", "Good")
    if pct >= 50:
        return ("C", "Average")
    if pct >= 40:
        return ("D", "Pass")
    return ("F", "Fail")


def _gpa4(pct):
    if pct >= 90:
        return 4.0
    if pct >= 85:
        return 3.7
    if pct >= 80:
        return 3.3
    if pct >= 75:
        return 3.0
    if pct >= 70:
        return 2.7
    if pct >= 65:
        return 2.3
    if pct >= 60:
        return 2.0
    if pct >= 55:
        return 1.7
    if pct >= 50:
        return 1.3
    if pct >= 40:
        return 1.0
    return 0.0


def _interp(curve, x):
    """Piecewise-linear interpolation over [(x0, y0), ...] sorted by x."""
    if x <= curve[0][0]:
        return curve[0][1]
    if x >= curve[-1][0]:
        return curve[-1][1]
    for i in range(1, len(curve)):
        x0, y0 = curve[i - 1]
        x1, y1 = curve[i]
        if x <= x1:
            if x1 == x0:
                return y1
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return curve[-1][1]


def _hhmm(hour_float):
    h = int(hour_float)
    m = int(round((hour_float - h) * 60))
    return "{:02d}:{:02d}".format(h % 24, m)


# --------------------------------------------------------------------------- #
# CGPA -> percentage
# --------------------------------------------------------------------------- #
def cgpa_to_percentage(inputs, schema):
    cgpa = f.numval(inputs.get("cgpa"), 8.0)
    method = inputs.get("method", "cbse")
    if method == "nine_five":
        pct = cgpa * 9.5
        meth_txt = "CGPA × 9.5"
    elif method == "simple":
        pct = cgpa * 10
        meth_txt = "CGPA × 10"
    else:
        pct = (cgpa - 0.75) * 10
        meth_txt = "(CGPA − 0.75) × 10"
    pct = max(0.0, min(pct, 100.0))
    grade, remark = _grade_band(pct)

    grid = [6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0]
    rows = []
    for c in grid:
        rows.append([
            "{:.1f}".format(c),
            f.pct(max(0.0, (c - 0.75) * 10), 2),
            f.pct(c * 10, 2),
            f.pct(c * 9.5, 2),
        ])
    return {
        "summary": f.summary("Equivalent percentage", pct, "CGPA {} · deal as {}".format(f.num(cgpa, 2), meth_txt), "INR", "percent"),
        "cards": [
            f.card("CGPA", cgpa, "on a 10-point scale", "INR", "num"),
            f.card("Percentage", pct, meth_txt, "INR", "percent"),
            f.card("Grade", grade, remark, "INR", "text"),
            f.card("4.0 GPA equivalent", _gpa4(pct), "approx US scale", "INR", "num"),
        ],
        "chart": f.chart("bar", ["{:.1f}".format(c) for c in grid],
                         [{"label": "CBSE (CGPA−0.75)×10", "data": [round(max(0.0, (c - 0.75) * 10), 2) for c in grid]},
                          {"label": "×10", "data": [round(c * 10, 2) for c in grid]},
                          {"label": "×9.5", "data": [round(c * 9.5, 2) for c in grid]}]),
        "tables": {"scale": f.table(["CGPA", "CBSE (CGPA−0.75)×10", "×10", "×9.5"], rows, "CGPA to percentage conversion table")},
        "note": "Conversion rules differ by university. Always check your institution's official formula before quoting a percentage.",
    }


# --------------------------------------------------------------------------- #
# marks -> percentage
# --------------------------------------------------------------------------- #
def marks_percentage(inputs, schema):
    obtained = f.numval(inputs.get("obtained"), 425)
    total = f.numval(inputs.get("total"), 500)
    pass_marks = f.numval(inputs.get("pass_marks"), 33)
    pct = (obtained / total * 100.0) if total else 0.0
    pct = max(0.0, min(pct, 100.0))
    grade, remark = _grade_band(pct)
    passed = pct >= pass_marks
    distinction = pct >= 75

    bands = [
        ["90–100", "A+", "Outstanding"],
        ["80–89", "A", "Excellent"],
        ["70–79", "B+", "Very Good"],
        ["60–69", "B", "Good"],
        ["50–59", "C", "Average"],
        ["40–49", "D", "Pass"],
        ["Below 40", "F", "Fail"],
    ]
    return {
        "summary": f.summary("Percentage", pct, "{} out of {}".format(f.num(obtained, 0), f.num(total, 0)), "INR", "percent"),
        "cards": [
            f.card("Marks obtained", obtained, "of {}".format(f.num(total, 0)), "INR", "num"),
            f.card("Grade", grade, remark, "INR", "text"),
            f.card("Result", "Pass" if passed else "Fail", "pass mark {}%".format(f.num(pass_marks, 0)), "INR", "text"),
            f.card("Distinction", "Yes" if distinction else "No", "75% and above", "INR", "text"),
        ],
        "stats": [
            f.stat("Marks needed for 90%", f.num(total * 0.9, 0), "topper range"),
            f.stat("Marks needed to pass", f.num(math.ceil(total * pass_marks / 100.0), 0), "at {}%".format(f.num(pass_marks, 0))),
        ],
        "tables": {"grades": f.table(["Percentage", "Grade", "Remark"], bands, "Grading scale")},
    }


# --------------------------------------------------------------------------- #
# GPA (weighted)
# --------------------------------------------------------------------------- #
def gpa(inputs, schema):
    grades = _parse_floats(inputs.get("grades"))
    credits = _parse_floats(inputs.get("credits"))
    scale = f.numval(inputs.get("scale"), 10)
    if not grades:
        grades = [9.0, 8.0, 7.0, 8.0, 9.0]
    if not credits or len(credits) != len(grades):
        credits = [4.0] * len(grades)

    n = min(len(grades), len(credits))
    total_credit = sum(credits[:n]) or 1.0
    weighted = sum(grades[i] * credits[i] for i in range(n)) / total_credit
    simple = sum(grades[:n]) / n if n else 0.0
    pct = weighted / scale * 100.0 if scale else 0.0

    rows = []
    for i in range(n):
        rows.append([str(i + 1), "{:.1f}".format(grades[i]), "{:.1f}".format(credits[i]),
                     "{:.2f}".format(grades[i] * credits[i])])
    rows.append(["Total", "", "{:.1f}".format(sum(credits[:n])), "{:.2f}".format(sum(grades[i] * credits[i] for i in range(n)))])

    grade, remark = _grade_band(pct)
    return {
        "summary": f.summary("Weighted GPA", weighted, "{} subjects · scale {}".format(n, f.num(scale, 0)), "INR", "num"),
        "cards": [
            f.card("Weighted GPA", weighted, "credit weighted", "INR", "num"),
            f.card("Simple average", simple, "unweighted", "INR", "num"),
            f.card("Percentage equivalent", pct, "on a {} scale".format(f.num(scale, 0)), "INR", "percent"),
            f.card("Grade", grade, remark, "INR", "text"),
        ],
        "stats": [f.stat("Total credits", f.num(sum(credits[:n]), 1))],
        "tables": {"breakup": f.table(["Subject", "Grade point", "Credits", "Grade × credits"], rows, "Subject-wise calculation")},
    }


# --------------------------------------------------------------------------- #
# grade calculator
# --------------------------------------------------------------------------- #
def grade_calculator(inputs, schema):
    score = f.numval(inputs.get("score"), 78)
    scheme = inputs.get("scheme", "cbse")
    pct = max(0.0, min(score, 100.0))
    letter, remark = _grade_band(pct)
    gpa4 = _gpa4(pct)
    cgpa10 = pct / 10.0
    if scheme == "us4":
        headline = "{:.2f}".format(gpa4)
        headline_label = "US GPA (4.0 scale)"
    elif scheme == "india10":
        headline = "{:.2f}".format(cgpa10)
        headline_label = "GPA (10-point scale)"
    else:
        headline = letter
        headline_label = "Letter grade"

    bands = [
        ["90–100", "A+", "4.0", "10.0", "Outstanding"],
        ["80–89", "A", "3.3–3.7", "8.0–8.9", "Excellent"],
        ["70–79", "B+", "2.7–3.0", "7.0–7.9", "Very Good"],
        ["60–69", "B", "2.0–2.3", "6.0–6.9", "Good"],
        ["50–59", "C", "1.3–1.7", "5.0–5.9", "Average"],
        ["40–49", "D", "1.0", "4.0–4.9", "Pass"],
        ["Below 40", "F", "0.0", "Below 4.0", "Fail"],
    ]
    return {
        "summary": f.summary(headline_label, headline, "for a score of {}".format(f.num(pct, 2)), "INR", "text"),
        "cards": [
            f.card("Letter grade", letter, remark, "INR", "text"),
            f.card("Percentage", pct, "", "INR", "percent"),
            f.card("US GPA (4.0)", gpa4, "", "INR", "num"),
            f.card("GPA (10-point)", cgpa10, "", "INR", "num"),
        ],
        "tables": {"scale": f.table(["Percentage", "Grade", "GPA (4.0)", "GPA (10)", "Remark"], bands, "Grade conversion chart")},
    }


# --------------------------------------------------------------------------- #
# attendance
# --------------------------------------------------------------------------- #
def attendance(inputs, schema):
    attended = f.numval(inputs.get("attended"), 68)
    total = f.numval(inputs.get("total"), 90)
    required = f.numval(inputs.get("required"), 75)

    pct = (attended / total * 100.0) if total else 0.0
    status = "Safe" if pct >= required else "Short"
    r = required / 100.0

    # classes that must be attended in a row to reach the required percentage
    if r >= 1.0:
        need = 0 if pct >= 100 else None
    elif pct >= required:
        need = 0
    else:
        need = math.ceil((r * total - attended) / (1 - r)) if (1 - r) > 0 else None
    # classes that can still be missed while staying at/above the requirement
    if r <= 0 or attended <= 0:
        can_miss = None
    else:
        can_miss = math.floor(attended / r - total)
        if can_miss < 0:
            can_miss = 0

    if need == 0:
        status_sub = "above the {}% requirement".format(f.num(required, 0))
    elif need is None:
        status_sub = "cannot reach {}% by attending classes".format(f.num(required, 0))
    else:
        status_sub = "attend {} more classes in a row".format(need)

    return {
        "summary": f.summary("Attendance", pct, "{} of {} classes · target {}%".format(f.num(attended, 0), f.num(total, 0), f.num(required, 0)), "INR", "percent"),
        "cards": [
            f.card("Classes attended", attended, "of {}".format(f.num(total, 0)), "INR", "int"),
            f.card("Status", status, status_sub, "INR", "text"),
            f.card("Classes to attend", "0" if need == 0 else (need if need is not None else "—"), "to reach {}%".format(f.num(required, 0)), "INR", "int"),
            f.card("Classes you can miss", "—" if can_miss is None else can_miss, "and stay ≥ {}%".format(f.num(required, 0)), "INR", "int"),
        ],
        "stats": [
            f.stat("Classes attended so far", f.num(attended, 0)),
            f.stat("Classes missed", f.num(max(total - attended, 0), 0)),
        ],
        "table_note": "If attendance is already below target, the shortfall grows fastest just before exams — clear it early.",
        "tables": {
            "target": f.table(
                ["Target %", "Classes to attend", "Classes you can miss"],
                [[f.pct(t, 0),
                  "0" if (pct >= t) else str(math.ceil((t / 100.0 * total - attended) / (1 - t / 100.0))) if t < 100 else "—",
                  str(max(0, math.floor(attended / (t / 100.0) - total))) if t > 0 else "—"]
                 for t in [65, 70, 75, 80, 85, 90]],
                "Attendance requirement planner",
            )
        },
    }


# --------------------------------------------------------------------------- #
# JEE / NEET rank predictor
# --------------------------------------------------------------------------- #
def jee_neet_rank(inputs, schema):
    exam = inputs.get("exam", "jee-main")
    percentile = f.numval(inputs.get("percentile"), 95)
    category = inputs.get("category", "general")
    candidates = f.numval(inputs.get("candidates"), 1200000)
    percentile = max(0.0, min(percentile, 100.0))

    exam_info = {
        "jee-main": {"name": "JEE Main", "candidates": 1200000, "fraction": 0.35},
        "jee-advanced": {"name": "JEE Advanced", "candidates": 250000, "fraction": 0.30},
        "neet-ug": {"name": "NEET UG", "candidates": 2400000, "fraction": 0.40},
    }
    info = exam_info.get(exam, exam_info["jee-main"])
    cat_fraction = {"general": 1.0, "ews": 0.10, "obc": 0.27, "sc": 0.15, "st": 0.075}.get(category, 1.0)

    rank = (100.0 - percentile) / 100.0 * candidates if percentile < 100 else 1
    rank = max(1, int(round(rank)))
    cat_rank = max(1, int(round(rank * cat_fraction))) if cat_fraction < 1 else rank

    if percentile >= 99.5:
        chance = "Top institutes (IIT / AIIMS / top NIT & GMC) in range"
    elif percentile >= 99:
        chance = "Good NIT / IIIT / top state government college range"
    elif percentile >= 95:
        chance = "State-level government colleges likely"
    elif percentile >= 85:
        chance = "Private / deemed universities likely"
    else:
        chance = "Consider state counselling and private options"

    rows = []
    for p in [99.9, 99.5, 99, 98, 95, 90, 85, 75, 50]:
        pr = max(1, int(round((100.0 - p) / 100.0 * candidates)))
        rows.append([f.pct(p, 1), f.int_(pr), f.int_(max(1, int(round(pr * cat_fraction))) if cat_fraction < 1 else pr)])

    return {
        "summary": f.summary("Predicted {} rank".format(info["name"]), rank, "at {} percentile · {} candidates".format(f.num(percentile, 2), f.int_(candidates)), "INR", "int"),
        "cards": [
            f.card("Percentile", percentile, "", "INR", "percent"),
            f.card("Predicted rank", rank, "overall", "INR", "int"),
            f.card("Category rank", cat_rank, category.upper(), "INR", "int"),
            f.card("Exam", info["name"], "{} candidates".format(f.int_(candidates)), "INR", "text"),
        ],
        "stats": [f.stat("Estimated college range", chance)],
        "tables": {"ranks": f.table(["Percentile", "Predicted overall rank", "Predicted category rank"], rows, "Rank at common percentiles")},
        "note": "Approximation only: rank ≈ (100 − percentile) ÷ 100 × number of candidates. The actual rank depends on the normalisation, "
                "session difficulty and category data released by the exam authority.",
    }


# --------------------------------------------------------------------------- #
# board result (best of five)
# --------------------------------------------------------------------------- #
def board_result(inputs, schema):
    subject_max = f.numval(inputs.get("subject_max"), 100)
    pass_marks = f.numval(inputs.get("pass_marks"), 33)
    marks = [
        f.numval(inputs.get("s1"), 88),
        f.numval(inputs.get("s2"), 76),
        f.numval(inputs.get("s3"), 92),
        f.numval(inputs.get("s4"), 81),
        f.numval(inputs.get("s5"), 69),
        f.numval(inputs.get("s6"), 0),
    ]
    taken = [(i + 1, m) for i, m in enumerate(marks) if m > 0]
    if not taken:
        taken = [(i + 1, 0) for i in range(5)]
    top5 = sorted([m for _, m in taken], reverse=True)[:5]
    best5_total = sum(top5)
    pct = (best5_total / (5.0 * subject_max) * 100.0) if subject_max else 0.0
    pct = max(0.0, min(pct, 100.0))
    grade, remark = _grade_band(pct)

    rows = []
    for i, m in taken:
        p = (m / subject_max * 100.0) if subject_max else 0.0
        rows.append([
            "Subject {}".format(i), f.num(m, 0), f.pct(p, 1),
            "Pass" if p >= pass_marks else "Fail",
            "{:.1f}".format(p),
        ])
    failing = [r for r in rows if r[3] == "Fail"]
    result = "Pass" if not failing else "Fail ({})".format(", ".join(r[0] for r in failing))

    return {
        "summary": f.summary("Best-of-five percentage", pct, "{} of {}".format(f.num(best5_total, 0), f.num(5 * subject_max, 0)), "INR", "percent"),
        "cards": [
            f.card("Best-of-five total", best5_total, "top 5 subjects", "INR", "num"),
            f.card("Percentage", pct, "", "INR", "percent"),
            f.card("Grade", grade, remark, "INR", "text"),
            f.card("Result", result, "pass mark {}% per subject".format(f.num(pass_marks, 0)), "INR", "text"),
        ],
        "chart": f.chart("bar", ["Subject {}".format(i) for i, _ in taken],
                         [{"label": "Marks", "data": [round(m) for _, m in taken]}],
                         False, "Subject-wise marks"),
        "tables": {"marks": f.table(["Subject", "Marks", "Percentage", "Result", "Per cent"], rows, "Subject-wise result")},
        "note": "Best-of-five counts the five highest subject marks. Some boards require the language and one optional subject to be included.",
    }


# --------------------------------------------------------------------------- #
# study timetable generator
# --------------------------------------------------------------------------- #
def study_timetable(inputs, schema):
    subjects = _parse_words(inputs.get("subjects")) or ["Maths", "Physics", "Chemistry", "Biology", "English"]
    hours = int(max(1, min(f.numval(inputs.get("hours_per_day"), 6), 16)))
    days = int(max(1, min(f.numval(inputs.get("days_per_week"), 7), 7)))
    start = f.numval(inputs.get("start_hour"), 8)
    revision = bool(inputs.get("revision"))

    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    rows = []
    counts = {s: 0 for s in subjects}
    idx = 0
    for d in range(days):
        for h in range(hours):
            slot_start = start + h
            subject = subjects[idx % len(subjects)]
            idx += 1
            if revision and h == hours - 1:
                subject = "Revision / Practice"
            else:
                counts[subject] = counts.get(subject, 0) + 1
            rows.append([
                day_names[d],
                "{}–{}".format(_hhmm(slot_start), _hhmm(slot_start + 1)),
                subject,
                "60 min",
            ])

    summary_rows = []
    for s in subjects:
        c = counts.get(s, 0)
        summary_rows.append([s, str(c), "{} h {} min".format(c, 0)])
    total_hours = days * hours
    avg = total_hours / len(subjects) if subjects else 0
    focus = subjects[0]

    return {
        "summary": f.summary("Weekly study plan", "{} hours".format(total_hours), "{} subjects over {} days".format(len(subjects), days), "INR", "text"),
        "cards": [
            f.card("Study hours / week", total_hours, "{} a day".format(hours), "INR", "int"),
            f.card("Subjects", len(subjects), "", "INR", "int"),
            f.card("Average per subject", avg, "hours / week", "INR", "num"),
            f.card("Focus subject", focus, "most slots", "INR", "text"),
        ],
        "tables": {
            "week": f.table(["Day", "Time", "Subject", "Duration"], rows, "Weekly timetable"),
            "summary": f.table(["Subject", "Slots", "Weekly time"], summary_rows, "Time per subject"),
        },
        "exportTables": ["week", "summary"],
        "note": "Rotate subjects through the week and protect the first slot for your weakest subject. Keep a short break after every 50–60 minutes.",
    }


# --------------------------------------------------------------------------- #
# CAT percentile predictor
# --------------------------------------------------------------------------- #
def cat_percentile(inputs, schema):
    score = f.numval(inputs.get("score"), 120)
    max_score = f.numval(inputs.get("max_score"), 300)
    category = inputs.get("category", "general")
    candidates = f.numval(inputs.get("candidates"), 230000)
    score = max(0.0, min(score, max_score))
    scaled = score / max_score * 100.0 if max_score else 0.0

    curve = [(0, 0), (10, 5), (25, 35), (40, 70), (55, 88), (70, 96), (85, 99), (100, 99.9)]
    percentile = _interp(curve, scaled)
    percentile = max(0.0, min(percentile, 99.99))
    rank = max(1, int(round((100.0 - percentile) / 100.0 * candidates)))
    cat_fraction = {"general": 1.0, "ews": 0.10, "obc": 0.27, "sc": 0.15, "st": 0.075}.get(category, 1.0)
    cat_rank = max(1, int(round(rank * cat_fraction))) if cat_fraction < 1 else rank

    if percentile >= 99.5:
        calls = "Top IIMs and other premier B-schools very likely"
    elif percentile >= 98:
        calls = "New/baby IIMs and top private B-schools likely"
    elif percentile >= 90:
        calls = "Strong private and some IIM calls possible"
    elif percentile >= 80:
        calls = "Private B-schools with good placement records"
    else:
        calls = "Broaden your college list and consider profile weightage"

    rows = []
    for s in [40, 60, 80, 100, 120, 140, 160, 180, 200]:
        sc = s / max_score * 100.0 if max_score else 0.0
        p = _interp(curve, sc)
        rows.append([f.num(s, 0), f.pct(p, 2), f.int_(max(1, int(round((100 - p) / 100 * candidates))))])

    return {
        "summary": f.summary("Predicted CAT percentile", percentile, "for a score of {} / {}".format(f.num(score, 0), f.num(max_score, 0)), "INR", "percent"),
        "cards": [
            f.card("Raw score", score, "of {}".format(f.num(max_score, 0)), "INR", "num"),
            f.card("Percentile", percentile, "", "INR", "percent"),
            f.card("Predicted rank", rank, "overall", "INR", "int"),
            f.card("Category rank", cat_rank, category.upper(), "INR", "int"),
        ],
        "stats": [f.stat("Expected calls", calls)],
        "tables": {"curve": f.table(["Score", "Approx percentile", "Approx rank"], rows, "Score to percentile mapping")},
        "note": "Approximation only: the mapping between CAT score and percentile changes every year with paper difficulty and the candidate pool.",
    }


# --------------------------------------------------------------------------- #
# B-school composite score
# --------------------------------------------------------------------------- #
def bschool_composite(inputs, schema):
    cat_pct = f.numval(inputs.get("cat_percentile"), 90)
    x_pct = f.numval(inputs.get("x_percentage"), 85)
    xii_pct = f.numval(inputs.get("xii_percentage"), 80)
    grad_pct = f.numval(inputs.get("grad_percentage"), 75)
    work_months = f.numval(inputs.get("work_months"), 24)
    profile = inputs.get("profile", "general")

    weights = {
        "iim-a": (0.65, 0.20, 0.15),
        "iim-b": (0.50, 0.20, 0.30),
        "iim-c": (0.60, 0.25, 0.15),
        "general": (0.60, 0.25, 0.15),
    }.get(profile, (0.60, 0.25, 0.15))
    w_cat, w_acad, w_work = weights

    acad = (x_pct + xii_pct + grad_pct) / 3.0
    work_score = min(work_months / 36.0 * 100.0, 100.0)
    composite = w_cat * cat_pct + w_acad * acad + w_work * work_score

    if composite >= 85:
        chance = "Excellent — top IIM shortlist range"
    elif composite >= 75:
        chance = "Strong — good IIM / top private range"
    elif composite >= 65:
        chance = "Competitive — new IIM / top private range"
    elif composite >= 55:
        chance = "Moderate — private B-school range"
    else:
        chance = "Improve CAT and profile to widen options"

    rows = [
        ["CAT percentile", f.num(cat_pct, 2), f.pct(w_cat * 100, 0), f.num(w_cat * cat_pct, 2)],
        ["Academics (average)", f.num(acad, 2), f.pct(w_acad * 100, 0), f.num(w_acad * acad, 2)],
        ["Work experience", f.num(work_months, 0), f.pct(w_work * 100, 0), f.num(w_work * work_score, 2)],
        ["Composite score", "", "100%", f.num(composite, 2)],
    ]
    return {
        "summary": f.summary("Composite score", composite, "weighted on a 0–100 scale ({})".format(profile), "INR", "num"),
        "cards": [
            f.card("Composite score", composite, "out of 100", "INR", "num"),
            f.card("CAT percentile", cat_pct, "{}% weight".format(f.num(w_cat * 100, 0)), "INR", "percent"),
            f.card("Academics", acad, "avg of 10th, 12th, graduation", "INR", "num"),
            f.card("Work experience", work_months, "months", "INR", "int"),
        ],
        "stats": [f.stat("Admission outlook", chance)],
        "chart": f.chart("bar", ["CAT", "Academics", "Work-ex"],
                         [{"label": "Weighted contribution", "data": [round(w_cat * cat_pct, 2), round(w_acad * acad, 2), round(w_work * work_score, 2)]}]),
        "tables": {"breakup": f.table(["Component", "Value", "Weight", "Weighted score"], rows, "Composite score break-up")},
        "note": "Weights are indicative. Every institute uses its own profile, academic normalisation and diversity points — check the official shortlist criteria.",
    }


# --------------------------------------------------------------------------- #
# MBA ROI
# --------------------------------------------------------------------------- #
def mba_roi(inputs, schema):
    cur = "INR"
    total_cost = f.numval(inputs.get("total_cost"), 3000000)
    pre_salary = f.numval(inputs.get("pre_salary"), 800000)
    post_salary = f.numval(inputs.get("post_salary"), 2000000)
    loan_amount = f.numval(inputs.get("loan_amount"), 2500000)
    loan_rate = f.numval(inputs.get("loan_rate"), 10)
    loan_years = max(f.numval(inputs.get("loan_years"), 7), 1)
    study_years = max(f.numval(inputs.get("study_years"), 2), 0)

    opp_cost = pre_salary * study_years
    total_investment = total_cost + opp_cost
    monthly_emi = emi(loan_amount, loan_rate, int(round(loan_years * 12)))
    annual_emi = monthly_emi * 12
    net_post = post_salary - annual_emi
    incremental = post_salary - pre_salary
    payback = total_investment / incremental if incremental > 0 else None
    roi = incremental / total_investment * 100.0 if total_investment else 0.0

    rows = []
    cumulative = -total_investment
    balances = []
    for y in range(1, 11):
        net_gain = incremental  # vs staying at the old job
        cumulative += net_gain
        balances.append(cumulative)
        rows.append([str(y), f.money(incremental, 0, cur), f.money(annual_emi, 0, cur), f.money(cumulative, 0, cur)])

    return {
        "summary": f.summary("Payback period", "{} years".format(f.num(payback, 1)) if payback else "Not recovered",
                             "on an investment of {}".format(f.short(total_investment, cur)), cur, "text"),
        "cards": [
            f.card("Total investment", total_investment, "fees + {}".format(f.short(opp_cost, cur)), cur),
            f.card("Monthly EMI", monthly_emi, "{}% for {} years".format(f.num(loan_rate, 2), f.num(loan_years, 0)), cur),
            f.card("Incremental salary", incremental, "post − pre MBA", cur),
            f.card("Annual ROI", roi, "on total investment", cur, "percent"),
        ],
        "stats": [
            f.stat("Post-MBA salary", f.money(post_salary, 0, cur)),
            f.stat("Income after EMI", f.money(net_post, 0, cur), "per year"),
            f.stat("Opportunity cost", f.money(opp_cost, 0, cur), "{} years forgone".format(f.num(study_years, 0))),
        ],
        "chart": f.chart("line", ["Year {}".format(i) for i in range(1, 11)],
                         [{"label": "Cumulative net gain", "data": [round(b) for b in balances], "fill": True}], True),
        "tables": {"projection": f.table(["Year", "Incremental salary", "Annual EMI", "Cumulative net gain"], rows, "10-year projection")},
        "note": "Simplified model: assumes constant salaries, no bonus/investment returns on the incremental income and an EMI that starts immediately.",
    }


# --------------------------------------------------------------------------- #
# education loan EMI
# --------------------------------------------------------------------------- #
def education_loan_emi(inputs, schema):
    cur = "INR"
    amount = f.numval(inputs.get("amount"), 1500000)
    rate = f.numval(inputs.get("rate"), 9.5)
    years = max(f.numval(inputs.get("years"), 7), 1)
    moratorium = max(f.numval(inputs.get("moratorium"), 12), 0)
    fee_pct = max(f.numval(inputs.get("processing_fee"), 1), 0)

    simple_interest = amount * rate / 100.0 * (moratorium / 12.0)
    principal_after = amount + simple_interest
    months = int(round(years * 12))
    monthly = emi(principal_after, rate, months)
    total_payment = monthly * months
    total_interest = total_payment - principal_after
    fee = amount * fee_pct / 100.0

    schedule = amortization(principal_after, rate, months)
    rows = []
    for r in schedule[:12]:
        rows.append([str(r["period"]), f.money(r["opening"], 0, cur), f.money(r["payment"], 0, cur),
                     f.money(r["interest"], 0, cur), f.money(r["principal"], 0, cur), f.money(r["closing"], 0, cur)])
    yearly = []
    yearly_balances = []
    for y in range(1, int(math.ceil(months / 12.0)) + 1):
        chunk = schedule[(y - 1) * 12: y * 12]
        if not chunk:
            continue
        yearly_balances.append(round(chunk[-1]["closing"]))
        yearly.append([str(y), f.money(sum(x["principal"] for x in chunk), 0, cur),
                       f.money(sum(x["interest"] for x in chunk), 0, cur),
                       f.money(chunk[-1]["closing"], 0, cur)])

    return {
        "summary": f.summary("Monthly EMI", monthly, "{}% for {} years".format(f.num(rate, 2), f.num(years, 0)), cur),
        "cards": [
            f.card("Loan amount", amount, "principal", cur),
            f.card("Interest during moratorium", simple_interest, "{} months simple interest".format(f.num(moratorium, 0)), cur),
            f.card("Total interest", total_interest, "over the tenure", cur),
            f.card("Total payment", total_payment, "principal + interest", cur),
        ],
        "stats": [
            f.stat("Processing fee", f.money(fee, 0, cur), "{}% of loan".format(f.num(fee_pct, 2))),
            f.stat("Amount on which EMI is set", f.money(principal_after, 0, cur), "after moratorium interest"),
            f.stat("Repayment tenure", "{} months".format(months)),
        ],
        "chart": f.chart("line", ["Year {}".format(r[0]) for r in yearly],
                         [{"label": "Closing balance", "data": yearly_balances, "fill": True}], True),
        "tables": {
            "first_year": f.table(["Month", "Opening", "EMI", "Interest", "Principal", "Closing"], rows, "First 12 months"),
            "yearly": f.table(["Year", "Principal paid", "Interest paid", "Closing balance"], yearly, "Year-wise summary"),
        },
        "exportTables": ["yearly", "first_year"],
        "note": "Interest during the moratorium is often simple interest on the disbursed amount. Many lenders capitalise this into the principal before EMI starts.",
    }


# --------------------------------------------------------------------------- #
# placement offer comparison (net of tax)
# --------------------------------------------------------------------------- #
def _new_regime_tax(taxable):
    """Income tax under the new regime (FY 2025-26 slabs), before cess."""
    slabs = [(300000, 0.0), (700000, 0.05), (1000000, 0.10), (1200000, 0.15), (1500000, 0.20), (float("inf"), 0.30)]
    tax = 0.0
    prev = 0.0
    for limit, slab_rate in slabs:
        if taxable > prev:
            tax += (min(taxable, limit) - prev) * slab_rate
            prev = limit
        else:
            break
    if taxable <= 700000:
        tax = 0.0
    return tax


def _net_income(ctc, pf_pct=12.0, basic_pct=40.0, professional_tax=2400.0):
    standard_deduction = 75000.0
    taxable = max(ctc - standard_deduction, 0.0)
    tax = _new_regime_tax(taxable)
    cess = tax * 0.04
    pf = ctc * basic_pct / 100.0 * pf_pct / 100.0
    net = ctc - tax - cess - pf - professional_tax
    return {
        "ctc": ctc, "taxable": taxable, "tax": tax, "cess": cess,
        "pf": pf, "professional_tax": professional_tax, "net": net,
    }


def placement_offer_comparison(inputs, schema):
    cur = "INR"
    ctc1 = f.numval(inputs.get("offer1"), 1200000)
    ctc2 = f.numval(inputs.get("offer2"), 1500000)
    joining = f.numval(inputs.get("joining_bonus"), 0)
    pf_pct = f.numval(inputs.get("pf"), 12)
    basic_pct = f.numval(inputs.get("basic"), 40)

    a = _net_income(ctc1 + joining, pf_pct, basic_pct)
    b = _net_income(ctc2 + joining, pf_pct, basic_pct)
    diff = b["net"] - a["net"]
    pct_diff = diff / a["net"] * 100.0 if a["net"] else 0.0
    better = "Offer 2" if diff > 0 else ("Offer 1" if diff < 0 else "Both equal")

    rows = [
        ["CTC", f.money(a["ctc"], 0, cur), f.money(b["ctc"], 0, cur)],
        ["Less: income tax", f.money(a["tax"] + a["cess"], 0, cur), f.money(b["tax"] + b["cess"], 0, cur)],
        ["Less: employee PF", f.money(a["pf"], 0, cur), f.money(b["pf"], 0, cur)],
        ["Less: professional tax", f.money(a["professional_tax"], 0, cur), f.money(b["professional_tax"], 0, cur)],
        ["Approx net annual", f.money(a["net"], 0, cur), f.money(b["net"], 0, cur)],
        ["Approx monthly in-hand", f.money(a["net"] / 12.0, 0, cur), f.money(b["net"] / 12.0, 0, cur)],
    ]
    return {
        "summary": f.summary("Higher net offer", better, "difference of {} per year".format(f.short(abs(diff), cur)), cur, "text"),
        "cards": [
            f.card("Offer 1 net / year", a["net"], "CTC {}".format(f.short(a["ctc"], cur)), cur),
            f.card("Offer 2 net / year", b["net"], "CTC {}".format(f.short(b["ctc"], cur)), cur),
            f.card("Annual difference", diff, "{} vs Offer 1".format(f.pct(pct_diff, 1)), cur),
            f.card("Monthly difference", diff / 12.0, "in-hand", cur),
        ],
        "chart": f.chart("bar", ["Offer 1", "Offer 2"],
                         [{"label": "CTC", "data": [round(a["ctc"]), round(b["ctc"])]},
                          {"label": "Approx net", "data": [round(a["net"]), round(b["net"])]}], True),
        "tables": {"comparison": f.table(["Component", "Offer 1", "Offer 2"], rows, "Offer comparison")},
        "note": "Tax is estimated under the new regime with a ₹75,000 standard deduction, employee PF on 40% basic and ₹2,400 professional tax. "
                "Actual in-hand depends on the salary structure, regime chosen and exemptions.",
    }


# --------------------------------------------------------------------------- #
ENGINES = {
    "cgpa-to-percentage": cgpa_to_percentage,
    "marks-percentage": marks_percentage,
    "gpa": gpa,
    "grade": grade_calculator,
    "attendance": attendance,
    "jee-neet-rank": jee_neet_rank,
    "board-result": board_result,
    "study-timetable": study_timetable,
    "cat-percentile": cat_percentile,
    "bschool-composite": bschool_composite,
    "mba-roi": mba_roi,
    "education-loan-emi": education_loan_emi,
    "placement-offer-comparison": placement_offer_comparison,
}


SCHEMAS = [
    {
        "slug": "cgpa-to-percentage-calculator", "engine": "cgpa-to-percentage", "category": "education",
        "title": "CGPA to Percentage Calculator",
        "h1": "CGPA to Percentage Calculator",
        "description": "Convert CGPA to percentage using the CBSE formula, the simple ×10 method or the ×9.5 convention.",
        "keywords": "cgpa to percentage, cbse cgpa conversion, cgpa calculator, percentage from cgpa",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["CBSE, ×10 and ×9.5 methods", "Grade and 4.0 GPA equivalent", "Full conversion table"],
        "inputs": [
            {"id": "cgpa", "label": "CGPA (10-point scale)", "type": "number", "default": 8.0, "min": 0, "max": 10, "step": 0.01, "slider": True},
            {"id": "method", "label": "Conversion method", "type": "select", "default": "cbse", "options": [
                {"value": "cbse", "label": "CBSE: (CGPA − 0.75) × 10"},
                {"value": "simple", "label": "Simple: CGPA × 10"},
                {"value": "nine_five", "label": "CBSE (older): CGPA × 9.5"},
            ]},
        ],
        "related": ["gpa-calculator", "marks-percentage-calculator", "grade-calculator", "board-result-calculator"],
        "content": {
            "how_it_works": [
                "Different boards and universities publish different CGPA-to-percentage rules, so this tool lets you switch between the common ones.",
                "CBSE uses (CGPA − 0.75) × 10 for classes IX–X. Many universities simply multiply the CGPA by 10, and an older CBSE convention used 9.5.",
            ],
            "formula": "CBSE percentage = (CGPA − 0.75) × 10    |    Simple percentage = CGPA × 10    |    Older CBSE = CGPA × 9.5",
            "how_to": [
                "Enter your CGPA on a 10-point scale.",
                "Choose the conversion rule your institution follows.",
                "Use the table to cross-check other CGPAs on the same scale.",
            ],
            "faq": [
                {"q": "Why does CBSE subtract 0.75?", "a": "It calibrates the grade-point average to the board's percentage distribution; it is specific to CBSE class IX–X."},
                {"q": "Which formula should I use?", "a": "Use whichever your university states in its academic regulations. When none is given, CGPA × 10 is the common fallback."},
            ],
        },
    },
    {
        "slug": "marks-percentage-calculator", "engine": "marks-percentage", "category": "education",
        "title": "Marks Percentage Calculator",
        "h1": "Marks to Percentage Calculator",
        "description": "Turn marks obtained into a percentage, grade and pass/fail result out of any total.",
        "keywords": "marks percentage calculator, percentage calculator, marks to percent, exam result",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Works for any total marks", "Grade and pass/fail", "Marks needed for 90%"],
        "inputs": [
            {"id": "obtained", "label": "Marks obtained", "type": "number", "default": 425, "min": 0, "max": 100000, "step": 1, "slider": True},
            {"id": "total", "label": "Total marks", "type": "number", "default": 500, "min": 1, "max": 100000, "step": 1, "slider": True},
            {"id": "pass_marks", "label": "Pass percentage", "type": "number", "default": 33, "min": 0, "max": 100, "step": 1, "unit": "percent"},
        ],
        "related": ["cgpa-to-percentage-calculator", "grade-calculator", "board-result-calculator", "gpa-calculator"],
        "content": {
            "how_it_works": ["Percentage is simply marks obtained divided by total marks, multiplied by 100. The grade comes from standard percentage bands."],
            "formula": "Percentage = (Marks obtained ÷ Total marks) × 100",
            "how_to": ["Enter the marks you scored and the maximum marks.", "Set the pass mark percentage for your exam.", "Read the percentage, grade and result."],
            "faq": [
                {"q": "How do I calculate a percentage from CGPA?", "a": "Use the CGPA to percentage calculator — the formula depends on your board."},
                {"q": "Is 75% a distinction?", "a": "Many Indian universities treat 75% and above as distinction or first class with distinction."},
            ],
        },
    },
    {
        "slug": "gpa-calculator", "engine": "gpa", "category": "education",
        "title": "GPA Calculator (Weighted)",
        "h1": "Weighted GPA Calculator",
        "description": "Compute a credit-weighted GPA from grade points and credits, with a subject-wise break-up.",
        "keywords": "gpa calculator, weighted gpa, credit weighted gpa, grade point average",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Credit-weighted average", "Subject-wise table", "Percentage equivalent"],
        "inputs": [
            {"id": "grades", "label": "Grade points (comma separated)", "type": "text", "default": "9,8,7,8,9", "help": "One grade point per subject, e.g. 9,8,7,8,9"},
            {"id": "credits", "label": "Credits (comma separated)", "type": "text", "default": "4,3,3,4,2", "help": "Credits for each subject in the same order."},
            {"id": "scale", "label": "GPA scale", "type": "select", "default": "10", "options": [
                {"value": "10", "label": "10-point"}, {"value": "4", "label": "4-point"}]},
        ],
        "related": ["cgpa-to-percentage-calculator", "grade-calculator", "marks-percentage-calculator", "board-result-calculator"],
        "content": {
            "how_it_works": ["A weighted GPA multiplies each subject's grade point by its credit, adds those up and divides by the total credits."],
            "formula": "GPA = Σ(grade point × credit) ÷ Σ(credit)",
            "how_to": ["Paste your grade points separated by commas.", "Paste the matching credits in the same order.", "Pick your GPA scale."],
            "faq": [
                {"q": "What if I have no credits?", "a": "Leave credits blank and every subject is treated as equal weight (an unweighted average)."},
                {"q": "What is the difference between GPA and CGPA?", "a": "GPA is usually for one term; CGPA is the cumulative average across terms."},
            ],
        },
    },
    {
        "slug": "grade-calculator", "engine": "grade", "category": "education",
        "title": "Grade Calculator (Percentage to Grade)",
        "h1": "Grade Calculator",
        "description": "Convert a percentage score to a letter grade, 4.0 GPA and 10-point GPA.",
        "keywords": "grade calculator, percentage to grade, letter grade, gpa conversion",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Letter grade and remark", "4.0 and 10-point GPA", "Full grading chart"],
        "inputs": [
            {"id": "score", "label": "Percentage score", "type": "number", "default": 78, "min": 0, "max": 100, "step": 0.1, "slider": True, "unit": "percent"},
            {"id": "scheme", "label": "Highlight", "type": "select", "default": "cbse", "options": [
                {"value": "cbse", "label": "Letter grade"},
                {"value": "india10", "label": "10-point GPA"},
                {"value": "us4", "label": "4.0 GPA"},
            ]},
        ],
        "related": ["marks-percentage-calculator", "gpa-calculator", "cgpa-to-percentage-calculator"],
        "content": {
            "how_it_works": ["Percentage bands are mapped to grades. The 4.0 GPA is the common US conversion and the 10-point GPA is percentage divided by 10."],
            "formula": "Letter grade from percentage bands    |    10-point GPA = percentage ÷ 10",
            "how_to": ["Enter your percentage.", "Choose which grade you want highlighted.", "Check the chart for the full scale."],
            "faq": [
                {"q": "Are grading bands the same everywhere?", "a": "No. CBSE, state boards and universities use slightly different cut-offs; the chart here shows a common scale."},
            ],
        },
    },
    {
        "slug": "attendance-calculator", "engine": "attendance", "category": "education",
        "title": "Attendance Calculator",
        "h1": "Attendance Percentage Calculator",
        "description": "Find your attendance percentage, whether you clear the 75% rule, and how many classes you must attend or can miss.",
        "keywords": "attendance calculator, attendance percentage, 75 percent attendance, college attendance",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Clear the 75% rule", "Classes to attend or miss", "Multiple target percentages"],
        "inputs": [
            {"id": "attended", "label": "Classes attended", "type": "number", "default": 68, "min": 0, "max": 100000, "step": 1, "slider": True},
            {"id": "total", "label": "Total classes held", "type": "number", "default": 90, "min": 1, "max": 100000, "step": 1, "slider": True},
            {"id": "required", "label": "Required attendance", "type": "number", "default": 75, "min": 0, "max": 100, "step": 1, "unit": "percent"},
        ],
        "related": ["marks-percentage-calculator", "grade-calculator", "gpa-calculator"],
        "content": {
            "how_it_works": [
                "Attendance percentage is classes attended divided by classes held. To reach a target you need enough future classes to lift the ratio.",
                "Classes to attend = (target × total − attended) ÷ (1 − target). Classes you can miss = floor(attended ÷ target − total).",
            ],
            "formula": "Attendance % = (Attended ÷ Total) × 100",
            "how_to": ["Enter classes attended and total classes held.", "Set the minimum attendance your college requires (usually 75%).", "See how many classes you must attend or can still miss."],
            "faq": [
                {"q": "What is the 75% attendance rule?", "a": "Many Indian colleges require 75% attendance to be allowed to sit for exams. Some relax it for medical reasons."},
                {"q": "Can I calculate attendance for one subject?", "a": "Yes — just enter that subject's attended and total class counts."},
            ],
        },
    },
    {
        "slug": "jee-neet-rank-predictor", "engine": "jee-neet-rank", "category": "education",
        "title": "JEE / NEET Rank Predictor",
        "h1": "JEE & NEET Rank Predictor",
        "description": "Estimate your JEE Main, JEE Advanced or NEET rank from your percentile and the candidate pool.",
        "keywords": "jee rank predictor, neet rank predictor, percentile to rank, jee main rank, neet rank",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["JEE Main, Advanced & NEET", "Category rank estimate", "Likely college range"],
        "inputs": [
            {"id": "exam", "label": "Exam", "type": "select", "default": "jee-main", "options": [
                {"value": "jee-main", "label": "JEE Main"},
                {"value": "jee-advanced", "label": "JEE Advanced"},
                {"value": "neet-ug", "label": "NEET UG"},
            ]},
            {"id": "percentile", "label": "Percentile", "type": "number", "default": 95, "min": 0, "max": 100, "step": 0.01, "slider": True, "unit": "percent"},
            {"id": "candidates", "label": "Total candidates", "type": "number", "default": 1200000, "min": 1, "max": 5000000, "step": 10000},
            {"id": "category", "label": "Category", "type": "select", "default": "general", "options": [
                {"value": "general", "label": "General"},
                {"value": "ews", "label": "EWS"},
                {"value": "obc", "label": "OBC-NCL"},
                {"value": "sc", "label": "SC"},
                {"value": "st", "label": "ST"},
            ]},
        ],
        "related": ["cat-percentile-predictor", "board-result-calculator", "marks-percentage-calculator", "bschool-composite-score-calculator"],
        "content": {
            "how_it_works": [
                "The rank is estimated from your percentile: a percentile of 99 means you are ahead of 99% of candidates.",
                "Rank ≈ (100 − percentile) ÷ 100 × total candidates. Category rank scales the overall rank by the category's share of seats.",
            ],
            "formula": "Rank ≈ (100 − percentile) ÷ 100 × number of candidates",
            "how_to": ["Choose your exam and enter the percentile from your scorecard.", "Adjust the candidate count if the official figure is different.", "See the overall and category rank estimates."],
            "faq": [
                {"q": "How accurate is this predictor?", "a": "It is a first-order approximation. Normalisation across sessions and the exact candidate pool change the true rank."},
                {"q": "How is NEET rank calculated?", "a": "NEET rank is based on the number of candidates scoring more than you, after tie-breaks on subjects."},
            ],
        },
    },
    {
        "slug": "board-result-calculator", "engine": "board-result", "category": "education",
        "title": "Board Result Calculator (Best of Five)",
        "h1": "Board Result Calculator",
        "description": "Calculate your best-of-five board percentage, per-subject grades and pass/fail result.",
        "keywords": "board result calculator, best of five, class 10 result, class 12 percentage",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Best-of-five percentage", "Per-subject pass/fail", "Grade and chart"],
        "inputs": [
            {"id": "s1", "label": "Subject 1 marks", "type": "number", "default": 88, "min": 0, "max": 100, "step": 1},
            {"id": "s2", "label": "Subject 2 marks", "type": "number", "default": 76, "min": 0, "max": 100, "step": 1},
            {"id": "s3", "label": "Subject 3 marks", "type": "number", "default": 92, "min": 0, "max": 100, "step": 1},
            {"id": "s4", "label": "Subject 4 marks", "type": "number", "default": 81, "min": 0, "max": 100, "step": 1},
            {"id": "s5", "label": "Subject 5 marks", "type": "number", "default": 69, "min": 0, "max": 100, "step": 1},
            {"id": "s6", "label": "Subject 6 marks (optional)", "type": "number", "default": 0, "min": 0, "max": 100, "step": 1},
            {"id": "subject_max", "label": "Maximum per subject", "type": "number", "default": 100, "min": 1, "max": 1000, "step": 1},
            {"id": "pass_marks", "label": "Pass percentage per subject", "type": "number", "default": 33, "min": 0, "max": 100, "step": 1, "unit": "percent"},
        ],
        "related": ["marks-percentage-calculator", "cgpa-to-percentage-calculator", "grade-calculator", "gpa-calculator"],
        "content": {
            "how_it_works": [
                "Best-of-five takes your five highest subject scores, adds them and divides by five times the maximum per subject.",
                "A sixth (optional) subject is included only when it helps, since the best five are always chosen.",
            ],
            "formula": "Best-of-five % = (Sum of top 5 subjects ÷ (5 × maximum per subject)) × 100",
            "how_to": ["Enter the marks for each subject.", "Set the maximum marks per subject and the pass mark.", "Read the best-of-five percentage and per-subject result."],
            "faq": [
                {"q": "Which subjects count in best of five?", "a": "The five subjects with the highest marks, subject to the board's requirement that languages and one elective are included."},
                {"q": "What if I have six subjects?", "a": "Enter the sixth mark and it is used only if it improves your top five."},
            ],
        },
    },
    {
        "slug": "study-timetable-generator", "engine": "study-timetable", "category": "education",
        "title": "Study Timetable Generator",
        "h1": "Study Timetable Generator",
        "description": "Build a weekly study plan that distributes your subjects evenly across the days and hours you choose.",
        "keywords": "study timetable generator, study plan, weekly schedule, exam preparation timetable",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Weekly timetable", "Time per subject", "Optional revision slot"],
        "inputs": [
            {"id": "subjects", "label": "Subjects (comma separated)", "type": "text", "default": "Maths,Physics,Chemistry,Biology,English", "help": "e.g. Maths, Physics, Chemistry"},
            {"id": "hours_per_day", "label": "Study hours per day", "type": "number", "default": 6, "min": 1, "max": 16, "step": 1, "slider": True},
            {"id": "days_per_week", "label": "Days per week", "type": "number", "default": 7, "min": 1, "max": 7, "step": 1, "slider": True},
            {"id": "start_hour", "label": "Day starts at (24h)", "type": "number", "default": 8, "min": 4, "max": 20, "step": 1},
            {"id": "revision", "label": "Keep the last slot for revision", "type": "checkbox", "default": True},
        ],
        "related": ["attendance-calculator", "cgpa-to-percentage-calculator", "grade-calculator"],
        "content": {
            "how_it_works": [
                "Subjects are rotated one per hour through the week so each gets roughly equal time.",
                "The last slot of each day can be reserved for revision and practice.",
            ],
            "formula": "Slots per week = hours per day × days per week    |    Slots per subject ≈ slots per week ÷ number of subjects",
            "how_to": ["List your subjects separated by commas.", "Set how many hours you can study each day.", "Generate the plan and export it to Excel or print it."],
            "faq": [
                {"q": "Should every subject get equal time?", "a": "Start equal, then give extra slots to weaker subjects in the following weeks."},
                {"q": "How long should each study session be?", "a": "50–60 minutes with a 5–10 minute break is a sustainable block for most students."},
            ],
        },
    },
    {
        "slug": "cat-percentile-predictor", "engine": "cat-percentile", "category": "education",
        "title": "CAT Percentile Predictor",
        "h1": "CAT Percentile Predictor",
        "description": "Estimate your CAT percentile and rank from your raw score using a simple score-to-percentile curve.",
        "keywords": "cat percentile predictor, cat score to percentile, cat rank predictor, cat result",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Score to percentile curve", "Overall and category rank", "Expected calls"],
        "inputs": [
            {"id": "score", "label": "Raw score", "type": "number", "default": 120, "min": 0, "max": 400, "step": 1, "slider": True},
            {"id": "max_score", "label": "Maximum score", "type": "number", "default": 300, "min": 1, "max": 500, "step": 1},
            {"id": "candidates", "label": "Total candidates", "type": "number", "default": 230000, "min": 1, "max": 1000000, "step": 1000},
            {"id": "category", "label": "Category", "type": "select", "default": "general", "options": [
                {"value": "general", "label": "General"},
                {"value": "ews", "label": "EWS"},
                {"value": "obc", "label": "OBC-NCL"},
                {"value": "sc", "label": "SC"},
                {"value": "st", "label": "ST"},
            ]},
        ],
        "related": ["bschool-composite-score-calculator", "jee-neet-rank-predictor", "mba-roi-calculator", "placement-offer-comparison-calculator"],
        "content": {
            "how_it_works": [
                "The raw score is first scaled to a percentage of the maximum, then mapped to a percentile through a curve that reflects typical CAT difficulty.",
                "Percentile is converted to an estimated rank using the candidate count, and category rank scales that by the category's share.",
            ],
            "formula": "Percentile ≈ f(scaled score)    |    Rank ≈ (100 − percentile) ÷ 100 × candidates",
            "how_to": ["Enter your estimated raw CAT score.", "Confirm the maximum score and candidate count.", "Choose your category for the category rank."],
            "faq": [
                {"q": "Why do 99+ percentiles need so few marks?", "a": "CAT is difficult and negatively marked, so the score distribution is compressed at the top."},
                {"q": "Is percentile the same as IIM shortlist?", "a": "No. IIMs combine CAT with academics, work experience and diversity points."},
            ],
        },
    },
    {
        "slug": "bschool-composite-score-calculator", "engine": "bschool-composite", "category": "education",
        "title": "B-School Composite Score Calculator",
        "h1": "B-School Composite Score Calculator",
        "description": "Estimate your MBA admission composite score from CAT percentile, academics and work experience.",
        "keywords": "composite score calculator, iim shortlist, mba admission score, cat academics work experience",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["CAT + academics + work-ex", "Weighted contribution chart", "Institute weight profiles"],
        "inputs": [
            {"id": "cat_percentile", "label": "CAT percentile", "type": "number", "default": 90, "min": 0, "max": 100, "step": 0.1, "slider": True, "unit": "percent"},
            {"id": "x_percentage", "label": "Class 10 percentage", "type": "number", "default": 85, "min": 0, "max": 100, "step": 0.1, "unit": "percent"},
            {"id": "xii_percentage", "label": "Class 12 percentage", "type": "number", "default": 80, "min": 0, "max": 100, "step": 0.1, "unit": "percent"},
            {"id": "grad_percentage", "label": "Graduation percentage", "type": "number", "default": 75, "min": 0, "max": 100, "step": 0.1, "unit": "percent"},
            {"id": "work_months", "label": "Work experience (months)", "type": "number", "default": 24, "min": 0, "max": 120, "step": 1, "slider": True},
            {"id": "profile", "label": "Weight profile", "type": "select", "default": "general", "options": [
                {"value": "general", "label": "General (CAT 60 / Acads 25 / Work 15)"},
                {"value": "iim-a", "label": "IIM-A style (CAT 65 / Acads 20 / Work 15)"},
                {"value": "iim-b", "label": "IIM-B style (CAT 50 / Acads 20 / Work 30)"},
                {"value": "iim-c", "label": "IIM-C style (CAT 60 / Acads 25 / Work 15)"},
            ]},
        ],
        "related": ["cat-percentile-predictor", "mba-roi-calculator", "placement-offer-comparison-calculator", "jee-neet-rank-predictor"],
        "content": {
            "how_it_works": [
                "A composite score blends your CAT percentile with an academics index (the average of 10th, 12th and graduation percentages) and a work-experience score.",
                "Each component is scaled to 0–100 and combined with the weights of the chosen profile.",
            ],
            "formula": "Composite = w_cat × CAT + w_acad × Academics + w_work × WorkScore",
            "how_to": ["Enter your CAT percentile and academic percentages.", "Add your months of work experience.", "Pick an institute weight profile."],
            "faq": [
                {"q": "Do diversity points exist?", "a": "Yes. Many IIMs add points for gender, academic diversity and category — this calculator does not model those."},
                {"q": "Is work experience always good?", "a": "Up to a point. Most schools reward 24–36 months; very high experience may not add more."},
            ],
        },
    },
    {
        "slug": "mba-roi-calculator", "engine": "mba-roi", "category": "education",
        "title": "MBA ROI Calculator",
        "h1": "MBA ROI Calculator",
        "description": "Work out the return on an MBA — total investment, EMI, payback period and annual ROI.",
        "keywords": "mba roi calculator, mba payback period, mba return on investment, mba cost",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Fees + opportunity cost", "EMI on education loan", "Payback years and ROI"],
        "inputs": [
            {"id": "total_cost", "label": "MBA cost (fees + living)", "type": "number", "default": 3000000, "unit": "currency", "min": 100000, "max": 100000000, "step": 100000, "slider": True},
            {"id": "pre_salary", "label": "Pre-MBA annual salary", "type": "number", "default": 800000, "unit": "currency", "min": 0, "max": 50000000, "step": 50000, "slider": True},
            {"id": "post_salary", "label": "Post-MBA annual salary", "type": "number", "default": 2000000, "unit": "currency", "min": 0, "max": 100000000, "step": 100000, "slider": True},
            {"id": "study_years", "label": "Years away from work", "type": "number", "default": 2, "min": 0, "max": 5, "step": 0.5},
            {"id": "loan_amount", "label": "Education loan", "type": "number", "default": 2500000, "unit": "currency", "min": 0, "max": 100000000, "step": 100000, "slider": True},
            {"id": "loan_rate", "label": "Loan interest rate", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 25, "step": 0.25},
            {"id": "loan_years", "label": "Loan tenure", "type": "number", "default": 7, "unit": "years", "min": 1, "max": 20, "step": 1, "slider": True},
        ],
        "related": ["education-loan-emi-calculator", "placement-offer-comparison-calculator", "cat-percentile-predictor", "bschool-composite-score-calculator"],
        "content": {
            "how_it_works": [
                "The total investment is the programme cost plus the salary you forgo while studying (opportunity cost).",
                "The incremental salary is the post-MBA salary minus the pre-MBA salary. Payback is the investment divided by the incremental salary.",
            ],
            "formula": "Payback (years) = (Programme cost + Pre-MBA salary × years) ÷ (Post-MBA salary − Pre-MBA salary)",
            "how_to": ["Enter the full cost of the MBA including living expenses.", "Add pre- and post-MBA salaries.", "Set the loan amount, rate and tenure to see the EMI."],
            "faq": [
                {"q": "Should I include opportunity cost?", "a": "Yes — the salary you give up is a real cost of a full-time MBA and dominates the payback for many students."},
                {"q": "What is a good payback?", "a": "Four to six years is common for top Indian MBA programmes; shorter is better if the incremental salary is high."},
            ],
        },
    },
    {
        "slug": "education-loan-emi-calculator", "engine": "education-loan-emi", "category": "education",
        "title": "Education Loan EMI Calculator",
        "h1": "Education Loan EMI Calculator",
        "description": "Calculate the EMI on an education loan, including simple interest during the moratorium and the full repayment schedule.",
        "keywords": "education loan emi calculator, student loan emi, moratorium interest, education loan repayment",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Moratorium interest", "Monthly EMI", "Year-wise amortisation"],
        "inputs": [
            {"id": "amount", "label": "Loan amount", "type": "number", "default": 1500000, "unit": "currency", "min": 10000, "max": 100000000, "step": 25000, "slider": True},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 9.5, "unit": "percent", "min": 0, "max": 25, "step": 0.25, "slider": True},
            {"id": "years", "label": "Repayment tenure", "type": "number", "default": 7, "unit": "years", "min": 1, "max": 20, "step": 1, "slider": True},
            {"id": "moratorium", "label": "Moratorium (course + grace)", "type": "number", "default": 12, "unit": "months", "min": 0, "max": 72, "step": 1},
            {"id": "processing_fee", "label": "Processing fee", "type": "number", "default": 1, "unit": "percent", "min": 0, "max": 5, "step": 0.1},
        ],
        "related": ["mba-roi-calculator", "placement-offer-comparison-calculator", "gpa-calculator"],
        "content": {
            "how_it_works": [
                "During the moratorium (the course period plus a grace period) many lenders charge simple interest instead of an EMI.",
                "That interest is added to the principal and the EMI is calculated on the higher amount for the repayment tenure.",
            ],
            "formula": "EMI = P × r × (1 + r)^n ÷ ((1 + r)^n − 1)   where r = annual rate ÷ 12 ÷ 100, n = months",
            "how_to": ["Enter the sanctioned loan amount and interest rate.", "Set the moratorium and repayment tenure.", "Review the EMI and the year-wise interest."],
            "faq": [
                {"q": "What is a moratorium period?", "a": "The holiday period during study plus a grace period (often 6–12 months) before repayment begins."},
                {"q": "Is education loan interest tax deductible?", "a": "Yes — under Section 80E, interest paid on an education loan is fully deductible for up to 8 years."},
            ],
        },
    },
    {
        "slug": "placement-offer-comparison-calculator", "engine": "placement-offer-comparison", "category": "education",
        "title": "Placement Offer Comparison Calculator",
        "h1": "Placement Offer Comparison Calculator",
        "description": "Compare two job offers by their approximate net income after tax, PF and professional tax.",
        "keywords": "offer comparison calculator, ctc vs in hand, placement offer, salary comparison",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Net of tax comparison", "Monthly in-hand", "Side-by-side break-up"],
        "inputs": [
            {"id": "offer1", "label": "Offer 1 CTC", "type": "number", "default": 1200000, "unit": "currency", "min": 0, "max": 100000000, "step": 50000, "slider": True},
            {"id": "offer2", "label": "Offer 2 CTC", "type": "number", "default": 1500000, "unit": "currency", "min": 0, "max": 100000000, "step": 50000, "slider": True},
            {"id": "joining_bonus", "label": "Joining bonus (each)", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 10000000, "step": 25000},
            {"id": "pf", "label": "Employee PF", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 12, "step": 1},
            {"id": "basic", "label": "Basic as % of CTC", "type": "number", "default": 40, "unit": "percent", "min": 30, "max": 60, "step": 5},
        ],
        "related": ["mba-roi-calculator", "education-loan-emi-calculator", "cat-percentile-predictor"],
        "content": {
            "how_it_works": [
                "CTC is not what reaches your bank. Income tax under the new regime, employee PF and professional tax are deducted to get the approximate in-hand.",
                "The calculator applies the FY 2025-26 new-regime slabs, a standard deduction and 4% cess.",
            ],
            "formula": "Net = CTC − income tax − cess − employee PF − professional tax",
            "how_to": ["Enter both CTC offers.", "Add any joining bonus that applies to both.", "Adjust the PF and basic percentages if your structure differs."],
            "faq": [
                {"q": "Why is my in-hand so much lower than CTC?", "a": "CTC includes the employer's PF contribution, gratuity and variable pay, none of which is paid monthly."},
                {"q": "Should I always pick the higher net?", "a": "No — consider growth, role, location cost and the fixed-vs-variable split too."},
            ],
        },
    },
]
