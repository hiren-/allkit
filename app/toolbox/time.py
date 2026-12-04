"""Time & date tools — dates, durations, timestamps, timezones and timers."""
import calendar
import datetime
import math
import re

from ..engine import format as f

UTC = datetime.timezone.utc


# --------------------------------------------------------------------------- #
# schema + output helpers
# --------------------------------------------------------------------------- #
def _schema(slug, title, desc, keywords, inputs=None, highlights=None):
    return {
        "slug": slug, "engine": slug, "category": "time", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": highlights or [],
        "inputs": inputs or [], "related": [], "content": {},
    }


def _date_field(fid, label, default, **kw):
    d = {"id": fid, "label": label, "type": "date", "default": default}
    d.update(kw)
    return d


def _time_field(fid, label, default, **kw):
    d = {"id": fid, "label": label, "type": "text", "default": default,
         "placeholder": "hh:mm:ss"}
    d.update(kw)
    return d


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


# --------------------------------------------------------------------------- #
# parsing helpers
# --------------------------------------------------------------------------- #
def _parse_date(v, default="2024-01-01"):
    try:
        return datetime.date.fromisoformat(str(v).strip())
    except (ValueError, TypeError):
        try:
            return datetime.date.fromisoformat(default)
        except (ValueError, TypeError):
            return datetime.date(2024, 1, 1)


def _parse_clock(v):
    parts = str(v or "").strip().split(":")
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return None
    if len(nums) == 2:
        h, m, s = nums[0], nums[1], 0
    elif len(nums) == 3:
        h, m, s = nums
    else:
        return None
    if not (0 <= h < 24 and 0 <= m < 60 and 0 <= s < 60):
        return None
    return datetime.time(h, m, s)


def _parse_duration(v):
    s = str(v or "").strip()
    if not s:
        return None
    if ":" in s:
        try:
            nums = [int(p) for p in s.split(":")]
        except ValueError:
            return None
        if len(nums) > 4:
            return None
        total = 0
        for n in nums:
            total = total * 60 + n
        return float(total)
    try:
        return float(s)
    except ValueError:
        return None


def _parse_dt(v):
    s = str(v or "").strip().replace("Z", "+00:00")
    if not s:
        return None
    try:
        dt = datetime.datetime.fromisoformat(s)
    except ValueError:
        try:
            dt = datetime.datetime.combine(datetime.date.fromisoformat(s), datetime.time())
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


def _fmt_clock(t):
    return "{:02d}:{:02d}:{:02d}".format(t.hour, t.minute, t.second)


def _fmt_duration(seconds):
    neg = seconds < 0
    total = int(round(abs(seconds)))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append("{}d".format(days))
    parts.append("{:02d}:{:02d}:{:02d}".format(hours, mins, secs))
    return ("-" if neg else "") + " ".join(parts)


def _ymd_between(d1, d2):
    """Calendar years/months/days from d1 to d2 (d2 >= d1) plus total days."""
    total = (d2 - d1).days
    years = d2.year - d1.year
    months = d2.month - d1.month
    days = d2.day - d1.day
    if days < 0:
        months -= 1
        prev_month_end = d2.replace(day=1) - datetime.timedelta(days=1)
        days += prev_month_end.day
    if months < 0:
        years -= 1
        months += 12
    return years, months, days, total


# --------------------------------------------------------------------------- #
# 1. add days
# --------------------------------------------------------------------------- #
def add_days(inputs, schema):
    start = _parse_date(inputs.get("date"))
    days = int(round(f.numval(inputs.get("days"), 30)))
    result = start + datetime.timedelta(days=days)
    return {
        "summary": f.summary("Resulting date", result.isoformat(), result.strftime("%A, %d %B %Y"), "INR", "text"),
        "output": {"label": "Resulting date", "text": result.isoformat()},
        "cards": [
            f.card("Result", result.isoformat(), "", "INR", "text"),
            f.card("Weekday", result.strftime("%A"), "", "INR", "text"),
            f.card("Start", start.isoformat(), "", "INR", "text"),
            f.card("Days added", days, "", "INR", "int"),
        ],
        "stats": [f.stat("Total days from epoch", (result - datetime.date(1970, 1, 1)).days)],
    }


# --------------------------------------------------------------------------- #
# 2. date difference
# --------------------------------------------------------------------------- #
def date_difference(inputs, schema):
    d1 = _parse_date(inputs.get("from_date"))
    d2 = _parse_date(inputs.get("to_date"), "2025-12-31")
    later, earlier = (d2, d1) if d2 >= d1 else (d1, d2)
    y, m, d, total = _ymd_between(earlier, later)
    return {
        "summary": f.summary("Difference", "{} years, {} months, {} days".format(y, m, d),
                             "{} days in total".format(total), "INR", "text"),
        "output": {"label": "Difference",
                   "text": "{} years, {} months, {} days\n{} days in total\n{} weeks".format(
                       y, m, d, total, total // 7)},
        "cards": [
            f.card("Years", y, "", "INR", "int"),
            f.card("Months", m, "", "INR", "int"),
            f.card("Days", d, "", "INR", "int"),
            f.card("Total days", total, "inclusive of no endpoints", "INR", "int"),
            f.card("Total weeks", total // 7, "{} days remainder".format(total % 7), "INR", "int"),
            f.card("Total hours", total * 24, "", "INR", "int"),
        ],
        "stats": [f.stat("From", earlier.isoformat()), f.stat("To", later.isoformat())],
    }


# --------------------------------------------------------------------------- #
# 3. duration calculator
# --------------------------------------------------------------------------- #
def duration_calculator(inputs, schema):
    raw = inputs.get("durations") or "01:30:00\n02:45:30\n00:20:00"
    items = [x for x in re.split(r"[\n,;]+", str(raw)) if x.strip()]
    total = 0.0
    rows = []
    for it in items:
        secs = _parse_duration(it)
        if secs is None:
            continue
        total += secs
        rows.append([it.strip(), _fmt_duration(secs)])
    return {
        "summary": f.summary("Total duration", _fmt_duration(total), "{} entries".format(len(rows)), "INR", "text"),
        "output": {"label": "Total duration",
                   "text": "{}\n{:.2f} hours\n{} minutes".format(_fmt_duration(total), total / 3600.0, total / 60.0)},
        "cards": [
            f.card("Total", _fmt_duration(total), "hh:mm:ss", "INR", "text"),
            f.card("Hours", round(total / 3600.0, 4), "", "INR", "num"),
            f.card("Minutes", round(total / 60.0, 2), "", "INR", "num"),
            f.card("Seconds", round(total, 2), "", "INR", "num"),
        ],
        "tables": {"entries": f.table(["Duration", "Normalised"], rows, "Entries")},
    }


# --------------------------------------------------------------------------- #
# 4. ISO 8601 formatter
# --------------------------------------------------------------------------- #
def iso_8601_formatter(inputs, schema):
    d = _parse_date(inputs.get("date"))
    t = _parse_clock(inputs.get("time")) or datetime.time(12, 0, 0)
    offset = f.numval(inputs.get("offset"), 5.5)
    sign = "+" if offset >= 0 else "-"
    off = abs(offset)
    tz = datetime.timezone(datetime.timedelta(hours=int(off), minutes=int(round((off - int(off)) * 60))),
                           "{}{:02d}:{:02d}".format(sign, int(off), int(round((off - int(off)) * 60))))
    dt = datetime.datetime.combine(d, t).replace(tzinfo=tz)
    iso = dt.isoformat()
    iso_week = "{}-W{:02d}-{}".format(d.isocalendar()[0], d.isocalendar()[1], d.isocalendar()[2])
    ordinal = "{}-{:03d}".format(d.year, d.timetuple().tm_yday)
    return {
        "summary": f.summary("ISO 8601", iso, "date and time with offset", "INR", "text"),
        "output": {"label": "ISO 8601", "text": iso},
        "cards": [
            f.card("ISO 8601", iso, "full timestamp", "INR", "text"),
            f.card("Date only", d.isoformat(), "YYYY-MM-DD", "INR", "text"),
            f.card("Time only", t.isoformat(), "hh:mm:ss", "INR", "text"),
            f.card("UTC", dt.astimezone(UTC).isoformat(), "Z-normalised", "INR", "text"),
        ],
        "stats": [f.stat("ISO week date", iso_week), f.stat("Ordinal date", ordinal),
                  f.stat("Offset", "{}{:02d}:{:02d}".format(sign, int(off), int(round((off - int(off)) * 60))))],
    }


# --------------------------------------------------------------------------- #
# 5. relative time
# --------------------------------------------------------------------------- #
_REL_UNITS = [(31536000, "year"), (2592000, "month"), (604800, "week"),
              (86400, "day"), (3600, "hour"), (60, "minute"), (1, "second")]


def _relative(seconds):
    future = seconds > 0
    a = abs(seconds)
    for secs, name in _REL_UNITS:
        if a >= secs:
            val = int(a // secs)
            phrase = "{} {}{}".format(val, name, "s" if val != 1 else "")
            return ("in " + phrase) if future else (phrase + " ago")
    return "just now"


def relative_time(inputs, schema):
    dt = _parse_dt(inputs.get("timestamp") or datetime.datetime.now(UTC).isoformat())
    if dt is None:
        return _out("Relative time", "\u2014", "Enter a valid date or timestamp.")
    now = datetime.datetime.now(UTC)
    delta = (dt - now).total_seconds()
    text = _relative(delta)
    return {
        "summary": f.summary("Relative time", text, dt.astimezone(UTC).isoformat(), "INR", "text"),
        "output": {"label": "Relative time", "text": text},
        "cards": [
            f.card("Relative", text, "", "INR", "text"),
            f.card("Seconds difference", round(delta, 1), "negative = past", "INR", "num"),
            f.card("Days difference", round(delta / 86400.0, 2), "", "INR", "num"),
        ],
        "stats": [f.stat("Timestamp (UTC)", dt.astimezone(UTC).isoformat()),
                  f.stat("Reference (UTC)", now.isoformat())],
    }


# --------------------------------------------------------------------------- #
# 6. time calculator
# --------------------------------------------------------------------------- #
def time_calculator(inputs, schema):
    t1 = _parse_clock(inputs.get("time1")) or datetime.time(9, 30, 0)
    t2 = _parse_clock(inputs.get("time2")) or datetime.time(2, 15, 0)
    op = inputs.get("operation", "add")
    s1 = t1.hour * 3600 + t1.minute * 60 + t1.second
    s2 = t2.hour * 3600 + t2.minute * 60 + t2.second
    total = s1 + s2 if op == "add" else s1 - s2
    wrapped = total % 86400
    result = datetime.time(wrapped // 3600, (wrapped % 3600) // 60, wrapped % 60)
    return {
        "summary": f.summary("Result", _fmt_clock(result),
                             "{} {} {}".format(_fmt_clock(t1), "+" if op == "add" else "\u2212", _fmt_clock(t2)),
                             "INR", "text"),
        "output": {"label": "Result", "text": _fmt_clock(result)},
        "cards": [
            f.card("Result time", _fmt_clock(result), "24-hour clock", "INR", "text"),
            f.card("Duration", _fmt_duration(total), "unwrapped", "INR", "text"),
            f.card("Total seconds", total, "", "INR", "int"),
        ],
        "stats": [f.stat("Time 1", _fmt_clock(t1)), f.stat("Time 2", _fmt_clock(t2))],
    }


# --------------------------------------------------------------------------- #
# 7. timestamp converter
# --------------------------------------------------------------------------- #
def timestamp_converter(inputs, schema):
    mode = inputs.get("mode", "epoch-to-iso")
    value = inputs.get("value", "1700000000")
    if mode == "iso-to-epoch":
        dt = _parse_dt(value)
        if dt is None:
            return _out("Epoch", "\u2014", "Enter a valid ISO date or timestamp.")
        epoch = dt.timestamp()
        return {
            "summary": f.summary("Epoch time", f.int_(epoch), "seconds since 1970-01-01 UTC", "INR", "text"),
            "output": {"label": "Epoch time", "text": "{:.0f}\n{:.0f} (milliseconds)".format(epoch, epoch * 1000)},
            "cards": [f.card("Seconds", round(epoch), "", "INR", "int"),
                      f.card("Milliseconds", round(epoch * 1000), "", "INR", "int"),
                      f.card("ISO (UTC)", dt.astimezone(UTC).isoformat(), "", "INR", "text")],
        }
    try:
        epoch = float(str(value).strip())
    except (ValueError, TypeError):
        return _out("ISO 8601", "\u2014", "Enter a valid epoch number.")
    dt = datetime.datetime.fromtimestamp(epoch, UTC)
    return {
        "summary": f.summary("ISO 8601 (UTC)", dt.isoformat(), "converted from epoch", "INR", "text"),
        "output": {"label": "ISO 8601", "text": dt.isoformat()},
        "cards": [f.card("ISO (UTC)", dt.isoformat(), "", "INR", "text"),
                  f.card("eta", dt.strftime("%A, %d %B %Y %H:%M:%S"), "human readable", "INR", "text"),
                  f.card("Epoch", round(epoch), "", "INR", "int")],
        "stats": [f.stat("ISO local (UTC)", dt.isoformat())],
    }


# --------------------------------------------------------------------------- #
# 8. unix timestamp
# --------------------------------------------------------------------------- #
def unix_timestamp(inputs, schema):
    now = datetime.datetime.now(UTC)
    epoch = now.timestamp()
    return {
        "summary": f.summary("Unix timestamp", f.int_(epoch), "seconds since the epoch (UTC)", "INR", "text"),
        "output": {"label": "Unix timestamp",
                   "text": "{:.0f}\n{:.0f} (milliseconds)\n{}".format(epoch, epoch * 1000, now.isoformat())},
        "cards": [
            f.card("Seconds", round(epoch), "", "INR", "int"),
            f.card("Milliseconds", round(epoch * 1000), "", "INR", "int"),
            f.card("ISO 8601 (UTC)", now.isoformat(), "", "INR", "text"),
            f.card("Day of week", now.strftime("%A"), "", "INR", "text"),
        ],
        "stats": [f.stat("Microseconds", round(epoch * 1_000_000))],
    }


# --------------------------------------------------------------------------- #
# 9. week number
# --------------------------------------------------------------------------- #
def week_number(inputs, schema):
    d = _parse_date(inputs.get("date"))
    iso_year, iso_week, iso_day = d.isocalendar()
    return {
        "summary": f.summary("ISO week number", iso_week, "week {} of {}".format(iso_week, iso_year), "INR", "int"),
        "output": {"label": "ISO week",
                   "text": "{}-W{:02d}-{}\nWeek {} of {}\nDay {} of the year".format(
                       iso_year, iso_week, iso_day, iso_week, iso_year, d.timetuple().tm_yday)},
        "cards": [
            f.card("ISO week", iso_week, "", "INR", "int"),
            f.card("ISO week-year", iso_year, "", "INR", "int"),
            f.card("ISO weekday", iso_day, "1 = Monday", "INR", "int"),
            f.card("Day of year", d.timetuple().tm_yday, "", "INR", "int"),
            f.card("Quarter", (d.month - 1) // 3 + 1, "", "INR", "int"),
        ],
        "stats": [f.stat("Weeks in ISO year", _iso_weeks(iso_year)),
                  f.stat("Days in month", calendar.monthrange(d.year, d.month)[1])],
    }


def _iso_weeks(year):
    # number of ISO weeks in a year: 52 or 53
    dec28 = datetime.date(year, 12, 28)
    return dec28.isocalendar()[1]


# --------------------------------------------------------------------------- #
# 10. working days
# --------------------------------------------------------------------------- #
def working_days(inputs, schema):
    d1 = _parse_date(inputs.get("from_date"))
    d2 = _parse_date(inputs.get("to_date"), "2025-12-31")
    later, earlier = (d2, d1) if d2 >= d1 else (d1, d2)
    total = (later - earlier).days
    workdays = 0
    weekends = 0
    for i in range(total + 1):
        day = earlier + datetime.timedelta(days=i)
        if day.weekday() < 5:
            workdays += 1
        else:
            weekends += 1
    return {
        "summary": f.summary("Working days", workdays, "between {} and {} (inclusive)".format(
            earlier.isoformat(), later.isoformat()), "INR", "int"),
        "output": {"label": "Working days",
                   "text": "{} working days\n{} weekend days\n{} calendar days".format(workdays, weekends, total + 1)},
        "cards": [
            f.card("Working days", workdays, "Monday to Friday", "INR", "int"),
            f.card("Weekend days", weekends, "Saturday and Sunday", "INR", "int"),
            f.card("Calendar days", total + 1, "inclusive", "INR", "int"),
            f.card("Working weeks", round(workdays / 5.0, 2), "", "INR", "num"),
        ],
        "stats": [f.stat("From", earlier.isoformat()), f.stat("To", later.isoformat())],
    }


# --------------------------------------------------------------------------- #
# 11. world clock
# --------------------------------------------------------------------------- #
_CITIES = [
    ("New Delhi", 5.5), ("Mumbai", 5.5), ("London", 0.0), ("Paris", 1.0),
    ("Moscow", 3.0), ("Dubai", 4.0), ("Singapore", 8.0), ("Hong Kong", 8.0),
    ("Tokyo", 9.0), ("Sydney", 11.0), ("New York", -5.0), ("Chicago", -6.0),
    ("Los Angeles", -8.0), ("S\u00e3o Paulo", -3.0),
]


def world_clock(inputs, schema):
    now = datetime.datetime.now(UTC)
    rows = []
    cards = []
    for city, offset in _CITIES:
        tz = datetime.timezone(datetime.timedelta(hours=offset))
        local = now.astimezone(tz)
        rows.append([city, local.strftime("%H:%M:%S"), local.strftime("%a %d %b"),
                     "UTC{:+g}".format(offset)])
    for city, offset in _CITIES[:4]:
        tz = datetime.timezone(datetime.timedelta(hours=offset))
        cards.append(f.card(city, now.astimezone(tz).strftime("%H:%M:%S"), "UTC{:+g}".format(offset), "INR", "text"))
    return {
        "summary": f.summary("World clock", now.strftime("%H:%M:%S UTC"), "updated from server time", "INR", "text"),
        "cards": cards,
        "tables": {"cities": f.table(["City", "Local time", "Date", "Offset"], rows, "Major cities")},
        "stats": [f.stat("UTC", now.isoformat())],
    }


# --------------------------------------------------------------------------- #
# 12. timezone converter
# --------------------------------------------------------------------------- #
def timezone_converter(inputs, schema):
    d = _parse_date(inputs.get("date"))
    t = _parse_clock(inputs.get("time")) or datetime.time(12, 0, 0)
    from_off = f.numval(inputs.get("from_offset"), 5.5)
    to_off = f.numval(inputs.get("to_offset"), 0.0)

    def tz_for(off):
        return datetime.timezone(datetime.timedelta(hours=off), "UTC{:+g}".format(off))

    source = datetime.datetime.combine(d, t).replace(tzinfo=tz_for(from_off))
    target = source.astimezone(tz_for(to_off))
    return {
        "summary": f.summary("Converted time", target.strftime("%Y-%m-%d %H:%M:%S"),
                             "UTC{:+g} \u2192 UTC{:+g}".format(from_off, to_off), "INR", "text"),
        "output": {"label": "Converted time",
                   "text": "{}\nUTC{:+g}\n(from UTC{:+g})".format(
                       target.strftime("%Y-%m-%d %H:%M:%S"), to_off, from_off)},
        "cards": [
            f.card("Target", target.strftime("%Y-%m-%d %H:%M:%S"), "UTC{:+g}".format(to_off), "INR", "text"),
            f.card("Source", source.strftime("%Y-%m-%d %H:%M:%S"), "UTC{:+g}".format(from_off), "INR", "text"),
            f.card("UTC", source.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S"), "", "INR", "text"),
            f.card("Difference", to_off - from_off, "hours", "INR", "num"),
        ],
        "stats": [f.stat("From offset", "UTC{:+g}".format(from_off)), f.stat("To offset", "UTC{:+g}".format(to_off))],
    }


# --------------------------------------------------------------------------- #
# 13. countdown timer
# --------------------------------------------------------------------------- #
def countdown_timer(inputs, schema):
    d = _parse_date(inputs.get("date"))
    t = _parse_clock(inputs.get("time")) or datetime.time(0, 0, 0)
    target = datetime.datetime.combine(d, t).replace(tzinfo=UTC)
    now = datetime.datetime.now(UTC)
    remaining = (target - now).total_seconds()
    if remaining <= 0:
        return _out("Countdown", "Reached", "The target time has already passed.")
    days, rem = divmod(int(remaining), 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    return {
        "summary": f.summary("Time remaining", "{}d {}h {}m {}s".format(days, hours, mins, secs),
                             "until {}".format(target.isoformat()), "INR", "text"),
        "output": {"label": "Time remaining",
                   "text": "{} days, {} hours, {} minutes, {} seconds\nTarget: {}".format(
                       days, hours, mins, secs, target.isoformat())},
        "cards": [
            f.card("Days", days, "", "INR", "int"),
            f.card("Hours", hours, "", "INR", "int"),
            f.card("Minutes", mins, "", "INR", "int"),
            f.card("Seconds", secs, "", "INR", "int"),
            f.card("Total seconds", round(remaining), "", "INR", "int"),
        ],
        "stats": [f.stat("Target (UTC)", target.isoformat()), f.stat("Now (UTC)", now.isoformat())],
    }


# --------------------------------------------------------------------------- #
# 14. pomodoro timer
# --------------------------------------------------------------------------- #
def pomodoro_timer(inputs, schema):
    work = max(f.numval(inputs.get("work"), 25.0), 1.0)
    short = max(f.numval(inputs.get("short_break"), 5.0), 1.0)
    long_b = max(f.numval(inputs.get("long_break"), 15.0), 1.0)
    cycles = max(int(round(f.numval(inputs.get("cycles"), 4))), 1)
    start = datetime.datetime.now(UTC)
    cursor = start
    rows = []
    for i in range(1, cycles + 1):
        w_end = cursor + datetime.timedelta(minutes=work)
        rows.append(["Work {}".format(i), cursor.strftime("%H:%M"), w_end.strftime("%H:%M"), "{} min".format(int(work))])
        cursor = w_end
        if i == cycles:
            break
        if i % 4 == 0:
            b_end = cursor + datetime.timedelta(minutes=long_b)
            rows.append(["Long break", cursor.strftime("%H:%M"), b_end.strftime("%H:%M"), "{} min".format(int(long_b))])
            cursor = b_end
        else:
            b_end = cursor + datetime.timedelta(minutes=short)
            rows.append(["Break", cursor.strftime("%H:%M"), b_end.strftime("%H:%M"), "{} min".format(int(short))])
            cursor = b_end
    total = sum(int(r[3].split()[0]) for r in rows)
    return {
        "summary": f.summary("Pomodoro schedule", "{} intervals".format(len(rows)),
                             "finishes at {}".format(cursor.strftime("%H:%M UTC")), "INR", "text"),
        "output": {"label": "Finish time", "text": cursor.strftime("%Y-%m-%d %H:%M UTC")},
        "cards": [
            f.card("Cycles", cycles, "", "INR", "int"),
            f.card("Start", start.strftime("%H:%M"), "UTC", "INR", "text"),
            f.card("Finish", cursor.strftime("%H:%M"), "UTC", "INR", "text"),
            f.card("Total focus", work * cycles, "minutes", "INR", "num"),
            f.card("Total time", total, "minutes including breaks", "INR", "int"),
        ],
        "tables": {"schedule": f.table(["Interval", "Start", "End", "Duration"], rows, "Pomodoro plan")},
    }


# --------------------------------------------------------------------------- #
# 15. stopwatch
# --------------------------------------------------------------------------- #
def stopwatch(inputs, schema):
    start = _parse_clock(inputs.get("start")) or datetime.time(0, 0, 0)
    stop = _parse_clock(inputs.get("stop")) or datetime.time(0, 0, 0)
    s = start.hour * 3600 + start.minute * 60 + start.second
    e = stop.hour * 3600 + stop.minute * 60 + stop.second
    if e < s:
        e += 86400
    elapsed = e - s
    return {
        "summary": f.summary("Elapsed time", _fmt_duration(elapsed), "between start and stop", "INR", "text"),
        "output": {"label": "Elapsed time",
                   "text": "{}\n{} seconds\n{:.4f} hours".format(_fmt_duration(elapsed), elapsed, elapsed / 3600.0)},
        "cards": [
            f.card("Elapsed", _fmt_duration(elapsed), "hh:mm:ss", "INR", "text"),
            f.card("Hours", round(elapsed / 3600.0, 4), "", "INR", "num"),
            f.card("Minutes", round(elapsed / 60.0, 2), "", "INR", "num"),
            f.card("Seconds", elapsed, "", "INR", "int"),
        ],
        "stats": [f.stat("Start", _fmt_clock(start)), f.stat("Stop", _fmt_clock(stop))],
    }


# --------------------------------------------------------------------------- #
# schemas
# --------------------------------------------------------------------------- #
TOOLS = [
    _schema("add-days", "Add Days to a Date",
            "Add or subtract a number of days from any date and see the resulting weekday.",
            "add days to date, date plus days",
            [_date_field("date", "Start date", "2024-01-01"),
             _num("days", "Days to add", 30, 1)]),
    _schema("date-difference", "Date Difference Calculator",
            "Find the exact difference between two dates in years, months, weeks and days.",
            "date difference, days between dates, age calculator",
            [_date_field("from_date", "From date", "2000-01-01"),
             _date_field("to_date", "To date", "2025-12-31")]),
    _schema("duration-calculator", "Duration Calculator",
            "Add up a list of durations given as hh:mm:ss and get the total.",
            "duration calculator, add time, sum hours",
            [_area("durations", "Durations", "01:30:00\n02:45:30\n00:20:00",
                   placeholder="One hh:mm:ss per line")]),
    _schema("iso-8601-formatter", "ISO 8601 Formatter",
            "Turn a date and time into a standards-compliant ISO 8601 timestamp.",
            "iso 8601 formatter, iso date",
            [_date_field("date", "Date", "2024-06-15"),
             _time_field("time", "Time (hh:mm:ss)", "14:30:00"),
             _num("offset", "UTC offset (hours)", 5.5, 0.5)]),
    _schema("relative-time", "Relative Time Calculator",
            "Show how long ago or from now a timestamp is, in plain words.",
            "relative time, time ago, from now",
            [_text("timestamp", "Timestamp or date", "2024-01-01T00:00:00", placeholder="ISO date or datetime")]),
    _schema("time-calculator", "Time Calculator",
            "Add or subtract two clock times and get the result and total duration.",
            "time calculator, add times, subtract times",
            [_time_field("time1", "First time", "09:30:00"),
             _select("operation", "Operation", [
                 {"value": "add", "label": "Add (+)"}, {"value": "subtract", "label": "Subtract (\u2212)"}]),
             _time_field("time2", "Second time", "02:15:00")]),
    _schema("timestamp-converter", "Timestamp Converter",
            "Convert between Unix epoch time and ISO 8601 in both directions.",
            "timestamp converter, epoch converter, unix time",
            [_select("mode", "Direction", [
                {"value": "epoch-to-iso", "label": "Epoch \u2192 ISO"},
                {"value": "iso-to-epoch", "label": "ISO \u2192 Epoch"}]),
             _text("value", "Value", "1700000000", placeholder="epoch seconds or ISO timestamp")]),
    _schema("unix-timestamp", "Unix Timestamp Now",
            "Get the current Unix timestamp in seconds and milliseconds.",
            "unix timestamp, epoch now, current timestamp", []),
    _schema("week-number", "Week Number Calculator",
            "Find the ISO week number, weekday and day of the year for a date.",
            "week number, iso week, day of year",
            [_date_field("date", "Date", "2024-06-15")]),
    _schema("working-days", "Working Days Calculator",
            "Count the business days (Monday to Friday) between two dates.",
            "working days, business days, weekdays between dates",
            [_date_field("from_date", "From date", "2024-01-01"),
             _date_field("to_date", "To date", "2024-12-31")]),
    _schema("world-clock", "World Clock",
            "See the current local time in major cities around the world.",
            "world clock, current time in cities", []),
    _schema("timezone-converter", "Timezone Converter",
            "Convert a time from one fixed UTC offset to another.",
            "timezone converter, utc offset converter",
            [_date_field("date", "Date", "2024-06-15"),
             _time_field("time", "Time (hh:mm:ss)", "12:00:00"),
             _num("from_offset", "From UTC offset (hours)", 5.5, 0.5),
             _num("to_offset", "To UTC offset (hours)", 0, 0.5)]),
    _schema("countdown-timer", "Countdown Timer",
            "Count down to a target date and time with the remaining days, hours, minutes and seconds.",
            "countdown timer, time until, days remaining",
            [_date_field("date", "Target date", "2030-01-01"),
             _time_field("time", "Target time (hh:mm:ss)", "00:00:00")]),
    _schema("pomodoro-timer", "Pomodoro Timer",
            "Build a Pomodoro schedule with work intervals and short and long breaks.",
            "pomodoro timer, focus timer, study timer",
            [_num("work", "Work (minutes)", 25, 1, min=1),
             _num("short_break", "Short break (minutes)", 5, 1, min=1),
             _num("long_break", "Long break (minutes)", 15, 1, min=1),
             _num("cycles", "Cycles", 4, 1, min=1)]),
    _schema("stopwatch", "Stopwatch Calculator",
            "Measure elapsed time between a start and stop clock time.",
            "stopwatch, elapsed time calculator",
            [_time_field("start", "Start time", "10:00:00"),
             _time_field("stop", "Stop time", "10:42:30")]),
]

TOOL_ENGINES = {
    "add-days": add_days,
    "date-difference": date_difference,
    "duration-calculator": duration_calculator,
    "iso-8601-formatter": iso_8601_formatter,
    "relative-time": relative_time,
    "time-calculator": time_calculator,
    "timestamp-converter": timestamp_converter,
    "unix-timestamp": unix_timestamp,
    "week-number": week_number,
    "working-days": working_days,
    "world-clock": world_clock,
    "timezone-converter": timezone_converter,
    "countdown-timer": countdown_timer,
    "pomodoro-timer": pomodoro_timer,
    "stopwatch": stopwatch,
}
