"""Everyday & utility calculators."""
import math
import re
from datetime import date, datetime

from ..engine import format as f
from ..engine.finance import emi

# --------------------------------------------------------------------------- #
# small shared helpers
# --------------------------------------------------------------------------- #
_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d %b %Y", "%b %d, %Y")

_UNICODE_FRACTIONS = {
    "½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3.0, "⅔": 2 / 3.0,
    "⅛": 0.125, "⅜": 0.375, "⅝": 0.625, "⅞": 0.875,
}


def _parse_date(value, default=None):
    if not value:
        return default
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return default


def _days_in_month(year, month):
    if month == 12:
        nxt = date(year + 1, 1, 1)
    else:
        nxt = date(year, month + 1, 1)
    return (nxt - date(year, month, 1)).days


def _ymd_diff(start, end):
    """Calendar difference (years, months, days) between two dates, start <= end."""
    years = end.year - start.year
    months = end.month - start.month
    days = end.day - start.day
    if days < 0:
        months -= 1
        pm = start.month - 1 or 12
        py = start.year if start.month > 1 else start.year - 1
        days += _days_in_month(py, pm)
    if months < 0:
        years -= 1
        months += 12
    return years, months, days


def _fmt_time(total_minutes):
    mins = int(round(total_minutes)) % 1440
    if mins < 0:
        mins += 1440
    h = mins // 60
    m = mins % 60
    ampm = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return "{}:{:02d} {}".format(h12, m, ampm)


def _fmt_qty(v):
    if v is None:
        return ""
    if abs(v - round(v)) < 1e-6:
        return str(int(round(v)))
    return ("{:.2f}".format(v)).rstrip("0").rstrip(".")


# --------------------------------------------------------------------------- #
# 1. age / date difference
# --------------------------------------------------------------------------- #
def age_date_difference(inputs, schema):
    cur = schema.get("currency", "INR")
    start = _parse_date(inputs.get("start_date"), date(1990, 1, 1))
    end = _parse_date(inputs.get("end_date"), date.today())
    swapped = False
    if start > end:
        start, end = end, start
        swapped = True
    years, months, days = _ymd_diff(start, end)
    total_days = (end - start).days
    total_weeks = total_days / 7.0
    total_months = years * 12 + months
    total_hours = total_days * 24
    total_minutes = total_hours * 60

    rows = [
        ["Years", f.int_(years)],
        ["Months", f.int_(months)],
        ["Days", f.int_(days)],
        ["Total months", f.int_(total_months)],
        ["Total weeks", f.num(total_weeks, 1)],
        ["Total days", f.int_(total_days)],
        ["Total hours", f.int_(total_hours)],
        ["Total minutes", f.int_(total_minutes)],
    ]
    note = "Dates were swapped so the earlier date comes first." if swapped else ""
    return {
        "summary": f.summary(
            "Difference between the two dates",
            "{} years, {} months, {} days".format(years, months, days),
            "{} to {}".format(start.isoformat(), end.isoformat()),
            cur, "text"),
        "cards": [
            f.card("Years", years, "", cur, "int"),
            f.card("Months", months, "after full years", cur, "int"),
            f.card("Days", days, "after full months", cur, "int"),
            f.card("Total days", total_days, "{} weeks".format(f.num(total_weeks, 1)), cur, "int"),
        ],
        "stats": [
            f.stat("Total months", f.int_(total_months)),
            f.stat("Total hours", f.int_(total_hours)),
            f.stat("Total minutes", f.int_(total_minutes)),
        ],
        "tables": {"breakup": f.table(["Unit", "Value"], rows, "Full breakdown")},
        "note": note,
    }


# --------------------------------------------------------------------------- #
# 2. electricity bill (telescopic slabs)
# --------------------------------------------------------------------------- #
def electricity_bill(inputs, schema):
    cur = schema.get("currency", "INR")
    units = max(f.numval(inputs.get("units"), 250), 0)
    s1 = f.numval(inputs.get("slab1_limit"), 100)
    s2 = f.numval(inputs.get("slab2_limit"), 200)
    s3 = f.numval(inputs.get("slab3_limit"), 500)
    r1 = f.numval(inputs.get("rate1"), 4.0)
    r2 = f.numval(inputs.get("rate2"), 6.0)
    r3 = f.numval(inputs.get("rate3"), 7.5)
    r4 = f.numval(inputs.get("rate4"), 9.0)
    fixed = f.numval(inputs.get("fixed_charge"), 50)
    duty = f.numval(inputs.get("duty"), 5)

    remaining = units
    slabs = []
    for limit, rate, label in (
        (max(s1, 0), r1, "0–{} units".format(f.int_(s1))),
        (max(s2 - s1, 0), r2, "{}–{} units".format(f.int_(s1), f.int_(s2))),
        (max(s3 - s2, 0), r3, "{}–{} units".format(f.int_(s2), f.int_(s3))),
    ):
        taken = min(remaining, limit)
        slabs.append([label, f.num(taken, 0), "₹{}".format(f.num(rate, 2)), f.money(taken * rate, 2, cur)])
        remaining -= taken
    if remaining > 0:
        slabs.append(["Above {} units".format(f.int_(s3)), f.num(remaining, 0), "₹{}".format(f.num(r4, 2)), f.money(remaining * r4, 2, cur)])

    energy = 0.0
    rem = units
    for limit, rate in ((max(s1, 0), r1), (max(s2 - s1, 0), r2), (max(s3 - s2, 0), r3)):
        energy += min(rem, limit) * rate
        rem -= min(rem, limit)
    if rem > 0:
        energy += rem * r4

    duty_amt = (energy + fixed) * duty / 100.0
    total = energy + fixed + duty_amt
    avg_rate = total / units if units else 0.0

    return {
        "summary": f.summary("Total electricity bill", total,
                             "for {} units · fixed {} · duty {}%".format(f.int_(units), f.money(fixed, 0, cur), f.int_(duty)), cur),
        "cards": [
            f.card("Energy charge", energy, "slab-wise", cur),
            f.card("Fixed / meter charge", fixed, "", cur),
            f.card("Duty / tax", duty_amt, "{}%".format(f.int_(duty)), cur),
            f.card("Average rate", avg_rate, "per unit", cur, "currency2"),
        ],
        "stats": [
            f.stat("Units consumed", f.num(units, 0)),
            f.stat("Total payable", f.money(total, 2, cur)),
        ],
        "tables": {"slabs": f.table(["Slab", "Units", "Rate/unit", "Amount"], slabs, "Slab-wise calculation")},
    }


# --------------------------------------------------------------------------- #
# 3. rooftop solar ROI (PM Surya Ghar)
# --------------------------------------------------------------------------- #
def _surya_ghar_subsidy(kw):
    """Central subsidy: ₹30,000/kW for 1–2 kW, ₹18,000 for the 3rd kW, capped at ₹78,000."""
    if kw <= 0:
        return 0.0
    if kw <= 1:
        return 30000.0 * kw
    if kw <= 2:
        return 30000.0 + 30000.0 * (kw - 1)
    if kw < 3:
        return 60000.0 + 18000.0 * (kw - 2)
    return 78000.0


def rooftop_solar_roi(inputs, schema):
    cur = schema.get("currency", "INR")
    kw = max(f.numval(inputs.get("capacity"), 3), 0)
    cost_per_kw = f.numval(inputs.get("cost_per_kw"), 55000)
    gen = f.numval(inputs.get("generation"), 4.0)          # units per kW per day
    tariff = f.numval(inputs.get("tariff"), 8.0)
    degradation = f.numval(inputs.get("degradation"), 0.5)  # % per year
    maintenance = f.numval(inputs.get("maintenance"), 1500)  # per year
    years = int(max(f.numval(inputs.get("years"), 25), 1))

    gross = kw * cost_per_kw
    subsidy = _surya_ghar_subsidy(kw)
    net = max(gross - subsidy, 0)
    annual_gen = kw * gen * 365
    annual_savings = annual_gen * tariff
    payback = net / annual_savings if annual_savings else 0.0

    cumulative = 0.0
    rows = []
    for y in range(1, years + 1):
        factor = (1 - degradation / 100.0) ** (y - 1)
        saving = annual_gen * factor * tariff
        net_cash = saving - maintenance
        cumulative += net_cash
        rows.append([str(y), f.num(annual_gen * factor, 0), f.money(saving, 0, cur),
                     f.money(maintenance, 0, cur), f.money(cumulative, 0, cur),
                     f.money(cumulative - net, 0, cur)])
    total_net = cumulative
    roi = total_net / net * 100.0 if net else 0.0
    co2 = annual_gen * 0.82 / 1000.0

    return {
        "summary": f.summary("Net cost after subsidy", net,
                             "subsidy {} of {} system".format(f.money(subsidy, 0, cur), f.money(gross, 0, cur)), cur),
        "cards": [
            f.card("System cost", gross, "{} kW".format(f.num(kw, 1)), cur),
            f.card("PM Surya Ghar subsidy", subsidy, "", cur),
            f.card("Payback period", "{} years".format(f.num(payback, 1)) if annual_savings else "—", "annual savings {}".format(f.money(annual_savings, 0, cur)), cur, "text"),
            f.card("Net savings in {} yrs".format(years), total_net, "ROI {}%".format(f.num(roi, 0)), cur),
        ],
        "stats": [
            f.stat("Annual generation", "{} units".format(f.int_(annual_gen))),
            f.stat("Annual savings", f.money(annual_savings, 0, cur)),
            f.stat("CO₂ offset / year", "{} tonnes".format(f.num(co2, 2))),
        ],
        "chart": f.chart("line", ["Year {}".format(y) for y in range(1, years + 1)],
                         [{"label": "Cumulative net savings", "fill": True,
                           "data": [round(sum((1 - degradation / 100.0) ** (k) * annual_gen * tariff - maintenance
                                              for k in range(0, y))) for y in range(1, years + 1)]}], True),
        "tables": {"year": f.table(["Year", "Generation (units)", "Savings", "Maintenance", "Cumulative", "Net of cost"], rows, "Year-wise savings")},
        "exportTables": ["year"],
    }


# --------------------------------------------------------------------------- #
# 4. home energy simulator
# --------------------------------------------------------------------------- #
_APPLIANCES = [
    ("ac", "Air conditioner", 1500, 8),
    ("fridge", "Refrigerator", 150, 24),
    ("fan", "Ceiling fan", 75, 12),
    ("lights", "Lights", 60, 6),
    ("tv", "TV", 100, 5),
    ("washing", "Washing machine", 500, 1),
]


def home_energy_simulator(inputs, schema):
    cur = schema.get("currency", "INR")
    tariff = f.numval(inputs.get("tariff"), 8.0)
    days = f.numval(inputs.get("days"), 30)

    rows = []
    labels = []
    data = []
    total_kwh = 0.0
    for key, label, def_w, def_h in _APPLIANCES:
        watts = f.numval(inputs.get(key + "_watts"), def_w)
        hours = f.numval(inputs.get(key + "_hours"), def_h)
        qty = f.numval(inputs.get(key + "_qty"), 1)
        kwh = watts * hours * qty / 1000.0
        total_kwh += kwh
        labels.append(label)
        data.append(round(kwh, 2))
        rows.append([label, f.num(qty, 0), f.num(watts, 0), f.num(hours, 1), f.num(kwh, 2), f.money(kwh * tariff, 2, cur)])
    monthly_cost = total_kwh * tariff * days
    rows.append(["Total", "", "", "", f.num(total_kwh, 2), f.money(monthly_cost, 2, cur)])

    return {
        "summary": f.summary("Estimated monthly electricity cost", monthly_cost,
                             "{} units over {} days".format(f.num(total_kwh * days, 1), f.int_(days)), cur),
        "cards": [
            f.card("Daily consumption", total_kwh, "kWh / day", cur, "num"),
            f.card("Monthly consumption", total_kwh * days, "kWh", cur, "num"),
            f.card("Daily cost", total_kwh * tariff, "at ₹{} / unit".format(f.num(tariff, 2)), cur),
            f.card("Monthly cost", monthly_cost, "at ₹{} / unit".format(f.num(tariff, 2)), cur),
        ],
        "stats": [
            f.stat("Biggest load", labels[data.index(max(data))] if data else "—"),
            f.stat("Annual cost", f.money(total_kwh * tariff * days * 12, 0, cur)),
        ],
        "chart": f.chart("bar", labels, [{"label": "kWh / day", "data": data}], False),
        "tables": {"appliances": f.table(["Appliance", "Qty", "Watts", "Hours/day", "kWh/day", "Cost ({} days)".format(f.int_(days))], rows, "Appliance-wise consumption")},
        "exportTables": ["appliances"],
    }


# --------------------------------------------------------------------------- #
# 5. solar + battery hourly simulator
# --------------------------------------------------------------------------- #
def solar_battery_simulator(inputs, schema):
    cur = schema.get("currency", "INR")
    solar_kw = max(f.numval(inputs.get("solar"), 3), 0)
    battery = max(f.numval(inputs.get("battery"), 5), 0)
    day_load = max(f.numval(inputs.get("day_load"), 0.6), 0)
    night_load = max(f.numval(inputs.get("night_load"), 0.4), 0)
    tariff = f.numval(inputs.get("tariff"), 8.0)
    sunrise = int(f.numval(inputs.get("sunrise"), 6))
    sunset = int(f.numval(inputs.get("sunset"), 18))
    daytime = max(sunset - sunrise, 1)

    soc = min(battery, max(battery * 0.5, 0.0))
    gen_series = []
    load_series = []
    soc_pct = []
    grid_import = 0.0
    grid_export = 0.0
    rows = []
    for h in range(24):
        if sunrise <= h < sunset:
            gen = solar_kw * math.sin(math.pi * (h - sunrise + 0.5) / daytime)
            load = day_load
        else:
            gen = 0.0
            load = night_load
        net = gen - load
        if net >= 0:
            charge = min(net, max(battery - soc, 0.0))
            soc += charge
            grid_export += (net - charge) * 1.0
        else:
            discharge = min(-net, soc)
            soc -= discharge
            grid_import += (-net - discharge) * 1.0
        gen_series.append(round(gen, 2))
        load_series.append(round(load, 2))
        soc_pct.append(round(soc / battery * 100, 1) if battery else 0.0)
        rows.append(["{:02d}:00".format(h), f.num(gen, 2), f.num(load, 2),
                     f.num(soc, 2), f.num(soc_pct[-1], 0)])

    daily_gen = sum(gen_series)
    daily_load = sum(load_series)
    self_use = daily_load - grid_import
    bill = grid_import * tariff
    export_credit = grid_export * tariff * 0.5

    return {
        "summary": f.summary("Net grid import over 24 hours", grid_import,
                             "{} kWh", cur, "num"),
        "cards": [
            f.card("Solar generation", daily_gen, "kWh / day", cur, "num"),
            f.card("Home consumption", daily_load, "kWh / day", cur, "num"),
            f.card("Self-consumed solar", self_use, "kWh / day", cur, "num"),
            f.card("Grid bill for the day", max(bill - export_credit, 0), "export credit {}".format(f.money(export_credit, 2, cur)), cur),
        ],
        "stats": [
            f.stat("Grid import", "{} kWh".format(f.num(grid_import, 1))),
            f.stat("Grid export", "{} kWh".format(f.num(grid_export, 1))),
            f.stat("Battery capacity", "{} kWh".format(f.num(battery, 1))),
        ],
        "chart": f.chart("line", ["{:02d}:00".format(h) for h in range(24)],
                         [{"label": "Solar generation (kW)", "data": gen_series, "fill": True},
                          {"label": "Home load (kW)", "data": load_series, "dashed": True},
                          {"label": "Battery SOC (%)", "data": soc_pct}], False),
        "tables": {"hourly": f.table(["Hour", "Solar (kW)", "Load (kW)", "Battery (kWh)", "SOC %"], rows, "Hour-by-hour profile")},
        "exportTables": ["hourly"],
    }


# --------------------------------------------------------------------------- #
# 6. discount
# --------------------------------------------------------------------------- #
def discount(inputs, schema):
    cur = schema.get("currency", "INR")
    price = max(f.numval(inputs.get("price"), 2000), 0)
    d1 = f.numval(inputs.get("discount"), 20)
    d2 = f.numval(inputs.get("extra_discount"), 0)
    tax = f.numval(inputs.get("tax"), 0)

    after1 = price * (1 - d1 / 100.0)
    after2 = after1 * (1 - d2 / 100.0)
    taxed = after2 * (1 + tax / 100.0)
    total_discount = price - after2
    effective = total_discount / price * 100.0 if price else 0.0

    rows = [
        ["Original price", f.money(price, 2, cur)],
        ["After {}% discount".format(f.num(d1, 0)), f.money(after1, 2, cur)],
        ["After extra {}% discount".format(f.num(d2, 0)), f.money(after2, 2, cur)],
        ["Tax ({}%)".format(f.num(tax, 1)), f.money(taxed - after2, 2, cur)],
        ["Final price", f.money(taxed, 2, cur)],
    ]
    return {
        "summary": f.summary("You pay", taxed, "you save {} ({})".format(f.money(total_discount, 2, cur), f.pct(effective, 1)), cur),
        "cards": [
            f.card("Original price", price, "", cur),
            f.card("Total discount", total_discount, "{}% off".format(f.num(effective, 1)), cur),
            f.card("Effective discount", effective, "%", cur, "num"),
            f.card("Final price", taxed, "incl. {}% tax".format(f.num(tax, 1)), cur),
        ],
        "tables": {"breakdown": f.table(["Step", "Amount"], rows, "Price breakdown")},
    }


# --------------------------------------------------------------------------- #
# 7. fuel average
# --------------------------------------------------------------------------- #
def fuel_average(inputs, schema):
    cur = schema.get("currency", "INR")
    distance = max(f.numval(inputs.get("distance"), 450), 0)
    fuel = max(f.numval(inputs.get("fuel"), 30), 0)
    price = f.numval(inputs.get("price"), 105)
    trip = f.numval(inputs.get("trip_distance"), 0)

    kmpl = distance / fuel if fuel else 0.0
    cost_per_km = price / kmpl if kmpl else 0.0
    cost_per_100 = cost_per_km * 100
    full_tank_km = 0.0
    trip_cost = trip * cost_per_km
    return {
        "summary": f.summary("Fuel efficiency", "{} km/l".format(f.num(kmpl, 2)),
                             "over {} km using {} litres".format(f.num(distance, 0), f.num(fuel, 1)), cur, "text"),
        "cards": [
            f.card("Distance", distance, "km", cur, "num"),
            f.card("Fuel used", fuel, "litres", cur, "num"),
            f.card("Cost per km", cost_per_km, "", cur, "currency2"),
            f.card("Cost per 100 km", cost_per_100, "", cur, "currency2"),
        ],
        "stats": [
            f.stat("Mileage", "{} km/l".format(f.num(kmpl, 2))),
            f.stat("Trip cost ({} km)".format(f.num(trip, 0)), f.money(trip_cost, 2, cur)),
        ],
    }


# --------------------------------------------------------------------------- #
# 8. fuel cost comparison
# --------------------------------------------------------------------------- #
def fuel_cost_comparison(inputs, schema):
    cur = schema.get("currency", "INR")
    monthly_km = max(f.numval(inputs.get("monthly_km"), 1000), 0)
    petrol_price = f.numval(inputs.get("petrol_price"), 105)
    petrol_mileage = max(f.numval(inputs.get("petrol_mileage"), 15), 0.01)
    diesel_price = f.numval(inputs.get("diesel_price"), 92)
    diesel_mileage = max(f.numval(inputs.get("diesel_mileage"), 18), 0.01)
    cng_price = f.numval(inputs.get("cng_price"), 76)
    cng_mileage = max(f.numval(inputs.get("cng_mileage"), 25), 0.01)
    ev_price = f.numval(inputs.get("ev_price"), 8)
    ev_efficiency = max(f.numval(inputs.get("ev_efficiency"), 6), 0.01)

    options = [
        ("Petrol", petrol_price / petrol_mileage),
        ("Diesel", diesel_price / diesel_mileage),
        ("CNG", cng_price / cng_mileage),
        ("EV", ev_price / ev_efficiency),
    ]
    rows = []
    labels = []
    data = []
    for name, per_km in options:
        labels.append(name)
        data.append(round(per_km, 2))
        rows.append([name, f.money(per_km, 2, cur), f.money(per_km * 100, 0, cur),
                     f.money(per_km * monthly_km, 0, cur), f.money(per_km * monthly_km * 12, 0, cur)])
    best = min(options, key=lambda x: x[1])
    rows.append(["Cheapest", best[0], "", "", ""])

    return {
        "summary": f.summary("Cheapest fuel option", best[0],
                             "{} per km".format(f.money(best[1], 2, cur)), cur, "text"),
        "cards": [f.card(name, per_km, "per km", cur, "currency2") for name, per_km in options],
        "stats": [
            f.stat("Monthly running", "{} km".format(f.num(monthly_km, 0))),
            f.stat("Annual cost (cheapest)", f.money(best[1] * monthly_km * 12, 0, cur)),
        ],
        "chart": f.chart("bar", labels, [{"label": "Cost per km", "data": data}], True),
        "tables": {"comparison": f.table(["Fuel", "Per km", "Per 100 km", "Monthly", "Annual"], rows, "Running cost comparison")},
        "exportTables": ["comparison"],
    }


# --------------------------------------------------------------------------- #
# 9. EV trip planner
# --------------------------------------------------------------------------- #
def ev_trip_planner(inputs, schema):
    cur = schema.get("currency", "INR")
    distance = max(f.numval(inputs.get("distance"), 300), 0)
    battery_kwh = max(f.numval(inputs.get("battery"), 40), 0.01)
    efficiency = max(f.numval(inputs.get("efficiency"), 6), 0.01)   # km / kWh
    start_soc = f.clamp(f.numval(inputs.get("start_soc"), 100), 0, 100)
    min_soc = f.clamp(f.numval(inputs.get("min_soc"), 15), 0, 100)
    charger_kw = max(f.numval(inputs.get("charger_power"), 50), 0.1)
    price = f.numval(inputs.get("price"), 8)

    full_range = battery_kwh * efficiency
    energy_needed = distance / efficiency
    cost = energy_needed * price

    # simulate SOC vs distance to count charging stops
    pct_per_km = 100.0 / full_range if full_range else 0.0
    step = max(distance / 100.0, 1.0)
    soc = start_soc
    dist = 0.0
    stops = 0
    charge_energy = 0.0
    xs = []
    ys = []
    target = 90.0
    guard = 0
    while dist < distance and guard < 10000:
        guard += 1
        xs.append(round(dist, 1))
        ys.append(round(soc, 1))
        if soc <= min_soc + 1e-9 and pct_per_km > 0:
            add = max(target - soc, 0.0)
            charge_energy += add / 100.0 * battery_kwh
            stops += 1
            soc = target
            xs.append(round(dist, 1))
            ys.append(round(soc, 1))
        d = min(step, distance - dist)
        soc -= d * pct_per_km
        dist += d
    xs.append(round(distance, 1))
    ys.append(max(round(soc, 1), 0.0))

    charge_time = charge_energy / charger_kw if charger_kw else 0.0
    rows = [
        ["Trip distance", "{} km".format(f.num(distance, 0))],
        ["Energy required", "{} kWh".format(f.num(energy_needed, 1))],
        ["Charging stops", f.int_(stops)],
        ["Energy added en route", "{} kWh".format(f.num(charge_energy, 1))],
        ["Charging time", "{} hrs".format(f.num(charge_time, 1))],
        ["Charging cost", f.money(cost, 0, cur)],
    ]
    return {
        "summary": f.summary("Charging stops needed", stops,
                             "for a {} km trip".format(f.num(distance, 0)), cur, "int"),
        "cards": [
            f.card("Trip energy", energy_needed, "kWh", cur, "num"),
            f.card("Charging stops", stops, "recharge to {}%".format(f.num(target, 0)), cur, "int"),
            f.card("Charging cost", cost, "at ₹{} / kWh".format(f.num(price, 2)), cur),
            f.card("Charging time", charge_time, "hours total", cur, "num"),
        ],
        "stats": [
            f.stat("Full-charge range", "{} km".format(f.num(full_range, 0))),
            f.stat("Usable from start", "{} km".format(f.num(full_range * (start_soc - min_soc) / 100.0, 0))),
        ],
        "chart": f.chart("line", [str(x) for x in xs], [{"label": "Battery SOC (%)", "data": ys, "fill": True}], False),
        "tables": {"trip": f.table(["Item", "Value"], rows, "Trip plan")},
    }


# --------------------------------------------------------------------------- #
# 10. car cost of ownership
# --------------------------------------------------------------------------- #
def car_cost_of_ownership(inputs, schema):
    cur = schema.get("currency", "INR")
    price = max(f.numval(inputs.get("price"), 1000000), 0)
    down = f.clamp(f.numval(inputs.get("down_payment"), 200000), 0, price)
    rate = f.numval(inputs.get("interest"), 9)
    months = int(max(f.numval(inputs.get("tenure_months"), 60), 0))
    insurance = f.numval(inputs.get("insurance"), 30000)
    fuel = f.numval(inputs.get("fuel_monthly"), 8000)
    maintenance = f.numval(inputs.get("maintenance"), 15000)
    registration = f.numval(inputs.get("registration"), 100000)
    resale = f.numval(inputs.get("resale"), 450000)
    km_monthly = f.numval(inputs.get("km_monthly"), 1000)

    loan = max(price - down, 0)
    monthly_emi = emi(loan, rate, months) if months else 0.0
    total_emi = monthly_emi * months
    interest_paid = total_emi - loan
    years = max(months / 12.0, 1.0)

    total_fuel = fuel * 12 * years
    total_insurance = insurance * years
    total_maint = maintenance * years
    total = down + total_emi + total_fuel + total_insurance + total_maint + registration - resale
    total_km = km_monthly * 12 * years
    per_km = total / total_km if total_km else 0.0

    rows = [
        ["Down payment", f.money(down, 0, cur)],
        ["Loan repayment", f.money(total_emi, 0, cur)],
        ["Interest", f.money(interest_paid, 0, cur)],
        ["Fuel", f.money(total_fuel, 0, cur)],
        ["Insurance", f.money(total_insurance, 0, cur)],
        ["Maintenance", f.money(total_maint, 0, cur)],
        ["Registration & taxes", f.money(registration, 0, cur)],
        ["Resale value (less)", f.money(-resale, 0, cur)],
        ["Total cost of ownership", f.money(total, 0, cur)],
    ]
    yearly = []
    for y in range(1, int(math.ceil(years)) + 1):
        yearly.append([str(y), f.money(monthly_emi * 12 if y <= years else 0, 0, cur),
                       f.money(fuel * 12, 0, cur), f.money(insurance + maintenance, 0, cur),
                       f.money(monthly_emi * 12 + fuel * 12 + insurance + maintenance, 0, cur)])
    return {
        "summary": f.summary("Total cost of ownership", total,
                             "{} per km over {} years".format(f.money(per_km, 2, cur), f.num(years, 1)), cur),
        "cards": [
            f.card("Monthly EMI", monthly_emi, "" if not months else "for {} months".format(months), cur),
            f.card("Per km cost", per_km, "all-in", cur, "currency2"),
            f.card("Per month", total / (years * 12), "all-in", cur),
            f.card("Interest paid", interest_paid, "{}% p.a.".format(f.num(rate, 1)), cur),
        ],
        "stats": [
            f.stat("Down payment", f.money(down, 0, cur)),
            f.stat("Total distance", "{} km".format(f.int_(total_km))),
        ],
        "tables": {
            "breakup": f.table(["Head", "Amount"], rows, "Cost break-up"),
            "year": f.table(["Year", "EMI", "Fuel", "Insurance + maintenance", "Total"], yearly, "Year-wise cost"),
        },
        "exportTables": ["breakup", "year"],
    }


# --------------------------------------------------------------------------- #
# 11. life in numbers
# --------------------------------------------------------------------------- #
def life_in_numbers(inputs, schema):
    cur = schema.get("currency", "INR")
    age = max(f.numval(inputs.get("age"), 30), 0)
    life = max(f.numval(inputs.get("life_expectancy"), 80), age)
    hr = max(f.numval(inputs.get("resting_hr"), 70), 1)
    sleep = f.clamp(f.numval(inputs.get("sleep_hours"), 8), 0, 24)

    days_lived = age * 365.25
    days_left = max(life - age, 0) * 365.25
    heartbeats = days_lived * 24 * 60 * hr
    breaths = days_lived * 24 * 60 * 16
    slept_hours = days_lived * sleep
    slept_years = slept_hours / (24 * 365.25)
    blinks = days_lived * 24 * 60 * 60 / 4.0
    steps = days_lived * 5000

    rows = [
        ["Days lived", f.int_(days_lived)],
        ["Heartbeats so far", f.int_(heartbeats)],
        ["Breaths so far", f.int_(breaths)],
        ["Hours slept", f.int_(slept_hours)],
        ["Years slept", f.num(slept_years, 1)],
        ["Blinks", f.int_(blinks)],
        ["Steps walked (~5,000/day)", f.int_(steps)],
    ]
    return {
        "summary": f.summary("Your heart has beaten about", f.int_(heartbeats),
                             "times in {} years".format(f.num(age, 0)), cur, "text"),
        "cards": [
            f.card("Days lived", f.int_(days_lived), "", cur, "text"),
            f.card("Hours slept", f.int_(slept_hours), "{} years".format(f.num(slept_years, 1)), cur, "text"),
            f.card("Breaths taken", f.int_(breaths), "~16 / min", cur, "text"),
            f.card("Days remaining (to {})".format(f.num(life, 0)), f.int_(days_left), "", cur, "text"),
        ],
        "stats": [
            f.stat("Blink count", f.int_(blinks)),
            f.stat("Estimated steps", f.int_(steps)),
        ],
        "tables": {"numbers": f.table(["Measure", "Estimate"], rows, "Your life in numbers")},
        "exportTables": ["numbers"],
    }


# --------------------------------------------------------------------------- #
# 12. carbon footprint
# --------------------------------------------------------------------------- #
_DIET_FACTOR = {"vegan": 0.7, "vegetarian": 1.0, "mixed": 1.7, "heavy_meat": 2.5}


def carbon_footprint(inputs, schema):
    cur = schema.get("currency", "INR")
    electricity = f.numval(inputs.get("electricity"), 250)      # kWh / month
    lpg = f.numval(inputs.get("lpg_cylinders"), 1)              # cylinders / month
    petrol = f.numval(inputs.get("petrol"), 20)                 # litres / month
    diesel = f.numval(inputs.get("diesel"), 0)                  # litres / month
    bus_km = f.numval(inputs.get("public_transport"), 100)      # km / month
    flights = f.numval(inputs.get("flights"), 4)                # hours / year
    diet = inputs.get("diet", "mixed")
    household = max(f.numval(inputs.get("household"), 4), 1)

    e_elec = electricity * 12 * 0.82
    e_lpg = lpg * 12 * 14.2 * 2.98
    e_petrol = petrol * 12 * 2.31
    e_diesel = diesel * 12 * 2.68
    e_bus = bus_km * 12 * 0.08
    e_flight = flights * 90.0
    e_diet = _DIET_FACTOR.get(diet, 1.7) * 1000.0

    sources = [
        ("Electricity", e_elec),
        ("LPG", e_lpg),
        ("Petrol", e_petrol),
        ("Diesel", e_diesel),
        ("Public transport", e_bus),
        ("Flights", e_flight),
        ("Food / diet", e_diet),
    ]
    total_kg = sum(v for _, v in sources)
    total_t = total_kg / 1000.0
    per_person = total_t / household
    trees = total_kg / 21.0

    rows = [[name, f.num(v, 0), f.num(v / total_kg * 100, 1) if total_kg else 0] for name, v in sources]
    return {
        "summary": f.summary("Annual carbon footprint", "{} tonnes CO₂e".format(f.num(total_t, 2)),
                             "{} tonnes per person".format(f.num(per_person, 2)), cur, "text"),
        "cards": [
            f.card("Household footprint", total_t, "tonnes / year", cur, "num"),
            f.card("Per person", per_person, "tonnes / year", cur, "num"),
            f.card("Trees to offset", trees, "at 21 kg / tree / year", cur, "num"),
            f.card("Monthly footprint", total_kg / 12.0, "kg CO₂e", cur, "num"),
        ],
        "stats": [
            f.stat("Largest source", max(sources, key=lambda x: x[1])[0] if sources else "—"),
            f.stat("India average", "~1.9 tonnes / person / year"),
        ],
        "chart": f.chart("pie", [name for name, _ in sources], [{"label": "kg CO₂e", "data": [round(v) for _, v in sources]}], False),
        "tables": {"sources": f.table(["Source", "kg CO₂e / year", "% share"], rows, "Emission sources")},
        "exportTables": ["sources"],
    }


# --------------------------------------------------------------------------- #
# 13. rainwater harvesting
# --------------------------------------------------------------------------- #
def rainwater_harvesting(inputs, schema):
    cur = schema.get("currency", "INR")
    area = max(f.numval(inputs.get("roof_area"), 100), 0)
    rainfall = max(f.numval(inputs.get("rainfall"), 900), 0)
    coeff = f.clamp(f.numval(inputs.get("runoff"), 0.8), 0, 1)
    tank = max(f.numval(inputs.get("tank"), 5000), 0)
    people = max(f.numval(inputs.get("household"), 4), 1)
    demand_pp = f.numval(inputs.get("daily_demand"), 135)
    water_cost = f.numval(inputs.get("water_cost"), 50)  # ₹ per 1000 litres

    harvestable = area * rainfall * coeff                # litres / year
    daily_demand = people * demand_pp
    tank_days = tank / daily_demand if daily_demand else 0.0
    annual_days = harvestable / daily_demand if daily_demand else 0.0
    savings = harvestable / 1000.0 * water_cost
    recommended = daily_demand * 15

    rows = [
        ["Roof area", "{} m²".format(f.num(area, 0))],
        ["Annual rainfall", "{} mm".format(f.num(rainfall, 0))],
        ["Runoff coefficient", f.num(coeff, 2)],
        ["Harvestable water / year", "{} litres".format(f.int_(harvestable))],
        ["Household daily demand", "{} litres".format(f.int_(daily_demand))],
        ["Tank provides", "{} days".format(f.num(tank_days, 1))],
        ["Harvest meets demand for", "{} days / year".format(f.num(annual_days, 0))],
        ["Recommended tank", "{} litres".format(f.int_(recommended))],
        ["Annual savings", f.money(savings, 0, cur)],
    ]
    # monthly distribution using an indicative monsoon pattern (percent share)
    pattern = [1, 1, 2, 3, 7, 18, 22, 20, 14, 7, 3, 2]
    labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly = [round(harvestable * p / 100.0) for p in pattern]
    return {
        "summary": f.summary("Harvestable rainwater per year", harvestable,
                             "= {} litres per day on average".format(f.int_(harvestable / 365.0)), cur, "num"),
        "cards": [
            f.card("Harvestable / year", harvestable, "litres", cur, "num"),
            f.card("Tank capacity", tank, "litres", cur, "num"),
            f.card("Tank lasts", tank_days, "days", cur, "num"),
            f.card("Annual savings", savings, "at ₹{} / 1000 L".format(f.num(water_cost, 0)), cur),
        ],
        "stats": [
            f.stat("Recommended tank", "{} litres".format(f.int_(recommended))),
            f.stat("Demand covered", "{} days / year".format(f.num(annual_days, 0))),
        ],
        "chart": f.chart("bar", labels, [{"label": "Litres harvested", "data": monthly}], False),
        "tables": {"summary": f.table(["Item", "Value"], rows, "Harvesting estimate")},
        "exportTables": ["summary"],
    }


# --------------------------------------------------------------------------- #
# 14. tree CO2
# --------------------------------------------------------------------------- #
_TREE_RATE = {"fast": 25.0, "medium": 21.0, "slow": 15.0}


def tree_co2(inputs, schema):
    cur = schema.get("currency", "INR")
    trees = max(f.numval(inputs.get("trees"), 10), 0)
    species = inputs.get("species", "medium")
    rate = _TREE_RATE.get(species, 21.0)
    years = int(max(f.numval(inputs.get("years"), 10), 1))

    annual = trees * rate
    lifetime_years = 40
    lifetime = trees * rate * lifetime_years

    rows = []
    cumulative = 0.0
    for y in range(1, years + 1):
        # young trees sequester less; ramp to maturity by year 10
        factor = min(1.0, 0.3 + 0.07 * y)
        absorbed = annual * factor
        cumulative += absorbed
        rows.append([str(y), f.num(absorbed, 1), f.num(cumulative, 1)])

    car_km = annual / 0.12
    return {
        "summary": f.summary("CO₂ absorbed per year", annual,
                             "by {} trees ({} growth)".format(f.int_(trees), species), cur, "num"),
        "cards": [
            f.card("Annual absorption", annual, "kg CO₂ / year", cur, "num"),
            f.card("Over 40 years", lifetime, "kg CO₂ / year", cur, "num"),
            f.card("Equivalent car km", car_km, "per year", cur, "num"),
            f.card("Flights offset", annual / 90.0, "hours / year", cur, "num"),
        ],
        "stats": [
            f.stat("Trees", f.int_(trees)),
            f.stat("Per tree", "{} kg CO₂ / year".format(f.num(rate, 0))),
        ],
        "chart": f.chart("line", ["Year {}".format(y) for y in range(1, years + 1)],
                         [{"label": "Annual absorption (kg)", "data": [round(annual * min(1.0, 0.3 + 0.07 * y), 1) for y in range(1, years + 1)]},
                          {"label": "Cumulative (kg)", "data": [round(sum(annual * min(1.0, 0.3 + 0.07 * k) for k in range(1, y + 1)), 1) for y in range(1, years + 1)], "dashed": True}], False),
        "tables": {"year": f.table(["Year", "Absorbed (kg)", "Cumulative (kg)"], rows, "Sequestration over time")},
        "exportTables": ["year"],
    }


# --------------------------------------------------------------------------- #
# 15. recipe scaler
# --------------------------------------------------------------------------- #
_QTY_RE = re.compile(
    r"^\s*((?:\d+\s+\d+/\d+)|(?:\d+/\d+)|(?:\d+(?:\.\d+)?)|[½¼¾⅓⅔⅛⅜⅝⅞])\s*(.*)$"
)


def _parse_quantity(token):
    token = token.strip()
    if token in _UNICODE_FRACTIONS:
        return _UNICODE_FRACTIONS[token]
    if " " in token:
        whole, frac = token.split(" ", 1)
        try:
            return float(whole) + _parse_quantity(frac)
        except ValueError:
            return None
    if "/" in token:
        try:
            a, b = token.split("/")
            return float(a) / float(b)
        except (ValueError, ZeroDivisionError):
            return None
    try:
        return float(token)
    except ValueError:
        return None


def recipe_scaler(inputs, schema):
    cur = schema.get("currency", "INR")
    original = max(f.numval(inputs.get("servings"), 4), 0.01)
    desired = max(f.numval(inputs.get("desired_servings"), 8), 0.01)
    text = inputs.get("ingredients") or "2 cups flour\n1 cup sugar\n1/2 tsp salt\n3 eggs\n1.5 cups milk"
    factor = desired / original

    rows = []
    for line in str(text).splitlines():
        line = line.strip()
        if not line:
            continue
        m = _QTY_RE.match(line)
        if m:
            qty = _parse_quantity(m.group(1))
            rest = m.group(2)
            if qty is None:
                rows.append([line, "—", "—"])
            else:
                rows.append([rest or line, _fmt_qty(qty), _fmt_qty(qty * factor)])
        else:
            rows.append([line, "—", "—"])

    return {
        "summary": f.summary("Scale factor", factor,
                             "{} servings from {}".format(_fmt_qty(desired), _fmt_qty(original)), cur, "num"),
        "cards": [
            f.card("Original servings", original, "", cur, "num"),
            f.card("Desired servings", desired, "", cur, "num"),
            f.card("Scale factor", factor, "multiply every ingredient", cur, "num"),
        ],
        "tables": {"ingredients": f.table(["Ingredient", "Original", "Scaled ({} servings)".format(_fmt_qty(desired))], rows, "Scaled ingredients")},
        "exportTables": ["ingredients"],
    }


# --------------------------------------------------------------------------- #
# 16. pet age
# --------------------------------------------------------------------------- #
def pet_age(inputs, schema):
    cur = schema.get("currency", "INR")
    pet_type = inputs.get("pet_type", "dog")
    age = max(f.numval(inputs.get("age"), 3), 0)
    size = inputs.get("size", "medium")

    if pet_type == "cat":
        if age <= 1:
            human = age * 15.0
        elif age <= 2:
            human = 15.0 + (age - 1) * 9.0
        else:
            human = 24.0 + (age - 2) * 4.0
    else:
        rate = {"small": 4.0, "medium": 5.0, "large": 6.0}.get(size, 5.0)
        if age <= 1:
            human = age * 15.0
        elif age <= 2:
            human = 15.0 + (age - 1) * 9.0
        else:
            human = 24.0 + (age - 2) * rate

    if pet_type == "cat":
        stages = [(0.5, "Kitten"), (2, "Junior"), (7, "Prime"), (11, "Mature"), (99, "Senior")]
    else:
        stages = [(0.5, "Puppy"), (2, "Junior"), (7, "Adult"), (10, "Mature"), (99, "Senior")]
    stage = "Senior"
    for limit, name in stages:
        if age <= limit:
            stage = name
            break

    rows = [
        ["Pet type", pet_type.title()],
        ["Age", "{} years".format(f.num(age, 1))],
        ["Human-equivalent age", "{} years".format(f.num(human, 1))],
        ["Life stage", stage],
    ]
    if pet_type == "dog":
        rows.append(["Size", size.title()])
    return {
        "summary": f.summary("Human-equivalent age", "{} years".format(f.num(human, 1)),
                             "{} is {} human years old".format(pet_type.title(), f.num(age, 1)), cur, "text"),
        "cards": [
            f.card("Pet age", age, "years", cur, "num"),
            f.card("Human age", human, "years", cur, "num"),
            f.card("Life stage", stage, "", cur, "text"),
            f.card("In dog-human ratio", human / age if age else 0, "x", cur, "num"),
        ],
        "tables": {"details": f.table(["Item", "Value"], rows, "Pet age details")},
    }


# --------------------------------------------------------------------------- #
# 17. pet food
# --------------------------------------------------------------------------- #
def pet_food(inputs, schema):
    cur = schema.get("currency", "INR")
    pet_type = inputs.get("pet_type", "dog")
    weight = max(f.numval(inputs.get("weight"), 10), 0.1)
    activity = inputs.get("activity", "normal")
    calorie_density = max(f.numval(inputs.get("calorie_density"), 350), 1)  # kcal per 100 g

    factors = {
        "dog": {"low": 1.2, "normal": 1.6, "active": 2.0, "puppy": 2.5},
        "cat": {"low": 1.0, "normal": 1.2, "active": 1.4, "kitten": 2.5},
    }
    factor = factors.get(pet_type, factors["dog"]).get(activity, 1.6)
    rer = 70.0 * (weight ** 0.75)
    mer = rer * factor
    grams = mer / calorie_density * 100.0
    cups = grams / 100.0

    rows = [
        ["Resting energy (RER)", "{} kcal / day".format(f.num(rer, 0))],
        ["Activity factor", f.num(factor, 2)],
        ["Maintenance energy (MER)", "{} kcal / day".format(f.num(mer, 0))],
        ["Food per day", "{} g".format(f.num(grams, 0))],
        ["Food per meal (2 meals)", "{} g".format(f.num(grams / 2.0, 0))],
        ["Approx. cups per day", f.num(cups, 2)],
        ["Food per month", "{} kg".format(f.num(grams * 30.0 / 1000.0, 2))],
    ]
    return {
        "summary": f.summary("Daily calories needed", "{} kcal".format(f.int_(mer)),
                             "for a {} kg {} ({})".format(f.num(weight, 1), pet_type, activity), cur, "text"),
        "cards": [
            f.card("Daily calories", mer, "kcal", cur, "num"),
            f.card("Food per day", grams, "grams", cur, "num"),
            f.card("Per meal", grams / 2.0, "grams (2 meals)", cur, "num"),
            f.card("Food per month", grams * 30.0 / 1000.0, "kg", cur, "num"),
        ],
        "tables": {"details": f.table(["Item", "Value"], rows, "Feeding guide")},
    }


# --------------------------------------------------------------------------- #
# 18. bill splitter
# --------------------------------------------------------------------------- #
def bill_splitter(inputs, schema):
    cur = schema.get("currency", "INR")
    bill = max(f.numval(inputs.get("bill"), 1000), 0)
    tip = f.numval(inputs.get("tip"), 10)
    tax = f.numval(inputs.get("tax"), 5)
    people = int(max(f.numval(inputs.get("people"), 4), 1))

    tax_amt = bill * tax / 100.0
    subtotal = bill + tax_amt
    tip_amt = subtotal * tip / 100.0
    total = subtotal + tip_amt
    per_person = total / people

    rows = [
        ["Bill amount", f.money(bill, 2, cur)],
        ["Tax ({}%)".format(f.num(tax, 1)), f.money(tax_amt, 2, cur)],
        ["Tip ({}%)".format(f.num(tip, 1)), f.money(tip_amt, 2, cur)],
        ["Total", f.money(total, 2, cur)],
        ["Each person pays", f.money(per_person, 2, cur)],
    ]
    return {
        "summary": f.summary("Each person pays", per_person,
                             "total {} split {} ways".format(f.money(total, 2, cur), people), cur),
        "cards": [f.card("Person {}".format(i + 1), per_person, "equal share", cur) for i in range(min(people, 6))],
        "stats": [
            f.stat("Total bill", f.money(total, 2, cur)),
            f.stat("Tip + tax", f.money(tip_amt + tax_amt, 2, cur)),
        ],
        "tables": {"breakdown": f.table(["Item", "Amount"], rows, "Bill breakdown")},
    }


# --------------------------------------------------------------------------- #
# 19. meeting time zone planner
# --------------------------------------------------------------------------- #
_TZ_OPTIONS = [
    {"value": "-8", "label": "Los Angeles (UTC−8)"},
    {"value": "-5", "label": "New York (UTC−5)"},
    {"value": "0", "label": "London (UTC+0)"},
    {"value": "1", "label": "Paris / Berlin (UTC+1)"},
    {"value": "3", "label": "Dubai / Moscow (UTC+3)"},
    {"value": "5.5", "label": "India (UTC+5:30)"},
    {"value": "7", "label": "Bangkok / Jakarta (UTC+7)"},
    {"value": "8", "label": "Singapore / Beijing (UTC+8)"},
    {"value": "9", "label": "Tokyo / Seoul (UTC+9)"},
    {"value": "10", "label": "Sydney (UTC+10)"},
]


def meeting_time_zone_planner(inputs, schema):
    cur = schema.get("currency", "INR")
    base_time = inputs.get("base_time") or "15:00"
    try:
        hh, mm = [int(x) for x in str(base_time).split(":")[:2]]
    except (ValueError, AttributeError):
        hh, mm = 15, 0
    base_offset = f.numval(inputs.get("base_offset"), 5.5)
    base_minutes = hh * 60 + mm
    utc_minutes = base_minutes - base_offset * 60

    zones = [
        ("Base city", base_offset),
        ("City 1", f.numval(inputs.get("zone1"), 0)),
        ("City 2", f.numval(inputs.get("zone2"), -5)),
        ("City 3", f.numval(inputs.get("zone3"), -8)),
        ("City 4", f.numval(inputs.get("zone4"), 9)),
    ]
    offset_labels = {float(o["value"]): o["label"] for o in _TZ_OPTIONS}
    rows = []
    labels = []
    for name, off in zones:
        local = utc_minutes + off * 60
        local %= 1440
        label = offset_labels.get(off, "UTC{:+g}".format(off))
        hour = (local // 60) % 24
        suitable = "Good" if 8 <= hour < 20 else ("Early" if 6 <= hour < 8 else ("Late" if 20 <= hour < 23 else "Night"))
        rows.append([name, label, _fmt_time(local), suitable])
        labels.append(name)
    return {
        "summary": f.summary("Meeting time across zones", _fmt_time(base_minutes - base_offset * 60 + base_offset * 60),
                             "base {} local".format(_fmt_time(base_minutes)), cur, "text"),
        "cards": [
            f.card("Base time", _fmt_time(base_minutes), "UTC{:+g}".format(base_offset), cur, "text"),
            f.card("Base city (UTC)", _fmt_time(utc_minutes), "reference", cur, "text"),
        ],
        "tables": {"zones": f.table(["City", "Time zone", "Local time", "Suitability"], rows, "Meeting times")},
        "exportTables": ["zones"],
        "note": "Times are shown in each city's standard offset; check daylight-saving dates before scheduling.",
    }


# --------------------------------------------------------------------------- #
ENGINES = {
    "age-date-difference": age_date_difference,
    "electricity-bill": electricity_bill,
    "rooftop-solar-roi": rooftop_solar_roi,
    "home-energy-simulator": home_energy_simulator,
    "solar-battery-simulator": solar_battery_simulator,
    "discount": discount,
    "fuel-average": fuel_average,
    "fuel-cost-comparison": fuel_cost_comparison,
    "ev-trip-planner": ev_trip_planner,
    "car-cost-of-ownership": car_cost_of_ownership,
    "life-in-numbers": life_in_numbers,
    "carbon-footprint": carbon_footprint,
    "rainwater-harvesting": rainwater_harvesting,
    "tree-co2": tree_co2,
    "recipe-scaler": recipe_scaler,
    "pet-age": pet_age,
    "pet-food": pet_food,
    "bill-splitter": bill_splitter,
    "meeting-time-zone-planner": meeting_time_zone_planner,
}


# --------------------------------------------------------------------------- #
SCHEMAS = [
    {
        "slug": "age-date-difference-calculator", "engine": "age-date-difference", "category": "utility",
        "title": "Age & Date Difference Calculator",
        "h1": "Age & Date Difference Calculator",
        "description": "Find the exact difference between two dates in years, months, days, weeks and total days.",
        "keywords": "age calculator, date difference calculator, days between dates, chronological age",
        "highlights": ["Exact years, months & days", "Total days, weeks and hours", "Handles any date order"],
        "inputs": [
            {"id": "start_date", "label": "From date", "type": "date", "default": "1990-01-01"},
            {"id": "end_date", "label": "To date", "type": "date", "default": ""},
        ],
        "related": ["life-in-numbers-calculator", "pet-age-calculator"],
        "content": {
            "how_it_works": ["The calculator subtracts the earlier date from the later one, borrowing days from the previous month and months from the previous year."],
            "formula": "Years, months, days = calendar difference; total days = later date − earlier date",
            "how_to": ["Pick the earlier date in “From date”.", "Pick the later date in “To date” (leave blank for today).", "Read the exact age and the totals below."],
            "faq": [{"q": "Does it count the end date?", "a": "It counts complete days between the two dates; the end day itself is not added as an extra day."}],
        },
    },
    {
        "slug": "electricity-bill-calculator", "engine": "electricity-bill", "category": "utility",
        "title": "Electricity Bill Calculator",
        "h1": "Electricity Bill Calculator",
        "description": "Estimate your power bill from units consumed using telescopic slab rates, fixed charges and duty.",
        "keywords": "electricity bill calculator, unit rate, slab tariff, power bill, energy charges",
        "highlights": ["Editable slab limits and rates", "Fixed charge and duty", "Slab-wise break-up table"],
        "inputs": [
            {"id": "units", "label": "Units consumed (kWh)", "type": "number", "default": 250, "min": 0, "max": 100000, "step": 1, "slider": True},
            {"id": "slab1_limit", "label": "Slab 1 up to", "type": "number", "default": 100, "min": 0, "max": 1000, "step": 10},
            {"id": "rate1", "label": "Slab 1 rate", "type": "number", "default": 4, "min": 0, "max": 50, "step": 0.1},
            {"id": "slab2_limit", "label": "Slab 2 up to", "type": "number", "default": 200, "min": 0, "max": 5000, "step": 10},
            {"id": "rate2", "label": "Slab 2 rate", "type": "number", "default": 6, "min": 0, "max": 50, "step": 0.1},
            {"id": "slab3_limit", "label": "Slab 3 up to", "type": "number", "default": 500, "min": 0, "max": 50000, "step": 50},
            {"id": "rate3", "label": "Slab 3 rate", "type": "number", "default": 7.5, "min": 0, "max": 50, "step": 0.1},
            {"id": "rate4", "label": "Above slab 3 rate", "type": "number", "default": 9, "min": 0, "max": 50, "step": 0.1},
            {"id": "fixed_charge", "label": "Fixed / meter charge", "type": "number", "default": 50, "min": 0, "max": 5000, "step": 10},
            {"id": "duty", "label": "Duty / tax", "type": "number", "default": 5, "min": 0, "max": 50, "step": 0.5},
        ],
        "related": ["home-energy-simulator", "rooftop-solar-roi-calculator"],
        "content": {
            "how_it_works": ["Consumption is charged telescopically: the first block at one rate, the next block at a higher rate, and so on.", "Fixed charges and electricity duty are then added."],
            "formula": "Bill = Σ(slab units × slab rate) + fixed charge + duty% × (energy + fixed)",
            "how_to": ["Enter units from your meter reading.", "Set the slab limits and rates from your state tariff order.", "Add fixed charges and duty, then read the total."],
            "faq": [{"q": "Why is my tariff different?", "a": "Every state and distribution company has its own slabs, fixed charges and duty; edit the rates to match yours."}],
        },
    },
    {
        "slug": "rooftop-solar-roi-calculator", "engine": "rooftop-solar-roi", "category": "utility",
        "title": "Rooftop Solar ROI Calculator (PM Surya Ghar)",
        "h1": "Rooftop Solar ROI Calculator",
        "description": "Work out your rooftop solar cost, PM Surya Ghar subsidy, payback period and 25-year savings.",
        "keywords": "rooftop solar calculator, solar subsidy, pm surya ghar, solar payback, solar roi",
        "highlights": ["PM Surya Ghar subsidy", "Payback and ROI", "Year-wise savings chart"],
        "inputs": [
            {"id": "capacity", "label": "System size", "type": "number", "default": 3, "unit": "kW", "min": 1, "max": 100, "step": 0.5, "slider": True},
            {"id": "cost_per_kw", "label": "Cost per kW", "type": "number", "default": 55000, "min": 10000, "max": 200000, "step": 1000},
            {"id": "generation", "label": "Generation", "type": "number", "default": 4, "unit": "kWh/kW/day", "min": 2, "max": 7, "step": 0.1},
            {"id": "tariff", "label": "Your tariff", "type": "number", "default": 8, "min": 1, "max": 30, "step": 0.5},
            {"id": "degradation", "label": "Panel degradation", "type": "number", "default": 0.5, "unit": "%/year", "min": 0, "max": 3, "step": 0.1},
            {"id": "maintenance", "label": "Yearly maintenance", "type": "number", "default": 1500, "min": 0, "max": 100000, "step": 500},
            {"id": "years", "label": "Analysis period", "type": "number", "default": 25, "unit": "years", "min": 5, "max": 30, "step": 1},
        ],
        "related": ["solar-battery-simulator", "electricity-bill-calculator"],
        "content": {
            "how_it_works": ["The subsidy is applied to the system cost, then annual generation multiplied by your tariff gives yearly savings, adjusted for panel degradation."],
            "formula": "Annual savings = kW × kWh/kW/day × 365 × tariff; Payback = net cost ÷ annual savings",
            "how_to": ["Enter the system size you plan to install.", "Keep 4–4.5 units per kW per day for most of India.", "Enter your per-unit tariff to see the payback."],
            "faq": [
                {"q": "How much subsidy does PM Surya Ghar give?", "a": "₹30,000 per kW for the first 2 kW and ₹18,000 for the 3rd kW, capped at ₹78,000 for systems of 3 kW and above."},
                {"q": "Does the subsidy cover batteries?", "a": "No. The central subsidy applies to the solar panels and grid-tied inverter, not to storage batteries."},
            ],
        },
    },
    {
        "slug": "home-energy-simulator", "engine": "home-energy-simulator", "category": "utility",
        "title": "Home Energy Simulator",
        "h1": "Home Energy Simulator",
        "description": "Add up every appliance to see daily and monthly electricity use, cost and your biggest loads.",
        "keywords": "home energy calculator, appliance consumption, electricity usage simulator, kwh cost",
        "highlights": ["Appliance-by-appliance table", "Daily & monthly cost", "Bar chart of biggest loads"],
        "inputs": [
            {"id": "ac_watts", "label": "AC — watts", "type": "number", "default": 1500, "min": 0, "max": 5000, "step": 50},
            {"id": "ac_hours", "label": "AC — hours/day", "type": "number", "default": 8, "min": 0, "max": 24, "step": 0.5},
            {"id": "fridge_watts", "label": "Fridge — watts", "type": "number", "default": 150, "min": 0, "max": 1000, "step": 10},
            {"id": "fridge_hours", "label": "Fridge — hours/day", "type": "number", "default": 24, "min": 0, "max": 24, "step": 0.5},
            {"id": "fan_watts", "label": "Fans — watts", "type": "number", "default": 75, "min": 0, "max": 500, "step": 5},
            {"id": "fan_hours", "label": "Fans — hours/day", "type": "number", "default": 12, "min": 0, "max": 24, "step": 0.5},
            {"id": "lights_watts", "label": "Lights — watts", "type": "number", "default": 60, "min": 0, "max": 1000, "step": 5},
            {"id": "lights_hours", "label": "Lights — hours/day", "type": "number", "default": 6, "min": 0, "max": 24, "step": 0.5},
            {"id": "tv_watts", "label": "TV — watts", "type": "number", "default": 100, "min": 0, "max": 1000, "step": 10},
            {"id": "tv_hours", "label": "TV — hours/day", "type": "number", "default": 5, "min": 0, "max": 24, "step": 0.5},
            {"id": "washing_watts", "label": "Washing machine — watts", "type": "number", "default": 500, "min": 0, "max": 3000, "step": 50},
            {"id": "washing_hours", "label": "Washing machine — hours/day", "type": "number", "default": 1, "min": 0, "max": 6, "step": 0.5},
            {"id": "tariff", "label": "Electricity rate", "type": "number", "default": 8, "min": 1, "max": 30, "step": 0.5},
            {"id": "days", "label": "Billing days", "type": "number", "default": 30, "min": 1, "max": 31, "step": 1},
        ],
        "related": ["electricity-bill-calculator", "solar-battery-simulator"],
        "content": {
            "how_it_works": ["Each appliance's energy is watts × hours ÷ 1000. Summing them gives daily consumption; multiplying by days and tariff gives the bill."],
            "formula": "kWh/day = Σ(watts × hours ÷ 1000); Monthly cost = kWh/day × days × tariff",
            "how_to": ["Enter realistic wattage (check the appliance label).", "Set the average hours of use each day.", "Compare the chart to find what to switch off first."],
            "faq": [{"q": "Why is my actual bill higher?", "a": "Standby loads, inverter losses and seasonal use are not always captured; use real usage patterns for accuracy."}],
        },
    },
    {
        "slug": "solar-battery-simulator", "engine": "solar-battery-simulator", "category": "utility",
        "title": "Solar + Battery Simulator",
        "h1": "Solar + Battery Simulator",
        "description": "Simulate a full day of solar generation, home load and battery charging in an hour-by-hour profile.",
        "keywords": "solar battery simulator, hourly solar profile, self consumption, battery soc, grid import",
        "highlights": ["24-hour generation & load chart", "Battery state-of-charge", "Grid import vs export"],
        "inputs": [
            {"id": "solar", "label": "Solar capacity", "type": "number", "default": 3, "unit": "kW", "min": 0, "max": 50, "step": 0.5, "slider": True},
            {"id": "battery", "label": "Battery capacity", "type": "number", "default": 5, "unit": "kWh", "min": 0, "max": 100, "step": 0.5, "slider": True},
            {"id": "day_load", "label": "Day-time load", "type": "number", "default": 0.6, "unit": "kW", "min": 0, "max": 20, "step": 0.1},
            {"id": "night_load", "label": "Night-time load", "type": "number", "default": 0.4, "unit": "kW", "min": 0, "max": 20, "step": 0.1},
            {"id": "sunrise", "label": "Sunrise hour", "type": "number", "default": 6, "min": 0, "max": 12, "step": 1},
            {"id": "sunset", "label": "Sunset hour", "type": "number", "default": 18, "min": 12, "max": 24, "step": 1},
            {"id": "tariff", "label": "Electricity rate", "type": "number", "default": 8, "min": 1, "max": 30, "step": 0.5},
        ],
        "related": ["rooftop-solar-roi-calculator", "home-energy-simulator"],
        "content": {
            "how_it_works": ["Solar output follows a sine curve between sunrise and sunset. Surplus charges the battery; any shortfall is drawn from the battery and then the grid."],
            "formula": "Solar(h) = kW × sin(π × (h − sunrise) ÷ (sunset − sunrise)) during daylight",
            "how_to": ["Set your solar array and battery sizes.", "Adjust day and night loads to match your home.", "Read the hourly chart to see when you import from the grid."],
            "faq": [{"q": "Where does surplus solar go?", "a": "First it charges the battery; any remaining energy is assumed exported to the grid (credited at half the tariff here)."}],
        },
    },
    {
        "slug": "discount-calculator", "engine": "discount", "category": "utility",
        "title": "Discount Calculator",
        "h1": "Discount Calculator",
        "description": "Find the final price after one or two stacked discounts and optional tax.",
        "keywords": "discount calculator, percentage off, sale price, effective discount",
        "highlights": ["Stacked discounts", "Optional tax", "Effective discount %"],
        "inputs": [
            {"id": "price", "label": "Original price", "type": "number", "default": 2000, "min": 0, "max": 100000000, "step": 50, "slider": True},
            {"id": "discount", "label": "Discount", "type": "number", "default": 20, "unit": "%", "min": 0, "max": 100, "step": 1, "slider": True},
            {"id": "extra_discount", "label": "Extra discount", "type": "number", "default": 0, "unit": "%", "min": 0, "max": 100, "step": 1},
            {"id": "tax", "label": "Tax on final price", "type": "number", "default": 0, "unit": "%", "min": 0, "max": 50, "step": 0.5},
        ],
        "related": ["bill-splitter", "fuel-cost-comparison-calculator"],
        "content": {
            "how_it_works": ["Each discount is applied to the already-reduced price, so two 10% discounts equal 19%, not 20%."],
            "formula": "Final = price × (1 − d₁/100) × (1 − d₂/100) × (1 + tax/100)",
            "how_to": ["Enter the marked price.", "Add one or two discounts.", "Add tax if the final price is taxed."],
            "faq": [{"q": "Why isn't 20% + 10% equal to 30%?", "a": "The second discount applies to the reduced price, so the combined effect is slightly less than the sum."}],
        },
    },
    {
        "slug": "fuel-average-calculator", "engine": "fuel-average", "category": "utility",
        "title": "Fuel Average Calculator",
        "h1": "Fuel Average Calculator",
        "description": "Work out mileage in km/l and your cost per km and per 100 km.",
        "keywords": "fuel average calculator, mileage calculator, km per litre, cost per km",
        "highlights": ["Mileage in km/l", "Cost per km", "Trip cost estimate"],
        "inputs": [
            {"id": "distance", "label": "Distance travelled", "type": "number", "default": 450, "unit": "km", "min": 0, "max": 100000, "step": 10, "slider": True},
            {"id": "fuel", "label": "Fuel used", "type": "number", "default": 30, "unit": "litres", "min": 0, "max": 10000, "step": 0.5, "slider": True},
            {"id": "price", "label": "Fuel price", "type": "number", "default": 105, "unit": "₹/litre", "min": 1, "max": 300, "step": 1},
            {"id": "trip_distance", "label": "Planned trip (optional)", "type": "number", "default": 0, "unit": "km", "min": 0, "max": 100000, "step": 10},
        ],
        "related": ["fuel-cost-comparison-calculator", "ev-trip-planner"],
        "content": {
            "how_it_works": ["Mileage is simply distance divided by fuel used. Dividing price by mileage gives cost per kilometre."],
            "formula": "Mileage = distance ÷ fuel; Cost/km = price ÷ mileage",
            "how_to": ["Fill the tank and note the odometer.", "Next fill-up, note the distance and litres added.", "Enter both to get the true mileage."],
            "faq": [{"q": "Tank-to-tank or full-tank method?", "a": "The full-tank method (fill to full twice) gives the most accurate mileage."}],
        },
    },
    {
        "slug": "fuel-cost-comparison-calculator", "engine": "fuel-cost-comparison", "category": "utility",
        "title": "Petrol vs Diesel vs CNG vs EV Cost Calculator",
        "h1": "Fuel Cost Comparison Calculator",
        "description": "Compare running cost per km and per month across petrol, diesel, CNG and electric vehicles.",
        "keywords": "petrol vs diesel, cng vs petrol, ev running cost, fuel cost comparison",
        "highlights": ["Per-km and per-month cost", "Four fuels compared", "Bar chart of running cost"],
        "inputs": [
            {"id": "monthly_km", "label": "Distance per month", "type": "number", "default": 1000, "unit": "km", "min": 0, "max": 20000, "step": 50, "slider": True},
            {"id": "petrol_price", "label": "Petrol price", "type": "number", "default": 105, "unit": "₹/litre", "min": 1, "max": 300, "step": 1},
            {"id": "petrol_mileage", "label": "Petrol mileage", "type": "number", "default": 15, "unit": "km/l", "min": 1, "max": 40, "step": 0.5},
            {"id": "diesel_price", "label": "Diesel price", "type": "number", "default": 92, "unit": "₹/litre", "min": 1, "max": 300, "step": 1},
            {"id": "diesel_mileage", "label": "Diesel mileage", "type": "number", "default": 18, "unit": "km/l", "min": 1, "max": 40, "step": 0.5},
            {"id": "cng_price", "label": "CNG price", "type": "number", "default": 76, "unit": "₹/kg", "min": 1, "max": 300, "step": 1},
            {"id": "cng_mileage", "label": "CNG mileage", "type": "number", "default": 25, "unit": "km/kg", "min": 1, "max": 50, "step": 0.5},
            {"id": "ev_price", "label": "Electricity price", "type": "number", "default": 8, "unit": "₹/kWh", "min": 1, "max": 30, "step": 0.5},
            {"id": "ev_efficiency", "label": "EV efficiency", "type": "number", "default": 6, "unit": "km/kWh", "min": 1, "max": 15, "step": 0.5},
        ],
        "related": ["ev-trip-planner", "car-cost-of-ownership-calculator", "fuel-average-calculator"],
        "content": {
            "how_it_works": ["Each fuel's cost per km is price divided by mileage. Multiplying by monthly distance gives the monthly running cost."],
            "formula": "Cost/km = fuel price ÷ mileage; Monthly = cost/km × monthly km",
            "how_to": ["Enter current pump prices.", "Use real-world mileage (city mileage is lower than claimed).", "Compare the bar chart to pick the cheapest fuel."],
            "faq": [{"q": "Does this include maintenance?", "a": "No. It compares only running fuel cost; see the car cost of ownership calculator for the full picture."}],
        },
    },
    {
        "slug": "ev-trip-planner", "engine": "ev-trip-planner", "category": "utility",
        "title": "EV Trip Planner",
        "h1": "EV Trip Planner",
        "description": "Plan an electric-car road trip: charging stops, energy needed, cost and battery state-of-charge.",
        "keywords": "ev trip planner, electric car charging stops, ev range calculator, charging cost",
        "highlights": ["Number of charging stops", "Energy and cost", "Battery SOC over distance"],
        "inputs": [
            {"id": "distance", "label": "Trip distance", "type": "number", "default": 300, "unit": "km", "min": 1, "max": 5000, "step": 10, "slider": True},
            {"id": "battery", "label": "Battery capacity", "type": "number", "default": 40, "unit": "kWh", "min": 5, "max": 150, "step": 1},
            {"id": "efficiency", "label": "Efficiency", "type": "number", "default": 6, "unit": "km/kWh", "min": 2, "max": 15, "step": 0.5},
            {"id": "start_soc", "label": "Starting charge", "type": "number", "default": 100, "unit": "%", "min": 1, "max": 100, "step": 5},
            {"id": "min_soc", "label": "Minimum charge", "type": "number", "default": 15, "unit": "%", "min": 0, "max": 50, "step": 5},
            {"id": "charger_power", "label": "Charger power", "type": "number", "default": 50, "unit": "kW", "min": 1, "max": 350, "step": 1},
            {"id": "price", "label": "Electricity price", "type": "number", "default": 8, "unit": "₹/kWh", "min": 1, "max": 40, "step": 0.5},
        ],
        "related": ["fuel-cost-comparison-calculator", "car-cost-of-ownership-calculator"],
        "content": {
            "how_it_works": ["The car consumes a fixed percentage of battery per kilometre. When the charge drops to your minimum, it recharges to 90% at a fast charger."],
            "formula": "Full range = battery kWh × efficiency; Energy = distance ÷ efficiency",
            "how_to": ["Enter the one-way distance.", "Use 5–7 km/kWh for most EVs.", "Set a minimum charge you are comfortable arriving with."],
            "faq": [{"q": "How fast is fast charging?", "a": "A 50 kW charger adds roughly 150–250 km per hour; 150 kW chargers are about three times faster."}],
        },
    },
    {
        "slug": "car-cost-of-ownership-calculator", "engine": "car-cost-of-ownership", "category": "utility",
        "title": "Car Cost of Ownership Calculator",
        "h1": "Car Cost of Ownership Calculator",
        "description": "Add up EMI, fuel, insurance, maintenance and depreciation to get the true cost per km of owning a car.",
        "keywords": "car ownership cost, total cost of ownership, cost per km, car emi, depreciation",
        "highlights": ["All-in monthly and per-km cost", "Loan interest included", "Year-wise running cost"],
        "inputs": [
            {"id": "price", "label": "On-road price", "type": "number", "default": 1000000, "min": 50000, "max": 50000000, "step": 25000, "slider": True},
            {"id": "down_payment", "label": "Down payment", "type": "number", "default": 200000, "min": 0, "max": 50000000, "step": 25000},
            {"id": "interest", "label": "Loan interest", "type": "number", "default": 9, "unit": "% p.a.", "min": 0, "max": 25, "step": 0.25},
            {"id": "tenure_months", "label": "Loan tenure", "type": "number", "default": 60, "unit": "months", "min": 0, "max": 120, "step": 6},
            {"id": "insurance", "label": "Insurance", "type": "number", "default": 30000, "unit": "₹/year", "min": 0, "max": 500000, "step": 1000},
            {"id": "fuel_monthly", "label": "Fuel / charging", "type": "number", "default": 8000, "unit": "₹/month", "min": 0, "max": 200000, "step": 500},
            {"id": "maintenance", "label": "Maintenance", "type": "number", "default": 15000, "unit": "₹/year", "min": 0, "max": 500000, "step": 1000},
            {"id": "registration", "label": "Registration & taxes", "type": "number", "default": 100000, "min": 0, "max": 5000000, "step": 5000},
            {"id": "resale", "label": "Resale value", "type": "number", "default": 450000, "min": 0, "max": 50000000, "step": 25000},
            {"id": "km_monthly", "label": "Distance per month", "type": "number", "default": 1000, "unit": "km", "min": 0, "max": 20000, "step": 50},
        ],
        "related": ["fuel-cost-comparison-calculator", "ev-trip-planner"],
        "content": {
            "how_it_works": ["The loan EMI is computed, then fuel, insurance and maintenance are added over the ownership period. The resale value is deducted as a recovery."],
            "formula": "TCO = down payment + EMIs + fuel + insurance + maintenance + registration − resale",
            "how_to": ["Enter the on-road price and how much you pay upfront.", "Use your real monthly running and insurance costs.", "Compare the per-km cost of cars before you buy."],
            "faq": [{"q": "Is depreciation included?", "a": "Yes, indirectly: the purchase price is counted and the expected resale value is deducted."}],
        },
    },
    {
        "slug": "life-in-numbers", "engine": "life-in-numbers", "category": "utility",
        "title": "Life in Numbers Calculator",
        "h1": "Life in Numbers Calculator",
        "description": "See fun lifetime totals: heartbeats, breaths, hours slept, blinks and steps from your age.",
        "keywords": "life in numbers, heartbeats in a lifetime, hours slept, fun age calculator",
        "highlights": ["Heartbeats & breaths", "Years spent sleeping", "Blink and step counts"],
        "inputs": [
            {"id": "age", "label": "Your age", "type": "number", "default": 30, "unit": "years", "min": 0, "max": 120, "step": 1, "slider": True},
            {"id": "life_expectancy", "label": "Life expectancy", "type": "number", "default": 80, "unit": "years", "min": 1, "max": 120, "step": 1},
            {"id": "resting_hr", "label": "Resting heart rate", "type": "number", "default": 70, "unit": "bpm", "min": 30, "max": 120, "step": 1},
            {"id": "sleep_hours", "label": "Sleep per day", "type": "number", "default": 8, "unit": "hours", "min": 0, "max": 24, "step": 0.5},
        ],
        "related": ["age-date-difference-calculator", "pet-age-calculator"],
        "content": {
            "how_it_works": ["Days lived are estimated as age × 365.25. Multiplying by minutes per day and the relevant rate gives each lifetime total."],
            "formula": "Heartbeats = days × 1,440 minutes × resting heart rate",
            "how_to": ["Enter your age and a typical resting heart rate.", "Leave life expectancy at 80 or set your own.", "Scroll the table for the fun totals."],
            "faq": [{"q": "How accurate are these numbers?", "a": "They are rough estimates meant to be fun and thought-provoking, not medical figures."}],
        },
    },
    {
        "slug": "carbon-footprint-calculator", "engine": "carbon-footprint", "category": "utility",
        "title": "Carbon Footprint Calculator",
        "h1": "Carbon Footprint Calculator",
        "description": "Estimate your yearly household carbon footprint from electricity, fuel, travel, flights and diet.",
        "keywords": "carbon footprint calculator, co2 emissions, household emissions, climate impact",
        "highlights": ["Electricity, fuel, travel & diet", "Per-person footprint", "Trees needed to offset"],
        "inputs": [
            {"id": "electricity", "label": "Electricity use", "type": "number", "default": 250, "unit": "kWh/month", "min": 0, "max": 10000, "step": 10, "slider": True},
            {"id": "lpg_cylinders", "label": "LPG cylinders", "type": "number", "default": 1, "unit": "/month", "min": 0, "max": 20, "step": 0.5},
            {"id": "petrol", "label": "Petrol", "type": "number", "default": 20, "unit": "litres/month", "min": 0, "max": 2000, "step": 1},
            {"id": "diesel", "label": "Diesel", "type": "number", "default": 0, "unit": "litres/month", "min": 0, "max": 2000, "step": 1},
            {"id": "public_transport", "label": "Bus / metro travel", "type": "number", "default": 100, "unit": "km/month", "min": 0, "max": 10000, "step": 10},
            {"id": "flights", "label": "Flights", "type": "number", "default": 4, "unit": "hours/year", "min": 0, "max": 500, "step": 1},
            {"id": "diet", "label": "Diet", "type": "select", "default": "mixed", "options": [
                {"value": "vegan", "label": "Vegan"}, {"value": "vegetarian", "label": "Vegetarian"},
                {"value": "mixed", "label": "Mixed / non-veg"}, {"value": "heavy_meat", "label": "Heavy meat"}]},
            {"id": "household", "label": "Household size", "type": "number", "default": 4, "unit": "people", "min": 1, "max": 30, "step": 1},
        ],
        "related": ["tree-co2-calculator", "rainwater-harvesting-calculator"],
        "content": {
            "how_it_works": ["Each activity is multiplied by a standard emission factor — for example 0.82 kg CO₂ per unit of grid electricity and 2.31 kg per litre of petrol."],
            "formula": "Footprint = Σ(activity × emission factor)",
            "how_to": ["Use a typical month's electricity and fuel.", "Enter flight hours for the whole year.", "Compare your per-person number with the India average of ~1.9 tonnes."],
            "faq": [{"q": "What is a good footprint?", "a": "To meet climate goals the world average needs to fall below about 2 tonnes per person per year."}],
        },
    },
    {
        "slug": "rainwater-harvesting-calculator", "engine": "rainwater-harvesting", "category": "utility",
        "title": "Rainwater Harvesting Calculator",
        "h1": "Rainwater Harvesting Calculator",
        "description": "Estimate how much rainwater your roof can capture in a year and the tank size and savings.",
        "keywords": "rainwater harvesting calculator, roof water collection, tank size, water savings",
        "highlights": ["Harvestable litres per year", "Recommended tank size", "Month-wise rainfall chart"],
        "inputs": [
            {"id": "roof_area", "label": "Roof / catchment area", "type": "number", "default": 100, "unit": "m²", "min": 1, "max": 100000, "step": 5, "slider": True},
            {"id": "rainfall", "label": "Annual rainfall", "type": "number", "default": 900, "unit": "mm", "min": 50, "max": 5000, "step": 25, "slider": True},
            {"id": "runoff", "label": "Runoff coefficient", "type": "number", "default": 0.8, "min": 0.1, "max": 1, "step": 0.05},
            {"id": "tank", "label": "Tank capacity", "type": "number", "default": 5000, "unit": "litres", "min": 100, "max": 1000000, "step": 500},
            {"id": "household", "label": "Household size", "type": "number", "default": 4, "unit": "people", "min": 1, "max": 50, "step": 1},
            {"id": "daily_demand", "label": "Water use per person", "type": "number", "default": 135, "unit": "litres/day", "min": 20, "max": 500, "step": 5},
            {"id": "water_cost", "label": "Cost of water", "type": "number", "default": 50, "unit": "₹/1000 L", "min": 0, "max": 2000, "step": 5},
        ],
        "related": ["carbon-footprint-calculator", "tree-co2-calculator"],
        "content": {
            "how_it_works": ["One millimetre of rain on one square metre yields one litre. Multiplying by roof area and a runoff coefficient accounts for losses."],
            "formula": "Harvestable litres = area (m²) × rainfall (mm) × runoff coefficient",
            "how_to": ["Measure the roof footprint (not the sloped surface).", "Use your city's average annual rainfall.", "Set the tank size to see how many days it covers."],
            "faq": [{"q": "What runoff coefficient should I use?", "a": "0.8–0.9 for concrete or tiled roofs, and about 0.7 for rough surfaces."}],
        },
    },
    {
        "slug": "tree-co2-calculator", "engine": "tree-co2", "category": "utility",
        "title": "Tree CO₂ Calculator",
        "h1": "Tree CO₂ Calculator",
        "description": "See how much carbon dioxide trees absorb over time and what it offsets in car travel and flights.",
        "keywords": "tree co2 calculator, carbon sequestration, trees offset, climate",
        "highlights": ["Annual and lifetime absorption", "Car-km equivalent", "Growth over time chart"],
        "inputs": [
            {"id": "trees", "label": "Number of trees", "type": "number", "default": 10, "min": 1, "max": 1000000, "step": 1, "slider": True},
            {"id": "species", "label": "Growth rate", "type": "select", "default": "medium", "options": [
                {"value": "fast", "label": "Fast growing (25 kg/yr)"},
                {"value": "medium", "label": "Medium (21 kg/yr)"},
                {"value": "slow", "label": "Slow growing (15 kg/yr)"}]},
            {"id": "years", "label": "Projection period", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 40, "step": 1},
        ],
        "related": ["carbon-footprint-calculator", "rainwater-harvesting-calculator"],
        "content": {
            "how_it_works": ["A mature tree sequesters roughly 21 kg of CO₂ a year. Young trees absorb less until they reach maturity, which the projection models."],
            "formula": "CO₂ absorbed/year = number of trees × species rate",
            "how_to": ["Enter how many trees you have or plan to plant.", "Choose their growth rate.", "See the offsets and the growth chart."],
            "faq": [{"q": "How many trees offset one car?", "a": "A typical car emits about 4.6 tonnes of CO₂ a year, needing roughly 220 mature trees to offset."}],
        },
    },
    {
        "slug": "recipe-scaler", "engine": "recipe-scaler", "category": "utility",
        "title": "Recipe Scaler",
        "h1": "Recipe Scaler",
        "description": "Scale any recipe up or down to your serving count — quantities are multiplied automatically.",
        "keywords": "recipe scaler, recipe converter, serving calculator, multiply ingredients",
        "highlights": ["Scales by servings", "Handles fractions", "Instant ingredient table"],
        "inputs": [
            {"id": "servings", "label": "Original servings", "type": "number", "default": 4, "min": 0.5, "max": 500, "step": 0.5},
            {"id": "desired_servings", "label": "Desired servings", "type": "number", "default": 8, "min": 0.5, "max": 500, "step": 0.5},
            {"id": "ingredients", "label": "Ingredients (one per line, quantity first)", "type": "text", "default": "2 cups flour\n1 cup sugar\n1/2 tsp salt\n3 eggs\n1.5 cups milk"},
        ],
        "related": ["bill-splitter", "discount-calculator"],
        "content": {
            "how_it_works": ["The scale factor is the desired servings divided by the original. Every leading quantity is multiplied by this factor."],
            "formula": "Scaled quantity = original quantity × (desired servings ÷ original servings)",
            "how_to": ["Enter the original and desired number of servings.", "List each ingredient with its quantity first (e.g. “1/2 cup sugar”).", "Copy the scaled quantities from the table."],
            "faq": [{"q": "Does it handle fractions?", "a": "Yes — write them as 1/2 or 1 1/2; unicode fractions like ½ are also recognised."}],
        },
    },
    {
        "slug": "pet-age-calculator", "engine": "pet-age", "category": "utility",
        "title": "Pet Age Calculator (Dog & Cat Years)",
        "h1": "Pet Age Calculator",
        "description": "Convert dog or cat age to human-equivalent years using modern life-stage formulas.",
        "keywords": "dog age calculator, cat age calculator, dog years, pet age",
        "highlights": ["Dog & cat years", "Size-aware for dogs", "Life stage"],
        "inputs": [
            {"id": "pet_type", "label": "Pet", "type": "radio", "default": "dog", "options": ["dog", "cat"]},
            {"id": "age", "label": "Pet age", "type": "number", "default": 3, "unit": "years", "min": 0, "max": 40, "step": 0.5, "slider": True},
            {"id": "size", "label": "Dog size (dogs only)", "type": "radio", "default": "medium", "options": ["small", "medium", "large"]},
        ],
        "related": ["pet-food-calculator", "age-date-difference-calculator"],
        "content": {
            "how_it_works": ["The first pet year equals about 15 human years and the second adds 9. After that, each year adds 4–6 human years depending on size."],
            "formula": "Year 1 = 15; year 2 adds 9; then +4 (small), +5 (medium) or +6 (large) per year",
            "how_to": ["Choose dog or cat.", "Enter the pet's age.", "For dogs, pick a size to refine the estimate."],
            "faq": [{"q": "Is “1 dog year = 7 human years” correct?", "a": "No. That old rule ignores the rapid ageing of the first two years; the modern formula is much more accurate."}],
        },
    },
    {
        "slug": "pet-food-calculator", "engine": "pet-food", "category": "utility",
        "title": "Pet Food Calculator",
        "h1": "Pet Food Calculator",
        "description": "Find how many calories and grams of food your dog or cat needs each day.",
        "keywords": "pet food calculator, dog calories, cat calories, feeding guide, mer rer",
        "highlights": ["Daily calories (MER)", "Food in grams and cups", "Activity-adjusted"],
        "inputs": [
            {"id": "pet_type", "label": "Pet", "type": "radio", "default": "dog", "options": ["dog", "cat"]},
            {"id": "weight", "label": "Body weight", "type": "number", "default": 10, "unit": "kg", "min": 0.5, "max": 100, "step": 0.5, "slider": True},
            {"id": "activity", "label": "Activity / life stage", "type": "select", "default": "normal", "options": [
                {"value": "low", "label": "Low / neutered"}, {"value": "normal", "label": "Normal"},
                {"value": "active", "label": "Active / working"}]},
            {"id": "calorie_density", "label": "Food energy", "type": "number", "default": 350, "unit": "kcal/100 g", "min": 100, "max": 600, "step": 10},
        ],
        "related": ["pet-age-calculator", "bill-splitter"],
        "content": {
            "how_it_works": ["Resting energy requirement (RER) is 70 × weight^0.75. Multiplying by an activity factor gives maintenance energy (MER), converted to grams using the food's calorie density."],
            "formula": "RER = 70 × weight(kg)^0.75; MER = RER × activity factor",
            "how_to": ["Enter your pet's weight and activity level.", "Read the food energy from the pack.", "Split the daily amount into two meals."],
            "faq": [{"q": "Should I follow this exactly?", "a": "Use it as a starting point — adjust based on body condition and your vet's advice."}],
        },
    },
    {
        "slug": "bill-splitter", "engine": "bill-splitter", "category": "utility",
        "title": "Bill Splitter",
        "h1": "Bill Splitter",
        "description": "Split a restaurant bill with tax and tip evenly between any number of people.",
        "keywords": "bill splitter, split bill calculator, tip calculator, share restaurant bill",
        "highlights": ["Tax and tip included", "Per-person amount", "Works for any group size"],
        "inputs": [
            {"id": "bill", "label": "Bill amount", "type": "number", "default": 1000, "min": 0, "max": 10000000, "step": 50, "slider": True},
            {"id": "tax", "label": "Tax", "type": "number", "default": 5, "unit": "%", "min": 0, "max": 50, "step": 0.5},
            {"id": "tip", "label": "Tip", "type": "number", "default": 10, "unit": "%", "min": 0, "max": 50, "step": 1, "slider": True},
            {"id": "people", "label": "Number of people", "type": "number", "default": 4, "min": 1, "max": 100, "step": 1, "slider": True},
        ],
        "related": ["discount-calculator", "meeting-time-zone-planner"],
        "content": {
            "how_it_works": ["Tax is added to the bill, the tip is calculated on the taxed amount, and the total is divided equally by the number of people."],
            "formula": "Per person = (bill × (1 + tax) × (1 + tip)) ÷ people",
            "how_to": ["Enter the bill before tax.", "Add the tax rate and your preferred tip.", "Set how many people are sharing."],
            "faq": [{"q": "Should tip be on the pre-tax amount?", "a": "Convention varies; this tool tips on the taxed total, which is common in India."}],
        },
    },
    {
        "slug": "meeting-time-zone-planner", "engine": "meeting-time-zone-planner", "category": "utility",
        "title": "Meeting Time Zone Planner",
        "h1": "Meeting Time Zone Planner",
        "description": "Find a meeting time that works across time zones and see local times for every participant.",
        "keywords": "time zone planner, meeting scheduler, world clock, timezone converter",
        "highlights": ["Four cities at once", "Local time and suitability", "Base city in your zone"],
        "inputs": [
            {"id": "base_time", "label": "Base local time (HH:MM, 24h)", "type": "text", "default": "15:00"},
            {"id": "base_offset", "label": "Base time zone", "type": "select", "default": "5.5", "options": _TZ_OPTIONS},
            {"id": "zone1", "label": "City 1 time zone", "type": "select", "default": "0", "options": _TZ_OPTIONS},
            {"id": "zone2", "label": "City 2 time zone", "type": "select", "default": "-5", "options": _TZ_OPTIONS},
            {"id": "zone3", "label": "City 3 time zone", "type": "select", "default": "-8", "options": _TZ_OPTIONS},
            {"id": "zone4", "label": "City 4 time zone", "type": "select", "default": "9", "options": _TZ_OPTIONS},
        ],
        "related": ["bill-splitter", "age-date-difference-calculator"],
        "content": {
            "how_it_works": ["The base time is converted to UTC using the base offset, then back to local time for each city using its offset."],
            "formula": "City time = base time − base offset + city offset",
            "how_to": ["Type the time in your own zone.", "Set your base time zone.", "Pick the time zones of the other participants and find an overlap."],
            "faq": [{"q": "Does it handle daylight saving?", "a": "It uses fixed standard offsets; add an hour manually where daylight saving is in force."}],
        },
    },
]
