"""Loans & Banking calculators.

EMI, FD/RD, rent-vs-buy, prepayment, eligibility, credit cards, credit score,
stamp duty, carpet area, rental yield, repo-rate impact, home-loan tax benefit
and property capital gains.
"""
import math

from ..engine import format as f
from ..engine.finance import emi, amortization, fv_lumpsum, future_cost, real_value

MONTHS = 12

# Assumed Cost Inflation Index (base 2001-02 = 100). Used by capital-gains
# indexation; values track the notified CII series closely enough for estimates.
CII = {
    "2001-02": 100, "2002-03": 105, "2003-04": 109, "2004-05": 113,
    "2005-06": 117, "2006-07": 122, "2007-08": 129, "2008-09": 137,
    "2009-10": 148, "2010-11": 167, "2011-12": 184, "2012-13": 200,
    "2013-14": 220, "2014-15": 240, "2015-16": 254, "2016-17": 264,
    "2017-18": 272, "2018-19": 280, "2019-20": 289, "2020-21": 301,
    "2021-22": 317, "2022-23": 331, "2023-24": 348, "2024-25": 363,
    "2025-26": 376,
}

# State-wise stamp duty & registration (headline percentages). "female" is the
# percentage-point concession some states give on registration in a woman's name.
STAMP_DUTY = {
    "maharashtra": {"label": "Maharashtra", "stamp": 6.0, "reg": 1.0, "female": 0.0},
    "delhi": {"label": "Delhi", "stamp": 6.0, "reg": 1.0, "female": 2.0},
    "karnataka": {"label": "Karnataka", "stamp": 5.0, "reg": 1.0, "female": 0.0},
    "tamil_nadu": {"label": "Tamil Nadu", "stamp": 7.0, "reg": 4.0, "female": 0.0},
    "uttar_pradesh": {"label": "Uttar Pradesh", "stamp": 7.0, "reg": 1.0, "female": 0.0},
    "haryana": {"label": "Haryana", "stamp": 7.0, "reg": 1.0, "female": 0.0},
    "gujarat": {"label": "Gujarat", "stamp": 4.9, "reg": 1.0, "female": 0.0},
    "rajasthan": {"label": "Rajasthan", "stamp": 6.0, "reg": 1.0, "female": 0.0},
    "west_bengal": {"label": "West Bengal", "stamp": 6.0, "reg": 1.0, "female": 0.0},
    "telangana": {"label": "Telangana", "stamp": 6.0, "reg": 0.5, "female": 0.0},
    "kerala": {"label": "Kerala", "stamp": 8.0, "reg": 2.0, "female": 0.0},
    "punjab": {"label": "Punjab", "stamp": 7.0, "reg": 1.0, "female": 0.0},
    "madhya_pradesh": {"label": "Madhya Pradesh", "stamp": 7.5, "reg": 3.0, "female": 0.0},
}


def _year_options(start=2001, end=2025):
    out = []
    for y in range(start, end + 1):
        label = "{}-{}".format(y, str(y + 1)[2:])
        out.append({"value": label, "label": label})
    return out


def _yearly_rows(amort, per_year=12):
    """Aggregate a month-wise amortization schedule into calendar years."""
    rows = []
    n = len(amort)
    for start in range(0, n, per_year):
        chunk = amort[start:start + per_year]
        rows.append({
            "year": start // per_year + 1,
            "opening": chunk[0]["opening"],
            "principal": sum(x["principal"] for x in chunk),
            "interest": sum(x["interest"] for x in chunk),
            "total": sum(x["payment"] for x in chunk),
            "closing": chunk[-1]["closing"],
        })
    return rows


# --------------------------------------------------------------------------- #
# EMI (home / car / personal loans)
# --------------------------------------------------------------------------- #
def emi_calc(inputs, schema):
    cur = schema.get("currency", "INR")
    P = f.numval(inputs.get("amount"), 0)
    rate = f.numval(inputs.get("rate"), 8.5)
    years = f.numval(inputs.get("years"), 20)
    months = max(int(round(years * MONTHS)), 1)

    monthly = emi(P, rate, months)
    total = monthly * months
    interest = total - P
    amort = amortization(P, rate, months)
    yrows = _yearly_rows(amort)

    bal_data = [round(r["closing"]) for r in yrows]
    cum = 0.0
    int_data = []
    for r in yrows:
        cum += r["interest"]
        int_data.append(round(cum))

    table_rows = [[str(r["year"]), f.money(r["opening"], 0, cur), f.money(r["principal"], 0, cur),
                   f.money(r["interest"], 0, cur), f.money(r["total"], 0, cur), f.money(r["closing"], 0, cur)]
                  for r in yrows]
    monthly_rows = [[str(r["period"]), f.money(r["opening"], 0, cur), f.money(r["payment"], 0, cur),
                     f.money(r["interest"], 0, cur), f.money(r["principal"], 0, cur), f.money(r["closing"], 0, cur)]
                    for r in amort]

    return {
        "summary": f.summary("Monthly EMI", monthly,
                             "{} at {}% for {} years".format(f.short(P, cur), f.num(rate, 2), f.int_(years)), cur),
        "cards": [
            f.card("Loan amount", P, "", cur),
            f.card("Monthly EMI", monthly, "", cur),
            f.card("Total interest", interest, "", cur),
            f.card("Total payment", total, "principal + interest", cur),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 2), "per year"),
            f.stat("Tenure", "{} months".format(f.int_(months)), "{} years".format(f.int_(years))),
            f.stat("Interest as % of loan", f.pct(interest / P * 100 if P else 0, 1), "over the full tenure"),
        ],
        "chart": f.chart("line", ["Year {}".format(r["year"]) for r in yrows],
                         [{"label": "Outstanding balance", "data": bal_data, "fill": True},
                          {"label": "Cumulative interest", "data": int_data, "dashed": True}], True),
        "tables": {
            "year": f.table(["Year", "Opening balance", "Principal paid", "Interest paid", "Total paid", "Closing balance"],
                            table_rows, "Year-wise schedule"),
            "month": f.table(["Month", "Opening", "EMI", "Interest", "Principal", "Closing"],
                             monthly_rows, "Month-wise amortization"),
        },
        "exportTables": ["year", "month"],
    }


# --------------------------------------------------------------------------- #
# Fixed Deposit
# --------------------------------------------------------------------------- #
def fd_calc(inputs, schema):
    cur = schema.get("currency", "INR")
    P = f.numval(inputs.get("amount"), 100000)
    rate = f.numval(inputs.get("rate"), 7)
    years = max(int(f.numval(inputs.get("years"), 5)), 1)
    comp = str(inputs.get("compounding", "quarterly"))
    n = {"yearly": 1, "half_yearly": 2, "quarterly": 4, "monthly": 12}.get(comp, 4)

    r = rate / 100.0
    maturity = P * ((1 + r / n) ** (n * years))
    interest = maturity - P
    effective = (maturity / P - 1) * 100 if P else 0
    real = real_value(maturity, f.numval(inputs.get("inflation"), 6), years)

    rows = []
    for y in range(1, years + 1):
        v = P * ((1 + r / n) ** (n * y))
        rows.append([str(y), f.money(v, 0, cur), f.money(v - P, 0, cur)])

    return {
        "summary": f.summary("Maturity amount", maturity,
                             "on {} at {}% for {} years".format(f.short(P, cur), f.num(rate, 2), f.int_(years)), cur),
        "cards": [
            f.card("Principal", P, "", cur),
            f.card("Interest earned", interest, "{} compounding".format(comp.replace("_", " ")), cur),
            f.card("Effective annual yield", f.pct(effective, 2), "compounded return", cur, "text"),
            f.card("Value in today's money", real, "at 6% inflation", cur),
        ],
        "stats": [
            f.stat("Compounding", comp.replace("_", " ").title(), "{} times a year".format(n)),
            f.stat("Interest rate", f.pct(rate, 2), "per year"),
        ],
        "chart": f.chart("line", ["Year {}".format(r0[0]) for r0 in rows],
                         [{"label": "Maturity value", "data": [P * ((1 + r / n) ** (n * int(row[0]))) for row in rows], "fill": True}], True),
        "tables": {"year": f.table(["Year", "Value", "Interest"], rows, "Year-wise growth")},
        "exportTables": ["year"],
    }


# --------------------------------------------------------------------------- #
# Recurring Deposit
# --------------------------------------------------------------------------- #
def rd_calc(inputs, schema):
    cur = schema.get("currency", "INR")
    P = f.numval(inputs.get("amount"), 5000)
    rate = f.numval(inputs.get("rate"), 7)
    years = max(int(f.numval(inputs.get("years"), 5)), 1)
    months = years * MONTHS
    r = rate / 100.0
    monthly_factor = (1 + r / 4.0) ** (1.0 / 3.0)  # monthly accrual, quarterly compounding

    bal = 0.0
    year_rows = []
    year_values = []
    for m in range(1, months + 1):
        bal = bal * monthly_factor + P
        if m % 12 == 0:
            deposited = P * m
            year_values.append(round(bal))
            year_rows.append([str(m // 12), f.money(deposited, 0, cur), f.money(bal, 0, cur),
                              f.money(bal - deposited, 0, cur)])

    deposited = P * months
    interest = bal - deposited
    real = real_value(bal, f.numval(inputs.get("inflation"), 6), years)

    return {
        "summary": f.summary("Maturity amount", bal,
                             "depositing {} / month for {} years".format(f.money(P, 0, cur), f.int_(years)), cur),
        "cards": [
            f.card("Monthly deposit", P, "", cur),
            f.card("Total deposited", deposited, "{} installments".format(f.int_(months)), cur),
            f.card("Interest earned", interest, "", cur),
            f.card("Value in today's money", real, "at 6% inflation", cur),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 2), "per year, quarterly compounding"),
            f.stat("Effective annual yield", f.pct((monthly_factor ** 12 - 1) * 100, 2)),
        ],
        "chart": f.chart("line", ["Year {}".format(row[0]) for row in year_rows],
                         [{"label": "Value", "data": year_values, "fill": True}], True),
        "tables": {"year": f.table(["Year", "Deposited", "Value", "Interest"], year_rows, "Year-wise growth")},
        "exportTables": ["year"],
    }


# --------------------------------------------------------------------------- #
# shared rent-vs-buy net-worth projection
# --------------------------------------------------------------------------- #
def _project_buy_rent(price, down_pct, rate, tenure, rent, rent_inc, appr, inv, hold):
    down = price * down_pct / 100.0
    loan = price - down
    months = max(int(round(tenure * MONTHS)), 1)
    monthly = emi(loan, rate, months)
    rl = rate / 100.0 / 12.0
    ri = inv / 100.0 / 12.0

    balance = loan
    prop = price
    rent_amt = rent
    down_inv = down
    surplus_inv = 0.0
    rows = []
    for y in range(1, hold + 1):
        pending = monthly - rent_amt / 12.0
        for _m in range(12):
            if balance > 0:
                interest = balance * rl
                principal = monthly - interest
                if principal > balance:
                    principal = balance
                balance -= principal
            down_inv *= (1 + ri)
            if pending > 0:
                surplus_inv = (surplus_inv + pending) * (1 + ri)
        prop *= (1 + appr / 100.0)
        rent_amt *= (1 + rent_inc / 100.0)
        buy_nw = prop - max(balance, 0)
        rent_nw = down_inv + surplus_inv
        rows.append({"year": y, "buy": buy_nw, "rent": rent_nw, "prop": prop, "balance": max(balance, 0)})
    return monthly, down, rows


def _buy_rent_vm(inputs, schema, simulator=False):
    cur = schema.get("currency", "INR")
    price = f.numval(inputs.get("price"), 8000000)
    down_pct = f.numval(inputs.get("down_payment"), 20)
    rate = f.numval(inputs.get("rate"), 8.5)
    tenure = f.numval(inputs.get("years"), 20)
    rent = f.numval(inputs.get("rent"), 25000)
    rent_inc = f.numval(inputs.get("rent_increase"), 7)
    appr = f.numval(inputs.get("appreciation"), 6)
    inv = f.numval(inputs.get("invest_return"), 10)
    hold = max(int(f.numval(inputs.get("hold_years"), 10)), 1)

    monthly, down, rows = _project_buy_rent(price, down_pct, rate, tenure, rent, rent_inc, appr, inv, hold)
    final = rows[-1]
    advantage = abs(final["buy"] - final["rent"])
    winner = "Buy" if final["buy"] >= final["rent"] else "Rent"

    breakeven = None
    for r in rows:
        if r["buy"] >= r["rent"]:
            breakeven = r["year"]
            break

    table_rows = [[str(r["year"]), f.money(r["buy"], 0, cur), f.money(r["rent"], 0, cur),
                   f.money(r["buy"] - r["rent"], 0, cur)] for r in rows]

    cards = [
        f.card("Buy \u2014 net worth", final["buy"], "property minus loan", cur),
        f.card("Rent \u2014 net worth", final["rent"], "invested down payment + surplus", cur),
        f.card("{} wins by".format(winner), advantage, "after {} years".format(f.int_(hold)), cur),
        f.card("Monthly EMI", monthly, "rent {} / month".format(f.money(rent, 0, cur)), cur),
    ]
    if simulator:
        cards.append(f.card("Break-even", "Year {}".format(breakeven) if breakeven else "Not in period",
                            "", cur, "text"))

    return {
        "summary": f.summary("{} is better after {} years".format(winner, f.int_(hold)), advantage,
                             "Buy {} vs Rent {}".format(f.short(final["buy"], cur), f.short(final["rent"], cur)), cur),
        "cards": cards,
        "stats": [
            f.stat("Down payment", f.money(down, 0, cur), "{}% of price".format(f.num(down_pct, 0))),
            f.stat("Loan amount", f.money(price - down, 0, cur)),
            f.stat("Property value at exit", f.money(final["prop"], 0, cur), "{}% appreciation".format(f.num(appr, 1))),
            f.stat("Loan outstanding at exit", f.money(final["balance"], 0, cur)),
        ],
        "chart": f.chart("line", ["Year {}".format(r["year"]) for r in rows],
                         [{"label": "Buy net worth", "data": [round(r["buy"]) for r in rows], "fill": True},
                          {"label": "Rent net worth", "data": [round(r["rent"]) for r in rows], "dashed": True}], True),
        "tables": {"year": f.table(["Year", "Buy net worth", "Rent net worth", "Difference"], table_rows, "Year-wise net worth")},
        "exportTables": ["year"],
    }


def rent_vs_buy(inputs, schema):
    return _buy_rent_vm(inputs, schema, simulator=False)


def buy_vs_rent(inputs, schema):
    return _buy_rent_vm(inputs, schema, simulator=True)


# --------------------------------------------------------------------------- #
# Prepay vs Invest
# --------------------------------------------------------------------------- #
def prepay_vs_invest(inputs, schema):
    cur = schema.get("currency", "INR")
    P = f.numval(inputs.get("amount"), 3000000)
    rate = f.numval(inputs.get("rate"), 9)
    years = f.numval(inputs.get("years"), 10)
    prepay = f.numval(inputs.get("prepay"), 500000)
    inv = f.numval(inputs.get("invest_return"), 12)
    months = max(int(round(years * MONTHS)), 1)
    r = rate / 100.0 / 12.0

    monthly = emi(P, rate, months)
    original_interest = monthly * months - P
    newP = max(P - prepay, 0)
    if r > 0 and newP > 0 and monthly > newP * r:
        new_months = math.log(monthly / (monthly - newP * r)) / math.log(1 + r)
    elif newP <= 0:
        new_months = 0.0
    else:
        new_months = newP / monthly if monthly else 0.0
    new_interest = monthly * new_months - newP
    interest_saved = original_interest - new_interest
    tenure_reduced = months - new_months

    invest_value = prepay * ((1 + inv / 100.0) ** years)
    invest_gain = invest_value - prepay
    winner = "Prepay" if interest_saved >= invest_gain else "Invest"

    rows = []
    step = max(prepay / 10.0, 1)
    bunch = 0.0
    for k in range(0, 6):
        bunch = prepay * k / 5.0
        np_ = max(P - bunch, 0)
        if r > 0 and np_ > 0 and monthly > np_ * r:
            nm = math.log(monthly / (monthly - np_ * r)) / math.log(1 + r)
        elif np_ <= 0:
            nm = 0.0
        else:
            nm = np_ / monthly if monthly else 0.0
        saved = original_interest - (monthly * nm - np_)
        iv = bunch * ((1 + inv / 100.0) ** years)
        rows.append([f.money(bunch, 0, cur), f.money(saved, 0, cur), f.money(iv - bunch, 0, cur),
                     "Prepay" if saved >= (iv - bunch) else "Invest"])

    return {
        "summary": f.summary("{} gives the higher return".format(winner),
                             max(interest_saved, invest_gain),
                             "Prepay saves {} vs Invest gains {}".format(f.short(interest_saved, cur), f.short(invest_gain, cur)), cur),
        "cards": [
            f.card("Interest saved by prepaying", interest_saved, "guaranteed, tax-free", cur),
            f.card("Investment gains", invest_gain, "at {}% for {} years".format(f.num(inv, 1), f.int_(years)), cur),
            f.card("Tenure reduced by", "{} months".format(f.int_(max(tenure_reduced, 0))), "keeping EMI constant", cur, "text"),
            f.card("EMI", monthly, "unchanged after prepayment", cur),
        ],
        "stats": [
            f.stat("Prepayment amount", f.money(prepay, 0, cur)),
            f.stat("Original interest", f.money(original_interest, 0, cur)),
            f.stat("Interest after prepayment", f.money(max(new_interest, 0), 0, cur)),
        ],
        "chart": f.chart("line", ["Prepay", "Invest"],
                         [{"label": "Benefit", "data": [round(interest_saved), round(invest_gain)], "fill": True}], True),
        "tables": {"scenario": f.table(["Prepayment", "Interest saved", "Investment gain", "Better option"],
                                       rows, "Prepay vs invest by amount")},
        "exportTables": ["scenario"],
    }


# --------------------------------------------------------------------------- #
# Loan eligibility
# --------------------------------------------------------------------------- #
def loan_eligibility(inputs, schema):
    cur = schema.get("currency", "INR")
    income = f.numval(inputs.get("income"), 100000)
    obligations = f.numval(inputs.get("obligations"), 0)
    rate = f.numval(inputs.get("rate"), 8.5)
    years = f.numval(inputs.get("years"), 20)
    foir = f.numval(inputs.get("foir"), 50)
    months = max(int(round(years * MONTHS)), 1)

    max_emi = max(income * foir / 100.0 - obligations, 0)
    r = rate / 100.0 / 12.0
    if r > 0:
        eligible = max_emi * ((1 + r) ** months - 1) / (r * (1 + r) ** months)
    else:
        eligible = max_emi * months

    rows = []
    foir_labels = []
    foir_amounts = []
    for i in range(0, 5):
        fo = min(foir + i * 5, 75)
        e = max(income * fo / 100.0 - obligations, 0)
        if r > 0:
            amt = e * ((1 + r) ** months - 1) / (r * (1 + r) ** months)
        else:
            amt = e * months
        foir_labels.append(f.pct(fo, 0))
        foir_amounts.append(round(amt))
        rows.append([f.pct(fo, 0), f.money(e, 0, cur), f.money(amt, 0, cur)])

    return {
        "summary": f.summary("Eligible loan amount", eligible,
                             "at an EMI of {}".format(f.money(max_emi, 0, cur)), cur),
        "cards": [
            f.card("Maximum EMI", max_emi, "at {}% FOIR".format(f.num(foir, 0)), cur),
            f.card("Eligible loan", eligible, "for {} years".format(f.int_(years)), cur),
            f.card("Annual income", income * 12, "", cur),
            f.card("Existing obligations", obligations, "deducted from capacity", cur),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 2), "per year"),
            f.stat("FOIR", f.pct(foir, 0), "fixed obligation to income ratio"),
        ],
        "chart": f.chart("bar", foir_labels,
                         [{"label": "Eligible loan", "data": foir_amounts, "fill": True}], True),
        "tables": {"foir": f.table(["FOIR", "Max EMI", "Eligible loan"], rows, "Eligibility by FOIR")},
        "exportTables": ["foir"],
    }


# --------------------------------------------------------------------------- #
# Credit card interest (fixed monthly payment)
# --------------------------------------------------------------------------- #
def credit_card_interest(inputs, schema):
    cur = schema.get("currency", "INR")
    bal = f.numval(inputs.get("balance"), 50000)
    apr = f.numval(inputs.get("rate"), 42)
    pay = f.numval(inputs.get("payment"), 5000)
    r = apr / 100.0 / 12.0

    total_interest = 0.0
    months = 0
    never = False
    schedule = []
    chart_labels = []
    chart_data = []
    remaining = bal
    while remaining > 0 and months < 1200:
        interest = remaining * r
        if pay <= interest:
            never = True
            break
        opening = remaining
        payment = min(pay, opening + interest)
        principal = payment - interest
        remaining = max(opening - principal, 0.0)
        total_interest += interest
        months += 1
        if months <= 24 or remaining == 0:
            schedule.append([str(months), f.money(opening, 0, cur),
                             f.money(interest, 0, cur), f.money(principal, 0, cur), f.money(remaining, 0, cur)])
            chart_labels.append(str(months))
            chart_data.append(round(remaining))

    return {
        "summary": f.summary("Time to clear the balance",
                             "Never" if never else "{} months".format(f.int_(months)),
                             "paying {} / month at {}% APR".format(f.money(pay, 0, cur), f.num(apr, 1)), cur, "text"),
        "cards": [
            f.card("Outstanding balance", bal, "", cur),
            f.card("Monthly interest at start", bal * r, "{}% APR".format(f.num(apr, 2)), cur),
            f.card("Total interest", total_interest, "" if never else "over {} months".format(f.int_(months)), cur),
            f.card("Total paid", bal + total_interest, "", cur),
        ],
        "stats": [
            f.stat("Monthly payment", f.money(pay, 0, cur)),
            f.stat("APR", f.pct(apr, 2), "annual percentage rate"),
            f.stat("Monthly rate", f.pct(apr / 12.0, 2)),
        ],
        "chart": f.chart("line", chart_labels,
                         [{"label": "Balance", "data": chart_data, "fill": True}], True),
        "tables": {"month": f.table(["Month", "Opening", "Interest", "Principal", "Balance"], schedule[:24], "Payoff schedule (first 24 months)")},
        "note": "Paying only the minimum keeps you in debt for years. Pay more than the interest each month to clear the balance.",
        "exportTables": ["month"],
    }


# --------------------------------------------------------------------------- #
# Credit card minimum due simulator
# --------------------------------------------------------------------------- #
def credit_card_min_due(inputs, schema):
    cur = schema.get("currency", "INR")
    bal = f.numval(inputs.get("balance"), 50000)
    apr = f.numval(inputs.get("rate"), 42)
    min_pct = f.numval(inputs.get("min_due"), 5)
    min_floor = f.numval(inputs.get("min_amount"), 200)
    r = apr / 100.0 / 12.0

    def simulate(monthly_extra=0.0):
        remaining = bal
        total_interest = 0.0
        months = 0
        while remaining > 0 and months < 1200:
            interest = remaining * r
            due = max(remaining * min_pct / 100.0, min_floor)
            if due > remaining + interest:
                due = remaining + interest
            payment = due + monthly_extra
            principal = payment - interest
            if principal <= 0:
                return None, total_interest, months
            remaining = remaining + interest - payment
            if remaining < 0:
                remaining = 0.0
            total_interest += interest
            months += 1
        return months, total_interest, months

    months, total_interest, _ = simulate()
    never = months is None

    # comparison: pay a fixed 5% of original balance each month
    fixed_pay = max(bal * 0.05, min_floor)
    rem = bal
    fixed_total = 0.0
    fixed_n = 0
    while rem > 0 and fixed_n < 1200:
        interest = rem * r
        if fixed_pay <= interest:
            fixed_n = None
            break
        rem = rem + interest - fixed_pay
        if rem < 0:
            rem = 0.0
        fixed_total += interest
        fixed_n += 1

    return {
        "summary": f.summary("Months to clear paying minimum due",
                             "Never" if never else f.int_(months),
                             "on a balance of {}".format(f.money(bal, 0, cur)), cur, "text"),
        "cards": [
            f.card("Outstanding balance", bal, "", cur),
            f.card("Interest if paying minimum", total_interest, "" if never else "over {} months".format(f.int_(months)), cur),
            f.card("Interest paying a fixed 5%", fixed_total, "" if fixed_n is None else "over {} months".format(f.int_(fixed_n)), cur),
            f.card("Minimum due this month", max(bal * min_pct / 100.0, min_floor), "{}% of balance".format(f.num(min_pct, 1)), cur),
        ],
        "stats": [
            f.stat("APR", f.pct(apr, 2), "annual percentage rate"),
            f.stat("Monthly rate", f.pct(apr / 12.0, 2)),
        ],
        "tables": {"min": f.table(["Scenario", "Months", "Total interest"],
                                  [["Pay minimum due", "Never" if never else f.int_(months), f.money(total_interest, 0, cur)],
                                   ["Pay fixed 5% of balance", "Never" if fixed_n is None else f.int_(fixed_n), f.money(fixed_total, 0, cur)]],
                                  "Minimum due vs fixed payment")},
        "note": "Minimum due is designed to keep the account alive, not to repay it. Always pay more than the monthly interest.",
        "exportTables": ["min"],
    }


# --------------------------------------------------------------------------- #
# Credit score simulator
# --------------------------------------------------------------------------- #
def credit_score(inputs, schema):
    cur = schema.get("currency", "INR")
    on_time = f.numval(inputs.get("on_time"), 95)
    utilization = f.numval(inputs.get("utilization"), 30)
    age = f.numval(inputs.get("age"), 5)
    accounts = f.numval(inputs.get("accounts"), 4)
    inquiries = f.numval(inputs.get("inquiries"), 1)
    mix = str(inputs.get("mix", "good"))

    ph = f.clamp(on_time, 0, 100) / 100.0 * 0.35
    util = f.clamp(100 - utilization, 0, 100) / 100.0 * 0.30
    credit_age = f.clamp(age / 10.0, 0, 1) * 0.15
    mix_val = {"excellent": 1.0, "good": 0.85, "average": 0.6, "poor": 0.3}.get(mix, 0.6)
    diversity = f.clamp(accounts / 4.0, 0.4, 1.0)  # a few well-managed accounts help
    mix_score = mix_val * diversity * 0.10
    inq = f.clamp(1 - inquiries / 10.0, 0, 1) * 0.10

    score = int(round(f.clamp(300 + (ph + util + credit_age + mix_score + inq) * 600, 300, 900)))

    if score >= 800:
        rating = "Excellent"
    elif score >= 750:
        rating = "Good"
    elif score >= 700:
        rating = "Fair"
    elif score >= 650:
        rating = "Poor"
    else:
        rating = "Very Poor"

    factors = [
        ["Payment history", "35%", "{}% on-time".format(f.num(on_time, 0)),
         "Excellent" if on_time >= 98 else "Good" if on_time >= 90 else "Needs work"],
        ["Credit utilisation", "30%", "{}% used".format(f.num(utilization, 0)),
         "Excellent" if utilization <= 30 else "Fair" if utilization <= 50 else "High"],
        ["Credit age", "15%", "{} years".format(f.num(age, 1)),
         "Good" if age >= 5 else "Building"],
        ["Credit mix", "10%", mix.title(), "Good" if mix in ("excellent", "good") else "Fair"],
        ["New enquiries", "10%", "{} in 12 months".format(f.int_(inquiries)),
         "Good" if inquiries <= 2 else "High"],
    ]

    return {
        "summary": f.summary("Simulated credit score", f.int_(score),
                             "{} \u2014 in the 300\u2013900 range".format(rating), cur, "text"),
        "cards": [
            f.card("Score", f.int_(score), rating, cur, "text"),
            f.card("Band", rating, "300 to 900", cur, "text"),
            f.card("On-time payments", f.pct(on_time, 0), "", cur, "text"),
            f.card("Utilisation", f.pct(utilization, 0), "lower is better", cur, "text"),
        ],
        "stats": [
            f.stat("Accounts", f.int_(accounts)),
            f.stat("Credit age", "{} years".format(f.num(age, 1))),
        ],
        "milestones": [
            f.milestone("Fair (700+)", f.int_(700), int(min(100, max(0, (score - 300) / 6.0))), score >= 700),
            f.milestone("Good (750+)", f.int_(750), int(min(100, max(0, (score - 300) / 6.0))), score >= 750),
            f.milestone("Excellent (800+)", f.int_(800), int(min(100, max(0, (score - 300) / 6.0))), score >= 800),
        ],
        "tables": {"factors": f.table(["Factor", "Weight", "Your input", "Rating"], factors, "Score factors")},
        "exportTables": ["factors"],
    }


# --------------------------------------------------------------------------- #
# Stamp duty & registration
# --------------------------------------------------------------------------- #
def stamp_duty(inputs, schema):
    cur = schema.get("currency", "INR")
    value = f.numval(inputs.get("value"), 8000000)
    state = str(inputs.get("state", "maharashtra"))
    gender = str(inputs.get("gender", "male"))
    info = STAMP_DUTY.get(state, STAMP_DUTY["maharashtra"])

    stamp_pct = info["stamp"]
    if gender == "female":
        stamp_pct = max(stamp_pct - info["female"], 0.0)
    reg_pct = info["reg"]

    stamp = value * stamp_pct / 100.0
    reg = value * reg_pct / 100.0
    total = stamp + reg
    total_cost = value + total

    rows = [
        ["Property value", f.money(value, 0, cur)],
        ["Stamp duty ({}%)".format(f.num(stamp_pct, 2)), f.money(stamp, 0, cur)],
        ["Registration ({}%)".format(f.num(reg_pct, 2)), f.money(reg, 0, cur)],
        ["Total charges", f.money(total, 0, cur)],
        ["All-in cost", f.money(total_cost, 0, cur)],
    ]

    all_states = sorted(STAMP_DUTY.items(), key=lambda kv: kv[1]["label"])
    compare = [[v["label"], f.pct(v["stamp"], 2), f.pct(v["reg"], 2),
                f.money(value * (v["stamp"] + v["reg"]) / 100.0, 0, cur)] for _k, v in all_states]

    return {
        "summary": f.summary("Stamp duty + registration", total,
                             "{} in {}".format(f.pct((stamp_pct + reg_pct), 2), info["label"]), cur),
        "cards": [
            f.card("Stamp duty", stamp, "{}% of value".format(f.num(stamp_pct, 2)), cur),
            f.card("Registration fee", reg, "{}% of value".format(f.num(reg_pct, 2)), cur),
            f.card("Total charges", total, "", cur),
            f.card("All-in cost", total_cost, "property + charges", cur),
        ],
        "stats": [
            f.stat("State", info["label"]),
            f.stat("Applicant", gender.title()),
        ],
        "tables": {
            "breakup": f.table(["Item", "Amount"], rows, "Charges breakup"),
            "states": f.table(["State", "Stamp duty", "Registration", "Total on this value"], compare, "Compare states"),
        },
        "exportTables": ["breakup", "states"],
    }


# --------------------------------------------------------------------------- #
# Carpet area (RERA)
# --------------------------------------------------------------------------- #
def carpet_area(inputs, schema):
    cur = schema.get("currency", "INR")
    area = f.numval(inputs.get("area"), 1000)
    mode = str(inputs.get("mode", "super_builtup"))
    loading = f.numval(inputs.get("loading"), 30)
    wall = f.numval(inputs.get("wall"), 10)

    if mode == "carpet":
        carpet = area
    elif mode == "built_up":
        carpet = area / (1 + wall / 100.0)
    else:
        carpet = area / (1 + loading / 100.0)

    built_up = carpet * (1 + wall / 100.0)
    super_built = built_up * (1 + loading / 100.0)

    rows = [
        ["Carpet area (RERA)", "{:.0f} sq ft".format(carpet)],
        ["Built-up area", "{:.0f} sq ft".format(built_up)],
        ["Super built-up area", "{:.0f} sq ft".format(super_built)],
        ["Loading", "{}%".format(f.num(loading, 1))],
        ["Wall thickness allowance", "{}%".format(f.num(wall, 1))],
    ]

    return {
        "summary": f.summary("Carpet area (RERA)", "{:.0f} sq ft".format(carpet),
                             "from {} sq ft super built-up".format(f.num(super_built, 0)), cur, "text"),
        "cards": [
            f.card("Carpet area", "{:.0f}".format(carpet), "sq ft", cur, "text"),
            f.card("Built-up area", "{:.0f}".format(built_up), "sq ft", cur, "text"),
            f.card("Super built-up area", "{:.0f}".format(super_built), "sq ft", cur, "text"),
            f.card("Loading", f.pct(loading, 1), "common-area share", cur, "text"),
        ],
        "stats": [
            f.stat("Carpet as % of super built-up", f.pct(carpet / super_built * 100 if super_built else 0, 1)),
        ],
        "tables": {"breakup": f.table(["Unit", "Area"], rows, "Area breakup")},
        "exportTables": ["breakup"],
    }


# --------------------------------------------------------------------------- #
# Rental yield
# --------------------------------------------------------------------------- #
def rental_yield(inputs, schema):
    cur = schema.get("currency", "INR")
    value = f.numval(inputs.get("value"), 8000000)
    rent = f.numval(inputs.get("rent"), 25000)
    expenses = f.numval(inputs.get("expenses"), 60000)
    vacancy = f.numval(inputs.get("vacancy"), 5)

    annual_rent = rent * 12
    effective = annual_rent * (1 - vacancy / 100.0)
    gross_yield = annual_rent / value * 100 if value else 0
    net_yield = (effective - expenses) / value * 100 if value else 0
    net_income = effective - expenses

    rows = [
        ["Annual rent (at full occupancy)", f.money(annual_rent, 0, cur)],
        ["Vacancy loss ({}%)".format(f.num(vacancy, 1)), f.money(annual_rent * vacancy / 100.0, 0, cur)],
        ["Effective rent", f.money(effective, 0, cur)],
        ["Annual expenses", f.money(expenses, 0, cur)],
        ["Net annual income", f.money(net_income, 0, cur)],
    ]

    return {
        "summary": f.summary("Gross rental yield", f.pct(gross_yield, 2),
                             "net yield {}".format(f.pct(net_yield, 2)), cur, "text"),
        "cards": [
            f.card("Gross yield", f.pct(gross_yield, 2), "annual rent / value", cur, "text"),
            f.card("Net yield", f.pct(net_yield, 2), "after expenses & vacancy", cur, "text"),
            f.card("Annual rent", annual_rent, "", cur),
            f.card("Net annual income", net_income, "", cur),
        ],
        "stats": [
            f.stat("Property value", f.money(value, 0, cur)),
            f.stat("Payback period", "{} years".format(f.num(value / net_income, 1) if net_income > 0 else "\u2014")),
        ],
        "tables": {"breakup": f.table(["Item", "Amount"], rows, "Income breakup")},
        "exportTables": ["breakup"],
    }


# --------------------------------------------------------------------------- #
# Repo-rate impact on EMI
# --------------------------------------------------------------------------- #
def repo_impact(inputs, schema):
    cur = schema.get("currency", "INR")
    P = f.numval(inputs.get("amount"), 5000000)
    rate = f.numval(inputs.get("rate"), 8.5)
    years = f.numval(inputs.get("years"), 20)
    change = f.numval(inputs.get("change"), 0.25)
    months = max(int(round(years * MONTHS)), 1)

    old_emi = emi(P, rate, months)
    new_rate = max(rate + change, 0.1)
    new_emi = emi(P, new_rate, months)
    diff = new_emi - old_emi
    old_total = old_emi * months
    new_total = new_emi * months

    labels = []
    emi_series = []
    for i in range(-4, 5):
        rr = max(rate + i * 0.25, 0.1)
        labels.append("{}%".format(f.num(rr, 2)))
        emi_series.append(round(emi(P, rr, months)))

    return {
        "summary": f.summary("EMI {} by".format("increases" if diff >= 0 else "decreases"), abs(diff),
                             "{} \u2192 {} at {}%".format(f.money(old_emi, 0, cur), f.money(new_emi, 0, cur), f.num(new_rate, 2)), cur),
        "cards": [
            f.card("EMI before", old_emi, "at {}%".format(f.num(rate, 2)), cur),
            f.card("EMI after", new_emi, "at {}%".format(f.num(new_rate, 2)), cur),
            f.card("Monthly change", diff, "{}% repo change".format(f.num(change, 2)), cur),
            f.card("Extra interest over tenure", new_total - old_total, "", cur),
        ],
        "stats": [
            f.stat("Repo change", f.pct(change, 2), "percentage points"),
            f.stat("New rate", f.pct(new_rate, 2)),
            f.stat("Tenure remaining", "{} months".format(f.int_(months))),
        ],
        "chart": f.chart("line", labels,
                         [{"label": "EMI at rate", "data": emi_series, "fill": True}], True),
        "tables": {"impact": f.table(["Metric", "Before", "After", "Change"],
                                     [["Interest rate", f.pct(rate, 2), f.pct(new_rate, 2), f.pct(change, 2)],
                                      ["Monthly EMI", f.money(old_emi, 0, cur), f.money(new_emi, 0, cur), f.money(diff, 0, cur)],
                                      ["Total interest", f.money(old_total - P, 0, cur), f.money(new_total - P, 0, cur), f.money((new_total - old_total), 0, cur)]],
                                     "Repo impact")},
        "exportTables": ["impact"],
    }


# --------------------------------------------------------------------------- #
# Home loan tax benefit (80C + 24b)
# --------------------------------------------------------------------------- #
def home_loan_tax(inputs, schema):
    cur = schema.get("currency", "INR")
    P = f.numval(inputs.get("amount"), 5000000)
    rate = f.numval(inputs.get("rate"), 8.5)
    years = f.numval(inputs.get("years"), 20)
    slab = f.numval(inputs.get("slab"), 30)
    regime = str(inputs.get("regime", "old"))
    months = max(int(round(years * MONTHS)), 1)

    if regime == "new":
        return {
            "summary": f.summary("Tax benefit under the new regime", 0,
                                 "Chapter VI-A and Section 24(b) are not available", cur),
            "cards": [f.card("Tax saved", 0, "new regime", cur)],
            "stats": [f.stat("Recommendation", "Old regime", "for a home loan with interest")],
            "note": "Under the new tax regime you cannot claim 80C or 24(b). Compare both regimes before choosing.",
        }

    amort = amortization(P, rate, months)
    yrows = _yearly_rows(amort)

    total_80c = 0.0
    total_24b = 0.0
    total_tax = 0.0
    rows = []
    for r in yrows:
        d80c = min(r["principal"], 150000)
        d24b = min(r["interest"], 200000)
        tax = (d80c + d24b) * slab / 100.0
        total_80c += d80c
        total_24b += d24b
        total_tax += tax
        rows.append([str(r["year"]), f.money(r["principal"], 0, cur), f.money(d80c, 0, cur),
                     f.money(r["interest"], 0, cur), f.money(d24b, 0, cur), f.money(tax, 0, cur)])

    first = yrows[0]
    first_tax = (min(first["principal"], 150000) + min(first["interest"], 200000)) * slab / 100.0

    return {
        "summary": f.summary("Total tax saved over the loan", total_tax,
                             "at a {}% marginal slab".format(f.num(slab, 0)), cur),
        "cards": [
            f.card("Year-1 tax saving", first_tax, "80C + 24(b)", cur),
            f.card("80C deduction claimed", total_80c, "capped at \u20b91.5L a year", cur),
            f.card("24(b) deduction claimed", total_24b, "capped at \u20b92L a year", cur),
            f.card("Total tax saved", total_tax, "over {} years".format(f.int_(years)), cur),
        ],
        "stats": [
            f.stat("Marginal tax slab", f.pct(slab, 0)),
            f.stat("Loan amount", f.money(P, 0, cur)),
            f.stat("Interest rate", f.pct(rate, 2)),
        ],
        "tables": {"year": f.table(["Year", "Principal repaid", "80C (capped)", "Interest paid", "24(b) (capped)", "Tax saved"],
                                   rows, "Year-wise deductions")},
        "exportTables": ["year"],
    }


# --------------------------------------------------------------------------- #
# Property capital gains
# --------------------------------------------------------------------------- #
def capital_gains(inputs, schema):
    cur = schema.get("currency", "INR")
    purchase = f.numval(inputs.get("purchase"), 5000000)
    sale = f.numval(inputs.get("sale"), 12000000)
    improvement = f.numval(inputs.get("improvement"), 500000)
    transfer = f.numval(inputs.get("transfer"), 100000)
    py = str(inputs.get("purchase_year", "2015-16"))
    sy = str(inputs.get("sale_year", "2025-26"))
    slab = f.numval(inputs.get("slab"), 30)
    regime = str(inputs.get("regime", "indexation"))

    try:
        hold = int(sy[:4]) - int(py[:4])
    except (ValueError, IndexError):
        hold = 0
    long_term = hold >= 2
    cii_p = CII.get(py, 254)
    cii_s = CII.get(sy, 363)

    if long_term and regime == "indexation":
        indexed = purchase * cii_s / cii_p
        gain = sale - indexed - improvement - transfer
        tax = max(gain, 0) * 0.20
        gain_type = "Long-term (20% with indexation)"
    elif long_term:
        gain = sale - purchase - improvement - transfer
        tax = max(gain, 0) * 0.125
        gain_type = "Long-term (12.5% without indexation)"
    else:
        gain = sale - purchase - improvement - transfer
        tax = max(gain, 0) * slab / 100.0
        gain_type = "Short-term (slab rate)"

    indexed = purchase * cii_s / cii_p
    rows = [
        ["Sale consideration", f.money(sale, 0, cur)],
        ["Purchase cost", f.money(purchase, 0, cur)],
        ["Indexed purchase cost", f.money(indexed, 0, cur)],
        ["Improvement cost", f.money(improvement, 0, cur)],
        ["Transfer expenses", f.money(transfer, 0, cur)],
        ["Capital gain", f.money(max(gain, 0), 0, cur)],
        ["Estimated tax", f.money(tax, 0, cur)],
    ]

    return {
        "summary": f.summary("Estimated capital gains tax", tax,
                             "{} after {} years".format(gain_type.split(" (")[0], f.int_(hold)), cur),
        "cards": [
            f.card("Capital gain", max(gain, 0), gain_type, cur),
            f.card("Estimated tax", tax, "", cur),
            f.card("CII purchase \u2192 sale", "{} \u2192 {}".format(f.int_(cii_p), f.int_(cii_s)), "indexation factor", cur, "text"),
            f.card("Holding period", "{} years".format(f.int_(hold)), "more than 24 months is long-term", cur, "text"),
        ],
        "stats": [
            f.stat("Purchase year", py),
            f.stat("Sale year", sy),
        ],
        "tables": {"breakup": f.table(["Item", "Amount"], rows, "Capital gains breakup")},
        "exportTables": ["breakup"],
    }


ENGINES = {
    "emi": emi_calc,
    "fd": fd_calc,
    "rd": rd_calc,
    "rent-vs-buy": rent_vs_buy,
    "prepay-vs-invest": prepay_vs_invest,
    "loan-eligibility": loan_eligibility,
    "credit-card-interest": credit_card_interest,
    "buy-vs-rent": buy_vs_rent,
    "credit-card-minimum-due": credit_card_min_due,
    "credit-score": credit_score,
    "stamp-duty": stamp_duty,
    "carpet-area": carpet_area,
    "rental-yield": rental_yield,
    "repo-impact": repo_impact,
    "home-loan-tax": home_loan_tax,
    "property-capital-gains": capital_gains,
}


# --------------------------------------------------------------------------- #
# Loan prepayment (tenure vs EMI)
# --------------------------------------------------------------------------- #
def loan_prepayment(inputs, schema):
    cur = schema.get("currency", "INR")
    P = f.numval(inputs.get("amount"), 3000000)
    rate = f.numval(inputs.get("rate"), 9)
    years = f.numval(inputs.get("years"), 10)
    prepay = f.numval(inputs.get("prepay"), 300000)
    mode = str(inputs.get("mode", "tenure"))
    months = max(int(round(years * MONTHS)), 1)
    r = rate / 100.0 / 12.0

    monthly = emi(P, rate, months)
    original_interest = monthly * months - P
    newP = max(P - prepay, 0)

    if mode == "emi":
        new_months = months
        new_emi = emi(newP, rate, new_months)
    else:
        new_emi = monthly
        if r > 0 and newP > 0 and monthly > newP * r:
            new_months = math.log(monthly / (monthly - newP * r)) / math.log(1 + r)
        elif newP <= 0:
            new_months = 0.0
        else:
            new_months = newP / monthly if monthly else 0.0

    new_months = max(int(math.ceil(new_months)), 0)
    new_interest = new_emi * new_months - newP
    interest_saved = original_interest - new_interest

    rows = [
        ["Monthly EMI", f.money(monthly, 0, cur), f.money(new_emi, 0, cur)],
        ["Tenure", "{} months".format(f.int_(months)), "{} months".format(f.int_(new_months))],
        ["Total interest", f.money(original_interest, 0, cur), f.money(max(new_interest, 0), 0, cur)],
        ["Total payment", f.money(monthly * months, 0, cur), f.money(new_emi * new_months, 0, cur)],
    ]

    return {
        "summary": f.summary("Interest saved by prepaying", interest_saved,
                             "{} reduction".format("EMI" if mode == "emi" else "tenure"), cur),
        "cards": [
            f.card("Original EMI", monthly, "{} months".format(f.int_(months)), cur),
            f.card("New EMI" if mode == "emi" else "EMI unchanged", new_emi, "", cur),
            f.card("New tenure", "{} months".format(f.int_(new_months)),
                   "saved {} months".format(f.int_(max(months - new_months, 0))), cur, "text"),
            f.card("Interest saved", interest_saved, "", cur),
        ],
        "stats": [
            f.stat("Prepayment", f.money(prepay, 0, cur)),
            f.stat("Original interest", f.money(original_interest, 0, cur)),
            f.stat("Interest after prepayment", f.money(max(new_interest, 0), 0, cur)),
        ],
        "tables": {"compare": f.table(["Metric", "Before", "After"], rows, "Before vs after prepayment")},
        "exportTables": ["compare"],
    }


ENGINES["loan-prepayment"] = loan_prepayment


SCHEMAS = [
    # ------------------------------------------------------------------ EMI
    {
        "slug": "home-loan-emi-calculator", "engine": "emi", "category": "finance",
        "title": "Home Loan EMI Calculator", "h1": "Home Loan EMI Calculator",
        "description": "Calculate your home loan EMI, total interest and year-wise amortization schedule at any interest rate and tenure.",
        "keywords": "home loan emi calculator, housing loan, mortgage emi, amortization schedule",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Month-wise amortization schedule", "Total interest and payment", "Instantly see EMI at different rates"],
        "inputs": [
            {"id": "amount", "label": "Loan amount", "type": "number", "default": 5000000, "unit": "currency", "min": 100000, "max": 100000000, "step": 50000, "slider": True},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 8.5, "unit": "percent", "min": 1, "max": 20, "step": 0.05, "slider": True},
            {"id": "years", "label": "Loan tenure", "type": "number", "default": 20, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
        ],
        "related": ["car-loan-emi-calculator", "personal-loan-emi-calculator", "loan-prepayment-calculator", "home-loan-tax-benefit-calculator"],
        "content": {
            "how_it_works": ["A home loan is repaid through equated monthly installments (EMIs). Each EMI first covers the interest for the month and the rest repays principal, so the interest share falls over time.",
                             "The schedule below shows the opening balance, interest and principal for every month and year."],
            "formula": "EMI = P \u00d7 r \u00d7 (1+r)^n \u00f7 ((1+r)^n \u2212 1)   where r = annual rate \u00f7 12, n = tenure in months",
            "how_to": ["Enter the loan amount, interest rate and tenure.", "Compare EMIs at different rates and tenures using the sliders.", "Download the amortization schedule to plan prepayments."],
            "faq": [
                {"q": "How is home loan EMI calculated?", "a": "EMI depends on the principal, monthly interest rate and number of months. The formula spreads principal and interest equally across the tenure."},
                {"q": "Does a longer tenure reduce EMI?", "a": "Yes, a longer tenure lowers the EMI but raises the total interest paid."},
            ],
        },
    },
    {
        "slug": "car-loan-emi-calculator", "engine": "emi", "category": "finance",
        "title": "Car Loan EMI Calculator", "h1": "Car Loan EMI Calculator",
        "description": "Work out the monthly EMI, total interest and amortization schedule for a car or auto loan.",
        "keywords": "car loan emi calculator, auto loan, vehicle loan emi",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Balloon-free EMI", "Total cost of ownership estimate", "Month-wise schedule"],
        "inputs": [
            {"id": "amount", "label": "Loan amount", "type": "number", "default": 800000, "unit": "currency", "min": 50000, "max": 20000000, "step": 10000, "slider": True},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 9.5, "unit": "percent", "min": 1, "max": 25, "step": 0.05, "slider": True},
            {"id": "years", "label": "Loan tenure", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 10, "step": 1, "slider": True},
        ],
        "related": ["home-loan-emi-calculator", "personal-loan-emi-calculator", "loan-eligibility-calculator"],
        "content": {
            "how_it_works": ["Car loans use the same reducing-balance EMI method as other instalment loans. A larger down payment lowers the principal and hence the EMI."],
            "formula": "EMI = P \u00d7 r \u00d7 (1+r)^n \u00f7 ((1+r)^n \u2212 1)",
            "how_to": ["Enter the on-road price less your down payment.", "Check that the EMI fits within 15\u201320% of your monthly income.", "Prefer shorter tenures to reduce total interest."],
            "faq": [
                {"q": "Is car loan interest tax-deductible?", "a": "For salaried individuals it is not deductible. Self-employed people who use the vehicle for business may claim depreciation and running costs."},
            ],
        },
    },
    {
        "slug": "personal-loan-emi-calculator", "engine": "emi", "category": "finance",
        "title": "Personal Loan EMI Calculator", "h1": "Personal Loan EMI Calculator",
        "description": "Calculate the EMI, total interest and schedule for an unsecured personal loan.",
        "keywords": "personal loan emi calculator, unsecured loan, emi schedule",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Day-one interest share", "Total payment", "Compare tenures"],
        "inputs": [
            {"id": "amount", "label": "Loan amount", "type": "number", "default": 500000, "unit": "currency", "min": 10000, "max": 5000000, "step": 10000, "slider": True},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 14, "unit": "percent", "min": 6, "max": 36, "step": 0.25, "slider": True},
            {"id": "years", "label": "Loan tenure", "type": "number", "default": 3, "unit": "years", "min": 1, "max": 7, "step": 1, "slider": True},
        ],
        "related": ["home-loan-emi-calculator", "car-loan-emi-calculator", "loan-eligibility-calculator"],
        "content": {
            "how_it_works": ["Personal loans are unsecured and usually carry a higher rate than secured loans. The EMI uses the standard reducing-balance formula."],
            "formula": "EMI = P \u00d7 r \u00d7 (1+r)^n \u00f7 ((1+r)^n \u2212 1)",
            "how_to": ["Enter the amount you need and a realistic rate.", "Keep the EMI below 40\u201350% of your net income including other obligations.", "Shorter tenures cut the interest substantially."],
            "faq": [
                {"q": "Why is personal loan interest higher?", "a": "There is no collateral, so lenders price in higher risk. Rates range from about 10% to 24% for good profiles."},
            ],
        },
    },
    # ------------------------------------------------------------------ FD / RD
    {
        "slug": "fd-calculator", "engine": "fd", "category": "finance",
        "title": "FD Calculator with Compounding Options", "h1": "FD Calculator",
        "description": "Calculate fixed deposit maturity, interest and effective yield for monthly, quarterly, half-yearly or yearly compounding.",
        "keywords": "fd calculator, fixed deposit, compound interest, maturity amount",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Monthly to yearly compounding", "Effective annual yield", "Inflation-adjusted value"],
        "inputs": [
            {"id": "amount", "label": "Deposit amount", "type": "number", "default": 100000, "unit": "currency", "min": 1000, "max": 50000000, "step": 5000, "slider": True},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 7, "unit": "percent", "min": 1, "max": 15, "step": 0.05, "slider": True},
            {"id": "years", "label": "Tenure", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 20, "step": 1, "slider": True},
            {"id": "compounding", "label": "Compounding", "type": "radio", "default": "quarterly", "options": ["quarterly", "monthly", "half_yearly", "yearly"]},
            {"id": "inflation", "label": "Inflation (for real value)", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
        ],
        "related": ["rd-calculator", "rental-yield-calculator", "home-loan-emi-calculator"],
        "content": {
            "how_it_works": ["Interest is added to the principal at each compounding interval, and future interest is calculated on the larger balance. More frequent compounding raises the effective yield."],
            "formula": "Maturity = P \u00d7 (1 + r/n)^(n\u00d7t)   where n = compounds per year, t = years",
            "how_to": ["Enter the deposit amount, rate and tenure.", "Choose the compounding frequency your bank offers.", "Compare the effective yield to a simple-interest deposit."],
            "faq": [
                {"q": "Which compounding gives the most?", "a": "Monthly compounding gives the highest effective yield, then quarterly, half-yearly and yearly."},
                {"q": "Is FD interest taxable?", "a": "Yes, FD interest is added to your income and taxed at your slab rate. TDS applies above the threshold."},
            ],
        },
    },
    {
        "slug": "rd-calculator", "engine": "rd", "category": "finance",
        "title": "RD Calculator (Recurring Deposit)", "h1": "RD Calculator",
        "description": "Estimate the maturity value of a monthly recurring deposit with quarterly compounding.",
        "keywords": "rd calculator, recurring deposit, monthly deposit, maturity",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Monthly installments", "Quarterly compounding", "Year-wise growth"],
        "inputs": [
            {"id": "amount", "label": "Monthly deposit", "type": "number", "default": 5000, "unit": "currency", "min": 100, "max": 500000, "step": 500, "slider": True},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 7, "unit": "percent", "min": 1, "max": 15, "step": 0.05, "slider": True},
            {"id": "years", "label": "Tenure", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 10, "step": 1, "slider": True},
            {"id": "inflation", "label": "Inflation (for real value)", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
        ],
        "related": ["fd-calculator", "home-loan-emi-calculator", "rental-yield-calculator"],
        "content": {
            "how_it_works": ["You deposit a fixed sum every month. Each installment earns interest from its deposit date to maturity, with interest compounded quarterly, the standard bank practice."],
            "formula": "Maturity = \u03a3 P \u00d7 (1 + r/4)^(months/3)   summed over each monthly installment",
            "how_to": ["Enter the amount you can save each month.", "Match the tenure to your goal.", "Compare the total interest with a lump-sum FD."],
            "faq": [
                {"q": "How is RD different from SIP?", "a": "Both invest monthly, but an RD gives a fixed, guaranteed return while a mutual-fund SIP is market-linked."},
            ],
        },
    },
    # ------------------------------------------------------------------ rent vs buy
    {
        "slug": "rent-vs-buy-calculator", "engine": "rent-vs-buy", "category": "finance",
        "title": "Rent vs Buy Calculator", "h1": "Rent vs Buy Calculator",
        "description": "Compare the net worth of buying a home versus renting and investing the difference over your holding period.",
        "keywords": "rent vs buy calculator, buy or rent, home purchase, net worth comparison",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Net-worth comparison", "Rent inflation and appreciation", "Break-even insight"],
        "inputs": [
            {"id": "price", "label": "Property price", "type": "number", "default": 8000000, "unit": "currency", "min": 500000, "max": 200000000, "step": 100000, "slider": True},
            {"id": "down_payment", "label": "Down payment", "type": "number", "default": 20, "unit": "percent", "min": 5, "max": 100, "step": 5, "slider": True},
            {"id": "rate", "label": "Home loan rate", "type": "number", "default": 8.5, "unit": "percent", "min": 1, "max": 20, "step": 0.05},
            {"id": "years", "label": "Loan tenure", "type": "number", "default": 20, "unit": "years", "min": 1, "max": 40, "step": 1},
            {"id": "rent", "label": "Monthly rent", "type": "number", "default": 25000, "unit": "currency", "min": 1000, "max": 1000000, "step": 1000, "slider": True},
            {"id": "rent_increase", "label": "Annual rent increase", "type": "number", "default": 7, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "appreciation", "label": "Property appreciation", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "invest_return", "label": "Investment return", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 20, "step": 0.5},
            {"id": "hold_years", "label": "Years you will stay", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
        ],
        "related": ["buy-vs-rent-simulator", "home-loan-emi-calculator", "rental-yield-calculator"],
        "content": {
            "how_it_works": ["The buy option builds equity: the property appreciates while the loan reduces. The rent option invests the down payment and any monthly surplus. Comparing the two net-worth paths shows which is ahead at the end of your holding period."],
            "formula": "Buy net worth = future property value \u2212 outstanding loan; Rent net worth = invested down payment + invested surplus",
            "how_to": ["Enter the property price, loan terms and the rent you would pay.", "Set realistic appreciation and investment returns.", "Check the year your chosen option pulls ahead."],
            "faq": [
                {"q": "Is buying always better in the long run?", "a": "Not necessarily. It depends on prices, rents, loan rates and how long you stay. Short stays often favour renting."},
                {"q": "What costs are excluded?", "a": "Maintenance, society charges, brokerage and taxes are not included; add them for a fuller picture."},
            ],
        },
    },
    {
        "slug": "buy-vs-rent-simulator", "engine": "buy-vs-rent", "category": "finance",
        "title": "Buy vs Rent Simulator", "h1": "Buy vs Rent Simulator",
        "description": "Simulate your net worth under buying and renting year by year and find when buying pulls ahead.",
        "keywords": "buy vs rent simulator, break even home purchase, net worth simulation",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Break-even year", "Year-by-year net worth", "Interactive assumptions"],
        "inputs": [
            {"id": "price", "label": "Property price", "type": "number", "default": 10000000, "unit": "currency", "min": 500000, "max": 200000000, "step": 100000, "slider": True},
            {"id": "down_payment", "label": "Down payment", "type": "number", "default": 20, "unit": "percent", "min": 5, "max": 100, "step": 5},
            {"id": "rate", "label": "Home loan rate", "type": "number", "default": 8.5, "unit": "percent", "min": 1, "max": 20, "step": 0.05},
            {"id": "years", "label": "Loan tenure", "type": "number", "default": 20, "unit": "years", "min": 1, "max": 40, "step": 1},
            {"id": "rent", "label": "Monthly rent", "type": "number", "default": 30000, "unit": "currency", "min": 1000, "max": 1000000, "step": 1000, "slider": True},
            {"id": "rent_increase", "label": "Annual rent increase", "type": "number", "default": 7, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "appreciation", "label": "Property appreciation", "type": "number", "default": 7, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "invest_return", "label": "Investment return", "type": "number", "default": 11, "unit": "percent", "min": 0, "max": 20, "step": 0.5},
            {"id": "hold_years", "label": "Holding period", "type": "number", "default": 15, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
        ],
        "related": ["rent-vs-buy-calculator", "home-loan-emi-calculator", "loan-eligibility-calculator"],
        "content": {
            "how_it_works": ["The simulator tracks two portfolios over time. Buying converts EMIs into equity in a growing asset; renting frees up cash that is invested. The break-even year is when buying first overtakes renting."],
            "formula": "Compare cumulative net worth of both options each year",
            "how_to": ["Adjust appreciation and investment returns to test scenarios.", "Use a conservative appreciation figure for an honest comparison.", "Look at the break-even year to judge your time horizon."],
            "faq": [
                {"q": "What if I sell before break-even?", "a": "Selling early can cost you money once stamp duty, registration and brokerage are included, since the buyer option starts behind."},
            ],
        },
    },
    # ------------------------------------------------------------------ prepay
    {
        "slug": "prepay-vs-invest-calculator", "engine": "prepay-vs-invest", "category": "finance",
        "title": "Prepay vs Invest Calculator", "h1": "Prepay vs Invest Calculator",
        "description": "Should you prepay your loan or invest the surplus? Compare guaranteed interest saved against market returns.",
        "keywords": "prepay vs invest, loan prepayment, invest or prepay, surplus cash",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Guaranteed saving vs market gain", "Tenure reduction", "Scenario table"],
        "inputs": [
            {"id": "amount", "label": "Outstanding loan", "type": "number", "default": 3000000, "unit": "currency", "min": 100000, "max": 100000000, "step": 50000, "slider": True},
            {"id": "rate", "label": "Loan interest rate", "type": "number", "default": 9, "unit": "percent", "min": 1, "max": 20, "step": 0.05, "slider": True},
            {"id": "years", "label": "Remaining tenure", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 30, "step": 1},
            {"id": "prepay", "label": "Amount to prepay or invest", "type": "number", "default": 500000, "unit": "currency", "min": 10000, "max": 50000000, "step": 10000, "slider": True},
            {"id": "invest_return", "label": "Expected investment return", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 25, "step": 0.5, "slider": True},
        ],
        "related": ["loan-prepayment-calculator", "home-loan-emi-calculator", "fd-calculator"],
        "content": {
            "how_it_works": ["Prepaying a loan earns a return equal to the loan rate, tax-free and risk-free. Investing the same money earns a market return but carries risk. The higher figure wins, adjusted for your risk appetite."],
            "formula": "Interest saved = original interest \u2212 interest after prepayment; Investment gain = P \u00d7 (1+i)^t \u2212 P",
            "how_to": ["Enter your outstanding balance and loan rate.", "Compare with the return you realistically expect.", "If your loan rate is higher than your post-tax investment return, prepaying usually wins."],
            "faq": [
                {"q": "Is prepaying always better?", "a": "No. If your investments earn more than the loan rate after tax, investing wins, provided you stay invested through market cycles."},
            ],
        },
    },
    {
        "slug": "loan-prepayment-calculator", "engine": "loan-prepayment", "category": "finance",
        "title": "Loan Prepayment Calculator", "h1": "Loan Prepayment Calculator",
        "description": "See how a lump-sum prepayment cuts your interest and either shortens your tenure or lowers your EMI.",
        "keywords": "loan prepayment calculator, part payment, tenure reduction, emi reduction",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Reduce tenure or EMI", "Interest saved", "Before vs after table"],
        "inputs": [
            {"id": "amount", "label": "Outstanding loan", "type": "number", "default": 3000000, "unit": "currency", "min": 100000, "max": 100000000, "step": 50000, "slider": True},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 9, "unit": "percent", "min": 1, "max": 20, "step": 0.05, "slider": True},
            {"id": "years", "label": "Remaining tenure", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 30, "step": 1, "slider": True},
            {"id": "prepay", "label": "Prepayment amount", "type": "number", "default": 300000, "unit": "currency", "min": 10000, "max": 50000000, "step": 10000, "slider": True},
            {"id": "mode", "label": "After prepayment", "type": "radio", "default": "tenure", "options": [{"value": "tenure", "label": "Reduce tenure"}, {"value": "emi", "label": "Reduce EMI"}]},
        ],
        "related": ["prepay-vs-invest-calculator", "home-loan-emi-calculator", "loan-eligibility-calculator"],
        "content": {
            "how_it_works": ["A prepayment goes straight to principal. If you keep the EMI the same, the loan closes earlier and saves interest. If you keep the tenure the same, the EMI drops."],
            "formula": "New tenure n = ln(EMI \u00f7 (EMI \u2212 r\u00d7P)) \u00f7 ln(1+r)",
            "how_to": ["Enter your outstanding balance and remaining tenure.", "Choose whether to cut tenure or EMI.", "Check the interest saved before you prepay."],
            "faq": [
                {"q": "Do banks charge for prepayment?", "a": "For floating-rate home loans, RBI rules prohibit prepayment penalties for individual borrowers. Fixed-rate loans may have a charge."},
            ],
        },
    },
    # ------------------------------------------------------------------ eligibility
    {
        "slug": "loan-eligibility-calculator", "engine": "loan-eligibility", "category": "finance",
        "title": "Loan Eligibility Calculator", "h1": "Loan Eligibility Calculator",
        "description": "Find the loan amount you can borrow based on income, existing obligations and the FOIR a lender allows.",
        "keywords": "loan eligibility calculator, foir, how much loan can i get, home loan eligibility",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["FOIR-based eligibility", "Maximum EMI", "Sensitivity to FOIR"],
        "inputs": [
            {"id": "income", "label": "Net monthly income", "type": "number", "default": 100000, "unit": "currency", "min": 10000, "max": 5000000, "step": 5000, "slider": True},
            {"id": "obligations", "label": "Existing monthly EMIs", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 2000000, "step": 1000},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 8.5, "unit": "percent", "min": 1, "max": 20, "step": 0.05},
            {"id": "years", "label": "Loan tenure", "type": "number", "default": 20, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "foir", "label": "FOIR allowed", "type": "number", "default": 50, "unit": "percent", "min": 20, "max": 75, "step": 5, "slider": True},
        ],
        "related": ["home-loan-emi-calculator", "car-loan-emi-calculator", "personal-loan-emi-calculator"],
        "content": {
            "how_it_works": ["Lenders cap total EMIs at a fixed-obligation-to-income ratio (FOIR), typically 40\u201355%. The income left after existing EMIs supports the new loan, which is converted to a principal amount using the EMI formula."],
            "formula": "Eligible EMI = Income \u00d7 FOIR \u2212 existing EMIs; Loan = EMI \u00d7 ((1+r)^n \u2212 1) \u00f7 (r(1+r)^n)",
            "how_to": ["Enter your take-home income and any current EMIs.", "Set the FOIR your lender uses.", "The result is an indicative limit; lenders also weigh credit score and profile."],
            "faq": [
                {"q": "What is FOIR?", "a": "Fixed Obligation to Income Ratio: the share of income that can go towards EMIs. Lower FOIR means more borrowing room."},
                {"q": "Does a co-applicant help?", "a": "Yes. Adding a co-applicant's income raises the total income considered and can increase eligibility."},
            ],
        },
    },
    # ------------------------------------------------------------------ credit card
    {
        "slug": "credit-card-interest-calculator", "engine": "credit-card-interest", "category": "finance",
        "title": "Credit Card Interest Calculator", "h1": "Credit Card Interest Calculator",
        "description": "See how long a credit card balance takes to clear and how much interest you pay at a given monthly payment.",
        "keywords": "credit card interest calculator, apr, revolving credit, payoff time",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Payoff time", "Total interest", "Month-wise schedule"],
        "inputs": [
            {"id": "balance", "label": "Outstanding balance", "type": "number", "default": 50000, "unit": "currency", "min": 1000, "max": 5000000, "step": 1000, "slider": True},
            {"id": "rate", "label": "Interest rate (APR)", "type": "number", "default": 42, "unit": "percent", "min": 6, "max": 60, "step": 1, "slider": True},
            {"id": "payment", "label": "Monthly payment", "type": "number", "default": 5000, "unit": "currency", "min": 500, "max": 1000000, "step": 500, "slider": True},
        ],
        "related": ["credit-card-minimum-due-simulator", "personal-loan-emi-calculator", "loan-eligibility-calculator"],
        "content": {
            "how_it_works": ["Interest is charged monthly on the outstanding balance. Each payment first covers interest and the remainder reduces principal. If the payment is smaller than the monthly interest, the balance never falls."],
            "formula": "Monthly interest = Balance \u00d7 APR \u00f7 12",
            "how_to": ["Enter your balance, the card APR and how much you can pay.", "Aim to pay well above the monthly interest.", "Consider a balance transfer or personal loan if the APR is very high."],
            "faq": [
                {"q": "Why is credit card interest so high?", "a": "It is unsecured revolving credit, so lenders charge 36\u201348% APR. Paying in full each month avoids interest entirely."},
            ],
        },
    },
    {
        "slug": "credit-card-minimum-due-simulator", "engine": "credit-card-minimum-due", "category": "finance",
        "title": "Credit Card Minimum Due Simulator", "h1": "Minimum Due Simulator",
        "description": "See the interest trap of paying only the minimum due on your credit card, and how a fixed payment compares.",
        "keywords": "minimum due calculator, credit card trap, minimum payment interest",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Minimum-due trap", "Comparison with fixed payment", "APR impact"],
        "inputs": [
            {"id": "balance", "label": "Outstanding balance", "type": "number", "default": 50000, "unit": "currency", "min": 1000, "max": 5000000, "step": 1000, "slider": True},
            {"id": "rate", "label": "Interest rate (APR)", "type": "number", "default": 42, "unit": "percent", "min": 6, "max": 60, "step": 1, "slider": True},
            {"id": "min_due", "label": "Minimum due", "type": "number", "default": 5, "unit": "percent", "min": 1, "max": 20, "step": 0.5, "slider": True},
            {"id": "min_amount", "label": "Floor amount", "type": "number", "default": 200, "unit": "currency", "min": 0, "max": 10000, "step": 50},
        ],
        "related": ["credit-card-interest-calculator", "personal-loan-emi-calculator", "credit-score-simulator"],
        "content": {
            "how_it_works": ["The minimum due is a small percentage of the balance (usually 5%) or a floor amount, whichever is higher. Because it barely covers interest, the balance falls very slowly and you pay a large amount of interest."],
            "formula": "Minimum due = max(Balance \u00d7 min%, floor)",
            "how_to": ["Enter your balance and card APR.", "Compare the minimum due with a fixed 5%-of-balance payment.", "Always pay more than the interest to make real progress."],
            "faq": [
                {"q": "What happens if I pay only the minimum?", "a": "You avoid a late fee but pay interest on the rest, and the debt can last years. Always pay more than the monthly interest."},
            ],
        },
    },
    {
        "slug": "credit-score-simulator", "engine": "credit-score", "category": "finance",
        "title": "Credit Score Simulator", "h1": "Credit Score Simulator",
        "description": "Simulate a 300\u2013900 credit score from payment history, utilisation, credit age and other factors.",
        "keywords": "credit score simulator, cibil score, credit utilisation, payment history",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Weighted score model", "Factor breakdown", "Improvement milestones"],
        "inputs": [
            {"id": "on_time", "label": "On-time payments", "type": "number", "default": 95, "unit": "percent", "min": 0, "max": 100, "step": 1, "slider": True},
            {"id": "utilization", "label": "Credit utilisation", "type": "number", "default": 30, "unit": "percent", "min": 0, "max": 100, "step": 1, "slider": True},
            {"id": "age", "label": "Credit age", "type": "number", "default": 5, "unit": "years", "min": 0, "max": 30, "step": 1, "slider": True},
            {"id": "accounts", "label": "Number of accounts", "type": "number", "default": 4, "unit": "count", "min": 0, "max": 20, "step": 1},
            {"id": "inquiries", "label": "Recent enquiries", "type": "number", "default": 1, "unit": "count", "min": 0, "max": 20, "step": 1},
            {"id": "mix", "label": "Credit mix", "type": "select", "default": "good", "options": [{"value": "excellent", "label": "Excellent"}, {"value": "good", "label": "Good"}, {"value": "average", "label": "Average"}, {"value": "poor", "label": "Poor"}]},
        ],
        "related": ["credit-card-interest-calculator", "credit-card-minimum-due-simulator", "personal-loan-emi-calculator"],
        "content": {
            "how_it_works": ["A credit score is a weighted summary of your repayment behaviour. Payment history and utilisation carry the most weight, with credit age, mix and new enquiries making up the rest."],
            "formula": "Score = 300 + 600 \u00d7 \u03a3 (weight \u00d7 normalised factor)",
            "how_to": ["Set your on-time payment percentage and utilisation.", "Adjust credit age, accounts and enquiries.", "Aim for utilisation below 30% and zero missed payments."],
            "faq": [
                {"q": "What is a good credit score?", "a": "In India, 750 and above is generally considered good; 800+ gets the best rates."},
                {"q": "How much does utilisation matter?", "a": "It is the second-biggest factor. Keeping it below 30% can lift your score noticeably."},
            ],
        },
    },
    # ------------------------------------------------------------------ property
    {
        "slug": "stamp-duty-registration-calculator", "engine": "stamp-duty", "category": "finance",
        "title": "Stamp Duty & Registration Calculator", "h1": "Stamp Duty & Registration Calculator",
        "description": "Estimate state-wise stamp duty and registration charges on a property purchase.",
        "keywords": "stamp duty calculator, registration charges, property purchase cost, state-wise stamp duty",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["State-wise rates", "Female concession", "All-in purchase cost"],
        "inputs": [
            {"id": "value", "label": "Property value", "type": "number", "default": 8000000, "unit": "currency", "min": 100000, "max": 500000000, "step": 100000, "slider": True},
            {"id": "state", "label": "State", "type": "select", "default": "maharashtra", "options": [{"value": k, "label": v["label"]} for k, v in sorted(STAMP_DUTY.items(), key=lambda kv: kv[1]["label"])]},
            {"id": "gender", "label": "Buyer", "type": "radio", "default": "male", "options": ["male", "female"]},
        ],
        "related": ["carpet-area-calculator", "rent-vs-buy-calculator", "property-capital-gains-calculator"],
        "content": {
            "how_it_works": ["Stamp duty is a state tax on property transfer, and registration is a fee to record it. Rates differ by state and sometimes by buyer gender."],
            "formula": "Total charges = Property value \u00d7 (stamp duty % + registration %)",
            "how_to": ["Enter the agreement value.", "Pick your state and buyer gender.", "Budget an extra 5\u201310% over the property price for these charges."],
            "faq": [
                {"q": "Do women get a stamp duty concession?", "a": "Some states, such as Delhi, offer a reduced rate when the property is registered in a woman's name."},
                {"q": "Are rates exact?", "a": "Rates are indicative headline figures and can change; confirm with the sub-registrar before you transact."},
            ],
        },
    },
    {
        "slug": "carpet-area-calculator", "engine": "carpet-area", "category": "finance",
        "title": "Carpet Area Calculator (RERA)", "h1": "Carpet Area Calculator",
        "description": "Convert between carpet, built-up and super built-up area using RERA-style loading.",
        "keywords": "carpet area calculator, rera carpet area, built up area, super built up area",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Carpet, built-up & super built-up", "Loading calculation", "RERA definition"],
        "inputs": [
            {"id": "area", "label": "Area value", "type": "number", "default": 1000, "unit": "sq ft", "min": 100, "max": 100000, "step": 50, "slider": True},
            {"id": "mode", "label": "This is the", "type": "radio", "default": "super_builtup", "options": [{"value": "super_builtup", "label": "Super built-up"}, {"value": "built_up", "label": "Built-up"}, {"value": "carpet", "label": "Carpet"}]},
            {"id": "loading", "label": "Common area loading", "type": "number", "default": 30, "unit": "percent", "min": 0, "max": 60, "step": 1, "slider": True},
            {"id": "wall", "label": "Wall thickness allowance", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 25, "step": 1},
        ],
        "related": ["stamp-duty-registration-calculator", "rental-yield-calculator", "rent-vs-buy-calculator"],
        "content": {
            "how_it_works": ["RERA requires builders to sell on carpet area, the net usable floor area. Built-up area adds wall thickness, and super built-up adds a share of common areas such as lobbies and lifts."],
            "formula": "Carpet = Super built-up \u00f7 (1 + loading); Built-up = Carpet \u00d7 (1 + wall)",
            "how_to": ["Enter the area you were quoted and say what it represents.", "Set the loading your project uses.", "Compare the carpet area before you commit, as you pay for super built-up."],
            "faq": [
                {"q": "What is carpet area under RERA?", "a": "It is the net usable floor area within the walls, excluding the external walls and common areas."},
                {"q": "What is loading?", "a": "The percentage added to carpet area to arrive at super built-up area for your share of common spaces."},
            ],
        },
    },
    {
        "slug": "rental-yield-calculator", "engine": "rental-yield", "category": "finance",
        "title": "Rental Yield Calculator", "h1": "Rental Yield Calculator",
        "description": "Calculate gross and net rental yield on a property after expenses and vacancy.",
        "keywords": "rental yield calculator, gross yield, net yield, property investment",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Gross & net yield", "Vacancy and expenses", "Payback period"],
        "inputs": [
            {"id": "value", "label": "Property value", "type": "number", "default": 8000000, "unit": "currency", "min": 500000, "max": 500000000, "step": 100000, "slider": True},
            {"id": "rent", "label": "Monthly rent", "type": "number", "default": 25000, "unit": "currency", "min": 1000, "max": 5000000, "step": 1000, "slider": True},
            {"id": "expenses", "label": "Annual expenses", "type": "number", "default": 60000, "unit": "currency", "min": 0, "max": 5000000, "step": 5000},
            {"id": "vacancy", "label": "Vacancy", "type": "number", "default": 5, "unit": "percent", "min": 0, "max": 50, "step": 1, "slider": True},
        ],
        "related": ["rent-vs-buy-calculator", "buy-vs-rent-simulator", "fd-calculator"],
        "content": {
            "how_it_works": ["Gross yield is annual rent divided by property value. Net yield subtracts maintenance, taxes and expected vacancy, giving the real return on your capital."],
            "formula": "Gross yield = Annual rent \u00f7 Value; Net yield = (Annual rent \u2212 expenses \u2212 vacancy) \u00f7 Value",
            "how_to": ["Enter the property price and achievable monthly rent.", "Include maintenance, property tax and insurance as expenses.", "Compare the net yield with FD and bond returns."],
            "faq": [
                {"q": "What is a good rental yield in India?", "a": "Residential yields are typically 2\u20134%; commercial properties can yield 6\u20139%."},
            ],
        },
    },
    # ------------------------------------------------------------------ rates & tax
    {
        "slug": "repo-rate-emi-impact-calculator", "engine": "repo-impact", "category": "finance",
        "title": "Repo Rate EMI Impact Calculator", "h1": "Repo Rate EMI Impact Calculator",
        "description": "See how a change in the repo rate affects your floating-rate loan EMI and total interest.",
        "keywords": "repo rate emi calculator, rbi repo rate, floating rate loan, emi change",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["EMI before vs after", "Extra interest", "Rate sensitivity"],
        "inputs": [
            {"id": "amount", "label": "Loan amount", "type": "number", "default": 5000000, "unit": "currency", "min": 100000, "max": 100000000, "step": 50000, "slider": True},
            {"id": "rate", "label": "Current interest rate", "type": "number", "default": 8.5, "unit": "percent", "min": 1, "max": 20, "step": 0.05, "slider": True},
            {"id": "years", "label": "Remaining tenure", "type": "number", "default": 20, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "change", "label": "Repo rate change", "type": "number", "default": 0.25, "unit": "percent", "min": -3, "max": 3, "step": 0.05, "slider": True},
        ],
        "related": ["home-loan-emi-calculator", "loan-prepayment-calculator", "loan-eligibility-calculator"],
        "content": {
            "how_it_works": ["Floating-rate loans are linked to an external benchmark such as the repo rate. When the repo rate changes, your rate changes by the same amount and the EMI is recalculated."],
            "formula": "New EMI = EMI at (current rate + change)",
            "how_to": ["Enter your current rate and loan details.", "Move the slider to test rate cuts and hikes.", "A 0.25% hike on a large loan can add a few thousand rupees a year."],
            "faq": [
                {"q": "Does EMI change immediately?", "a": "Banks usually reset the rate in the next interest-reset cycle, which may be quarterly or monthly."},
                {"q": "Can I keep my EMI and change tenure instead?", "a": "Some lenders do this. It keeps your cash flow steady while the loan term adjusts."},
            ],
        },
    },
    {
        "slug": "home-loan-tax-benefit-calculator", "engine": "home-loan-tax", "category": "finance",
        "title": "Home Loan Tax Benefit Calculator", "h1": "Home Loan Tax Benefit Calculator",
        "description": "Estimate tax savings from Section 80C (principal up to \u20b91.5L) and Section 24(b) (interest up to \u20b92L) on a home loan.",
        "keywords": "home loan tax benefit calculator, section 24b, section 80c, tax deduction",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["80C and 24(b) caps", "Year-wise tax saved", "Old vs new regime"],
        "inputs": [
            {"id": "amount", "label": "Loan amount", "type": "number", "default": 5000000, "unit": "currency", "min": 100000, "max": 100000000, "step": 50000, "slider": True},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 8.5, "unit": "percent", "min": 1, "max": 20, "step": 0.05, "slider": True},
            {"id": "years", "label": "Loan tenure", "type": "number", "default": 20, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "slab", "label": "Marginal tax slab", "type": "number", "default": 30, "unit": "percent", "min": 0, "max": 42, "step": 1, "slider": True},
            {"id": "regime", "label": "Tax regime", "type": "radio", "default": "old", "options": [{"value": "old", "label": "Old regime"}, {"value": "new", "label": "New regime"}]},
        ],
        "related": ["home-loan-emi-calculator", "loan-prepayment-calculator", "property-capital-gains-calculator"],
        "content": {
            "how_it_works": ["Under the old regime, principal repayment qualifies under Section 80C (capped at \u20b91.5 lakh a year) and interest on a self-occupied home under Section 24(b) (capped at \u20b92 lakh a year). Both reduce your taxable income."],
            "formula": "Tax saved = (min(principal, 1.5L) + min(interest, 2L)) \u00d7 slab rate",
            "how_to": ["Enter your loan and interest rate.", "Set your marginal slab rate.", "Compare the old and new regimes, since the new regime does not allow these deductions."],
            "faq": [
                {"q": "Can I claim both 80C and 24(b)?", "a": "Yes, under the old regime you can claim principal under 80C and interest under 24(b) in the same year."},
                {"q": "Is the benefit available in the new regime?", "a": "No. The new regime does not allow Section 80C or Section 24(b) for a self-occupied house."},
            ],
        },
    },
    {
        "slug": "property-capital-gains-calculator", "engine": "property-capital-gains", "category": "finance",
        "title": "Property Capital Gains Calculator", "h1": "Property Capital Gains Calculator",
        "description": "Calculate long-term capital gains tax on property with indexation or the 12.5% rate, and short-term tax.",
        "keywords": "property capital gains calculator, indexation, ltcg property, cost inflation index",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Indexation vs 12.5%", "Cost Inflation Index", "Short vs long term"],
        "inputs": [
            {"id": "purchase", "label": "Purchase price", "type": "number", "default": 5000000, "unit": "currency", "min": 100000, "max": 500000000, "step": 100000, "slider": True},
            {"id": "sale", "label": "Sale price", "type": "number", "default": 12000000, "unit": "currency", "min": 100000, "max": 1000000000, "step": 100000, "slider": True},
            {"id": "improvement", "label": "Improvement cost", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "transfer", "label": "Transfer expenses", "type": "number", "default": 100000, "unit": "currency", "min": 0, "max": 10000000, "step": 10000},
            {"id": "purchase_year", "label": "Purchase year", "type": "select", "default": "2015-16", "options": _year_options()},
            {"id": "sale_year", "label": "Sale year", "type": "select", "default": "2025-26", "options": _year_options()},
            {"id": "regime", "label": "Tax method", "type": "radio", "default": "indexation", "options": [{"value": "indexation", "label": "20% with indexation"}, {"value": "flat", "label": "12.5% without indexation"}]},
            {"id": "slab", "label": "Slab rate (if short-term)", "type": "number", "default": 30, "unit": "percent", "min": 0, "max": 42, "step": 1},
        ],
        "related": ["stamp-duty-registration-calculator", "home-loan-tax-benefit-calculator", "carpet-area-calculator"],
        "content": {
            "how_it_works": ["Property held for more than 24 months is long-term. Under indexation, the purchase cost is adjusted using the Cost Inflation Index to reflect inflation, reducing the taxable gain. For transfers after 23 July 2024, sellers may choose 12.5% without indexation."],
            "formula": "Indexed cost = Purchase \u00d7 CII(sale) \u00f7 CII(purchase); LTCG tax = 20% of indexed gain (or 12.5% without indexation)",
            "how_to": ["Enter the purchase and sale values.", "Select the purchase and sale years for indexation.", "Compare the 20%-with-indexation and 12.5%-without methods."],
            "faq": [
                {"q": "What is the holding period for long-term property gains?", "a": "More than 24 months. Below that, gains are short-term and taxed at your slab rate."},
                {"q": "Can I save tax by buying another house?", "a": "Yes. Under Sections 54 and 54F, you can reinvest the gain in a residential property and claim an exemption, subject to conditions."},
            ],
        },
    },
]
