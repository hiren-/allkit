"""CA & Income Tax calculators (category ``ca-tax``).

Income tax, HRA exemption, advance tax, presumptive taxation, F&O turnover /
tax-audit, GST, capital gains, HUF and regime comparison. All rates reflect the
FY 2024-25 / FY 2025-26 position (AY 2025-26) unless stated otherwise.
"""
from datetime import date, datetime, timedelta

from ..engine import format as f

CUR = "INR"
INF = float("inf")

# --------------------------------------------------------------------------- #
# Income-tax slabs (FY 2024-25 / 2025-26)
# --------------------------------------------------------------------------- #
NEW_SLABS = [
    (0, 300000, 0.00),
    (300000, 700000, 0.05),
    (700000, 1000000, 0.10),
    (1000000, 1200000, 0.15),
    (1200000, 1500000, 0.20),
    (1500000, INF, 0.30),
]

OLD_SLABS_BELOW60 = [
    (0, 250000, 0.00),
    (250000, 500000, 0.05),
    (500000, 1000000, 0.20),
    (1000000, INF, 0.30),
]
OLD_SLABS_60_80 = [
    (0, 300000, 0.00),
    (300000, 500000, 0.05),
    (500000, 1000000, 0.20),
    (1000000, INF, 0.30),
]
OLD_SLABS_ABOVE80 = [
    (0, 500000, 0.00),
    (500000, 1000000, 0.20),
    (1000000, INF, 0.30),
]

SURCHARGE_NEW = [(5000000, 0.10), (10000000, 0.15), (20000000, 0.25)]
SURCHARGE_OLD = [(5000000, 0.10), (10000000, 0.15), (20000000, 0.25), (50000000, 0.37)]

CESS_RATE = 0.04


def _m(v, decimals=0):
    return f.money(v, decimals, CUR)


def _p(v, decimals=2):
    return f.pct(v, decimals)


def _old_slabs(age):
    if age == "60to80":
        return OLD_SLABS_60_80
    if age == "above80":
        return OLD_SLABS_ABOVE80
    return OLD_SLABS_BELOW60


def _slabs_for(regime, age):
    return NEW_SLABS if regime == "new" else _old_slabs(age)


def _tax_from_slabs(income, slabs):
    tax = 0.0
    for lo, hi, rate in slabs:
        if income > lo:
            tax += (min(income, hi) - lo) * rate
    return tax


def _rebate(regime, taxable, tax_before):
    """Section 87A rebate."""
    if regime == "new":
        if taxable <= 700000:
            return min(tax_before, 25000.0)
    else:
        if taxable <= 500000:
            return min(tax_before, 12500.0)
    return 0.0


def _surcharge(tax_after_rebate, taxable, regime, slabs):
    table = SURCHARGE_NEW if regime == "new" else SURCHARGE_OLD
    rate = 0.0
    threshold = 0.0
    prev_rate = 0.0
    for i, (th, r) in enumerate(table):
        if taxable > th:
            rate = r
            threshold = th
            prev_rate = table[i - 1][1] if i > 0 else 0.0
        else:
            break
    if rate == 0.0:
        return 0.0
    sur = tax_after_rebate * rate
    # Marginal relief: total (tax + surcharge) must not exceed the tax at the
    # threshold plus the income above it.
    tax_at_threshold = _tax_from_slabs(threshold, slabs)
    max_total = tax_at_threshold * (1 + prev_rate) + (taxable - threshold)
    if tax_after_rebate + sur > max_total:
        sur = max(0.0, max_total - tax_after_rebate)
    return sur


def _compute_tax(taxable, regime, slabs, allow_rebate=True):
    taxable = max(taxable, 0.0)
    base = _tax_from_slabs(taxable, slabs)
    rebate = _rebate(regime, taxable, base) if allow_rebate else 0.0
    after = max(base - rebate, 0.0)
    sur = _surcharge(after, taxable, regime, slabs)
    cess = (after + sur) * CESS_RATE
    return {
        "base": base,
        "rebate": rebate,
        "after_rebate": after,
        "surcharge": sur,
        "cess": cess,
        "total": after + sur + cess,
    }


def _slab_rows(taxable, slabs):
    rows = []
    for lo, hi, rate in slabs:
        if lo == 0:
            label = "Up to {}".format(_m(hi))
        elif hi == INF:
            label = "Above {}".format(_m(lo))
        else:
            label = "{} – {}".format(_m(lo), _m(hi))
        amount = max(0.0, min(taxable, hi) - lo)
        rows.append([label, _p(rate * 100, 0), _m(amount), _m(amount * rate)])
    return rows


def _deductions_old(inputs):
    d = 0.0
    d += min(f.numval(inputs.get("deduction_80c"), 0), 150000.0)
    d += min(f.numval(inputs.get("deduction_80d"), 0), 25000.0)
    d += min(f.numval(inputs.get("nps_80ccd1b"), 0), 50000.0)
    d += min(f.numval(inputs.get("home_loan_interest"), 0), 200000.0)
    d += f.numval(inputs.get("professional_tax"), 0)
    d += f.numval(inputs.get("hra_exemption"), 0)
    return d


def _individual_tax(regime, salary, other_income, inputs, salaried, age):
    """Compute income tax for one individual under the chosen regime."""
    slabs = _slabs_for(regime, age)
    gross = f.numval(salary, 0) + f.numval(other_income, 0)
    std = 0.0
    if salaried:
        std = 75000.0 if regime == "new" else 50000.0
    ded = 0.0 if regime == "new" else _deductions_old(inputs)
    taxable = max(gross - std - ded, 0.0)
    res = _compute_tax(taxable, regime, slabs)
    res.update({
        "regime": regime,
        "slabs": slabs,
        "gross": gross,
        "standard_deduction": std,
        "deductions": ded,
        "taxable": taxable,
    })
    return res


# --------------------------------------------------------------------------- #
# 1. Income tax
# --------------------------------------------------------------------------- #
def income_tax(inputs, schema):
    salaried = bool(inputs.get("is_salaried", True))
    age = inputs.get("age", "below60")
    regime = inputs.get("regime", "new")
    salary = f.numval(inputs.get("salary"), 1200000)
    other = f.numval(inputs.get("other_income"), 0)

    new = _individual_tax("new", salary, other, inputs, salaried, age)
    old = _individual_tax("old", salary, other, inputs, salaried, age)

    if regime == "old":
        chosen = old
        label = "Total tax payable (old regime)"
    elif regime == "both":
        chosen = new if new["total"] <= old["total"] else old
        label = "Lower tax ({})".format("new regime" if chosen is new else "old regime")
    else:
        chosen = new
        label = "Total tax payable (new regime)"

    better = "new" if new["total"] <= old["total"] else "old"
    saving = abs(new["total"] - old["total"])
    eff_rate = (chosen["total"] / chosen["gross"] * 100.0) if chosen["gross"] else 0.0

    compare_rows = [
        ["Gross income", _m(new["gross"]), _m(old["gross"])],
        ["Standard deduction", _m(new["standard_deduction"]), _m(old["standard_deduction"])],
        ["Chapter VI-A / other deductions", _m(new["deductions"]), _m(old["deductions"])],
        ["Taxable income", _m(new["taxable"]), _m(old["taxable"])],
        ["Tax before rebate", _m(new["base"]), _m(old["base"])],
        ["Less: 87A rebate", _m(new["rebate"]), _m(old["rebate"])],
        ["Add: surcharge", _m(new["surcharge"]), _m(old["surcharge"])],
        ["Add: health & education cess (4%)", _m(new["cess"]), _m(old["cess"])],
        ["Total tax payable", _m(new["total"]), _m(old["total"])],
    ]

    vm = {
        "summary": f.summary(label, chosen["total"],
                             "{} income · {} effective rate".format(_m(chosen["gross"]), _p(eff_rate)),
                             CUR),
        "cards": [
            f.card("Taxable income", chosen["taxable"], "after deductions", CUR),
            f.card("Tax + surcharge", chosen["after_rebate"] + chosen["surcharge"], "before cess", CUR),
            f.card("Rebate u/s 87A", chosen["rebate"], "if applicable", CUR),
            f.card("Total tax payable", chosen["total"], "incl. 4% cess", CUR),
        ],
        "stats": [
            f.stat("Best regime for you", "New regime" if better == "new" else "Old regime",
                   "saves about {}".format(_m(saving))),
            f.stat("Effective tax rate", _p(eff_rate), "of gross income"),
            f.stat("Standard deduction", _m(chosen["standard_deduction"]),
                   "new ₹75,000 · old ₹50,000" if salaried else "not applicable"),
        ],
        "chart": f.chart("bar", ["Old regime", "New regime"],
                         [{"label": "Total tax", "data": [round(old["total"]), round(new["total"])]}], True),
        "tables": {
            "slabs": f.table(["Income slab", "Rate", "Amount in slab", "Tax"],
                             _slab_rows(chosen["taxable"], chosen["slabs"]),
                             "Slab-wise tax ({})".format("new regime" if chosen is new else "old regime")),
            "compare": f.table(["Particulars", "New regime", "Old regime"], compare_rows,
                               "Old vs new regime comparison"),
        },
        "exportTables": ["compare", "slabs"],
    }
    return vm


# --------------------------------------------------------------------------- #
# 2. HRA exemption
# --------------------------------------------------------------------------- #
def hra_exemption(inputs, schema):
    basic = f.numval(inputs.get("basic_da"), 600000)
    hra = f.numval(inputs.get("hra_received"), 300000)
    rent = f.numval(inputs.get("rent_paid"), 240000)
    metro = bool(inputs.get("metro", True))
    limit_pct = 0.5 if metro else 0.4

    actual = hra
    rent_less_10 = max(rent - 0.10 * basic, 0.0)
    pct_basic = limit_pct * basic
    exemption = max(min(actual, rent_less_10, pct_basic), 0.0)
    taxable = max(hra - exemption, 0.0)

    rows = [
        ["Actual HRA received", _m(actual), ""],
        ["Rent paid − 10% of basic+DA", _m(rent_less_10), "rent {} − {}".format(_m(rent), _m(0.10 * basic))],
        ["{}% of basic+DA".format(int(limit_pct * 100)), _m(pct_basic), "{} city".format("metro" if metro else "non-metro")],
        ["Exempt HRA (least of the three)", _m(exemption), ""],
        ["Taxable HRA", _m(taxable), ""],
    ]

    return {
        "summary": f.summary("HRA exemption u/s 10(13A)", exemption,
                             "{} of HRA is taxable".format(_m(taxable)), CUR),
        "cards": [
            f.card("Actual HRA received", actual, "", CUR),
            f.card("Rent − 10% of basic", rent_less_10, "", CUR),
            f.card("{}% of basic+DA".format(int(limit_pct * 100)), pct_basic,
                   "metro" if metro else "non-metro", CUR),
            f.card("Taxable HRA", taxable, "added to income", CUR),
        ],
        "stats": [
            f.stat("Basic + DA", _m(basic), "annual"),
            f.stat("Rent paid", _m(rent), "annual"),
        ],
        "chart": f.chart("bar", ["Actual HRA", "Rent − 10% basic", "{}% basic".format(int(limit_pct * 100))],
                         [{"label": "Amount", "data": [round(actual), round(rent_less_10), round(pct_basic)]}], True),
        "tables": {"work": f.table(["Particulars", "Amount", "Working"], rows, "HRA exemption working")},
    }


# --------------------------------------------------------------------------- #
# 3. Advance tax
# --------------------------------------------------------------------------- #
def advance_tax(inputs, schema):
    tax = f.numval(inputs.get("tax_liability"), 500000)
    tds = f.numval(inputs.get("tds"), 0)
    net = max(tax - tds, 0.0)
    paid = [
        f.numval(inputs.get("q1"), 0),
        f.numval(inputs.get("q2"), 0),
        f.numval(inputs.get("q3"), 0),
        f.numval(inputs.get("q4"), 0),
    ]
    cum = []
    running = 0.0
    for p in paid:
        running += p
        cum.append(running)

    labels = ["15 Jun", "15 Sep", "15 Dec", "15 Mar"]
    inst_pct = ["15%", "45%", "75%", "100%"]
    safe_pct = [0.12, 0.36, 0.75, 1.00]
    months = [3, 3, 3, 1]

    rows = []
    interest_234c = 0.0
    for i in range(4):
        required = net * safe_pct[i]
        shortfall = max(required - cum[i], 0.0)
        interest = shortfall * 0.01 * months[i]
        interest_234c += interest
        rows.append([labels[i], inst_pct[i], _m(required), _m(cum[i]), _m(shortfall), _m(interest)])

    total_paid = cum[-1]
    short_234b = max(net - total_paid, 0.0)
    b_months = int(f.numval(inputs.get("b_months"), 0))
    interest_234b = short_234b * 0.01 * b_months if total_paid < net * 0.9 else 0.0
    total_due = tax + interest_234c + interest_234b

    schedule_rows = []
    for i in range(4):
        schedule_rows.append([labels[i], inst_pct[i], _m(net * safe_pct[i])])

    return {
        "summary": f.summary("Advance tax instalments due", net,
                             "plus {} interest".format(_m(interest_234c + interest_234b)), CUR),
        "cards": [
            f.card("Estimated tax liability", tax, "for the year", CUR),
            f.card("Less: TDS/TCS", tds, "", CUR),
            f.card("Advance tax payable", net, "net of TDS", CUR),
            f.card("Interest u/s 234C", interest_234c, "instalment deferment", CUR),
        ],
        "stats": [
            f.stat("Interest u/s 234B", _m(interest_234b),
                   "{} months of delay".format(b_months) if interest_234b else "not applicable"),
            f.stat("Total outflow", _m(total_due), "tax + interest"),
            f.stat("Paid so far", _m(total_paid), "advance tax"),
        ],
        "chart": f.chart("bar", labels,
                         [{"label": "Required", "data": [round(net * s) for s in safe_pct]},
                          {"label": "Paid (cumulative)", "data": [round(c) for c in cum]}], True),
        "tables": {
            "schedule": f.table(["Instalment", "Cumulative %", "Required (cumulative)"], schedule_rows,
                                "Advance tax schedule"),
            "interest": f.table(["Instalment", "% due", "Required", "Paid (cum.)", "Shortfall", "234C interest"],
                                rows, "Interest u/s 234C"),
        },
        "exportTables": ["interest", "schedule"],
    }


# --------------------------------------------------------------------------- #
# 4. Presumptive taxation (44AD / 44ADA)
# --------------------------------------------------------------------------- #
def presumptive_tax(inputs, schema):
    section = inputs.get("section", "44AD")
    turnover = f.numval(inputs.get("turnover"), 1000000)
    digital = f.numval(inputs.get("digital_share"), 80)
    regime = inputs.get("regime", "new")

    if section == "44ADA":
        income = turnover * 0.50
        limit = 7500000
        rows = [
            ["Gross receipts", _m(turnover)],
            ["Deemed profit @ 50%", _m(income)],
            ["Eligibility limit", _m(limit)],
        ]
        rate_note = "50% of gross receipts"
    else:
        digital = min(max(digital, 0.0), 100.0)
        dig_amt = turnover * digital / 100.0
        cash_amt = turnover - dig_amt
        dig_profit = dig_amt * 0.06
        cash_profit = cash_amt * 0.08
        income = dig_profit + cash_profit
        limit = 3000000
        rows = [
            ["Turnover", _m(turnover)],
            ["Digital receipts @ 6%", _m(dig_profit), "on {} ({}%)".format(_m(dig_amt), f.num(digital, 0))],
            ["Cash receipts @ 8%", _m(cash_profit), "on {}".format(_m(cash_amt))],
            ["Deemed profit", _m(income)],
        ]
        rate_note = "8% (6% on digital receipts)"

    slabs = _slabs_for(regime, "below60")
    res = _compute_tax(income, regime, slabs)
    eligible = turnover <= limit

    return {
        "summary": f.summary("Deemed income u/s {}".format(section), income,
                             "{} of turnover".format(rate_note), CUR),
        "cards": [
            f.card("Turnover / gross receipts", turnover, "", CUR),
            f.card("Deemed profit", income, rate_note, CUR),
            f.card("Tax payable", res["total"], "{} regime".format(regime), CUR),
            f.card("Eligibility limit", limit, "within limit" if eligible else "exceeded", CUR),
        ],
        "stats": [
            f.stat("Section", section, "presumptive taxation"),
            f.stat("Tax before cess", res["after_rebate"] + res["surcharge"], ""),
            f.stat("Cess (4%)", _m(res["cess"]), ""),
        ],
        "tables": {
            "income": f.table(["Particulars", "Amount", "Note"], rows, "Deemed income computation"),
            "slabs": f.table(["Income slab", "Rate", "Amount in slab", "Tax"],
                             _slab_rows(income, slabs), "Tax on deemed income"),
        },
        "exportTables": ["income", "slabs"],
    }


# --------------------------------------------------------------------------- #
# 5. F&O turnover & tax audit (44AB)
# --------------------------------------------------------------------------- #
def fo_tax_audit(inputs, schema):
    futures = f.numval(inputs.get("futures_pl"), 100000)
    options = f.numval(inputs.get("options_pl"), 50000)
    premium = f.numval(inputs.get("premium"), 500000)
    other = f.numval(inputs.get("other_income"), 0)

    net = futures + options + other
    turnover = abs(futures) + abs(options) + premium
    threshold = 10000000  # 1 crore, 10 crore when digital receipts >= 95%
    audit = turnover > threshold

    regime = inputs.get("regime", "new")
    slabs = _slabs_for(regime, "below60")
    res = _compute_tax(max(net, 0.0), regime, slabs)

    rows = [
        ["Futures profit / (loss)", _m(futures), "absolute value counted"],
        ["Options profit / (loss)", _m(options), "absolute value counted"],
        ["Premium on sale of options", _m(premium), "added to turnover"],
        ["Total F&O turnover", _m(turnover), "ICAI method"],
        ["Tax-audit threshold (digital)", _m(threshold), "Sec 44AB"],
        ["Audit applicable", "Yes" if audit else "No", "turnover {} threshold".format("above" if audit else "below")],
    ]

    return {
        "summary": f.summary("F&O turnover", turnover,
                             "tax audit {}".format("applicable" if audit else "not applicable"), CUR),
        "cards": [
            f.card("F&O turnover", turnover, "sum of absolute P&L + premium", CUR),
            f.card("Net F&O profit", net, "taxable as business income", CUR),
            f.card("Tax-audit threshold", threshold, "digital receipts ≥ 95%", CUR),
            f.card("Tax on net profit", res["total"], "{} regime".format(regime), CUR),
        ],
        "stats": [
            f.stat("Audit u/s 44AB", "Applicable" if audit else "Not applicable",
                   "turnover {} ₹10 crore".format("exceeds" if audit else "within")),
            f.stat("Nature", "Non-speculative business income", "F&O on recognised exchanges"),
            f.stat("Loss carry-forward", "8 years" if net < 0 else "—",
                   "if ITR filed by due date" if net < 0 else "profit year"),
        ],
        "chart": f.chart("bar", ["Turnover", "Net profit"],
                         [{"label": "Amount", "data": [round(turnover), round(net)]}], True),
        "tables": {
            "summary": f.table(["Particulars", "Amount / status", "Note"], rows, "Turnover & audit computation"),
            "slabs": f.table(["Income slab", "Rate", "Amount in slab", "Tax"],
                             _slab_rows(max(net, 0.0), slabs), "Tax on net F&O profit"),
        },
        "exportTables": ["summary", "slabs"],
    }


# --------------------------------------------------------------------------- #
# 6. GST
# --------------------------------------------------------------------------- #
def gst(inputs, schema):
    amount = f.numval(inputs.get("amount"), 100000)
    rate = f.numval(inputs.get("rate"), 18)
    mode = inputs.get("mode", "exclusive")
    supply = inputs.get("supply", "intra")

    if mode == "inclusive":
        total = amount
        base = total / (1 + rate / 100.0) if rate != -100 else 0.0
        tax = total - base
    else:
        base = amount
        tax = base * rate / 100.0
        total = base + tax

    if supply == "inter":
        igst = tax
        cgst = sgst = 0.0
    else:
        cgst = sgst = tax / 2.0
        igst = 0.0

    rows = [
        ["Taxable value", _m(base, 2)],
        ["GST @ {}%".format(f.num(rate, 0)), _m(tax, 2)],
    ]
    if supply == "inter":
        rows.append(["IGST", _m(igst, 2)])
    else:
        rows.append(["CGST", _m(cgst, 2)])
        rows.append(["SGST", _m(sgst, 2)])
    rows.append(["Invoice value", _m(total, 2)])

    return {
        "summary": f.summary("Total invoice value", total,
                             "{} GST @ {}%".format("inclusive" if mode == "inclusive" else "exclusive",
                                                   f.num(rate, 0)), CUR, "currency2"),
        "cards": [
            f.card("Taxable value", base, "", CUR, "currency2"),
            f.card("Total GST", tax, "{} supply".format("inter-state" if supply == "inter" else "intra-state"),
                   CUR, "currency2"),
            f.card("CGST + SGST" if supply == "intra" else "IGST",
                   (cgst + sgst) if supply == "intra" else igst,
                   "{}% each".format(f.num(rate / 2.0, 0)) if supply == "intra" else "single levy", CUR, "currency2"),
            f.card("Invoice value", total, "gross", CUR, "currency2"),
        ],
        "stats": [
            f.stat("Supply type", "Intra-state" if supply == "intra" else "Inter-state", ""),
            f.stat("Rate", _p(rate, 0), "GST slab"),
            f.stat("Calculation", "Inclusive" if mode == "inclusive" else "Exclusive", ""),
        ],
        "tables": {"breakup": f.table(["Particulars", "Amount"], rows, "GST break-up")},
    }


# --------------------------------------------------------------------------- #
# 7. Capital gains tax
# --------------------------------------------------------------------------- #
def capital_gains(inputs, schema):
    asset = inputs.get("asset", "equity")
    purchase = f.numval(inputs.get("purchase"), 500000)
    sale = f.numval(inputs.get("sale"), 800000)
    months = f.numval(inputs.get("holding_months"), 30)
    slab_rate = f.numval(inputs.get("slab_rate"), 30)
    cii_buy = f.numval(inputs.get("cii_purchase"), 1) or 1
    cii_sell = f.numval(inputs.get("cii_sale"), 1) or 1

    gain = sale - purchase
    rows = [["Sale consideration", _m(sale)], ["Cost of acquisition", _m(purchase)],
            ["Gross gain", _m(gain)]]

    if asset == "equity":
        long_term = months > 12
        if long_term:
            exemption = 125000.0
            taxable = max(gain - exemption, 0.0)
            tax = taxable * 0.125
            rows += [["Type", "Long-term (LTCG)"], ["Exemption u/s 112A", _m(exemption)],
                     ["Taxable LTCG", _m(taxable)], ["Tax @ 12.5%", _m(tax)]]
            kind = "LTCG (equity)"
        else:
            taxable = max(gain, 0.0)
            tax = taxable * 0.20
            rows += [["Type", "Short-term (STCG)"], ["Taxable STCG", _m(taxable)], ["Tax @ 20%", _m(tax)]]
            kind = "STCG (equity)"
    elif asset == "property":
        long_term = months > 24
        if long_term:
            indexed_cost = purchase * cii_sell / cii_buy
            indexed_gain = max(sale - indexed_cost, 0.0)
            tax_indexed = indexed_gain * 0.20
            tax_plain = max(gain, 0.0) * 0.125
            if tax_indexed <= tax_plain:
                taxable = indexed_gain
                tax = tax_indexed
                note = "20% with indexation (lower)"
                rows += [["Type", "Long-term (LTCG)"], ["Indexed cost", _m(indexed_cost)],
                         ["Indexed gain", _m(indexed_gain)], ["Tax @ 20% (indexed)", _m(tax)]]
            else:
                taxable = max(gain, 0.0)
                tax = tax_plain
                note = "12.5% without indexation (lower)"
                rows += [["Type", "Long-term (LTCG)"], ["Taxable LTCG", _m(taxable)],
                         ["Tax @ 12.5% (no indexation)", _m(tax)]]
            kind = "LTCG (property)"
        else:
            taxable = max(gain, 0.0)
            tax = taxable * slab_rate / 100.0
            rows += [["Type", "Short-term (STCG)"], ["Tax @ slab {}%".format(f.num(slab_rate, 0)), _m(tax)]]
            kind = "STCG (property)"
    elif asset == "gold":
        long_term = months > 24
        if long_term:
            taxable = max(gain, 0.0)
            tax = taxable * 0.125
            rows += [["Type", "Long-term (LTCG)"], ["Taxable LTCG", _m(taxable)], ["Tax @ 12.5%", _m(tax)]]
            kind = "LTCG (gold)"
        else:
            taxable = max(gain, 0.0)
            tax = taxable * slab_rate / 100.0
            rows += [["Type", "Short-term (STCG)"], ["Tax @ slab {}%".format(f.num(slab_rate, 0)), _m(tax)]]
            kind = "STCG (gold)"
    else:  # debt
        long_term = months > 36
        if long_term:
            taxable = max(gain, 0.0)
            tax = taxable * 0.125
            rows += [["Type", "Long-term (LTCG)"], ["Taxable LTCG", _m(taxable)], ["Tax @ 12.5%", _m(tax)]]
            kind = "LTCG (debt/other)"
        else:
            taxable = max(gain, 0.0)
            tax = taxable * slab_rate / 100.0
            rows += [["Type", "Short-term (STCG)"], ["Tax @ slab {}%".format(f.num(slab_rate, 0)), _m(tax)]]
            kind = "STCG (debt/other)"

    cess = tax * CESS_RATE
    total_tax = tax + cess
    eff_rate = (total_tax / gain * 100.0) if gain else 0.0

    return {
        "summary": f.summary("Estimated capital gains tax", total_tax, kind, CUR),
        "cards": [
            f.card("Gross gain", gain, "", CUR),
            f.card("Taxable gain", taxable, "", CUR),
            f.card("Tax before cess", tax, "", CUR),
            f.card("Tax incl. 4% cess", total_tax, "", CUR),
        ],
        "stats": [
            f.stat("Holding period", "{} months".format(f.int_(months)), kind),
            f.stat("Effective tax rate", _p(eff_rate), "on gross gain"),
            f.stat("Cess", _m(cess), "4% of tax"),
        ],
        "chart": f.chart("bar", ["Purchase", "Sale", "Gain"],
                         [{"label": "Amount", "data": [round(purchase), round(sale), round(gain)]}], True),
        "tables": {"work": f.table(["Particulars", "Amount"], rows, "Capital gains computation")},
    }


# --------------------------------------------------------------------------- #
# 8. HUF tax (splitting basic exemption)
# --------------------------------------------------------------------------- #
def huf_tax(inputs, schema):
    huf_income = f.numval(inputs.get("huf_income"), 1200000)
    other = f.numval(inputs.get("other_income"), 0)
    deductions = f.numval(inputs.get("deductions"), 150000)
    members = max(int(f.numval(inputs.get("members"), 2)), 0)
    regime = inputs.get("regime", "old")

    total = huf_income + other
    taxable = max(total - deductions, 0.0)
    slabs = _slabs_for(regime, "below60")
    # 87A rebate is not available to a HUF.
    alone = _compute_tax(taxable, regime, slabs, allow_rebate=False)

    share = taxable / (1 + members) if members else taxable
    huf_part = _compute_tax(share, regime, slabs, allow_rebate=False)
    member_part = _compute_tax(share, regime, slabs, allow_rebate=True)
    split_total = huf_part["total"] + member_part["total"] * members
    saving = max(alone["total"] - split_total, 0.0)

    rows = [
        ["Total income", _m(total), ""],
        ["Deductions", _m(deductions), "old regime"],
        ["Taxable income", _m(taxable), ""],
        ["Tax if HUF alone", _m(alone["total"]), "single basic exemption"],
        ["Income per assessee (split)", _m(share), "HUF + {} members".format(members)],
        ["Tax after splitting", _m(split_total), "multiple basic exemptions"],
        ["Tax saved", _m(saving), ""],
    ]

    return {
        "summary": f.summary("HUF tax payable", alone["total"],
                             "split plan taxes it at {}".format(_m(split_total)), CUR),
        "cards": [
            f.card("Taxable income", taxable, "", CUR),
            f.card("Tax (HUF alone)", alone["total"], "no 87A rebate for HUF", CUR),
            f.card("Tax after splitting", split_total, "HUF + {} members".format(members), CUR),
            f.card("Tax saved", saving, "by splitting", CUR),
        ],
        "stats": [
            f.stat("Basic exemption", _m(250000 if regime == "old" else 300000),
                   "{} regime".format(regime)),
            f.stat("Members considered", f.int_(members), "plus HUF"),
            f.stat("Per-assessee income", _m(share), "if split equally"),
        ],
        "chart": f.chart("bar", ["HUF alone", "Split plan"],
                         [{"label": "Total tax", "data": [round(alone["total"]), round(split_total)]}], True),
        "tables": {
            "work": f.table(["Particulars", "Amount", "Note"], rows, "HUF vs splitting"),
            "slabs": f.table(["Income slab", "Rate", "Amount in slab", "Tax"],
                             _slab_rows(taxable, slabs), "Slab-wise tax (HUF)"),
        },
        "exportTables": ["work", "slabs"],
    }


# --------------------------------------------------------------------------- #
# 9. Tax regime comparison simulator
# --------------------------------------------------------------------------- #
def regime_compare(inputs, schema):
    salaried = bool(inputs.get("is_salaried", True))
    age = inputs.get("age", "below60")
    gross = f.numval(inputs.get("gross_income"), 1500000)
    other = f.numval(inputs.get("other_income"), 0)
    ded_80c = f.numval(inputs.get("deduction_80c"), 150000)
    ded_80d = f.numval(inputs.get("deduction_80d"), 25000)
    nps = f.numval(inputs.get("nps_80ccd1b"), 50000)
    home = f.numval(inputs.get("home_loan_interest"), 0)
    hra = f.numval(inputs.get("hra_exemption"), 0)

    sub = {
        "deduction_80c": ded_80c, "deduction_80d": ded_80d,
        "nps_80ccd1b": nps, "home_loan_interest": home,
        "hra_exemption": hra, "professional_tax": 0,
    }
    new = _individual_tax("new", gross, other, sub, salaried, age)
    old = _individual_tax("old", gross, other, sub, salaried, age)

    better = "new" if new["total"] <= old["total"] else "old"
    saving = abs(new["total"] - old["total"])
    rows = [
        ["Gross income", _m(new["gross"]), _m(old["gross"])],
        ["Standard deduction", _m(new["standard_deduction"]), _m(old["standard_deduction"])],
        ["80C", "—", _m(min(ded_80c, 150000))],
        ["80D", "—", _m(min(ded_80d, 25000))],
        ["80CCD(1B) NPS", "—", _m(min(nps, 50000))],
        ["Home loan interest u/s 24(b)", "—", _m(min(home, 200000))],
        ["HRA exemption", "—", _m(hra)],
        ["Taxable income", _m(new["taxable"]), _m(old["taxable"])],
        ["Tax before rebate", _m(new["base"]), _m(old["base"])],
        ["Less: rebate u/s 87A", _m(new["rebate"]), _m(old["rebate"])],
        ["Add: surcharge", _m(new["surcharge"]), _m(old["surcharge"])],
        ["Add: cess (4%)", _m(new["cess"]), _m(old["cess"])],
        ["Total tax", _m(new["total"]), _m(old["total"])],
    ]

    return {
        "summary": f.summary("Better regime: {} regime".format(better),
                             min(new["total"], old["total"]),
                             "you save about {} a year".format(_m(saving)), CUR),
        "cards": [
            f.card("Tax — new regime", new["total"], "₹75k std deduction", CUR),
            f.card("Tax — old regime", old["total"], "with deductions", CUR),
            f.card("Saving", saving, "{} regime wins".format(better), CUR),
            f.card("Break-even deductions",
                   max((old["base"] + old["surcharge"] - new["after_rebate"] - new["surcharge"]), 0) / 0.30
                   if old["taxable"] > 1000000 else 0,
                   "approx. deductions needed to favour old", CUR),
        ],
        "stats": [
            f.stat("Recommended regime", "New" if better == "new" else "Old", "lower tax"),
            f.stat("New regime taxable", _m(new["taxable"]), "no most deductions"),
            f.stat("Old regime taxable", _m(old["taxable"]), "after deductions"),
        ],
        "chart": f.chart("bar", ["Old regime", "New regime"],
                         [{"label": "Total tax", "data": [round(old["total"]), round(new["total"])]}], True),
        "tables": {"compare": f.table(["Particulars", "New regime", "Old regime"], rows,
                                      "Old vs new regime side by side")},
    }


# --------------------------------------------------------------------------- #
# 10. Tax deadline checker
# --------------------------------------------------------------------------- #
ANNUAL_DEADLINES = [
    ((6, 15), "Advance tax — 1st instalment (15%)", "Sec 208 / 234C"),
    ((7, 31), "ITR filing — non-audit individuals & HUF", "Sec 139(1)"),
    ((7, 31), "TDS/TCS return — Q1 (Apr–Jun)", "Form 24Q / 26Q / 27Q"),
    ((9, 15), "Advance tax — 2nd instalment (45%)", "Sec 234C"),
    ((9, 30), "Tax audit report", "Sec 44AB"),
    ((10, 31), "ITR filing — audit cases", "Sec 139(1)"),
    ((10, 31), "TDS/TCS return — Q2 (Jul–Sep)", "Form 24Q / 26Q / 27Q"),
    ((11, 30), "ITR filing — transfer pricing cases", "Sec 139(1)"),
    ((12, 15), "Advance tax — 3rd instalment (75%)", "Sec 234C"),
    ((12, 31), "Belated / revised ITR", "Sec 139(4) / 139(5)"),
    ((1, 31), "TDS/TCS return — Q3 (Oct–Dec)", "Form 24Q / 26Q / 27Q"),
    ((3, 15), "Advance tax — 4th instalment (100%)", "Sec 234C"),
    ((5, 31), "TDS/TCS return — Q4 (Jan–Mar)", "Form 24Q / 26Q / 27Q"),
]


def deadline_checker(inputs, schema):
    raw = inputs.get("as_on") or ""
    try:
        base = datetime.strptime(str(raw)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        base = date.today()

    horizon = base + timedelta(days=365)
    items = []

    for y in (base.year - 1, base.year, base.year + 1):
        for (mo, dy), title, ref in ANNUAL_DEADLINES:
            try:
                d = date(y, mo, dy)
            except ValueError:
                continue
            if base <= d <= horizon:
                items.append((d, title, ref))

    # GST monthly returns for the next 4 months
    for k in range(0, 4):
        m = base.month + k
        yy = base.year + (m - 1) // 12
        mm = (m - 1) % 12 + 1
        for day, title, ref in ((11, "GSTR-1 (outward supplies)", "GST"),
                                (20, "GSTR-3B (monthly return)", "GST")):
            try:
                d = date(yy, mm, day)
            except ValueError:
                continue
            if base <= d <= horizon:
                items.append((d, title, ref))

    items.sort(key=lambda x: (x[0], x[1]))
    rows = [[d.strftime("%d %b %Y"), "{} day(s)".format((d - base).days), title, ref]
            for d, title, ref in items[:24]]

    nxt = items[0] if items else None
    return {
        "summary": f.summary("Next compliance deadline",
                             nxt[0].strftime("%d %b %Y") if nxt else "—",
                             nxt[1] if nxt else "no deadlines in the next year", CUR, "text"),
        "cards": [
            f.card("As on", base.strftime("%d %b %Y"), "reference date", CUR, "text"),
            f.card("Days to next deadline", "{}".format((nxt[0] - base).days) if nxt else "—",
                   nxt[1] if nxt else "", CUR, "text"),
            f.card("Deadlines in next 12 months", f.int_(len(items)), "annual + monthly", CUR, "int"),
            f.card("Reminders", "Stay ahead", "file on or before the due date", CUR, "text"),
        ],
        "stats": [
            f.stat("Advance tax dates", "15 Jun · 15 Sep · 15 Dec · 15 Mar", "Sec 208"),
            f.stat("GST returns", "11th & 20th of every month", "GSTR-1 / 3B"),
            f.stat("ITR (non-audit)", "31 July", "Sec 139(1)"),
        ],
        "tables": {"deadlines": f.table(["Due date", "Days away", "Compliance", "Reference"],
                                        rows, "Upcoming compliance deadlines")},
    }


# --------------------------------------------------------------------------- #
ENGINES = {
    "income-tax": income_tax,
    "hra": hra_exemption,
    "advance-tax": advance_tax,
    "presumptive": presumptive_tax,
    "fo-tax-audit": fo_tax_audit,
    "gst": gst,
    "capital-gains": capital_gains,
    "huf-tax": huf_tax,
    "regime-compare": regime_compare,
    "deadline-checker": deadline_checker,
}


SCHEMAS = [
    {
        "slug": "income-tax-calculator", "engine": "income-tax", "category": "ca-tax",
        "currency": "INR",
        "title": "Income Tax Calculator FY 2025-26 (Old vs New Regime)",
        "h1": "Income Tax Calculator",
        "description": "Compute income tax under the new and old regimes with standard deduction, "
                       "Chapter VI-A deductions, 87A rebate and 4% cess. See a slab-wise table and old-vs-new comparison.",
        "keywords": "income tax calculator, new regime, old regime, 87a rebate, tax slabs, AY 2025-26, fy 2025-26",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["New regime FY 2024-25 / 2025-26 slabs", "Standard deduction ₹75,000 (new) / ₹50,000 (old)",
                       "Section 87A rebate and 4% cess", "Slab-wise table and old-vs-new comparison"],
        "inputs": [
            {"id": "salary", "label": "Gross salary / annual income", "type": "number", "default": 1200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "other_income", "label": "Other income (interest, rent, etc.)", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 10000000, "step": 10000},
            {"id": "regime", "label": "Tax regime", "type": "radio", "default": "new",
             "options": [{"value": "new", "label": "New regime"}, {"value": "old", "label": "Old regime"}, {"value": "both", "label": "Compare both"}]},
            {"id": "age", "label": "Age group", "type": "radio", "default": "below60",
             "options": [{"value": "below60", "label": "Below 60"}, {"value": "60to80", "label": "60 to 80"}, {"value": "above80", "label": "Above 80"}]},
            {"id": "is_salaried", "label": "Salaried (claim standard deduction)", "type": "checkbox", "default": True},
            {"id": "deduction_80c", "label": "80C (EPF, ELSS, LIC…)", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 150000, "step": 5000},
            {"id": "deduction_80d", "label": "80D (health insurance)", "type": "number", "default": 25000, "unit": "currency", "min": 0, "max": 100000, "step": 5000},
            {"id": "nps_80ccd1b", "label": "80CCD(1B) NPS", "type": "number", "default": 50000, "unit": "currency", "min": 0, "max": 50000, "step": 5000},
            {"id": "home_loan_interest", "label": "Home loan interest u/s 24(b)", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 200000, "step": 10000},
            {"id": "professional_tax", "label": "Professional tax", "type": "number", "default": 2500, "unit": "currency", "min": 0, "max": 5000, "step": 100},
            {"id": "hra_exemption", "label": "HRA exemption (if any)", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 1000000, "step": 10000, "help": "Use the HRA calculator to estimate this. Allowed only in the old regime."},
        ],
        "related": ["tax-regime-comparison-simulator", "hra-exemption-calculator", "advance-tax-calculator", "huf-tax-calculator"],
        "content": {
            "how_it_works": [
                "Taxable income is gross income less the standard deduction (₹75,000 under the new regime, ₹50,000 under the old) and, for the old regime, Chapter VI-A deductions such as 80C, 80D, NPS and home-loan interest.",
                "The new regime slabs for FY 2024-25 / 2025-26 are 0–3L nil, 3–7L 5%, 7–10L 10%, 10–12L 15%, 12–15L 20% and above 15L 30%. The old regime uses 0–2.5L nil, 2.5–5L 5%, 5–10L 20% and above 10L 30% (with a higher basic exemption for seniors).",
                "A rebate under section 87A makes tax nil up to ₹7,00,000 of taxable income in the new regime (up to ₹5,00,000 in the old), then surcharge and a 4% health & education cess apply.",
            ],
            "formula": "Tax = Slab tax − 87A rebate + Surcharge; then add 4% cess.",
            "how_to": [
                "Enter your gross salary or total annual income.",
                "If you are salaried, keep the standard deduction switched on.",
                "Choose a regime, or select “Compare both” to see which is cheaper.",
                "Add deductions you actually claim to test the old regime.",
            ],
            "faq": [
                {"q": "Which regime is better for me?", "a": "The new regime usually wins when deductions are low because of the higher basic exemption and ₹75,000 standard deduction. The old regime can win when 80C, 80D, NPS and home-loan interest together are large. Compare both above."},
                {"q": "What is the standard deduction for salaried people?", "a": "₹75,000 under the new regime and ₹50,000 under the old regime for FY 2024-25 onwards."},
                {"q": "How does the 87A rebate work?", "a": "If taxable income does not exceed ₹7,00,000 (new regime) or ₹5,00,000 (old regime), the tax payable is rebated up to ₹25,000 or ₹12,500 respectively, making it nil."},
            ],
        },
    },
    {
        "slug": "hra-exemption-calculator", "engine": "hra", "category": "ca-tax",
        "currency": "INR",
        "title": "HRA Exemption Calculator (Section 10(13A))",
        "h1": "HRA Exemption Calculator",
        "description": "Find the exempt portion of your House Rent Allowance as the least of actual HRA, rent minus 10% of basic and 50% (metro) or 40% (non-metro) of basic.",
        "keywords": "hra calculator, house rent allowance, section 10(13a), metro 50%, rent exemption",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Least-of-three HRA rule", "50% metro / 40% non-metro", "Taxable and exempt split"],
        "inputs": [
            {"id": "basic_da", "label": "Basic salary + DA (annual)", "type": "number", "default": 600000, "unit": "currency", "min": 0, "max": 50000000, "step": 10000, "slider": True},
            {"id": "hra_received", "label": "HRA received (annual)", "type": "number", "default": 300000, "unit": "currency", "min": 0, "max": 10000000, "step": 10000, "slider": True},
            {"id": "rent_paid", "label": "Rent paid (annual)", "type": "number", "default": 240000, "unit": "currency", "min": 0, "max": 10000000, "step": 10000, "slider": True},
            {"id": "metro", "label": "Metro city (Delhi, Mumbai, Kolkata, Chennai)", "type": "checkbox", "default": True},
        ],
        "related": ["income-tax-calculator", "tax-regime-comparison-simulator"],
        "content": {
            "how_it_works": ["HRA exemption is the least of: (1) actual HRA received, (2) rent paid minus 10% of basic + DA, and (3) 50% of basic + DA in a metro city or 40% otherwise.",
                             "The balance HRA is taxable and added back to your income."],
            "formula": "Exemption = min( HRA received, Rent − 10% × Basic+DA, 50%/40% × Basic+DA )",
            "faq": [
                {"q": "Can I claim HRA in the new regime?", "a": "No. The HRA exemption under section 10(13A) is available only in the old regime."},
                {"q": "Which cities are metro for HRA?", "a": "Delhi, Mumbai, Kolkata and Chennai are treated as metro cities for the 50% limit."},
            ],
        },
    },
    {
        "slug": "advance-tax-calculator", "engine": "advance-tax", "category": "ca-tax",
        "currency": "INR",
        "title": "Advance Tax Calculator with 234B & 234C Interest",
        "h1": "Advance Tax Calculator",
        "description": "Plan quarterly advance tax instalments (15/45/75/100%) and estimate interest under sections 234B and 234C for short payment or deferment.",
        "keywords": "advance tax calculator, 234b, 234c interest, quarterly instalments, 15 45 75 100",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Quarterly 15/45/75/100% schedule", "Interest under 234C for each instalment", "Interest under 234B for short payment"],
        "inputs": [
            {"id": "tax_liability", "label": "Estimated total tax liability", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True, "help": "Tax on estimated income for the year, before TDS."},
            {"id": "tds", "label": "TDS / TCS already deducted", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "q1", "label": "Advance tax paid by 15 Jun", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "q2", "label": "Advance tax paid by 15 Sep", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "q3", "label": "Advance tax paid by 15 Dec", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "q4", "label": "Advance tax paid by 15 Mar", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "b_months", "label": "234B delay (months, 1% each)", "type": "number", "default": 0, "unit": "months", "min": 0, "max": 12, "step": 1, "help": "Leave 0 if tax is paid by the due date."},
        ],
        "related": ["income-tax-calculator", "presumptive-tax-calculator", "tax-deadline-checker"],
        "content": {
            "how_it_works": ["Advance tax is payable in four instalments: 15% by 15 June, 45% by 15 September, 75% by 15 December and 100% by 15 March.",
                             "For interest under section 234C, safe-harbour limits of 12%, 36%, 75% and 100% are used. Shortfall in each instalment attracts 1% simple interest per month for 3 months (1 month for the last instalment).",
                             "Section 234B interest applies if total advance tax paid is less than 90% of the assessed tax, at 1% per month from 1 April of the assessment year."],
            "formula": "234C interest = shortfall × 1% × months (3, 3, 3, 1)",
            "faq": [
                {"q": "Who has to pay advance tax?", "a": "Anyone whose total tax liability for the year is ₹10,000 or more after TDS."},
                {"q": "Can senior citizens skip advance tax?", "a": "Resident seniors without business income and with no TDS on their income can pay the whole tax at filing instead."},
            ],
        },
    },
    {
        "slug": "presumptive-tax-calculator", "engine": "presumptive", "category": "ca-tax",
        "currency": "INR",
        "title": "Presumptive Taxation Calculator (44AD & 44ADA)",
        "h1": "Presumptive Taxation Calculator",
        "description": "Compute deemed income under section 44AD (8%, or 6% on digital receipts) for business and 44ADA (50%) for professionals, and the tax payable.",
        "keywords": "44ad calculator, 44ada, presumptive taxation, deemed profit, 6% 8% turnover",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["44AD: 8% / 6% of turnover", "44ADA: 50% of gross receipts", "Turnover eligibility check"],
        "inputs": [
            {"id": "section", "label": "Section", "type": "radio", "default": "44AD",
             "options": [{"value": "44AD", "label": "44AD — Business"}, {"value": "44ADA", "label": "44ADA — Profession"}]},
            {"id": "turnover", "label": "Turnover / gross receipts", "type": "number", "default": 1000000, "unit": "currency", "min": 0, "max": 100000000, "step": 50000, "slider": True},
            {"id": "digital_share", "label": "Digital receipts share (for 6% rate)", "type": "number", "default": 80, "unit": "percent", "min": 0, "max": 100, "step": 5},
            {"id": "regime", "label": "Tax regime", "type": "radio", "default": "new",
             "options": [{"value": "new", "label": "New regime"}, {"value": "old", "label": "Old regime"}]},
        ],
        "related": ["income-tax-calculator", "fo-tax-audit-calculator", "advance-tax-calculator"],
        "content": {
            "how_it_works": ["Under section 44AD an eligible business can declare profit at 8% of turnover, reduced to 6% for receipts through banking channels or digital modes.",
                             "Under section 44ADA a specified professional can declare 50% of gross receipts as income.",
                             "The deemed profit is taxed at the applicable slab rates of the chosen regime."],
            "formula": "44AD profit = 8% × cash turnover + 6% × digital turnover;  44ADA profit = 50% × receipts",
            "faq": [
                {"q": "What is the turnover limit for 44AD?", "a": "₹2 crore, raised to ₹3 crore if cash receipts do not exceed 5% of turnover."},
                {"q": "Can I opt out of presumptive taxation?", "a": "Yes, but if you opt out you generally cannot return to it for five years."},
            ],
        },
    },
    {
        "slug": "fo-tax-audit-calculator", "engine": "fo-tax-audit", "category": "ca-tax",
        "currency": "INR",
        "title": "F&O Turnover & Tax Audit Calculator (44AB)",
        "h1": "F&O Turnover & Tax Audit Calculator",
        "description": "Calculate F&O turnover using the ICAI method, check the section 44AB tax-audit threshold and compute tax on net F&O profit.",
        "keywords": "f&o turnover calculator, tax audit 44ab, options premium, futures profit loss, derivatives",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["ICAI turnover = absolute P&L + option premium", "44AB threshold ₹10 crore (digital)", "Tax on net F&O profit"],
        "inputs": [
            {"id": "futures_pl", "label": "Futures profit / (loss)", "type": "number", "default": 100000, "unit": "currency", "min": -100000000, "max": 100000000, "step": 10000},
            {"id": "options_pl", "label": "Options profit / (loss)", "type": "number", "default": 50000, "unit": "currency", "min": -100000000, "max": 100000000, "step": 10000},
            {"id": "premium", "label": "Premium on sale of options", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "other_income", "label": "Other business income", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "regime", "label": "Tax regime", "type": "radio", "default": "new",
             "options": [{"value": "new", "label": "New regime"}, {"value": "old", "label": "Old regime"}]},
        ],
        "related": ["presumptive-tax-calculator", "capital-gains-tax-calculator", "income-tax-calculator"],
        "content": {
            "how_it_works": ["As per ICAI guidance, F&O turnover is the sum of the absolute values of profits and losses, plus any premium received on the sale of options.",
                             "F&O income is non-speculative business income. The tax-audit threshold under section 44AB is ₹1 crore, increased to ₹10 crore where digital receipts are at least 95% — which is normally true for exchange-traded derivatives.",
                             "Losses can be carried forward for 8 years if the return is filed on time."],
            "formula": "Turnover = |Futures P/L| + |Options P/L| + Option sale premium",
            "faq": [
                {"q": "Is F&O income speculative?", "a": "No. Income from derivatives on recognised stock exchanges is treated as non-speculative business income and can be set off against other non-speculative business income."},
                {"q": "When is a tax audit required for F&O?", "a": "Generally when turnover exceeds ₹10 crore, or ₹1 crore without the digital-receipts relaxation."},
            ],
        },
    },
    {
        "slug": "gst-calculator", "engine": "gst", "category": "ca-tax",
        "currency": "INR",
        "title": "GST Calculator (Inclusive & Exclusive, CGST/SGST/IGST)",
        "h1": "GST Calculator",
        "description": "Add or remove GST at 0/5/12/18/28%, and split it into CGST and SGST for intra-state supply or IGST for inter-state supply.",
        "keywords": "gst calculator, inclusive gst, exclusive gst, cgst sgst igst, 18 percent gst",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Inclusive & exclusive modes", "CGST + SGST for intra-state", "IGST for inter-state"],
        "inputs": [
            {"id": "amount", "label": "Amount", "type": "number", "default": 100000, "unit": "currency", "min": 0, "max": 100000000, "step": 1000, "slider": True},
            {"id": "rate", "label": "GST rate", "type": "select", "default": 18,
             "options": [{"value": 0, "label": "0%"}, {"value": 5, "label": "5%"}, {"value": 12, "label": "12%"}, {"value": 18, "label": "18%"}, {"value": 28, "label": "28%"}]},
            {"id": "mode", "label": "Amount is", "type": "radio", "default": "exclusive",
             "options": [{"value": "exclusive", "label": "Exclusive of GST"}, {"value": "inclusive", "label": "Inclusive of GST"}]},
            {"id": "supply", "label": "Supply type", "type": "radio", "default": "intra",
             "options": [{"value": "intra", "label": "Intra-state (CGST+SGST)"}, {"value": "inter", "label": "Inter-state (IGST)"}]},
        ],
        "related": ["income-tax-calculator", "capital-gains-tax-calculator"],
        "content": {
            "how_it_works": ["GST is added to the taxable value (exclusive mode) or backed out of the invoice value (inclusive mode) using value = invoice ÷ (1 + rate).",
                             "Intra-state supplies split the tax equally into CGST and SGST; inter-state supplies levy a single IGST at the full rate."],
            "formula": "Exclusive: GST = value × rate.  Inclusive: value = total ÷ (1 + rate)",
            "faq": [
                {"q": "What is the difference between CGST/SGST and IGST?", "a": "For a sale within a state, GST is split equally into CGST (central) and SGST (state). For a sale between states, a single IGST is charged."},
                {"q": "How do I remove GST from an inclusive price?", "a": "Divide the inclusive amount by 1 plus the GST rate. For 18%, divide by 1.18."},
            ],
        },
    },
    {
        "slug": "capital-gains-tax-calculator", "engine": "capital-gains", "category": "ca-tax",
        "currency": "INR",
        "title": "Capital Gains Tax Calculator (Equity, Property, Gold, Debt)",
        "h1": "Capital Gains Tax Calculator",
        "description": "Estimate short-term and long-term capital gains tax on equity (20% / 12.5%), property, gold and debt, including the ₹1.25 lakh LTCG exemption and property indexation.",
        "keywords": "capital gains calculator, stcg, ltcg, 12.5%, 20%, indexation, equity property gold",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Equity STCG 20% / LTCG 12.5% over ₹1.25 lakh", "Property with and without indexation", "Holding-period based classification"],
        "inputs": [
            {"id": "asset", "label": "Asset type", "type": "select", "default": "equity",
             "options": [{"value": "equity", "label": "Equity shares / equity mutual funds"},
                         {"value": "property", "label": "Real estate / property"},
                         {"value": "gold", "label": "Gold / jewellery"},
                         {"value": "debt", "label": "Debt funds / other"}]},
            {"id": "purchase", "label": "Purchase cost", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "sale", "label": "Sale value", "type": "number", "default": 800000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "holding_months", "label": "Holding period (months)", "type": "number", "default": 30, "unit": "months", "min": 0, "max": 400, "step": 1, "slider": True},
            {"id": "slab_rate", "label": "Your slab rate (for STCG at slab)", "type": "number", "default": 30, "unit": "percent", "min": 0, "max": 42, "step": 1},
            {"id": "cii_purchase", "label": "CII — year of purchase", "type": "number", "default": 1, "unit": "", "min": 1, "max": 400, "step": 1, "help": "Cost Inflation Index; used only for property indexation."},
            {"id": "cii_sale", "label": "CII — year of sale", "type": "number", "default": 1, "unit": "", "min": 1, "max": 400, "step": 1},
        ],
        "related": ["income-tax-calculator", "fo-tax-audit-calculator", "gst-calculator"],
        "content": {
            "how_it_works": ["Gains on equity shares and equity mutual funds held over 12 months are long-term, taxed at 12.5% above the ₹1.25 lakh annual exemption; short-term gains are taxed at 20%.",
                             "For property held over 24 months, the tax is the lower of 12.5% without indexation or 20% with indexation; shorter holdings are taxed at your slab rate.",
                             "Gold held over 24 months attracts 12.5% LTCG. Debt funds are generally taxed at your slab rate."],
            "formula": "Gain = Sale − Cost;   Equity LTCG tax = 12.5% × (Gain − ₹1,25,000)",
            "faq": [
                {"q": "What is the LTCG exemption on equity?", "a": "The first ₹1.25 lakh of long-term capital gains on equity shares and equity mutual funds in a financial year is exempt under section 112A."},
                {"q": "Can I choose indexation on property?", "a": "For property acquired before 23 July 2024, you can choose between 20% with indexation and 12.5% without indexation, whichever is lower."},
            ],
        },
    },
    {
        "slug": "huf-tax-calculator", "engine": "huf-tax", "category": "ca-tax",
        "currency": "INR",
        "title": "HUF Tax Calculator (with Basic Exemption Splitting)",
        "h1": "HUF Tax Calculator",
        "description": "Compute tax payable by a Hindu Undivided Family and see how splitting income among the HUF and its members uses multiple basic exemptions to reduce tax.",
        "keywords": "huf tax calculator, hindu undivided family, basic exemption, income splitting",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["HUF as a separate assessee", "Its own basic exemption", "Compare with splitting among members"],
        "inputs": [
            {"id": "huf_income", "label": "HUF income", "type": "number", "default": 1200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "other_income", "label": "Other income", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 10000000, "step": 10000},
            {"id": "deductions", "label": "Deductions (80C, 80D…)", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 500000, "step": 5000},
            {"id": "members", "label": "Members to split with", "type": "number", "default": 2, "unit": "members", "min": 0, "max": 6, "step": 1},
            {"id": "regime", "label": "Tax regime", "type": "radio", "default": "old",
             "options": [{"value": "old", "label": "Old regime"}, {"value": "new", "label": "New regime"}]},
        ],
        "related": ["income-tax-calculator", "tax-regime-comparison-simulator", "presumptive-tax-calculator"],
        "content": {
            "how_it_works": ["A HUF is a separate taxpayer with its own basic exemption limit, independent of its members.",
                             "Families can pay reasonable remuneration or interest to members, so that income is taxed in the members' hands, each with their own basic exemption and 87A rebate.",
                             "The calculator shows tax if the HUF is assessed alone and compares it with an equal split among the HUF and its members."],
            "formula": "Tax saved = Tax(HUF alone) − [Tax(HUF share) + Σ Tax(member share)]",
            "faq": [
                {"q": "Does a HUF get the 87A rebate?", "a": "No. The section 87A rebate is available only to resident individuals, not to a HUF."},
                {"q": "Can HUF income be split legally?", "a": "Yes, through genuine remuneration or interest payments to members. The payments must be reasonable and actually paid."},
            ],
        },
    },
    {
        "slug": "tax-regime-comparison-simulator", "engine": "regime-compare", "category": "ca-tax",
        "currency": "INR",
        "title": "Old vs New Tax Regime Comparison Simulator",
        "h1": "Tax Regime Comparison Simulator",
        "description": "Put the old and new tax regimes side by side, enter your deductions, and find out which regime saves you more tax.",
        "keywords": "tax regime comparison, old vs new regime, which regime is better, tax saving",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Old vs new side by side", "Shows the exact saving", "Break-even deductions"],
        "inputs": [
            {"id": "gross_income", "label": "Gross salary / income", "type": "number", "default": 1500000, "unit": "currency", "min": 0, "max": 100000000, "step": 25000, "slider": True},
            {"id": "other_income", "label": "Other income", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 10000000, "step": 10000},
            {"id": "is_salaried", "label": "Salaried (standard deduction)", "type": "checkbox", "default": True},
            {"id": "deduction_80c", "label": "80C investments", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 150000, "step": 5000},
            {"id": "deduction_80d", "label": "80D health insurance", "type": "number", "default": 25000, "unit": "currency", "min": 0, "max": 100000, "step": 5000},
            {"id": "nps_80ccd1b", "label": "80CCD(1B) NPS", "type": "number", "default": 50000, "unit": "currency", "min": 0, "max": 50000, "step": 5000},
            {"id": "home_loan_interest", "label": "Home loan interest u/s 24(b)", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 200000, "step": 10000},
            {"id": "hra_exemption", "label": "HRA exemption", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 1000000, "step": 10000},
            {"id": "age", "label": "Age group", "type": "radio", "default": "below60",
             "options": [{"value": "below60", "label": "Below 60"}, {"value": "60to80", "label": "60 to 80"}, {"value": "above80", "label": "Above 80"}]},
        ],
        "related": ["income-tax-calculator", "hra-exemption-calculator", "huf-tax-calculator"],
        "content": {
            "how_it_works": ["Both regimes are computed on the same income. The old regime allows the standard deduction of ₹50,000 plus Chapter VI-A deductions; the new regime gives a ₹75,000 standard deduction but disallows most deductions.",
                             "The simulator reports the total tax under each regime and the amount you save by choosing the cheaper one."],
            "formula": "Saving = |Tax(old) − Tax(new)|",
            "faq": [
                {"q": "Can I switch regimes every year?", "a": "Salaried taxpayers without business income can choose each year. Those with business income have restrictions on switching back."},
                {"q": "Which deductions survive in the new regime?", "a": "Only a few, such as the standard deduction and employer NPS contribution under 80CCD(2). Most 80C/80D deductions do not apply."},
            ],
        },
    },
    {
        "slug": "tax-deadline-checker", "engine": "deadline-checker", "category": "ca-tax",
        "currency": "INR",
        "title": "Tax Deadline Checker & Compliance Calendar",
        "h1": "Tax Deadline Checker",
        "description": "Enter a date to see the upcoming income-tax, TDS and GST compliance deadlines for the next 12 months, with days remaining and the relevant section.",
        "keywords": "tax deadline calculator, compliance calendar, itr due date, gst due date, advance tax dates",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["ITR, TDS and GST deadlines", "Days remaining for each", "Advance tax instalment dates"],
        "inputs": [
            {"id": "as_on", "label": "Check deadlines from", "type": "date", "default": "2026-04-01"},
        ],
        "related": ["advance-tax-calculator", "income-tax-calculator", "gst-calculator"],
        "content": {
            "how_it_works": ["The checker lists the recurring statutory due dates for income tax, TDS/TCS returns and GST returns that fall in the next 12 months from the date you enter.",
                             "Fixed annual dates such as 31 July for non-audit ITR and 15 June/15 September/15 December/15 March for advance tax are combined with the monthly GSTR-1 (11th) and GSTR-3B (20th) dates."],
            "formula": "Days remaining = Due date − As-on date",
            "how_to": [
                "Pick the date you want to check from (defaults to the start of the financial year).",
                "Read the table in date order to plan filings.",
                "Use the advance tax calculator to work out each instalment.",
            ],
            "faq": [
                {"q": "When is the ITR due date for individuals?", "a": "31 July of the assessment year for non-audit individuals and HUFs; 31 October for audit cases."},
                {"q": "What are the advance tax due dates?", "a": "15 June, 15 September, 15 December and 15 March."},
            ],
        },
    },
]
