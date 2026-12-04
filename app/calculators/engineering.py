"""Engineering, construction, electrical, computing & science calculators.

Every calculator here follows the same contract as the rest of the app: a schema dict
describes the inputs, and an engine function turns the coerced inputs into a JSON
view-model built with the helpers in ``app.engine.format``.
"""
import ipaddress
import math
from collections import Counter
from datetime import datetime, timedelta, timezone

from ..engine import format as f


# --------------------------------------------------------------------------- #
# shared helpers
# --------------------------------------------------------------------------- #
def _cur(schema):
    return schema.get("currency", "INR")


def _content(how, formula, how_to, faq):
    """Assemble the standard ``content`` block for a schema."""
    return {
        "how_it_works": how if isinstance(how, list) else [how],
        "formula": formula,
        "how_to": how_to,
        "faq": faq,
    }


_BREAKERS = [6, 10, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630]
_WIRE = [1, 1.5, 2.5, 4, 6, 10, 16, 25, 35, 50, 70, 95, 120, 150, 185, 240]
_E12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82]
_RCOLORS = ["black", "brown", "red", "orange", "yellow", "green", "blue", "violet", "grey", "white"]
_RDIGIT = {c: i for i, c in enumerate(_RCOLORS)}


def _next_from(seq, x):
    for v in seq:
        if v >= x:
            return v
    return seq[-1]


def _hms(sec):
    sec = int(round(sec))
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    if h:
        return "{}h {}m {}s".format(h, m, s)
    if m:
        return "{}m {}s".format(m, s)
    return "{}s".format(s)


# --------------------------------------------------------------------------- #
# 1. percentage
# --------------------------------------------------------------------------- #
def percentage(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "of")
    x = f.numval(inputs.get("x"), 0)
    y = f.numval(inputs.get("y"), 0)
    if mode == "is":
        result = (x / y * 100.0) if y else 0.0
        label = "{} is this % of {}".format(f.num(x, 4), f.num(y, 4))
        summary = f.summary(label, f.pct(result, 4), "", cur, "text")
        cards = [f.card("Value", f.num(x, 4), "", cur, "text"),
                 f.card("Total", f.num(y, 4), "", cur, "text"),
                 f.card("Percentage", f.pct(result, 4), "", cur, "text")]
        formula = "Percentage = (X ÷ Y) × 100"
    elif mode == "change":
        result = ((y - x) / x * 100.0) if x else 0.0
        label = "Percentage change from {} to {}".format(f.num(x, 4), f.num(y, 4))
        summary = f.summary(label, f.pct(result, 4), "", cur, "text")
        cards = [f.card("Original", f.num(x, 4), "", cur, "text"),
                 f.card("New value", f.num(y, 4), "", cur, "text"),
                 f.card("Change", f.pct(result, 4), "", cur, "text")]
        formula = "Change % = ((Y − X) ÷ X) × 100"
    else:
        result = x / 100.0 * y
        label = "{}% of {}".format(f.num(x, 4), f.num(y, 4))
        summary = f.summary(label, f.num(result, 4), "", cur, "text")
        cards = [f.card("Percentage", f.num(x, 2), "", cur, "text"),
                 f.card("Of value", f.num(y, 4), "", cur, "text"),
                 f.card("Result", f.num(result, 4), "", cur, "text")]
        formula = "Result = (X ÷ 100) × Y"
    rows = [["X", f.num(x, 4)], ["Y", f.num(y, 4)], ["Result", f.num(result, 4)]]
    return {
        "summary": summary,
        "cards": cards,
        "tables": {"values": f.table(["Item", "Value"], rows, "Values")},
        "note": formula,
    }


# --------------------------------------------------------------------------- #
# 2. ohm's law
# --------------------------------------------------------------------------- #
def ohms_law(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "vi")
    a = f.numval(inputs.get("a"), 0)
    b = f.numval(inputs.get("b"), 0)
    if mode == "vr":
        v, r = a, b
        i = v / r if r else 0.0
        p = v * i
        label = "Given voltage and resistance"
    elif mode == "ir":
        i, r = a, b
        v = i * r
        p = i * i * r
        label = "Given current and resistance"
    elif mode == "vp":
        v, p = a, b
        i = p / v if v else 0.0
        r = v / i if i else 0.0
        label = "Given voltage and power"
    else:
        v, i = a, b
        r = v / i if i else 0.0
        p = v * i
        label = "Given voltage and current"
    return {
        "summary": f.summary(label, "{} V · {} A".format(f.num(v, 3), f.num(i, 3)),
                             "R = {} Ω · P = {} W".format(f.num(r, 3), f.num(p, 3)), cur, "text"),
        "cards": [
            f.card("Voltage", "{} V".format(f.num(v, 3)), "", cur, "text"),
            f.card("Current", "{} A".format(f.num(i, 4)), "", cur, "text"),
            f.card("Resistance", "{} Ω".format(f.num(r, 3)), "", cur, "text"),
            f.card("Power", "{} W".format(f.num(p, 3)), "", cur, "text"),
        ],
        "stats": [f.stat("Formulae", "V = I×R · P = V×I · P = I²R = V²/R")],
        "tables": {"values": f.table(["Quantity", "Value"], [
            ["Voltage", "{} V".format(f.num(v, 4))],
            ["Current", "{} A".format(f.num(i, 4))],
            ["Resistance", "{} Ω".format(f.num(r, 4))],
            ["Power", "{} W".format(f.num(p, 4))],
        ], "Results")},
    }


# --------------------------------------------------------------------------- #
# 3. ip subnet
# --------------------------------------------------------------------------- #
def ip_subnet(inputs, schema):
    cur = _cur(schema)
    ip = (inputs.get("ip") or "192.168.1.10").strip()
    prefix = int(f.numval(inputs.get("prefix"), 24))
    prefix = max(0, min(32, prefix))
    try:
        net = ipaddress.ip_network(u"{}/{}".format(ip, prefix), strict=False)
    except ValueError as exc:
        return {
            "summary": f.summary("Invalid IP address", "—", str(exc), cur, "text"),
            "cards": [f.card("Input", ip, "", cur, "text")],
        }
    hosts = net.num_addresses - (2 if prefix < 31 else 0)
    if prefix >= 31:
        first = last = str(net[0])
    else:
        first = str(net[0] + 1)
        last = str(net[-2])
    rows = [
        ["IP address", str(net[0]) + (" (network)" if prefix < 31 else "")],
        ["Network address", str(net.network_address)],
        ["Broadcast address", str(net.broadcast_address)],
        ["Subnet mask", str(net.netmask)],
        ["Wildcard mask", str(net.hostmask)],
        ["CIDR notation", "/{}".format(prefix)],
        ["First usable host", first],
        ["Last usable host", last],
        ["Usable hosts", f.int_(max(hosts, 0))],
        ["Total addresses", f.int_(net.num_addresses)],
    ]
    return {
        "summary": f.summary("Network {}".format(net.with_prefixlen), str(net.network_address),
                             "Mask {} · {} usable hosts".format(net.netmask, f.int_(max(hosts, 0))), cur, "text"),
        "cards": [
            f.card("Network", str(net.network_address), "/{}".format(prefix), cur, "text"),
            f.card("Broadcast", str(net.broadcast_address), "", cur, "text"),
            f.card("Subnet mask", str(net.netmask), "", cur, "text"),
            f.card("Usable hosts", f.int_(max(hosts, 0)), "", cur, "text"),
        ],
        "tables": {"details": f.table(["Property", "Value"], rows, "Subnet details")},
    }


# --------------------------------------------------------------------------- #
# 4. concrete
# --------------------------------------------------------------------------- #
_MIX = {"1:1.5:3": (1, 1.5, 3), "1:2:4": (1, 2, 4), "1:3:6": (1, 3, 6), "1:4:8": (1, 4, 8)}


def concrete(inputs, schema):
    cur = _cur(schema)
    length = f.numval(inputs.get("length"), 5)
    width = f.numval(inputs.get("width"), 4)
    thickness = f.numval(inputs.get("thickness"), 150)  # mm
    mix = inputs.get("mix", "1:2:4")
    dry_factor = f.numval(inputs.get("dry_factor"), 1.54)
    c, s, ag = _MIX.get(mix, (1, 2, 4))
    total = c + s + ag
    wet = length * width * (thickness / 1000.0)
    dry = wet * dry_factor
    cement_m3 = dry * c / total
    sand_m3 = dry * s / total
    agg_m3 = dry * ag / total
    bags = cement_m3 / 0.0347
    cement_kg = bags * 50
    water_l = cement_kg * 0.5
    return {
        "summary": f.summary("Wet concrete volume", "{} m³".format(f.num(wet, 3)),
                             "Dry volume {} m³ · mix {}".format(f.num(dry, 3), mix), cur, "text"),
        "cards": [
            f.card("Cement", "{} bags".format(f.num(bags, 1)), "{} kg".format(f.num(cement_kg, 0)), cur, "text"),
            f.card("Sand", "{} m³".format(f.num(sand_m3, 3)), "", cur, "text"),
            f.card("Aggregate", "{} m³".format(f.num(agg_m3, 3)), "", cur, "text"),
            f.card("Water (approx.)", "{} L".format(f.num(water_l, 0)), "w/c 0.5", cur, "text"),
        ],
        "stats": [f.stat("Mix ratio", mix), f.stat("Dry factor", f.num(dry_factor, 2))],
        "tables": {"materials": f.table(["Material", "Quantity"], [
            ["Wet volume", "{} m³".format(f.num(wet, 3))],
            ["Dry volume", "{} m³".format(f.num(dry, 3))],
            ["Cement", "{} bags ({} kg)".format(f.num(bags, 1), f.num(cement_kg, 0))],
            ["Sand", "{} m³".format(f.num(sand_m3, 3))],
            ["Aggregate", "{} m³".format(f.num(agg_m3, 3))],
            ["Water", "{} L".format(f.num(water_l, 0))],
        ], "Material estimate")},
    }


# --------------------------------------------------------------------------- #
# 5. bricks
# --------------------------------------------------------------------------- #
def brick(inputs, schema):
    cur = _cur(schema)
    length = f.numval(inputs.get("length"), 10)
    height = f.numval(inputs.get("height"), 3)
    thickness = f.numval(inputs.get("thickness"), 230)  # mm
    mortar = f.numval(inputs.get("mortar"), 10)  # mm
    wastage = f.numval(inputs.get("wastage"), 5)
    bl, bh, bt = 190, 90, 90
    nb_l = (bl + mortar) / 1000.0
    nb_h = (bh + mortar) / 1000.0
    nb_t = (bt + mortar) / 1000.0
    brick_nominal = nb_l * nb_h * nb_t
    brick_actual = (bl / 1000.0) * (bh / 1000.0) * (bt / 1000.0)
    wall = length * height * (thickness / 1000.0)
    n = wall / brick_nominal if brick_nominal else 0
    n_waste = n * (1 + wastage / 100.0)
    mortar_vol = max(wall - n * brick_actual, 0)
    dry_mortar = mortar_vol * 1.33
    mix_sum = 7.0  # 1:6
    cement_bags = dry_mortar * (1 / mix_sum) / 0.0347
    sand_m3 = dry_mortar * (6 / mix_sum)
    return {
        "summary": f.summary("Bricks required", f.int_(math.ceil(n_waste)),
                             "for {} m³ of wall ({} wastage)".format(f.num(wall, 2), f.pct(wastage, 0)), cur, "text"),
        "cards": [
            f.card("Bricks (exact)", f.int_(math.ceil(n)), "", cur, "text"),
            f.card("Bricks with wastage", f.int_(math.ceil(n_waste)), "", cur, "text"),
            f.card("Mortar volume", "{} m³".format(f.num(mortar_vol, 3)), "", cur, "text"),
            f.card("Cement (1:6)", "{} bags".format(f.num(cement_bags, 1)), "", cur, "text"),
        ],
        "stats": [f.stat("Wall volume", "{} m³".format(f.num(wall, 3))),
                  f.stat("Sand", "{} m³".format(f.num(sand_m3, 3)))],
        "tables": {"materials": f.table(["Item", "Quantity"], [
            ["Wall volume", "{} m³".format(f.num(wall, 3))],
            ["Bricks (exact)", f.int_(math.ceil(n))],
            ["Bricks (with wastage)", f.int_(math.ceil(n_waste))],
            ["Mortar volume", "{} m³".format(f.num(mortar_vol, 3))],
            ["Cement", "{} bags".format(f.num(cement_bags, 1))],
            ["Sand", "{} m³".format(f.num(sand_m3, 3))],
        ], "Material estimate")},
    }


# --------------------------------------------------------------------------- #
# 6. steel weight
# --------------------------------------------------------------------------- #
def steel_weight(inputs, schema):
    cur = _cur(schema)
    dia = f.numval(inputs.get("diameter"), 12)
    length = f.numval(inputs.get("length"), 12)
    bars = f.numval(inputs.get("bars"), 10)
    rate = f.numval(inputs.get("rate"), 70)  # ₹/kg
    wpm = (dia * dia) / 162.0
    total_w = wpm * length * bars
    cost = total_w * rate
    rows = []
    for d in [6, 8, 10, 12, 16, 20, 25, 32]:
        rows.append([f.int_(d), "{} kg/m".format(f.num(d * d / 162.0, 4))])
    return {
        "summary": f.summary("Total steel weight", "{} kg".format(f.num(total_w, 2)),
                             "{} bars of {} mm × {} m".format(f.int_(bars), f.int_(dia), f.num(length, 2)), cur, "text"),
        "cards": [
            f.card("Weight per metre", "{} kg/m".format(f.num(wpm, 4)), "", cur, "text"),
            f.card("Weight per bar", "{} kg".format(f.num(wpm * length, 3)), "", cur, "text"),
            f.card("Total weight", "{} kg".format(f.num(total_w, 2)), "", cur, "text"),
            f.card("Estimated cost", cost, "at {} /kg".format(f.money(rate, 0, cur)), cur),
        ],
        "tables": {"permetre": f.table(["Bar Ø (mm)", "Unit weight"], rows, "Steel unit weights")},
    }


# --------------------------------------------------------------------------- #
# 7. construction cost
# --------------------------------------------------------------------------- #
def construction_cost(inputs, schema):
    cur = _cur(schema)
    area = f.numval(inputs.get("area"), 1200)
    rate = f.numval(inputs.get("rate"), 1800)
    floors = f.numval(inputs.get("floors"), 1)
    extra = f.numval(inputs.get("extra"), 10)
    built = area * floors
    base = built * rate
    other = base * extra / 100.0
    total = base + other
    return {
        "summary": f.summary("Estimated construction cost", total,
                             "{} sq ft × {} /sq ft".format(f.int_(built), f.money(rate, 0, cur)), cur),
        "cards": [
            f.card("Built-up area", "{} sq ft".format(f.int_(built)), "{} floor(s)".format(f.int_(floors)), cur, "text"),
            f.card("Base cost", base, "", cur),
            f.card("Extras / finishing", other, "{}%".format(f.int_(extra)), cur),
            f.card("Total cost", total, "", cur),
            f.card("Cost per floor", total / floors if floors else 0, "", cur),
        ],
        "tables": {"breakup": f.table(["Item", "Amount"], [
            ["Built-up area", "{} sq ft".format(f.int_(built))],
            ["Rate", "{} /sq ft".format(f.money(rate, 0, cur))],
            ["Base cost", f.money(base, 0, cur)],
            ["Extras", f.money(other, 0, cur)],
            ["Total", f.money(total, 0, cur)],
        ], "Cost break-up")},
    }


# --------------------------------------------------------------------------- #
# 8. tiles
# --------------------------------------------------------------------------- #
def tiles(inputs, schema):
    cur = _cur(schema)
    length = f.numval(inputs.get("length"), 10)
    width = f.numval(inputs.get("width"), 8)
    tl = f.numval(inputs.get("tile_length"), 60)  # cm
    tw = f.numval(inputs.get("tile_width"), 60)
    wastage = f.numval(inputs.get("wastage"), 8)
    price = f.numval(inputs.get("price"), 60)
    boxes = f.numval(inputs.get("per_box"), 4)
    area = length * width
    tile_area = (tl / 100.0) * (tw / 100.0)
    n = area / tile_area if tile_area else 0
    n_waste = n * (1 + wastage / 100.0)
    boxes_n = math.ceil(n_waste / boxes) if boxes else 0
    cost = boxes_n * boxes * price
    return {
        "summary": f.summary("Tiles required", f.int_(math.ceil(n_waste)),
                             "for {} m² floor area".format(f.num(area, 2)), cur, "text"),
        "cards": [
            f.card("Floor area", "{} m²".format(f.num(area, 2)), "", cur, "text"),
            f.card("Tiles (exact)", f.int_(math.ceil(n)), "", cur, "text"),
            f.card("Tiles with wastage", f.int_(math.ceil(n_waste)), "{}%".format(f.int_(wastage)), cur, "text"),
            f.card("Boxes required", f.int_(boxes_n), "{} tiles/box".format(f.int_(boxes)), cur, "text"),
            f.card("Estimated cost", cost, "at {} /tile".format(f.money(price, 0, cur)), cur),
        ],
        "tables": {"details": f.table(["Item", "Value"], [
            ["Floor area", "{} m²".format(f.num(area, 3))],
            ["Tile area", "{} m²".format(f.num(tile_area, 4))],
            ["Tiles (exact)", f.num(n, 1)],
            ["Tiles with wastage", f.num(n_waste, 1)],
            ["Boxes", f.int_(boxes_n)],
            ["Estimated cost", f.money(cost, 0, cur)],
        ], "Estimate")},
    }


# --------------------------------------------------------------------------- #
# 9. paint
# --------------------------------------------------------------------------- #
def paint(inputs, schema):
    cur = _cur(schema)
    length = f.numval(inputs.get("length"), 10)
    width = f.numval(inputs.get("width"), 8)
    height = f.numval(inputs.get("height"), 10)
    coats = f.numval(inputs.get("coats"), 2)
    coverage = f.numval(inputs.get("coverage"), 10)  # m² per litre
    openings = f.numval(inputs.get("openings"), 15)  # m²
    ceiling = bool(inputs.get("ceiling"))
    price = f.numval(inputs.get("price"), 250)
    walls = 2 * (length + width) * height
    total_area = walls + (length * width if ceiling else 0)
    paint_area = max(total_area - openings, 0)
    litres = paint_area * coats / coverage if coverage else 0
    cost = litres * price
    return {
        "summary": f.summary("Paint required", "{} L".format(f.num(litres, 2)),
                             "{} coats over {} m²".format(f.int_(coats), f.num(paint_area, 1)), cur, "text"),
        "cards": [
            f.card("Wall area", "{} m²".format(f.num(walls, 1)), "", cur, "text"),
            f.card("Paintable area", "{} m²".format(f.num(paint_area, 1)), "after openings", cur, "text"),
            f.card("Litres per coat", "{} L".format(f.num(paint_area / coverage if coverage else 0, 2)), "", cur, "text"),
            f.card("Total paint", "{} L".format(f.num(litres, 2)), "", cur, "text"),
            f.card("Estimated cost", cost, "at {} /L".format(f.money(price, 0, cur)), cur),
        ],
        "tables": {"details": f.table(["Item", "Value"], [
            ["Wall area", "{} m²".format(f.num(walls, 2))],
            ["Ceiling", "{} m²".format(f.num(length * width if ceiling else 0, 2))],
            ["Openings deducted", "{} m²".format(f.num(openings, 2))],
            ["Paintable area", "{} m²".format(f.num(paint_area, 2))],
            ["Coverage", "{} m²/L".format(f.num(coverage, 2))],
            ["Total paint", "{} L".format(f.num(litres, 2))],
        ], "Estimate")},
    }


# --------------------------------------------------------------------------- #
# 10. solar panel
# --------------------------------------------------------------------------- #
def solar_panel(inputs, schema):
    cur = _cur(schema)
    units = f.numval(inputs.get("units"), 10)  # kWh/day
    sun = f.numval(inputs.get("sun_hours"), 4.5)
    watt = f.numval(inputs.get("panel_watt"), 540)
    loss = f.numval(inputs.get("loss"), 20)
    tariff = f.numval(inputs.get("tariff"), 8)
    required_kw = units / (sun * (1 - loss / 100.0)) if sun else 0
    panels = math.ceil(required_kw * 1000 / watt) if watt else 0
    system_kw = panels * watt / 1000.0
    area = panels * 2.6  # m² approx per modern panel
    daily_gen = system_kw * sun * (1 - loss / 100.0)
    monthly_saving = daily_gen * 30 * tariff
    return {
        "summary": f.summary("Solar system size", "{} kW".format(f.num(system_kw, 2)),
                             "{} × {} W panels".format(f.int_(panels), f.int_(watt)), cur, "text"),
        "cards": [
            f.card("Required capacity", "{} kW".format(f.num(required_kw, 2)), "after losses", cur, "text"),
            f.card("Panels needed", f.int_(panels), "{} W each".format(f.int_(watt)), cur, "text"),
            f.card("Daily generation", "{} kWh".format(f.num(daily_gen, 2)), "{} sun hours".format(f.num(sun, 1)), cur, "text"),
            f.card("Monthly generation", "{} kWh".format(f.num(daily_gen * 30, 1)), "", cur, "text"),
            f.card("Monthly savings", monthly_saving, "at {} /kWh".format(f.money(tariff, 2, cur)), cur),
        ],
        "stats": [f.stat("Roof area (approx.)", "{} m²".format(f.num(area, 1))),
                  f.stat("System losses", f.pct(loss, 0))],
        "tables": {"details": f.table(["Item", "Value"], [
            ["Daily energy need", "{} kWh".format(f.num(units, 2))],
            ["Peak sun hours", "{} h".format(f.num(sun, 2))],
            ["System size", "{} kW".format(f.num(system_kw, 2))],
            ["Panels", f.int_(panels)],
            ["Daily generation", "{} kWh".format(f.num(daily_gen, 2))],
            ["Monthly savings", f.money(monthly_saving, 0, cur)],
        ], "Sizing")},
    }


# --------------------------------------------------------------------------- #
# 11. inverter & battery
# --------------------------------------------------------------------------- #
def inverter_battery(inputs, schema):
    cur = _cur(schema)
    load = f.numval(inputs.get("load"), 500)
    hours = f.numval(inputs.get("hours"), 4)
    voltage = f.numval(inputs.get("voltage"), 12)
    battery_ah = f.numval(inputs.get("battery_ah"), 150)
    eff = f.numval(inputs.get("efficiency"), 85)
    dod = f.numval(inputs.get("dod"), 60)
    pf = f.numval(inputs.get("power_factor"), 0.8)
    energy_wh = load * hours
    required_ah = energy_wh / (voltage * (eff / 100.0) * (dod / 100.0)) if voltage else 0
    batteries = math.ceil(required_ah / battery_ah) if battery_ah else 0
    va = load / pf if pf else 0
    return {
        "summary": f.summary("Battery capacity required", "{} Ah".format(f.num(required_ah, 0)),
                             "at {} V for {} h backup".format(f.int_(voltage), f.num(hours, 1)), cur, "text"),
        "cards": [
            f.card("Connected load", "{} W".format(f.int_(load)), "", cur, "text"),
            f.card("Energy required", "{} Wh".format(f.int_(energy_wh)), "", cur, "text"),
            f.card("Battery Ah needed", "{} Ah".format(f.num(required_ah, 0)), "{} V bank".format(f.int_(voltage)), cur, "text"),
            f.card("Batteries", f.int_(batteries), "{} Ah each".format(f.int_(battery_ah)), cur, "text"),
            f.card("Inverter rating", "{} VA".format(f.num(va, 0)), "{} W load".format(f.int_(load)), cur, "text"),
        ],
        "stats": [f.stat("Efficiency", f.pct(eff, 0)), f.stat("Depth of discharge", f.pct(dod, 0))],
        "tables": {"details": f.table(["Item", "Value"], [
            ["Load", "{} W".format(f.int_(load))],
            ["Backup", "{} h".format(f.num(hours, 2))],
            ["Energy", "{} Wh".format(f.num(energy_wh, 0))],
            ["Required Ah", "{} Ah".format(f.num(required_ah, 0))],
            ["Batteries", f.int_(batteries)],
            ["Inverter VA", "{} VA".format(f.num(va, 0))],
        ], "Sizing")},
    }


# --------------------------------------------------------------------------- #
# 12. wire size
# --------------------------------------------------------------------------- #
_RHO = {"copper": 1.72e-8, "aluminium": 2.82e-8}


def wire_size(inputs, schema):
    cur = _cur(schema)
    current = f.numval(inputs.get("current"), 20)
    length = f.numval(inputs.get("length"), 30)
    voltage = f.numval(inputs.get("voltage"), 230)
    drop_pct = f.numval(inputs.get("drop"), 3)
    material = inputs.get("material", "copper")
    rho = _RHO.get(material, _RHO["copper"])
    vdrop = voltage * drop_pct / 100.0
    area_m2 = (2 * current * length * rho / vdrop) if vdrop else 0
    area_mm2 = area_m2 * 1e6
    size = _next_from(_WIRE, area_mm2)
    resistance = rho * 2 * length / (size * 1e-6)
    return {
        "summary": f.summary("Recommended conductor size", "{} mm²".format(f.num(size, 2)),
                             "{} A over {} m ({})".format(f.num(current, 1), f.num(length, 1), material), cur, "text"),
        "cards": [
            f.card("Minimum area", "{} mm²".format(f.num(area_mm2, 3)), "", cur, "text"),
            f.card("Next standard size", "{} mm²".format(f.num(size, 2)), "", cur, "text"),
            f.card("Voltage drop limit", "{} V".format(f.num(vdrop, 2)), "{}% of {}".format(f.num(drop_pct, 1), f.num(voltage, 0)), cur, "text"),
            f.card("Loop resistance", "{} Ω".format(f.num(resistance, 4)), "", cur, "text"),
        ],
        "tables": {"sizes": f.table(["Standard size (mm²)"], [[f.num(w, 2)] for w in _WIRE], "Available sizes")},
    }


# --------------------------------------------------------------------------- #
# 13. kW / kVA
# --------------------------------------------------------------------------- #
def kw_kva(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "kw_to_kva")
    value = f.numval(inputs.get("value"), 10)
    pf = f.numval(inputs.get("power_factor"), 0.8)
    if pf <= 0:
        pf = 0.8
    if mode == "kva_to_kw":
        kva = value
        kw = kva * pf
    else:
        kw = value
        kva = kw / pf
    kvar = math.sqrt(max(kva * kva - kw * kw, 0))
    return {
        "summary": f.summary("Apparent power", "{} kVA".format(f.num(kva, 3)),
                             "{} kW at {} power factor".format(f.num(kw, 3), f.num(pf, 2)), cur, "text"),
        "cards": [
            f.card("Real power", "{} kW".format(f.num(kw, 3)), "", cur, "text"),
            f.card("Apparent power", "{} kVA".format(f.num(kva, 3)), "", cur, "text"),
            f.card("Reactive power", "{} kVAR".format(f.num(kvar, 3)), "", cur, "text"),
            f.card("Power factor", f.num(pf, 2), "cos φ", cur, "text"),
        ],
        "tables": {"values": f.table(["Quantity", "Value"], [
            ["kW", f.num(kw, 4)],
            ["kVA", f.num(kva, 4)],
            ["kVAR", f.num(kvar, 4)],
            ["Power factor", f.num(pf, 3)],
        ], "Results")},
    }


# --------------------------------------------------------------------------- #
# 14. resistor colour code
# --------------------------------------------------------------------------- #
def resistor_color_code(inputs, schema):
    cur = _cur(schema)
    b1 = inputs.get("band1", "brown")
    b2 = inputs.get("band2", "black")
    b3 = inputs.get("band3", "red")
    tol = inputs.get("tolerance", "gold")
    d1 = _RDIGIT.get(b1, 0)
    d2 = _RDIGIT.get(b2, 0)
    mult = _RDIGIT.get(b3, 0)
    if b3 == "gold":
        mult_val = 0.1
    elif b3 == "silver":
        mult_val = 0.01
    else:
        mult_val = 10 ** mult
    base = (d1 * 10 + d2) * mult_val
    tol_pct = {"brown": 1, "red": 2, "green": 0.5, "blue": 0.25, "violet": 0.1,
               "grey": 0.05, "gold": 5, "silver": 10}.get(tol, 5)
    if base >= 1e6:
        disp = "{} MΩ".format(f.num(base / 1e6, 3))
    elif base >= 1e3:
        disp = "{} kΩ".format(f.num(base / 1e3, 3))
    else:
        disp = "{} Ω".format(f.num(base, 2))
    low = base * (1 - tol_pct / 100.0)
    high = base * (1 + tol_pct / 100.0)
    return {
        "summary": f.summary("Resistance", disp, "± {}%".format(f.num(tol_pct, 2)), cur, "text"),
        "cards": [
            f.card("Resistance", disp, "", cur, "text"),
            f.card("Tolerance", "± {}%".format(f.num(tol_pct, 2)), tol, cur, "text"),
            f.card("Minimum", "{} Ω".format(f.num(low, 2)), "", cur, "text"),
            f.card("Maximum", "{} Ω".format(f.num(high, 2)), "", cur, "text"),
        ],
        "tables": {"bands": f.table(["Band", "Colour", "Value"], [
            ["1st", b1, f.int_(d1)],
            ["2nd", b2, f.int_(d2)],
            ["Multiplier", b3, "×{}".format(f.num(mult_val, 3))],
            ["Tolerance", tol, "± {}%".format(f.num(tol_pct, 2))],
        ], "Colour bands")},
    }


# --------------------------------------------------------------------------- #
# 15. voltage divider
# --------------------------------------------------------------------------- #
def voltage_divider(inputs, schema):
    cur = _cur(schema)
    vin = f.numval(inputs.get("vin"), 12)
    r1 = f.numval(inputs.get("r1"), 1000)
    r2 = f.numval(inputs.get("r2"), 2200)
    vout = vin * r2 / (r1 + r2) if (r1 + r2) else 0
    current = vin / (r1 + r2) if (r1 + r2) else 0
    p1 = current * current * r1
    p2 = current * current * r2
    return {
        "summary": f.summary("Output voltage", "{} V".format(f.num(vout, 4)),
                             "from {} V across R1/R2".format(f.num(vin, 3)), cur, "text"),
        "cards": [
            f.card("V out", "{} V".format(f.num(vout, 4)), "", cur, "text"),
            f.card("Current", "{} mA".format(f.num(current * 1000, 4)), "", cur, "text"),
            f.card("R1 drop", "{} V".format(f.num(vin - vout, 4)), "", cur, "text"),
            f.card("Total resistance", "{} Ω".format(f.num(r1 + r2, 2)), "", cur, "text"),
        ],
        "stats": [f.stat("Power in R1", "{} mW".format(f.num(p1 * 1000, 3))),
                  f.stat("Power in R2", "{} mW".format(f.num(p2 * 1000, 3)))],
        "tables": {"values": f.table(["Quantity", "Value"], [
            ["Input", "{} V".format(f.num(vin, 4))],
            ["R1", "{} Ω".format(f.num(r1, 2))],
            ["R2", "{} Ω".format(f.num(r2, 2))],
            ["Output", "{} V".format(f.num(vout, 4))],
            ["Current", "{} mA".format(f.num(current * 1000, 4))],
        ], "Results")},
    }


# --------------------------------------------------------------------------- #
# 16. torque & power
# --------------------------------------------------------------------------- #
def torque_power(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "power_to_torque")
    speed = f.numval(inputs.get("speed"), 1440)
    if mode == "torque_to_power":
        torque = f.numval(inputs.get("torque"), 50)
        kw = 2 * math.pi * speed * torque / 60.0 / 1000.0
    else:
        kw = f.numval(inputs.get("power"), 7.5)
        torque = kw * 1000 * 60 / (2 * math.pi * speed) if speed else 0
    hp = kw / 0.7457
    return {
        "summary": f.summary("Torque", "{} N·m".format(f.num(torque, 3)),
                             "at {} rpm · {} kW".format(f.int_(speed), f.num(kw, 3)), cur, "text"),
        "cards": [
            f.card("Power", "{} kW".format(f.num(kw, 3)), "{} hp".format(f.num(hp, 2)), cur, "text"),
            f.card("Torque", "{} N·m".format(f.num(torque, 3)), "", cur, "text"),
            f.card("Speed", "{} rpm".format(f.int_(speed)), "", cur, "text"),
            f.card("Angular speed", "{} rad/s".format(f.num(2 * math.pi * speed / 60.0, 3)), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Quantity", "Value"], [
            ["Power", "{} kW".format(f.num(kw, 4))],
            ["Power", "{} hp".format(f.num(hp, 4))],
            ["Torque", "{} N·m".format(f.num(torque, 4))],
            ["Speed", "{} rpm".format(f.num(speed, 1))],
        ], "Results")},
    }


# --------------------------------------------------------------------------- #
# 17. number base converter
# --------------------------------------------------------------------------- #
def number_base(inputs, schema):
    cur = _cur(schema)
    value = (inputs.get("value") or "255").strip().replace(" ", "")
    from_base = int(f.numval(inputs.get("from_base"), 10))
    to_base = int(f.numval(inputs.get("to_base"), 2))
    from_base = from_base if from_base in (2, 8, 10, 16) else 10
    to_base = to_base if to_base in (2, 8, 10, 16) else 2
    try:
        n = int(value, from_base)
    except ValueError:
        return {
            "summary": f.summary("Invalid value", "—", "Enter digits valid in base {}".format(from_base), cur, "text"),
            "cards": [f.card("Input", value, "", cur, "text")],
        }
    conv = {
        2: lambda x: format(x, "b"),
        8: lambda x: format(x, "o"),
        10: lambda x: str(x),
        16: lambda x: format(x, "X"),
    }
    out = conv[to_base](n)
    rows = [
        ["Binary (2)", format(n, "b")],
        ["Octal (8)", format(n, "o")],
        ["Decimal (10)", str(n)],
        ["Hexadecimal (16)", format(n, "X")],
    ]
    return {
        "summary": f.summary("Base {} result".format(to_base), out,
                             "{} base {} = {} base {}".format(value, from_base, out, to_base), cur, "text"),
        "cards": [
            f.card("Decimal", str(n), "", cur, "text"),
            f.card("Binary", format(n, "b"), "", cur, "text"),
            f.card("Octal", format(n, "o"), "", cur, "text"),
            f.card("Hex", format(n, "X"), "", cur, "text"),
        ],
        "tables": {"conversions": f.table(["Base", "Value"], rows, "All bases")},
    }


# --------------------------------------------------------------------------- #
# 18. dilution
# --------------------------------------------------------------------------- #
def dilution(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "final_volume")
    c1 = f.numval(inputs.get("c1"), 100)
    v1 = f.numval(inputs.get("v1"), 10)
    c2 = f.numval(inputs.get("c2"), 10)
    if mode == "final_concentration":
        v2 = f.numval(inputs.get("v2"), 100)
        c2_out = c1 * v1 / v2 if v2 else 0
        return {
            "summary": f.summary("Final concentration", "{} units".format(f.num(c2_out, 4)),
                                 "C1V1 = C2V2", cur, "text"),
            "cards": [f.card("Stock concentration", f.num(c1, 4), "", cur, "text"),
                      f.card("Stock volume", f.num(v1, 4), "", cur, "text"),
                      f.card("Final volume", f.num(v2, 4), "", cur, "text"),
                      f.card("Final concentration", f.num(c2_out, 4), "", cur, "text")],
        }
    v2 = c1 * v1 / c2 if c2 else 0
    water = max(v2 - v1, 0)
    return {
        "summary": f.summary("Final volume", "{} units".format(f.num(v2, 3)),
                             "dilute {} × {} to {}".format(f.num(v1, 2), f.num(c1, 3), f.num(c2, 3)), cur, "text"),
        "cards": [
            f.card("Stock concentration", f.num(c1, 4), "C1", cur, "text"),
            f.card("Stock volume", f.num(v1, 4), "V1", cur, "text"),
            f.card("Final concentration", f.num(c2, 4), "C2", cur, "text"),
            f.card("Final volume", f.num(v2, 4), "V2", cur, "text"),
            f.card("Diluent to add", f.num(water, 4), "units", cur, "text"),
        ],
        "tables": {"values": f.table(["Variable", "Value"], [
            ["C1", f.num(c1, 4)], ["V1", f.num(v1, 4)],
            ["C2", f.num(c2, 4)], ["V2", f.num(v2, 4)],
            ["Diluent added", f.num(water, 4)],
        ], "Dilution")},
    }


# --------------------------------------------------------------------------- #
# 19. area & volume
# --------------------------------------------------------------------------- #
def area_volume(inputs, schema):
    cur = _cur(schema)
    shape = inputs.get("shape", "box")
    a = f.numval(inputs.get("a"), 2)
    b = f.numval(inputs.get("b"), 3)
    c = f.numval(inputs.get("c"), 4)
    area = vol = 0.0
    name = shape
    if shape == "rectangle":
        area = a * b
        name = "Rectangle"
    elif shape == "circle":
        area = math.pi * a * a
        name = "Circle"
    elif shape == "triangle":
        area = 0.5 * a * b
        name = "Triangle"
    elif shape == "cylinder":
        area = 2 * math.pi * a * (a + b)
        vol = math.pi * a * a * b
        name = "Cylinder"
    elif shape == "sphere":
        area = 4 * math.pi * a * a
        vol = 4.0 / 3.0 * math.pi * a ** 3
        name = "Sphere"
    elif shape == "cone":
        area = math.pi * a * (a + math.sqrt(a * a + b * b))
        vol = math.pi * a * a * b / 3.0
        name = "Cone"
    else:
        area = 2 * (a * b + b * c + a * c)
        vol = a * b * c
        name = "Rectangular box"
    return {
        "summary": f.summary("{} volume".format(name), "{} units³".format(f.num(vol, 4)),
                             "surface area {} units²".format(f.num(area, 4)), cur, "text"),
        "cards": [
            f.card("Surface area", f.num(area, 4), "units²", cur, "text"),
            f.card("Volume", f.num(vol, 4), "units³", cur, "text"),
            f.card("Dimension a", f.num(a, 3), "", cur, "text"),
            f.card("Dimension b", f.num(b, 3), "", cur, "text"),
            f.card("Dimension c", f.num(c, 3), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Quantity", "Value"], [
            ["Shape", name],
            ["Surface area", f.num(area, 4)],
            ["Volume", f.num(vol, 4)],
        ], "Results")},
    }


# --------------------------------------------------------------------------- #
# 20. quadratic equation
# --------------------------------------------------------------------------- #
def quadratic_equation(inputs, schema):
    cur = _cur(schema)
    a = f.numval(inputs.get("a"), 1)
    b = f.numval(inputs.get("b"), -3)
    c = f.numval(inputs.get("c"), 2)
    if a == 0:
        if b == 0:
            root = "No solution" if c else "Infinite solutions"
        else:
            root = "x = {}".format(f.num(-c / b, 4))
        return {"summary": f.summary("Linear equation", root, "a = 0", cur, "text"),
                "cards": [f.card("Root", root, "", cur, "text")]}
    disc = b * b - 4 * a * c
    if disc > 0:
        r1 = (-b + math.sqrt(disc)) / (2 * a)
        r2 = (-b - math.sqrt(disc)) / (2 * a)
        nature = "Two distinct real roots"
        r1d, r2d = f.num(r1, 4), f.num(r2, 4)
    elif disc == 0:
        r1 = r2 = -b / (2 * a)
        nature = "One repeated real root"
        r1d = r2d = f.num(r1, 4)
    else:
        real = -b / (2 * a)
        imag = math.sqrt(-disc) / (2 * a)
        nature = "Two complex roots"
        r1d = "{} + {}i".format(f.num(real, 4), f.num(abs(imag), 4))
        r2d = "{} − {}i".format(f.num(real, 4), f.num(abs(imag), 4))
    return {
        "summary": f.summary("Roots", "x = {} , {}".format(r1d, r2d),
                             "Discriminant = {}".format(f.num(disc, 4)), cur, "text"),
        "cards": [
            f.card("Root 1", str(r1d), "", cur, "text"),
            f.card("Root 2", str(r2d), "", cur, "text"),
            f.card("Discriminant", f.num(disc, 4), "", cur, "text"),
            f.card("Nature", nature, "", cur, "text"),
        ],
        "tables": {"values": f.table(["Coefficient", "Value"], [
            ["a", f.num(a, 4)], ["b", f.num(b, 4)], ["c", f.num(c, 4)],
            ["Discriminant", f.num(disc, 4)], ["Axis of symmetry", f.num(-b / (2 * a), 4)],
        ], "Coefficients")},
    }


# --------------------------------------------------------------------------- #
# 21. plaster
# --------------------------------------------------------------------------- #
def plaster(inputs, schema):
    cur = _cur(schema)
    length = f.numval(inputs.get("length"), 10)
    height = f.numval(inputs.get("height"), 3)
    thickness = f.numval(inputs.get("thickness"), 12)  # mm
    mix = inputs.get("mix", "1:6")
    dry_factor = f.numval(inputs.get("dry_factor"), 1.33)
    c, s = {"1:3": (1, 3), "1:4": (1, 4), "1:5": (1, 5), "1:6": (1, 6)}.get(mix, (1, 6))
    total = c + s
    area = length * height
    wet = area * (thickness / 1000.0)
    dry = wet * dry_factor
    cement_m3 = dry * c / total
    sand_m3 = dry * s / total
    bags = cement_m3 / 0.0347
    cement_kg = bags * 50
    water = cement_kg * 0.5
    return {
        "summary": f.summary("Plaster volume", "{} m³".format(f.num(wet, 4)),
                             "{} m² at {} mm · mix {}".format(f.num(area, 1), f.num(thickness, 1), mix), cur, "text"),
        "cards": [
            f.card("Cement", "{} bags".format(f.num(bags, 2)), "{} kg".format(f.num(cement_kg, 1)), cur, "text"),
            f.card("Sand", "{} m³".format(f.num(sand_m3, 4)), "", cur, "text"),
            f.card("Water", "{} L".format(f.num(water, 1)), "", cur, "text"),
            f.card("Plaster area", "{} m²".format(f.num(area, 2)), "", cur, "text"),
        ],
        "tables": {"materials": f.table(["Item", "Quantity"], [
            ["Area", "{} m²".format(f.num(area, 3))],
            ["Thickness", "{} mm".format(f.num(thickness, 1))],
            ["Wet volume", "{} m³".format(f.num(wet, 4))],
            ["Dry volume", "{} m³".format(f.num(dry, 4))],
            ["Cement", "{} bags ({} kg)".format(f.num(bags, 2), f.num(cement_kg, 1))],
            ["Sand", "{} m³".format(f.num(sand_m3, 4))],
            ["Water", "{} L".format(f.num(water, 1))],
        ], "Material estimate")},
    }


# --------------------------------------------------------------------------- #
# 22. excavation
# --------------------------------------------------------------------------- #
def excavation(inputs, schema):
    cur = _cur(schema)
    length = f.numval(inputs.get("length"), 10)
    width = f.numval(inputs.get("width"), 5)
    depth = f.numval(inputs.get("depth"), 1.5)
    bulking = f.numval(inputs.get("bulking"), 25)
    truck = f.numval(inputs.get("truck"), 5)  # m³
    volume = length * width * depth
    bulked = volume * (1 + bulking / 100.0)
    trucks = math.ceil(bulked / truck) if truck else 0
    return {
        "summary": f.summary("Excavation volume", "{} m³".format(f.num(volume, 3)),
                             "loosened {} m³ after {} bulking".format(f.num(bulked, 3), f.pct(bulking, 0)), cur, "text"),
        "cards": [
            f.card("In-situ volume", "{} m³".format(f.num(volume, 3)), "", cur, "text"),
            f.card("Loosened volume", "{} m³".format(f.num(bulked, 3)), "", cur, "text"),
            f.card("Truck loads", f.int_(trucks), "{} m³ per truck".format(f.num(truck, 1)), cur, "text"),
            f.card("Soil to remove", "{} tonnes".format(f.num(bulked * 1.6, 1)), "at 1.6 t/m³", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Length", "{} m".format(f.num(length, 2))],
            ["Width", "{} m".format(f.num(width, 2))],
            ["Depth", "{} m".format(f.num(depth, 2))],
            ["In-situ volume", "{} m³".format(f.num(volume, 3))],
            ["Bulked volume", "{} m³".format(f.num(bulked, 3))],
            ["Truck loads", f.int_(trucks)],
        ], "Excavation")},
    }


# --------------------------------------------------------------------------- #
# 23. water tank
# --------------------------------------------------------------------------- #
def water_tank(inputs, schema):
    cur = _cur(schema)
    length = f.numval(inputs.get("length"), 2)
    width = f.numval(inputs.get("width"), 2)
    height = f.numval(inputs.get("height"), 1.5)
    persons = f.numval(inputs.get("persons"), 4)
    per_capita = f.numval(inputs.get("per_capita"), 135)
    volume = length * width * height
    litres = volume * 1000
    gallons = litres * 0.264172
    daily = persons * per_capita
    days = litres / daily if daily else 0
    return {
        "summary": f.summary("Tank capacity", "{} L".format(f.num(litres, 0)),
                             "{} m³ · for {} persons".format(f.num(volume, 3), f.int_(persons)), cur, "text"),
        "cards": [
            f.card("Volume", "{} m³".format(f.num(volume, 4)), "", cur, "text"),
            f.card("Capacity", "{} L".format(f.num(litres, 0)), "", cur, "text"),
            f.card("Capacity (US gal)", f.num(gallons, 0), "", cur, "text"),
            f.card("Daily demand", "{} L/day".format(f.num(daily, 0)), "{} L per person".format(f.int_(per_capita)), cur, "text"),
            f.card("Lasts", "{} days".format(f.num(days, 1)), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Length", "{} m".format(f.num(length, 2))],
            ["Width", "{} m".format(f.num(width, 2))],
            ["Height", "{} m".format(f.num(height, 2))],
            ["Volume", "{} m³".format(f.num(volume, 4))],
            ["Litres", f.num(litres, 0)],
            ["Days of supply", f.num(days, 1)],
        ], "Tank details")},
    }


# --------------------------------------------------------------------------- #
# 24. electrical load
# --------------------------------------------------------------------------- #
def electrical_load(inputs, schema):
    cur = _cur(schema)
    load = f.numval(inputs.get("load"), 5000)
    voltage = f.numval(inputs.get("voltage"), 230)
    pf = f.numval(inputs.get("power_factor"), 0.8)
    phase = inputs.get("phase", "single")
    demand = f.numval(inputs.get("demand"), 80)
    future = f.numval(inputs.get("future"), 20)
    if pf <= 0:
        pf = 0.8
    operating = load * demand / 100.0
    design = operating * (1 + future / 100.0)
    if phase == "three":
        current = design / (math.sqrt(3) * voltage * pf)
        formula = "I = P ÷ (√3 × V × pf)"
    else:
        current = design / (voltage * pf)
        formula = "I = P ÷ (V × pf)"
    breaker = _next_from(_BREAKERS, current * 1.25)
    return {
        "summary": f.summary("Design current", "{} A".format(f.num(current, 2)),
                             "{} {:.0f} V · {}".format(phase, voltage, formula), cur, "text"),
        "cards": [
            f.card("Connected load", "{} W".format(f.int_(load)), "", cur, "text"),
            f.card("Operating load", "{} W".format(f.int_(operating)), "{}% demand".format(f.int_(demand)), cur, "text"),
            f.card("Design load", "{} W".format(f.int_(design)), "{}% future".format(f.int_(future)), cur, "text"),
            f.card("Current", "{} A".format(f.num(current, 2)), "", cur, "text"),
            f.card("Recommended breaker", "{} A".format(f.int_(breaker)), "1.25× margin", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Connected load", "{} W".format(f.int_(load))],
            ["Demand factor", f.pct(demand, 0)],
            ["Design load", "{} W".format(f.num(design, 0))],
            ["System", phase],
            ["Current", "{} A".format(f.num(current, 3))],
            ["Breaker", "{} A".format(f.int_(breaker))],
        ], "Load calculation")},
    }


# --------------------------------------------------------------------------- #
# 25. series / parallel resistors
# --------------------------------------------------------------------------- #
def series_parallel_resistor(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "series")
    raw = inputs.get("values") or "10, 20, 30"
    vals = []
    for tok in raw.replace(";", ",").split(","):
        tok = tok.strip()
        if tok:
            try:
                vals.append(float(tok))
            except ValueError:
                pass
    if not vals:
        vals = [10.0]
    if mode == "parallel":
        inv = sum(1.0 / v for v in vals if v != 0)
        total = (1.0 / inv) if inv else 0
        label = "Parallel"
    else:
        total = sum(vals)
        label = "Series"
    return {
        "summary": f.summary("{} resistance".format(label), "{} Ω".format(f.num(total, 4)),
                             "{} resistors".format(len(vals)), cur, "text"),
        "cards": [
            f.card("Equivalent resistance", "{} Ω".format(f.num(total, 4)), "", cur, "text"),
            f.card("Number of resistors", f.int_(len(vals)), "", cur, "text"),
            f.card("Largest", "{} Ω".format(f.num(max(vals), 4)), "", cur, "text"),
            f.card("Smallest", "{} Ω".format(f.num(min(vals), 4)), "", cur, "text"),
        ],
        "tables": {"values": f.table(["#", "Resistance"], [[f.int_(i + 1), "{} Ω".format(f.num(v, 4))] for i, v in enumerate(vals)], "Resistors")},
    }


# --------------------------------------------------------------------------- #
# 26. LED series resistor
# --------------------------------------------------------------------------- #
def led_resistor(inputs, schema):
    cur = _cur(schema)
    supply = f.numval(inputs.get("supply"), 12)
    vf = f.numval(inputs.get("forward_voltage"), 2.0)
    current_ma = f.numval(inputs.get("current"), 20)
    current = current_ma / 1000.0
    r = (supply - vf) / current if current else 0
    p = (supply - vf) * current
    nearest = _next_from(_E12, r)
    if nearest < r:
        # scale to the next decade of preferred values
        nearest = _next_from([v * 10 for v in _E12], r)
    return {
        "summary": f.summary("Series resistor", "{} Ω".format(f.num(r, 2)),
                             "to run at {} mA from {} V".format(f.num(current_ma, 1), f.num(supply, 2)), cur, "text"),
        "cards": [
            f.card("Calculated R", "{} Ω".format(f.num(r, 3)), "", cur, "text"),
            f.card("Nearest E12", "{} Ω".format(f.num(nearest, 1)), "", cur, "text"),
            f.card("Voltage across R", "{} V".format(f.num(supply - vf, 3)), "", cur, "text"),
            f.card("Power dissipated", "{} W".format(f.num(p, 4)), "choose ≥ 2×", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Supply", "{} V".format(f.num(supply, 3))],
            ["LED forward voltage", "{} V".format(f.num(vf, 3))],
            ["LED current", "{} mA".format(f.num(current_ma, 2))],
            ["Resistor", "{} Ω".format(f.num(r, 3))],
            ["Power", "{} W".format(f.num(p, 5))],
        ], "LED resistor")},
    }


# --------------------------------------------------------------------------- #
# 27. 555 timer
# --------------------------------------------------------------------------- #
def timer_555(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "astable")
    r1 = f.numval(inputs.get("r1"), 10)  # kΩ
    r2 = f.numval(inputs.get("r2"), 47)  # kΩ
    c = f.numval(inputs.get("c"), 10)  # µF
    r1o, r2o, co = r1 * 1000.0, r2 * 1000.0, c * 1e-6
    if mode == "monostable":
        t = 1.1 * r1o * co
        return {
            "summary": f.summary("Pulse width", "{} s".format(f.num(t, 4)),
                                 "monostable, R = {} kΩ, C = {} µF".format(f.num(r1, 2), f.num(c, 3)), cur, "text"),
            "cards": [f.card("Pulse width", "{} s".format(f.num(t, 4)), "", cur, "text"),
                      f.card("Pulse width", "{} ms".format(f.num(t * 1000, 2)), "", cur, "text"),
                      f.card("R", "{} kΩ".format(f.num(r1, 3)), "", cur, "text"),
                      f.card("C", "{} µF".format(f.num(c, 4)), "", cur, "text")],
        }
    denom = (r1o + 2 * r2o) * co
    freq = 1.44 / denom if denom else 0
    t_high = 0.693 * (r1o + r2o) * co
    t_low = 0.693 * r2o * co
    period = t_high + t_low
    duty = (t_high / period * 100.0) if period else 0
    return {
        "summary": f.summary("Output frequency", "{} Hz".format(f.num(freq, 3)),
                             "duty cycle {}%".format(f.num(duty, 1)), cur, "text"),
        "cards": [
            f.card("Frequency", "{} Hz".format(f.num(freq, 3)), "", cur, "text"),
            f.card("Period", "{} ms".format(f.num(period * 1000, 3)), "", cur, "text"),
            f.card("Time high", "{} ms".format(f.num(t_high * 1000, 3)), "", cur, "text"),
            f.card("Time low", "{} ms".format(f.num(t_low * 1000, 3)), "", cur, "text"),
            f.card("Duty cycle", f.pct(duty, 1), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["R1", "{} kΩ".format(f.num(r1, 3))],
            ["R2", "{} kΩ".format(f.num(r2, 3))],
            ["C", "{} µF".format(f.num(c, 4))],
            ["Frequency", "{} Hz".format(f.num(freq, 4))],
            ["Duty", f.pct(duty, 2)],
        ], "Astable 555")},
    }


# --------------------------------------------------------------------------- #
# 28. RC time constant
# --------------------------------------------------------------------------- #
def rc_time_constant(inputs, schema):
    cur = _cur(schema)
    r = f.numval(inputs.get("r"), 10)  # kΩ
    c = f.numval(inputs.get("c"), 100)  # µF
    tau = r * 1000.0 * c * 1e-6
    fc = 1.0 / (2 * math.pi * tau) if tau else 0
    return {
        "summary": f.summary("Time constant (τ)", "{} s".format(f.num(tau, 4)),
                             "R = {} kΩ, C = {} µF".format(f.num(r, 3), f.num(c, 3)), cur, "text"),
        "cards": [
            f.card("Time constant", "{} s".format(f.num(tau, 4)), "{} ms".format(f.num(tau * 1000, 2)), cur, "text"),
            f.card("1τ (63.2%)", "{} s".format(f.num(tau, 4)), "", cur, "text"),
            f.card("5τ (99.3%)", "{} s".format(f.num(5 * tau, 4)), "", cur, "text"),
            f.card("Cut-off frequency", "{} Hz".format(f.num(fc, 4)), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Time", "Charge level"], [
            ["1τ", "63.2%"],
            ["2τ", "86.5%"],
            ["3τ", "95.0%"],
            ["4τ", "98.2%"],
            ["5τ", "99.3%"],
        ], "Charging curve")},
    }


# --------------------------------------------------------------------------- #
# 29. battery life
# --------------------------------------------------------------------------- #
def battery_life(inputs, schema):
    cur = _cur(schema)
    capacity = f.numval(inputs.get("capacity"), 3000)  # mAh
    load = f.numval(inputs.get("load"), 300)  # mA
    eff = f.numval(inputs.get("efficiency"), 85)
    hours = capacity * (eff / 100.0) / load if load else 0
    return {
        "summary": f.summary("Battery life", "{} hours".format(f.num(hours, 2)),
                             "{} mAh at {} mA draw".format(f.int_(capacity), f.num(load, 1)), cur, "text"),
        "cards": [
            f.card("Runtime", "{} h".format(f.num(hours, 2)), "", cur, "text"),
            f.card("Runtime", "{} days".format(f.num(hours / 24.0, 2)), "continuous", cur, "text"),
            f.card("Usable capacity", "{} mAh".format(f.num(capacity * eff / 100.0, 0)), "{}% efficiency".format(f.int_(eff)), cur, "text"),
            f.card("Load", "{} mA".format(f.num(load, 1)), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Capacity", "{} mAh".format(f.num(capacity, 0))],
            ["Efficiency", f.pct(eff, 0)],
            ["Load", "{} mA".format(f.num(load, 2))],
            ["Life", "{} h".format(f.num(hours, 3))],
        ], "Battery life")},
    }


# --------------------------------------------------------------------------- #
# 30. gear ratio
# --------------------------------------------------------------------------- #
def gear_ratio(inputs, schema):
    cur = _cur(schema)
    driver = f.numval(inputs.get("driver"), 12)
    driven = f.numval(inputs.get("driven"), 36)
    rpm = f.numval(inputs.get("rpm"), 1500)
    ratio = driven / driver if driver else 0
    out_rpm = rpm * driver / driven if driven else 0
    torque_ratio = ratio
    return {
        "summary": f.summary("Gear ratio", "{} : 1".format(f.num(ratio, 3)),
                             "{} teeth → {} teeth".format(f.int_(driver), f.int_(driven)), cur, "text"),
        "cards": [
            f.card("Gear ratio", "{} : 1".format(f.num(ratio, 3)), "", cur, "text"),
            f.card("Output speed", "{} rpm".format(f.num(out_rpm, 2)), "from {} rpm".format(f.int_(rpm)), cur, "text"),
            f.card("Torque multiplication", "{}×".format(f.num(torque_ratio, 3)), "ideal", cur, "text"),
            f.card("Speed reduction", "{}%".format(f.num((1 - 1 / ratio) * 100 if ratio else 0, 1)), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Driver teeth", f.int_(driver)],
            ["Driven teeth", f.int_(driven)],
            ["Input speed", "{} rpm".format(f.num(rpm, 1))],
            ["Output speed", "{} rpm".format(f.num(out_rpm, 2))],
            ["Ratio", f.num(ratio, 3)],
        ], "Gears")},
    }


# --------------------------------------------------------------------------- #
# 31. engine displacement
# --------------------------------------------------------------------------- #
def engine_cc(inputs, schema):
    cur = _cur(schema)
    bore = f.numval(inputs.get("bore"), 90)  # mm
    stroke = f.numval(inputs.get("stroke"), 90)  # mm
    cylinders = f.numval(inputs.get("cylinders"), 4)
    cc = math.pi / 4.0 * bore * bore * stroke * cylinders / 1000.0
    litres = cc / 1000.0
    return {
        "summary": f.summary("Engine displacement", "{} cc".format(f.num(cc, 0)),
                             "{} cylinders · {} × {} mm".format(f.int_(cylinders), f.int_(bore), f.int_(stroke)), cur, "text"),
        "cards": [
            f.card("Displacement", "{} cc".format(f.num(cc, 0)), "{} L".format(f.num(litres, 3)), cur, "text"),
            f.card("Per cylinder", "{} cc".format(f.num(cc / cylinders if cylinders else 0, 0)), "", cur, "text"),
            f.card("Bore", "{} mm".format(f.num(bore, 1)), "", cur, "text"),
            f.card("Stroke", "{} mm".format(f.num(stroke, 1)), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Bore", "{} mm".format(f.num(bore, 2))],
            ["Stroke", "{} mm".format(f.num(stroke, 2))],
            ["Cylinders", f.int_(cylinders)],
            ["Displacement", "{} cc".format(f.num(cc, 1))],
            ["Displacement", "{} L".format(f.num(litres, 4))],
        ], "Engine")},
    }


# --------------------------------------------------------------------------- #
# 32. stress & strain
# --------------------------------------------------------------------------- #
def stress_strain(inputs, schema):
    cur = _cur(schema)
    force = f.numval(inputs.get("force"), 10000)  # N
    area = f.numval(inputs.get("area"), 100)  # mm²
    original = f.numval(inputs.get("original"), 1000)  # mm
    change = f.numval(inputs.get("change"), 0.5)  # mm
    stress = force / area if area else 0  # N/mm² = MPa
    strain = change / original if original else 0
    modulus = stress / strain / 1000.0 if strain else 0  # GPa
    elongation = strain * 100.0
    return {
        "summary": f.summary("Stress", "{} MPa".format(f.num(stress, 3)),
                             "strain {} · E {} GPa".format(f.num(strain, 5), f.num(modulus, 2)), cur, "text"),
        "cards": [
            f.card("Stress", "{} MPa".format(f.num(stress, 3)), "N/mm²", cur, "text"),
            f.card("Strain", f.num(strain, 6), "mm/mm", cur, "text"),
            f.card("Young's modulus", "{} GPa".format(f.num(modulus, 3)), "", cur, "text"),
            f.card("Elongation", f.pct(elongation, 3), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Force", "{} N".format(f.num(force, 1))],
            ["Area", "{} mm²".format(f.num(area, 2))],
            ["Stress", "{} MPa".format(f.num(stress, 4))],
            ["Strain", f.num(strain, 6)],
            ["Young's modulus", "{} GPa".format(f.num(modulus, 3))],
        ], "Stress & strain")},
    }


# --------------------------------------------------------------------------- #
# 33. beam deflection
# --------------------------------------------------------------------------- #
def beam_deflection(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "simply_point")
    load = f.numval(inputs.get("load"), 1000)  # N
    length = f.numval(inputs.get("length"), 3)  # m
    e_gpa = f.numval(inputs.get("e"), 200)  # GPa
    i_cm4 = f.numval(inputs.get("i"), 2000)  # cm⁴
    E = e_gpa * 1e9  # N/m²
    I = i_cm4 * 1e-8  # m⁴
    EI = E * I
    if mode == "cantilever_point":
        d = load * length ** 3 / (3 * EI) if EI else 0
        label = "Cantilever · point load at end"
    elif mode == "cantilever_udl":
        d = load * length ** 3 / (8 * EI) if EI else 0
        label = "Cantilever · UDL"
    elif mode == "simply_udl":
        d = 5 * load * length ** 3 / (384 * EI) if EI else 0
        label = "Simply supported · UDL"
    else:
        d = load * length ** 3 / (48 * EI) if EI else 0
        label = "Simply supported · point load at centre"
    d_mm = d * 1000.0
    limit = length * 1000.0 / 250.0
    return {
        "summary": f.summary("Maximum deflection", "{} mm".format(f.num(d_mm, 3)),
                             label, cur, "text"),
        "cards": [
            f.card("Deflection", "{} mm".format(f.num(d_mm, 3)), "", cur, "text"),
            f.card("Span / 250 limit", "{} mm".format(f.num(limit, 3)), "serviceability check", cur, "text"),
            f.card("Flexural rigidity EI", "{} kN·m²".format(f.num(EI / 1000.0, 0)), "", cur, "text"),
            f.card("Status", "OK" if d_mm <= limit else "Exceeds limit", "", cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["Load", "{} N".format(f.num(load, 1))],
            ["Span", "{} m".format(f.num(length, 3))],
            ["E", "{} GPa".format(f.num(e_gpa, 1))],
            ["I", "{} cm⁴".format(f.num(i_cm4, 1))],
            ["Deflection", "{} mm".format(f.num(d_mm, 4))],
        ], "Beam")},
    }


# --------------------------------------------------------------------------- #
# 34. thermal expansion
# --------------------------------------------------------------------------- #
_ALPHA = {"steel": 12e-6, "aluminium": 23e-6, "copper": 17e-6, "concrete": 10e-6,
          "glass": 9e-6, "brass": 19e-6, "cast iron": 11e-6}


def thermal_expansion(inputs, schema):
    cur = _cur(schema)
    material = inputs.get("material", "steel")
    alpha = _ALPHA.get(material, 12e-6)
    length = f.numval(inputs.get("length"), 10)  # m
    delta_t = f.numval(inputs.get("delta_t"), 40)  # °C
    dl = alpha * length * delta_t
    final = length + dl
    return {
        "summary": f.summary("Change in length", "{} mm".format(f.num(dl * 1000, 3)),
                             "{} m of {} for ΔT {} °C".format(f.num(length, 3), material, f.num(delta_t, 1)), cur, "text"),
        "cards": [
            f.card("Expansion", "{} mm".format(f.num(dl * 1000, 3)), "", cur, "text"),
            f.card("Strain", f.num(dl / length if length else 0, 6), "mm/mm", cur, "text"),
            f.card("Final length", "{} m".format(f.num(final, 5)), "", cur, "text"),
            f.card("Expansion coefficient", "{:.2e} /°C".format(alpha), material, cur, "text"),
        ],
        "tables": {"values": f.table(["Material", "α (per °C)"], [
            [m, "{:.2e}".format(a)] for m, a in _ALPHA.items()
        ], "Coefficients")},
    }


# --------------------------------------------------------------------------- #
# 35. download time
# --------------------------------------------------------------------------- #
_SIZE = {"MB": 1e6, "GB": 1e9, "TB": 1e12}


def download_time(inputs, schema):
    cur = _cur(schema)
    size = f.numval(inputs.get("size"), 5)
    size_unit = inputs.get("size_unit", "GB")
    speed = f.numval(inputs.get("speed"), 100)
    speed_unit = inputs.get("speed_unit", "Mbps")
    overhead = f.numval(inputs.get("overhead"), 5)
    bytes_total = size * _SIZE.get(size_unit, 1e9)
    bits = bytes_total * 8
    if speed_unit == "Mbps":
        bits_per_s = speed * 1e6
    else:  # MB/s
        bits_per_s = speed * 8e6
    seconds = bits / bits_per_s * (1 + overhead / 100.0) if bits_per_s else 0
    mbps = bits / (seconds * 1e6) if seconds else 0
    speed_MBps = bits_per_s / 8e6
    return {
        "summary": f.summary("Download time", _hms(seconds),
                             "{} {} at {} {}".format(f.num(size, 2), size_unit, f.num(speed, 2), speed_unit), cur, "text"),
        "cards": [
            f.card("Time", _hms(seconds), "", cur, "text"),
            f.card("Time (seconds)", f.num(seconds, 2), "", cur, "text"),
            f.card("Time (minutes)", f.num(seconds / 60.0, 3), "", cur, "text"),
            f.card("Payload", "{} {}".format(f.num(size, 2), size_unit), "", cur, "text"),
            f.card("Effective speed", "{} MB/s".format(f.num(speed_MBps, 3)), "{} overhead".format(f.pct(overhead, 0)), cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["File size", "{} {}".format(f.num(size, 3), size_unit)],
            ["Link speed", "{} {}".format(f.num(speed, 3), speed_unit)],
            ["Overhead", f.pct(overhead, 1)],
            ["Download time", _hms(seconds)],
            ["Download time", "{} s".format(f.num(seconds, 2))],
        ], "Download")},
    }


# --------------------------------------------------------------------------- #
# 36. data usage
# --------------------------------------------------------------------------- #
_QUALITY = {"audio": 0.05, "144p": 0.15, "240p": 0.30, "360p": 0.50, "480p": 0.70,
            "720p": 1.50, "1080p": 3.00, "1440p": 5.00, "4k": 7.00}


def data_usage(inputs, schema):
    cur = _cur(schema)
    quality = inputs.get("quality", "1080p")
    rate = _QUALITY.get(quality, 3.0)  # GB/hour
    hours = f.numval(inputs.get("hours"), 2)
    days = f.numval(inputs.get("days"), 30)
    daily = rate * hours
    total = daily * days
    return {
        "summary": f.summary("Data usage", "{} GB".format(f.num(total, 2)),
                             "{} at {} h/day for {} days".format(quality, f.num(hours, 1), f.int_(days)), cur, "text"),
        "cards": [
            f.card("Per hour", "{} GB".format(f.num(rate, 2)), "", cur, "text"),
            f.card("Per day", "{} GB".format(f.num(daily, 2)), "", cur, "text"),
            f.card("Total", "{} GB".format(f.num(total, 2)), "{} days".format(f.int_(days)), cur, "text"),
            f.card("Per month", "{} GB".format(f.num(daily * 30, 2)), "", cur, "text"),
        ],
        "tables": {"rates": f.table(["Quality", "GB/hour"], [[q, f.num(r, 2)] for q, r in _QUALITY.items()], "Streaming rates")},
    }


# --------------------------------------------------------------------------- #
# 37. RAID
# --------------------------------------------------------------------------- #
def raid(inputs, schema):
    cur = _cur(schema)
    n = int(f.numval(inputs.get("drives"), 4))
    cap = f.numval(inputs.get("capacity"), 4)  # TB
    level = inputs.get("level", "5")
    n = max(n, 1)
    raw = n * cap
    if level == "0":
        usable = raw
        tol = 0
        note = "Striping — no redundancy"
    elif level == "1":
        usable = cap
        tol = 1
        note = "Mirroring"
    elif level == "6":
        usable = max(n - 2, 0) * cap
        tol = 2
        note = "Dual parity"
    elif level == "10":
        usable = (n // 2) * cap
        tol = 1
        note = "Mirrored stripes"
    else:
        usable = max(n - 1, 0) * cap
        tol = 1
        note = "Single parity"
    eff = usable / raw * 100.0 if raw else 0
    return {
        "summary": f.summary("RAID {} usable capacity".format(level), "{} TB".format(f.num(usable, 2)),
                             "from {} × {} TB drives".format(n, f.num(cap, 2)), cur, "text"),
        "cards": [
            f.card("Usable capacity", "{} TB".format(f.num(usable, 2)), "", cur, "text"),
            f.card("Raw capacity", "{} TB".format(f.num(raw, 2)), "", cur, "text"),
            f.card("Overhead", "{} TB".format(f.num(raw - usable, 2)), "", cur, "text"),
            f.card("Efficiency", f.pct(eff, 1), "", cur, "text"),
            f.card("Fault tolerance", "{} drive(s)".format(tol), note, cur, "text"),
        ],
        "tables": {"values": f.table(["Item", "Value"], [
            ["RAID level", level],
            ["Drives", f.int_(n)],
            ["Drive size", "{} TB".format(f.num(cap, 2))],
            ["Usable", "{} TB".format(f.num(usable, 2))],
            ["Raw", "{} TB".format(f.num(raw, 2))],
            ["Efficiency", f.pct(eff, 1)],
        ], "RAID")},
    }


# --------------------------------------------------------------------------- #
# 38. unix timestamp
# --------------------------------------------------------------------------- #
def unix_timestamp(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "to_date")
    offset = f.numval(inputs.get("offset"), 5.5)  # hours
    if mode == "to_timestamp":
        date_str = (inputs.get("date") or "2026-01-01 00:00:00").strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(date_str, fmt)
                break
            except ValueError:
                dt = None
        if dt is None:
            return {"summary": f.summary("Invalid date", "—", "Use YYYY-MM-DD HH:MM:SS", cur, "text"),
                    "cards": [f.card("Input", date_str, "", cur, "text")]}
        epoch = int((dt - datetime(1970, 1, 1)).total_seconds())
        rows = [["Unix timestamp", str(epoch)],
                ["Milliseconds", str(epoch * 1000)],
                ["Date", dt.strftime("%Y-%m-%d %H:%M:%S")]]
        return {
            "summary": f.summary("Unix timestamp", str(epoch), "for {}".format(date_str), cur, "text"),
            "cards": [f.card("Seconds", str(epoch), "", cur, "text"),
                      f.card("Milliseconds", str(epoch * 1000), "", cur, "text"),
                      f.card("Date", dt.strftime("%Y-%m-%d %H:%M:%S"), "", cur, "text")],
            "tables": {"values": f.table(["Item", "Value"], rows, "Conversion")},
        }
    ts = f.numval(inputs.get("timestamp"), 1767225600)
    utc = datetime(1970, 1, 1) + timedelta(seconds=ts)
    local = utc + timedelta(hours=offset)
    rows = [["UTC", utc.strftime("%Y-%m-%d %H:%M:%S")],
            ["Local (UTC{:+g})".format(offset), local.strftime("%Y-%m-%d %H:%M:%S")],
            ["ISO 8601 (UTC)", utc.strftime("%Y-%m-%dT%H:%M:%SZ")],
            ["Milliseconds", str(int(ts * 1000))]]
    return {
        "summary": f.summary("Date & time", utc.strftime("%Y-%m-%d %H:%M:%S"),
                             "UTC · timestamp {}".format(f.int_(ts)), cur, "text"),
        "cards": [
            f.card("UTC", utc.strftime("%Y-%m-%d %H:%M:%S"), "", cur, "text"),
            f.card("Local", local.strftime("%Y-%m-%d %H:%M:%S"), "UTC{:+g}".format(offset), cur, "text"),
            f.card("Unix ms", str(int(ts * 1000)), "", cur, "text"),
            f.card("Timestamp", f.int_(ts), "", cur, "text"),
        ],
        "tables": {"values": f.table(["Format", "Value"], rows, "Conversion")},
    }


# --------------------------------------------------------------------------- #
# 39. password strength
# --------------------------------------------------------------------------- #
def password_strength(inputs, schema):
    cur = _cur(schema)
    pw = inputs.get("password") or "Password@123"
    length = len(pw)
    pool = 0
    if any(c.islower() for c in pw):
        pool += 26
    if any(c.isupper() for c in pw):
        pool += 26
    if any(c.isdigit() for c in pw):
        pool += 10
    if any(not c.isalnum() for c in pw):
        pool += 33
    entropy = length * math.log2(pool) if pool else 0
    if entropy < 28:
        label, tone = "Very weak", "danger"
    elif entropy < 36:
        label, tone = "Weak", "warn"
    elif entropy < 60:
        label, tone = "Reasonable", "ok"
    elif entropy < 80:
        label, tone = "Strong", "ok"
    else:
        label, tone = "Very strong", "ok"
    guesses = 2 ** entropy
    crack = guesses / 1e10  # 10 billion guesses/sec
    return {
        "summary": f.summary("Password strength", label, "{} bits of entropy".format(f.num(entropy, 1)), cur, "text"),
        "cards": [
            f.card("Entropy", "{} bits".format(f.num(entropy, 1)), tone, cur, "text"),
            f.card("Length", f.int_(length), "", cur, "text"),
            f.card("Character pool", f.int_(pool), "", cur, "text"),
            f.card("Offline crack (10B/s)", _hms(crack) if crack < 3.15e10 else "{} years".format(f.num(crack / 3.15e7, 0)), "", cur, "text"),
        ],
        "stats": [
            f.stat("Lowercase", "Yes" if any(c.islower() for c in pw) else "No"),
            f.stat("Uppercase", "Yes" if any(c.isupper() for c in pw) else "No"),
            f.stat("Digits", "Yes" if any(c.isdigit() for c in pw) else "No"),
            f.stat("Symbols", "Yes" if any(not c.isalnum() for c in pw) else "No"),
        ],
        "tables": {"values": f.table(["Length range", "Strength"], [
            ["< 8", "Weak"], ["8–11", "Reasonable"], ["12–15", "Strong"], ["16+", "Very strong"],
        ], "Guidance")},
        "note": "Entropy = length × log₂(pool). Time assumes an offline attacker at 10 billion guesses/second.",
    }


# --------------------------------------------------------------------------- #
# 40. molar mass
# --------------------------------------------------------------------------- #
_ATOMIC = {
    "H": 1.008, "He": 4.0026, "Li": 6.94, "Be": 9.0122, "B": 10.81, "C": 12.011,
    "N": 14.007, "O": 15.999, "F": 18.998, "Ne": 20.180, "Na": 22.990, "Mg": 24.305,
    "Al": 26.982, "Si": 28.085, "P": 30.974, "S": 32.06, "Cl": 35.45, "Ar": 39.948,
    "K": 39.098, "Ca": 40.078, "Sc": 44.956, "Ti": 47.867, "V": 50.942, "Cr": 51.996,
    "Mn": 54.938, "Fe": 55.845, "Co": 58.933, "Ni": 58.693, "Cu": 63.546, "Zn": 65.38,
    "Br": 79.904, "Ag": 107.87, "I": 126.90, "Ba": 137.33, "Au": 196.97, "Hg": 200.59,
    "Pb": 207.2, "Sn": 118.71,
}


def _parse_formula(formula):
    i = 0
    n = len(formula)

    def read_number():
        nonlocal i
        num = ""
        while i < n and formula[i].isdigit():
            num += formula[i]
            i += 1
        return int(num) if num else 1

    def parse_group():
        nonlocal i
        counts = {}
        while i < n:
            ch = formula[i]
            if ch == "(":
                i += 1
                sub = parse_group()
                if i < n and formula[i] == ")":
                    i += 1
                mult = read_number()
                for k, v in sub.items():
                    counts[k] = counts.get(k, 0) + v * mult
            elif ch == ")":
                break
            elif ch.isupper():
                i += 1
                sym = ch
                while i < n and formula[i].islower():
                    sym += formula[i]
                    i += 1
                counts[sym] = counts.get(sym, 0) + read_number()
            else:
                i += 1
        return counts

    return parse_group()


def molar_mass(inputs, schema):
    cur = _cur(schema)
    formula = (inputs.get("formula") or "H2O").strip().replace(" ", "")
    try:
        counts = _parse_formula(formula)
    except Exception:
        counts = {}
    unknown = [s for s in counts if s not in _ATOMIC]
    total = sum(_ATOMIC.get(s, 0) * c for s, c in counts.items())
    if not counts or unknown:
        return {
            "summary": f.summary("Molar mass", "—",
                                 "Unknown element(s): {}".format(", ".join(unknown)) if unknown else "Empty formula",
                                 cur, "text"),
            "cards": [f.card("Formula", formula, "", cur, "text")],
        }
    mass = sum(_ATOMIC[s] * c for s, c in counts.items())
    rows = []
    for s, c in sorted(counts.items()):
        contrib = _ATOMIC[s] * c
        rows.append([s, f.int_(c), f.num(_ATOMIC[s], 4), f.num(contrib, 4),
                     f.pct(contrib / mass * 100.0 if mass else 0, 2)])
    return {
        "summary": f.summary("Molar mass", "{} g/mol".format(f.num(mass, 4)),
                             "{} ({} atoms)".format(formula, sum(counts.values())), cur, "text"),
        "cards": [
            f.card("Molar mass", "{} g/mol".format(f.num(mass, 4)), "", cur, "text"),
            f.card("Atoms per molecule", f.int_(sum(counts.values())), "", cur, "text"),
            f.card("Distinct elements", f.int_(len(counts)), "", cur, "text"),
            f.card("Mass of 1 mol", "{} g".format(f.num(mass, 3)), "", cur, "text"),
        ],
        "tables": {"composition": f.table(["Element", "Count", "Atomic mass", "Contribution", "% by mass"],
                                          rows, "Composition")},
    }


# --------------------------------------------------------------------------- #
# 41. ideal gas law
# --------------------------------------------------------------------------- #
def ideal_gas_law(inputs, schema):
    cur = _cur(schema)
    solve_for = inputs.get("solve_for", "pressure")
    P = f.numval(inputs.get("pressure"), 101.325)  # kPa
    V = f.numval(inputs.get("volume"), 22.4)  # L
    n = f.numval(inputs.get("moles"), 1)  # mol
    T = f.numval(inputs.get("temperature"), 273.15)  # K
    R = 8.314  # kPa·L/(mol·K)
    if solve_for == "volume":
        V = n * R * T / P if P else 0
    elif solve_for == "moles":
        n = P * V / (R * T) if T else 0
    elif solve_for == "temperature":
        T = P * V / (n * R) if n else 0
    else:
        P = n * R * T / V if V else 0
    return {
        "summary": f.summary("Solved for {}".format(solve_for), "{}".format(
            {"pressure": "{} kPa".format(f.num(P, 4)),
             "volume": "{} L".format(f.num(V, 4)),
             "moles": "{} mol".format(f.num(n, 4)),
             "temperature": "{} K".format(f.num(T, 3))}.get(solve_for, "")),
            "PV = nRT · R = 8.314", cur, "text"),
        "cards": [
            f.card("Pressure", "{} kPa".format(f.num(P, 4)), "", cur, "text"),
            f.card("Volume", "{} L".format(f.num(V, 4)), "", cur, "text"),
            f.card("Moles", f.num(n, 4), "", cur, "text"),
            f.card("Temperature", "{} K".format(f.num(T, 3)), "{} °C".format(f.num(T - 273.15, 2)), cur, "text"),
        ],
        "tables": {"values": f.table(["Variable", "Value"], [
            ["P", "{} kPa".format(f.num(P, 4))],
            ["V", "{} L".format(f.num(V, 4))],
            ["n", "{} mol".format(f.num(n, 4))],
            ["T", "{} K".format(f.num(T, 3))],
            ["R", "8.314 kPa·L/(mol·K)"],
        ], "State")},
    }


# --------------------------------------------------------------------------- #
# 42. pH
# --------------------------------------------------------------------------- #
def ph_calculator(inputs, schema):
    cur = _cur(schema)
    mode = inputs.get("mode", "from_ph")
    value = f.numval(inputs.get("value"), 7)
    if mode == "from_h":
        h = value if value > 0 else 1e-7
        ph = -math.log10(h)
    else:
        ph = value
        h = 10 ** (-ph)
    poh = 14 - ph
    oh = 10 ** (-poh)
    if ph < 7:
        nature = "Acidic"
    elif ph > 7:
        nature = "Basic"
    else:
        nature = "Neutral"
    return {
        "summary": f.summary("pH", f.num(ph, 3), nature, cur, "text"),
        "cards": [
            f.card("pH", f.num(ph, 3), "", cur, "text"),
            f.card("pOH", f.num(poh, 3), "", cur, "text"),
            f.card("[H⁺]", "{:.3e} mol/L".format(h), "", cur, "text"),
            f.card("[OH⁻]", "{:.3e} mol/L".format(oh), "", cur, "text"),
            f.card("Nature", nature, "", cur, "text"),
        ],
        "tables": {"values": f.table(["Scale", "Value"], [
            ["pH", f.num(ph, 4)], ["pOH", f.num(poh, 4)],
            ["[H⁺]", "{:.4e}".format(h)], ["[OH⁻]", "{:.4e}".format(oh)],
        ], "pH values")},
    }


# --------------------------------------------------------------------------- #
# 43. statistics
# --------------------------------------------------------------------------- #
def statistics(inputs, schema):
    cur = _cur(schema)
    raw = inputs.get("data") or "10, 20, 30, 40, 50"
    vals = []
    for tok in raw.replace(";", ",").split(","):
        tok = tok.strip()
        if tok:
            try:
                vals.append(float(tok))
            except ValueError:
                pass
    if not vals:
        vals = [0.0]
    n = len(vals)
    s = sorted(vals)
    total = sum(vals)
    mean = total / n
    if n % 2:
        median = s[n // 2]
    else:
        median = (s[n // 2 - 1] + s[n // 2]) / 2.0
    counts = Counter(vals)
    max_count = max(counts.values())
    modes = [k for k, v in counts.items() if v == max_count and max_count > 1]
    var_p = sum((x - mean) ** 2 for x in vals) / n
    var_s = sum((x - mean) ** 2 for x in vals) / (n - 1) if n > 1 else 0
    return {
        "summary": f.summary("Mean", f.num(mean, 4),
                             "median {} · {} values".format(f.num(median, 4), f.int_(n)), cur, "text"),
        "cards": [
            f.card("Count", f.int_(n), "", cur, "text"),
            f.card("Sum", f.num(total, 4), "", cur, "text"),
            f.card("Mean", f.num(mean, 4), "", cur, "text"),
            f.card("Median", f.num(median, 4), "", cur, "text"),
            f.card("Mode", ", ".join(f.num(m, 4) for m in modes) if modes else "No mode", "", cur, "text"),
            f.card("Std dev (sample)", f.num(math.sqrt(var_s), 4), "", cur, "text"),
        ],
        "stats": [
            f.stat("Minimum", f.num(min(vals), 4)),
            f.stat("Maximum", f.num(max(vals), 4)),
            f.stat("Range", f.num(max(vals) - min(vals), 4)),
            f.stat("Variance (population)", f.num(var_p, 4)),
            f.stat("Variance (sample)", f.num(var_s, 4)),
            f.stat("Std dev (population)", f.num(math.sqrt(var_p), 4)),
        ],
        "tables": {"summary": f.table(["Statistic", "Value"], [
            ["Count", f.num(n, 0)], ["Sum", f.num(total, 4)], ["Mean", f.num(mean, 6)],
            ["Median", f.num(median, 6)], ["Mode", ", ".join(f.num(m, 4) for m in modes) if modes else "—"],
            ["Min", f.num(min(vals), 4)], ["Max", f.num(max(vals), 4)],
            ["Range", f.num(max(vals) - min(vals), 4)],
            ["Variance (pop.)", f.num(var_p, 6)], ["Variance (sample)", f.num(var_s, 6)],
            ["Std dev (pop.)", f.num(math.sqrt(var_p), 6)], ["Std dev (sample)", f.num(math.sqrt(var_s), 6)],
        ], "Summary statistics")},
    }


# --------------------------------------------------------------------------- #
# 44. interpolation
# --------------------------------------------------------------------------- #
def interpolation(inputs, schema):
    cur = _cur(schema)
    x1 = f.numval(inputs.get("x1"), 1)
    y1 = f.numval(inputs.get("y1"), 10)
    x2 = f.numval(inputs.get("x2"), 5)
    y2 = f.numval(inputs.get("y2"), 30)
    x = f.numval(inputs.get("x"), 3)
    slope = (y2 - y1) / (x2 - x1) if (x2 - x1) else 0
    y = y1 + (x - x1) * slope
    return {
        "summary": f.summary("Interpolated value", f.num(y, 4),
                             "at x = {}".format(f.num(x, 4)), cur, "text"),
        "cards": [
            f.card("x", f.num(x, 4), "", cur, "text"),
            f.card("y", f.num(y, 4), "", cur, "text"),
            f.card("Slope", f.num(slope, 6), "Δy/Δx", cur, "text"),
            f.card("y-intercept", f.num(y1 - slope * x1, 6), "", cur, "text"),
        ],
        "tables": {"points": f.table(["Point", "x", "y"], [
            ["1", f.num(x1, 4), f.num(y1, 4)],
            ["2", f.num(x2, 4), f.num(y2, 4)],
            ["Interpolated", f.num(x, 4), f.num(y, 4)],
        ], "Linear interpolation")},
    }


# --------------------------------------------------------------------------- #
# 45. significant figures
# --------------------------------------------------------------------------- #
def _count_sig(s):
    s = s.strip().lstrip("+-")
    if s == "":
        return 0
    if "e" in s.lower():
        s = s.lower().split("e")[0]
    if "." in s:
        digits = s.replace(".", "").lstrip("0")
        return len(digits)
    stripped = s.lstrip("0").rstrip("0")
    return len(stripped)


def significant_figures(inputs, schema):
    cur = _cur(schema)
    raw = (inputs.get("number") or "0.004560").strip()
    sig = int(f.numval(inputs.get("sig_figs"), 3))
    sig = max(1, min(15, sig))
    try:
        x = float(raw)
    except ValueError:
        return {"summary": f.summary("Invalid number", "—", raw, cur, "text"),
                "cards": [f.card("Input", raw, "", cur, "text")]}
    counted = _count_sig(raw)
    if x == 0:
        rounded = 0.0
    else:
        d = sig - 1 - math.floor(math.log10(abs(x)))
        rounded = round(x, d) if d < 0 else round(x, d)
    if rounded != 0 and (abs(rounded) >= 1e6 or abs(rounded) < 1e-3):
        display = "{:.{}e}".format(rounded, sig - 1)
    else:
        display = "{:.{}f}".format(rounded, max(sig - 1 - math.floor(math.log10(abs(rounded))), 0)) if rounded else "0"
    return {
        "summary": f.summary("Rounded to {} significant figures".format(sig), display,
                             "{} has {} significant figures".format(raw, counted), cur, "text"),
        "cards": [
            f.card("Original", raw, "", cur, "text"),
            f.card("Significant figures", f.int_(counted), "", cur, "text"),
            f.card("Round to", f.int_(sig), "", cur, "text"),
            f.card("Rounded value", display, "", cur, "text"),
        ],
        "tables": {"rules": f.table(["Rule", "Example"], [
            ["All non-zero digits count", "1234 → 4"],
            ["Zeros between non-zeros count", "1002 → 4"],
            ["Leading zeros never count", "0.0025 → 2"],
            ["Trailing zeros count after a decimal", "2.500 → 4"],
            ["Trailing zeros in a whole number don't count", "1500 → 2"],
        ], "Counting rules")},
    }


# --------------------------------------------------------------------------- #
# 46. HCF & LCM
# --------------------------------------------------------------------------- #
def hcf_lcm(inputs, schema):
    cur = _cur(schema)
    a = int(round(f.numval(inputs.get("a"), 12)))
    b = int(round(f.numval(inputs.get("b"), 18)))
    a, b = abs(a), abs(b)
    g = math.gcd(a, b)
    l = (a * b) // g if g else 0
    return {
        "summary": f.summary("HCF (GCD)", f.int_(g),
                             "LCM = {}".format(f.int_(l)), cur, "text"),
        "cards": [
            f.card("First number", f.int_(a), "", cur, "text"),
            f.card("Second number", f.int_(b), "", cur, "text"),
            f.card("HCF / GCD", f.int_(g), "", cur, "text"),
            f.card("LCM", f.int_(l), "", cur, "text"),
        ],
        "stats": [f.stat("Product", f.int_(a * b)),
                  f.stat("HCF × LCM", f.int_(g * l))],
        "tables": {"values": f.table(["Item", "Value"], [
            ["a", f.int_(a)], ["b", f.int_(b)],
            ["HCF", f.int_(g)], ["LCM", f.int_(l)],
            ["HCF × LCM", f.int_(g * l)], ["a × b", f.int_(a * b)],
        ], "HCF & LCM")},
    }


# --------------------------------------------------------------------------- #
# registry
# --------------------------------------------------------------------------- #
ENGINES = {
    "percentage-calculator": percentage,
    "ohms-law-calculator": ohms_law,
    "ip-subnet-calculator": ip_subnet,
    "concrete-calculator": concrete,
    "brick-calculator": brick,
    "steel-weight-calculator": steel_weight,
    "construction-cost-calculator": construction_cost,
    "tiles-calculator": tiles,
    "paint-calculator": paint,
    "solar-panel-calculator": solar_panel,
    "inverter-battery-calculator": inverter_battery,
    "wire-size-calculator": wire_size,
    "kw-kva-calculator": kw_kva,
    "resistor-color-code-calculator": resistor_color_code,
    "voltage-divider-calculator": voltage_divider,
    "torque-power-calculator": torque_power,
    "number-base-converter": number_base,
    "dilution-calculator": dilution,
    "area-volume-calculator": area_volume,
    "quadratic-equation-calculator": quadratic_equation,
    "plaster-calculator": plaster,
    "excavation-calculator": excavation,
    "water-tank-calculator": water_tank,
    "electrical-load-calculator": electrical_load,
    "series-parallel-resistor-calculator": series_parallel_resistor,
    "led-resistor-calculator": led_resistor,
    "555-timer-calculator": timer_555,
    "rc-time-constant-calculator": rc_time_constant,
    "battery-life-calculator": battery_life,
    "gear-ratio-calculator": gear_ratio,
    "engine-cc-calculator": engine_cc,
    "stress-strain-calculator": stress_strain,
    "beam-deflection-calculator": beam_deflection,
    "thermal-expansion-calculator": thermal_expansion,
    "download-time-calculator": download_time,
    "data-usage-calculator": data_usage,
    "raid-calculator": raid,
    "unix-timestamp-converter": unix_timestamp,
    "password-strength-calculator": password_strength,
    "molar-mass-calculator": molar_mass,
    "ideal-gas-law-calculator": ideal_gas_law,
    "ph-calculator": ph_calculator,
    "statistics-calculator": statistics,
    "interpolation-calculator": interpolation,
    "significant-figures-calculator": significant_figures,
    "hcf-lcm-calculator": hcf_lcm,
}


def _schema(slug, title, description, keywords, inputs, content,
            highlights=None, related=None, reviewed_on="1 Dec 2026"):
    return {
        "slug": slug,
        "engine": slug,
        "category": "engineering",
        "title": title,
        "h1": title,
        "description": description,
        "keywords": keywords,
        "reviewed_on": reviewed_on,
        "highlights": highlights or [],
        "inputs": inputs,
        "related": related or [],
        "content": content,
    }


SCHEMAS = [
    _schema(
        "percentage-calculator",
        "Percentage Calculator",
        "Work out a percentage of a number, what percent one number is of another, and percentage increase or decrease.",
        "percentage calculator, percent of, percentage change, increase decrease",
        [
            {"id": "mode", "label": "What do you want to find?", "type": "radio", "default": "of", "options": [
                {"value": "of", "label": "X% of Y"},
                {"value": "is", "label": "X is what % of Y"},
                {"value": "change", "label": "% change X → Y"}]},
            {"id": "x", "label": "Value X", "type": "number", "default": 15, "min": -1000000, "max": 1000000, "step": 1, "slider": True},
            {"id": "y", "label": "Value Y", "type": "number", "default": 200, "min": -1000000, "max": 1000000, "step": 1, "slider": True},
        ],
        _content("Percentage problems reduce to one ratio and a multiplication. Choose the mode that matches your question and the calculator applies the right formula.",
                 "X% of Y = (X ÷ 100) × Y   ·   % = (X ÷ Y) × 100   ·   Change = ((Y − X) ÷ X) × 100",
                 ["Pick the mode that matches your question.", "Enter X and Y — results update instantly."],
                 [{"q": "How do I calculate a discount?", "a": "Use ‘X% of Y’ with X as the discount percent and Y as the price."},
                  {"q": "How do I find percentage increase?", "a": "Use ‘% change X → Y’ with X as the old value and Y as the new value."}]),
        related=["hcf-lcm-calculator", "statistics-calculator"],
    ),
    _schema(
        "ohms-law-calculator",
        "Ohm's Law Calculator",
        "Solve Ohm's law for voltage, current, resistance and power by entering any two known quantities.",
        "ohms law calculator, voltage current resistance, electrical power, V=IR",
        [
            {"id": "mode", "label": "Known quantities", "type": "radio", "default": "vi", "options": [
                {"value": "vi", "label": "Voltage + Current"},
                {"value": "vr", "label": "Voltage + Resistance"},
                {"value": "ir", "label": "Current + Resistance"},
                {"value": "vp", "label": "Voltage + Power"}]},
            {"id": "a", "label": "First value", "type": "number", "default": 12, "min": 0, "max": 100000, "step": 0.1, "slider": True},
            {"id": "b", "label": "Second value", "type": "number", "default": 2, "min": 0, "max": 100000, "step": 0.1, "slider": True},
        ],
        _content("Ohm's law relates voltage, current and resistance; power has three equivalent forms. Providing any two values fixes the rest.",
                 "V = I × R · P = V × I = I²R = V²/R",
                 ["Choose which two quantities you know.", "Enter their values; the remaining quantities are solved instantly."],
                 [{"q": "Which unit is used for resistance?", "a": "Ohms (Ω). Current is in amperes and power in watts."}]),
        related=["voltage-divider-calculator", "resistor-color-code-calculator", "led-resistor-calculator"],
    ),
    _schema(
        "ip-subnet-calculator",
        "IP Subnet Calculator (CIDR)",
        "Find the network address, broadcast, subnet mask and usable host range for an IPv4 address and CIDR prefix.",
        "ip subnet calculator, cidr, subnet mask, network address, usable hosts",
        [
            {"id": "ip", "label": "IP address", "type": "text", "default": "192.168.1.10"},
            {"id": "prefix", "label": "CIDR prefix", "type": "number", "default": 24, "min": 0, "max": 32, "step": 1, "slider": True},
        ],
        _content("The prefix length splits the 32-bit IPv4 address into a network portion and a host portion. The network and broadcast addresses are reserved, so usable hosts are total addresses minus two.",
                 "Network = IP AND mask · Broadcast = network OR wildcard · Hosts = 2^(32−prefix) − 2",
                 ["Enter an IPv4 address such as 192.168.1.10.", "Set the CIDR prefix (24 = 255.255.255.0)."],
                 [{"q": "How many hosts does /24 give?", "a": "A /24 has 256 addresses and 254 usable hosts."},
                  {"q": "What about /31 and /32?", "a": "These are point-to-point or single-host cases with no reserved broadcast, so both addresses can be used."}]),
        related=["number-base-converter", "data-usage-calculator"],
    ),
    _schema(
        "concrete-calculator",
        "Concrete Calculator (Cement, Sand & Aggregate)",
        "Estimate cement bags, sand and aggregate for a concrete volume using a standard nominal mix.",
        "concrete calculator, cement bags, sand aggregate, concrete mix ratio",
        [
            {"id": "length", "label": "Length", "type": "number", "default": 5, "unit": "m", "min": 0.1, "max": 100, "step": 0.1, "slider": True},
            {"id": "width", "label": "Width", "type": "number", "default": 4, "unit": "m", "min": 0.1, "max": 100, "step": 0.1, "slider": True},
            {"id": "thickness", "label": "Thickness", "type": "number", "default": 150, "unit": "mm", "min": 25, "max": 1000, "step": 5, "slider": True},
            {"id": "mix", "label": "Nominal mix", "type": "select", "default": "1:2:4", "options": ["1:1.5:3", "1:2:4", "1:3:6", "1:4:8"]},
            {"id": "dry_factor", "label": "Dry volume factor", "type": "number", "default": 1.54, "min": 1.0, "max": 2.0, "step": 0.01},
        ],
        _content("Wet concrete volume is multiplied by a dry factor (about 1.54) to account for voids, then split among cement, sand and aggregate in the chosen ratio. One 50 kg cement bag is about 0.0347 m³.",
                 "Dry volume = wet volume × 1.54 · Cement = dry × (parts ÷ sum) ÷ 0.0347 bags",
                 ["Measure the slab or member dimensions.", "Pick a nominal mix such as M15 (1:2:4) or M10 (1:3:6)."],
                 [{"q": "Why is a dry factor used?", "a": "Dry ingredients occupy more volume than the wet concrete they make, so a factor around 1.54 is applied."},
                  {"q": "How much water is needed?", "a": "A typical water-cement ratio of 0.5 is assumed; adjust for workability."}]),
        related=["plaster-calculator", "brick-calculator", "steel-weight-calculator"],
    ),
    _schema(
        "brick-calculator",
        "Brick Calculator",
        "Calculate the number of bricks and mortar for a wall, including wastage and a standard mortar mix.",
        "brick calculator, bricks required, mortar, masonry wall",
        [
            {"id": "length", "label": "Wall length", "type": "number", "default": 10, "unit": "m", "min": 0.5, "max": 100, "step": 0.5, "slider": True},
            {"id": "height", "label": "Wall height", "type": "number", "default": 3, "unit": "m", "min": 0.5, "max": 50, "step": 0.1, "slider": True},
            {"id": "thickness", "label": "Wall thickness", "type": "number", "default": 230, "unit": "mm", "min": 75, "max": 500, "step": 5},
            {"id": "mortar", "label": "Mortar joint", "type": "number", "default": 10, "unit": "mm", "min": 6, "max": 20, "step": 1},
            {"id": "wastage", "label": "Wastage", "type": "number", "default": 5, "unit": "percent", "min": 0, "max": 15, "step": 1},
        ],
        _content("Bricks are counted using their nominal size (actual size plus the mortar joint). Standard modular bricks are 190×90×90 mm, giving 200×100×100 mm with a 10 mm joint.",
                 "Bricks = wall volume ÷ nominal brick volume · Mortar = wall volume − bricks × actual brick volume",
                 ["Enter the wall length, height and thickness.", "Set the mortar joint and a wastage allowance (5–10%)."],
                 [{"q": "How many bricks per m²?", "a": "Roughly 50 bricks per m² for a 90 mm nominal thickness."}]),
        related=["concrete-calculator", "plaster-calculator", "construction-cost-calculator"],
    ),
    _schema(
        "steel-weight-calculator",
        "Steel Weight Calculator (Rebar)",
        "Find the unit weight and total weight of TMT steel bars using the standard D²/162 formula.",
        "steel weight calculator, rebar weight, tmt bar, d2/162",
        [
            {"id": "diameter", "label": "Bar diameter", "type": "number", "default": 12, "unit": "mm", "min": 6, "max": 40, "step": 1, "slider": True},
            {"id": "length", "label": "Length per bar", "type": "number", "default": 12, "unit": "m", "min": 0.5, "max": 24, "step": 0.5, "slider": True},
            {"id": "bars", "label": "Number of bars", "type": "number", "default": 10, "min": 1, "max": 100000, "step": 1, "slider": True},
            {"id": "rate", "label": "Steel rate", "type": "number", "default": 70, "unit": "currency", "min": 10, "max": 200, "step": 1},
        ],
        _content("The unit weight of a round steel bar is diameter squared divided by 162, giving kilograms per metre. Multiply by length and the number of bars for the total.",
                 "Weight (kg/m) = D² ÷ 162 · Total = unit weight × length × number of bars",
                 ["Enter the bar diameter and length.", "Add the number of bars and, optionally, the rate per kilogram."],
                 [{"q": "Why 162?", "a": "162 is the constant derived from the density of steel (7850 kg/m³) for a circular section in millimetres."}]),
        related=["concrete-calculator", "beam-deflection-calculator", "stress-strain-calculator"],
    ),
    _schema(
        "construction-cost-calculator",
        "Construction Cost Calculator",
        "Estimate the cost of building a house or structure from built-up area and per-square-foot rate.",
        "construction cost calculator, cost per sqft, house building cost",
        [
            {"id": "area", "label": "Area per floor", "type": "number", "default": 1200, "unit": "sqft", "min": 100, "max": 100000, "step": 50, "slider": True},
            {"id": "rate", "label": "Construction rate", "type": "number", "default": 1800, "unit": "currency", "min": 500, "max": 10000, "step": 50, "slider": True},
            {"id": "floors", "label": "Number of floors", "type": "number", "default": 1, "min": 1, "max": 20, "step": 1, "slider": True},
            {"id": "extra", "label": "Extras / finishing", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 50, "step": 1},
        ],
        _content("Construction cost is the built-up area multiplied by a per-square-foot rate, with an allowance for extras such as finishing, electrical and plumbing.",
                 "Total = area × floors × rate × (1 + extras ÷ 100)",
                 ["Enter the area per floor and the number of floors.", "Set a realistic local rate and an extras percentage."],
                 [{"q": "What rate should I use?", "a": "Rates vary widely by city and finish; ₹1,500–₹2,500 per sq ft is a common range for mid-range construction."}]),
        related=["concrete-calculator", "brick-calculator", "steel-weight-calculator"],
    ),
    _schema(
        "tiles-calculator",
        "Tiles Calculator",
        "Work out how many tiles and boxes you need for a floor or wall, including wastage and cost.",
        "tiles calculator, floor tiles, tiles required, boxes of tiles",
        [
            {"id": "length", "label": "Room length", "type": "number", "default": 10, "unit": "m", "min": 0.5, "max": 100, "step": 0.1, "slider": True},
            {"id": "width", "label": "Room width", "type": "number", "default": 8, "unit": "m", "min": 0.5, "max": 100, "step": 0.1, "slider": True},
            {"id": "tile_length", "label": "Tile length", "type": "number", "default": 60, "unit": "cm", "min": 5, "max": 200, "step": 1},
            {"id": "tile_width", "label": "Tile width", "type": "number", "default": 60, "unit": "cm", "min": 5, "max": 200, "step": 1},
            {"id": "wastage", "label": "Wastage", "type": "number", "default": 8, "unit": "percent", "min": 0, "max": 25, "step": 1},
            {"id": "per_box", "label": "Tiles per box", "type": "number", "default": 4, "min": 1, "max": 30, "step": 1},
            {"id": "price", "label": "Price per tile", "type": "number", "default": 60, "unit": "currency", "min": 1, "max": 5000, "step": 5},
        ],
        _content("Divide the floor area by the area of one tile, then add a wastage allowance for cuts and breakage. Round up to whole boxes.",
                 "Tiles = (floor area ÷ tile area) × (1 + wastage ÷ 100)",
                 ["Enter the room and tile dimensions in a consistent system.", "Add 5–10% wastage and the number of tiles per box."],
                 [{"q": "How much wastage should I allow?", "a": "Allow 5% for straight layouts and 10% or more for diagonal or patterned layouts."}]),
        related=["paint-calculator", "construction-cost-calculator"],
    ),
    _schema(
        "paint-calculator",
        "Paint Calculator",
        "Estimate the litres of paint needed for a room, accounting for coats, coverage and openings.",
        "paint calculator, litres of paint, wall area, paint coverage",
        [
            {"id": "length", "label": "Room length", "type": "number", "default": 10, "unit": "m", "min": 0.5, "max": 100, "step": 0.1, "slider": True},
            {"id": "width", "label": "Room width", "type": "number", "default": 8, "unit": "m", "min": 0.5, "max": 100, "step": 0.1, "slider": True},
            {"id": "height", "label": "Wall height", "type": "number", "default": 3, "unit": "m", "min": 1, "max": 20, "step": 0.1, "slider": True},
            {"id": "coats", "label": "Number of coats", "type": "number", "default": 2, "min": 1, "max": 5, "step": 1},
            {"id": "coverage", "label": "Coverage", "type": "number", "default": 10, "unit": "m²/L", "min": 2, "max": 20, "step": 0.5},
            {"id": "openings", "label": "Doors & windows area", "type": "number", "default": 15, "unit": "m²", "min": 0, "max": 500, "step": 1},
            {"id": "ceiling", "label": "Include ceiling", "type": "checkbox", "default": False},
            {"id": "price", "label": "Paint price", "type": "number", "default": 250, "unit": "currency", "min": 50, "max": 5000, "step": 10},
        ],
        _content("Wall area is the room perimeter times height. Deduct doors and windows, multiply by the number of coats, then divide by the paint's coverage per litre.",
                 "Litres = (wall area + ceiling − openings) × coats ÷ coverage",
                 ["Measure the room and wall height.", "Check the coverage printed on the paint can and set the number of coats."],
                 [{"q": "What coverage should I use?", "a": "Most emulsions cover about 8–12 m² per litre per coat on a smooth surface."}]),
        related=["tiles-calculator", "plaster-calculator"],
    ),
    _schema(
        "solar-panel-calculator",
        "Solar Panel Calculator",
        "Size a rooftop solar system from your daily energy use, peak sun hours and panel rating.",
        "solar panel calculator, rooftop solar, system size, solar generation",
        [
            {"id": "units", "label": "Daily energy use", "type": "number", "default": 10, "unit": "kWh", "min": 0.5, "max": 500, "step": 0.5, "slider": True},
            {"id": "sun_hours", "label": "Peak sun hours", "type": "number", "default": 4.5, "unit": "h", "min": 2, "max": 8, "step": 0.1, "slider": True},
            {"id": "panel_watt", "label": "Panel rating", "type": "number", "default": 540, "unit": "W", "min": 100, "max": 800, "step": 10},
            {"id": "loss", "label": "System losses", "type": "number", "default": 20, "unit": "percent", "min": 0, "max": 40, "step": 1},
            {"id": "tariff", "label": "Electricity tariff", "type": "number", "default": 8, "unit": "currency", "min": 1, "max": 30, "step": 0.5},
        ],
        _content("The system size equals daily energy divided by peak sun hours, corrected for losses. Panels are then rounded up to whole modules.",
                 "System (kW) = daily kWh ÷ (sun hours × (1 − losses))",
                 ["Enter your average daily consumption from a recent bill.", "Use local peak sun hours (about 4–5 in most of India)."],
                 [{"q": "What are peak sun hours?", "a": "The equivalent number of hours at 1000 W/m² irradiance; typically 4–5.5 hours a day in India."},
                  {"q": "How much roof area is needed?", "a": "Roughly 10 m² per kW of panels, or about 2.6 m² per modern 540 W panel."}]),
        related=["inverter-battery-calculator", "electrical-load-calculator"],
    ),
    _schema(
        "inverter-battery-calculator",
        "Inverter & Battery Calculator",
        "Find the battery ampere-hour capacity and inverter rating needed for a backup load.",
        "inverter battery calculator, ups backup, battery ah, inverter sizing",
        [
            {"id": "load", "label": "Backup load", "type": "number", "default": 500, "unit": "W", "min": 50, "max": 100000, "step": 50, "slider": True},
            {"id": "hours", "label": "Backup time", "type": "number", "default": 4, "unit": "h", "min": 0.5, "max": 24, "step": 0.5, "slider": True},
            {"id": "voltage", "label": "Battery voltage", "type": "number", "default": 12, "unit": "V", "min": 12, "max": 240, "step": 12, "slider": True},
            {"id": "battery_ah", "label": "Battery rating", "type": "number", "default": 150, "unit": "Ah", "min": 20, "max": 500, "step": 10},
            {"id": "efficiency", "label": "Inverter efficiency", "type": "number", "default": 85, "unit": "percent", "min": 50, "max": 100, "step": 1},
            {"id": "dod", "label": "Depth of discharge", "type": "number", "default": 60, "unit": "percent", "min": 20, "max": 100, "step": 5},
            {"id": "power_factor", "label": "Power factor", "type": "number", "default": 0.8, "min": 0.5, "max": 1, "step": 0.05},
        ],
        _content("Required battery capacity is the load energy divided by voltage and by inverter efficiency and allowable depth of discharge. The inverter VA rating is the load divided by the power factor.",
                 "Ah = (load W × hours) ÷ (V × efficiency × DoD)",
                 ["List the appliances you want to run and their total wattage.", "Set the backup time and your battery voltage."],
                 [{"q": "Why depth of discharge matters?", "a": "Lead-acid batteries should not be fully drained; keeping to 50–60% DoD extends their life."}]),
        related=["solar-panel-calculator", "battery-life-calculator", "electrical-load-calculator"],
    ),
    _schema(
        "wire-size-calculator",
        "Wire Size Calculator (Voltage Drop)",
        "Choose a copper or aluminium conductor size from current, run length and allowable voltage drop.",
        "wire size calculator, cable sizing, voltage drop, conductor",
        [
            {"id": "current", "label": "Load current", "type": "number", "default": 20, "unit": "A", "min": 0.5, "max": 1000, "step": 0.5, "slider": True},
            {"id": "length", "label": "One-way run", "type": "number", "default": 30, "unit": "m", "min": 1, "max": 500, "step": 1, "slider": True},
            {"id": "voltage", "label": "System voltage", "type": "number", "default": 230, "unit": "V", "min": 12, "max": 1100, "step": 10},
            {"id": "drop", "label": "Allowed voltage drop", "type": "number", "default": 3, "unit": "percent", "min": 0.5, "max": 10, "step": 0.5},
            {"id": "material", "label": "Conductor material", "type": "radio", "default": "copper", "options": ["copper", "aluminium"]},
        ],
        _content("For a single-phase two-wire run, the conductor area must be large enough that the round-trip resistive drop stays within the allowed percentage. The next standard size is recommended.",
                 "A = (2 × ρ × L × I) ÷ V_drop · V_drop = voltage × drop% ÷ 100",
                 ["Enter the load current and the one-way cable length.", "Set the system voltage and a sensible drop limit (3% is common)."],
                 [{"q": "Copper or aluminium?", "a": "Aluminium is cheaper and lighter but needs a larger cross-section for the same current and drop."}]),
        related=["electrical-load-calculator", "kw-kva-calculator"],
    ),
    _schema(
        "kw-kva-calculator",
        "kW to kVA Calculator",
        "Convert between real power (kW) and apparent power (kVA) using the power factor.",
        "kw to kva, kva to kw, power factor, kvar",
        [
            {"id": "mode", "label": "Conversion", "type": "radio", "default": "kw_to_kva", "options": [
                {"value": "kw_to_kva", "label": "kW → kVA"},
                {"value": "kva_to_kw", "label": "kVA → kW"}]},
            {"id": "value", "label": "Value", "type": "number", "default": 10, "min": 0, "max": 100000, "step": 0.1, "slider": True},
            {"id": "power_factor", "label": "Power factor", "type": "number", "default": 0.8, "min": 0.1, "max": 1, "step": 0.01, "slider": True},
        ],
        _content("Real power does useful work; apparent power is what the supply must deliver. They are related by the power factor, and reactive power is the third side of the power triangle.",
                 "kVA = kW ÷ pf · kW = kVA × pf · kVAR = √(kVA² − kW²)",
                 ["Choose the direction of conversion.", "Enter the value and the circuit power factor."],
                 [{"q": "What is a good power factor?", "a": "1.0 is ideal; many utilities penalise below 0.9 and most equipment runs at 0.8–0.95."}]),
        related=["electrical-load-calculator", "wire-size-calculator"],
    ),
    _schema(
        "resistor-color-code-calculator",
        "Resistor Color Code Calculator",
        "Decode a 4-band resistor's colour bands into resistance and tolerance.",
        "resistor color code, 4 band resistor, resistance value, tolerance",
        [
            {"id": "band1", "label": "Band 1", "type": "select", "default": "brown", "options": _RCOLORS},
            {"id": "band2", "label": "Band 2", "type": "select", "default": "black", "options": _RCOLORS},
            {"id": "band3", "label": "Multiplier", "type": "select", "default": "red", "options": _RCOLORS + ["gold", "silver"]},
            {"id": "tolerance", "label": "Tolerance", "type": "select", "default": "gold", "options": ["brown", "red", "green", "blue", "violet", "grey", "gold", "silver"]},
        ],
        _content("The first two bands give the significant digits and the third is a power-of-ten multiplier. The fourth band is the tolerance.",
                 "R = (10×d1 + d2) × 10^multiplier",
                 ["Pick the band colours from left to right.", "The tolerance band is usually gold (±5%) or brown (±1%)."],
                 [{"q": "What does gold mean?", "a": "As a multiplier gold means ×0.1; as tolerance it means ±5%."}]),
        related=["ohms-law-calculator", "led-resistor-calculator", "series-parallel-resistor-calculator"],
    ),
    _schema(
        "voltage-divider-calculator",
        "Voltage Divider Calculator",
        "Find the output voltage, current and power of a two-resistor voltage divider.",
        "voltage divider calculator, resistor divider, vout, potential divider",
        [
            {"id": "vin", "label": "Input voltage", "type": "number", "default": 12, "unit": "V", "min": 0.1, "max": 1000, "step": 0.1, "slider": True},
            {"id": "r1", "label": "R1 (top)", "type": "number", "default": 1000, "unit": "Ω", "min": 1, "max": 10000000, "step": 10, "slider": True},
            {"id": "r2", "label": "R2 (bottom)", "type": "number", "default": 2200, "unit": "Ω", "min": 1, "max": 10000000, "step": 10, "slider": True},
        ],
        _content("The two resistors form a ratio that scales the input voltage. Current flows through both in series, so power is dissipated in each.",
                 "V_out = V_in × R2 ÷ (R1 + R2)",
                 ["Enter the input voltage and both resistor values.", "The output is taken across R2."],
                 [{"q": "Can I use a divider to power a load?", "a": "Only for very small loads; the output sags when current is drawn. Use a regulator for real loads."}]),
        related=["ohms-law-calculator", "series-parallel-resistor-calculator"],
    ),
    _schema(
        "torque-power-calculator",
        "Torque & Power Calculator",
        "Relate shaft power, torque and rotational speed for motors and engines.",
        "torque power calculator, motor torque, rpm, shaft power",
        [
            {"id": "mode", "label": "Solve for", "type": "radio", "default": "power_to_torque", "options": [
                {"value": "power_to_torque", "label": "Power + Speed → Torque"},
                {"value": "torque_to_power", "label": "Torque + Speed → Power"}]},
            {"id": "power", "label": "Power", "type": "number", "default": 7.5, "unit": "kW", "min": 0, "max": 10000, "step": 0.1, "slider": True},
            {"id": "torque", "label": "Torque", "type": "number", "default": 50, "unit": "N·m", "min": 0, "max": 100000, "step": 1, "slider": True},
            {"id": "speed", "label": "Speed", "type": "number", "default": 1440, "unit": "rpm", "min": 1, "max": 100000, "step": 10, "slider": True},
        ],
        _content("Shaft power equals torque times angular velocity. Speed in rpm is converted to radians per second before applying the formula.",
                 "P (kW) = 2π × N (rpm) × T (N·m) ÷ 60,000",
                 ["Choose whether you know power or torque.", "Enter the speed in rpm."],
                 [{"q": "Why is torque high at low speed?", "a": "For a given power, torque is inversely proportional to speed — gearing trades speed for torque."}]),
        related=["gear-ratio-calculator", "engine-cc-calculator"],
    ),
    _schema(
        "number-base-converter",
        "Number Base Converter",
        "Convert numbers between binary, octal, decimal and hexadecimal.",
        "number base converter, binary to decimal, hex converter, octal",
        [
            {"id": "value", "label": "Number", "type": "text", "default": "255"},
            {"id": "from_base", "label": "From base", "type": "select", "default": 10, "options": [
                {"value": 2, "label": "Binary (2)"}, {"value": 8, "label": "Octal (8)"},
                {"value": 10, "label": "Decimal (10)"}, {"value": 16, "label": "Hexadecimal (16)"}]},
            {"id": "to_base", "label": "To base", "type": "select", "default": 2, "options": [
                {"value": 2, "label": "Binary (2)"}, {"value": 8, "label": "Octal (8)"},
                {"value": 10, "label": "Decimal (10)"}, {"value": 16, "label": "Hexadecimal (16)"}]},
        ],
        _content("A number in any base is first converted to decimal by positional weights, then re-expressed in the target base. Only digits valid for the source base are accepted.",
                 "Value = Σ digitᵢ × base^i",
                 ["Enter the number using digits valid in the source base.", "Pick the source and target bases; all four are shown."],
                 [{"q": "Can I use letters?", "a": "Yes — A–F represent 10–15 in hexadecimal."}]),
        related=["ip-subnet-calculator", "significant-figures-calculator"],
    ),
    _schema(
        "dilution-calculator",
        "Dilution Calculator",
        "Use C1V1 = C2V2 to find the final volume or concentration when diluting a solution.",
        "dilution calculator, c1v1 c2v2, solution concentration, serial dilution",
        [
            {"id": "mode", "label": "Solve for", "type": "radio", "default": "final_volume", "options": [
                {"value": "final_volume", "label": "Final volume"},
                {"value": "final_concentration", "label": "Final concentration"}]},
            {"id": "c1", "label": "Stock concentration (C1)", "type": "number", "default": 100, "min": 0, "max": 1000000, "step": 1, "slider": True},
            {"id": "v1", "label": "Stock volume (V1)", "type": "number", "default": 10, "min": 0, "max": 1000000, "step": 0.1, "slider": True},
            {"id": "c2", "label": "Target concentration (C2)", "type": "number", "default": 10, "min": 0.0001, "max": 1000000, "step": 0.1, "slider": True},
            {"id": "v2", "label": "Final volume (V2)", "type": "number", "default": 100, "min": 0, "max": 1000000, "step": 0.1},
        ],
        _content("Diluting a solution conserves the amount of solute, so the product of concentration and volume is constant. Adding solvent changes volume and concentration but not the solute mass.",
                 "C1 × V1 = C2 × V2",
                 ["Enter the stock concentration and volume.", "Set the target concentration (or final volume) and read the diluent to add."],
                 [{"q": "How much water do I add?", "a": "Add solvent until the final volume is reached, i.e. V2 − V1."}]),
        related=["molar-mass-calculator", "ph-calculator", "ideal-gas-law-calculator"],
    ),
    _schema(
        "area-volume-calculator",
        "Area & Volume Calculator",
        "Compute the surface area and volume of common shapes — rectangle, circle, triangle, box, cylinder, sphere and cone.",
        "area calculator, volume calculator, surface area, cylinder sphere cone",
        [
            {"id": "shape", "label": "Shape", "type": "select", "default": "box", "options": [
                {"value": "rectangle", "label": "Rectangle"}, {"value": "circle", "label": "Circle"},
                {"value": "triangle", "label": "Triangle"}, {"value": "box", "label": "Rectangular box"},
                {"value": "cylinder", "label": "Cylinder"}, {"value": "sphere", "label": "Sphere"},
                {"value": "cone", "label": "Cone"}]},
            {"id": "a", "label": "Dimension a (or radius)", "type": "number", "default": 2, "min": 0.01, "max": 10000, "step": 0.1, "slider": True},
            {"id": "b", "label": "Dimension b (or height)", "type": "number", "default": 3, "min": 0.01, "max": 10000, "step": 0.1, "slider": True},
            {"id": "c", "label": "Dimension c", "type": "number", "default": 4, "min": 0.01, "max": 10000, "step": 0.1},
        ],
        _content("Each shape has a fixed formula for surface area and volume. Only the dimensions relevant to the chosen shape are used.",
                 "Rectangle A = ab · Circle A = πr² · Box V = abc · Cylinder V = πr²h · Sphere V = 4/3πr³",
                 ["Choose a shape.", "Enter its dimensions; unused fields are ignored."],
                 [{"q": "Which dimension is the radius?", "a": "For round shapes, ‘a’ is the radius and ‘b’ is the height or second axis."}]),
        related=["quadratic-equation-calculator", "interpolation-calculator"],
    ),
    _schema(
        "quadratic-equation-calculator",
        "Quadratic Equation Calculator",
        "Solve ax² + bx + c = 0 and see the discriminant, roots and vertex.",
        "quadratic equation solver, roots, discriminant, parabola",
        [
            {"id": "a", "label": "Coefficient a", "type": "number", "default": 1, "min": -1000, "max": 1000, "step": 0.1, "slider": True},
            {"id": "b", "label": "Coefficient b", "type": "number", "default": -3, "min": -1000, "max": 1000, "step": 0.1, "slider": True},
            {"id": "c", "label": "Constant c", "type": "number", "default": 2, "min": -1000, "max": 1000, "step": 0.1, "slider": True},
        ],
        _content("The discriminant b² − 4ac determines whether the roots are real and distinct, repeated, or complex.",
                 "x = (−b ± √(b² − 4ac)) ÷ 2a",
                 ["Enter the three coefficients.", "The roots, discriminant and axis of symmetry are shown."],
                 [{"q": "What if a = 0?", "a": "Then the equation is linear and there is a single root, −c/b."}]),
        related=["area-volume-calculator", "interpolation-calculator"],
    ),
    _schema(
        "plaster-calculator",
        "Plaster Calculator",
        "Estimate cement, sand and water for internal or external wall plaster.",
        "plaster calculator, cement sand plaster, mortar mix, wall plastering",
        [
            {"id": "length", "label": "Wall length", "type": "number", "default": 10, "unit": "m", "min": 0.5, "max": 200, "step": 0.5, "slider": True},
            {"id": "height", "label": "Wall height", "type": "number", "default": 3, "unit": "m", "min": 0.5, "max": 50, "step": 0.1, "slider": True},
            {"id": "thickness", "label": "Plaster thickness", "type": "number", "default": 12, "unit": "mm", "min": 6, "max": 40, "step": 1, "slider": True},
            {"id": "mix", "label": "Mortar mix", "type": "select", "default": "1:6", "options": ["1:3", "1:4", "1:5", "1:6"]},
            {"id": "dry_factor", "label": "Dry volume factor", "type": "number", "default": 1.33, "min": 1.0, "max": 2.0, "step": 0.01},
        ],
        _content("The plaster volume is the wall area times thickness; a dry factor (about 1.33) accounts for voids, then the mortar ratio splits cement and sand.",
                 "Dry volume = area × thickness × 1.33 · Cement = dry × (1 ÷ sum) ÷ 0.0347 bags",
                 ["Enter the wall area and required plaster thickness.", "Pick a mix — 1:6 for internal, 1:4 for external work."],
                 [{"q": "What thickness is normal?", "a": "12 mm is standard for walls; 20 mm may be used for external or uneven surfaces."}]),
        related=["brick-calculator", "concrete-calculator", "paint-calculator"],
    ),
    _schema(
        "excavation-calculator",
        "Excavation Calculator",
        "Calculate excavation volume, bulked soil volume and the number of truck loads.",
        "excavation calculator, earthwork volume, soil bulking, truck loads",
        [
            {"id": "length", "label": "Length", "type": "number", "default": 10, "unit": "m", "min": 0.1, "max": 1000, "step": 0.5, "slider": True},
            {"id": "width", "label": "Width", "type": "number", "default": 5, "unit": "m", "min": 0.1, "max": 1000, "step": 0.5, "slider": True},
            {"id": "depth", "label": "Depth", "type": "number", "default": 1.5, "unit": "m", "min": 0.1, "max": 50, "step": 0.1, "slider": True},
            {"id": "bulking", "label": "Soil bulking", "type": "number", "default": 25, "unit": "percent", "min": 0, "max": 60, "step": 1},
            {"id": "truck", "label": "Truck capacity", "type": "number", "default": 5, "unit": "m³", "min": 1, "max": 50, "step": 0.5},
        ],
        _content("Excavated soil expands when loosened. The bulking factor increases the in-situ volume to give the volume that must actually be hauled away.",
                 "Volume = L × W × D · Bulked = volume × (1 + bulking ÷ 100)",
                 ["Enter the pit dimensions.", "Set the bulking percentage and your truck capacity."],
                 [{"q": "What is a typical bulking factor?", "a": "Most soils bulk 20–30% when excavated."}]),
        related=["concrete-calculator", "construction-cost-calculator"],
    ),
    _schema(
        "water-tank-calculator",
        "Water Tank Calculator",
        "Find the capacity of a rectangular water tank and how long it lasts a household.",
        "water tank calculator, tank capacity, litres, household water demand",
        [
            {"id": "length", "label": "Tank length", "type": "number", "default": 2, "unit": "m", "min": 0.2, "max": 50, "step": 0.1, "slider": True},
            {"id": "width", "label": "Tank width", "type": "number", "default": 2, "unit": "m", "min": 0.2, "max": 50, "step": 0.1, "slider": True},
            {"id": "height", "label": "Tank height", "type": "number", "default": 1.5, "unit": "m", "min": 0.2, "max": 20, "step": 0.1, "slider": True},
            {"id": "persons", "label": "People in household", "type": "number", "default": 4, "min": 1, "max": 100, "step": 1},
            {"id": "per_capita", "label": "Water per person per day", "type": "number", "default": 135, "unit": "L", "min": 20, "max": 500, "step": 5},
        ],
        _content("Tank volume is length × width × height in cubic metres; one cubic metre holds 1000 litres. Dividing by daily household demand gives the days of supply.",
                 "Litres = L × W × H × 1000",
                 ["Measure the tank's internal dimensions.", "Set the household size and per-capita daily use."],
                 [{"q": "How much water does a person use daily?", "a": "Indian standards suggest around 135 litres per person per day for domestic use."}]),
        related=["excavation-calculator", "concrete-calculator"],
    ),
    _schema(
        "electrical-load-calculator",
        "Electrical Load Calculator",
        "Calculate design current and the recommended circuit breaker for a single- or three-phase load.",
        "electrical load calculator, design current, circuit breaker, demand factor",
        [
            {"id": "load", "label": "Connected load", "type": "number", "default": 5000, "unit": "W", "min": 100, "max": 1000000, "step": 100, "slider": True},
            {"id": "voltage", "label": "Supply voltage", "type": "number", "default": 230, "unit": "V", "min": 110, "max": 1100, "step": 10},
            {"id": "power_factor", "label": "Power factor", "type": "number", "default": 0.8, "min": 0.1, "max": 1, "step": 0.05},
            {"id": "phase", "label": "Phase", "type": "radio", "default": "single", "options": [
                {"value": "single", "label": "Single phase"}, {"value": "three", "label": "Three phase"}]},
            {"id": "demand", "label": "Demand factor", "type": "number", "default": 80, "unit": "percent", "min": 10, "max": 100, "step": 5, "slider": True},
            {"id": "future", "label": "Future expansion", "type": "number", "default": 20, "unit": "percent", "min": 0, "max": 100, "step": 5},
        ],
        _content("Current is the design load divided by voltage and power factor, with √3 for three-phase supplies. The breaker is chosen for 1.25× the current.",
                 "Single: I = P ÷ (V × pf) · Three: I = P ÷ (√3 × V × pf)",
                 ["Enter the total connected load and supply voltage.", "Apply a demand factor and an allowance for future load."],
                 [{"q": "Why a demand factor?", "a": "Not all appliances run at once, so the maximum demand is usually below the connected load."}]),
        related=["wire-size-calculator", "kw-kva-calculator", "inverter-battery-calculator"],
    ),
    _schema(
        "series-parallel-resistor-calculator",
        "Series & Parallel Resistor Calculator",
        "Find the equivalent resistance of resistors wired in series or in parallel.",
        "series resistor calculator, parallel resistor calculator, equivalent resistance",
        [
            {"id": "mode", "label": "Connection", "type": "radio", "default": "series", "options": [
                {"value": "series", "label": "Series"}, {"value": "parallel", "label": "Parallel"}]},
            {"id": "values", "label": "Resistance values (Ω, comma separated)", "type": "text", "default": "10, 20, 30"},
        ],
        _content("In series, resistances add. In parallel, the reciprocals add, so the equivalent is always smaller than the smallest resistor.",
                 "Series: R = R1 + R2 + … · Parallel: 1/R = 1/R1 + 1/R2 + …",
                 ["Choose series or parallel.", "Enter values separated by commas."],
                 [{"q": "Two equal resistors in parallel?", "a": "The equivalent is half the value of one resistor."}]),
        related=["ohms-law-calculator", "voltage-divider-calculator", "resistor-color-code-calculator"],
    ),
    _schema(
        "led-resistor-calculator",
        "LED Resistor Calculator",
        "Find the series resistor and power rating needed to drive an LED from a supply.",
        "led resistor calculator, current limiting resistor, led forward voltage",
        [
            {"id": "supply", "label": "Supply voltage", "type": "number", "default": 12, "unit": "V", "min": 1, "max": 48, "step": 0.5, "slider": True},
            {"id": "forward_voltage", "label": "LED forward voltage", "type": "number", "default": 2, "unit": "V", "min": 0.5, "max": 5, "step": 0.1, "slider": True},
            {"id": "current", "label": "LED current", "type": "number", "default": 20, "unit": "mA", "min": 1, "max": 1000, "step": 1, "slider": True},
        ],
        _content("The resistor drops the difference between the supply and the LED forward voltage at the chosen current. Choose a power rating at least twice the calculated dissipation.",
                 "R = (V_supply − V_forward) ÷ I · P = (V_supply − V_forward) × I",
                 ["Enter the supply voltage and the LED's forward voltage.", "Set the desired current (20 mA is typical for indicator LEDs)."],
                 [{"q": "Why double the power rating?", "a": "A safety margin keeps the resistor cool and reliable."}]),
        related=["ohms-law-calculator", "resistor-color-code-calculator", "voltage-divider-calculator"],
    ),
    _schema(
        "555-timer-calculator",
        "555 Timer Calculator",
        "Calculate astable frequency, duty cycle and monostable pulse width for a 555 timer.",
        "555 timer calculator, astable, monostable, duty cycle, frequency",
        [
            {"id": "mode", "label": "Mode", "type": "radio", "default": "astable", "options": [
                {"value": "astable", "label": "Astable"}, {"value": "monostable", "label": "Monostable"}]},
            {"id": "r1", "label": "R1", "type": "number", "default": 10, "unit": "kΩ", "min": 0.1, "max": 10000, "step": 0.1, "slider": True},
            {"id": "r2", "label": "R2", "type": "number", "default": 47, "unit": "kΩ", "min": 0.1, "max": 10000, "step": 0.1, "slider": True},
            {"id": "c", "label": "Capacitor C", "type": "number", "default": 10, "unit": "µF", "min": 0.0001, "max": 10000, "step": 0.1, "slider": True},
        ],
        _content("In astable mode the capacitor charges through R1+R2 and discharges through R2, producing a continuous square wave. In monostable mode a single pulse of width 1.1RC is produced.",
                 "Astable f = 1.44 ÷ ((R1 + 2R2) × C) · Monostable t = 1.1 × R × C",
                 ["Choose astable or monostable mode.", "Enter resistor values in kΩ and capacitance in µF."],
                 [{"q": "Can duty cycle reach 50%?", "a": "Not with the basic circuit; R1 must be non-zero. A diode across R1 improves the duty cycle."}]),
        related=["rc-time-constant-calculator", "ohms-law-calculator"],
    ),
    _schema(
        "rc-time-constant-calculator",
        "RC Time Constant Calculator",
        "Compute the time constant and charging times of a resistor-capacitor circuit.",
        "rc time constant, tau, rc charging, cutoff frequency",
        [
            {"id": "r", "label": "Resistance R", "type": "number", "default": 10, "unit": "kΩ", "min": 0.001, "max": 100000, "step": 0.1, "slider": True},
            {"id": "c", "label": "Capacitance C", "type": "number", "default": 100, "unit": "µF", "min": 0.0001, "max": 100000, "step": 0.1, "slider": True},
        ],
        _content("The time constant τ = RC is the time to reach 63.2% of the final voltage. It takes about 5τ to charge or discharge practically fully.",
                 "τ = R × C · f_c = 1 ÷ (2πRC)",
                 ["Enter resistance and capacitance.", "Read τ, the 5τ settling time and the cut-off frequency."],
                 [{"q": "What is 5τ used for?", "a": "It is the standard estimate for a capacitor to reach within 1% of its final charge."}]),
        related=["555-timer-calculator", "ohms-law-calculator"],
    ),
    _schema(
        "battery-life-calculator",
        "Battery Life Calculator",
        "Estimate how long a battery will power a device at a given current draw.",
        "battery life calculator, mah, runtime, power bank",
        [
            {"id": "capacity", "label": "Battery capacity", "type": "number", "default": 3000, "unit": "mAh", "min": 10, "max": 1000000, "step": 100, "slider": True},
            {"id": "load", "label": "Device current", "type": "number", "default": 300, "unit": "mA", "min": 0.1, "max": 100000, "step": 10, "slider": True},
            {"id": "efficiency", "label": "Usable efficiency", "type": "number", "default": 85, "unit": "percent", "min": 10, "max": 100, "step": 1},
        ],
        _content("Runtime is the usable battery capacity divided by the current drawn. Real batteries deliver less than their rated capacity at high currents.",
                 "Hours = (capacity mAh × efficiency) ÷ load mA",
                 ["Enter the battery capacity in mAh.", "Enter the average current your device draws."],
                 [{"q": "Why include efficiency?", "a": "Conversion losses and high discharge rates reduce the energy you can actually use."}]),
        related=["inverter-battery-calculator", "solar-panel-calculator"],
    ),
    _schema(
        "gear-ratio-calculator",
        "Gear Ratio Calculator",
        "Compute gear ratio, output speed and torque multiplication from tooth counts.",
        "gear ratio calculator, output rpm, gear teeth, torque multiplication",
        [
            {"id": "driver", "label": "Driver gear teeth", "type": "number", "default": 12, "min": 1, "max": 500, "step": 1, "slider": True},
            {"id": "driven", "label": "Driven gear teeth", "type": "number", "default": 36, "min": 1, "max": 500, "step": 1, "slider": True},
            {"id": "rpm", "label": "Input speed", "type": "number", "default": 1500, "unit": "rpm", "min": 1, "max": 100000, "step": 10, "slider": True},
        ],
        _content("Gear ratio is the driven tooth count divided by the driver tooth count. Speed falls and torque rises by the same ratio, ignoring losses.",
                 "Ratio = driven ÷ driver · Output rpm = input rpm × driver ÷ driven",
                 ["Enter the tooth counts of the two gears.", "Set the input speed to find the output speed."],
                 [{"q": "What does a 3:1 ratio mean?", "a": "The output turns once for every three input turns, with triple the torque."}]),
        related=["torque-power-calculator", "engine-cc-calculator"],
    ),
    _schema(
        "engine-cc-calculator",
        "Engine CC Calculator",
        "Calculate engine displacement in cc from bore, stroke and cylinder count.",
        "engine cc calculator, displacement, bore stroke, cubic capacity",
        [
            {"id": "bore", "label": "Bore", "type": "number", "default": 90, "unit": "mm", "min": 20, "max": 500, "step": 1, "slider": True},
            {"id": "stroke", "label": "Stroke", "type": "number", "default": 90, "unit": "mm", "min": 20, "max": 500, "step": 1, "slider": True},
            {"id": "cylinders", "label": "Cylinders", "type": "number", "default": 4, "min": 1, "max": 16, "step": 1, "slider": True},
        ],
        _content("Displacement is the swept volume of all cylinders: the area of the bore times stroke, times the number of cylinders.",
                 "cc = (π ÷ 4) × bore² × stroke × cylinders ÷ 1000",
                 ["Enter the bore and stroke in millimetres.", "Set the number of cylinders."],
                 [{"q": "What is a good bore-to-stroke ratio?", "a": "Over-square (bore > stroke) favours high rpm; under-square favours torque."}]),
        related=["torque-power-calculator", "gear-ratio-calculator"],
    ),
    _schema(
        "stress-strain-calculator",
        "Stress & Strain Calculator",
        "Find stress, strain and Young's modulus from force, area and elongation.",
        "stress strain calculator, youngs modulus, tensile stress, elongation",
        [
            {"id": "force", "label": "Applied force", "type": "number", "default": 10000, "unit": "N", "min": 0, "max": 100000000, "step": 100, "slider": True},
            {"id": "area", "label": "Cross-section area", "type": "number", "default": 100, "unit": "mm²", "min": 0.01, "max": 1000000, "step": 1, "slider": True},
            {"id": "original", "label": "Original length", "type": "number", "default": 1000, "unit": "mm", "min": 0.1, "max": 100000, "step": 1},
            {"id": "change", "label": "Change in length", "type": "number", "default": 0.5, "unit": "mm", "min": 0, "max": 10000, "step": 0.01},
        ],
        _content("Stress is force per unit area. Strain is the fractional change in length. For linear-elastic materials their ratio is Young's modulus.",
                 "σ = F ÷ A · ε = ΔL ÷ L · E = σ ÷ ε",
                 ["Enter the force and cross-sectional area.", "Add the original length and the measured elongation."],
                 [{"q": "What is 1 MPa?", "a": "One newton per square millimetre, or 10⁶ pascals."}]),
        related=["beam-deflection-calculator", "steel-weight-calculator", "thermal-expansion-calculator"],
    ),
    _schema(
        "beam-deflection-calculator",
        "Beam Deflection Calculator",
        "Calculate maximum deflection for simply supported and cantilever beams under point or distributed loads.",
        "beam deflection calculator, simply supported, cantilever, EI, deflection",
        [
            {"id": "mode", "label": "Beam & load", "type": "radio", "default": "simply_point", "options": [
                {"value": "simply_point", "label": "Simply supported, point load"},
                {"value": "simply_udl", "label": "Simply supported, UDL"},
                {"value": "cantilever_point", "label": "Cantilever, point load"},
                {"value": "cantilever_udl", "label": "Cantilever, UDL"}]},
            {"id": "load", "label": "Load", "type": "number", "default": 1000, "unit": "N", "min": 0, "max": 1000000, "step": 100, "slider": True},
            {"id": "length", "label": "Span", "type": "number", "default": 3, "unit": "m", "min": 0.1, "max": 50, "step": 0.1, "slider": True},
            {"id": "e", "label": "Young's modulus", "type": "number", "default": 200, "unit": "GPa", "min": 1, "max": 500, "step": 1},
            {"id": "i", "label": "Moment of inertia", "type": "number", "default": 2000, "unit": "cm⁴", "min": 1, "max": 10000000, "step": 10},
        ],
        _content("Deflection depends on the load, the span cubed and the flexural rigidity EI. Simply supported beams deflect less than cantilevers for the same load.",
                 "Point (simple): δ = FL³ ÷ 48EI · Cantilever point: δ = FL³ ÷ 3EI",
                 ["Choose the support and load type.", "Enter the load, span, E and moment of inertia."],
                 [{"q": "What deflection limit is acceptable?", "a": "A common serviceability limit is span/250 for floors."}]),
        related=["stress-strain-calculator", "steel-weight-calculator"],
    ),
    _schema(
        "thermal-expansion-calculator",
        "Thermal Expansion Calculator",
        "Calculate how much a material expands or contracts with a change in temperature.",
        "thermal expansion calculator, linear expansion, coefficient, delta length",
        [
            {"id": "material", "label": "Material", "type": "select", "default": "steel", "options": [
                {"value": "steel", "label": "Steel"}, {"value": "aluminium", "label": "Aluminium"},
                {"value": "copper", "label": "Copper"}, {"value": "concrete", "label": "Concrete"},
                {"value": "glass", "label": "Glass"}, {"value": "brass", "label": "Brass"},
                {"value": "cast iron", "label": "Cast iron"}]},
            {"id": "length", "label": "Original length", "type": "number", "default": 10, "unit": "m", "min": 0.01, "max": 10000, "step": 0.1, "slider": True},
            {"id": "delta_t", "label": "Temperature change", "type": "number", "default": 40, "unit": "°C", "min": -200, "max": 1000, "step": 1, "slider": True},
        ],
        _content("Most materials expand linearly with temperature. The change in length is the coefficient of thermal expansion times the original length and the temperature change.",
                 "ΔL = α × L × ΔT",
                 ["Choose the material to load its expansion coefficient.", "Enter the length and temperature change."],
                 [{"q": "Why leave expansion gaps?", "a": "Bridges, rails and pipes need room for thermal movement to avoid buckling or cracking."}]),
        related=["stress-strain-calculator", "beam-deflection-calculator"],
    ),
    _schema(
        "download-time-calculator",
        "Download Time Calculator",
        "Estimate how long a file will take to download at a given internet speed.",
        "download time calculator, internet speed, file size, mbps",
        [
            {"id": "size", "label": "File size", "type": "number", "default": 5, "min": 0.001, "max": 1000000, "step": 0.1, "slider": True},
            {"id": "size_unit", "label": "Size unit", "type": "radio", "default": "GB", "options": ["MB", "GB", "TB"]},
            {"id": "speed", "label": "Download speed", "type": "number", "default": 100, "min": 0.01, "max": 100000, "step": 1, "slider": True},
            {"id": "speed_unit", "label": "Speed unit", "type": "radio", "default": "Mbps", "options": [
                {"value": "Mbps", "label": "Mbps (megabits/s)"}, {"value": "MBps", "label": "MB/s (megabytes/s)"}]},
            {"id": "overhead", "label": "Protocol overhead", "type": "number", "default": 5, "unit": "percent", "min": 0, "max": 50, "step": 1},
        ],
        _content("Download time is file size in bits divided by the link speed in bits per second, with a small allowance for protocol overhead.",
                 "Time = (size × 8 bits) ÷ speed",
                 ["Enter the file size and pick its unit.", "Enter your connection speed and pick Mbps or MB/s."],
                 [{"q": "Mbps or MB/s?", "a": "1 byte = 8 bits, so a 100 Mbps line downloads at about 12.5 MB/s."}]),
        related=["data-usage-calculator", "number-base-converter"],
    ),
    _schema(
        "data-usage-calculator",
        "Data Usage Calculator",
        "Estimate streaming data consumption from video quality, hours per day and number of days.",
        "data usage calculator, streaming data, gb per hour, mobile data",
        [
            {"id": "quality", "label": "Streaming quality", "type": "select", "default": "1080p", "options": [
                {"value": "audio", "label": "Audio only"}, {"value": "144p", "label": "144p"},
                {"value": "240p", "label": "240p"}, {"value": "360p", "label": "360p"},
                {"value": "480p", "label": "480p"}, {"value": "720p", "label": "720p (HD)"},
                {"value": "1080p", "label": "1080p (Full HD)"}, {"value": "1440p", "label": "1440p (QHD)"},
                {"value": "4k", "label": "4K Ultra HD"}]},
            {"id": "hours", "label": "Hours per day", "type": "number", "default": 2, "min": 0.1, "max": 24, "step": 0.5, "slider": True},
            {"id": "days", "label": "Number of days", "type": "number", "default": 30, "min": 1, "max": 365, "step": 1, "slider": True},
        ],
        _content("Streaming bitrate depends mainly on resolution. Multiplying the per-hour rate by hours per day and the number of days gives total data used.",
                 "Data = bitrate (GB/h) × hours/day × days",
                 ["Pick the streaming quality.", "Set hours per day and the period to check."],
                 [{"q": "How much data does HD use?", "a": "About 1.5 GB per hour at 720p and 3 GB per hour at 1080p."}]),
        related=["download-time-calculator", "raid-calculator"],
    ),
    _schema(
        "raid-calculator",
        "RAID Calculator",
        "Compare usable capacity, overhead and fault tolerance across common RAID levels.",
        "raid calculator, raid 0 1 5 6 10, usable capacity, fault tolerance",
        [
            {"id": "drives", "label": "Number of drives", "type": "number", "default": 4, "min": 2, "max": 64, "step": 1, "slider": True},
            {"id": "capacity", "label": "Capacity per drive", "type": "number", "default": 4, "unit": "TB", "min": 0.1, "max": 100, "step": 0.5, "slider": True},
            {"id": "level", "label": "RAID level", "type": "select", "default": "5", "options": ["0", "1", "5", "6", "10"]},
        ],
        _content("RAID combines drives for performance or redundancy. Parity and mirroring consume raw capacity but let the array survive drive failures.",
                 "RAID 0: n × C · RAID 1: C · RAID 5: (n−1)C · RAID 6: (n−2)C · RAID 10: (n÷2)C",
                 ["Enter the number of drives and their individual capacity.", "Choose a RAID level to see usable capacity and redundancy."],
                 [{"q": "Which RAID should I use?", "a": "RAID 5 or 6 for capacity with redundancy; RAID 10 for performance and reliability; RAID 0 for speed only."}]),
        related=["data-usage-calculator", "download-time-calculator"],
    ),
    _schema(
        "unix-timestamp-converter",
        "Unix Timestamp Converter",
        "Convert between Unix timestamps and human-readable dates and times.",
        "unix timestamp converter, epoch, date to timestamp, utc",
        [
            {"id": "mode", "label": "Direction", "type": "radio", "default": "to_date", "options": [
                {"value": "to_date", "label": "Timestamp → Date"},
                {"value": "to_timestamp", "label": "Date → Timestamp"}]},
            {"id": "timestamp", "label": "Unix timestamp (seconds)", "type": "number", "default": 1767225600, "min": 0, "max": 99999999999, "step": 1, "slider": False},
            {"id": "date", "label": "Date (YYYY-MM-DD HH:MM:SS)", "type": "text", "default": "2026-01-01 00:00:00"},
            {"id": "offset", "label": "Local UTC offset", "type": "number", "default": 5.5, "unit": "h", "min": -12, "max": 14, "step": 0.5},
        ],
        _content("A Unix timestamp counts seconds since 1 January 1970 (UTC). Converting to a date adds that many seconds to the epoch; converting from a date reverses the process.",
                 "Timestamp = seconds since 1970-01-01 00:00:00 UTC",
                 ["Choose the conversion direction.", "Enter a timestamp, or a date and the local UTC offset."],
                 [{"q": "Why do my times look shifted?", "a": "Unix time is UTC; set the offset to see your local time."}]),
        related=["number-base-converter", "data-usage-calculator"],
    ),
    _schema(
        "password-strength-calculator",
        "Password Strength Calculator",
        "Measure password entropy and estimate how long an offline attacker would take to crack it.",
        "password strength calculator, entropy, crack time, password security",
        [
            {"id": "password", "label": "Password", "type": "text", "default": "Password@123"},
        ],
        _content("Entropy estimates how many guesses an attacker needs. It grows with length and with the size of the character pool used, measured in bits.",
                 "Entropy (bits) = length × log₂(pool size) · Guesses = 2^entropy",
                 ["Type a password; nothing is stored or sent for logging.", "Aim for at least 12 characters mixing cases, digits and symbols."],
                 [{"q": "How many bits is strong?", "a": "Around 60 bits is reasonable and 80+ bits is strong for most accounts."},
                  {"q": "Are passphrases better?", "a": "Long passphrases can be both memorable and high-entropy."}]),
        related=["hcf-lcm-calculator", "number-base-converter"],
    ),
    _schema(
        "molar-mass-calculator",
        "Molar Mass Calculator",
        "Calculate the molar mass and percentage composition from a chemical formula.",
        "molar mass calculator, molecular weight, chemical formula, percentage composition",
        [
            {"id": "formula", "label": "Chemical formula", "type": "text", "default": "H2O"},
        ],
        _content("The molar mass is the sum of the atomic masses of every atom in the formula. Brackets are expanded with their multipliers before summing.",
                 "M = Σ (atomic mass × number of atoms) g/mol",
                 ["Enter a formula such as H2O, NaCl or Ca(OH)2.", "The composition table shows the mass contributed by each element."],
                 [{"q": "Which elements are supported?", "a": "The common elements and metals are included; unknown symbols are reported so you can correct the formula."}]),
        related=["ideal-gas-law-calculator", "ph-calculator", "dilution-calculator"],
    ),
    _schema(
        "ideal-gas-law-calculator",
        "Ideal Gas Law Calculator",
        "Solve PV = nRT for pressure, volume, moles or temperature.",
        "ideal gas law calculator, pv=nrt, moles, gas laws",
        [
            {"id": "solve_for", "label": "Solve for", "type": "radio", "default": "pressure", "options": [
                {"value": "pressure", "label": "Pressure"}, {"value": "volume", "label": "Volume"},
                {"value": "moles", "label": "Moles"}, {"value": "temperature", "label": "Temperature"}]},
            {"id": "pressure", "label": "Pressure", "type": "number", "default": 101.325, "unit": "kPa", "min": 0.001, "max": 1000000, "step": 0.1, "slider": True},
            {"id": "volume", "label": "Volume", "type": "number", "default": 22.4, "unit": "L", "min": 0.001, "max": 1000000, "step": 0.1, "slider": True},
            {"id": "moles", "label": "Amount", "type": "number", "default": 1, "unit": "mol", "min": 0.0001, "max": 100000, "step": 0.1, "slider": True},
            {"id": "temperature", "label": "Temperature", "type": "number", "default": 273.15, "unit": "K", "min": 1, "max": 10000, "step": 1, "slider": True},
        ],
        _content("The ideal gas law links pressure, volume, amount and temperature. With the supplied values, the chosen missing quantity is solved directly.",
                 "P × V = n × R × T · R = 8.314 kPa·L/(mol·K)",
                 ["Choose which variable to solve for.", "Fill in the other three; the fourth is calculated."],
                 [{"q": "Why 22.4 L?", "a": "One mole of an ideal gas occupies about 22.4 L at STP (1 atm, 273.15 K)."}]),
        related=["molar-mass-calculator", "ph-calculator", "dilution-calculator"],
    ),
    _schema(
        "ph-calculator",
        "pH Calculator",
        "Convert between pH and hydrogen-ion concentration and find pOH and hydroxide concentration.",
        "ph calculator, pOH, hydrogen ion concentration, acidity",
        [
            {"id": "mode", "label": "Input", "type": "radio", "default": "from_ph", "options": [
                {"value": "from_ph", "label": "pH value"}, {"value": "from_h", "label": "[H⁺] concentration"}]},
            {"id": "value", "label": "Value", "type": "number", "default": 7, "min": 0, "max": 14, "step": 0.01, "slider": True},
        ],
        _content("pH is the negative base-10 logarithm of the hydrogen-ion concentration. At 25 °C, pH + pOH = 14.",
                 "pH = −log₁₀[H⁺] · [H⁺] = 10^(−pH)",
                 ["Choose whether you know the pH or the [H⁺] concentration.", "The calculator returns pH, pOH and both ion concentrations."],
                 [{"q": "What is a neutral pH?", "a": "pH 7 at 25 °C, where [H⁺] = [OH⁻] = 10⁻⁷ mol/L."}]),
        related=["molar-mass-calculator", "dilution-calculator", "ideal-gas-law-calculator"],
    ),
    _schema(
        "statistics-calculator",
        "Statistics Calculator",
        "Find mean, median, mode, range, variance and standard deviation for a data set.",
        "statistics calculator, mean median mode, standard deviation, variance",
        [
            {"id": "data", "label": "Data set (comma separated)", "type": "text", "default": "10, 20, 30, 40, 50"},
        ],
        _content("Descriptive statistics summarise a data set. Mean and median measure centre; variance and standard deviation measure spread.",
                 "Mean = Σx ÷ n · σ² = Σ(x − μ)² ÷ n",
                 ["Paste or type values separated by commas.", "Both population and sample statistics are shown."],
                 [{"q": "Population or sample variance?", "a": "Use the sample value when your data is a subset of a larger population."}]),
        related=["percentage-calculator", "interpolation-calculator", "significant-figures-calculator"],
    ),
    _schema(
        "interpolation-calculator",
        "Interpolation Calculator",
        "Find a value between two known data points by linear interpolation.",
        "interpolation calculator, linear interpolation, extrapolation, slope",
        [
            {"id": "x1", "label": "x₁", "type": "number", "default": 1, "min": -1000000, "max": 1000000, "step": 0.1},
            {"id": "y1", "label": "y₁", "type": "number", "default": 10, "min": -1000000, "max": 1000000, "step": 0.1},
            {"id": "x2", "label": "x₂", "type": "number", "default": 5, "min": -1000000, "max": 1000000, "step": 0.1},
            {"id": "y2", "label": "y₂", "type": "number", "default": 30, "min": -1000000, "max": 1000000, "step": 0.1},
            {"id": "x", "label": "Value of x", "type": "number", "default": 3, "min": -1000000, "max": 1000000, "step": 0.1, "slider": True},
        ],
        _content("Linear interpolation assumes a straight line between two points, then finds the y value at the given x.",
                 "y = y₁ + (x − x₁) × (y₂ − y₁) ÷ (x₂ − x₁)",
                 ["Enter the two known points.", "Enter the x value to interpolate (or extrapolate)."],
                 [{"q": "Can I extrapolate?", "a": "Yes — use an x outside the range, but treat the result with caution as the linear relation may not hold."}]),
        related=["statistics-calculator", "quadratic-equation-calculator"],
    ),
    _schema(
        "significant-figures-calculator",
        "Significant Figures Calculator",
        "Count the significant figures in a number and round it to a chosen precision.",
        "significant figures calculator, sig figs, rounding, precision",
        [
            {"id": "number", "label": "Number", "type": "text", "default": "0.004560"},
            {"id": "sig_figs", "label": "Round to significant figures", "type": "number", "default": 3, "min": 1, "max": 15, "step": 1, "slider": True},
        ],
        _content("Significant figures show measurement precision. Zeros between non-zero digits count, leading zeros do not, and trailing zeros only count when there is a decimal point.",
                 "Round to n sig figs by keeping the first n meaningful digits",
                 ["Enter a number, including any decimal point.", "Choose how many significant figures to round to."],
                 [{"q": "How many sig figs in 1500?", "a": "Two — the trailing zeros are not significant without a decimal point."}]),
        related=["statistics-calculator", "number-base-converter", "percentage-calculator"],
    ),
    _schema(
        "hcf-lcm-calculator",
        "HCF & LCM Calculator",
        "Find the highest common factor and least common multiple of two integers.",
        "hcf lcm calculator, gcd, greatest common divisor, least common multiple",
        [
            {"id": "a", "label": "First number", "type": "number", "default": 12, "min": 1, "max": 100000000, "step": 1, "slider": True},
            {"id": "b", "label": "Second number", "type": "number", "default": 18, "min": 1, "max": 100000000, "step": 1, "slider": True},
        ],
        _content("The highest common factor is the largest number dividing both values. The least common multiple is the smallest number both divide into, and HCF × LCM equals the product of the two numbers.",
                 "HCF × LCM = a × b",
                 ["Enter two whole numbers.", "HCF and LCM are computed with the Euclidean algorithm."],
                 [{"q": "When are HCF and LCM equal?", "a": "Only when the two numbers are equal."}]),
        related=["percentage-calculator", "significant-figures-calculator"],
    ),
]
