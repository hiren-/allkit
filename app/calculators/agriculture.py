"""Agriculture & farming calculators: fertiliser, seed, profit, irrigation, schemes, dairy, poultry."""
from ..engine import format as f

ACRE_HA = 2.4710538  # acres in one hectare
ACRE_M2 = 4046.8564  # square metres in one acre

# --------------------------------------------------------------------------- #
# reference data
# --------------------------------------------------------------------------- #
# Recommended major-nutrient dose per hectare (N : P2O5 : K2O), kg/ha.
# State package-of-practice values, rounded; converted to per-acre inside the engine.
FERT_CROPS = {
    "rice": {"label": "Paddy / Rice", "npk": (100, 50, 50)},
    "wheat": {"label": "Wheat", "npk": (120, 60, 40)},
    "maize": {"label": "Maize", "npk": (120, 60, 40)},
    "cotton": {"label": "Cotton", "npk": (120, 60, 60)},
    "sugarcane": {"label": "Sugarcane", "npk": (250, 115, 115)},
    "groundnut": {"label": "Groundnut", "npk": (25, 50, 75)},
    "soybean": {"label": "Soybean", "npk": (30, 60, 40)},
    "mustard": {"label": "Mustard / Rapeseed", "npk": (60, 40, 40)},
    "potato": {"label": "Potato", "npk": (150, 80, 100)},
    "tomato": {"label": "Tomato", "npk": (120, 60, 60)},
    "onion": {"label": "Onion", "npk": (100, 50, 50)},
    "chilli": {"label": "Chilli", "npk": (120, 60, 60)},
    "bajra": {"label": "Bajra / Pearl millet", "npk": (80, 40, 40)},
    "jowar": {"label": "Jowar / Sorghum", "npk": (80, 40, 40)},
    "gram": {"label": "Gram / Chickpea", "npk": (25, 50, 25)},
    "barley": {"label": "Barley", "npk": (60, 30, 20)},
    "banana": {"label": "Banana", "npk": (200, 60, 200)},
    "vegetables": {"label": "Vegetables (mixed)", "npk": (100, 50, 50)},
}

# Straight fertiliser nutrient content and indicative MRP.
UREA_N = 0.46          # urea is 46% N
DAP_N = 0.18           # DAP is 18% N
DAP_P2O5 = 0.46        # DAP is 46% P2O5
MOP_K2O = 0.60         # MOP is 60% K2O
UREA_BAG = 45.0        # kg per urea bag (post-2019 pack)
DAP_BAG = 50.0
MOP_BAG = 50.0
UREA_PRICE = 5.91      # ₹ per kg (₹266 / 45 kg bag)
DAP_PRICE = 27.0       # ₹ per kg (₹1,350 / 50 kg bag)
MOP_PRICE = 34.0       # ₹ per kg (₹1,700 / 50 kg bag)

# Premium a farmer pays under PMFBY, % of sum insured by season.
PMFBY_RATES = {
    "kharif": 2.0,
    "rabi": 1.5,
    "commercial": 5.0,
}


def _div(a, b, default=0.0):
    return a / b if b else default


# --------------------------------------------------------------------------- #
# 1. fertiliser
# --------------------------------------------------------------------------- #
def fertilizer(inputs, schema):
    cur = schema.get("currency", "INR")
    crop = inputs.get("crop", "wheat")
    rec = FERT_CROPS.get(crop, FERT_CROPS["wheat"])
    area = f.numval(inputs.get("area"), 1)
    adjust = f.numval(inputs.get("adjust"), 100) / 100.0

    n_ha, p_ha, k_ha = rec["npk"]
    n_req = n_ha * area * adjust / ACRE_HA   # kg N for the field
    p_req = p_ha * area * adjust / ACRE_HA   # kg P2O5 for the field
    k_req = k_ha * area * adjust / ACRE_HA   # kg K2O for the field

    # Meet P2O5 with DAP first, then credit DAP's nitrogen and top up with urea.
    dap_kg = _div(p_req, DAP_P2O5)
    n_from_dap = dap_kg * DAP_N
    urea_kg = _div(max(n_req - n_from_dap, 0.0), UREA_N)
    mop_kg = _div(k_req, MOP_K2O)

    urea_bags = urea_kg / UREA_BAG
    dap_bags = dap_kg / DAP_BAG
    mop_bags = mop_kg / MOP_BAG
    total_kg = urea_kg + dap_kg + mop_kg
    cost = urea_kg * UREA_PRICE + dap_kg * DAP_PRICE + mop_kg * MOP_PRICE

    rows = [
        ["Nitrogen (N)", f.num(n_req, 1) + " kg", "Urea + DAP",
         f.num(urea_kg, 1) + " kg", f.num(urea_bags, 2) + " bags"],
        ["Phosphorus (P\u2082O\u2085)", f.num(p_req, 1) + " kg", "DAP",
         f.num(dap_kg, 1) + " kg", f.num(dap_bags, 2) + " bags"],
        ["Potassium (K\u2082O)", f.num(k_req, 1) + " kg", "MOP (muriate of potash)",
         f.num(mop_kg, 1) + " kg", f.num(mop_bags, 2) + " bags"],
    ]
    prod_rows = [
        ["Urea", "46% N", f.num(urea_kg, 1), f.num(urea_kg / area, 1) if area else "0",
         f.num(urea_bags, 2), f.money(urea_kg * UREA_PRICE, 0, cur)],
        ["DAP", "18% N, 46% P\u2082O\u2085", f.num(dap_kg, 1), f.num(dap_kg / area, 1) if area else "0",
         f.num(dap_bags, 2), f.money(dap_kg * DAP_PRICE, 0, cur)],
        ["MOP", "60% K\u2082O", f.num(mop_kg, 1), f.num(mop_kg / area, 1) if area else "0",
         f.num(mop_bags, 2), f.money(mop_kg * MOP_PRICE, 0, cur)],
    ]

    return {
        "summary": f.summary("Estimated fertiliser cost", cost,
                             "{} of straight fertiliser for {} acre(s) of {}".format(
                                 f.num(total_kg, 1) + " kg", f.num(area, 2), rec["label"]),
                             cur),
        "cards": [
            f.card("Urea", urea_bags, "{} kg \u00b7 46% N".format(f.num(urea_kg, 1)), cur, "num"),
            f.card("DAP", dap_bags, "{} kg \u00b7 18% N + 46% P\u2082O\u2085".format(f.num(dap_kg, 1)), cur, "num"),
            f.card("MOP", mop_bags, "{} kg \u00b7 60% K\u2082O".format(f.num(mop_kg, 1)), cur, "num"),
            f.card("Total fertiliser", total_kg, "kg across all three", cur, "num"),
        ],
        "stats": [
            f.stat("Recommended dose", "{} : {} : {} kg/ha N:P:K".format(n_ha, p_ha, k_ha)),
            f.stat("Applied dose", "{} : {} : {} kg/acre".format(
                f.num(n_req / area, 1) if area else "0",
                f.num(p_req / area, 1) if area else "0",
                f.num(k_req / area, 1) if area else "0")),
        ],
        "chart": f.chart("bar", ["Urea", "DAP", "MOP"],
                         [{"label": "Quantity (kg)", "data": [round(urea_kg, 1), round(dap_kg, 1), round(mop_kg, 1)]}],
                         False, "Fertiliser quantity"),
        "tables": {
            "nutrient": f.table(["Nutrient", "Requirement", "Source", "Product", "Bags"], rows, "Nutrient to product conversion"),
            "product": f.table(["Fertiliser", "Nutrient content", "Quantity (kg)", "Per acre (kg)", "Bags", "Cost"], prod_rows, "Fertiliser schedule"),
        },
        "exportTables": ["product", "nutrient"],
    }


# --------------------------------------------------------------------------- #
# 2. seed rate
# --------------------------------------------------------------------------- #
def seed_rate(inputs, schema):
    row_cm = f.numval(inputs.get("row_spacing"), 22.5)
    plant_cm = f.numval(inputs.get("plant_spacing"), 5)
    test_weight = f.numval(inputs.get("test_weight"), 40)   # g per 1000 seeds
    germ = f.numval(inputs.get("germination"), 90) / 100.0
    purity = f.numval(inputs.get("purity"), 98) / 100.0
    area = f.numval(inputs.get("area"), 1)

    pop_m2 = _div(10000.0, row_cm * plant_cm)
    pop_ha = pop_m2 * 10000.0
    seeds_ha = _div(pop_ha, germ * purity)
    kg_ha = seeds_ha * test_weight / 1e6
    kg_acre = kg_ha / ACRE_HA
    total_kg = kg_acre * area

    labels = [str(g) for g in range(70, 101, 5)]
    data = []
    for g in labels:
        gf = int(g) / 100.0
        s = _div(pop_ha, gf * purity)
        data.append(round(s * test_weight / 1e6 / ACRE_HA, 1))

    return {
        "summary": f.summary("Seed rate", f.num(kg_acre, 1) + " kg/acre",
                             "{} kg for {}".format(f.num(total_kg, 1), f.num(area, 2)) + " acre(s)",
                             "INR", "text"),
        "cards": [
            f.card("Seed rate", kg_ha, "kg per hectare", "INR", "num"),
            f.card("Plant population", pop_m2, "plants per m\u00b2", "INR", "num"),
            f.card("Seeds required", seeds_ha, "viable seeds per hectare", "INR", "num"),
            f.card("Total seed", total_kg, "kg for {} acre(s)".format(f.num(area, 2)), "INR", "num"),
        ],
        "stats": [
            f.stat("Spacing", "{} cm \u00d7 {} cm (row \u00d7 plant)".format(f.num(row_cm, 1), f.num(plant_cm, 1))),
            f.stat("Test weight", "{} g / 1000 seeds".format(f.num(test_weight, 1))),
            f.stat("Germination \u00d7 purity", "{}% \u00d7 {}%".format(f.num(germ * 100, 1), f.num(purity * 100, 1))),
        ],
        "chart": f.chart("line", [g + "%" for g in labels],
                         [{"label": "Seed rate (kg/acre)", "data": data, "fill": True}],
                         False, "Seed rate vs germination", "Germination", "kg/acre"),
        "tables": {
            "rate": f.table(["Item", "Value"], [
                ["Plant population (per m\u00b2)", f.num(pop_m2, 1)],
                ["Plant population (per acre)", f.num(pop_m2 * ACRE_M2, 0)],
                ["Viable seeds per acre", f.num(_div(pop_m2 * ACRE_M2, germ * purity), 0)],
                ["Seed rate (kg/acre)", f.num(kg_acre, 1)],
                ["Seed rate (kg/ha)", f.num(kg_ha, 1)],
                ["Total seed (kg)", f.num(total_kg, 1)],
            ], "Seed rate workings"),
        },
        "exportTables": ["rate"],
    }


# --------------------------------------------------------------------------- #
# 3. crop profit
# --------------------------------------------------------------------------- #
def crop_profit(inputs, schema):
    cur = schema.get("currency", "INR")
    msp = f.numval(inputs.get("msp"), 2275)
    yield_acre = f.numval(inputs.get("yield"), 18)          # quintal per acre
    cost_acre = f.numval(inputs.get("cost"), 18000)         # ₹ per acre
    byproduct = f.numval(inputs.get("byproduct"), 0)        # ₹ per acre (straw etc.)
    area = f.numval(inputs.get("area"), 1)

    revenue_acre = yield_acre * msp + byproduct
    profit_acre = revenue_acre - cost_acre
    margin = _div(profit_acre, revenue_acre) * 100
    total_revenue = revenue_acre * area
    total_cost = cost_acre * area
    total_profit = profit_acre * area
    breakeven_yield = _div(cost_acre, msp)
    breakeven_price = _div(cost_acre, yield_acre)

    return {
        "summary": f.summary("Profit per acre", profit_acre,
                             "yield {} q \u00d7 MSP {}".format(f.num(yield_acre, 1), f.money(msp, 0, cur))
                             + " \u2212 cost {}".format(f.money(cost_acre, 0, cur)),
                             cur),
        "cards": [
            f.card("Gross revenue", revenue_acre, "per acre", cur),
            f.card("Cost of cultivation", cost_acre, "per acre", cur),
            f.card("Net profit", profit_acre, "per acre", cur, "currency"),
            f.card("Margin", margin, "% of revenue", cur, "percent"),
        ],
        "stats": [
            f.stat("Total revenue", f.money(total_revenue, 0, cur), "for {} acre(s)".format(f.num(area, 2))),
            f.stat("Total cost", f.money(total_cost, 0, cur)),
            f.stat("Total profit", f.money(total_profit, 0, cur)),
            f.stat("Break-even yield", f.num(breakeven_yield, 2) + " q/acre"),
            f.stat("Break-even price", f.money(breakeven_price, 0, cur) + "/q"),
        ],
        "chart": f.chart("bar", ["Revenue", "Cost", "Profit"],
                         [{"label": "Per acre (\u20b9)", "data": [round(revenue_acre), round(cost_acre), round(profit_acre)]}],
                         True, "Economics per acre"),
        "tables": {
            "peracre": f.table(["Item", "Amount (per acre)"], [
                ["Gross revenue (grain)", f.money(yield_acre * msp, 0, cur)],
                ["By-product income", f.money(byproduct, 0, cur)],
                ["Total revenue", f.money(revenue_acre, 0, cur)],
                ["Cost of cultivation", f.money(-cost_acre, 0, cur)],
                ["Net profit", f.money(profit_acre, 0, cur)],
            ], "Per-acre economics"),
            "total": f.table(["Item", "Amount ({} acre)".format(f.num(area, 2))], [
                ["Revenue", f.money(total_revenue, 0, cur)],
                ["Cost", f.money(total_cost, 0, cur)],
                ["Profit", f.money(total_profit, 0, cur)],
            ], "For the whole field"),
        },
        "exportTables": ["peracre", "total"],
    }


# --------------------------------------------------------------------------- #
# 4. drip irrigation
# --------------------------------------------------------------------------- #
def drip_irrigation(inputs, schema):
    cur = schema.get("currency", "INR")
    row_m = f.numval(inputs.get("row_spacing"), 1.5)
    plant_m = f.numval(inputs.get("plant_spacing"), 0.6)
    area = f.numval(inputs.get("area"), 1)
    emitter = f.numval(inputs.get("emitter"), 4)            # L/h per emitter
    et = f.numval(inputs.get("et"), 6)                      # peak crop water use, mm/day
    efficiency = f.numval(inputs.get("efficiency"), 90) / 100.0
    cost_acre = f.numval(inputs.get("cost"), 60000)
    subsidy = f.numval(inputs.get("subsidy"), 55)

    area_m2 = area * ACRE_M2
    plants_acre = _div(ACRE_M2, row_m * plant_m)
    plants = plants_acre * area
    litres_day = et * area_m2 / efficiency                   # 1 mm over 1 m² = 1 litre
    litres_plant = _div(litres_day, plants)
    runtime = _div(litres_plant, emitter)                    # hours/day per zone
    cost = cost_acre * area
    subsidy_amt = cost * subsidy / 100.0
    farmer_share = cost - subsidy_amt

    et_labels = [str(x) for x in range(4, 11)]
    et_data = [round((int(x) * area_m2 / efficiency) / plants, 2) if plants else 0 for x in et_labels]

    return {
        "summary": f.summary("Water per plant per day", f.num(litres_plant, 2) + " litres",
                             "{} hours of running at {} L/h emitters".format(
                                 f.num(runtime, 2), f.num(emitter, 1)), cur, "text"),
        "cards": [
            f.card("Plants per acre", plants_acre, "at {} m \u00d7 {} m".format(f.num(row_m, 1), f.num(plant_m, 1)), cur, "int"),
            f.card("Daily water need", litres_day, "litres per day (gross)", cur, "num"),
            f.card("Run time", runtime, "hours per day per zone", cur, "num"),
            f.card("Farmer share", farmer_share, "after {}% subsidy".format(f.num(subsidy, 0)), cur),
        ],
        "stats": [
            f.stat("System cost", f.money(cost, 0, cur), "{} acre(s)".format(f.num(area, 2))),
            f.stat("Subsidy", f.money(subsidy_amt, 0, cur), "{}% of cost".format(f.num(subsidy, 0))),
            f.stat("Net irrigation requirement", f.num(et, 1) + " mm/day at {}% efficiency".format(f.num(efficiency * 100, 0))),
            f.stat("Water saved vs flood (approx.)", f.num(max(0.0, litres_day / efficiency - litres_day), 0) + " litres/day"),
        ],
        "chart": f.chart("line", [x + " mm/day" for x in et_labels],
                         [{"label": "Litres per plant", "data": et_data, "fill": True}],
                         False, "Water per plant vs crop demand", "Crop water use", "litres/plant"),
        "tables": {
            "plan": f.table(["Item", "Value"], [
                ["Plants per acre", f.num(plants_acre, 0)],
                ["Total plants", f.num(plants, 0)],
                ["Daily water (gross)", f.num(litres_day, 0) + " litres"],
                ["Water per plant", f.num(litres_plant, 2) + " litres"],
                ["Run time per day", f.num(runtime, 2) + " hours"],
                ["System cost", f.money(cost, 0, cur)],
                ["Subsidy", f.money(subsidy_amt, 0, cur)],
                ["Farmer share", f.money(farmer_share, 0, cur)],
            ], "Drip plan"),
        },
        "exportTables": ["plan"],
    }


# --------------------------------------------------------------------------- #
# 5. solar pump (PM-KUSUM)
# --------------------------------------------------------------------------- #
def solar_pump(inputs, schema):
    cur = schema.get("currency", "INR")
    hp = f.numval(inputs.get("hp"), 5)
    head = f.numval(inputs.get("head"), 20)
    sun_hours = f.numval(inputs.get("sun_hours"), 5.5)
    efficiency = f.numval(inputs.get("efficiency"), 50) / 100.0
    cost = f.numval(inputs.get("cost"), 300000)
    subsidy = f.numval(inputs.get("subsidy"), 60)
    diesel_rate = f.numval(inputs.get("diesel_rate"), 90)
    diesel_per_hour = f.numval(inputs.get("diesel_per_hour"), 1.5)
    days = f.numval(inputs.get("days"), 200)
    run_hours = f.numval(inputs.get("run_hours"), 6)

    power_kw = hp * 0.746
    discharge = _div(367.0 * power_kw * efficiency, head)   # m³/h
    daily_water = discharge * sun_hours
    subsidy_amt = cost * subsidy / 100.0
    farmer_share = cost - subsidy_amt
    diesel_day = diesel_per_hour * run_hours * diesel_rate
    annual_diesel = diesel_day * days
    payback = _div(farmer_share, annual_diesel)
    ten_yr = annual_diesel * 10

    years = list(range(1, 11))
    savings = [round(annual_diesel * y - farmer_share) for y in years]

    return {
        "summary": f.summary("Payback vs diesel pump", f.num(payback, 1) + " years",
                             "farmer share {} against {} /year diesel cost".format(
                                 f.money(farmer_share, 0, cur), f.money(annual_diesel, 0, cur)),
                             cur, "text"),
        "cards": [
            f.card("Pump capacity", power_kw, "kW ({} HP)".format(f.num(hp, 1)), cur, "num"),
            f.card("Daily water output", daily_water, "m\u00b3/day at {} m head".format(f.num(head, 0)), cur, "num"),
            f.card("Farmer share", farmer_share, "after {}% subsidy".format(f.num(subsidy, 0)), cur),
            f.card("Annual diesel saving", annual_diesel, "vs a diesel pump", cur),
        ],
        "stats": [
            f.stat("System cost", f.money(cost, 0, cur)),
            f.stat("Subsidy (PM-KUSUM)", f.money(subsidy_amt, 0, cur), "{}% of cost".format(f.num(subsidy, 0))),
            f.stat("Discharge", f.num(discharge, 1) + " m\u00b3/hour"),
            f.stat("10-year saving vs diesel", f.money(ten_yr - farmer_share, 0, cur)),
        ],
        "chart": f.chart("line", ["Year " + str(y) for y in years],
                         [{"label": "Cumulative net saving (\u20b9)", "data": savings, "fill": True}],
                         True, "Cumulative saving vs diesel pump"),
        "tables": {
            "solar": f.table(["Item", "Value"], [
                ["Pump rating", f.num(hp, 1) + " HP (" + f.num(power_kw, 2) + " kW)"],
                ["Total head", f.num(head, 0) + " m"],
                ["Discharge", f.num(discharge, 1) + " m\u00b3/h"],
                ["Daily water", f.num(daily_water, 1) + " m\u00b3"],
                ["System cost", f.money(cost, 0, cur)],
                ["Subsidy", f.money(subsidy_amt, 0, cur)],
                ["Farmer share", f.money(farmer_share, 0, cur)],
                ["Payback vs diesel", f.num(payback, 1) + " years"],
            ], "Solar pump economics"),
        },
        "exportTables": ["solar"],
    }


# --------------------------------------------------------------------------- #
# 6. KCC interest
# --------------------------------------------------------------------------- #
def kcc_interest(inputs, schema):
    cur = schema.get("currency", "INR")
    loan = f.numval(inputs.get("loan"), 200000)
    rate = f.numval(inputs.get("rate"), 7)
    subvention = f.numval(inputs.get("subvention"), 3)
    days = f.numval(inputs.get("days"), 365)
    prompt = bool(inputs.get("prompt", True))
    cap = f.numval(inputs.get("cap"), 300000)

    gross = loan * rate / 100.0 * days / 365.0
    eligible = min(loan, cap) if prompt else 0.0
    sub_amt = eligible * subvention / 100.0 * days / 365.0
    net = gross - sub_amt
    effective = _div(net, loan) * 365.0 / days * 100.0 if loan else 0.0

    return {
        "summary": f.summary("Interest payable", net,
                             "effective rate {}% after {}% subvention".format(
                                 f.num(effective, 2), f.num(subvention, 1)), cur),
        "cards": [
            f.card("Interest at 7%", gross, "before subvention", cur),
            f.card("Prompt-payment subvention", sub_amt, "on first {}".format(f.money(cap, 0, cur)), cur),
            f.card("Net interest", net, "actually payable", cur),
            f.card("Effective rate", effective, "% per annum", cur, "percent"),
        ],
        "stats": [
            f.stat("Loan amount", f.money(loan, 0, cur)),
            f.stat("Period", f.num(days, 0) + " days"),
            f.stat("Subvention eligible amount", f.money(eligible, 0, cur)),
            f.stat("Status", "Prompt repayment" if prompt else "Not repaid on time (7% applies)"),
        ],
        "chart": f.chart("bar", ["Gross interest", "Subvention", "Net interest"],
                         [{"label": "\u20b9", "data": [round(gross), round(sub_amt), round(net)]}],
                         True, "Interest break-up"),
        "tables": {
            "interest": f.table(["Item", "Amount"], [
                ["Interest at {}% for {} days".format(f.num(rate, 1), f.num(days, 0)), f.money(gross, 0, cur)],
                ["Less: subvention at {}%".format(f.num(subvention, 1)), f.money(-sub_amt, 0, cur)],
                ["Net interest payable", f.money(net, 0, cur)],
                ["Effective annual rate", f.num(effective, 2) + "%"],
            ], "KCC interest"),
        },
        "exportTables": ["interest"],
    }


# --------------------------------------------------------------------------- #
# 7. PMFBY crop insurance
# --------------------------------------------------------------------------- #
def pmfby(inputs, schema):
    cur = schema.get("currency", "INR")
    season = inputs.get("season", "kharif")
    rate = PMFBY_RATES.get(season, PMFBY_RATES["kharif"])
    si = f.numval(inputs.get("sum_insured"), 50000)   # ₹ per acre
    area = f.numval(inputs.get("area"), 1)
    actuarial = f.numval(inputs.get("actuarial"), 10)
    threshold = f.numval(inputs.get("threshold_yield"), 16)
    actual = f.numval(inputs.get("actual_yield"), 12)

    farmer_premium = si * rate / 100.0 * area
    total_premium = si * actuarial / 100.0 * area
    subsidy = max(total_premium - farmer_premium, 0.0)
    shortfall = _div(max(threshold - actual, 0.0), threshold) if threshold else 0.0
    claim = shortfall * si * area
    net = claim - farmer_premium

    return {
        "summary": f.summary("Claim payable", claim,
                             "yield shortfall {}% below threshold".format(f.num(shortfall * 100, 1)),
                             cur),
        "cards": [
            f.card("Farmer premium", farmer_premium, "{}% of sum insured ({})".format(f.num(rate, 1), season), cur),
            f.card("Total premium", total_premium, "at {}% actuarial rate".format(f.num(actuarial, 1)), cur),
            f.card("Government subsidy", subsidy, "centre + state", cur),
            f.card("Net to farmer", net, "claim \u2212 premium", cur),
        ],
        "stats": [
            f.stat("Sum insured", f.money(si * area, 0, cur), "{} acre(s)".format(f.num(area, 2))),
            f.stat("Threshold yield", f.num(threshold, 2) + " q/acre"),
            f.stat("Actual yield", f.num(actual, 2) + " q/acre"),
            f.stat("Shortfall", f.num(shortfall * 100, 1) + "%"),
        ],
        "chart": f.chart("bar", ["Farmer premium", "Govt subsidy", "Claim"],
                         [{"label": "\u20b9", "data": [round(farmer_premium), round(subsidy), round(claim)]}],
                         True, "Premium and claim"),
        "tables": {
            "policy": f.table(["Item", "Amount"], [
                ["Season", season.title()],
                ["Farmer premium rate", f.num(rate, 1) + "%"],
                ["Farmer premium", f.money(farmer_premium, 0, cur)],
                ["Total premium (actuarial)", f.money(total_premium, 0, cur)],
                ["Government subsidy", f.money(subsidy, 0, cur)],
                ["Claim", f.money(claim, 0, cur)],
                ["Net benefit", f.money(net, 0, cur)],
            ], "PMFBY cover"),
        },
        "exportTables": ["policy"],
    }


# --------------------------------------------------------------------------- #
# 8. milk fat & SNF price
# --------------------------------------------------------------------------- #
def milk_price(inputs, schema):
    cur = schema.get("currency", "INR")
    fat = f.numval(inputs.get("fat"), 4.0)
    mode = inputs.get("snf_mode", "from_clr")
    clr = f.numval(inputs.get("clr"), 28)
    snf_input = f.numval(inputs.get("snf"), 8.5)
    fat_rate = f.numval(inputs.get("fat_rate"), 7.5)
    snf_rate = f.numval(inputs.get("snf_rate"), 2.0)
    qty = f.numval(inputs.get("quantity"), 100)

    if mode == "direct":
        snf = snf_input
    else:
        # Richmond's formula: SNF% = CLR/4 + 0.2 × fat + 0.36
        snf = clr / 4.0 + 0.2 * fat + 0.36

    fat_value = fat * fat_rate
    snf_value = snf * snf_rate
    price_litre = fat_value + snf_value
    total = price_litre * qty
    ts = fat + snf

    return {
        "summary": f.summary("Milk price per litre", price_litre,
                             "{}% fat, {}% SNF (two-axis pricing)".format(f.num(fat, 2), f.num(snf, 2)),
                             cur, "currency2"),
        "cards": [
            f.card("Fat value", fat_value, "{}% \u00d7 \u20b9{}/point".format(f.num(fat, 2), f.num(fat_rate, 2)), cur, "currency2"),
            f.card("SNF value", snf_value, "{}% \u00d7 \u20b9{}/point".format(f.num(snf, 2), f.num(snf_rate, 2)), cur, "currency2"),
            f.card("Value of {} L".format(f.num(qty, 0)), total, "at the computed rate", cur),
            f.card("Total solids", ts, "fat + SNF (%)", cur, "num"),
        ],
        "stats": [
            f.stat("SNF", f.num(snf, 2) + "%", "from CLR (Richmond)" if mode != "direct" else "entered directly"),
            f.stat("CLR", f.num(clr, 1) if mode != "direct" else "\u2014"),
            f.stat("Price per kg fat", f.money(_div(fat_value, fat / 100.0) if fat else 0, 0, cur)),
        ],
        "chart": f.chart("bar", ["Fat value", "SNF value"],
                         [{"label": "\u20b9 per litre", "data": [round(fat_value, 2), round(snf_value, 2)]}],
                         False, "Two-axis price build-up"),
        "tables": {
            "price": f.table(["Item", "Value"], [
                ["Fat", f.num(fat, 2) + "%"],
                ["SNF", f.num(snf, 2) + "%"],
                ["Total solids", f.num(ts, 2) + "%"],
                ["Fat rate", "\u20b9" + f.num(fat_rate, 2) + " per fat point"],
                ["SNF rate", "\u20b9" + f.num(snf_rate, 2) + " per SNF point"],
                ["Price per litre", f.money(price_litre, 2, cur)],
                ["Value of {} litres".format(f.num(qty, 0)), f.money(total, 0, cur)],
            ], "Pricing detail"),
        },
        "exportTables": ["price"],
    }


# --------------------------------------------------------------------------- #
# 9. dairy farm profit
# --------------------------------------------------------------------------- #
def dairy_profit(inputs, schema):
    cur = schema.get("currency", "INR")
    animals = f.numval(inputs.get("animals"), 2)
    yield_day = f.numval(inputs.get("yield"), 12)            # L per animal per day
    lactation = f.numval(inputs.get("lactation"), 305)       # days
    price = f.numval(inputs.get("price"), 40)
    feed = f.numval(inputs.get("feed"), 250)                 # ₹ per animal per day
    other = f.numval(inputs.get("other"), 80)                # ₹ per animal per day
    fixed_month = f.numval(inputs.get("fixed"), 3000)        # ₹ per month
    capital = f.numval(inputs.get("capital"), 60000)         # ₹ per animal

    milk_l = animals * yield_day * lactation
    revenue = milk_l * price
    feed_cost = animals * feed * lactation
    other_cost = animals * other * lactation
    fixed_cost = fixed_month * lactation / 30.44
    total_cost = feed_cost + other_cost + fixed_cost
    profit = revenue - total_cost
    per_animal_day = _div(profit, animals * lactation)
    per_animal_year = _div(profit, animals) * 365.0 / lactation if lactation else 0.0
    margin = _div(profit, revenue) * 100
    roi = _div(profit, capital * animals) * 100

    months = max(int(lactation / 30.44), 1)
    cum = []
    run = 0.0
    for m in range(1, months + 1):
        run += profit / months
        cum.append(round(run))

    return {
        "summary": f.summary("Profit over lactation", profit,
                             "{} animals, {} L/day, {} days".format(f.num(animals, 0), f.num(yield_day, 1), f.num(lactation, 0)),
                             cur),
        "cards": [
            f.card("Milk revenue", revenue, "{} litres".format(f.num(milk_l, 0)), cur),
            f.card("Feed cost", feed_cost, "largest expense", cur),
            f.card("Profit per animal/day", per_animal_day, "over the lactation", cur, "currency2"),
            f.card("Margin", margin, "% of revenue", cur, "percent"),
        ],
        "stats": [
            f.stat("Total cost", f.money(total_cost, 0, cur)),
            f.stat("Profit per animal/year", f.money(per_animal_year, 0, cur)),
            f.stat("Return on capital", f.num(roi, 1) + "%"),
            f.stat("Fixed overhead", f.money(fixed_cost, 0, cur), "over the lactation"),
        ],
        "chart": f.chart("line", ["Month " + str(m) for m in range(1, months + 1)],
                         [{"label": "Cumulative profit (\u20b9)", "data": cum, "fill": True}],
                         True, "Cumulative profit over lactation"),
        "tables": {
            "pnl": f.table(["Item", "Amount"], [
                ["Milk produced", f.num(milk_l, 0) + " litres"],
                ["Revenue", f.money(revenue, 0, cur)],
                ["Feed cost", f.money(-feed_cost, 0, cur)],
                ["Other variable cost", f.money(-other_cost, 0, cur)],
                ["Fixed overhead", f.money(-fixed_cost, 0, cur)],
                ["Net profit", f.money(profit, 0, cur)],
                ["Profit per animal/day", f.money(per_animal_day, 2, cur)],
            ], "Dairy profit & loss"),
        },
        "exportTables": ["pnl"],
    }


# --------------------------------------------------------------------------- #
# 10. broiler farming profit
# --------------------------------------------------------------------------- #
def broiler_profit(inputs, schema):
    cur = schema.get("currency", "INR")
    birds = f.numval(inputs.get("birds"), 1000)
    chick = f.numval(inputs.get("chick"), 40)                # ₹ per chick
    feed_bird = f.numval(inputs.get("feed"), 3.5)            # kg per bird
    feed_price = f.numval(inputs.get("feed_price"), 42)      # ₹ per kg
    weight = f.numval(inputs.get("weight"), 2.2)             # live weight kg per bird
    sale_price = f.numval(inputs.get("sale_price"), 110)     # ₹ per kg live weight
    mortality = f.numval(inputs.get("mortality"), 5) / 100.0
    other = f.numval(inputs.get("other"), 25)                # ₹ per bird (meds, litter, labour)
    batches = f.numval(inputs.get("batches"), 6)             # batches per year

    surviving = birds * (1 - mortality)
    revenue = surviving * weight * sale_price
    chick_cost = birds * chick
    feed_cost = birds * feed_bird * feed_price
    other_cost = birds * other
    total_cost = chick_cost + feed_cost + other_cost
    profit = revenue - total_cost
    per_bird = _div(profit, birds)
    fcr = _div(birds * feed_bird, surviving * weight)
    annual = profit * batches

    return {
        "summary": f.summary("Profit per batch", profit,
                             "{} birds \u00b7 {} per bird \u00b7 FCR {}".format(
                                 f.num(birds, 0), f.money(per_bird, 2, cur), f.num(fcr, 2)),
                             cur),
        "cards": [
            f.card("Total revenue", revenue, "{} birds sold at {} kg".format(f.num(surviving, 0), f.num(weight, 2)), cur),
            f.card("Feed cost", feed_cost, "{} kg \u00d7 \u20b9{}/kg".format(f.num(feed_bird, 2), f.num(feed_price, 1)), cur),
            f.card("Profit per bird", per_bird, "net margin", cur, "currency2"),
            f.card("Annual profit", annual, "{} batches/year".format(f.num(batches, 0)), cur),
        ],
        "stats": [
            f.stat("Chick cost", f.money(chick_cost, 0, cur)),
            f.stat("Other cost", f.money(other_cost, 0, cur)),
            f.stat("Total cost", f.money(total_cost, 0, cur)),
            f.stat("Feed conversion ratio", f.num(fcr, 2), "kg feed per kg live weight"),
            f.stat("Mortality", f.num(mortality * 100, 1) + "%"),
        ],
        "chart": f.chart("bar", ["Revenue", "Chick", "Feed", "Other", "Profit"],
                         [{"label": "\u20b9 per batch", "data": [round(revenue), round(-chick_cost), round(-feed_cost), round(-other_cost), round(profit)]}],
                         True, "Per-batch economics"),
        "tables": {
            "batch": f.table(["Item", "Amount"], [
                ["Birds placed", f.num(birds, 0)],
                ["Birds sold", f.num(surviving, 0)],
                ["Revenue", f.money(revenue, 0, cur)],
                ["Chick cost", f.money(-chick_cost, 0, cur)],
                ["Feed cost", f.money(-feed_cost, 0, cur)],
                ["Other cost", f.money(-other_cost, 0, cur)],
                ["Net profit", f.money(profit, 0, cur)],
                ["Profit per bird", f.money(per_bird, 2, cur)],
            ], "Broiler batch result"),
        },
        "exportTables": ["batch"],
    }


ENGINES = {
    "fertilizer": fertilizer,
    "seed-rate": seed_rate,
    "crop-profit": crop_profit,
    "drip-irrigation": drip_irrigation,
    "solar-pump": solar_pump,
    "kcc-interest": kcc_interest,
    "pmfby": pmfby,
    "milk-price": milk_price,
    "dairy-profit": dairy_profit,
    "broiler-profit": broiler_profit,
}


SCHEMAS = [
    {
        "slug": "fertilizer-calculator", "engine": "fertilizer", "category": "agriculture",
        "title": "Fertiliser Calculator (NPK to Urea, DAP & MOP)",
        "h1": "Fertiliser Calculator",
        "description": "Convert a crop's NPK recommendation into the exact urea, DAP and MOP bags needed per acre.",
        "keywords": "fertilizer calculator, npk calculator, urea dap mop, nutrient dose, agriculture",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Crop-wise recommended NPK dose", "DAP-first P\u2082O\u2085 with nitrogen credit", "Bag count and cost estimate"],
        "inputs": [
            {"id": "crop", "label": "Crop", "type": "select", "default": "wheat",
             "options": [{"value": k, "label": v["label"]} for k, v in FERT_CROPS.items()]},
            {"id": "area", "label": "Area", "type": "number", "default": 1, "unit": "acre", "min": 0.1, "max": 100, "step": 0.1, "slider": True},
            {"id": "adjust", "label": "Dose adjustment", "type": "number", "default": 100, "unit": "percent", "min": 50, "max": 150, "step": 5, "help": "Scale the recommendation up or down based on your soil test."},
        ],
        "related": ["seed-rate-calculator", "crop-profit-calculator", "drip-irrigation-calculator"],
        "content": {
            "how_it_works": [
                "Each crop has a recommended major-nutrient dose (N : P\u2082O\u2085 : K\u2082O) per hectare from state package-of-practice guidelines.",
                "Because DAP supplies both phosphorus and nitrogen, phosphorus is met first with DAP; the nitrogen it brings is credited and the balance is supplied as urea.",
                "Potassium is supplied entirely by MOP (muriate of potash).",
            ],
            "formula": "DAP = P\u2082O\u2085 \u00f7 0.46;  Urea = (N \u2212 0.18 \u00d7 DAP) \u00f7 0.46;  MOP = K\u2082O \u00f7 0.60",
            "how_to": [
                "Pick your crop and enter the area to be fertilised.",
                "Adjust the dose percentage if your soil test recommends more or less than the standard dose.",
                "Read the urea, DAP and MOP bags and the estimated cost.",
            ],
            "faq": [
                {"q": "Why is phosphorus supplied by DAP and not SSP?", "a": "DAP is the most common concentrated phosphatic fertiliser; 1 kg DAP gives 0.46 kg P\u2082O\u2085 and 0.18 kg N. SSP (16% P\u2082O\u2085) is an alternative where sulphur is also needed."},
                {"q": "What is the weight of one bag?", "a": "Urea is sold in 45 kg bags; DAP and MOP in 50 kg bags. The calculator uses these standard pack sizes."},
                {"q": "Should I split the nitrogen?", "a": "Yes. For cereals, apply about half the nitrogen as basal and the rest in one or two top dressings at critical growth stages."},
            ],
        },
    },
    {
        "slug": "seed-rate-calculator", "engine": "seed-rate", "category": "agriculture",
        "title": "Seed Rate Calculator (Spacing, Test Weight & Germination)",
        "h1": "Seed Rate Calculator",
        "description": "Work out the seed rate per acre from row and plant spacing, test weight, germination and purity.",
        "keywords": "seed rate calculator, plant population, test weight, germination, sowing",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Plant population from spacing", "Quality adjustment for germination & purity", "Seed rate vs germination chart"],
        "inputs": [
            {"id": "row_spacing", "label": "Row spacing", "type": "number", "default": 22.5, "unit": "cm", "min": 10, "max": 120, "step": 0.5, "slider": True},
            {"id": "plant_spacing", "label": "Plant spacing", "type": "number", "default": 5, "unit": "cm", "min": 1, "max": 60, "step": 0.5, "slider": True},
            {"id": "test_weight", "label": "Test weight (1000-grain weight)", "type": "number", "default": 40, "unit": "g", "min": 5, "max": 500, "step": 1},
            {"id": "germination", "label": "Germination", "type": "number", "default": 90, "unit": "percent", "min": 50, "max": 100, "step": 1, "slider": True},
            {"id": "purity", "label": "Seed purity", "type": "number", "default": 98, "unit": "percent", "min": 80, "max": 100, "step": 1},
            {"id": "area", "label": "Area", "type": "number", "default": 1, "unit": "acre", "min": 0.1, "max": 100, "step": 0.1, "slider": True},
        ],
        "related": ["fertilizer-calculator", "crop-profit-calculator", "drip-irrigation-calculator"],
        "content": {
            "how_it_works": [
                "Target plant population is fixed by the row and plant spacing: population = 10,000 \u00f7 (row \u00d7 plant) plants per square metre.",
                "Because not every seed germinates and seed is not fully pure, more seed is sown than the target population.",
                "Seed weight is found using the test weight, which is the mass of 1,000 grains.",
            ],
            "formula": "Seed rate (kg/ha) = Population \u00d7 Test weight \u00f7 (Germination \u00d7 Purity \u00d7 10\u2076)",
            "how_to": [
                "Enter your intended row and plant spacing.",
                "Use the test weight from a seed-lab report or variety description.",
                "Set germination and purity; the calculator adds the matching extra seed.",
            ],
            "faq": [
                {"q": "What is test weight?", "a": "Test weight (1000-grain weight) is the mass in grams of 1,000 seeds of a variety, and it varies with seed size and moisture."},
                {"q": "Why adjust for germination?", "a": "If only 90% of seeds germinate, you must sow about 11% extra seed to achieve the target plant stand."},
            ],
        },
    },
    {
        "slug": "crop-profit-calculator", "engine": "crop-profit", "category": "agriculture",
        "title": "Crop Profit Calculator (Yield, MSP & Cost)",
        "h1": "Crop Profit Calculator",
        "description": "Compare gross revenue from yield at MSP against the cost of cultivation to find profit per acre.",
        "keywords": "crop profit calculator, msp calculator, cost of cultivation, break even, farm income",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Profit and margin per acre", "Break-even yield and price", "By-product income support"],
        "inputs": [
            {"id": "msp", "label": "Sale price / MSP", "type": "number", "default": 2275, "unit": "currency", "min": 100, "max": 20000, "step": 25, "help": "\u20b9 per quintal (1 quintal = 100 kg)."},
            {"id": "yield", "label": "Yield", "type": "number", "default": 18, "unit": "quintal/acre", "min": 1, "max": 400, "step": 1, "slider": True},
            {"id": "cost", "label": "Cost of cultivation", "type": "number", "default": 18000, "unit": "currency", "min": 1000, "max": 500000, "step": 1000, "slider": True, "help": "\u20b9 per acre, including inputs, labour and machinery."},
            {"id": "byproduct", "label": "By-product income", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 200000, "step": 500, "help": "\u20b9 per acre from straw, fodder, etc."},
            {"id": "area", "label": "Area", "type": "number", "default": 1, "unit": "acre", "min": 0.1, "max": 1000, "step": 0.1, "slider": True},
        ],
        "related": ["fertilizer-calculator", "seed-rate-calculator", "pmfby-crop-insurance-calculator"],
        "content": {
            "how_it_works": [
                "Gross revenue is the yield multiplied by the sale price, plus any by-product income.",
                "Profit is gross revenue minus the cost of cultivation.",
                "Break-even yield and price show the minimum needed to cover costs.",
            ],
            "formula": "Profit = (Yield \u00d7 Price) + By-product \u2212 Cost",
            "how_to": [
                "Enter the expected yield per acre and the price you expect (MSP or mandi rate).",
                "Add your full cost of cultivation per acre.",
                "Include by-product income such as straw or fodder if you sell it.",
            ],
            "faq": [
                {"q": "What is MSP?", "a": "Minimum Support Price is the price at which the government buys certain crops to protect farmers from distress sales."},
                {"q": "Does this include family labour?", "a": "Add an imputed cost for family labour in the cost figure to get the true economic profit."},
            ],
        },
    },
    {
        "slug": "drip-irrigation-calculator", "engine": "drip-irrigation", "category": "agriculture",
        "title": "Drip Irrigation Calculator (Water, Run Time & Subsidy)",
        "h1": "Drip Irrigation Calculator",
        "description": "Find water per plant, daily run time and your share of the system cost after subsidy.",
        "keywords": "drip irrigation calculator, micro irrigation, water requirement, subsidy, pmksy",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Plants per acre from spacing", "Water per plant and run time", "Subsidy and farmer share"],
        "inputs": [
            {"id": "row_spacing", "label": "Row spacing", "type": "number", "default": 1.5, "unit": "m", "min": 0.3, "max": 5, "step": 0.1, "slider": True},
            {"id": "plant_spacing", "label": "Plant spacing", "type": "number", "default": 0.6, "unit": "m", "min": 0.2, "max": 5, "step": 0.1, "slider": True},
            {"id": "area", "label": "Area", "type": "number", "default": 1, "unit": "acre", "min": 0.1, "max": 100, "step": 0.1, "slider": True},
            {"id": "emitter", "label": "Emitter discharge", "type": "number", "default": 4, "unit": "L/h", "min": 1, "max": 20, "step": 0.5},
            {"id": "et", "label": "Peak crop water use", "type": "number", "default": 6, "unit": "mm/day", "min": 1, "max": 15, "step": 0.5, "slider": True},
            {"id": "efficiency", "label": "Application efficiency", "type": "number", "default": 90, "unit": "percent", "min": 50, "max": 100, "step": 1},
            {"id": "cost", "label": "System cost", "type": "number", "default": 60000, "unit": "currency", "min": 5000, "max": 500000, "step": 1000, "help": "\u20b9 per acre for the drip system."},
            {"id": "subsidy", "label": "Subsidy", "type": "number", "default": 55, "unit": "percent", "min": 0, "max": 90, "step": 5},
        ],
        "related": ["solar-pump-calculator", "crop-profit-calculator", "fertilizer-calculator"],
        "content": {
            "how_it_works": [
                "Plant population is derived from the row and plant spacing over one acre.",
                "Crop water demand in millimetres is converted to litres: 1 mm of water over 1 m\u00b2 equals 1 litre.",
                "Dividing the gross daily requirement by the plant population gives water per plant, and by emitter discharge gives the daily run time.",
            ],
            "formula": "Water (L/day) = ET (mm) \u00d7 Area (m\u00b2) \u00f7 Efficiency;  Run time = Litres per plant \u00f7 Emitter (L/h)",
            "how_to": [
                "Enter the crop spacing and area.",
                "Set the emitter discharge printed on your dripper.",
                "Use the peak daily crop water use for your region and season.",
            ],
            "faq": [
                {"q": "What subsidy is available for drip irrigation?", "a": "Under the Pradhan Mantri Krishi Sinchayee Yojana (PMKSY), small and marginal farmers get up to 55% and other farmers up to 45% central assistance, often topped up by the state."},
                {"q": "Why is run time per plant the same for the whole zone?", "a": "All emitters in a zone run together, so the zone must run for the time needed by one plant's emitter."},
            ],
        },
    },
    {
        "slug": "solar-pump-calculator", "engine": "solar-pump", "category": "agriculture",
        "title": "Solar Pump Calculator (PM-KUSUM Subsidy & Payback)",
        "h1": "Solar Pump Calculator",
        "description": "Estimate PM-KUSUM subsidy, farmer share, daily water output and payback against a diesel pump.",
        "keywords": "solar pump calculator, pm kusum, solar irrigation, diesel pump payback, subsidy",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["PM-KUSUM subsidy and farmer share", "Daily water output from head", "Payback versus diesel running cost"],
        "inputs": [
            {"id": "hp", "label": "Pump capacity", "type": "number", "default": 5, "unit": "HP", "min": 0.5, "max": 30, "step": 0.5, "slider": True},
            {"id": "head", "label": "Total head", "type": "number", "default": 20, "unit": "m", "min": 3, "max": 150, "step": 1, "slider": True},
            {"id": "sun_hours", "label": "Peak sun hours", "type": "number", "default": 5.5, "unit": "h/day", "min": 3, "max": 8, "step": 0.5},
            {"id": "efficiency", "label": "Pump efficiency", "type": "number", "default": 50, "unit": "percent", "min": 20, "max": 75, "step": 1},
            {"id": "cost", "label": "System cost", "type": "number", "default": 300000, "unit": "currency", "min": 50000, "max": 3000000, "step": 10000},
            {"id": "subsidy", "label": "Subsidy", "type": "number", "default": 60, "unit": "percent", "min": 0, "max": 90, "step": 5, "help": "PM-KUSUM component B: 30% centre + 30% state, up to 60%."},
            {"id": "diesel_rate", "label": "Diesel price", "type": "number", "default": 90, "unit": "currency", "min": 50, "max": 150, "step": 1},
            {"id": "diesel_per_hour", "label": "Diesel use", "type": "number", "default": 1.5, "unit": "L/h", "min": 0.3, "max": 6, "step": 0.1},
            {"id": "run_hours", "label": "Diesel run hours", "type": "number", "default": 6, "unit": "h/day", "min": 1, "max": 12, "step": 1},
            {"id": "days", "label": "Operating days", "type": "number", "default": 200, "unit": "days/year", "min": 50, "max": 365, "step": 10},
        ],
        "related": ["drip-irrigation-calculator", "crop-profit-calculator"],
        "content": {
            "how_it_works": [
                "Pump power in kilowatts drives a discharge that depends on the total head and pump efficiency.",
                "Daily water output is the discharge multiplied by the effective peak sun hours.",
                "The subsidy is deducted from the system cost and the balance is recovered from the avoided diesel bill.",
            ],
            "formula": "Q (m\u00b3/h) = 367 \u00d7 P (kW) \u00d7 Efficiency \u00f7 Head (m);  Payback = Farmer share \u00f7 Annual diesel saving",
            "how_to": [
                "Enter the pump HP and the total head (suction + delivery).",
                "Set the subsidy you expect under PM-KUSUM.",
                "Compare the farmer share with the diesel cost you pay today.",
            ],
            "faq": [
                {"q": "What is PM-KUSUM?", "a": "Pradhan Mantri Kisan Urja Suraksha evam Utthaan Mahabhiyan supports solar pumps and solarised agriculture. Component B gives up to 60% subsidy on standalone solar pumps."},
                {"q": "Does a solar pump need a battery?", "a": "Most agricultural solar pumps run directly off the panels during the day and store water in a tank rather than using costly batteries."},
            ],
        },
    },
    {
        "slug": "kcc-interest-calculator", "engine": "kcc-interest", "category": "agriculture",
        "title": "KCC Interest Calculator (7% with 3% Subvention)",
        "h1": "KCC Interest Calculator",
        "description": "Calculate Kisan Credit Card interest at 7% and the net 4% effective rate after prompt-repayment subvention.",
        "keywords": "kcc interest calculator, kisan credit card, interest subvention, 4 percent loan, crop loan",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["7% interest with 3% prompt-payment subvention", "Effective 4% rate", "Subvention capped at \u20b93 lakh"],
        "inputs": [
            {"id": "loan", "label": "Loan amount", "type": "number", "default": 200000, "unit": "currency", "min": 5000, "max": 5000000, "step": 5000, "slider": True},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 7, "unit": "percent", "min": 1, "max": 18, "step": 0.1},
            {"id": "subvention", "label": "Prompt-repayment subvention", "type": "number", "default": 3, "unit": "percent", "min": 0, "max": 5, "step": 0.5},
            {"id": "days", "label": "Period", "type": "number", "default": 365, "unit": "days", "min": 7, "max": 1095, "step": 1, "slider": True},
            {"id": "cap", "label": "Subvention limit", "type": "number", "default": 300000, "unit": "currency", "min": 0, "max": 5000000, "step": 50000},
            {"id": "prompt", "label": "Repaid on time", "type": "checkbox", "default": True},
        ],
        "related": ["pmfby-crop-insurance-calculator", "crop-profit-calculator"],
        "content": {
            "how_it_works": [
                "Kisan Credit Card crop loans carry a 7% interest rate.",
                "Farmers who repay on time get a 3% interest subvention, bringing the effective rate to 4%.",
                "The subvention applies only up to \u20b93 lakh of the loan; any excess is charged at 7%.",
            ],
            "formula": "Interest = P \u00d7 r \u00d7 t \u00f7 365;  Net = Gross \u2212 Subvention",
            "how_to": [
                "Enter the loan amount and the number of days it was outstanding.",
                "Keep the box ticked if you repaid within the due date.",
                "See the 7% interest, the 3% subvention and the net 4% effective rate.",
            ],
            "faq": [
                {"q": "What is the effective KCC interest rate?", "a": "With the 3% prompt-repayment subvention, a 7% KCC loan effectively costs 4% per year on the eligible amount."},
                {"q": "Is there a limit on the subvention?", "a": "Yes, the 3% subvention applies only to the first \u20b93 lakh of the loan under the scheme."},
            ],
        },
    },
    {
        "slug": "pmfby-crop-insurance-calculator", "engine": "pmfby", "category": "agriculture",
        "title": "PMFBY Crop Insurance Calculator (Premium & Claim)",
        "h1": "PMFBY Crop Insurance Calculator",
        "description": "Find the farmer premium under PMFBY and the claim payable for a yield shortfall.",
        "keywords": "pmfby calculator, crop insurance, premium, claim, kharif rabi, sum insured",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Farmer premium: 2% kharif, 1.5% rabi, 5% commercial", "Government subsidy split", "Claim from yield shortfall"],
        "inputs": [
            {"id": "season", "label": "Season", "type": "radio", "default": "kharif",
             "options": [{"value": "kharif", "label": "Kharif (2%)"}, {"value": "rabi", "label": "Rabi (1.5%)"}, {"value": "commercial", "label": "Commercial (5%)"}]},
            {"id": "sum_insured", "label": "Sum insured", "type": "number", "default": 50000, "unit": "currency", "min": 5000, "max": 2000000, "step": 5000, "help": "\u20b9 per acre."},
            {"id": "area", "label": "Area", "type": "number", "default": 1, "unit": "acre", "min": 0.1, "max": 100, "step": 0.1, "slider": True},
            {"id": "actuarial", "label": "Actuarial premium rate", "type": "number", "default": 10, "unit": "percent", "min": 1, "max": 40, "step": 0.5},
            {"id": "threshold_yield", "label": "Threshold yield", "type": "number", "default": 16, "unit": "quintal/acre", "min": 1, "max": 200, "step": 0.5},
            {"id": "actual_yield", "label": "Actual yield", "type": "number", "default": 12, "unit": "quintal/acre", "min": 0, "max": 200, "step": 0.5},
        ],
        "related": ["crop-profit-calculator", "kcc-interest-calculator"],
        "content": {
            "how_it_works": [
                "The farmer pays a fixed share of the sum insured: 2% for kharif food and oilseed crops, 1.5% for rabi, and 5% for commercial and horticultural crops.",
                "The balance of the actuarial premium is shared equally by the central and state governments.",
                "If the actual yield falls below the threshold yield, the claim is proportional to the shortfall.",
            ],
            "formula": "Claim = (Threshold \u2212 Actual) \u00f7 Threshold \u00d7 Sum insured",
            "how_to": [
                "Select the season and enter the sum insured per acre.",
                "Enter the threshold yield and your actual yield.",
                "Review the farmer premium and the claim payable.",
            ],
            "faq": [
                {"q": "Who pays the PMFBY premium?", "a": "The farmer pays only 2% (kharif), 1.5% (rabi) or 5% (commercial) of the sum insured; the government subsidises the rest."},
                {"q": "When is a claim paid?", "a": "A claim is paid when the actual yield assessed through crop cutting experiments is lower than the threshold yield."},
            ],
        },
    },
    {
        "slug": "milk-fat-snf-price-calculator", "engine": "milk-price", "category": "agriculture",
        "title": "Milk Price Calculator (Fat & SNF Two-Axis Pricing)",
        "h1": "Milk Fat & SNF Price Calculator",
        "description": "Price milk per litre using fat and SNF, with SNF estimated from CLR by Richmond's formula.",
        "keywords": "milk price calculator, fat snf, two axis pricing, clr, richmond formula, dairy",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Two-axis fat and SNF pricing", "SNF from CLR (Richmond's formula)", "Value for any quantity"],
        "inputs": [
            {"id": "fat", "label": "Fat", "type": "number", "default": 4.0, "unit": "percent", "min": 2, "max": 12, "step": 0.1, "slider": True},
            {"id": "snf_mode", "label": "SNF entry", "type": "radio", "default": "from_clr",
             "options": [{"value": "from_clr", "label": "From CLR"}, {"value": "direct", "label": "Enter SNF"}]},
            {"id": "clr", "label": "CLR (corrected lactometer reading)", "type": "number", "default": 28, "unit": "", "min": 15, "max": 40, "step": 0.5},
            {"id": "snf", "label": "SNF", "type": "number", "default": 8.5, "unit": "percent", "min": 5, "max": 12, "step": 0.1},
            {"id": "fat_rate", "label": "Fat rate", "type": "number", "default": 7.5, "unit": "currency", "min": 1, "max": 20, "step": 0.1, "help": "\u20b9 per fat percent per litre."},
            {"id": "snf_rate", "label": "SNF rate", "type": "number", "default": 2.0, "unit": "currency", "min": 0.5, "max": 10, "step": 0.1, "help": "\u20b9 per SNF percent per litre."},
            {"id": "quantity", "label": "Quantity", "type": "number", "default": 100, "unit": "litre", "min": 1, "max": 100000, "step": 1, "slider": True},
        ],
        "related": ["dairy-farm-profit-calculator", "crop-profit-calculator"],
        "content": {
            "how_it_works": [
                "Co-operatives price milk on two axes: a value for fat and a value for SNF (solids-not-fat).",
                "SNF is often estimated from the corrected lactometer reading (CLR) using Richmond's formula.",
                "The price per litre is the fat value plus the SNF value.",
            ],
            "formula": "Price/L = (Fat% \u00d7 FatRate) + (SNF% \u00d7 SNFRate);  SNF% = CLR/4 + 0.2 \u00d7 Fat + 0.36",
            "how_to": [
                "Enter the fat percentage of the milk.",
                "Choose whether to derive SNF from CLR or enter it directly.",
                "Set the fat and SNF rates used by your dairy and the quantity sold.",
            ],
            "faq": [
                {"q": "What is CLR?", "a": "The corrected lactometer reading measures milk density and is used to estimate total solids and SNF."},
                {"q": "What is two-axis pricing?", "a": "Instead of a flat rate, milk is paid for on both its fat and SNF content, rewarding richer milk more accurately."},
            ],
        },
    },
    {
        "slug": "dairy-farm-profit-calculator", "engine": "dairy-profit", "category": "agriculture",
        "title": "Dairy Farm Profit Calculator (Per Animal & Per Day)",
        "h1": "Dairy Farm Profit Calculator",
        "description": "Work out milk revenue, feed and overhead cost, and profit per animal per day over a lactation.",
        "keywords": "dairy profit calculator, milk revenue, feed cost, per animal profit, dairy economics",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Profit per animal per day", "Lactation-length projection", "Return on animal capital"],
        "inputs": [
            {"id": "animals", "label": "Number of animals", "type": "number", "default": 2, "unit": "", "min": 1, "max": 500, "step": 1, "slider": True},
            {"id": "yield", "label": "Milk yield", "type": "number", "default": 12, "unit": "L/day", "min": 2, "max": 40, "step": 0.5, "slider": True, "help": "Litres per animal per day."},
            {"id": "lactation", "label": "Lactation length", "type": "number", "default": 305, "unit": "days", "min": 150, "max": 365, "step": 5},
            {"id": "price", "label": "Milk price", "type": "number", "default": 40, "unit": "currency", "min": 15, "max": 100, "step": 1},
            {"id": "feed", "label": "Feed cost", "type": "number", "default": 250, "unit": "currency", "min": 50, "max": 1500, "step": 10, "help": "\u20b9 per animal per day (green fodder, dry fodder, concentrate)."},
            {"id": "other", "label": "Other variable cost", "type": "number", "default": 80, "unit": "currency", "min": 0, "max": 1000, "step": 10, "help": "\u20b9 per animal per day (labour, medicine, AI)."},
            {"id": "fixed", "label": "Fixed overhead", "type": "number", "default": 3000, "unit": "currency", "min": 0, "max": 100000, "step": 500, "help": "\u20b9 per month (shed, electricity, interest)."},
            {"id": "capital", "label": "Capital per animal", "type": "number", "default": 60000, "unit": "currency", "min": 5000, "max": 500000, "step": 5000},
        ],
        "related": ["milk-fat-snf-price-calculator", "broiler-farming-profit-calculator"],
        "content": {
            "how_it_works": [
                "Milk revenue is the total litres produced over the lactation multiplied by the price per litre.",
                "Costs are feed, other variable costs (on a per-animal, per-day basis) and fixed overhead spread over the lactation.",
                "The result is expressed per animal per day and as a return on the capital invested in the herd.",
            ],
            "formula": "Profit = (Animals \u00d7 Yield \u00d7 Days \u00d7 Price) \u2212 Feed \u2212 Other \u2212 Fixed",
            "how_to": [
                "Enter the herd size, daily yield and milk price.",
                "Add feed and other running costs per animal per day.",
                "Include fixed monthly overheads and the purchase cost per animal.",
            ],
            "faq": [
                {"q": "What is a typical lactation length?", "a": "A crossbred cow typically milks for about 305 days, followed by a dry period of about 60 days before the next calving."},
                {"q": "Why is feed the largest cost?", "a": "Feed accounts for roughly 60-70% of dairy running cost, so improving feed efficiency has the biggest impact on profit."},
            ],
        },
    },
    {
        "slug": "broiler-farming-profit-calculator", "engine": "broiler-profit", "category": "agriculture",
        "title": "Broiler Farming Profit Calculator (Per Bird & Per Batch)",
        "h1": "Broiler Farming Profit Calculator",
        "description": "Find profit per bird and per batch for broiler poultry, including feed, chick and mortality.",
        "keywords": "broiler profit calculator, poultry farming, fcr, feed cost, per bird profit",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Profit per bird and per batch", "Feed conversion ratio (FCR)", "Mortality and multi-batch annual profit"],
        "inputs": [
            {"id": "birds", "label": "Birds placed", "type": "number", "default": 1000, "unit": "", "min": 50, "max": 100000, "step": 50, "slider": True},
            {"id": "chick", "label": "Chick cost", "type": "number", "default": 40, "unit": "currency", "min": 10, "max": 100, "step": 1, "help": "\u20b9 per day-old chick."},
            {"id": "feed", "label": "Feed per bird", "type": "number", "default": 3.5, "unit": "kg", "min": 1, "max": 8, "step": 0.1},
            {"id": "feed_price", "label": "Feed price", "type": "number", "default": 42, "unit": "currency", "min": 20, "max": 80, "step": 1, "help": "\u20b9 per kg."},
            {"id": "weight", "label": "Live weight", "type": "number", "default": 2.2, "unit": "kg", "min": 0.8, "max": 3.5, "step": 0.05, "slider": True},
            {"id": "sale_price", "label": "Sale price", "type": "number", "default": 110, "unit": "currency", "min": 50, "max": 200, "step": 1, "help": "\u20b9 per kg live weight."},
            {"id": "mortality", "label": "Mortality", "type": "number", "default": 5, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "other", "label": "Other cost", "type": "number", "default": 25, "unit": "currency", "min": 0, "max": 200, "step": 1, "help": "\u20b9 per bird (medicine, litter, labour, power)."},
            {"id": "batches", "label": "Batches per year", "type": "number", "default": 6, "unit": "", "min": 1, "max": 10, "step": 1},
        ],
        "related": ["dairy-farm-profit-calculator", "crop-profit-calculator"],
        "content": {
            "how_it_works": [
                "Revenue is the surviving birds multiplied by live weight and the sale price per kg.",
                "Costs are the day-old chick, feed (the largest item) and other costs per bird.",
                "The feed conversion ratio (FCR) measures how many kg of feed are needed per kg of live weight produced.",
            ],
            "formula": "Profit = (Birds \u00d7 (1 \u2212 Mortality) \u00d7 Weight \u00d7 Price) \u2212 Chick \u2212 Feed \u2212 Other;  FCR = Feed \u00f7 Live weight",
            "how_to": [
                "Enter the number of chicks placed and the expected mortality.",
                "Set feed per bird and feed price.",
                "Add live weight and the expected live-weight sale price.",
            ],
            "faq": [
                {"q": "What is a good FCR for broilers?", "a": "A feed conversion ratio of about 1.5-1.7 kg feed per kg live weight is considered good for a 2-2.5 kg bird."},
                {"q": "How many batches can be reared a year?", "a": "With a 5-6 week grow-out and clean-out time, most farms complete 5-6 batches per year."},
            ],
        },
    },
]
