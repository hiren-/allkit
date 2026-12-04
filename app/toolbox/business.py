"""Business & finance tools — margins, pricing, marketing metrics and loans.

Money is expressed in INR by convention. Formulas follow standard accounting
and marketing definitions; loan maths is shared with :mod:`app.engine.finance`.
"""
import re

from ..engine import format as f
from ..engine.finance import emi, amortization


# --------------------------------------------------------------------------- #
# schema / output helpers
# --------------------------------------------------------------------------- #
def _schema(slug, title, desc, keywords, inputs=None, highlights=None):
    return {
        "slug": slug, "engine": slug, "category": "business", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": highlights or [],
        "inputs": inputs or [], "related": [], "content": {},
    }


def _number_field(fid, label, default=0, min_=None, max_=None, step="any"):
    d = {"id": fid, "label": label, "type": "number", "default": default, "step": step}
    if min_ is not None:
        d["min"] = min_
    if max_ is not None:
        d["max"] = max_
    return d


def _text_field(fid, label, default="", placeholder=""):
    return {"id": fid, "label": label, "type": "text", "default": default, "placeholder": placeholder}


def _g(inputs, key, default=0.0):
    return f.numval(inputs.get(key), default)


def _money_out(label, value, sub="", currency="INR", cards=None, stats=None, tables=None):
    vm = {"summary": f.summary(label, value, sub, currency, "currency")}
    if cards:
        vm["cards"] = cards
    if stats:
        vm["stats"] = stats
    if tables:
        vm["tables"] = tables
    return vm


def _new_regime_tax(taxable):
    """Income tax under the new regime (FY 2025-26 slabs) including 4% cess."""
    taxable = max(taxable, 0.0)
    slabs = [(400000, 0.0), (800000, 0.05), (1200000, 0.10), (1600000, 0.15),
             (2000000, 0.20), (2400000, 0.25), (float("inf"), 0.30)]
    tax = 0.0
    prev = 0.0
    for cap, rate in slabs:
        if taxable > prev:
            tax += (min(taxable, cap) - prev) * rate
        prev = cap
    if taxable <= 1200000:  # Section 87A rebate
        tax = 0.0
    return tax * 1.04


# --------------------------------------------------------------------------- #
# 1. break-even
# --------------------------------------------------------------------------- #
def break_even_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    fc = _g(inputs, "fixed_cost", 200000)
    price = _g(inputs, "price", 500)
    vc = _g(inputs, "variable_cost", 300)
    contribution = price - vc
    units = fc / contribution if contribution > 0 else 0.0
    revenue = units * price
    margin = contribution / price * 100 if price else 0.0
    return {
        "summary": f.summary("Break-even point", "{} units".format(f.int_(units)),
                             "revenue {}".format(f.money(revenue, 0, cur)), cur, "text"),
        "cards": [
            f.card("Contribution per unit", contribution, "price − variable cost", cur),
            f.card("Break-even units", units, "", cur, "int"),
            f.card("Break-even revenue", revenue, "", cur),
            f.card("Contribution margin", f.pct(margin, 2), "", cur, "text"),
        ],
        "tables": {"breakup": f.table(
            ["Item", "Value"],
            [["Fixed cost", f.money(fc, 0, cur)], ["Selling price", f.money(price, 0, cur)],
             ["Variable cost", f.money(vc, 0, cur)], ["Contribution / unit", f.money(contribution, 0, cur)],
             ["Break-even units", f.int_(units)], ["Break-even revenue", f.money(revenue, 0, cur)]],
            "Break-even summary")},
    }


# --------------------------------------------------------------------------- #
# 2. commission
# --------------------------------------------------------------------------- #
def commission_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    sales = _g(inputs, "sales", 100000)
    rate = _g(inputs, "rate", 5)
    deals = max(_g(inputs, "deals", 1), 0)
    commission = sales * rate / 100.0
    per_deal = commission / deals if deals else 0.0
    return _money_out(
        "Commission earned", commission, "{} on {}".format(f.pct(rate, 2), f.money(sales, 0, cur)), cur,
        cards=[
            f.card("Sales value", sales, "", cur),
            f.card("Commission rate", f.pct(rate, 2), "", cur, "text"),
            f.card("Commission", commission, "", cur),
            f.card("Per deal", per_deal, "{} deal(s)".format(f.int_(deals)), cur),
        ],
    )


# --------------------------------------------------------------------------- #
# 3. conversion rate
# --------------------------------------------------------------------------- #
def conversion_rate(inputs, schema):
    cur = schema.get("currency", "INR")
    conversions = _g(inputs, "conversions", 250)
    visitors = _g(inputs, "visitors", 10000)
    rate = conversions / visitors * 100 if visitors else 0.0
    return {
        "summary": f.summary("Conversion rate", f.pct(rate, 2),
                             "{} of {} visitors".format(f.int_(conversions), f.int_(visitors)), cur, "text"),
        "cards": [
            f.card("Conversions", conversions, "", cur, "int"),
            f.card("Visitors", visitors, "", cur, "int"),
            f.card("Conversion rate", f.pct(rate, 2), "", cur, "text"),
            f.card("Non-converting", visitors - conversions, "", cur, "int"),
        ],
        "stats": [f.stat("One conversion every", f.num(visitors / conversions, 1) if conversions else "—"),
                  f.stat("Conversions per 1,000", f.num(rate * 10, 1))],
    }


# --------------------------------------------------------------------------- #
# 4. CPC
# --------------------------------------------------------------------------- #
def cpc_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    cost = _g(inputs, "cost", 5000)
    clicks = _g(inputs, "clicks", 250)
    cpc = cost / clicks if clicks else 0.0
    return _money_out(
        "Cost per click", cpc, "{} spent · {} clicks".format(f.money(cost, 0, cur), f.int_(clicks)), cur,
        cards=[f.card("Ad spend", cost, "", cur), f.card("Clicks", clicks, "", cur, "int"),
               f.card("CPC", cpc, "", cur, "currency2"),
               f.card("Cost per 1,000 clicks", cpc * 1000, "", cur)],
    )


# --------------------------------------------------------------------------- #
# 5. CPM
# --------------------------------------------------------------------------- #
def cpm_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    cost = _g(inputs, "cost", 5000)
    impressions = _g(inputs, "impressions", 100000)
    cpm = cost / impressions * 1000 if impressions else 0.0
    return _money_out(
        "Cost per mille (CPM)", cpm, "{} impressions".format(f.int_(impressions)), cur,
        cards=[f.card("Ad spend", cost, "", cur), f.card("Impressions", impressions, "", cur, "int"),
               f.card("CPM", cpm, "per 1,000 impressions", cur, "currency2"),
               f.card("Cost per impression", cost / impressions if impressions else 0.0, "", cur, "currency2")],
    )


# --------------------------------------------------------------------------- #
# 6. CTR
# --------------------------------------------------------------------------- #
def ctr_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    clicks = _g(inputs, "clicks", 250)
    impressions = _g(inputs, "impressions", 100000)
    ctr = clicks / impressions * 100 if impressions else 0.0
    return {
        "summary": f.summary("Click-through rate", f.pct(ctr, 3),
                             "{} clicks / {} impressions".format(f.int_(clicks), f.int_(impressions)), cur, "text"),
        "cards": [
            f.card("Clicks", clicks, "", cur, "int"),
            f.card("Impressions", impressions, "", cur, "int"),
            f.card("CTR", f.pct(ctr, 3), "", cur, "text"),
            f.card("Non-clicked impressions", impressions - clicks, "", cur, "int"),
        ],
        "stats": [f.stat("Clicks per 1,000 impressions", f.num(ctr * 10, 2))],
    }


# --------------------------------------------------------------------------- #
# 7. discount
# --------------------------------------------------------------------------- #
def discount_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    price = _g(inputs, "price", 2000)
    discount = _g(inputs, "discount", 15)
    saved = price * discount / 100.0
    final = price - saved
    return _money_out(
        "Final price", final, "you save {}".format(f.money(saved, 0, cur)), cur,
        cards=[f.card("Original price", price, "", cur), f.card("Discount", f.pct(discount, 2), "", cur, "text"),
               f.card("You save", saved, "", cur), f.card("Final price", final, "", cur)],
        tables={"breakup": f.table(
            ["Item", "Value"],
            [["Original price", f.money(price, 2, cur)], ["Discount", f.money(saved, 2, cur)],
             ["Final price", f.money(final, 2, cur)]], "Discount")},
    )


# --------------------------------------------------------------------------- #
# 8. profit margin
# --------------------------------------------------------------------------- #
def profit_margin(inputs, schema):
    cur = schema.get("currency", "INR")
    cost = _g(inputs, "cost", 800)
    price = _g(inputs, "price", 1000)
    profit = price - cost
    margin = profit / price * 100 if price else 0.0
    markup = profit / cost * 100 if cost else 0.0
    return {
        "summary": f.summary("Profit margin", f.pct(margin, 2), "profit {}".format(f.money(profit, 0, cur)), cur, "text"),
        "cards": [
            f.card("Cost price", cost, "", cur),
            f.card("Selling price", price, "", cur),
            f.card("Profit", profit, "", cur),
            f.card("Margin", f.pct(margin, 2), "profit ÷ price", cur, "text"),
        ],
        "stats": [f.stat("Markup", f.pct(markup, 2))],
    }


# --------------------------------------------------------------------------- #
# 9. markup
# --------------------------------------------------------------------------- #
def markup_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    cost = _g(inputs, "cost", 800)
    price = _g(inputs, "price", 1000)
    profit = price - cost
    markup = profit / cost * 100 if cost else 0.0
    margin = profit / price * 100 if price else 0.0
    return {
        "summary": f.summary("Markup", f.pct(markup, 2), "profit {}".format(f.money(profit, 0, cur)), cur, "text"),
        "cards": [
            f.card("Cost price", cost, "", cur),
            f.card("Selling price", price, "", cur),
            f.card("Markup", f.pct(markup, 2), "profit ÷ cost", cur, "text"),
            f.card("Profit", profit, "", cur),
        ],
        "stats": [f.stat("Margin", f.pct(margin, 2))],
    }


# --------------------------------------------------------------------------- #
# 10. revenue
# --------------------------------------------------------------------------- #
def revenue_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    units = _g(inputs, "units", 100)
    price = _g(inputs, "price", 250)
    revenue = units * price
    return _money_out(
        "Total revenue", revenue, "{} × {}".format(f.int_(units), f.money(price, 0, cur)), cur,
        cards=[f.card("Units sold", units, "", cur, "int"), f.card("Price per unit", price, "", cur),
               f.card("Revenue", revenue, "", cur),
               f.card("Revenue per day", revenue / 30.0, "if spread over 30 days", cur, "currency2")],
    )


# --------------------------------------------------------------------------- #
# 11. ROAS
# --------------------------------------------------------------------------- #
def roas_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    revenue = _g(inputs, "revenue", 50000)
    spend = _g(inputs, "ad_spend", 10000)
    roas = revenue / spend if spend else 0.0
    profit = revenue - spend
    return {
        "summary": f.summary("Return on ad spend", f.ratio(roas), "revenue {}".format(f.money(revenue, 0, cur)), cur, "text"),
        "cards": [
            f.card("Ad revenue", revenue, "", cur),
            f.card("Ad spend", spend, "", cur),
            f.card("ROAS", f.ratio(roas), "revenue ÷ spend", cur, "text"),
            f.card("Net profit", profit, "", cur),
        ],
        "stats": [f.stat("Break-even ROAS", "1.00x"), f.stat("Profit per ₹1 spent", f.money(roas, 2, cur))],
    }


# --------------------------------------------------------------------------- #
# 12. ROI
# --------------------------------------------------------------------------- #
def roi_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    investment = _g(inputs, "investment", 100000)
    value = _g(inputs, "final_value", 130000)
    gain = value - investment
    roi = gain / investment * 100 if investment else 0.0
    multiple = value / investment if investment else 0.0
    return {
        "summary": f.summary("Return on investment", f.pct(roi, 2), "net gain {}".format(f.money(gain, 0, cur)), cur, "text"),
        "cards": [
            f.card("Investment", investment, "", cur),
            f.card("Final value", value, "", cur),
            f.card("Net gain", gain, "", cur),
            f.card("ROI", f.pct(roi, 2), "", cur, "text"),
        ],
        "stats": [f.stat("Money multiple", f.ratio(multiple))],
    }


# --------------------------------------------------------------------------- #
# 13. salary (CTC to in-hand approximation, INR)
# --------------------------------------------------------------------------- #
def salary_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    ctc = _g(inputs, "ctc", 1200000)
    basic_pct = _g(inputs, "basic_pct", 50)
    pf_pct = _g(inputs, "pf", 12)
    prof_tax_m = _g(inputs, "prof_tax", 200)

    basic_annual = ctc * basic_pct / 100.0
    employer_pf = basic_annual * pf_pct / 100.0
    gratuity = basic_annual * 4.81 / 100.0
    gross = ctc - employer_pf - gratuity
    tax = _new_regime_tax(max(gross - 75000, 0.0))
    employee_pf = basic_annual * pf_pct / 100.0
    prof_tax = prof_tax_m * 12
    net = gross - tax - employee_pf - prof_tax
    monthly = net / 12.0
    return _money_out(
        "Monthly in-hand", monthly, "{} per year".format(f.money(net, 0, cur)), cur,
        cards=[
            f.card("Annual CTC", ctc, "", cur),
            f.card("Employer PF + gratuity", employer_pf + gratuity, "not paid monthly", cur),
            f.card("Income tax (new regime)", tax, "", cur),
            f.card("Net annual pay", net, "", cur),
        ],
        stats=[f.stat("Basic (monthly)", f.money(basic_annual / 12.0, 0, cur)),
               f.stat("Employee PF (annual)", f.money(employee_pf, 0, cur)),
               f.stat("Take-home %", f.pct(net / ctc * 100 if ctc else 0, 2))],
        tables={"breakup": f.table(
            ["Component", "Annual", "Monthly"],
            [["CTC", f.money(ctc, 0, cur), f.money(ctc / 12.0, 0, cur)],
             ["Employer PF", f.money(employer_pf, 0, cur), f.money(employer_pf / 12.0, 0, cur)],
             ["Gratuity", f.money(gratuity, 0, cur), f.money(gratuity / 12.0, 0, cur)],
             ["Gross salary", f.money(gross, 0, cur), f.money(gross / 12.0, 0, cur)],
             ["Income tax", f.money(tax, 0, cur), f.money(tax / 12.0, 0, cur)],
             ["Employee PF", f.money(employee_pf, 0, cur), f.money(employee_pf / 12.0, 0, cur)],
             ["Professional tax", f.money(prof_tax, 0, cur), f.money(prof_tax / 12.0, 0, cur)],
             ["Net in-hand", f.money(net, 0, cur), f.money(monthly, 0, cur)]], "CTC break-up")},
    )


# --------------------------------------------------------------------------- #
# 14. savings goal
# --------------------------------------------------------------------------- #
def savings_goal(inputs, schema):
    cur = schema.get("currency", "INR")
    goal = _g(inputs, "goal", 1000000)
    current = _g(inputs, "current", 100000)
    monthly = _g(inputs, "monthly", 20000)
    rate = _g(inputs, "rate", 7)
    r = rate / 100.0 / 12.0

    balance = current
    months = 0
    max_months = 1200
    while balance < goal and months < max_months:
        balance = balance * (1 + r) + monthly
        months += 1
    reached = balance >= goal
    invested = current + monthly * months
    interest = balance - invested
    years = months / 12.0

    if not reached and monthly <= 0 and r <= 0:
        return _money_out(
            "Goal not reachable", current,
            "Add a monthly contribution to reach {}".format(f.money(goal, 0, cur)), cur,
            cards=[f.card("Goal", goal, "", cur), f.card("Current savings", current, "", cur)],
        )
    return {
        "summary": f.summary("Time to goal", "{} years".format(f.num(years, 1)),
                             "{} months of {}".format(f.int_(months), f.money(monthly, 0, cur)), cur, "text"),
        "cards": [
            f.card("Goal amount", goal, "", cur),
            f.card("Current savings", current, "", cur),
            f.card("Monthly contribution", monthly, "", cur),
            f.card("Projected balance", balance, "after {} months".format(f.int_(months)), cur),
        ],
        "stats": [f.stat("Months", f.int_(months)), f.stat("Years", f.num(years, 1)),
                  f.stat("Total invested", f.money(invested, 0, cur)),
                  f.stat("Interest earned", f.money(interest, 0, cur))],
    }


# --------------------------------------------------------------------------- #
# 15. split bill
# --------------------------------------------------------------------------- #
def split_bill(inputs, schema):
    cur = schema.get("currency", "INR")
    bill = _g(inputs, "bill", 2000)
    people = max(_g(inputs, "people", 4), 1)
    tip_pct = _g(inputs, "tip", 10)
    tip = bill * tip_pct / 100.0
    total = bill + tip
    per_person = total / people
    return _money_out(
        "Each person pays", per_person, "{} people · total {}".format(f.int_(people), f.money(total, 0, cur)), cur,
        cards=[
            f.card("Bill", bill, "", cur),
            f.card("Tip", tip, "{}%".format(f.num(tip_pct, 1)), cur),
            f.card("Total", total, "", cur),
            f.card("Per person", per_person, "", cur, "currency2"),
        ],
    )


# --------------------------------------------------------------------------- #
# 16. tip
# --------------------------------------------------------------------------- #
def tip_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    bill = _g(inputs, "bill", 1000)
    tip_pct = _g(inputs, "tip", 15)
    people = max(_g(inputs, "people", 1), 1)
    tip = bill * tip_pct / 100.0
    total = bill + tip
    per_person = total / people
    return _money_out(
        "Tip amount", tip, "total {}".format(f.money(total, 0, cur)), cur,
        cards=[
            f.card("Bill", bill, "", cur),
            f.card("Tip", tip, "{}%".format(f.num(tip_pct, 1)), cur),
            f.card("Total to pay", total, "", cur),
            f.card("Per person", per_person, "{} ways".format(f.int_(people)), cur, "currency2"),
        ],
    )


# --------------------------------------------------------------------------- #
# 17. unit price
# --------------------------------------------------------------------------- #
def unit_price(inputs, schema):
    cur = schema.get("currency", "INR")
    price = _g(inputs, "price", 500)
    quantity = _g(inputs, "quantity", 4)
    unit = price / quantity if quantity else 0.0
    return _money_out(
        "Price per unit", unit, "{} for {}".format(f.money(price, 2, cur), f.num(quantity, 3)), cur,
        cards=[f.card("Total price", price, "", cur), f.card("Quantity", quantity, "", cur, "num"),
               f.card("Unit price", unit, "", cur, "currency2"),
               f.card("Price per 100 units", unit * 100, "", cur)],
    )


# --------------------------------------------------------------------------- #
# 18. VAT
# --------------------------------------------------------------------------- #
def vat_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    amount = _g(inputs, "amount", 1000)
    rate = _g(inputs, "rate", 18)
    mode = inputs.get("mode", "add")
    if mode == "remove":
        base = amount / (1 + rate / 100.0) if (1 + rate / 100.0) else 0.0
        vat = amount - base
        total = amount
    else:
        base = amount
        vat = amount * rate / 100.0
        total = amount + vat
    return _money_out(
        "VAT amount", vat, "{} at {}".format(f.pct(rate, 2), cur), cur,
        cards=[f.card("Net (ex-VAT)", base, "", cur, "currency2"),
               f.card("VAT", vat, "", cur, "currency2"),
               f.card("Gross (incl. VAT)", total, "", cur, "currency2"),
               f.card("Mode", "Add VAT" if mode != "remove" else "Remove VAT", "", cur, "text")],
        tables={"breakup": f.table(
            ["Item", "Amount"],
            [["Net amount", f.money(base, 2, cur)], ["VAT", f.money(vat, 2, cur)],
             ["Gross amount", f.money(total, 2, cur)]], "VAT break-up")},
    )


# --------------------------------------------------------------------------- #
# 19. freelance rate
# --------------------------------------------------------------------------- #
def freelance_rate_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    target = _g(inputs, "target_income", 1200000)
    expenses = _g(inputs, "expenses", 200000)
    weeks = _g(inputs, "weeks", 48)
    hours = _g(inputs, "hours_per_week", 40)
    billable = _g(inputs, "billable_pct", 70)
    billable_hours = weeks * hours * billable / 100.0
    needed = target + expenses
    hourly = needed / billable_hours if billable_hours else 0.0
    daily = hourly * 8
    return _money_out(
        "Hourly rate", hourly, "for {} billable hours / year".format(f.int_(billable_hours)), cur,
        cards=[
            f.card("Target income", target, "", cur),
            f.card("Business expenses", expenses, "", cur),
            f.card("Billable hours / year", billable_hours, "", cur, "int"),
            f.card("Hourly rate", hourly, "", cur, "currency2"),
        ],
        stats=[f.stat("Daily rate (8 h)", f.money(daily, 0, cur)),
               f.stat("Monthly target", f.money(target / 12.0, 0, cur)),
               f.stat("Weekly target", f.money(target / (weeks or 1), 0, cur))],
        tables={"rate": f.table(
            ["Basis", "Rate"],
            [["Hourly", f.money(hourly, 2, cur)], ["Daily (8 h)", f.money(daily, 2, cur)],
             ["Weekly ({} h)".format(f.num(hours, 0)), f.money(hourly * hours, 0, cur)],
             ["Monthly", f.money(hourly * hours * weeks / 12.0, 0, cur)]], "Suggested rates")},
    )


# --------------------------------------------------------------------------- #
# loan helpers
# --------------------------------------------------------------------------- #
def _loan_vm(label, principal, rate, months, cur):
    monthly = emi(principal, rate, months)
    total = monthly * months
    interest = total - principal
    rows = amortization(principal, rate, months)
    yearly = []
    year_no = 0
    paid_i = paid_p = 0.0
    for i, row in enumerate(rows, start=1):
        paid_i += row["interest"]
        paid_p += row["principal"]
        if i % 12 == 0 or i == months:
            year_no += 1
            yearly.append(["Year {}".format(year_no), f.money(paid_p, 0, cur),
                           f.money(paid_i, 0, cur), f.money(row["closing"], 0, cur)])
            paid_i = paid_p = 0.0
    return _money_out(
        label, monthly, "total interest {}".format(f.money(interest, 0, cur)), cur,
        cards=[
            f.card("Loan amount", principal, "", cur),
            f.card("Monthly EMI", monthly, "", cur, "currency2"),
            f.card("Total interest", interest, "", cur),
            f.card("Total payment", total, "", cur),
        ],
        stats=[f.stat("Tenure", "{} months".format(f.int_(months))),
               f.stat("Interest / principal", f.pct(interest / principal * 100 if principal else 0, 2))],
        tables={"schedule": f.table(
            ["Period", "Principal paid", "Interest paid", "Balance"],
            yearly, "Yearly repayment schedule")},
    )


# --------------------------------------------------------------------------- #
# 20. loan
# --------------------------------------------------------------------------- #
def loan_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    principal = _g(inputs, "principal", 500000)
    rate = _g(inputs, "rate", 10)
    years = _g(inputs, "years", 5)
    months = max(int(years * 12), 1)
    return _loan_vm("Monthly EMI", principal, rate, months, cur)


# --------------------------------------------------------------------------- #
# 21. mortgage
# --------------------------------------------------------------------------- #
def mortgage_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    price = _g(inputs, "home_price", 5000000)
    down = _g(inputs, "down_payment", 1000000)
    rate = _g(inputs, "rate", 8.5)
    years = _g(inputs, "years", 20)
    principal = max(price - down, 0.0)
    months = max(int(years * 12), 1)
    vm = _loan_vm("Monthly payment", principal, rate, months, cur)
    vm["cards"].append(f.card("Down payment", down, "{}% of price".format(
        f.num(down / price * 100 if price else 0, 1)), cur))
    return vm


# --------------------------------------------------------------------------- #
# 22. EMI
# --------------------------------------------------------------------------- #
def emi_calculator(inputs, schema):
    cur = schema.get("currency", "INR")
    principal = _g(inputs, "principal", 500000)
    rate = _g(inputs, "rate", 10)
    months = max(int(_g(inputs, "months", 60)), 1)
    return _loan_vm("Equated monthly instalment", principal, rate, months, cur)


# --------------------------------------------------------------------------- #
# invoice / quote builder
# --------------------------------------------------------------------------- #
def _parse_items(raw):
    items = []
    for line in (raw or "").split("\n"):
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in re.split(r"[|,]", line)]
        description = parts[0]
        qty = 1.0
        rate = 0.0
        if len(parts) >= 2:
            try:
                qty = f.numval(parts[1], 1.0)
            except Exception:  # noqa: BLE001
                qty = 1.0
        if len(parts) >= 3:
            try:
                rate = f.numval(parts[2], 0.0)
            except Exception:  # noqa: BLE001
                rate = 0.0
        items.append((description, qty, rate))
    return items


def _document_vm(inputs, schema, title, doc_label, cur):
    business = inputs.get("business") or "Your Company"
    client = inputs.get("client") or "Client"
    items = _parse_items(inputs.get("items"))
    tax_pct = _g(inputs, "tax", 18)
    discount_pct = _g(inputs, "discount", 0)

    subtotal = sum(qty * rate for _d, qty, rate in items)
    discount = subtotal * discount_pct / 100.0
    taxable = subtotal - discount
    tax = taxable * tax_pct / 100.0
    total = taxable + tax

    rows = [[d, f.num(qty, 2), f.money(rate, 2, cur), f.money(qty * rate, 2, cur)] for d, qty, rate in items]
    rows.append(["Subtotal", "", "", f.money(subtotal, 2, cur)])
    if discount_pct:
        rows.append(["Discount ({}%)".format(f.num(discount_pct, 1)), "", "", f.money(-discount, 2, cur)])
    rows.append(["{} ({}%)".format("Tax", f.num(tax_pct, 1)), "", "", f.money(tax, 2, cur)])
    rows.append(["Total", "", "", f.money(total, 2, cur)])

    lines = [title.upper(), "=" * len(title), "From: {}".format(business), "To:   {}".format(client), ""]
    for idx, (d, qty, rate) in enumerate(items, start=1):
        lines.append("{}. {:<30} {} x {} = {}".format(idx, d, f.num(qty, 2), f.money(rate, 2, cur),
                                                       f.money(qty * rate, 2, cur)))
    lines.append("")
    lines.append("Subtotal : {}".format(f.money(subtotal, 2, cur)))
    if discount_pct:
        lines.append("Discount : -{}".format(f.money(discount, 2, cur)))
    lines.append("Tax      : {}".format(f.money(tax, 2, cur)))
    lines.append("TOTAL    : {}".format(f.money(total, 2, cur)))
    text = "\n".join(lines)

    vm = _money_out(
        doc_label, total, "{} line item(s)".format(f.int_(len(items))), cur,
        cards=[f.card("Subtotal", subtotal, "", cur), f.card("Discount", discount, "", cur),
               f.card("Tax", tax, "", cur), f.card("Total", total, "", cur)],
        tables={"items": f.table(["Description", "Qty", "Rate", "Amount"], rows, "Line items")},
    )
    vm["output"] = {"label": title, "text": text}
    return vm


def invoice_generator(inputs, schema):
    cur = schema.get("currency", "INR")
    return _document_vm(inputs, schema, "Invoice", "Invoice total", cur)


def quote_generator(inputs, schema):
    cur = schema.get("currency", "INR")
    return _document_vm(inputs, schema, "Quotation", "Quote total", cur)


# --------------------------------------------------------------------------- #
# registry
# --------------------------------------------------------------------------- #
_DEFAULT_ITEMS = "Website design | 1 | 25000\nHosting (annual) | 1 | 6000\nMaintenance | 12 | 1500"

TOOLS = [
    _schema("break-even-calculator", "Break-even Calculator",
            "Find the sales volume and revenue where fixed and variable costs are covered.",
            "break-even calculator, fixed cost, contribution",
            [_number_field("fixed_cost", "Fixed costs", 200000, 0),
             _number_field("price", "Selling price per unit", 500, 0),
             _number_field("variable_cost", "Variable cost per unit", 300, 0)]),
    _schema("commission-calculator", "Commission Calculator",
            "Work out sales commission from a sale value and rate.",
            "commission calculator, sales commission",
            [_number_field("sales", "Sales value", 100000, 0),
             _number_field("rate", "Commission rate (%)", 5, 0),
             _number_field("deals", "Number of deals", 1, 0)]),
    _schema("conversion-rate", "Conversion Rate Calculator",
            "Convert visitors into a conversion percentage.",
            "conversion rate, cro",
            [_number_field("conversions", "Conversions", 250, 0),
             _number_field("visitors", "Visitors", 10000, 0)]),
    _schema("cpc-calculator", "CPC Calculator",
            "Cost per click from ad spend and clicks.",
            "cpc calculator, cost per click",
            [_number_field("cost", "Ad spend", 5000, 0),
             _number_field("clicks", "Clicks", 250, 0)]),
    _schema("cpm-calculator", "CPM Calculator",
            "Cost per thousand impressions from spend and impressions.",
            "cpm calculator, cost per mille",
            [_number_field("cost", "Ad spend", 5000, 0),
             _number_field("impressions", "Impressions", 100000, 0)]),
    _schema("ctr-calculator", "CTR Calculator",
            "Click-through rate from clicks and impressions.",
            "ctr calculator, click through rate",
            [_number_field("clicks", "Clicks", 250, 0),
             _number_field("impressions", "Impressions", 100000, 0)]),
    _schema("discount-calculator", "Discount Calculator",
            "Apply a percentage discount and see the final price and savings.",
            "discount calculator, sale price",
            [_number_field("price", "Original price", 2000, 0),
             _number_field("discount", "Discount (%)", 15, 0, 100)]),
    _schema("profit-margin", "Profit Margin Calculator",
            "Profit margin from cost and selling price.",
            "profit margin, gross margin",
            [_number_field("cost", "Cost price", 800, 0),
             _number_field("price", "Selling price", 1000, 0)]),
    _schema("markup-calculator", "Markup Calculator",
            "Markup percentage from cost and selling price.",
            "markup calculator, markup percentage",
            [_number_field("cost", "Cost price", 800, 0),
             _number_field("price", "Selling price", 1000, 0)]),
    _schema("revenue-calculator", "Revenue Calculator",
            "Total revenue from units sold and price per unit.",
            "revenue calculator, sales revenue",
            [_number_field("units", "Units sold", 100, 0),
             _number_field("price", "Price per unit", 250, 0)]),
    _schema("roas-calculator", "ROAS Calculator",
            "Return on ad spend — revenue generated per unit of ad spend.",
            "roas calculator, return on ad spend",
            [_number_field("revenue", "Ad revenue", 50000, 0),
             _number_field("ad_spend", "Ad spend", 10000, 0)]),
    _schema("roi-calculator", "ROI Calculator",
            "Return on investment from the amount invested and its final value.",
            "roi calculator, return on investment",
            [_number_field("investment", "Amount invested", 100000, 0),
             _number_field("final_value", "Final value", 130000, 0)]),
    _schema("salary-calculator", "Salary Calculator",
            "Approximate monthly in-hand pay from annual CTC (new tax regime, India).",
            "salary calculator, ctc to in hand",
            [_number_field("ctc", "Annual CTC", 1200000, 0),
             _number_field("basic_pct", "Basic (% of CTC)", 50, 0, 100),
             _number_field("pf", "PF (%)", 12, 0, 100),
             _number_field("prof_tax", "Professional tax / month", 200, 0)]),
    _schema("savings-goal", "Savings Goal Calculator",
            "How long a monthly contribution takes to reach a savings goal.",
            "savings goal calculator, time to goal",
            [_number_field("goal", "Goal amount", 1000000, 0),
             _number_field("current", "Current savings", 100000, 0),
             _number_field("monthly", "Monthly contribution", 20000, 0),
             _number_field("rate", "Annual return (%)", 7)]),
    _schema("split-bill", "Split Bill Calculator",
            "Split a restaurant bill, including tip, between any number of people.",
            "split bill calculator, share bill",
            [_number_field("bill", "Bill amount", 2000, 0),
             _number_field("people", "People", 4, 1),
             _number_field("tip", "Tip (%)", 10, 0)]),
    _schema("tip-calculator", "Tip Calculator",
            "Tip and total for a bill, optionally split between people.",
            "tip calculator, gratuity",
            [_number_field("bill", "Bill amount", 1000, 0),
             _number_field("tip", "Tip (%)", 15, 0),
             _number_field("people", "Split between", 1, 1)]),
    _schema("unit-price", "Unit Price Calculator",
            "Compare value by working out the price per unit.",
            "unit price calculator, price per unit",
            [_number_field("price", "Total price", 500, 0),
             _number_field("quantity", "Quantity", 4, 0)]),
    _schema("vat-calculator", "VAT Calculator",
            "Add VAT to, or extract VAT from, an amount.",
            "vat calculator, gst calculator, tax",
            [_number_field("amount", "Amount", 1000, 0),
             _number_field("rate", "VAT rate (%)", 18, 0),
             {"id": "mode", "label": "Mode", "type": "select", "default": "add",
              "options": [{"value": "add", "label": "Add VAT (exclusive)"},
                          {"value": "remove", "label": "Remove VAT (inclusive)"}]}]),
    _schema("freelance-rate-calculator", "Freelance Rate Calculator",
            "Turn a target income into an hourly rate based on billable hours.",
            "freelance rate calculator, hourly rate",
            [_number_field("target_income", "Target annual income", 1200000, 0),
             _number_field("expenses", "Annual business expenses", 200000, 0),
             _number_field("weeks", "Working weeks / year", 48, 1, 52),
             _number_field("hours_per_week", "Hours / week", 40, 0),
             _number_field("billable_pct", "Billable time (%)", 70, 0, 100)]),
    _schema("loan-calculator", "Loan Calculator",
            "Monthly EMI, total interest and a yearly repayment schedule for a loan.",
            "loan calculator, emi, interest",
            [_number_field("principal", "Loan amount", 500000, 0),
             _number_field("rate", "Annual interest rate (%)", 10),
             _number_field("years", "Tenure (years)", 5, 0)]),
    _schema("mortgage-calculator", "Mortgage Calculator",
            "Monthly payment and interest for a home loan after the down payment.",
            "mortgage calculator, home loan",
            [_number_field("home_price", "Home price", 5000000, 0),
             _number_field("down_payment", "Down payment", 1000000, 0),
             _number_field("rate", "Annual interest rate (%)", 8.5),
             _number_field("years", "Tenure (years)", 20, 0)]),
    _schema("emi-calculator", "EMI Calculator",
            "Equated monthly instalment, total interest and payment for any loan.",
            "emi calculator, equated monthly instalment",
            [_number_field("principal", "Loan amount", 500000, 0),
             _number_field("rate", "Annual interest rate (%)", 10),
             _number_field("months", "Tenure (months)", 60, 1)]),
    _schema("invoice-generator", "Invoice Generator",
            "Build a simple text invoice from line items, tax and discount.",
            "invoice generator, bill maker",
            [_text_field("business", "Your business", "Your Company", "Your Company"),
             _text_field("client", "Bill to", "Client", "Client name"),
             {"id": "items", "label": "Line items (Description | Qty | Rate)",
              "type": "textarea", "rows": 6, "default": _DEFAULT_ITEMS,
              "placeholder": "Design work | 2 | 5000"},
             _number_field("tax", "Tax (%)", 18, 0),
             _number_field("discount", "Discount (%)", 0, 0, 100)]),
    _schema("quote-generator", "Quote Generator",
            "Build a simple text quotation from line items, tax and discount.",
            "quote generator, estimate maker",
            [_text_field("business", "Your business", "Your Company", "Your Company"),
             _text_field("client", "Quote for", "Client", "Client name"),
             {"id": "items", "label": "Line items (Description | Qty | Rate)",
              "type": "textarea", "rows": 6, "default": _DEFAULT_ITEMS,
              "placeholder": "Design work | 2 | 5000"},
             _number_field("tax", "Tax (%)", 18, 0),
             _number_field("discount", "Discount (%)", 0, 0, 100)]),
]

TOOL_ENGINES = {
    "break-even-calculator": break_even_calculator,
    "commission-calculator": commission_calculator,
    "conversion-rate": conversion_rate,
    "cpc-calculator": cpc_calculator,
    "cpm-calculator": cpm_calculator,
    "ctr-calculator": ctr_calculator,
    "discount-calculator": discount_calculator,
    "profit-margin": profit_margin,
    "markup-calculator": markup_calculator,
    "revenue-calculator": revenue_calculator,
    "roas-calculator": roas_calculator,
    "roi-calculator": roi_calculator,
    "salary-calculator": salary_calculator,
    "savings-goal": savings_goal,
    "split-bill": split_bill,
    "tip-calculator": tip_calculator,
    "unit-price": unit_price,
    "vat-calculator": vat_calculator,
    "freelance-rate-calculator": freelance_rate_calculator,
    "loan-calculator": loan_calculator,
    "mortgage-calculator": mortgage_calculator,
    "emi-calculator": emi_calculator,
    "invoice-generator": invoice_generator,
    "quote-generator": quote_generator,
}
