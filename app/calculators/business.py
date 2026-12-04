"""Commerce, business, accounting and HR calculators.

Every engine returns a JSON-serialisable view model built with ``app.engine.format``.
Money is expressed in INR by convention.
"""
import math

from ..engine import format as f


# --------------------------------------------------------------------------- #
# shared helpers
# --------------------------------------------------------------------------- #
def _g(inputs, key, default=0.0):
    return f.numval(inputs.get(key), default)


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


def _irr(cashflows, lo=-0.9, hi=1.0):
    def npv(r):
        return sum(cf / ((1 + r) ** i) for i, cf in enumerate(cashflows))

    flo, fhi = npv(lo), npv(hi)
    if flo * fhi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2.0
        fm = npv(mid)
        if abs(fm) < 1e-7:
            return mid
        if flo * fm < 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2.0


# --------------------------------------------------------------------------- #
# 1. margin & markup
# --------------------------------------------------------------------------- #
def margin_markup(inputs, schema):
    cur = schema.get("currency", "INR")
    cost = _g(inputs, "cost", 800)
    price = _g(inputs, "price", 1000)
    profit = price - cost
    margin = profit / price * 100 if price else 0.0
    markup = profit / cost * 100 if cost else 0.0
    return {
        "summary": f.summary("Gross margin", f.pct(margin, 2), "markup {:.2f}%".format(markup), cur, "text"),
        "cards": [
            f.card("Profit per unit", profit, "selling − cost", cur),
            f.card("Margin", f.pct(margin, 2), "profit ÷ selling price", cur, "text"),
            f.card("Markup", f.pct(markup, 2), "profit ÷ cost price", cur, "text"),
        ],
        "tables": {"breakup": f.table(
            ["Item", "Value"],
            [["Cost price", f.money(cost, 2, cur)], ["Selling price", f.money(price, 2, cur)],
             ["Gross profit", f.money(profit, 2, cur)], ["Margin %", f.pct(margin, 2)],
             ["Markup %", f.pct(markup, 2)]], "Margin vs markup")},
    }


# --------------------------------------------------------------------------- #
# 2. break-even
# --------------------------------------------------------------------------- #
def break_even(inputs, schema):
    cur = schema.get("currency", "INR")
    fc = _g(inputs, "fixed_cost", 200000)
    price = _g(inputs, "price", 500)
    vc = _g(inputs, "variable_cost", 300)
    contribution = price - vc
    be_units = fc / contribution if contribution > 0 else 0.0
    be_revenue = be_units * price
    margin_pct = contribution / price * 100 if price else 0.0
    rows = []
    labels = []
    profit_data = []
    for u in range(0, int(be_units * 2) + 1, max(1, int(be_units / 10) or 1)):
        p = contribution * u - fc
        rows.append([f.int_(u), f.money(contribution * u, 0, cur), f.money(p, 0, cur)])
        labels.append(f.int_(u))
        profit_data.append(round(p))
    return {
        "summary": f.summary("Break-even point", f.int_(be_units), "{} units · {} revenue".format(
            f.int_(be_units), f.money(be_revenue, 0, cur)), cur, "text"),
        "cards": [
            f.card("Contribution per unit", contribution, "price − variable cost", cur),
            f.card("Break-even units", be_units, "", cur, "int"),
            f.card("Break-even revenue", be_revenue, "", cur),
            f.card("Contribution margin", f.pct(margin_pct, 2), "", cur, "text"),
        ],
        "chart": f.chart("line", labels, [{"label": "Profit", "data": profit_data, "fill": True}], True),
        "tables": {"units": f.table(["Units", "Contribution", "Profit / (loss)"], rows, "Profit at each volume")},
    }


# --------------------------------------------------------------------------- #
# 3. e-commerce profit
# --------------------------------------------------------------------------- #
def ecommerce_profit(inputs, schema):
    cur = schema.get("currency", "INR")
    price = _g(inputs, "price", 999)
    product = _g(inputs, "product_cost", 400)
    shipping = _g(inputs, "shipping", 60)
    commission = _g(inputs, "commission", 15)
    gateway = _g(inputs, "gateway", 2)
    ads = _g(inputs, "ads", 100)
    misc = _g(inputs, "misc", 20)
    comm_amt = price * commission / 100.0
    gateway_amt = price * gateway / 100.0
    total_cost = product + shipping + comm_amt + gateway_amt + ads + misc
    profit = price - total_cost
    margin = profit / price * 100 if price else 0.0
    roi = profit / total_cost * 100 if total_cost else 0.0
    return {
        "summary": f.summary("Net profit per order", profit, "margin {:.2f}%".format(margin), cur, "currency"),
        "cards": [
            f.card("Selling price", price, "", cur),
            f.card("Total cost", total_cost, "all-in per order", cur),
            f.card("Profit margin", f.pct(margin, 2), "", cur, "text"),
            f.card("ROI on cost", f.pct(roi, 2), "", cur, "text"),
        ],
        "tables": {"breakup": f.table(
            ["Item", "Amount"],
            [["Product cost", f.money(product, 2, cur)], ["Shipping", f.money(shipping, 2, cur)],
             ["Marketplace commission", f.money(comm_amt, 2, cur)], ["Payment gateway", f.money(gateway_amt, 2, cur)],
             ["Advertising", f.money(ads, 2, cur)], ["Miscellaneous", f.money(misc, 2, cur)],
             ["Total cost", f.money(total_cost, 2, cur)], ["Net profit", f.money(profit, 2, cur)]], "Per-order economics")},
    }


# --------------------------------------------------------------------------- #
# 4. depreciation
# --------------------------------------------------------------------------- #
def depreciation(inputs, schema):
    cur = schema.get("currency", "INR")
    cost = _g(inputs, "cost", 500000)
    salvage = _g(inputs, "salvage", 50000)
    life = max(int(_g(inputs, "life", 5)), 1)
    method = inputs.get("method", "slm")
    rate = _g(inputs, "rate", 20)
    rows = []
    labels = []
    values = []
    book = cost
    total_dep = 0.0
    if method == "wdv":
        for y in range(1, life + 1):
            dep = book * rate / 100.0
            if book - dep < salvage:
                dep = max(book - salvage, 0.0)
            closing = book - dep
            total_dep += dep
            rows.append([str(y), f.money(book, 0, cur), f.money(dep, 0, cur), f.money(closing, 0, cur)])
            labels.append("Y{}".format(y))
            values.append(round(closing))
            book = closing
    else:
        dep = (cost - salvage) / life if life else 0.0
        for y in range(1, life + 1):
            closing = book - dep
            total_dep += dep
            rows.append([str(y), f.money(book, 0, cur), f.money(dep, 0, cur), f.money(max(closing, salvage), 0, cur)])
            labels.append("Y{}".format(y))
            values.append(round(max(closing, salvage)))
            book = closing
    return {
        "summary": f.summary("Depreciation per year", rows[0][2] if rows else 0, "{} method".format(method.upper()), cur, "text"),
        "cards": [
            f.card("Asset cost", cost, "", cur),
            f.card("Salvage value", salvage, "", cur),
            f.card("Total depreciation", total_dep, "over {} years".format(life), cur),
            f.card("Book value at end", cost - total_dep, "", cur),
        ],
        "chart": f.chart("line", labels, [{"label": "Book value", "data": values, "fill": True}], True),
        "tables": {"year": f.table(["Year", "Opening", "Depreciation", "Closing"], rows, "Depreciation schedule")},
    }


# --------------------------------------------------------------------------- #
# 5. CTC to in-hand
# --------------------------------------------------------------------------- #
def ctc_in_hand(inputs, schema):
    cur = schema.get("currency", "INR")
    ctc = _g(inputs, "ctc", 1200000)
    basic_pct = _g(inputs, "basic_pct", 50)
    bonus = _g(inputs, "bonus", 0)
    prof_tax_m = _g(inputs, "prof_tax", 200)
    pf_pct = _g(inputs, "pf", 12)
    gratuity_pct = _g(inputs, "gratuity", 4.81)

    basic_annual = ctc * basic_pct / 100.0
    employer_pf = basic_annual * pf_pct / 100.0
    gratuity = basic_annual * gratuity_pct / 100.0
    gross = ctc - employer_pf - gratuity
    taxable = max(gross - bonus - 75000, 0.0)
    tax = _new_regime_tax(taxable)
    employee_pf = basic_annual * pf_pct / 100.0
    prof_tax = prof_tax_m * 12
    net_annual = gross - bonus - tax - employee_pf - prof_tax
    monthly = net_annual / 12.0
    return {
        "summary": f.summary("Monthly in-hand", monthly, "{} per year".format(f.money(net_annual, 0, cur)), cur),
        "cards": [
            f.card("Annual CTC", ctc, "", cur),
            f.card("Employer PF + gratuity", employer_pf + gratuity, "not paid monthly", cur),
            f.card("Income tax (new regime)", tax, "", cur),
            f.card("Net annual pay", net_annual, "", cur),
        ],
        "stats": [
            f.stat("Basic (monthly)", f.money(basic_annual / 12.0, 0, cur)),
            f.stat("Employee PF (annual)", f.money(employee_pf, 0, cur)),
            f.stat("Professional tax (annual)", f.money(prof_tax, 0, cur)),
            f.stat("Take-home %", f.pct(net_annual / ctc * 100 if ctc else 0, 2)),
        ],
        "tables": {"breakup": f.table(
            ["Component", "Annual", "Monthly"],
            [["CTC", f.money(ctc, 0, cur), f.money(ctc / 12.0, 0, cur)],
             ["Employer PF", f.money(employer_pf, 0, cur), f.money(employer_pf / 12.0, 0, cur)],
             ["Gratuity", f.money(gratuity, 0, cur), f.money(gratuity / 12.0, 0, cur)],
             ["Gross salary", f.money(gross, 0, cur), f.money(gross / 12.0, 0, cur)],
             ["Income tax", f.money(tax, 0, cur), f.money(tax / 12.0, 0, cur)],
             ["Employee PF", f.money(employee_pf, 0, cur), f.money(employee_pf / 12.0, 0, cur)],
             ["Professional tax", f.money(prof_tax, 0, cur), f.money(prof_tax / 12.0, 0, cur)],
             ["Net in-hand", f.money(net_annual, 0, cur), f.money(monthly, 0, cur)]], "CTC break-up")},
    }


# --------------------------------------------------------------------------- #
# 6. salary hike
# --------------------------------------------------------------------------- #
def salary_hike(inputs, schema):
    cur = schema.get("currency", "INR")
    current = _g(inputs, "current", 60000)
    hike = _g(inputs, "hike", 10)
    inflation = _g(inputs, "inflation", 6)
    new = current * (1 + hike / 100.0)
    real = ((1 + hike / 100.0) / (1 + inflation / 100.0) - 1) * 100
    return {
        "summary": f.summary("New monthly salary", new, "increase of {}".format(f.money(new - current, 0, cur)), cur),
        "cards": [
            f.card("Current salary", current, "", cur),
            f.card("Hike", f.pct(hike, 2), "", cur, "text"),
            f.card("Real hike", f.pct(real, 2), "after {}% inflation".format(inflation), cur, "text"),
            f.card("Annual gain", (new - current) * 12, "", cur),
        ],
        "tables": {"compare": f.table(
            ["Period", "Old", "New", "Difference"],
            [["Monthly", f.money(current, 0, cur), f.money(new, 0, cur), f.money(new - current, 0, cur)],
             ["Annual", f.money(current * 12, 0, cur), f.money(new * 12, 0, cur), f.money((new - current) * 12, 0, cur)]],
            "Old vs new")},
    }


# --------------------------------------------------------------------------- #
# 7. job offer comparison
# --------------------------------------------------------------------------- #
def job_offer_comparison(inputs, schema):
    cur = schema.get("currency", "INR")

    def net(ctc, bonus, pf_pct):
        basic = ctc * 0.5
        employer_pf = basic * pf_pct / 100.0
        gross = ctc - employer_pf
        tax = _new_regime_tax(max(gross - bonus - 75000, 0.0))
        employee_pf = basic * pf_pct / 100.0
        return gross - bonus - tax - employee_pf, gross

    a_ctc = _g(inputs, "a_ctc", 1200000)
    a_bonus = _g(inputs, "a_bonus", 100000)
    b_ctc = _g(inputs, "b_ctc", 1400000)
    b_bonus = _g(inputs, "b_bonus", 50000)
    pf_pct = _g(inputs, "pf", 12)
    a_net, _ = net(a_ctc, a_bonus, pf_pct)
    b_net, _ = net(b_ctc, b_bonus, pf_pct)
    winner = "Offer B" if b_net > a_net else ("Offer A" if a_net > b_net else "Tie")
    return {
        "summary": f.summary("Better offer (net)", winner, "difference {}".format(f.money(abs(b_net - a_net), 0, cur)), cur, "text"),
        "cards": [
            f.card("Offer A net / year", a_net, "CTC {}".format(f.short(a_ctc, cur)), cur),
            f.card("Offer B net / year", b_net, "CTC {}".format(f.short(b_ctc, cur)), cur),
            f.card("Offer A monthly", a_net / 12.0, "", cur),
            f.card("Offer B monthly", b_net / 12.0, "", cur),
        ],
        "tables": {"compare": f.table(
            ["Item", "Offer A", "Offer B"],
            [["Fixed CTC", f.money(a_ctc, 0, cur), f.money(b_ctc, 0, cur)],
             ["Bonus", f.money(a_bonus, 0, cur), f.money(b_bonus, 0, cur)],
             ["Net annual pay", f.money(a_net, 0, cur), f.money(b_net, 0, cur)],
             ["Net monthly pay", f.money(a_net / 12.0, 0, cur), f.money(b_net / 12.0, 0, cur)]], "Offer comparison")},
    }


# --------------------------------------------------------------------------- #
# 8. balance sheet
# --------------------------------------------------------------------------- #
def balance_sheet(inputs, schema):
    cur = schema.get("currency", "INR")
    cash = _g(inputs, "cash", 200000)
    receivables = _g(inputs, "receivables", 300000)
    inventory = _g(inputs, "inventory", 250000)
    fixed = _g(inputs, "fixed_assets", 900000)
    other = _g(inputs, "other_assets", 100000)
    payables = _g(inputs, "payables", 200000)
    st_debt = _g(inputs, "short_term_debt", 150000)
    lt_debt = _g(inputs, "long_term_debt", 500000)
    equity = _g(inputs, "equity", 600000)
    retained = _g(inputs, "retained", 300000)
    current_assets = cash + receivables + inventory
    total_assets = current_assets + fixed + other
    total_liab = payables + st_debt + lt_debt
    total_equity = equity + retained
    diff = total_assets - (total_liab + total_equity)
    return {
        "summary": f.summary("Total assets", total_assets, "balanced by {}".format(f.money(total_liab + total_equity, 0, cur)), cur),
        "cards": [
            f.card("Current assets", current_assets, "", cur),
            f.card("Non-current assets", fixed + other, "", cur),
            f.card("Total liabilities", total_liab, "", cur),
            f.card("Shareholders' equity", total_equity, "", cur),
            f.card("Difference (should be 0)", diff, "assets − (liab + equity)", cur),
        ],
        "tables": {
            "assets": f.table(["Assets", "Amount"],
                              [["Cash & equivalents", f.money(cash, 0, cur)], ["Receivables", f.money(receivables, 0, cur)],
                               ["Inventory", f.money(inventory, 0, cur)], ["Fixed assets", f.money(fixed, 0, cur)],
                               ["Other assets", f.money(other, 0, cur)], ["Total assets", f.money(total_assets, 0, cur)]], "Assets"),
            "liab": f.table(["Liabilities & equity", "Amount"],
                            [["Payables", f.money(payables, 0, cur)], ["Short-term debt", f.money(st_debt, 0, cur)],
                             ["Long-term debt", f.money(lt_debt, 0, cur)], ["Share capital", f.money(equity, 0, cur)],
                             ["Retained earnings", f.money(retained, 0, cur)],
                             ["Total liabilities & equity", f.money(total_liab + total_equity, 0, cur)]], "Liabilities & equity"),
        },
    }


# --------------------------------------------------------------------------- #
# 9. financial ratios
# --------------------------------------------------------------------------- #
def financial_ratio(inputs, schema):
    cur = schema.get("currency", "INR")
    ca = _g(inputs, "current_assets", 500000)
    inventory = _g(inputs, "inventory", 150000)
    cl = _g(inputs, "current_liabilities", 250000)
    debt = _g(inputs, "total_debt", 400000)
    equity = _g(inputs, "equity", 600000)
    revenue = _g(inputs, "revenue", 1500000)
    net_profit = _g(inputs, "net_profit", 150000)
    assets = _g(inputs, "total_assets", 1000000)
    cr = ca / cl if cl else 0.0
    qr = (ca - inventory) / cl if cl else 0.0
    de = debt / equity if equity else 0.0
    npm = net_profit / revenue * 100 if revenue else 0.0
    roa = net_profit / assets * 100 if assets else 0.0
    roe = net_profit / equity * 100 if equity else 0.0
    rows = [["Current ratio", f.ratio(cr), "≥ 1.5 healthy"], ["Quick ratio", f.ratio(qr), "≥ 1 healthy"],
            ["Debt-to-equity", f.ratio(de), "< 2 acceptable"], ["Net profit margin", f.pct(npm, 2), ""],
            ["Return on assets", f.pct(roa, 2), ""], ["Return on equity", f.pct(roe, 2), ""]]
    return {
        "summary": f.summary("Return on equity", f.pct(roe, 2), "net margin {:.2f}%".format(npm), cur, "text"),
        "cards": [
            f.card("Current ratio", f.ratio(cr), "", cur, "text"),
            f.card("Quick ratio", f.ratio(qr), "", cur, "text"),
            f.card("Debt-to-equity", f.ratio(de), "", cur, "text"),
            f.card("Net profit margin", f.pct(npm, 2), "", cur, "text"),
        ],
        "tables": {"ratios": f.table(["Ratio", "Value", "Benchmark"], rows, "Key financial ratios")},
    }


# --------------------------------------------------------------------------- #
# 10. cash-flow statement
# --------------------------------------------------------------------------- #
def cash_flow_statement(inputs, schema):
    cur = schema.get("currency", "INR")
    net_income = _g(inputs, "net_income", 300000)
    dep = _g(inputs, "depreciation", 80000)
    wc = _g(inputs, "working_capital_change", -40000)
    capex = _g(inputs, "capex", -200000)
    investments = _g(inputs, "investments", 50000)
    debt_raised = _g(inputs, "debt_raised", 150000)
    debt_repaid = _g(inputs, "debt_repaid", -80000)
    dividends = _g(inputs, "dividends", -60000)
    cfo = net_income + dep - wc
    cfi = capex + investments
    cff = debt_raised + debt_repaid + dividends
    net_change = cfo + cfi + cff
    return {
        "summary": f.summary("Net change in cash", net_change, "operating {} · investing {} · financing {}".format(
            f.money(cfo, 0, cur), f.money(cfi, 0, cur), f.money(cff, 0, cur)), cur),
        "cards": [
            f.card("Operating cash flow", cfo, "", cur),
            f.card("Investing cash flow", cfi, "", cur),
            f.card("Financing cash flow", cff, "", cur),
            f.card("Net change", net_change, "", cur),
        ],
        "tables": {"cf": f.table(
            ["Activity", "Line item", "Amount"],
            [["Operating", "Net income", f.money(net_income, 0, cur)], ["Operating", "Depreciation", f.money(dep, 0, cur)],
             ["Operating", "Working capital change", f.money(-wc, 0, cur)], ["Operating", "Net operating", f.money(cfo, 0, cur)],
             ["Investing", "Capital expenditure", f.money(capex, 0, cur)], ["Investing", "Investments", f.money(investments, 0, cur)],
             ["Investing", "Net investing", f.money(cfi, 0, cur)],
             ["Financing", "Debt raised", f.money(debt_raised, 0, cur)], ["Financing", "Debt repaid", f.money(debt_repaid, 0, cur)],
             ["Financing", "Dividends", f.money(dividends, 0, cur)], ["Financing", "Net financing", f.money(cff, 0, cur)],
             ["Net", "Change in cash", f.money(net_change, 0, cur)]], "Cash-flow statement")},
    }


# --------------------------------------------------------------------------- #
# 11. DuPont analysis
# --------------------------------------------------------------------------- #
def dupont(inputs, schema):
    cur = schema.get("currency", "INR")
    net_profit = _g(inputs, "net_profit", 150000)
    revenue = _g(inputs, "revenue", 1500000)
    assets = _g(inputs, "total_assets", 1000000)
    equity = _g(inputs, "equity", 600000)
    npm = net_profit / revenue if revenue else 0.0
    turnover = revenue / assets if assets else 0.0
    multiplier = assets / equity if equity else 0.0
    roe = npm * turnover * multiplier * 100
    return {
        "summary": f.summary("Return on equity", f.pct(roe, 2), "DuPont: {:.2%} × {:.2f} × {:.2f}".format(
            npm, turnover, multiplier), cur, "text"),
        "cards": [
            f.card("Net profit margin", f.pct(npm * 100, 2), "profit ÷ revenue", cur, "text"),
            f.card("Asset turnover", f.ratio(turnover), "revenue ÷ assets", cur, "text"),
            f.card("Equity multiplier", f.ratio(multiplier), "assets ÷ equity", cur, "text"),
            f.card("ROE", f.pct(roe, 2), "", cur, "text"),
        ],
        "tables": {"dupont": f.table(
            ["Component", "Value"],
            [["Net profit margin", f.pct(npm * 100, 2)], ["Asset turnover", f.ratio(turnover)],
             ["Equity multiplier", f.ratio(multiplier)], ["ROE (product)", f.pct(roe, 2)]], "Three-step DuPont")},
    }


# --------------------------------------------------------------------------- #
# 12. inventory valuation
# --------------------------------------------------------------------------- #
def inventory_valuation(inputs, schema):
    cur = schema.get("currency", "INR")
    o_units = _g(inputs, "opening_units", 500)
    o_cost = _g(inputs, "opening_cost", 250000)
    p_units = _g(inputs, "purchase_units", 1500)
    p_cost = _g(inputs, "purchase_cost", 850000)
    sold = _g(inputs, "sold_units", 1600)
    total_units = o_units + p_units
    total_cost = o_cost + p_cost
    avg = total_cost / total_units if total_units else 0.0
    cogs = avg * min(sold, total_units)
    closing_units = max(total_units - sold, 0)
    closing_value = avg * closing_units
    return {
        "summary": f.summary("Closing inventory value", closing_value, "{} units @ {}".format(
            f.int_(closing_units), f.money(avg, 2, cur)), cur),
        "cards": [
            f.card("Weighted average cost", avg, "per unit", cur, "currency2"),
            f.card("Cost of goods sold", cogs, "for {} units".format(f.int_(min(sold, total_units))), cur),
            f.card("Closing inventory", closing_value, "{} units".format(f.int_(closing_units)), cur),
            f.card("Units available", total_units, "", cur, "int"),
        ],
        "tables": {"valuation": f.table(
            ["Item", "Units", "Value"],
            [["Opening inventory", f.int_(o_units), f.money(o_cost, 0, cur)],
             ["Purchases", f.int_(p_units), f.money(p_cost, 0, cur)],
             ["Goods available", f.int_(total_units), f.money(total_cost, 0, cur)],
             ["Cost of goods sold", f.int_(min(sold, total_units)), f.money(cogs, 0, cur)],
             ["Closing inventory", f.int_(closing_units), f.money(closing_value, 0, cur)]], "Weighted-average valuation")},
    }


# --------------------------------------------------------------------------- #
# 13. time value of money
# --------------------------------------------------------------------------- #
def tvm(inputs, schema):
    cur = schema.get("currency", "INR")
    pv = _g(inputs, "present_value", 100000)
    fv = _g(inputs, "future_value", 200000)
    rate = _g(inputs, "rate", 10)
    years = max(_g(inputs, "years", 8), 0.0)
    computed_fv = pv * ((1 + rate / 100.0) ** years)
    computed_pv = fv / ((1 + rate / 100.0) ** years) if (1 + rate / 100.0) ** years else 0.0
    implied = ((fv / pv) ** (1 / years) - 1) * 100 if pv > 0 and fv > 0 and years > 0 else 0.0
    rows = []
    for y in range(0, int(years) + 1):
        rows.append([str(y), f.money(pv * ((1 + rate / 100.0) ** y), 0, cur),
                     f.money(fv / ((1 + rate / 100.0) ** (years - y)), 0, cur)])
    return {
        "summary": f.summary("Future value of present sum", computed_fv, "at {}% for {} years".format(rate, f.int_(years)), cur),
        "cards": [
            f.card("Future value", computed_fv, "", cur),
            f.card("Present value of future sum", computed_pv, "", cur),
            f.card("Implied annual return", f.pct(implied, 2), "between PV and FV", cur, "text"),
            f.card("Total compound gain", computed_fv - pv, "", cur),
        ],
        "tables": {"year": f.table(["Year", "FV from PV", "PV of FV"], rows, "Compounding & discounting")},
    }


# --------------------------------------------------------------------------- #
# 14. NPV / IRR
# --------------------------------------------------------------------------- #
def npv_irr(inputs, schema):
    cur = schema.get("currency", "INR")
    initial = _g(inputs, "initial", 500000)
    annual = _g(inputs, "cashflow", 150000)
    years = max(int(_g(inputs, "years", 5)), 1)
    rate = _g(inputs, "rate", 10)
    cfs = [-initial] + [annual] * years
    npv = sum(cf / ((1 + rate / 100.0) ** i) for i, cf in enumerate(cfs))
    irr = _irr(cfs)
    payback = initial / annual if annual > 0 else 0.0
    rows = []
    cum = -initial
    for i in range(years + 1):
        if i == 0:
            rows.append(["0", f.money(-initial, 0, cur), f.money(-initial, 0, cur), f.money(-initial, 0, cur)])
            continue
        df = 1 / ((1 + rate / 100.0) ** i)
        pv = annual * df
        cum += annual
        rows.append([str(i), f.money(annual, 0, cur), f.money(pv, 0, cur), f.money(cum, 0, cur)])
    return {
        "summary": f.summary("Net present value", npv, "IRR {}".format(f.pct(irr * 100, 2) if irr is not None else "—"), cur),
        "cards": [
            f.card("NPV @ {}%".format(rate), npv, "accept if > 0", cur),
            f.card("IRR", f.pct(irr * 100, 2) if irr is not None else "—", "", cur, "text"),
            f.card("Payback period", "{} years".format(f.num(payback, 2)), "", cur, "text"),
            f.card("Total cash inflow", annual * years, "", cur),
        ],
        "tables": {"cf": f.table(["Year", "Cash flow", "Discounted", "Cumulative"], rows, "Project cash flows")},
    }


# --------------------------------------------------------------------------- #
# 15. WACC
# --------------------------------------------------------------------------- #
def wacc(inputs, schema):
    cur = schema.get("currency", "INR")
    equity = _g(inputs, "equity", 7000000)
    debt = _g(inputs, "debt", 3000000)
    ke = _g(inputs, "cost_equity", 14)
    kd = _g(inputs, "cost_debt", 9)
    tax = _g(inputs, "tax", 25)
    total = equity + debt
    we = equity / total if total else 0.0
    wd = debt / total if total else 0.0
    after_tax_kd = kd * (1 - tax / 100.0)
    value = we * ke + wd * after_tax_kd
    return {
        "summary": f.summary("Weighted average cost of capital", f.pct(value, 2), "equity {:.1f}% · debt {:.1f}%".format(
            we * 100, wd * 100), cur, "text"),
        "cards": [
            f.card("Equity weight", f.pct(we * 100, 2), "", cur, "text"),
            f.card("Debt weight", f.pct(wd * 100, 2), "", cur, "text"),
            f.card("After-tax cost of debt", f.pct(after_tax_kd, 2), "", cur, "text"),
            f.card("WACC", f.pct(value, 2), "", cur, "text"),
        ],
        "tables": {"wacc": f.table(
            ["Component", "Weight", "Cost", "Contribution"],
            [["Equity", f.pct(we * 100, 2), f.pct(ke, 2), f.pct(we * ke, 2)],
             ["Debt (after tax)", f.pct(wd * 100, 2), f.pct(after_tax_kd, 2), f.pct(wd * after_tax_kd, 2)],
             ["WACC", "100%", "", f.pct(value, 2)]], "WACC computation")},
    }


# --------------------------------------------------------------------------- #
# 16. DCF valuation
# --------------------------------------------------------------------------- #
def dcf_valuation(inputs, schema):
    cur = schema.get("currency", "INR")
    fcf = _g(inputs, "fcf", 1000000)
    growth = _g(inputs, "growth", 10)
    discount = _g(inputs, "discount", 12)
    terminal_growth = _g(inputs, "terminal_growth", 4)
    years = max(int(_g(inputs, "years", 5)), 1)
    net_debt = _g(inputs, "net_debt", 2000000)
    rows = []
    pv_sum = 0.0
    cash = fcf
    for y in range(1, years + 1):
        cash = fcf * ((1 + growth / 100.0) ** y)
        pv = cash / ((1 + discount / 100.0) ** y)
        pv_sum += pv
        rows.append([str(y), f.money(cash, 0, cur), f.money(pv, 0, cur)])
    terminal = cash * (1 + terminal_growth / 100.0) / max((discount - terminal_growth) / 100.0, 0.0001)
    terminal_pv = terminal / ((1 + discount / 100.0) ** years)
    enterprise = pv_sum + terminal_pv
    equity_value = enterprise - net_debt
    return {
        "summary": f.summary("Equity value", equity_value, "enterprise value {}".format(f.short(enterprise, cur)), cur),
        "cards": [
            f.card("PV of forecast FCF", pv_sum, "{} years".format(years), cur),
            f.card("Terminal value (PV)", terminal_pv, "", cur),
            f.card("Enterprise value", enterprise, "", cur),
            f.card("Equity value", equity_value, "after net debt", cur),
        ],
        "tables": {"dcf": f.table(["Year", "Free cash flow", "Present value"], rows, "Discounted cash flows")},
    }


# --------------------------------------------------------------------------- #
# 17. working capital
# --------------------------------------------------------------------------- #
def working_capital(inputs, schema):
    cur = schema.get("currency", "INR")
    ca = _g(inputs, "current_assets", 600000)
    cl = _g(inputs, "current_liabilities", 350000)
    inventory = _g(inputs, "inventory", 150000)
    receivables = _g(inputs, "receivables", 200000)
    payables = _g(inputs, "payables", 120000)
    revenue = _g(inputs, "revenue", 1800000)
    cogs = _g(inputs, "cogs", 1200000)
    wc = ca - cl
    dio = inventory / cogs * 365 if cogs else 0.0
    dso = receivables / revenue * 365 if revenue else 0.0
    dpo = payables / cogs * 365 if cogs else 0.0
    cycle = dio + dso - dpo
    return {
        "summary": f.summary("Net working capital", wc, "operating cycle {:.0f} days".format(cycle), cur),
        "cards": [
            f.card("Current assets", ca, "", cur),
            f.card("Current liabilities", cl, "", cur),
            f.card("Net working capital", wc, "", cur),
            f.card("Cash conversion cycle", "{} days".format(f.int_(cycle)), "", cur, "text"),
        ],
        "stats": [
            f.stat("Days inventory (DIO)", "{} days".format(f.int_(dio))),
            f.stat("Days sales outstanding (DSO)", "{} days".format(f.int_(dso))),
            f.stat("Days payable outstanding (DPO)", "{} days".format(f.int_(dpo))),
        ],
        "tables": {"wc": f.table(
            ["Item", "Days", "Amount"],
            [["Inventory", f.int_(dio), f.money(inventory, 0, cur)],
             ["Receivables", f.int_(dso), f.money(receivables, 0, cur)],
             ["Payables", f.int_(dpo), f.money(payables, 0, cur)],
             ["Cash conversion cycle", f.int_(cycle), f.money(wc, 0, cur)]], "Working-capital cycle")},
    }


# --------------------------------------------------------------------------- #
# 18. leverage
# --------------------------------------------------------------------------- #
def leverage(inputs, schema):
    cur = schema.get("currency", "INR")
    sales = _g(inputs, "sales", 2000000)
    variable = _g(inputs, "variable_cost", 800000)
    fixed = _g(inputs, "fixed_cost", 500000)
    interest = _g(inputs, "interest", 100000)
    contribution = sales - variable
    ebit = contribution - fixed
    pbt = ebit - interest
    dol = contribution / ebit if ebit else 0.0
    dfl = ebit / pbt if pbt else 0.0
    dcl = dol * dfl
    return {
        "summary": f.summary("Degree of combined leverage", f.ratio(dcl), "DOL {} × DFL {}".format(f.ratio(dol), f.ratio(dfl)), cur, "text"),
        "cards": [
            f.card("Contribution", contribution, "", cur),
            f.card("EBIT", ebit, "", cur),
            f.card("Degree of operating leverage", f.ratio(dol), "", cur, "text"),
            f.card("Degree of financial leverage", f.ratio(dfl), "", cur, "text"),
        ],
        "tables": {"lev": f.table(
            ["Item", "Amount"],
            [["Sales", f.money(sales, 0, cur)], ["Variable cost", f.money(variable, 0, cur)],
             ["Contribution", f.money(contribution, 0, cur)], ["Fixed cost", f.money(fixed, 0, cur)],
             ["EBIT", f.money(ebit, 0, cur)], ["Interest", f.money(interest, 0, cur)], ["PBT", f.money(pbt, 0, cur)]],
            "Leverage computation")},
    }


# --------------------------------------------------------------------------- #
# 19. EOQ
# --------------------------------------------------------------------------- #
def eoq(inputs, schema):
    cur = schema.get("currency", "INR")
    demand = _g(inputs, "demand", 12000)
    order_cost = _g(inputs, "order_cost", 500)
    holding = _g(inputs, "holding_cost", 40)
    q = math.sqrt(2 * demand * order_cost / holding) if holding > 0 else 0.0
    orders = demand / q if q else 0.0
    ordering_total = orders * order_cost
    holding_total = q / 2.0 * holding
    total = ordering_total + holding_total
    return {
        "summary": f.summary("Economic order quantity", f.int_(q), "{} orders per year".format(f.num(orders, 1)), cur, "int"),
        "cards": [
            f.card("EOQ (units)", q, "", cur, "int"),
            f.card("Orders per year", orders, "", cur, "num"),
            f.card("Ordering cost / year", ordering_total, "", cur),
            f.card("Holding cost / year", holding_total, "", cur),
        ],
        "stats": [f.stat("Total inventory cost", f.money(total, 0, cur)),
                  f.stat("Average inventory", "{} units".format(f.int_(q / 2.0)))],
        "tables": {"eoq": f.table(
            ["Item", "Value"],
            [["Annual demand", f.int_(demand)], ["Order cost", f.money(order_cost, 0, cur)],
             ["Holding cost / unit", f.money(holding, 0, cur)], ["EOQ", f.int_(q)],
             ["Number of orders", f.num(orders, 1)], ["Total cost", f.money(total, 0, cur)]], "EOQ summary")},
    }


# --------------------------------------------------------------------------- #
# 20. business statistics
# --------------------------------------------------------------------------- #
def business_statistics(inputs, schema):
    cur = schema.get("currency", "INR")
    raw = inputs.get("values", "10, 20, 30, 40, 50")
    nums = []
    for part in str(raw).replace("\n", ",").split(","):
        part = part.strip()
        if part:
            try:
                nums.append(float(part))
            except ValueError:
                pass
    n = len(nums)
    mean = sum(nums) / n if n else 0.0
    srt = sorted(nums)
    if n:
        mid = n // 2
        median = srt[mid] if n % 2 else (srt[mid - 1] + srt[mid]) / 2.0
    else:
        median = 0.0
    var = sum((x - mean) ** 2 for x in nums) / n if n else 0.0
    sd = math.sqrt(var)
    freq = {}
    for x in nums:
        freq[x] = freq.get(x, 0) + 1
    mode = max(freq, key=freq.get) if freq else 0.0
    return {
        "summary": f.summary("Mean", mean, "of {} data points".format(n), cur, "num"),
        "cards": [
            f.card("Mean", mean, "", cur, "num"),
            f.card("Median", median, "", cur, "num"),
            f.card("Mode", mode, "", cur, "num"),
            f.card("Std. deviation", sd, "", cur, "num"),
        ],
        "stats": [
            f.stat("Count", f.int_(n)),
            f.stat("Sum", f.num(sum(nums), 2)),
            f.stat("Minimum", f.num(min(nums), 2) if nums else "—"),
            f.stat("Maximum", f.num(max(nums), 2) if nums else "—"),
            f.stat("Range", f.num((max(nums) - min(nums)) if nums else 0, 2)),
            f.stat("Variance", f.num(var, 2)),
        ],
    }


# --------------------------------------------------------------------------- #
# 21. linear programming
# --------------------------------------------------------------------------- #
def linear_programming(inputs, schema):
    cur = schema.get("currency", "INR")
    c1 = _g(inputs, "c1", 40)
    c2 = _g(inputs, "c2", 30)
    a1, b1, r1 = _g(inputs, "a1", 2), _g(inputs, "b1", 1), _g(inputs, "r1", 100)
    a2, b2, r2 = _g(inputs, "a2", 1), _g(inputs, "b2", 1), _g(inputs, "r2", 80)
    cands = [(0.0, 0.0)]
    if a1:
        cands.append((r1 / a1, 0.0))
    if b1:
        cands.append((0.0, r1 / b1))
    if a2:
        cands.append((r2 / a2, 0.0))
    if b2:
        cands.append((0.0, r2 / b2))
    det = a1 * b2 - a2 * b1
    if det:
        cands.append(((r1 * b2 - r2 * b1) / det, (a1 * r2 - a2 * r1) / det))
    feasible = [p for p in cands
                if p[0] >= -1e-9 and p[1] >= -1e-9
                and a1 * p[0] + b1 * p[1] <= r1 + 1e-9
                and a2 * p[0] + b2 * p[1] <= r2 + 1e-9]
    best = max(feasible, key=lambda p: c1 * p[0] + c2 * p[1]) if feasible else (0.0, 0.0)
    optimum = c1 * best[0] + c2 * best[1]
    rows = [[f.num(p[0], 2), f.num(p[1], 2), f.num(c1 * p[0] + c2 * p[1], 2)] for p in feasible]
    return {
        "summary": f.summary("Maximum objective value", optimum, "at x = {} , y = {}".format(f.num(best[0], 2), f.num(best[1], 2)), cur, "num"),
        "cards": [
            f.card("x (units)", best[0], "", cur, "num"),
            f.card("y (units)", best[1], "", cur, "num"),
            f.card("Objective", optimum, "max {}x + {}y".format(f.num(c1), f.num(c2)), cur, "num"),
            f.card("Feasible vertices", len(feasible), "", cur, "int"),
        ],
        "tables": {"vertices": f.table(["x", "y", "Objective"], rows, "Corner-point evaluation")},
    }


# --------------------------------------------------------------------------- #
# 22. customer lifetime value
# --------------------------------------------------------------------------- #
def clv(inputs, schema):
    cur = schema.get("currency", "INR")
    aov = _g(inputs, "aov", 1500)
    freq = _g(inputs, "frequency", 6)
    lifespan = _g(inputs, "lifespan", 3)
    margin = _g(inputs, "margin", 30)
    discount = _g(inputs, "discount", 10)
    annual_revenue = aov * freq
    gross = annual_revenue * margin / 100.0
    clv_simple = gross * lifespan
    r = discount / 100.0
    clv_disc = 0.0
    for y in range(1, int(lifespan) + 1):
        clv_disc += gross / ((1 + r) ** y)
    ratio = clv_simple / aov if aov else 0.0
    return {
        "summary": f.summary("Customer lifetime value", clv_simple, "discounted value {}".format(f.short(clv_disc, cur)), cur),
        "cards": [
            f.card("Annual revenue per customer", annual_revenue, "", cur),
            f.card("Annual gross profit", gross, "", cur),
            f.card("CLV (simple)", clv_simple, "", cur),
            f.card("CLV (discounted)", clv_disc, "at {}%".format(discount), cur),
        ],
        "stats": [f.stat("Lifetime revenue", f.money(annual_revenue * lifespan, 0, cur)),
                  f.stat("CLV to AOV ratio", f.ratio(ratio))],
        "tables": {"clv": f.table(
            ["Year", "Revenue", "Gross profit", "Discounted profit"],
            [[str(y), f.money(annual_revenue, 0, cur), f.money(gross, 0, cur),
              f.money(gross / ((1 + r) ** y), 0, cur)] for y in range(1, int(lifespan) + 1)],
            "Year-wise customer value")},
    }


# --------------------------------------------------------------------------- #
# 23. price elasticity
# --------------------------------------------------------------------------- #
def price_elasticity(inputs, schema):
    cur = schema.get("currency", "INR")
    p1 = _g(inputs, "price1", 100)
    q1 = _g(inputs, "qty1", 1000)
    p2 = _g(inputs, "price2", 120)
    q2 = _g(inputs, "qty2", 850)
    dq = (q2 - q1) / ((q1 + q2) / 2.0) * 100 if (q1 + q2) else 0.0
    dp = (p2 - p1) / ((p1 + p2) / 2.0) * 100 if (p1 + p2) else 0.0
    ped = dq / dp if dp else 0.0
    kind = "elastic" if abs(ped) > 1 else ("unitary" if abs(ped) == 1 else "inelastic")
    revenue1 = p1 * q1
    revenue2 = p2 * q2
    return {
        "summary": f.summary("Price elasticity of demand", f.num(ped, 2), "demand is {}".format(kind), cur, "num"),
        "cards": [
            f.card("Initial revenue", revenue1, "", cur),
            f.card("New revenue", revenue2, "", cur),
            f.card("Revenue change", revenue2 - revenue1, "", cur),
            f.card("Elasticity", f.num(ped, 2), kind, cur, "num"),
        ],
        "stats": [f.stat("% change in quantity", f.pct(dq, 2)), f.stat("% change in price", f.pct(dp, 2))],
    }


# --------------------------------------------------------------------------- #
# 24. market size
# --------------------------------------------------------------------------- #
def market_size(inputs, schema):
    cur = schema.get("currency", "INR")
    population = _g(inputs, "population", 10000000)
    segment = _g(inputs, "segment", 40)
    penetration = _g(inputs, "penetration", 25)
    spend = _g(inputs, "spend", 5000)
    tam = population * spend
    sam = tam * segment / 100.0
    som = sam * penetration / 100.0
    customers = population * segment / 100.0 * penetration / 100.0
    return {
        "summary": f.summary("Serviceable obtainable market", som, "from a TAM of {}".format(f.short(tam, cur)), cur),
        "cards": [
            f.card("TAM", tam, "population × annual spend", cur),
            f.card("SAM", sam, "{}% of TAM".format(segment), cur),
            f.card("SOM", som, "{}% of SAM".format(penetration), cur),
            f.card("Addressable customers", customers, "", cur, "int"),
        ],
        "tables": {"funnel": f.table(
            ["Level", "Customers", "Value"],
            [["Population", f.int_(population), f.money(tam, 0, cur)],
             ["Target segment", f.int_(population * segment / 100.0), f.money(sam, 0, cur)],
             ["Reachable (SOM)", f.int_(customers), f.money(som, 0, cur)]], "TAM / SAM / SOM")},
    }


# --------------------------------------------------------------------------- #
# 25. salary structure
# --------------------------------------------------------------------------- #
def salary_structure(inputs, schema):
    cur = schema.get("currency", "INR")
    ctc = _g(inputs, "ctc", 1200000)
    basic_pct = _g(inputs, "basic_pct", 40)
    hra_pct = _g(inputs, "hra_pct", 50)
    pf_pct = _g(inputs, "pf", 12)
    basic = ctc * basic_pct / 100.0
    hra = basic * hra_pct / 100.0
    employer_pf = basic * pf_pct / 100.0
    gratuity = basic * 4.81 / 100.0
    special = max(ctc - basic - hra - employer_pf - gratuity, 0.0)
    gross = basic + hra + special
    rows = [["Basic", f.money(basic, 0, cur), f.pct(basic_pct, 0)],
            ["HRA", f.money(hra, 0, cur), f.pct(hra / ctc * 100 if ctc else 0, 1)],
            ["Special allowance", f.money(special, 0, cur), f.pct(special / ctc * 100 if ctc else 0, 1)],
            ["Employer PF", f.money(employer_pf, 0, cur), f.pct(employer_pf / ctc * 100 if ctc else 0, 1)],
            ["Gratuity", f.money(gratuity, 0, cur), f.pct(gratuity / ctc * 100 if ctc else 0, 1)],
            ["Total CTC", f.money(ctc, 0, cur), "100%"]]
    return {
        "summary": f.summary("Monthly gross salary", gross / 12.0, "basic {} / month".format(f.money(basic / 12.0, 0, cur)), cur),
        "cards": [
            f.card("Basic (annual)", basic, "", cur),
            f.card("HRA (annual)", hra, "", cur),
            f.card("Special allowance", special, "", cur),
            f.card("Gross (annual)", gross, "", cur),
        ],
        "tables": {"structure": f.table(["Component", "Annual", "% of CTC"], rows, "Salary structure")},
    }


# --------------------------------------------------------------------------- #
# 26. payroll payslip
# --------------------------------------------------------------------------- #
def payroll_payslip(inputs, schema):
    cur = schema.get("currency", "INR")
    basic = _g(inputs, "basic", 30000)
    hra = _g(inputs, "hra", 12000)
    allowances = _g(inputs, "allowances", 8000)
    pf = _g(inputs, "pf", 3600)
    prof_tax = _g(inputs, "prof_tax", 200)
    tax = _g(inputs, "tax", 5000)
    gross = basic + hra + allowances
    deductions = pf + prof_tax + tax
    net = gross - deductions
    annual = net * 12
    return {
        "summary": f.summary("Net monthly pay", net, "gross {}".format(f.money(gross, 0, cur)), cur),
        "cards": [
            f.card("Gross earnings", gross, "", cur),
            f.card("Total deductions", deductions, "", cur),
            f.card("Net pay", net, "", cur),
            f.card("Annual net", annual, "", cur),
        ],
        "tables": {
            "earnings": f.table(["Earnings", "Amount"],
                                [["Basic", f.money(basic, 0, cur)], ["HRA", f.money(hra, 0, cur)],
                                 ["Other allowances", f.money(allowances, 0, cur)], ["Gross", f.money(gross, 0, cur)]], "Earnings"),
            "deductions": f.table(["Deductions", "Amount"],
                                  [["Provident fund", f.money(pf, 0, cur)], ["Professional tax", f.money(prof_tax, 0, cur)],
                                   ["Income tax (TDS)", f.money(tax, 0, cur)], ["Total", f.money(deductions, 0, cur)]], "Deductions"),
        },
    }


# --------------------------------------------------------------------------- #
# 27. ESI
# --------------------------------------------------------------------------- #
def esi(inputs, schema):
    cur = schema.get("currency", "INR")
    wage = _g(inputs, "wage", 18000)
    employee = wage * 0.75 / 100.0
    employer = wage * 3.25 / 100.0
    eligible = wage <= 21000
    return {
        "summary": f.summary("Monthly ESI contribution", employee + employer, "employee {} + employer {}".format(
            f.money(employee, 0, cur), f.money(employer, 0, cur)), cur),
        "cards": [
            f.card("Employee contribution", employee, "0.75% of gross wage", cur),
            f.card("Employer contribution", employer, "3.25% of gross wage", cur),
            f.card("Total contribution", employee + employer, "", cur),
            f.card("ESIC eligibility", "Eligible" if eligible else "Above ₹21,000 — not covered", "", cur, "text"),
        ],
        "tables": {"esi": f.table(
            ["Component", "Rate", "Amount"],
            [["Employee", "0.75%", f.money(employee, 2, cur)], ["Employer", "3.25%", f.money(employer, 2, cur)],
             ["Total", "4.00%", f.money(employee + employer, 2, cur)]], "ESI break-up")},
    }


# --------------------------------------------------------------------------- #
# 28. statutory bonus
# --------------------------------------------------------------------------- #
def statutory_bonus(inputs, schema):
    cur = schema.get("currency", "INR")
    wage = _g(inputs, "wage", 15000)
    rate = _g(inputs, "rate", 8.33)
    months = _g(inputs, "months", 12)
    ceiling = 7000
    base = min(wage, ceiling)
    annual = base * rate / 100.0 * months
    return {
        "summary": f.summary("Statutory bonus payable", annual, "at {}% for {} months".format(rate, f.int_(months)), cur),
        "cards": [
            f.card("Eligible wage base", base, "capped at ₹7,000/month", cur),
            f.card("Bonus rate", f.pct(rate, 2), "8.33% – 20%", cur, "text"),
            f.card("Monthly bonus", annual / months if months else 0.0, "", cur),
            f.card("Annual bonus", annual, "", cur),
        ],
        "stats": [f.stat("Minimum bonus (8.33%)", f.money(base * 8.33 / 100.0 * months, 0, cur)),
                  f.stat("Maximum bonus (20%)", f.money(base * 20 / 100.0 * months, 0, cur))],
    }


# --------------------------------------------------------------------------- #
# 29. full & final settlement
# --------------------------------------------------------------------------- #
def fnf_settlement(inputs, schema):
    cur = schema.get("currency", "INR")
    salary = _g(inputs, "salary", 40000)
    days_worked = _g(inputs, "days_worked", 15)
    leave_days = _g(inputs, "leave_days", 10)
    notice_shortfall = _g(inputs, "notice_shortfall", 0)
    other_deductions = _g(inputs, "deductions", 0)
    per_day = salary / 30.0
    earned = per_day * days_worked
    leave_encash = per_day * leave_days
    notice_recovery = per_day * notice_shortfall
    gross = earned + leave_encash
    net = gross - notice_recovery - other_deductions
    return {
        "summary": f.summary("Net full & final settlement", net, "gross payable {}".format(f.money(gross, 0, cur)), cur),
        "cards": [
            f.card("Salary for days worked", earned, "{} days".format(f.int_(days_worked)), cur),
            f.card("Leave encashment", leave_encash, "{} days".format(f.int_(leave_days)), cur),
            f.card("Notice pay recovery", notice_recovery, "{} days".format(f.int_(notice_shortfall)), cur),
            f.card("Net settlement", net, "", cur),
        ],
        "tables": {"fnf": f.table(
            ["Item", "Amount"],
            [["Days worked", f.money(earned, 0, cur)], ["Leave encashment", f.money(leave_encash, 0, cur)],
             ["Gross", f.money(gross, 0, cur)], ["Notice recovery", f.money(-notice_recovery, 0, cur)],
             ["Other deductions", f.money(-other_deductions, 0, cur)], ["Net payable", f.money(net, 0, cur)]], "F&F statement")},
    }


# --------------------------------------------------------------------------- #
# 30. leave encashment
# --------------------------------------------------------------------------- #
def leave_encashment(inputs, schema):
    cur = schema.get("currency", "INR")
    salary = _g(inputs, "salary", 40000)
    leave_days = _g(inputs, "leave_days", 15)
    basis = _g(inputs, "basis", 26)
    per_day = salary / basis if basis else 0.0
    amount = per_day * leave_days
    return {
        "summary": f.summary("Leave encashment amount", amount, "{} days @ {}".format(f.int_(leave_days), f.money(per_day, 2, cur)), cur),
        "cards": [
            f.card("Monthly salary", salary, "", cur),
            f.card("Per-day wage", per_day, "÷ {} days".format(f.int_(basis)), cur, "currency2"),
            f.card("Leave days", leave_days, "", cur, "int"),
            f.card("Encashment", amount, "", cur),
        ],
        "tables": {"leave": f.table(["Item", "Value"],
                                    [["Encashable days", f.int_(leave_days)], ["Per-day wage", f.money(per_day, 2, cur)],
                                     ["Amount payable", f.money(amount, 2, cur)]], "Leave encashment")},
    }


# --------------------------------------------------------------------------- #
# 31. overtime pay
# --------------------------------------------------------------------------- #
def overtime_pay(inputs, schema):
    cur = schema.get("currency", "INR")
    salary = _g(inputs, "salary", 30000)
    hours = _g(inputs, "hours", 20)
    multiplier = _g(inputs, "multiplier", 2)
    work_days = _g(inputs, "work_days", 26)
    hourly = salary / (work_days * 8) if work_days else 0.0
    amount = hourly * hours * multiplier
    return {
        "summary": f.summary("Overtime pay", amount, "{} hours @ {}×".format(f.int_(hours), f.num(multiplier, 1)), cur),
        "cards": [
            f.card("Regular hourly wage", hourly, "÷ ({} × 8)".format(f.int_(work_days)), cur, "currency2"),
            f.card("Overtime rate", hourly * multiplier, "{}× regular".format(f.num(multiplier, 1)), cur, "currency2"),
            f.card("Overtime hours", hours, "", cur, "num"),
            f.card("Overtime pay", amount, "", cur),
        ],
        "tables": {"ot": f.table(["Item", "Value"],
                                 [["Basic monthly wage", f.money(salary, 0, cur)], ["Hourly wage", f.money(hourly, 2, cur)],
                                  ["Overtime hourly rate", f.money(hourly * multiplier, 2, cur)],
                                  ["Overtime pay", f.money(amount, 2, cur)]], "Overtime calculation")},
    }


# --------------------------------------------------------------------------- #
# 32. salary arrears
# --------------------------------------------------------------------------- #
def salary_arrears(inputs, schema):
    cur = schema.get("currency", "INR")
    old = _g(inputs, "old_salary", 30000)
    new = _g(inputs, "new_salary", 35000)
    months = _g(inputs, "months", 6)
    diff = new - old
    arrears = diff * months
    return {
        "summary": f.summary("Total arrears payable", arrears, "{} months × {}".format(f.int_(months), f.money(diff, 0, cur)), cur),
        "cards": [
            f.card("Old monthly salary", old, "", cur),
            f.card("Revised monthly salary", new, "", cur),
            f.card("Monthly difference", diff, "", cur),
            f.card("Arrears", arrears, "for {} months".format(f.int_(months)), cur),
        ],
        "tables": {"arrears": f.table(
            ["Month", "Old", "New", "Arrears"],
            [[str(m), f.money(old, 0, cur), f.money(new, 0, cur), f.money(diff, 0, cur)]
             for m in range(1, int(months) + 1)] or [["—", "—", "—", "—"]], "Month-wise arrears")},
    }


# --------------------------------------------------------------------------- #
# 33. retrenchment / VRS
# --------------------------------------------------------------------------- #
def retrenchment_vrs(inputs, schema):
    cur = schema.get("currency", "INR")
    salary = _g(inputs, "salary", 40000)
    years = _g(inputs, "years", 8)
    days_per_year = _g(inputs, "days_per_year", 15)
    exgratia = _g(inputs, "exgratia", 0)
    statutory = salary / 30.0 * days_per_year * years
    total = statutory + exgratia
    return {
        "summary": f.summary("Total compensation", total, "statutory {}".format(f.money(statutory, 0, cur)), cur),
        "cards": [
            f.card("Monthly salary", salary, "", cur),
            f.card("Years of service", years, "", cur, "num"),
            f.card("Statutory retrenchment", statutory, "{} days per year".format(f.int_(days_per_year)), cur),
            f.card("Ex-gratia / VRS", exgratia, "", cur),
        ],
        "stats": [f.stat("Per-year compensation", f.money(salary / 30.0 * days_per_year, 0, cur)),
                  f.stat("Tax-free limit", "₹5,00,000 (VRS)", "")],
    }


# --------------------------------------------------------------------------- #
# 34. notice period
# --------------------------------------------------------------------------- #
def notice_period(inputs, schema):
    cur = schema.get("currency", "INR")
    salary = _g(inputs, "salary", 40000)
    notice_days = _g(inputs, "notice_days", 30)
    served = _g(inputs, "served", 10)
    per_day = salary / 30.0
    shortfall = max(notice_days - served, 0)
    recovery = per_day * shortfall
    return {
        "summary": f.summary("Notice pay recovery", recovery, "{} days short".format(f.int_(shortfall)), cur),
        "cards": [
            f.card("Notice period", "{} days".format(f.int_(notice_days)), "", cur, "text"),
            f.card("Days served", served, "", cur, "num"),
            f.card("Shortfall", shortfall, "", cur, "num"),
            f.card("Recovery amount", recovery, "", cur),
        ],
        "tables": {"notice": f.table(
            ["Item", "Value"],
            [["Monthly salary", f.money(salary, 0, cur)], ["Per-day wage", f.money(per_day, 2, cur)],
             ["Shortfall days", f.int_(shortfall)], ["Recovery", f.money(recovery, 2, cur)]], "Notice pay")},
    }


# --------------------------------------------------------------------------- #
# 35. attrition rate
# --------------------------------------------------------------------------- #
def attrition_rate(inputs, schema):
    cur = schema.get("currency", "INR")
    opening = _g(inputs, "opening", 200)
    additions = _g(inputs, "additions", 30)
    exits = _g(inputs, "exits", 25)
    closing = opening + additions - exits
    avg = (opening + closing) / 2.0
    rate = exits / avg * 100 if avg else 0.0
    retention = 100 - rate
    return {
        "summary": f.summary("Attrition rate", f.pct(rate, 2), "retention {}".format(f.pct(retention, 2)), cur, "text"),
        "cards": [
            f.card("Opening headcount", opening, "", cur, "int"),
            f.card("Additions", additions, "", cur, "int"),
            f.card("Exits", exits, "", cur, "int"),
            f.card("Average headcount", avg, "", cur, "num"),
        ],
        "stats": [f.stat("Closing headcount", f.int_(closing)), f.stat("Retention rate", f.pct(retention, 2))],
        "tables": {"attrition": f.table(
            ["Metric", "Value"],
            [["Opening", f.int_(opening)], ["Additions", f.int_(additions)], ["Exits", f.int_(exits)],
             ["Closing", f.int_(closing)], ["Average", f.num(avg, 1)], ["Attrition %", f.pct(rate, 2)]], "Attrition summary")},
    }


# --------------------------------------------------------------------------- #
# 36. cost of attrition
# --------------------------------------------------------------------------- #
def cost_of_attrition(inputs, schema):
    cur = schema.get("currency", "INR")
    exits = _g(inputs, "exits", 20)
    recruitment = _g(inputs, "recruitment", 25000)
    training = _g(inputs, "training", 20000)
    lost_productivity = _g(inputs, "lost_productivity", 40000)
    vacancy_cost = _g(inputs, "vacancy_cost", 15000)
    per_hire = recruitment + training + lost_productivity + vacancy_cost
    total = per_hire * exits
    return {
        "summary": f.summary("Total cost of attrition", total, "{} exits × {}".format(f.int_(exits), f.money(per_hire, 0, cur)), cur),
        "cards": [
            f.card("Recruitment cost", recruitment * exits, "per exit {}".format(f.money(recruitment, 0, cur)), cur),
            f.card("Training cost", training * exits, "", cur),
            f.card("Lost productivity", lost_productivity * exits, "", cur),
            f.card("Cost per exit", per_hire, "", cur),
        ],
        "tables": {"coa": f.table(
            ["Cost component", "Per exit", "Total"],
            [["Recruitment", f.money(recruitment, 0, cur), f.money(recruitment * exits, 0, cur)],
             ["Training", f.money(training, 0, cur), f.money(training * exits, 0, cur)],
             ["Lost productivity", f.money(lost_productivity, 0, cur), f.money(lost_productivity * exits, 0, cur)],
             ["Vacancy cost", f.money(vacancy_cost, 0, cur), f.money(vacancy_cost * exits, 0, cur)],
             ["Total", f.money(per_hire, 0, cur), f.money(total, 0, cur)]], "Cost of attrition")},
    }


# --------------------------------------------------------------------------- #
# 37. true employee cost
# --------------------------------------------------------------------------- #
def true_employee_cost(inputs, schema):
    cur = schema.get("currency", "INR")
    ctc = _g(inputs, "ctc", 1200000)
    workspace = _g(inputs, "workspace", 120000)
    equipment = _g(inputs, "equipment", 60000)
    benefits = _g(inputs, "benefits", 50000)
    training = _g(inputs, "training", 30000)
    overhead = workspace + equipment + benefits + training
    total = ctc + overhead
    return {
        "summary": f.summary("True annual employee cost", total, "{} above CTC".format(f.money(overhead, 0, cur)), cur),
        "cards": [
            f.card("CTC", ctc, "", cur),
            f.card("Overhead", overhead, "", cur),
            f.card("True cost", total, "", cur),
            f.card("Monthly true cost", total / 12.0, "", cur),
        ],
        "tables": {"cost": f.table(
            ["Component", "Annual"],
            [["Salary (CTC)", f.money(ctc, 0, cur)], ["Workspace", f.money(workspace, 0, cur)],
             ["Equipment", f.money(equipment, 0, cur)], ["Benefits", f.money(benefits, 0, cur)],
             ["Training", f.money(training, 0, cur)], ["Total", f.money(total, 0, cur)]], "True cost of employment")},
    }


# --------------------------------------------------------------------------- #
# 38. merit increase
# --------------------------------------------------------------------------- #
def merit_increase(inputs, schema):
    cur = schema.get("currency", "INR")
    salary = _g(inputs, "salary", 60000)
    merit = _g(inputs, "merit", 8)
    market = _g(inputs, "market", 2)
    promotion = _g(inputs, "promotion", 0)
    total_pct = merit + market + promotion
    new = salary * (1 + total_pct / 100.0)
    return {
        "summary": f.summary("Revised salary", new, "total increase {:.2f}%".format(total_pct), cur),
        "cards": [
            f.card("Current salary", salary, "", cur),
            f.card("Merit increase", f.pct(merit, 2), "", cur, "text"),
            f.card("Market adjustment", f.pct(market, 2), "", cur, "text"),
            f.card("Total increase", f.pct(total_pct, 2), "", cur, "text"),
        ],
        "tables": {"merit": f.table(
            ["Component", "%", "Amount"],
            [["Merit", f.pct(merit, 2), f.money(salary * merit / 100.0, 0, cur)],
             ["Market", f.pct(market, 2), f.money(salary * market / 100.0, 0, cur)],
             ["Promotion", f.pct(promotion, 2), f.money(salary * promotion / 100.0, 0, cur)],
             ["New salary", f.pct(total_pct, 2), f.money(new, 0, cur)]], "Merit increase")},
    }


# --------------------------------------------------------------------------- #
# 39. bell curve
# --------------------------------------------------------------------------- #
def bell_curve(inputs, schema):
    cur = schema.get("currency", "INR")
    employees = _g(inputs, "employees", 100)
    mean = _g(inputs, "mean", 3.0)
    sd = _g(inputs, "sd", 0.5)
    if sd <= 0:
        sd = 0.5
    buckets = []
    labels = []
    counts = []
    for i in range(-3, 4):
        rating = mean + i * sd
        density = math.exp(-0.5 * i * i) / math.sqrt(2 * math.pi)
        count = employees * density * sd
        labels.append("{:.1f}".format(rating))
        counts.append(round(count, 1))
        buckets.append(["{:.2f} – {:.2f}".format(rating - sd / 2, rating + sd / 2),
                        "{:.1f}σ".format(i), f.num(count, 1),
                        f.pct(count / employees * 100 if employees else 0, 1)])
    return {
        "summary": f.summary("Expected distribution", "{} employees".format(f.int_(employees)),
                             "mean {:.1f} · std dev {:.2f}".format(mean, sd), cur, "text"),
        "cards": [
            f.card("Team size", employees, "", cur, "int"),
            f.card("Mean rating", mean, "", cur, "num"),
            f.card("Std. deviation", sd, "", cur, "num"),
            f.card("Top performers (≥4.5)", employees * 0.067, "~6.7% above +1σ", cur, "int"),
        ],
        "chart": f.chart("bar", labels, [{"label": "Employees", "data": counts}], False),
        "tables": {"curve": f.table(["Rating band", "Deviation", "Employees", "% of team"], buckets, "Forced-distribution bell curve")},
    }


# --------------------------------------------------------------------------- #
# 40. manpower planning
# --------------------------------------------------------------------------- #
def manpower_planning(inputs, schema):
    cur = schema.get("currency", "INR")
    current = _g(inputs, "current", 200)
    growth = _g(inputs, "growth", 15)
    attrition = _g(inputs, "attrition", 12)
    lead_time = _g(inputs, "lead_time", 45)
    target = current * (1 + growth / 100.0)
    attrition_losses = current * attrition / 100.0
    gross_hires = (target - current) + attrition_losses
    return {
        "summary": f.summary("Gross hiring required", gross_hires, "to reach {} employees".format(f.int_(target)), cur, "num"),
        "cards": [
            f.card("Current headcount", current, "", cur, "int"),
            f.card("Target headcount", target, "after {}% growth".format(growth), cur, "num"),
            f.card("Attrition losses", attrition_losses, "{}%".format(attrition), cur, "num"),
            f.card("Net additions", target - current, "", cur, "num"),
        ],
        "stats": [f.stat("Gross hires", f.num(gross_hires, 1)),
                  f.stat("Hiring lead time", "{} days".format(f.int_(lead_time))),
                  f.stat("Monthly hiring run-rate", f.num(gross_hires / 12.0, 2))],
        "tables": {"plan": f.table(
            ["Item", "Headcount"],
            [["Opening", f.int_(current)], ["Growth requirement", f.num(target - current, 1)],
             ["Replacement hiring", f.num(attrition_losses, 1)], ["Gross hiring", f.num(gross_hires, 1)]], "Manpower plan")},
    }


# --------------------------------------------------------------------------- #
# 41. recruitment funnel
# --------------------------------------------------------------------------- #
def recruitment_funnel(inputs, schema):
    cur = schema.get("currency", "INR")
    applicants = _g(inputs, "applicants", 1000)
    screen = _g(inputs, "screen", 40)
    interview = _g(inputs, "interview", 50)
    offer = _g(inputs, "offer", 25)
    accept = _g(inputs, "accept", 80)
    screened = applicants * screen / 100.0
    interviewed = screened * interview / 100.0
    offered = interviewed * offer / 100.0
    hired = offered * accept / 100.0
    rows = [["Applicants", f.int_(applicants), "100%"],
            ["Screened", f.int_(screened), f.pct(screen, 1)],
            ["Interviewed", f.int_(interviewed), f.pct(interview, 1)],
            ["Offered", f.int_(offered), f.pct(offer, 1)],
            ["Hired", f.int_(hired), f.pct(accept, 1)]]
    return {
        "summary": f.summary("Final hires", hired, "from {} applicants".format(f.int_(applicants)), cur, "int"),
        "cards": [
            f.card("Applicants", applicants, "", cur, "int"),
            f.card("Interviewed", interviewed, "", cur, "int"),
            f.card("Offers made", offered, "", cur, "int"),
            f.card("Hires", hired, "", cur, "int"),
        ],
        "stats": [f.stat("Overall conversion", f.pct(hired / applicants * 100 if applicants else 0, 2)),
                  f.stat("Applicants per hire", f.ratio(applicants / hired if hired else 0))],
        "tables": {"funnel": f.table(["Stage", "Count", "Stage conversion"], rows, "Recruitment funnel")},
    }


# --------------------------------------------------------------------------- #
# 42. absenteeism
# --------------------------------------------------------------------------- #
def absenteeism(inputs, schema):
    cur = schema.get("currency", "INR")
    employees = _g(inputs, "employees", 100)
    work_days = _g(inputs, "work_days", 22)
    lost_days = _g(inputs, "lost_days", 120)
    total_days = employees * work_days
    rate = lost_days / total_days * 100 if total_days else 0.0
    cost = _g(inputs, "daily_cost", 1500) * lost_days
    return {
        "summary": f.summary("Absenteeism rate", f.pct(rate, 2), "{} lost mandays".format(f.int_(lost_days)), cur, "text"),
        "cards": [
            f.card("Total mandays", total_days, "", cur, "int"),
            f.card("Lost mandays", lost_days, "", cur, "int"),
            f.card("Absenteeism rate", f.pct(rate, 2), "", cur, "text"),
            f.card("Cost of absence", cost, "", cur),
        ],
        "stats": [f.stat("Average days lost per employee", f.num(lost_days / employees if employees else 0, 2)),
                  f.stat("Attendance rate", f.pct(100 - rate, 2))],
    }


# --------------------------------------------------------------------------- #
# 43. training ROI
# --------------------------------------------------------------------------- #
def training_roi(inputs, schema):
    cur = schema.get("currency", "INR")
    cost = _g(inputs, "cost", 200000)
    employees = _g(inputs, "employees", 20)
    monthly_gain = _g(inputs, "monthly_gain", 2000)
    months = _g(inputs, "months", 12)
    benefit = employees * monthly_gain * months
    net = benefit - cost
    roi = net / cost * 100 if cost else 0.0
    bcr = benefit / cost if cost else 0.0
    return {
        "summary": f.summary("Training ROI", f.pct(roi, 2), "net benefit {}".format(f.money(net, 0, cur)), cur, "text"),
        "cards": [
            f.card("Training cost", cost, "", cur),
            f.card("Total benefit", benefit, "{} employees × {} months".format(f.int_(employees), f.int_(months)), cur),
            f.card("Net benefit", net, "", cur),
            f.card("Benefit-cost ratio", f.ratio(bcr), "", cur, "text"),
        ],
        "tables": {"roi": f.table(
            ["Item", "Value"],
            [["Cost", f.money(cost, 0, cur)], ["Benefit", f.money(benefit, 0, cur)],
             ["Net benefit", f.money(net, 0, cur)], ["ROI", f.pct(roi, 2)], ["BCR", f.ratio(bcr)]], "Training ROI")},
    }


# --------------------------------------------------------------------------- #
# 44. gig delivery driver earnings
# --------------------------------------------------------------------------- #
def gig_delivery(inputs, schema):
    cur = schema.get("currency", "INR")
    orders = _g(inputs, "orders", 20)
    per_order = _g(inputs, "per_order", 35)
    tips = _g(inputs, "tips", 100)
    days = _g(inputs, "days", 26)
    fuel = _g(inputs, "fuel", 150)
    other = _g(inputs, "other", 50)
    daily_gross = orders * per_order + tips
    daily_net = daily_gross - fuel - other
    monthly_gross = daily_gross * days
    monthly_net = daily_net * days
    return {
        "summary": f.summary("Monthly net earnings", monthly_net, "gross {}".format(f.money(monthly_gross, 0, cur)), cur),
        "cards": [
            f.card("Daily gross", daily_gross, "{} orders".format(f.int_(orders)), cur),
            f.card("Daily costs", fuel + other, "", cur),
            f.card("Daily net", daily_net, "", cur),
            f.card("Monthly net", monthly_net, "{} days".format(f.int_(days)), cur),
        ],
        "stats": [f.stat("Earnings per order", f.money(daily_gross / orders if orders else 0, 2, cur)),
                  f.stat("Monthly orders", f.int_(orders * days))],
        "tables": {"gig": f.table(
            ["Item", "Per day", "Per month"],
            [["Order pay", f.money(orders * per_order, 0, cur), f.money(orders * per_order * days, 0, cur)],
             ["Tips", f.money(tips, 0, cur), f.money(tips * days, 0, cur)],
             ["Fuel", f.money(-fuel, 0, cur), f.money(-fuel * days, 0, cur)],
             ["Other costs", f.money(-other, 0, cur), f.money(-other * days, 0, cur)],
             ["Net earnings", f.money(daily_net, 0, cur), f.money(monthly_net, 0, cur)]], "Gig earnings")},
    }


# --------------------------------------------------------------------------- #
# 45. YouTube / Instagram earnings
# --------------------------------------------------------------------------- #
def creator_earnings(inputs, schema):
    cur = schema.get("currency", "INR")
    views = _g(inputs, "views", 500000)
    rpm = _g(inputs, "rpm", 40)
    sponsors = _g(inputs, "sponsors", 2)
    sponsor_rate = _g(inputs, "sponsor_rate", 25000)
    affiliate = _g(inputs, "affiliate", 5000)
    ad_revenue = views / 1000.0 * rpm
    sponsor_revenue = sponsors * sponsor_rate
    total = ad_revenue + sponsor_revenue + affiliate
    return {
        "summary": f.summary("Total monthly earnings", total, "ads {} + sponsors {}".format(
            f.short(ad_revenue, cur), f.short(sponsor_revenue, cur)), cur),
        "cards": [
            f.card("Ad revenue", ad_revenue, "{} views @ ₹{} RPM".format(f.int_(views), f.num(rpm, 0)), cur),
            f.card("Sponsorships", sponsor_revenue, "{} deals".format(f.int_(sponsors)), cur),
            f.card("Affiliate / other", affiliate, "", cur),
            f.card("Annual estimate", total * 12, "", cur),
        ],
        "tables": {"rev": f.table(
            ["Source", "Monthly", "Annual"],
            [["Ad revenue (AdSense / Reels)", f.money(ad_revenue, 0, cur), f.money(ad_revenue * 12, 0, cur)],
             ["Brand sponsorships", f.money(sponsor_revenue, 0, cur), f.money(sponsor_revenue * 12, 0, cur)],
             ["Affiliate / merchandise", f.money(affiliate, 0, cur), f.money(affiliate * 12, 0, cur)],
             ["Total", f.money(total, 0, cur), f.money(total * 12, 0, cur)]], "Creator income")},
    }


# --------------------------------------------------------------------------- #
# 46. freelancer hourly rate
# --------------------------------------------------------------------------- #
def freelancer_rate(inputs, schema):
    cur = schema.get("currency", "INR")
    target = _g(inputs, "target", 1200000)
    expenses = _g(inputs, "expenses", 120000)
    tax = _g(inputs, "tax", 20)
    hours = _g(inputs, "hours", 25)
    weeks = _g(inputs, "weeks", 48)
    pre_tax = (target + expenses) / max(1 - tax / 100.0, 0.0001)
    billable = max(hours * weeks, 1)
    rate = pre_tax / billable
    return {
        "summary": f.summary("Minimum hourly rate", rate, "for {} billable hours / year".format(f.int_(billable)), cur, "currency2"),
        "cards": [
            f.card("Target take-home", target, "", cur),
            f.card("Business expenses", expenses, "", cur),
            f.card("Required revenue", pre_tax, "gross of {}% tax".format(tax), cur),
            f.card("Hourly rate", rate, "", cur, "currency2"),
        ],
        "stats": [f.stat("Billable hours / week", f.num(hours, 1)),
                  f.stat("Working weeks", f.int_(weeks)),
                  f.stat("Day rate (8 h)", f.money(rate * 8, 0, cur)),
                  f.stat("Monthly revenue needed", f.money(pre_tax / 12.0, 0, cur))],
        "tables": {"rate": f.table(
            ["Item", "Value"],
            [["Desired annual income", f.money(target, 0, cur)],
             ["Business expenses", f.money(expenses, 0, cur)],
             ["Tax provision ({}%)".format(f.int_(tax)), f.money(pre_tax - target - expenses, 0, cur)],
             ["Gross annual revenue", f.money(pre_tax, 0, cur)],
             ["Billable hours", f.int_(billable)],
             ["Hourly rate", f.money(rate, 2, cur)]], "Freelance rate build-up")},
    }


# --------------------------------------------------------------------------- #
# engineering
# --------------------------------------------------------------------------- #
ENGINES = {
    "margin-markup": margin_markup,
    "break-even": break_even,
    "ecommerce-profit": ecommerce_profit,
    "depreciation": depreciation,
    "ctc-in-hand": ctc_in_hand,
    "salary-hike": salary_hike,
    "job-offer-comparison": job_offer_comparison,
    "balance-sheet": balance_sheet,
    "financial-ratio": financial_ratio,
    "cash-flow-statement": cash_flow_statement,
    "dupont-analysis": dupont,
    "inventory-valuation": inventory_valuation,
    "time-value-of-money": tvm,
    "npv-irr": npv_irr,
    "wacc": wacc,
    "dcf-valuation": dcf_valuation,
    "working-capital": working_capital,
    "leverage": leverage,
    "eoq": eoq,
    "business-statistics": business_statistics,
    "linear-programming": linear_programming,
    "customer-lifetime-value": clv,
    "price-elasticity": price_elasticity,
    "market-size": market_size,
    "salary-structure": salary_structure,
    "payroll-payslip": payroll_payslip,
    "esi": esi,
    "statutory-bonus": statutory_bonus,
    "full-and-final-settlement": fnf_settlement,
    "leave-encashment": leave_encashment,
    "overtime-pay": overtime_pay,
    "salary-arrears": salary_arrears,
    "retrenchment-vrs": retrenchment_vrs,
    "notice-period": notice_period,
    "attrition-rate": attrition_rate,
    "cost-of-attrition": cost_of_attrition,
    "true-employee-cost": true_employee_cost,
    "merit-increase": merit_increase,
    "bell-curve": bell_curve,
    "manpower-planning": manpower_planning,
    "recruitment-funnel": recruitment_funnel,
    "absenteeism": absenteeism,
    "training-roi": training_roi,
    "gig-delivery": gig_delivery,
    "creator-earnings": creator_earnings,
    "freelancer-rate": freelancer_rate,
}


def _schema(slug, engine, title, description, keywords, inputs, related, content, highlights=None):
    return {
        "slug": slug, "engine": engine, "category": "commerce",
        "title": title, "h1": title, "description": description, "keywords": keywords,
        "highlights": highlights or [],
        "inputs": inputs, "related": related, "content": content,
    }


def _content(how, formula, howto, faqs):
    return {"how_it_works": how, "formula": formula, "how_to": howto, "faq": faqs}


SCHEMAS = [
    _schema(
        "margin-markup-calculator", "margin-markup",
        "Margin vs Markup Calculator",
        "Convert cost price and selling price into gross margin and markup percentages.",
        "margin calculator, markup calculator, gross margin, profit percentage",
        [
            {"id": "cost", "label": "Cost price", "type": "number", "default": 800, "unit": "currency", "min": 0, "max": 10000000, "step": 10, "slider": True},
            {"id": "price", "label": "Selling price", "type": "number", "default": 1000, "unit": "currency", "min": 0, "max": 10000000, "step": 10, "slider": True},
        ],
        ["break-even-calculator", "ecommerce-profit-calculator", "financial-ratio-calculator"],
        _content(["Gross profit is selling price minus cost price. Margin is profit as a share of selling price; markup is profit as a share of cost."],
                 "Margin = (Price − Cost) ÷ Price;  Markup = (Price − Cost) ÷ Cost",
                 ["Enter what you paid for the product.", "Enter the selling price.", "Compare the margin and markup to check your pricing."],
                 [{"q": "What is the difference between margin and markup?", "a": "Margin is based on the selling price and markup is based on the cost. A 20% margin is a 25% markup."},
                  {"q": "Why does margin matter?", "a": "Margin shows how much of each rupee of sales is profit, which drives break-even and net income."}]),
    ),
    _schema(
        "break-even-calculator", "break-even",
        "Break-Even Point Calculator",
        "Find the units and revenue needed to cover fixed and variable costs.",
        "break even calculator, bep, contribution margin, fixed cost",
        [
            {"id": "fixed_cost", "label": "Fixed costs", "type": "number", "default": 200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "price", "label": "Selling price per unit", "type": "number", "default": 500, "unit": "currency", "min": 1, "max": 1000000, "step": 10, "slider": True},
            {"id": "variable_cost", "label": "Variable cost per unit", "type": "number", "default": 300, "unit": "currency", "min": 0, "max": 1000000, "step": 10, "slider": True},
        ],
        ["margin-markup-calculator", "ecommerce-profit-calculator", "leverage-calculator"],
        _content(["Contribution per unit is price minus variable cost. Break-even is fixed costs divided by contribution."],
                 "Break-even units = Fixed cost ÷ (Price − Variable cost)",
                 ["Enter your total fixed costs.", "Enter the selling price and variable cost per unit.", "Read the break-even units and revenue."],
                 [{"q": "What is contribution margin?", "a": "It is price minus variable cost: the amount each sale contributes to covering fixed costs."},
                  {"q": "What if contribution is negative?", "a": "You lose money on every sale; raise the price or cut variable costs."}]),
    ),
    _schema(
        "ecommerce-profit-calculator", "ecommerce-profit",
        "E-commerce Profit Calculator",
        "See true per-order profit after marketplace commission, shipping, gateway fees and ads.",
        "ecommerce profit calculator, marketplace fees, net margin, online seller",
        [
            {"id": "price", "label": "Selling price", "type": "number", "default": 999, "unit": "currency", "min": 1, "max": 1000000, "step": 10, "slider": True},
            {"id": "product_cost", "label": "Product cost", "type": "number", "default": 400, "unit": "currency", "min": 0, "max": 1000000, "step": 10},
            {"id": "shipping", "label": "Shipping cost", "type": "number", "default": 60, "unit": "currency", "min": 0, "max": 10000, "step": 5},
            {"id": "commission", "label": "Marketplace commission", "type": "number", "default": 15, "unit": "percent", "min": 0, "max": 50, "step": 0.5},
            {"id": "gateway", "label": "Payment gateway", "type": "number", "default": 2, "unit": "percent", "min": 0, "max": 10, "step": 0.5},
            {"id": "ads", "label": "Ad cost per order", "type": "number", "default": 100, "unit": "currency", "min": 0, "max": 10000, "step": 5},
            {"id": "misc", "label": "Miscellaneous", "type": "number", "default": 20, "unit": "currency", "min": 0, "max": 10000, "step": 5},
        ],
        ["margin-markup-calculator", "break-even-calculator", "price-elasticity-calculator"],
        _content(["All fees and costs are subtracted from the selling price to give net profit per order."],
                 "Net profit = Price − (Product + Shipping + Commission% + Gateway% + Ads + Misc)",
                 ["Enter your selling price and product cost.", "Add marketplace, gateway and advertising costs.", "Check the net margin before you scale ad spend."],
                 [{"q": "What margin is healthy for e-commerce?", "a": "Aim for 15–25% net margin after all fees; low-margin sellers need high volume."},
                  {"q": "Are returns included?", "a": "Add expected return/refund losses under miscellaneous to keep margins realistic."}]),
    ),
    _schema(
        "depreciation-calculator", "depreciation",
        "Depreciation Calculator (SLM & WDV)",
        "Compute straight-line and written-down-value depreciation with a year-wise schedule.",
        "depreciation calculator, slm, wdv, written down value, fixed assets",
        [
            {"id": "cost", "label": "Asset cost", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "salvage", "label": "Salvage value", "type": "number", "default": 50000, "unit": "currency", "min": 0, "max": 100000000, "step": 5000},
            {"id": "life", "label": "Useful life", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 40, "step": 1},
            {"id": "method", "label": "Method", "type": "radio", "default": "slm", "options": [{"value": "slm", "label": "Straight line (SLM)"}, {"value": "wdv", "label": "Written down value (WDV)"}]},
            {"id": "rate", "label": "WDV rate", "type": "number", "default": 20, "unit": "percent", "min": 1, "max": 100, "step": 1, "help": "Used only for the WDV method."},
        ],
        ["inventory-valuation-calculator", "financial-ratio-calculator", "balance-sheet-calculator"],
        _content(["SLM spreads cost minus salvage evenly over the life. WDV charges a fixed percentage of the opening book value each year."],
                 "SLM = (Cost − Salvage) ÷ Life;  WDV = Opening book value × Rate",
                 ["Enter the asset cost and expected salvage value.", "Choose SLM or WDV and set the life or rate.", "Review the year-wise depreciation schedule."],
                 [{"q": "Which method is allowed for tax?", "a": "Indian income-tax rules prescribe WDV (block of assets) for most assets, while companies may use SLM for books."},
                  {"q": "Can depreciation be zero?", "a": "Under WDV the value keeps falling but never reaches exactly zero; this tool stops at salvage."}]),
    ),
    _schema(
        "ctc-in-hand-calculator", "ctc-in-hand",
        "CTC to In-Hand Salary Calculator",
        "Convert annual CTC into monthly take-home after employer PF, gratuity and new-regime income tax.",
        "ctc to in hand, take home salary, salary calculator, new regime tax",
        [
            {"id": "ctc", "label": "Annual CTC", "type": "number", "default": 1200000, "unit": "currency", "min": 100000, "max": 100000000, "step": 50000, "slider": True},
            {"id": "basic_pct", "label": "Basic as % of CTC", "type": "number", "default": 50, "unit": "percent", "min": 30, "max": 60, "step": 1},
            {"id": "pf", "label": "PF contribution", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 12, "step": 1},
            {"id": "gratuity", "label": "Gratuity provision", "type": "number", "default": 4.81, "unit": "percent", "min": 0, "max": 10, "step": 0.01},
            {"id": "bonus", "label": "Annual bonus / variable", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "prof_tax", "label": "Professional tax (monthly)", "type": "number", "default": 200, "unit": "currency", "min": 0, "max": 2500, "step": 50},
        ],
        ["salary-hike-calculator", "salary-structure-calculator", "job-offer-comparison-calculator"],
        _content(["Employer PF and gratuity are part of CTC but not paid monthly. Income tax is computed under the new regime with a ₹75,000 standard deduction."],
                 "In-hand = Gross − Income tax − Employee PF − Professional tax",
                 ["Enter your annual CTC and basic percentage.", "Set the PF, gratuity and bonus components.", "Read your monthly take-home and the full break-up."],
                 [{"q": "Why is in-hand lower than CTC?", "a": "Employer PF, gratuity and income tax are deducted, so take-home is usually 70–85% of CTC."},
                  {"q": "Does this use the new tax regime?", "a": "Yes, it applies the new-regime slabs with the Section 87A rebate and 4% cess."}]),
    ),
    _schema(
        "salary-hike-calculator", "salary-hike",
        "Salary Hike Calculator",
        "Work out your new salary after a hike and the real increase after inflation.",
        "salary hike calculator, increment, appraisal, real salary",
        [
            {"id": "current", "label": "Current monthly salary", "type": "number", "default": 60000, "unit": "currency", "min": 5000, "max": 10000000, "step": 1000, "slider": True},
            {"id": "hike", "label": "Hike", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 100, "step": 0.5, "slider": True},
            {"id": "inflation", "label": "Inflation", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 20, "step": 0.5},
        ],
        ["ctc-in-hand-calculator", "salary-structure-calculator", "merit-increase-calculator"],
        _content(["The new salary is the current salary grown by the hike percentage; the real hike adjusts for inflation."],
                 "New salary = Current × (1 + Hike%);  Real = (1 + Hike) ÷ (1 + Inflation) − 1",
                 ["Enter your current salary.", "Set the percentage hike you received.", "Compare the nominal and real increase."],
                 [{"q": "What is a good hike?", "a": "A 8–12% increment typically keeps pace with inflation and career growth in India."},
                  {"q": "What is a real hike?", "a": "It is the increase left after subtracting inflation, i.e. the gain in purchasing power."}]),
    ),
    _schema(
        "job-offer-comparison-calculator", "job-offer-comparison",
        "Job Offer Comparison Calculator",
        "Compare two job offers on net annual and monthly pay, not just CTC.",
        "job offer comparison, ctc comparison, net salary, two offers",
        [
            {"id": "a_ctc", "label": "Offer A fixed CTC", "type": "number", "default": 1200000, "unit": "currency", "min": 0, "max": 100000000, "step": 50000, "slider": True},
            {"id": "a_bonus", "label": "Offer A bonus", "type": "number", "default": 100000, "unit": "currency", "min": 0, "max": 10000000, "step": 10000},
            {"id": "b_ctc", "label": "Offer B fixed CTC", "type": "number", "default": 1400000, "unit": "currency", "min": 0, "max": 100000000, "step": 50000, "slider": True},
            {"id": "b_bonus", "label": "Offer B bonus", "type": "number", "default": 50000, "unit": "currency", "min": 0, "max": 10000000, "step": 10000},
            {"id": "pf", "label": "PF contribution", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 12, "step": 1},
        ],
        ["ctc-in-hand-calculator", "salary-hike-calculator", "salary-structure-calculator"],
        _content(["Each offer's net pay is derived from CTC after employer PF and new-regime income tax, so the comparison is apples-to-apples."],
                 "Net pay = CTC − Employer PF − Income tax − Employee PF − Bonus",
                 ["Enter the fixed CTC and bonus for each offer.", "Set the PF rate.", "Compare net annual and monthly pay to pick the better offer."],
                 [{"q": "Should I compare CTC or in-hand?", "a": "Compare in-hand: two offers with the same CTC can differ due to PF, gratuity and tax structure."},
                  {"q": "How do I value ESOPs?", "a": "Treat them separately as deferred, uncertain income and compare cash pay first."}]),
    ),
    _schema(
        "balance-sheet-calculator", "balance-sheet",
        "Balance Sheet Calculator",
        "Build a simple balance sheet from inputs and check that assets equal liabilities plus equity.",
        "balance sheet calculator, assets, liabilities, equity, accounting",
        [
            {"id": "cash", "label": "Cash & equivalents", "type": "number", "default": 200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "receivables", "label": "Accounts receivable", "type": "number", "default": 300000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "inventory", "label": "Inventory", "type": "number", "default": 250000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "fixed_assets", "label": "Fixed assets", "type": "number", "default": 900000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "other_assets", "label": "Other assets", "type": "number", "default": 100000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "payables", "label": "Accounts payable", "type": "number", "default": 200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "short_term_debt", "label": "Short-term debt", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "long_term_debt", "label": "Long-term debt", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "equity", "label": "Share capital", "type": "number", "default": 600000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "retained", "label": "Retained earnings", "type": "number", "default": 300000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
        ],
        ["financial-ratio-calculator", "cash-flow-statement-calculator", "working-capital-calculator"],
        _content(["Assets and the sum of liabilities and equity are totalled separately. A balanced book has zero difference."],
                 "Total assets = Liabilities + Shareholders' equity",
                 ["Enter each asset, liability and equity line.", "Review totals for both sides.", "Adjust inputs until the difference is zero."],
                 [{"q": "Why must a balance sheet balance?", "a": "Every asset is funded by debt or equity, so the two sides are always equal by construction."},
                  {"q": "What is retained earnings?", "a": "It is the cumulative profit kept in the business instead of being paid out as dividends."}]),
    ),
    _schema(
        "financial-ratio-calculator", "financial-ratio",
        "Financial Ratio Calculator",
        "Compute liquidity, solvency and profitability ratios from a few inputs.",
        "financial ratios, current ratio, quick ratio, debt equity, roe",
        [
            {"id": "current_assets", "label": "Current assets", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "inventory", "label": "Inventory", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "current_liabilities", "label": "Current liabilities", "type": "number", "default": 250000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "total_debt", "label": "Total debt", "type": "number", "default": 400000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "equity", "label": "Shareholders' equity", "type": "number", "default": 600000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "revenue", "label": "Revenue", "type": "number", "default": 1500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "net_profit", "label": "Net profit", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "total_assets", "label": "Total assets", "type": "number", "default": 1000000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
        ],
        ["balance-sheet-calculator", "dupont-analysis-calculator", "leverage-calculator"],
        _content(["Ratios are grouped into liquidity, solvency and profitability and compared with common benchmarks."],
                 "Current ratio = CA ÷ CL;  Debt-equity = Debt ÷ Equity;  ROE = Net profit ÷ Equity",
                 ["Enter balance-sheet and income-statement figures.", "Review the computed ratios.", "Compare each with its benchmark."],
                 [{"q": "What is a good current ratio?", "a": "1.5 to 3 is generally healthy; too high may mean idle assets."},
                  {"q": "What does debt-to-equity show?", "a": "How much debt funds the business relative to owners' capital; lower is safer."}]),
    ),
    _schema(
        "cash-flow-statement-calculator", "cash-flow-statement",
        "Cash Flow Statement Calculator",
        "Build operating, investing and financing cash flows and the net change in cash.",
        "cash flow statement calculator, operating cash flow, investing, financing",
        [
            {"id": "net_income", "label": "Net income", "type": "number", "default": 300000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "depreciation", "label": "Depreciation & amortisation", "type": "number", "default": 80000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "working_capital_change", "label": "Increase in working capital", "type": "number", "default": 40000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "capex", "label": "Capital expenditure", "type": "number", "default": 200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "investments", "label": "Proceeds from investments", "type": "number", "default": 50000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "debt_raised", "label": "Debt raised", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "debt_repaid", "label": "Debt repaid", "type": "number", "default": 80000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "dividends", "label": "Dividends paid", "type": "number", "default": 60000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
        ],
        ["balance-sheet-calculator", "financial-ratio-calculator", "working-capital-calculator"],
        _content(["Operating cash flow starts from net income, adds back non-cash items and adjusts for working capital. Investing and financing items are listed separately."],
                 "Net cash change = CFO + CFI + CFF",
                 ["Enter income and non-cash adjustments.", "Add capital expenditure, investments and financing flows.", "Read the net change in cash."],
                 [{"q": "Why add back depreciation?", "a": "Depreciation is a non-cash expense, so it is added back to net income in operating cash flow."},
                  {"q": "What is a healthy cash flow?", "a": "Positive operating cash flow that comfortably funds capital expenditure is a good sign."}]),
    ),
    _schema(
        "dupont-analysis-calculator", "dupont-analysis",
        "DuPont Analysis Calculator",
        "Break down return on equity into margin, turnover and leverage.",
        "dupont analysis, roe decomposition, net margin, asset turnover",
        [
            {"id": "net_profit", "label": "Net profit", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "revenue", "label": "Revenue", "type": "number", "default": 1500000, "unit": "currency", "min": 1, "max": 100000000, "step": 10000},
            {"id": "total_assets", "label": "Total assets", "type": "number", "default": 1000000, "unit": "currency", "min": 1, "max": 100000000, "step": 10000},
            {"id": "equity", "label": "Shareholders' equity", "type": "number", "default": 600000, "unit": "currency", "min": 1, "max": 100000000, "step": 10000},
        ],
        ["financial-ratio-calculator", "leverage-calculator", "dcf-valuation-calculator"],
        _content(["ROE is split into three drivers: profitability (net margin), efficiency (asset turnover) and leverage (equity multiplier)."],
                 "ROE = Net margin × Asset turnover × Equity multiplier",
                 ["Enter net profit and revenue.", "Enter total assets and equity.", "See which driver most affects ROE."],
                 [{"q": "Why decompose ROE?", "a": "It shows whether returns come from margins, asset efficiency or debt, guiding the right fix."},
                  {"q": "Is high leverage good?", "a": "Leverage boosts ROE but raises risk; compare with interest coverage."}]),
    ),
    _schema(
        "inventory-valuation-calculator", "inventory-valuation",
        "Inventory Valuation Calculator",
        "Value closing stock and cost of goods sold using the weighted-average method.",
        "inventory valuation, weighted average, cogs, closing stock",
        [
            {"id": "opening_units", "label": "Opening units", "type": "number", "default": 500, "unit": "units", "min": 0, "max": 1000000, "step": 10},
            {"id": "opening_cost", "label": "Opening value", "type": "number", "default": 250000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "purchase_units", "label": "Units purchased", "type": "number", "default": 1500, "unit": "units", "min": 0, "max": 1000000, "step": 10},
            {"id": "purchase_cost", "label": "Purchase value", "type": "number", "default": 850000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "sold_units", "label": "Units sold", "type": "number", "default": 1600, "unit": "units", "min": 0, "max": 1000000, "step": 10},
        ],
        ["depreciation-calculator", "financial-ratio-calculator", "ecommerce-profit-calculator"],
        _content(["The weighted-average cost per unit is applied to both cost of goods sold and closing inventory."],
                 "Weighted avg = Total cost ÷ Total units;  COGS = Avg × Units sold",
                 ["Enter opening and purchase quantities and values.", "Enter units sold in the period.", "Read COGS and closing inventory value."],
                 [{"q": "Which valuation method is allowed?", "a": "Indian accounting standards permit weighted average and FIFO; LIFO is not permitted."},
                  {"q": "Why does inventory valuation matter?", "a": "It changes reported profit and the value of current assets."}]),
    ),
    _schema(
        "time-value-of-money-calculator", "time-value-of-money",
        "Time Value of Money Calculator",
        "Compute future value, present value and the implied rate for a single sum.",
        "time value of money, present value, future value, discounting",
        [
            {"id": "present_value", "label": "Present value", "type": "number", "default": 100000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "future_value", "label": "Future value", "type": "number", "default": 200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 50, "step": 0.5, "slider": True},
            {"id": "years", "label": "Period", "type": "number", "default": 8, "unit": "years", "min": 0, "max": 50, "step": 1, "slider": True},
        ],
        ["npv-irr-calculator", "dcf-valuation-calculator", "wacc-calculator"],
        _content(["A single sum grows by compounding: FV = PV × (1 + r)^n. Discounting reverses this to find present value."],
                 "FV = PV × (1 + r)^n;  PV = FV ÷ (1 + r)^n",
                 ["Enter a present sum and a future sum.", "Set the rate and period.", "Compare the computed and implied values."],
                 [{"q": "What does TVM explain?", "a": "A rupee today is worth more than a rupee tomorrow because it can earn a return."},
                  {"q": "How is the implied rate found?", "a": "By rearranging compounding: r = (FV ÷ PV)^(1/n) − 1."}]),
    ),
    _schema(
        "npv-irr-calculator", "npv-irr",
        "NPV and IRR Calculator",
        "Evaluate a project with net present value, internal rate of return and payback.",
        "npv calculator, irr calculator, capital budgeting, discount rate",
        [
            {"id": "initial", "label": "Initial investment", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "cashflow", "label": "Annual cash inflow", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "years", "label": "Project life", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 40, "step": 1},
            {"id": "rate", "label": "Discount rate", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 50, "step": 0.5, "slider": True},
        ],
        ["time-value-of-money-calculator", "dcf-valuation-calculator", "wacc-calculator"],
        _content(["Future cash inflows are discounted to today at the discount rate and netted against the initial outlay. IRR is the rate at which NPV is zero."],
                 "NPV = Σ CFt ÷ (1 + r)^t − Initial;  IRR sets NPV = 0",
                 ["Enter the initial investment and annual inflows.", "Set the project life and your cost of capital.", "Accept the project if NPV is positive and IRR exceeds the discount rate."],
                 [{"q": "What does a positive NPV mean?", "a": "The project adds value above your required return."},
                  {"q": "NPV or IRR?", "a": "Use NPV for value and IRR for a quick rate comparison; when they conflict, trust NPV."}]),
    ),
    _schema(
        "wacc-calculator", "wacc",
        "WACC Calculator",
        "Compute the weighted average cost of capital from equity and debt weights.",
        "wacc calculator, cost of capital, cost of equity, cost of debt",
        [
            {"id": "equity", "label": "Market value of equity", "type": "number", "default": 7000000, "unit": "currency", "min": 0, "max": 1000000000, "step": 100000, "slider": True},
            {"id": "debt", "label": "Market value of debt", "type": "number", "default": 3000000, "unit": "currency", "min": 0, "max": 1000000000, "step": 100000, "slider": True},
            {"id": "cost_equity", "label": "Cost of equity", "type": "number", "default": 14, "unit": "percent", "min": 0, "max": 40, "step": 0.5},
            {"id": "cost_debt", "label": "Cost of debt", "type": "number", "default": 9, "unit": "percent", "min": 0, "max": 30, "step": 0.5},
            {"id": "tax", "label": "Tax rate", "type": "number", "default": 25, "unit": "percent", "min": 0, "max": 50, "step": 1},
        ],
        ["dcf-valuation-calculator", "npv-irr-calculator", "leverage-calculator"],
        _content(["WACC weights the after-tax cost of debt and the cost of equity by their market values."],
                 "WACC = (E/V) × Ke + (D/V) × Kd × (1 − tax)",
                 ["Enter equity and debt values.", "Enter the cost of equity and cost of debt.", "Read WACC to use as your discount rate."],
                 [{"q": "Why use after-tax cost of debt?", "a": "Interest is tax-deductible, so debt is cheaper on an after-tax basis."},
                  {"q": "What if WACC is high?", "a": "A high WACC raises the hurdle rate for projects and lowers valuations."}]),
    ),
    _schema(
        "dcf-valuation-calculator", "dcf-valuation",
        "DCF Valuation Calculator",
        "Value a business by discounting projected free cash flows and terminal value.",
        "dcf calculator, discounted cash flow, terminal value, business valuation",
        [
            {"id": "fcf", "label": "Current free cash flow", "type": "number", "default": 1000000, "unit": "currency", "min": 0, "max": 1000000000, "step": 100000, "slider": True},
            {"id": "growth", "label": "FCF growth rate", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 50, "step": 0.5, "slider": True},
            {"id": "discount", "label": "Discount rate (WACC)", "type": "number", "default": 12, "unit": "percent", "min": 1, "max": 40, "step": 0.5},
            {"id": "terminal_growth", "label": "Terminal growth rate", "type": "number", "default": 4, "unit": "percent", "min": 0, "max": 10, "step": 0.5},
            {"id": "years", "label": "Forecast period", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 20, "step": 1},
            {"id": "net_debt", "label": "Net debt", "type": "number", "default": 2000000, "unit": "currency", "min": 0, "max": 1000000000, "step": 100000},
        ],
        ["wacc-calculator", "npv-irr-calculator", "time-value-of-money-calculator"],
        _content(["Forecast free cash flows are discounted to present value and a Gordon-growth terminal value captures cash beyond the forecast period."],
                 "EV = Σ FCFt ÷ (1 + r)^t + TV ÷ (1 + r)^n;  Equity = EV − Net debt",
                 ["Enter the current free cash flow and growth.", "Set your discount rate and terminal growth.", "Read enterprise and equity value."],
                 [{"q": "Why is terminal value so large?", "a": "It captures the value of all cash flows beyond the forecast horizon, usually the majority of value."},
                  {"q": "What discount rate should I use?", "a": "Use WACC for enterprise value or cost of equity for equity value."}]),
    ),
    _schema(
        "working-capital-calculator", "working-capital",
        "Working Capital Calculator",
        "Compute net working capital and the cash conversion cycle.",
        "working capital calculator, cash conversion cycle, dio, dso, dpo",
        [
            {"id": "current_assets", "label": "Current assets", "type": "number", "default": 600000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "current_liabilities", "label": "Current liabilities", "type": "number", "default": 350000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "inventory", "label": "Inventory", "type": "number", "default": 150000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "receivables", "label": "Receivables", "type": "number", "default": 200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "payables", "label": "Payables", "type": "number", "default": 120000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
            {"id": "revenue", "label": "Annual revenue", "type": "number", "default": 1800000, "unit": "currency", "min": 1, "max": 1000000000, "step": 10000},
            {"id": "cogs", "label": "Annual COGS", "type": "number", "default": 1200000, "unit": "currency", "min": 1, "max": 1000000000, "step": 10000},
        ],
        ["cash-flow-statement-calculator", "financial-ratio-calculator", "eoq-calculator"],
        _content(["Net working capital is current assets minus current liabilities. The cash conversion cycle sums inventory and receivable days and subtracts payable days."],
                 "NWC = CA − CL;  CCC = DIO + DSO − DPO",
                 ["Enter current assets and liabilities.", "Enter inventory, receivables, payables, revenue and COGS.", "Read the cycle and net working capital."],
                 [{"q": "What is a good cash conversion cycle?", "a": "A shorter cycle frees cash; negative cycles mean suppliers fund your operations."},
                  {"q": "Why is working capital important?", "a": "It measures short-term liquidity and the cash tied up in operations."}]),
    ),
    _schema(
        "leverage-calculator", "leverage",
        "Leverage Calculator (DOL, DFL, DCL)",
        "Measure operating, financial and combined leverage from your cost structure.",
        "leverage calculator, dol, dfl, combined leverage, operating leverage",
        [
            {"id": "sales", "label": "Sales", "type": "number", "default": 2000000, "unit": "currency", "min": 0, "max": 1000000000, "step": 10000, "slider": True},
            {"id": "variable_cost", "label": "Variable costs", "type": "number", "default": 800000, "unit": "currency", "min": 0, "max": 1000000000, "step": 10000},
            {"id": "fixed_cost", "label": "Fixed costs", "type": "number", "default": 500000, "unit": "currency", "min": 0, "max": 1000000000, "step": 10000},
            {"id": "interest", "label": "Interest expense", "type": "number", "default": 100000, "unit": "currency", "min": 0, "max": 1000000000, "step": 10000},
        ],
        ["financial-ratio-calculator", "dupont-analysis-calculator", "wacc-calculator"],
        _content(["DOL measures the sensitivity of EBIT to sales, DFL the sensitivity of EPS to EBIT, and DCL combines both."],
                 "DOL = Contribution ÷ EBIT;  DFL = EBIT ÷ PBT;  DCL = DOL × DFL",
                 ["Enter sales, variable and fixed costs.", "Add interest expense.", "Review the three leverage measures."],
                 [{"q": "What does high DOL mean?", "a": "A small change in sales causes a large change in operating profit — higher risk and reward."},
                  {"q": "What is combined leverage?", "a": "The total effect of operating and financial leverage on earnings per share."}]),
    ),
    _schema(
        "eoq-calculator", "eoq",
        "Economic Order Quantity (EOQ) Calculator",
        "Find the order size that minimises ordering and holding costs.",
        "eoq calculator, economic order quantity, inventory management, ordering cost",
        [
            {"id": "demand", "label": "Annual demand (units)", "type": "number", "default": 12000, "unit": "units", "min": 1, "max": 10000000, "step": 100, "slider": True},
            {"id": "order_cost", "label": "Cost per order", "type": "number", "default": 500, "unit": "currency", "min": 1, "max": 100000, "step": 10},
            {"id": "holding_cost", "label": "Holding cost per unit / year", "type": "number", "default": 40, "unit": "currency", "min": 1, "max": 100000, "step": 1},
        ],
        ["inventory-valuation-calculator", "working-capital-calculator", "ecommerce-profit-calculator"],
        _content(["EOQ balances ordering cost, which falls with larger orders, against holding cost, which rises with larger orders."],
                 "EOQ = √(2 × Demand × Order cost ÷ Holding cost)",
                 ["Enter annual demand and the cost per order.", "Enter the annual holding cost per unit.", "Read EOQ, order frequency and total cost."],
                 [{"q": "What are the assumptions of EOQ?", "a": "Constant demand, fixed ordering cost and no stock-outs. Real demand varies, so EOQ is a guide."},
                  {"q": "How often should I order?", "a": "Divide annual demand by EOQ to get the number of orders per year."}]),
    ),
    _schema(
        "business-statistics-calculator", "business-statistics",
        "Business Statistics Calculator",
        "Compute mean, median, mode and standard deviation for a data set.",
        "business statistics, mean median mode, standard deviation, data analysis",
        [
            {"id": "values", "label": "Data values (comma separated)", "type": "text", "default": "10, 20, 30, 40, 50, 60, 70, 80, 90, 100"},
        ],
        ["bell-curve-calculator", "market-size-calculator", "training-roi-calculator"],
        _content(["The calculator parses comma- or newline-separated numbers and reports central tendency and spread."],
                 "Mean = Σx ÷ n;  SD = √(Σ(x − mean)² ÷ n)",
                 ["Paste or type your numbers separated by commas.", "Read the mean, median and mode.", "Use the standard deviation to judge variation."],
                 [{"q": "When is median better than mean?", "a": "When the data has outliers, the median is a more representative centre."},
                  {"q": "What does standard deviation show?", "a": "How spread out the values are around the mean."}]),
    ),
    _schema(
        "linear-programming-calculator", "linear-programming",
        "Linear Programming Calculator",
        "Maximise a two-variable objective subject to two resource constraints.",
        "linear programming calculator, optimisation, constraints, corner point",
        [
            {"id": "c1", "label": "Objective coefficient x", "type": "number", "default": 40, "unit": "number", "min": -1000, "max": 100000, "step": 1},
            {"id": "c2", "label": "Objective coefficient y", "type": "number", "default": 30, "unit": "number", "min": -1000, "max": 100000, "step": 1},
            {"id": "a1", "label": "Constraint 1 · x coefficient", "type": "number", "default": 2, "unit": "number", "min": -1000, "max": 100000, "step": 0.1},
            {"id": "b1", "label": "Constraint 1 · y coefficient", "type": "number", "default": 1, "unit": "number", "min": -1000, "max": 100000, "step": 0.1},
            {"id": "r1", "label": "Constraint 1 · limit", "type": "number", "default": 100, "unit": "number", "min": 0, "max": 1000000, "step": 1},
            {"id": "a2", "label": "Constraint 2 · x coefficient", "type": "number", "default": 1, "unit": "number", "min": -1000, "max": 100000, "step": 0.1},
            {"id": "b2", "label": "Constraint 2 · y coefficient", "type": "number", "default": 1, "unit": "number", "min": -1000, "max": 100000, "step": 0.1},
            {"id": "r2", "label": "Constraint 2 · limit", "type": "number", "default": 80, "unit": "number", "min": 0, "max": 1000000, "step": 1},
        ],
        ["business-statistics-calculator", "eoq-calculator", "manpower-planning-calculator"],
        _content(["The optimum of a linear program lies at a corner (vertex) of the feasible region. All candidate vertices are evaluated and the best chosen."],
                 "Maximise Z = c1·x + c2·y subject to a1·x + b1·y ≤ r1, a2·x + b2·y ≤ r2, x, y ≥ 0",
                 ["Enter the objective coefficients.", "Enter the two constraint coefficients and limits.", "Read the optimal x, y and objective value."],
                 [{"q": "Why check corner points?", "a": "For a linear objective over a convex feasible region, the optimum is always at a vertex."},
                  {"q": "Can constraints be negative?", "a": "Coefficients may be negative, but only the non-negative feasible region is considered."}]),
    ),
    _schema(
        "customer-lifetime-value-calculator", "customer-lifetime-value",
        "Customer Lifetime Value (CLV) Calculator",
        "Estimate the profit a customer generates over their lifetime.",
        "clv calculator, customer lifetime value, retention, ltv",
        [
            {"id": "aov", "label": "Average order value", "type": "number", "default": 1500, "unit": "currency", "min": 0, "max": 1000000, "step": 50, "slider": True},
            {"id": "frequency", "label": "Purchases per year", "type": "number", "default": 6, "unit": "number", "min": 0, "max": 365, "step": 1},
            {"id": "lifespan", "label": "Customer lifespan", "type": "number", "default": 3, "unit": "years", "min": 0, "max": 30, "step": 1, "slider": True},
            {"id": "margin", "label": "Gross margin", "type": "number", "default": 30, "unit": "percent", "min": 0, "max": 100, "step": 1},
            {"id": "discount", "label": "Discount rate", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 40, "step": 1},
        ],
        ["price-elasticity-calculator", "market-size-calculator", "ecommerce-profit-calculator"],
        _content(["CLV multiplies annual gross profit per customer by the number of years retained; a discounted version applies a present-value factor."],
                 "CLV = AOV × Purchases/year × Margin% × Lifespan",
                 ["Enter your average order value and purchase frequency.", "Set the customer lifespan and gross margin.", "Compare simple and discounted CLV."],
                 [{"q": "Why use gross margin in CLV?", "a": "Only the profit portion of revenue contributes to lifetime value."},
                  {"q": "How does CLV guide spending?", "a": "Your customer acquisition cost should be well below CLV, ideally a third or less."}]),
    ),
    _schema(
        "price-elasticity-calculator", "price-elasticity",
        "Price Elasticity of Demand Calculator",
        "Measure how demand responds to a price change using the midpoint method.",
        "price elasticity calculator, ped, demand, pricing",
        [
            {"id": "price1", "label": "Initial price", "type": "number", "default": 100, "unit": "currency", "min": 0, "max": 1000000, "step": 1, "slider": True},
            {"id": "qty1", "label": "Initial quantity", "type": "number", "default": 1000, "unit": "units", "min": 0, "max": 10000000, "step": 10, "slider": True},
            {"id": "price2", "label": "New price", "type": "number", "default": 120, "unit": "currency", "min": 0, "max": 1000000, "step": 1},
            {"id": "qty2", "label": "New quantity", "type": "number", "default": 850, "unit": "units", "min": 0, "max": 10000000, "step": 10},
        ],
        ["margin-markup-calculator", "market-size-calculator", "customer-lifetime-value-calculator"],
        _content(["The midpoint (arc) method divides the percentage change in quantity by the percentage change in price, using averages to avoid direction bias."],
                 "PED = %ΔQuantity ÷ %ΔPrice (midpoint method)",
                 ["Enter the old and new price and quantity.", "Read the elasticity coefficient.", "Use the sign to classify demand."],
                 [{"q": "What does elasticity above 1 mean?", "a": "Demand is elastic: a price change causes a larger proportional change in quantity."},
                  {"q": "How does it affect revenue?", "a": "Raising price on inelastic demand lifts revenue; on elastic demand it may cut revenue."}]),
    ),
    _schema(
        "market-size-calculator", "market-size",
        "Market Size Calculator (TAM / SAM / SOM)",
        "Size your total, serviceable and obtainable market from population and spend.",
        "market size calculator, tam sam som, market opportunity, addressable market",
        [
            {"id": "population", "label": "Total population / market", "type": "number", "default": 10000000, "unit": "number", "min": 1, "max": 10000000000, "step": 1000, "slider": True},
            {"id": "segment", "label": "Target segment", "type": "number", "default": 40, "unit": "percent", "min": 0, "max": 100, "step": 1, "slider": True},
            {"id": "penetration", "label": "Achievable penetration", "type": "number", "default": 25, "unit": "percent", "min": 0, "max": 100, "step": 1, "slider": True},
            {"id": "spend", "label": "Average annual spend", "type": "number", "default": 5000, "unit": "currency", "min": 0, "max": 100000000, "step": 100},
        ],
        ["customer-lifetime-value-calculator", "price-elasticity-calculator", "business-statistics-calculator"],
        _content(["TAM is the whole market, SAM narrows it to your segment, and SOM is the realistic share you can win."],
                 "TAM = Population × Spend;  SAM = TAM × Segment%;  SOM = SAM × Penetration%",
                 ["Enter the total population and average spend.", "Set the target segment and achievable penetration.", "Read TAM, SAM and SOM."],
                 [{"q": "What is the difference between TAM and SOM?", "a": "TAM is the total opportunity; SOM is the portion you can realistically capture."},
                  {"q": "Why estimate market size?", "a": "It frames fundraising, pricing and go-to-market decisions."}]),
    ),
    _schema(
        "salary-structure-calculator", "salary-structure",
        "Salary Structure Calculator",
        "Split a CTC into basic, HRA, allowances, employer PF and gratuity.",
        "salary structure calculator, ctc breakup, basic hra, ctc",
        [
            {"id": "ctc", "label": "Annual CTC", "type": "number", "default": 1200000, "unit": "currency", "min": 100000, "max": 100000000, "step": 50000, "slider": True},
            {"id": "basic_pct", "label": "Basic as % of CTC", "type": "number", "default": 40, "unit": "percent", "min": 30, "max": 60, "step": 1},
            {"id": "hra_pct", "label": "HRA as % of basic", "type": "number", "default": 50, "unit": "percent", "min": 0, "max": 60, "step": 1},
            {"id": "pf", "label": "PF contribution", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 12, "step": 1},
        ],
        ["ctc-in-hand-calculator", "payroll-payslip-calculator", "salary-hike-calculator"],
        _content(["Basic is set as a percentage of CTC, HRA as a share of basic, and statutory components are computed; the balance becomes special allowance."],
                 "Basic = CTC × Basic%;  HRA = Basic × HRA%;  Special = CTC − Basic − HRA − PF − Gratuity",
                 ["Enter your annual CTC.", "Set the basic and HRA percentages.", "Review the full salary structure."],
                 [{"q": "Why keep basic at 40–50%?", "a": "A higher basic increases PF and gratuity; a lower basic raises take-home."},
                  {"q": "Is HRA tax-exempt?", "a": "HRA exemption is the least of actual HRA, rent minus 10% of basic, and 50%/40% of basic."}]),
    ),
    _schema(
        "payroll-payslip-calculator", "payroll-payslip",
        "Payroll Payslip Calculator",
        "Build a monthly payslip with earnings, deductions and net pay.",
        "payslip calculator, payroll, net salary, deductions",
        [
            {"id": "basic", "label": "Basic", "type": "number", "default": 30000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "hra", "label": "HRA", "type": "number", "default": 12000, "unit": "currency", "min": 0, "max": 10000000, "step": 500},
            {"id": "allowances", "label": "Other allowances", "type": "number", "default": 8000, "unit": "currency", "min": 0, "max": 10000000, "step": 500},
            {"id": "pf", "label": "Provident fund", "type": "number", "default": 3600, "unit": "currency", "min": 0, "max": 1000000, "step": 100},
            {"id": "prof_tax", "label": "Professional tax", "type": "number", "default": 200, "unit": "currency", "min": 0, "max": 2500, "step": 50},
            {"id": "tax", "label": "Income tax (TDS)", "type": "number", "default": 5000, "unit": "currency", "min": 0, "max": 10000000, "step": 500},
        ],
        ["ctc-in-hand-calculator", "salary-structure-calculator", "esi-calculator"],
        _content(["Gross earnings are summed, deductions are subtracted, and the remainder is net pay. Annual net is twelve times the monthly figure."],
                 "Net pay = (Basic + HRA + Allowances) − (PF + Professional tax + TDS)",
                 ["Enter the earnings heads.", "Enter PF, professional tax and TDS.", "Read gross, deductions and net pay."],
                 [{"q": "What is gross salary?", "a": "Total earnings before any deductions, i.e. basic plus HRA plus allowances."},
                  {"q": "Why does TDS change monthly?", "a": "TDS is spread across the year based on estimated annual tax liability."}]),
    ),
    _schema(
        "esi-calculator", "esi",
        "ESI Contribution Calculator",
        "Compute employee and employer ESI contributions under the ESI Act.",
        "esi calculator, esic contribution, 0.75%, 3.25%, payroll",
        [
            {"id": "wage", "label": "Monthly gross wage", "type": "number", "default": 18000, "unit": "currency", "min": 0, "max": 1000000, "step": 500, "slider": True},
        ],
        ["payroll-payslip-calculator", "statutory-bonus-calculator", "ctc-in-hand-calculator"],
        _content(["ESI applies to employees earning up to ₹21,000 a month. The employee pays 0.75% and the employer 3.25% of gross wages."],
                 "Employee = 0.75% × Wage;  Employer = 3.25% × Wage",
                 ["Enter the monthly gross wage.", "Check the eligibility status.", "Read both contributions."],
                 [{"q": "Who is covered by ESI?", "a": "Employees with gross wages up to ₹21,000 per month in covered establishments."},
                  {"q": "What does ESI cover?", "a": "Medical, sickness, maternity, disability and dependent benefits."}]),
    ),
    _schema(
        "statutory-bonus-calculator", "statutory-bonus",
        "Statutory Bonus Calculator",
        "Compute the statutory bonus payable on eligible wages at 8.33% to 20%.",
        "statutory bonus calculator, payment of bonus act, 8.33%, bonus",
        [
            {"id": "wage", "label": "Monthly basic + DA", "type": "number", "default": 15000, "unit": "currency", "min": 0, "max": 1000000, "step": 500, "slider": True},
            {"id": "rate", "label": "Bonus rate", "type": "number", "default": 8.33, "unit": "percent", "min": 8.33, "max": 20, "step": 0.01},
            {"id": "months", "label": "Months", "type": "number", "default": 12, "unit": "months", "min": 1, "max": 12, "step": 1},
        ],
        ["salary-structure-calculator", "esi-calculator", "payroll-payslip-calculator"],
        _content(["Bonus is calculated on wages capped at ₹7,000 per month as per the Payment of Bonus Act, 1965."],
                 "Bonus = min(Wage, ₹7,000) × Rate% × Months",
                 ["Enter your monthly basic plus DA.", "Set the bonus rate (8.33% to 20%).", "Read the monthly and annual bonus."],
                 [{"q": "What is the minimum bonus?", "a": "8.33% of eligible wages, whether or not the employer makes a profit."},
                  {"q": "Who is eligible?", "a": "Employees drawing up to ₹21,000 a month, subject to the qualifying period."}]),
    ),
    _schema(
        "full-and-final-settlement-calculator", "full-and-final-settlement",
        "Full and Final Settlement Calculator",
        "Work out the net amount payable when an employee leaves.",
        "full and final settlement calculator, fnf, notice pay, leave encashment",
        [
            {"id": "salary", "label": "Monthly salary", "type": "number", "default": 40000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "days_worked", "label": "Days worked in final month", "type": "number", "default": 15, "unit": "days", "min": 0, "max": 31, "step": 1},
            {"id": "leave_days", "label": "Unused leave days", "type": "number", "default": 10, "unit": "days", "min": 0, "max": 365, "step": 1},
            {"id": "notice_shortfall", "label": "Notice shortfall (days)", "type": "number", "default": 0, "unit": "days", "min": 0, "max": 180, "step": 1},
            {"id": "deductions", "label": "Other deductions", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 10000000, "step": 500},
        ],
        ["notice-period-calculator", "leave-encashment-calculator", "payroll-payslip-calculator"],
        _content(["Salary for days worked and leave encashment are added, then notice recovery and other deductions are subtracted."],
                 "Net = Days worked pay + Leave encashment − Notice recovery − Deductions",
                 ["Enter the final monthly salary.", "Add days worked and unused leave.", "Enter any notice shortfall and deductions."],
                 [{"q": "When is F&F paid?", "a": "Usually within 30–45 days of the last working day, after clearance."},
                  {"q": "Is leave encashment taxable?", "a": "Encashment at retirement is exempt up to a limit; on resignation it is generally taxable."}]),
    ),
    _schema(
        "leave-encashment-calculator", "leave-encashment",
        "Leave Encashment Calculator",
        "Convert unused leave days into a cash amount.",
        "leave encashment calculator, earned leave, encashment, gratuity",
        [
            {"id": "salary", "label": "Monthly salary (basic + DA)", "type": "number", "default": 40000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "leave_days", "label": "Leave days to encash", "type": "number", "default": 15, "unit": "days", "min": 0, "max": 365, "step": 1, "slider": True},
            {"id": "basis", "label": "Days basis", "type": "radio", "default": 26, "options": [{"value": 26, "label": "26 days (excludes weekends)"}, {"value": 30, "label": "30 days (calendar)"}]},
        ],
        ["full-and-final-settlement-calculator", "notice-period-calculator", "salary-structure-calculator"],
        _content(["The per-day wage is the monthly salary divided by the chosen days basis, then multiplied by the leave days cashed."],
                 "Encashment = (Monthly salary ÷ Days basis) × Leave days",
                 ["Enter your monthly salary.", "Enter the number of leave days.", "Choose the days basis used by your employer."],
                 [{"q": "Which days basis is correct?", "a": "Many employers use 26 days; check your policy, as some use 30 calendar days."},
                  {"q": "Can leave be carried forward?", "a": "Accumulation limits vary by company policy and the Factories Act."}]),
    ),
    _schema(
        "overtime-pay-calculator", "overtime-pay",
        "Overtime Pay Calculator",
        "Compute overtime wages at the statutory or company multiplier.",
        "overtime calculator, ot pay, double wages, labour law",
        [
            {"id": "salary", "label": "Monthly salary", "type": "number", "default": 30000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "hours", "label": "Overtime hours", "type": "number", "default": 20, "unit": "hours", "min": 0, "max": 500, "step": 1, "slider": True},
            {"id": "multiplier", "label": "Overtime multiplier", "type": "number", "default": 2, "unit": "x", "min": 1, "max": 3, "step": 0.5},
            {"id": "work_days", "label": "Working days per month", "type": "number", "default": 26, "unit": "days", "min": 1, "max": 31, "step": 1},
        ],
        ["payroll-payslip-calculator", "attendance", "salary-arrears-calculator"],
        _content(["The hourly wage is the monthly salary divided by working days times eight hours, then multiplied by the number of overtime hours and the multiplier."],
                 "Overtime = (Monthly salary ÷ (Working days × 8)) × Hours × Multiplier",
                 ["Enter the monthly salary.", "Enter overtime hours worked.", "Set the multiplier (2× is the statutory minimum)."],
                 [{"q": "What is the legal overtime rate?", "a": "The Factories Act mandates twice the ordinary wage for overtime."},
                  {"q": "Are there overtime limits?", "a": "Overtime is generally capped at 50–60 hours per quarter under most labour laws."}]),
    ),
    _schema(
        "salary-arrears-calculator", "salary-arrears",
        "Salary Arrears Calculator",
        "Compute arrears payable after a retrospective salary revision.",
        "salary arrears calculator, retro pay, revision, back pay",
        [
            {"id": "old_salary", "label": "Old monthly salary", "type": "number", "default": 30000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "new_salary", "label": "Revised monthly salary", "type": "number", "default": 35000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "months", "label": "Months of arrears", "type": "number", "default": 6, "unit": "months", "min": 1, "max": 24, "step": 1},
        ],
        ["salary-hike-calculator", "payroll-payslip-calculator", "merit-increase-calculator"],
        _content(["Arrears are the monthly salary difference multiplied by the number of months the revision applies to retrospectively."],
                 "Arrears = (New salary − Old salary) × Months",
                 ["Enter the old and revised salary.", "Enter the number of months.", "Read the total arrears due."],
                 [{"q": "Is arrears taxable?", "a": "Yes, arrears are taxed in the year of receipt, though relief under Section 89 may apply."},
                  {"q": "What is the effective date?", "a": "Arrears run from the date the revision is effective to the current month."}]),
    ),
    _schema(
        "retrenchment-vrs-calculator", "retrenchment-vrs",
        "Retrenchment / VRS Compensation Calculator",
        "Estimate retrenchment or voluntary retirement compensation.",
        "retrenchment calculator, vrs compensation, voluntary retirement, 15 days wages",
        [
            {"id": "salary", "label": "Monthly salary", "type": "number", "default": 40000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "years", "label": "Years of service", "type": "number", "default": 8, "unit": "years", "min": 0, "max": 50, "step": 0.5, "slider": True},
            {"id": "days_per_year", "label": "Days wages per year", "type": "number", "default": 15, "unit": "days", "min": 0, "max": 45, "step": 1},
            {"id": "exgratia", "label": "Ex-gratia / additional VRS", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 10000},
        ],
        ["full-and-final-settlement-calculator", "notice-period-calculator", "leave-encashment-calculator"],
        _content(["Statutory retrenchment compensation is fifteen days' average pay for every completed year of continuous service."],
                 "Retrenchment = (Monthly salary ÷ 30) × Days per year × Years",
                 ["Enter the monthly salary and years of service.", "Set the days of wages per year (15 is statutory).", "Add any ex-gratia VRS amount."],
                 [{"q": "What is the tax treatment?", "a": "Retrenchment compensation is exempt up to statutory limits; VRS receipts are exempt up to ₹5 lakh."},
                  {"q": "Who is eligible?", "a": "Employees with at least one year of continuous service in a covered establishment."}]),
    ),
    _schema(
        "notice-period-calculator", "notice-period",
        "Notice Period Calculator",
        "Compute the notice pay recoverable when notice is short-served.",
        "notice period calculator, notice pay, shortfall days, resignation",
        [
            {"id": "salary", "label": "Monthly salary", "type": "number", "default": 40000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "notice_days", "label": "Notice period", "type": "number", "default": 30, "unit": "days", "min": 0, "max": 180, "step": 1, "slider": True},
            {"id": "served", "label": "Days served", "type": "number", "default": 10, "unit": "days", "min": 0, "max": 180, "step": 1},
        ],
        ["full-and-final-settlement-calculator", "leave-encashment-calculator", "retrenchment-vrs-calculator"],
        _content(["The shortfall is the notice period minus the days served, valued at the per-day salary."],
                 "Recovery = (Monthly salary ÷ 30) × (Notice days − Days served)",
                 ["Enter your monthly salary.", "Enter the contractual notice period.", "Enter the days you actually served."],
                 [{"q": "Can notice pay be waived?", "a": "Yes, at the employer's discretion, and often netted against leave encashment."},
                  {"q": "What if I serve more than required?", "a": "No recovery applies; the extra period is simply worked out."}]),
    ),
    _schema(
        "attrition-rate-calculator", "attrition-rate",
        "Attrition Rate Calculator",
        "Compute employee attrition and retention rates from headcount movement.",
        "attrition rate calculator, employee turnover, retention, hr metrics",
        [
            {"id": "opening", "label": "Opening headcount", "type": "number", "default": 200, "unit": "number", "min": 0, "max": 1000000, "step": 1, "slider": True},
            {"id": "additions", "label": "Additions (joiners)", "type": "number", "default": 30, "unit": "number", "min": 0, "max": 1000000, "step": 1},
            {"id": "exits", "label": "Exits (leavers)", "type": "number", "default": 25, "unit": "number", "min": 0, "max": 1000000, "step": 1},
        ],
        ["cost-of-attrition-calculator", "manpower-planning-calculator", "recruitment-funnel-calculator"],
        _content(["Attrition is the number of exits divided by average headcount for the period, expressed as a percentage."],
                 "Attrition % = Exits ÷ ((Opening + Closing) ÷ 2) × 100",
                 ["Enter opening headcount.", "Add joiners and leavers for the period.", "Read the attrition and retention rates."],
                 [{"q": "What is a healthy attrition rate?", "a": "Under 10–15% a year is generally healthy; high voluntary exits signal engagement issues."},
                  {"q": "How is retention different?", "a": "Retention is the complement of attrition: 100% minus the attrition rate."}]),
    ),
    _schema(
        "cost-of-attrition-calculator", "cost-of-attrition",
        "Cost of Attrition Calculator",
        "Total the recruitment, training and productivity cost of employee exits.",
        "cost of attrition, employee turnover cost, recruitment cost, hr cost",
        [
            {"id": "exits", "label": "Number of exits", "type": "number", "default": 20, "unit": "number", "min": 0, "max": 100000, "step": 1, "slider": True},
            {"id": "recruitment", "label": "Recruitment cost per hire", "type": "number", "default": 25000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000},
            {"id": "training", "label": "Training cost per hire", "type": "number", "default": 20000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000},
            {"id": "lost_productivity", "label": "Lost productivity per exit", "type": "number", "default": 40000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000},
            {"id": "vacancy_cost", "label": "Vacancy cost per exit", "type": "number", "default": 15000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000},
        ],
        ["attrition-rate-calculator", "true-employee-cost-calculator", "training-roi-calculator"],
        _content(["The cost per exit sums recruitment, training, lost productivity and the cost of the vacant position; multiply by exits."],
                 "Total = (Recruitment + Training + Lost productivity + Vacancy) × Exits",
                 ["Enter the number of exits.", "Enter the per-exit cost components.", "Read the total cost of attrition."],
                 [{"q": "What is the biggest hidden cost?", "a": "Lost productivity and the cost of vacancies usually exceed direct recruitment costs."},
                  {"q": "How can it be reduced?", "a": "Better engagement, career paths and competitive pay lower voluntary exits."}]),
    ),
    _schema(
        "true-employee-cost-calculator", "true-employee-cost",
        "True Cost of Employee Calculator",
        "See the full cost of an employee including workspace, equipment and benefits.",
        "true employee cost, cost to company, hidden employment cost, hr cost",
        [
            {"id": "ctc", "label": "Annual CTC", "type": "number", "default": 1200000, "unit": "currency", "min": 0, "max": 100000000, "step": 50000, "slider": True},
            {"id": "workspace", "label": "Workspace cost / year", "type": "number", "default": 120000, "unit": "currency", "min": 0, "max": 10000000, "step": 5000},
            {"id": "equipment", "label": "Equipment cost / year", "type": "number", "default": 60000, "unit": "currency", "min": 0, "max": 10000000, "step": 5000},
            {"id": "benefits", "label": "Benefits / year", "type": "number", "default": 50000, "unit": "currency", "min": 0, "max": 10000000, "step": 5000},
            {"id": "training", "label": "Training / year", "type": "number", "default": 30000, "unit": "currency", "min": 0, "max": 10000000, "step": 5000},
        ],
        ["cost-of-attrition-calculator", "training-roi-calculator", "manpower-planning-calculator"],
        _content(["CTC covers salary and statutory costs; the true cost adds workspace, equipment, benefits and training overhead."],
                 "True cost = CTC + Workspace + Equipment + Benefits + Training",
                 ["Enter the annual CTC.", "Add overhead per employee.", "Read the true annual and monthly cost."],
                 [{"q": "Why track true cost?", "a": "It gives the real cost of a role and improves budgeting and utilisation decisions."},
                  {"q": "Are these costs fixed?", "a": "Some are variable; remote work can cut workspace cost sharply."}]),
    ),
    _schema(
        "merit-increase-calculator", "merit-increase",
        "Merit Increase Calculator",
        "Build a revised salary from merit, market and promotion components.",
        "merit increase calculator, merit matrix, salary increase, compensation",
        [
            {"id": "salary", "label": "Current monthly salary", "type": "number", "default": 60000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000, "slider": True},
            {"id": "merit", "label": "Merit increase", "type": "number", "default": 8, "unit": "percent", "min": 0, "max": 50, "step": 0.5, "slider": True},
            {"id": "market", "label": "Market adjustment", "type": "number", "default": 2, "unit": "percent", "min": 0, "max": 30, "step": 0.5},
            {"id": "promotion", "label": "Promotion increase", "type": "number", "default": 0, "unit": "percent", "min": 0, "max": 50, "step": 0.5},
        ],
        ["salary-hike-calculator", "salary-structure-calculator", "bell-curve-calculator"],
        _content(["Merit, market and promotion increases are added and applied to the current salary to arrive at the revised figure."],
                 "New salary = Current × (1 + (Merit + Market + Promotion)%)",
                 ["Enter the current salary.", "Set the merit, market and promotion percentages.", "Read the revised salary and each component."],
                 [{"q": "How is merit decided?", "a": "Usually through a merit matrix linking performance rating to position in the salary range."},
                  {"q": "Should market adjustment be separate?", "a": "Yes, it corrects for pay-position movement independent of performance."}]),
    ),
    _schema(
        "bell-curve-calculator", "bell-curve",
        "Bell Curve Calculator (Performance Ratings)",
        "Model a normal distribution of performance ratings across a team.",
        "bell curve calculator, performance rating, normal distribution, forced ranking",
        [
            {"id": "employees", "label": "Team size", "type": "number", "default": 100, "unit": "number", "min": 1, "max": 100000, "step": 1, "slider": True},
            {"id": "mean", "label": "Mean rating", "type": "number", "default": 3, "unit": "number", "min": 1, "max": 5, "step": 0.1},
            {"id": "sd", "label": "Standard deviation", "type": "number", "default": 0.5, "unit": "number", "min": 0.1, "max": 2, "step": 0.1},
        ],
        ["merit-increase-calculator", "business-statistics-calculator", "manpower-planning-calculator"],
        _content(["Ratings are assumed to follow a normal distribution. Each band's headcount is the normal density times the team size."],
                 "Count = Team size × φ((rating − mean) ÷ SD) × SD",
                 ["Enter the team size.", "Set the mean rating and standard deviation.", "Review the expected rating distribution."],
                 [{"q": "Should ratings be forced?", "a": "Forced distribution can demotivate; many firms now use a guideline curve instead."},
                  {"q": "What does a larger SD mean?", "a": "More spread in performance, with fewer employees clustered at the average."}]),
    ),
    _schema(
        "manpower-planning-calculator", "manpower-planning",
        "Manpower Planning Calculator",
        "Estimate the gross hiring needed to hit a growth target net of attrition.",
        "manpower planning calculator, hiring plan, headcount, workforce planning",
        [
            {"id": "current", "label": "Current headcount", "type": "number", "default": 200, "unit": "number", "min": 0, "max": 1000000, "step": 1, "slider": True},
            {"id": "growth", "label": "Growth target", "type": "number", "default": 15, "unit": "percent", "min": 0, "max": 200, "step": 1, "slider": True},
            {"id": "attrition", "label": "Expected attrition", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 100, "step": 1},
            {"id": "lead_time", "label": "Hiring lead time", "type": "number", "default": 45, "unit": "days", "min": 0, "max": 365, "step": 5},
        ],
        ["recruitment-funnel-calculator", "attrition-rate-calculator", "cost-of-attrition-calculator"],
        _content(["Gross hiring equals the net headcount growth plus replacement hiring for expected attrition."],
                 "Gross hires = (Target − Current) + (Current × Attrition%)",
                 ["Enter current headcount.", "Set the growth target and attrition rate.", "Read gross hiring and the monthly run-rate."],
                 [{"q": "Why is gross hiring higher than growth?", "a": "You must also replace employees who leave during the year."},
                  {"q": "How does lead time matter?", "a": "Longer lead times mean you must start hiring well before the requirement."}]),
    ),
    _schema(
        "recruitment-funnel-calculator", "recruitment-funnel",
        "Recruitment Funnel Calculator",
        "Model applicant flow through screening, interviews, offers and hires.",
        "recruitment funnel calculator, hiring funnel, conversion rate, recruitment metrics",
        [
            {"id": "applicants", "label": "Applicants", "type": "number", "default": 1000, "unit": "number", "min": 0, "max": 10000000, "step": 10, "slider": True},
            {"id": "screen", "label": "Screening pass rate", "type": "number", "default": 40, "unit": "percent", "min": 0, "max": 100, "step": 1, "slider": True},
            {"id": "interview", "label": "Interview pass rate", "type": "number", "default": 50, "unit": "percent", "min": 0, "max": 100, "step": 1},
            {"id": "offer", "label": "Offer rate", "type": "number", "default": 25, "unit": "percent", "min": 0, "max": 100, "step": 1},
            {"id": "accept", "label": "Offer acceptance rate", "type": "number", "default": 80, "unit": "percent", "min": 0, "max": 100, "step": 1},
        ],
        ["manpower-planning-calculator", "attrition-rate-calculator", "cost-of-attrition-calculator"],
        _content(["Each stage applies its conversion rate to the previous stage to show how many candidates reach the next step."],
                 "Hires = Applicants × Screen% × Interview% × Offer% × Accept%",
                 ["Enter the number of applicants.", "Set the conversion rate at each stage.", "Read the final hires and overall conversion."],
                 [{"q": "What is a good acceptance rate?", "a": "Above 80% is healthy; low acceptance often signals pay or brand issues."},
                  {"q": "How many applicants per hire?", "a": "Divide applications by hires; it shows sourcing efficiency."}]),
    ),
    _schema(
        "absenteeism-calculator", "absenteeism",
        "Absenteeism Calculator",
        "Compute the absenteeism rate and the cost of lost mandays.",
        "absenteeism calculator, employee absence, mandays lost, attendance",
        [
            {"id": "employees", "label": "Number of employees", "type": "number", "default": 100, "unit": "number", "min": 1, "max": 1000000, "step": 1, "slider": True},
            {"id": "work_days", "label": "Working days per month", "type": "number", "default": 22, "unit": "days", "min": 1, "max": 31, "step": 1},
            {"id": "lost_days", "label": "Mandays lost", "type": "number", "default": 120, "unit": "days", "min": 0, "max": 10000000, "step": 1, "slider": True},
            {"id": "daily_cost", "label": "Cost per manday", "type": "number", "default": 1500, "unit": "currency", "min": 0, "max": 1000000, "step": 100},
        ],
        ["attrition-rate-calculator", "cost-of-attrition-calculator", "manpower-planning-calculator"],
        _content(["Absenteeism is lost mandays as a percentage of total available mandays; the cost multiplies lost days by the daily cost."],
                 "Absenteeism % = Lost mandays ÷ (Employees × Working days) × 100",
                 ["Enter the number of employees and working days.", "Enter mandays lost and the daily cost.", "Read the rate and cost of absence."],
                 [{"q": "What is an acceptable absence rate?", "a": "Around 2–3% is normal; higher rates hurt productivity and cost."},
                  {"q": "How can absence be reduced?", "a": "Clear leave policy, wellbeing support and return-to-work interviews help."}]),
    ),
    _schema(
        "training-roi-calculator", "training-roi",
        "Training ROI Calculator",
        "Measure the return and benefit-cost ratio of a training program.",
        "training roi calculator, learning and development, benefit cost ratio, l&d",
        [
            {"id": "cost", "label": "Total training cost", "type": "number", "default": 200000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
            {"id": "employees", "label": "Employees trained", "type": "number", "default": 20, "unit": "number", "min": 1, "max": 100000, "step": 1},
            {"id": "monthly_gain", "label": "Productivity gain / employee / month", "type": "number", "default": 2000, "unit": "currency", "min": 0, "max": 10000000, "step": 100},
            {"id": "months", "label": "Benefit period", "type": "number", "default": 12, "unit": "months", "min": 1, "max": 60, "step": 1},
        ],
        ["true-employee-cost-calculator", "cost-of-attrition-calculator", "merit-increase-calculator"],
        _content(["The benefit is the productivity gain per employee over the benefit period; ROI is net benefit divided by cost."],
                 "ROI = (Benefit − Cost) ÷ Cost × 100;  BCR = Benefit ÷ Cost",
                 ["Enter the training cost and number of trainees.", "Estimate the monthly productivity gain.", "Set the benefit period and read ROI."],
                 [{"q": "How do I estimate productivity gain?", "a": "Use output, quality or time saved data, validated with managers before and after."},
                  {"q": "What is a good training ROI?", "a": "Many L&D programs target 100% or more, but even break-even can be worthwhile for compliance."}]),
    ),
    _schema(
        "gig-delivery-driver-earnings-calculator", "gig-delivery",
        "Gig Delivery Driver Earnings Calculator",
        "Estimate net monthly earnings for delivery riders after fuel and costs.",
        "gig earnings calculator, delivery driver income, swiggy zomato earnings, rider pay",
        [
            {"id": "orders", "label": "Orders per day", "type": "number", "default": 20, "unit": "number", "min": 0, "max": 200, "step": 1, "slider": True},
            {"id": "per_order", "label": "Payout per order", "type": "number", "default": 35, "unit": "currency", "min": 0, "max": 10000, "step": 1},
            {"id": "tips", "label": "Tips per day", "type": "number", "default": 100, "unit": "currency", "min": 0, "max": 10000, "step": 10},
            {"id": "days", "label": "Working days per month", "type": "number", "default": 26, "unit": "days", "min": 1, "max": 31, "step": 1},
            {"id": "fuel", "label": "Fuel cost per day", "type": "number", "default": 150, "unit": "currency", "min": 0, "max": 10000, "step": 10},
            {"id": "other", "label": "Other costs per day", "type": "number", "default": 50, "unit": "currency", "min": 0, "max": 10000, "step": 10},
        ],
        ["freelancer-hourly-rate-calculator", "overtime-pay-calculator", "true-employee-cost-calculator"],
        _content(["Gross daily pay is orders times payout plus tips; fuel and other costs are deducted to give net daily and monthly earnings."],
                 "Monthly net = ((Orders × Payout) + Tips − Fuel − Other) × Days",
                 ["Enter the orders you complete per day.", "Add tips and your daily costs.", "Read daily and monthly net earnings."],
                 [{"q": "Are gig earnings taxable?", "a": "Yes, as business income under Section 44AD presumptive taxation if eligible."},
                  {"q": "How can riders earn more?", "a": "Target peak-hour incentives, high-tip zones and lower fuel cost per delivery."}]),
    ),
    _schema(
        "youtube-instagram-earnings-calculator", "creator-earnings",
        "YouTube & Instagram Earnings Calculator",
        "Estimate creator income from ad revenue, sponsorships and affiliate sales.",
        "youtube earnings calculator, instagram earnings, creator income, rpm, sponsorship",
        [
            {"id": "views", "label": "Monthly views", "type": "number", "default": 500000, "unit": "number", "min": 0, "max": 1000000000, "step": 1000, "slider": True},
            {"id": "rpm", "label": "RPM per 1,000 views", "type": "number", "default": 40, "unit": "currency", "min": 0, "max": 100000, "step": 1},
            {"id": "sponsors", "label": "Sponsors per month", "type": "number", "default": 2, "unit": "number", "min": 0, "max": 100, "step": 1},
            {"id": "sponsor_rate", "label": "Rate per sponsorship", "type": "number", "default": 25000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000},
            {"id": "affiliate", "label": "Affiliate / merch income", "type": "number", "default": 5000, "unit": "currency", "min": 0, "max": 10000000, "step": 1000},
        ],
        ["gig-delivery-driver-earnings-calculator", "freelancer-hourly-rate-calculator", "market-size-calculator"],
        _content(["Ad revenue is views divided by a thousand times the RPM. Sponsorships and affiliate income are added to give total monthly income."],
                 "Ad revenue = (Views ÷ 1,000) × RPM;  Total = Ad + Sponsors + Affiliate",
                 ["Enter your monthly views and RPM.", "Add your sponsorship deals and rate.", "Include affiliate or merchandise income."],
                 [{"q": "What RPM should I expect?", "a": "Indian creators often see ₹20–₹80 per 1,000 views depending on niche and geography."},
                  {"q": "Why is sponsorship income higher?", "a": "Brand deals pay for audience access and usually exceed AdSense revenue."}]),
    ),
    _schema(
        "freelancer-hourly-rate-calculator", "freelancer-rate",
        "Freelancer Hourly Rate Calculator",
        "Find the hourly rate you must charge to hit your income target.",
        "freelancer rate calculator, hourly rate, consulting rate, freelance income",
        [
            {"id": "target", "label": "Desired annual take-home", "type": "number", "default": 1200000, "unit": "currency", "min": 0, "max": 100000000, "step": 50000, "slider": True},
            {"id": "expenses", "label": "Annual business expenses", "type": "number", "default": 120000, "unit": "currency", "min": 0, "max": 10000000, "step": 10000},
            {"id": "tax", "label": "Tax rate", "type": "number", "default": 20, "unit": "percent", "min": 0, "max": 50, "step": 1},
            {"id": "hours", "label": "Billable hours per week", "type": "number", "default": 25, "unit": "hours", "min": 1, "max": 80, "step": 1, "slider": True},
            {"id": "weeks", "label": "Working weeks per year", "type": "number", "default": 48, "unit": "weeks", "min": 1, "max": 52, "step": 1},
        ],
        ["gig-delivery-driver-earnings-calculator", "creator-earnings-calculator", "true-employee-cost-calculator"],
        _content(["Gross revenue must cover your income target, business expenses and taxes. Dividing by billable hours gives the minimum hourly rate."],
                 "Hourly rate = (Target + Expenses) ÷ (1 − Tax%) ÷ Billable hours",
                 ["Enter your desired annual income.", "Add business expenses and your tax rate.", "Set billable hours per week and working weeks."],
                 [{"q": "Why not bill 40 hours a week?", "a": "Sales, admin and learning are non-billable; 20–30 billable hours a week is realistic."},
                  {"q": "Should I raise rates each year?", "a": "Yes, review rates annually for inflation, demand and improved skills."}]),
    ),
]
