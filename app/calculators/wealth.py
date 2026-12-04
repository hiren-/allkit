"""Wealth, FIRE & Retirement calculators."""
from ..engine import format as f
from ..engine.finance import fv_lumpsum, fv_annuity, real_value, doubling_time, future_cost, xirr

FREQ = {"weekly": 52, "monthly": 12, "quarterly": 4, "annual": 1}


def _milestones(balances, per_year, currency="INR"):
    targets = [100000, 200000, 500000, 1000000, 2500000, 5000000, 10000000]
    out = []
    for t in targets:
        yr = None
        for idx, b in enumerate(balances):
            if b >= t:
                yr = idx // per_year + 1
                break
        if yr:
            out.append(f.milestone("First {}".format(f.short(t, currency)), "Year {}".format(yr), 100, True))
        else:
            pct = round(balances[-1] / t * 100) if balances else 0
            out.append(f.milestone("First {}".format(f.short(t, currency)), "not reached", min(pct, 99), False))
    return out


# --------------------------------------------------------------------------- #
def sip(inputs, schema):
    cur = schema.get("currency", "INR")
    amt = f.numval(inputs.get("sip"), 0)
    per_year = FREQ.get(inputs.get("frequency", "monthly"), 12)
    years = int(f.numval(inputs.get("years"), 10))
    rate = f.numval(inputs.get("return"), 12)
    stepup = f.numval(inputs.get("stepup"), 0)
    step_every = {"year": per_year, "6m": max(1, per_year // 2), "quarter": max(1, per_year // 4)}.get(
        inputs.get("stepup_every", "year"), per_year)
    lump = f.numval(inputs.get("lumpsum"), 0)
    inflation = f.numval(inputs.get("inflation"), 6)

    n = max(int(round(years * per_year)), 1)
    r = rate / 100.0 / per_year
    bal = lump
    invested = lump
    balances = []
    table_rows = []
    yearly = []
    cur_amt = amt
    for k in range(n):
        if k > 0 and k % step_every == 0:
            cur_amt *= (1 + stepup / 100.0)
        bal = (bal + cur_amt) * (1 + r)
        invested += cur_amt
        balances.append(bal)
        if (k + 1) % per_year == 0 or k == n - 1:
            year_no = (k + 1) // per_year or (k // per_year + 1)
            yearly.append((k, bal, invested, cur_amt))

    fv = balances[-1] if balances else 0
    returns = fv - invested
    real = real_value(fv, inflation, years)
    cards = [
        f.card("Total invested", invested, f.short(invested, cur), cur),
        f.card("Estimated returns", returns, f.short(returns, cur), cur),
        f.card("Worth in today's money", real, "at {}% inflation".format(inflation), cur),
    ]
    stats = [
        f.stat("Number of installments", f.int_(n), "{} for {} years".format(inputs.get("frequency", "monthly"), years)),
        f.stat("Multiple of money", f.ratio(fv / invested if invested else 0), "on invested amount"),
    ]
    rows_y = []
    prev_inv = lump
    for idx, (k, b, inv, camt) in enumerate(yearly, start=1):
        invested_this_year = inv - prev_inv
        prev_inv = inv
        rows_y.append([str(idx), f.money(camt, 0, cur), f.money(invested_this_year, 0, cur),
                       f.money(inv, 0, cur), f.money(b - inv, 0, cur), f.money(b, 0, cur)])
    rows_m = []
    for i, b in enumerate(balances[:240], start=1):
        rows_m.append([str(i), f.money(b, 0, cur)])
    vm = {
        "summary": f.summary("Maturity value after {} years".format(years), fv,
                             "{} · {} your money".format(f.short(fv, cur), f.ratio(fv / invested if invested else 0)), cur),
        "cards": cards,
        "stats": stats,
        "chart": f.chart("line", ["Year {}".format(i) for i in range(1, len(yearly) + 1)],
                         [{"label": "Value", "data": [round(b) for _, b, _, _ in yearly], "fill": True},
                          {"label": "Invested", "data": [round(inv) for _, _, inv, _ in yearly], "dashed": True}], True),
        "tables": {
            "year": f.table(["Year", "Installment", "Invested this year", "Total invested", "Returns", "Year-end value"], rows_y, "Year-wise breakdown"),
            "period": f.table(["Period", "Balance"], rows_m, "Per-installment schedule"),
        },
        "milestones": _milestones(balances, per_year, cur),
        "exportTables": ["year", "period"],
    }
    return vm


def lumpsum(inputs, schema):
    cur = schema.get("currency", "INR")
    amount = f.numval(inputs.get("amount"), 0)
    years = f.numval(inputs.get("years"), 10)
    rate = f.numval(inputs.get("return"), 12)
    inflation = f.numval(inputs.get("inflation"), 6)
    fv = fv_lumpsum(amount, rate, years)
    real = real_value(fv, inflation, years)
    gains = fv - amount
    rows = []
    for y in range(1, int(years) + 1):
        v = fv_lumpsum(amount, rate, y)
        rows.append([str(y), f.money(v, 0, cur), f.money(v - amount, 0, cur), f.money(real_value(v, inflation, y), 0, cur)])
    return {
        "summary": f.summary("Future value after {} years".format(f.int_(years)), fv,
                             "{} invested · {} gains".format(f.short(amount, cur), f.short(gains, cur)), cur),
        "cards": [
            f.card("Invested", amount, "", cur),
            f.card("Estimated gains", gains, "", cur),
            f.card("Value in today's money", real, "at {}% inflation".format(inflation), cur),
            f.card("Doubling time (Rule of 72)", doubling_time(rate), "years" if doubling_time(rate) else "—", cur, "text"),
        ],
        "chart": f.chart("line", ["Year {}".format(r[0]) for r in rows],
                         [{"label": "Value", "data": [fv_lumpsum(amount, rate, int(r[0])) for r in rows], "fill": True}], True),
        "tables": {"year": f.table(["Year", "Value", "Gains", "In today's money"], rows, "Year-wise growth")},
    }


def swp(inputs, schema):
    cur = schema.get("currency", "INR")
    corpus = f.numval(inputs.get("corpus"), 0)
    withdrawal = f.numval(inputs.get("withdrawal"), 0)
    years = int(f.numval(inputs.get("years"), 20))
    rate = f.numval(inputs.get("return"), 8)
    increase = f.numval(inputs.get("increase"), 0)

    r = rate / 100.0 / 12.0
    bal = corpus
    w = withdrawal
    annual_rows = []
    yearly_balances = []
    depleted_month = None
    for m in range(1, years * 12 + 1):
        if m > 1 and (m - 1) % 12 == 0:
            w *= (1 + increase / 100.0)
        opening = bal
        if bal <= 0:
            depleted_month = depleted_month or m
            bal = 0.0
        else:
            take = min(w, bal)
            bal = (bal - take) * (1 + r)
        if m % 12 == 0 or m == years * 12:
            annual_rows.append([str((m - 1) // 12 + 1), f.money(opening, 0, cur), f.money(w, 0, cur), f.money(max(bal, 0), 0, cur)])
            yearly_balances.append(max(bal, 0))
    return {
        "summary": f.summary("Corpus left after {} years".format(years), max(bal, 0),
                             "withdrawing {} / month".format(f.money(withdrawal, 0, cur)), cur),
        "cards": [
            f.card("Starting corpus", corpus, "", cur),
            f.card("Monthly withdrawal", withdrawal, "", cur),
            f.card("Ending balance", max(bal, 0), "after {} years".format(years), cur),
            f.card("Corpus lasts", "Never depletes" if depleted_month is None else "{} years".format(round(depleted_month / 12, 1)), "", cur, "text"),
        ],
        "chart": f.chart("line", ["Year {}".format(i) for i in range(1, len(yearly_balances) + 1)],
                         [{"label": "Balance", "data": [round(x) for x in yearly_balances], "fill": True}], True),
        "tables": {"year": f.table(["Year", "Opening", "Withdrawn", "Closing"], annual_rows, "Year-wise withdrawals")},
    }


def fire_number(inputs, schema):
    cur = schema.get("currency", "INR")
    expense = f.numval(inputs.get("monthly_expense"), 0)
    swr = f.numval(inputs.get("swr"), 4)
    inflation = f.numval(inputs.get("inflation"), 6)
    years = f.numval(inputs.get("years"), 0)
    annual = expense * 12
    standard = annual / (swr / 100.0)
    lean = standard * 0.7
    fat = standard * 2
    future = future_cost(annual, inflation, years)
    future_corpus = future / (swr / 100.0)
    rows = []
    for y in range(0, int(max(years, 30)) + 1):
        rows.append([str(y), f.money(future_cost(standard, inflation, y), 0, cur)])
    return {
        "summary": f.summary("Your FIRE number", standard, "{} × annual expense at {:.0f}% SWR".format(f.short(annual, cur), swr), cur),
        "cards": [
            f.card("Lean FIRE", lean, "70% of standard", cur),
            f.card("Standard FIRE", standard, "", cur),
            f.card("Fat FIRE", fat, "2× standard", cur),
        ],
        "stats": [
            f.stat("Annual expense", f.money(annual, 0, cur)),
            f.stat("Corpus needed at retirement", f.money(future_corpus, 0, cur), "in {} years".format(f.int_(years)) if years else "today's target"),
        ],
        "chart": f.chart("line", ["Year {}".format(r[0]) for r in rows[:31]],
                         [{"label": "FIRE target", "data": [future_cost(standard, inflation, i) for i in range(len(rows[:31]))], "fill": True}], True),
        "tables": {"year": f.table(["Year", "Inflation-adjusted target"], rows, "Target growth")},
    }


def emergency_fund(inputs, schema):
    cur = schema.get("currency", "INR")
    expense = f.numval(inputs.get("monthly_expense"), 0)
    months = f.numval(inputs.get("months"), 6)
    buffer = f.numval(inputs.get("buffer"), 10)
    base = expense * months
    target = base * (1 + buffer / 100.0)
    rows = [["Expenses", f.money(base, 0, cur)], ["Buffer ({}%)".format(f.int_(buffer)), f.money(target - base, 0, cur)], ["Target", f.money(target, 0, cur)]]
    return {
        "summary": f.summary("Emergency fund target", target, "{} months of expenses + {}% buffer".format(f.int_(months), f.int_(buffer)), cur),
        "cards": [f.card("Monthly expense", expense, "", cur), f.card("Months covered", months, "", cur, "int"), f.card("Target corpus", target, "", cur)],
        "tables": {"breakup": f.table(["Item", "Amount"], rows, "Break-up")},
    }


def goal_planner(inputs, schema):
    cur = schema.get("currency", "INR")
    goal = f.numval(inputs.get("goal"), 0)
    years = f.numval(inputs.get("years"), 10)
    rate = f.numval(inputs.get("return"), 12)
    inflation = f.numval(inputs.get("inflation"), 6)
    existing = f.numval(inputs.get("existing"), 0)
    target = future_cost(goal, inflation, years)
    existing_fv = fv_lumpsum(existing, rate, years)
    shortfall = max(target - existing_fv, 0)
    per_year = 12
    n = max(int(round(years * per_year)), 1)
    r = rate / 100.0 / per_year
    if r == 0:
        monthly = shortfall / n
    else:
        monthly = shortfall * r / (((1 + r) ** n - 1) * (1 + r))
    rows = []
    for y in range(1, int(years) + 1):
        rows.append([str(y), f.money(future_cost(goal, inflation, y), 0, cur)])
    return {
        "summary": f.summary("Monthly investment needed", monthly, "to reach {} in {} years".format(f.short(target, cur), f.int_(years)), cur),
        "cards": [
            f.card("Goal (today's cost)", goal, "", cur),
            f.card("Future cost", target, "at {}% inflation".format(inflation), cur),
            f.card("Existing savings", existing, "grows to {}".format(f.short(existing_fv, cur)), cur),
            f.card("Shortfall", shortfall, "", cur),
        ],
        "chart": f.chart("line", ["Year {}".format(r[0]) for r in rows],
                         [{"label": "Future cost", "data": [future_cost(goal, inflation, i + 1) for i in range(len(rows))], "fill": True}], True),
        "tables": {"year": f.table(["Year", "Future cost"], rows, "Rising goal cost")},
    }


def inflation(inputs, schema):
    cur = schema.get("currency", "INR")
    amount = f.numval(inputs.get("amount"), 100000)
    years = f.numval(inputs.get("years"), 10)
    rate = f.numval(inputs.get("inflation"), 6)
    future = future_cost(amount, rate, years)
    power = real_value(amount, rate, years)
    rows = []
    for y in range(1, int(years) + 1):
        rows.append([str(y), f.money(future_cost(amount, rate, y), 0, cur), f.money(real_value(amount, rate, y), 0, cur)])
    return {
        "summary": f.summary("Future cost in {} years".format(f.int_(years)), future,
                             "{} today will cost this much at {}% inflation".format(f.short(amount, cur), f.int_(rate)), cur),
        "cards": [
            f.card("Today's amount", amount, "", cur),
            f.card("Future cost", future, "", cur),
            f.card("Purchasing power left", power, "of {} today".format(f.short(amount, cur)), cur),
            f.card("Price doubling time", doubling_time(rate), "years", cur, "text"),
        ],
        "tables": {"year": f.table(["Year", "Future cost", "Value of {} today".format(f.short(amount, cur))], rows, "Year-wise")},
    }


def bond_yield(inputs, schema):
    cur = schema.get("currency", "INR")
    face = f.numval(inputs.get("face"), 1000)
    coupon = f.numval(inputs.get("coupon"), 8)
    price = f.numval(inputs.get("price"), 1000)
    years = f.numval(inputs.get("years"), 5)
    freq = int(f.numval(inputs.get("frequency"), 1))

    c = face * coupon / 100.0 / freq
    n = max(int(years * freq), 1)

    def pv(ytm):
        y = ytm / 100.0 / freq
        total = 0.0
        for t in range(1, n + 1):
            total += c / ((1 + y) ** t)
        total += face / ((1 + y) ** n)
        return total

    lo, hi = -50.0, 200.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if pv(mid) > price:
            lo = mid
        else:
            hi = mid
    ytm = (lo + hi) / 2
    current_yield = (face * coupon / 100.0) / price * 100.0
    cashflows = []
    rows = []
    for t in range(1, n + 1):
        yr = t // freq + (1 if t % freq else 0)
        rows.append([str(t), f.money(c, 2, cur), f.money(c / ((1 + ytm / 100.0 / freq) ** t), 2, cur)])
    return {
        "summary": f.summary("Yield to maturity", "{}%".format(f.num(ytm, 2)), "at a price of {}".format(f.money(price, 2, cur)), cur, "text"),
        "cards": [
            f.card("Current yield", "{}%".format(f.num(current_yield, 2)), "", cur, "text"),
            f.card("Annual coupon", face * coupon / 100.0, "{}% of face value".format(coupon), cur),
            f.card("Price", price, "face {}".format(f.money(face, 0, cur)), cur, "currency2"),
        ],
        "tables": {"cf": f.table(["Period", "Cash flow", "PV"], rows, "Cash flows")},
    }


def xirr_calc(inputs, schema):
    from datetime import date
    cur = schema.get("currency", "INR")
    monthly = f.numval(inputs.get("monthly"), 0)
    years = int(f.numval(inputs.get("years"), 10))
    final = f.numval(inputs.get("final"), 0)
    start = date(2020, 1, 1)
    flows = []
    invested = 0.0
    for m in range(years * 12):
        d = start.toordinal() + int(m * 30.44)
        flows.append((d, -monthly))
        invested += monthly
    flows.append((start.toordinal() + int(years * 365.25), final))
    rate = xirr(flows)
    return {
        "summary": f.summary("Annualised return (XIRR)", f.pct(rate * 100 if rate is not None else 0, 2),
                             "on {} invested".format(f.short(invested, cur)), cur, "text"),
        "cards": [
            f.card("Total invested", invested, "", cur),
            f.card("Final value", final, "", cur),
            f.card("Absolute return", f.pct((final - invested) / invested * 100 if invested else 0, 2), "", cur, "text"),
        ],
    }


def retirement_bucket(inputs, schema):
    cur = schema.get("currency", "INR")
    expense = f.numval(inputs.get("monthly_expense"), 0)
    age = f.numval(inputs.get("age"), 30)
    retire = f.numval(inputs.get("retire_age"), 60)
    life = f.numval(inputs.get("life"), 85)
    inflation = f.numval(inputs.get("inflation"), 6)
    post_return = f.numval(inputs.get("return"), 8)
    years_to = max(retire - age, 0)
    retirement_years = max(life - retire, 0)
    annual_now = expense * 12
    annual_at_retire = future_cost(annual_now, inflation, years_to)
    real = (post_return - inflation) / 100.0
    if real == 0:
        corpus = annual_at_retire * retirement_years
    else:
        corpus = annual_at_retire * (1 - (1 + real) ** (-retirement_years)) / real
    return {
        "summary": f.summary("Corpus needed at retirement", corpus,
                             "to fund {} years from age {}".format(f.int_(retirement_years), f.int_(retire)), cur),
        "cards": [
            f.card("Years to retirement", years_to, "", cur, "int"),
            f.card("Annual expense at retirement", annual_at_retire, "", cur),
            f.card("Retirement duration", retirement_years, "years", cur, "int"),
        ],
    }


ENGINES = {
    "sip": sip,
    "lumpsum": lumpsum,
    "swp": swp,
    "fire-number": fire_number,
    "emergency-fund": emergency_fund,
    "goal-planner": goal_planner,
    "inflation": inflation,
    "bond-yield": bond_yield,
    "xirr": xirr_calc,
    "retirement-bucket": retirement_bucket,
}


SCHEMAS = [
    {
        "slug": "sip-calculator", "engine": "sip", "category": "wealth",
        "title": "SIP Calculator with Step-Up",
        "h1": "SIP Calculator with Step-Up",
        "description": "Project the future value of weekly, monthly, quarterly or annual SIPs with step-up, inflation and lump-sum top-up.",
        "keywords": "sip calculator, step up sip, systematic investment plan, mutual fund returns",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Weekly, monthly, quarterly & annual SIPs", "Annual, half-yearly or quarterly step-up", "Year-wise & per-installment schedule export"],
        "inputs": [
            {"id": "sip", "label": "Investment per installment", "type": "number", "default": 10000, "unit": "currency", "min": 500, "max": 1000000, "step": 500, "slider": True},
            {"id": "frequency", "label": "Frequency", "type": "radio", "default": "monthly", "options": ["weekly", "monthly", "quarterly", "annual"]},
            {"id": "return", "label": "Expected return (p.a.)", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 30, "step": 0.5, "slider": True},
            {"id": "years", "label": "Investment period", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "stepup", "label": "Annual step-up", "type": "number", "default": 0, "unit": "percent", "min": 0, "max": 25, "step": 1, "slider": True, "help": "Increase your installment by this percentage periodically."},
            {"id": "stepup_every", "label": "Step-up every", "type": "radio", "default": "year", "options": ["year", "6m", "quarter"]},
            {"id": "lumpsum", "label": "Initial lump sum (optional)", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 10000000, "step": 10000},
            {"id": "inflation", "label": "Inflation (for real value)", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
        ],
        "related": ["lumpsum-calculator", "swp-calculator", "fire-number-calculator", "goal-planner-calculator"],
        "content": {
            "how_it_works": ["Each installment is invested at the start of the period and compounds until maturity (annuity-due), the convention used by AMCs and most SIP calculators."],
            "formula": "FV = P × [((1+i)^n − 1) ÷ i] × (1+i)   where i = periodic return, n = installments",
            "how_to": ["Enter the amount you invest each installment and choose how often.", "Set a realistic expected return (10–12% for diversified equity over long periods).", "Add an annual step-up to match expected salary increases."],
            "faq": [
                {"q": "What is a step-up SIP?", "a": "A step-up SIP increases your installment by a fixed percentage at regular intervals, usually every year."},
                {"q": "Are SIP returns taxable?", "a": "For equity funds, gains above ₹1.25 lakh a year held over 12 months are taxed as LTCG at 12.5%; short-term gains at 20%."},
            ],
        },
    },
    {
        "slug": "lumpsum-calculator", "engine": "lumpsum", "category": "wealth",
        "title": "Lumpsum Investment Calculator",
        "h1": "Lumpsum Investment Calculator",
        "description": "See what a one-time investment grows to, in nominal and inflation-adjusted terms.",
        "keywords": "lumpsum calculator, one time investment, compound interest, future value",
        "highlights": ["Year-wise compounding table", "Real value after inflation", "Rule-of-72 doubling time"],
        "inputs": [
            {"id": "amount", "label": "Investment amount", "type": "number", "default": 100000, "unit": "currency", "min": 1000, "max": 10000000, "step": 5000, "slider": True},
            {"id": "years", "label": "Investment period", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "return", "label": "Expected return (p.a.)", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 30, "step": 0.5, "slider": True},
            {"id": "inflation", "label": "Inflation", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
        ],
        "related": ["sip-calculator", "swp-calculator", "inflation-calculator"],
        "content": {"how_it_works": ["A lumpsum compounds at the given annual rate for the full period: FV = P × (1 + r)^n."],
                    "formula": "FV = P × (1 + r)^n",
                    "faq": [{"q": "Is lumpsum better than SIP?", "a": "SIP averages out market volatility; lumpsum can win when markets trend up. It depends on timing and risk appetite."}]},
    },
    {
        "slug": "swp-calculator", "engine": "swp", "category": "wealth",
        "title": "SWP Calculator (Systematic Withdrawal Plan)",
        "h1": "SWP Calculator",
        "description": "Check how long your corpus lasts with monthly withdrawals, annual increases and a return assumption.",
        "keywords": "swp calculator, systematic withdrawal plan, retirement income, corpus",
        "inputs": [
            {"id": "corpus", "label": "Starting corpus", "type": "number", "default": 5000000, "unit": "currency", "min": 100000, "max": 100000000, "step": 100000, "slider": True},
            {"id": "withdrawal", "label": "Monthly withdrawal", "type": "number", "default": 30000, "unit": "currency", "min": 1000, "max": 1000000, "step": 1000, "slider": True},
            {"id": "return", "label": "Expected return (p.a.)", "type": "number", "default": 8, "unit": "percent", "min": 0, "max": 20, "step": 0.5, "slider": True},
            {"id": "increase", "label": "Annual increase in withdrawal", "type": "number", "default": 0, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "years", "label": "Years to project", "type": "number", "default": 20, "unit": "years", "min": 1, "max": 40, "step": 1},
        ],
        "related": ["sip-calculator", "retirement-bucket-calculator", "fire-number-calculator"],
        "content": {"how_it_works": ["Each month the withdrawal is taken at the start and the balance grows at the monthly return."],
                    "faq": [{"q": "When does the corpus run out?", "a": "When monthly withdrawals exceed the growth, the corpus depletes; this calculator shows the ending balance and whether it lasts."}]},
    },
    {
        "slug": "fire-number-calculator", "engine": "fire-number", "category": "wealth",
        "title": "FIRE Number Calculator",
        "h1": "FIRE Number Calculator",
        "description": "Find your Lean, Standard and Fat FIRE targets and see how they change with inflation.",
        "keywords": "fire calculator, financial independence retire early, safe withdrawal rate, corpus",
        "inputs": [
            {"id": "monthly_expense", "label": "Monthly expenses", "type": "number", "default": 50000, "unit": "currency", "min": 5000, "max": 1000000, "step": 5000, "slider": True},
            {"id": "swr", "label": "Safe withdrawal rate", "type": "number", "default": 4, "unit": "percent", "min": 2, "max": 10, "step": 0.5},
            {"id": "inflation", "label": "Inflation", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "years", "label": "Years to retirement", "type": "number", "default": 20, "unit": "years", "min": 0, "max": 40, "step": 1},
        ],
        "related": ["retirement-bucket-calculator", "sip-calculator", "swp-calculator"],
        "content": {"how_it_works": ["Your FIRE number is annual expenses divided by a safe withdrawal rate."],
                    "formula": "FIRE number = annual expenses ÷ safe withdrawal rate",
                    "faq": [{"q": "What is a safe withdrawal rate?", "a": "4% is a common starting point (the ‘4% rule’); some prefer 3% for longer retirements."}]},
    },
    {
        "slug": "emergency-fund-calculator", "engine": "emergency-fund", "category": "wealth",
        "title": "Emergency Fund Calculator",
        "h1": "Emergency Fund Calculator",
        "description": "Work out how much cash buffer you need based on monthly expenses and months of cover.",
        "keywords": "emergency fund calculator, contingency, liquid savings",
        "inputs": [
            {"id": "monthly_expense", "label": "Monthly expenses", "type": "number", "default": 40000, "unit": "currency", "min": 5000, "max": 500000, "step": 5000, "slider": True},
            {"id": "months", "label": "Months of cover", "type": "number", "default": 6, "unit": "months", "min": 1, "max": 24, "step": 1, "slider": True},
            {"id": "buffer", "label": "Extra buffer", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 50, "step": 5},
        ],
        "related": ["sip-calculator", "fire-number-calculator"],
        "content": {"faq": [{"q": "Where should I keep an emergency fund?", "a": "In liquid, low-risk instruments such as savings accounts, liquid funds or short-term FDs."}]},
    },
    {
        "slug": "goal-planner-calculator", "engine": "goal-planner", "category": "wealth",
        "title": "Goal Planner: Education, Wedding, Car, House",
        "h1": "Goal Planner Calculator",
        "description": "Find the monthly investment needed to reach any financial goal after inflation.",
        "keywords": "goal planner, financial goal calculator, education, wedding, house",
        "inputs": [
            {"id": "goal", "label": "Goal cost (today's prices)", "type": "number", "default": 2000000, "unit": "currency", "min": 100000, "max": 100000000, "step": 100000, "slider": True},
            {"id": "years", "label": "Years to goal", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "return", "label": "Expected return", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 25, "step": 0.5, "slider": True},
            {"id": "inflation", "label": "Inflation", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "existing", "label": "Existing savings", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 100000000, "step": 50000},
        ],
        "related": ["sip-calculator", "lumpsum-calculator"],
        "content": {"how_it_works": ["The goal is inflated to its future cost, existing savings are grown, and the shortfall is converted to a monthly SIP."]},
    },
    {
        "slug": "inflation-calculator", "engine": "inflation", "category": "wealth",
        "title": "Inflation Calculator",
        "h1": "Inflation Calculator",
        "description": "Find the future cost of anything and how much purchasing power your money loses.",
        "keywords": "inflation calculator, future cost, purchasing power",
        "inputs": [
            {"id": "amount", "label": "Amount today", "type": "number", "default": 100000, "unit": "currency", "min": 1000, "max": 100000000, "step": 10000, "slider": True},
            {"id": "years", "label": "Years", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 50, "step": 1, "slider": True},
            {"id": "inflation", "label": "Inflation rate", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 20, "step": 0.5, "slider": True},
        ],
        "related": ["lumpsum-calculator", "goal-planner-calculator"],
        "content": {"formula": "Future cost = P × (1 + i)^n"},
    },
    {
        "slug": "bond-yield-calculator", "engine": "bond-yield", "category": "wealth",
        "title": "Bond Calculator: Price, Yield to Maturity (YTM) & Post-tax Return",
        "h1": "Bond Yield Calculator",
        "description": "YTM from price or price from yield, with accrued interest and cash-flow table.",
        "keywords": "bond calculator, ytm, yield to maturity, bond price, coupon",
        "inputs": [
            {"id": "face", "label": "Face value", "type": "number", "default": 1000, "unit": "currency", "min": 100, "max": 1000000, "step": 100},
            {"id": "coupon", "label": "Coupon rate", "type": "number", "default": 8, "unit": "percent", "min": 0, "max": 20, "step": 0.1},
            {"id": "price", "label": "Purchase price", "type": "number", "default": 950, "unit": "currency", "min": 1, "max": 1000000, "step": 10},
            {"id": "years", "label": "Years to maturity", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "frequency", "label": "Coupons per year", "type": "select", "default": 1, "options": [{"value": 1, "label": "Annual"}, {"value": 2, "label": "Half-yearly"}, {"value": 4, "label": "Quarterly"}]},
        ],
        "related": ["fd-calculator", "lumpsum-calculator"],
        "content": {"how_it_works": ["YTM is the discount rate that makes the present value of all future coupons and the face value equal the price."]},
    },
    {
        "slug": "xirr-calculator", "engine": "xirr", "category": "wealth",
        "title": "XIRR Calculator (SIP & Irregular Investments)",
        "h1": "XIRR Calculator",
        "description": "True annualised return (XIRR) for SIPs and irregular cash flows.",
        "keywords": "xirr calculator, annualised return, sip xirr, irr",
        "inputs": [
            {"id": "monthly", "label": "Monthly investment", "type": "number", "default": 10000, "unit": "currency", "min": 500, "max": 1000000, "step": 500, "slider": True},
            {"id": "years", "label": "Years invested", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "final", "label": "Final value", "type": "number", "default": 900000, "unit": "currency", "min": 0, "max": 100000000, "step": 10000, "slider": True},
        ],
        "related": ["sip-calculator", "lumpsum-calculator"],
        "content": {"how_it_works": ["XIRR finds the single annual rate that equates dated cash flows to zero, using Newton/bisection on NPV."]},
    },
    {
        "slug": "retirement-bucket-calculator", "engine": "retirement-bucket", "category": "wealth",
        "title": "Retirement Bucket Calculator",
        "h1": "Retirement Corpus Calculator",
        "description": "Estimate the corpus you need at retirement to fund your expenses for life.",
        "keywords": "retirement calculator, retirement corpus, inflation adjusted, safe withdrawal",
        "inputs": [
            {"id": "monthly_expense", "label": "Current monthly expenses", "type": "number", "default": 50000, "unit": "currency", "min": 5000, "max": 1000000, "step": 5000, "slider": True},
            {"id": "age", "label": "Current age", "type": "number", "default": 30, "unit": "years", "min": 18, "max": 70, "step": 1},
            {"id": "retire_age", "label": "Retirement age", "type": "number", "default": 60, "unit": "years", "min": 40, "max": 80, "step": 1, "slider": True},
            {"id": "life", "label": "Life expectancy", "type": "number", "default": 85, "unit": "years", "min": 60, "max": 110, "step": 1},
            {"id": "inflation", "label": "Inflation", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "return", "label": "Post-retirement return", "type": "number", "default": 8, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
        ],
        "related": ["fire-number-calculator", "swp-calculator", "nps-calculator"],
        "content": {"how_it_works": ["Expenses are inflated to retirement, then discounted over the retirement years at the real (post-return minus inflation) rate."]},
    },
]


# --------------------------------------------------------------------------- #
# Additional wealth & FIRE calculators
# --------------------------------------------------------------------------- #
import random  # noqa: E402


def retirement_monte_carlo(inputs, schema):
    cur = schema.get("currency", "INR")
    corpus = f.numval(inputs.get("corpus"), 5000000)
    monthly = f.numval(inputs.get("monthly"), 40000)
    years = int(f.numval(inputs.get("years"), 30))
    mean = f.numval(inputs.get("return"), 9)
    vol = f.numval(inputs.get("volatility"), 12)
    inflation = f.numval(inputs.get("inflation"), 6)

    rng = random.Random(42)
    trials = 1000
    successes = 0
    finals = []
    for _ in range(trials):
        bal = corpus
        w = monthly
        ok = True
        for m in range(years * 12):
            if m and m % 12 == 0:
                w *= (1 + inflation / 100.0)
            rr = rng.gauss(mean / 100.0 / 12.0, vol / 100.0 / (12 ** 0.5))
            bal = (bal - w) * (1 + rr)
            if bal <= 0:
                ok = False
                bal = 0
                break
        if ok:
            successes += 1
        finals.append(bal)
    finals.sort()
    success_pct = successes / trials * 100
    p10 = finals[int(0.1 * len(finals))]
    p50 = finals[int(0.5 * len(finals))]
    p90 = finals[int(0.9 * len(finals))]
    return {
        "summary": f.summary("Probability your money lasts", f.pct(success_pct, 1),
                             "over {} years of withdrawals".format(years), cur, "text"),
        "cards": [
            f.card("Starting corpus", corpus, "", cur),
            f.card("Monthly withdrawal", monthly, "rising with inflation", cur),
            f.card("Median ending balance", p50, "", cur),
        ],
        "stats": [
            f.stat("10th percentile outcome", f.money(p10, 0, cur)),
            f.stat("90th percentile outcome", f.money(p90, 0, cur)),
            f.stat("Simulations", f.int_(trials), "Monte Carlo trials"),
        ],
        "chart": f.chart("bar", ["10th pct", "Median", "90th pct"],
                         [{"label": "Ending corpus", "data": [round(p10), round(p50), round(p90)]}], True),
    }


def emergency_planner(inputs, schema):
    cur = schema.get("currency", "INR")
    essentials = f.numval(inputs.get("essentials"), 30000)
    emis = f.numval(inputs.get("emis"), 15000)
    discretionary = f.numval(inputs.get("discretionary"), 10000)
    months = f.numval(inputs.get("months"), 6)
    base = essentials + emis
    target = (base + discretionary * 0.5) * months
    rows = [
        ["Essentials", f.money(essentials, 0, cur), f.money(essentials * months, 0, cur)],
        ["EMIs", f.money(emis, 0, cur), f.money(emis * months, 0, cur)],
        ["Discretionary (50%)", f.money(discretionary * 0.5, 0, cur), f.money(discretionary * 0.5 * months, 0, cur)],
        ["Target", "", f.money(target, 0, cur)],
    ]
    return {
        "summary": f.summary("Recommended emergency fund", target, "{} months of committed expenses".format(f.int_(months)), cur),
        "cards": [f.card("Essential spend", essentials, "", cur), f.card("EMIs", emis, "", cur), f.card("Months", months, "", cur, "int")],
        "tables": {"breakup": f.table(["Category", "Monthly", "Total"], rows, "Break-up")},
    }


def gold_investment(inputs, schema):
    cur = schema.get("currency", "INR")
    amount = f.numval(inputs.get("amount"), 500000)
    years = f.numval(inputs.get("years"), 10)
    rate = f.numval(inputs.get("return"), 9)
    making = f.numval(inputs.get("making"), 12)
    gst = f.numval(inputs.get("gst"), 3)

    def grow(a, r):
        return fv_lumpsum(a, r, years)

    physical_invested = amount * (1 + (making + gst) / 100.0)
    physical_fv = grow(amount * (1 + (making + gst) / 100.0), rate)
    etf_fv = grow(amount, rate) * (1 - 0.001) ** years
    sgb_fv = grow(amount, rate) + amount * 0.025 * years
    rows = [
        ["Physical gold", f.money(physical_invested, 0, cur), f.money(physical_fv, 0, cur), f.money(physical_fv - physical_invested, 0, cur)],
        ["Gold ETF", f.money(amount, 0, cur), f.money(etf_fv, 0, cur), f.money(etf_fv - amount, 0, cur)],
        ["Sovereign Gold Bond", f.money(amount, 0, cur), f.money(sgb_fv, 0, cur), f.money(sgb_fv - amount, 0, cur)],
    ]
    return {
        "summary": f.summary("Best option after costs", "SGB / ETF", "physical gold loses {}% to making + GST".format(f.int_(making + gst)), cur, "text"),
        "tables": {"compare": f.table(["Option", "Invested", "Value", "Gain"], rows, "Comparison")},
    }


def sip_crash(inputs, schema):
    cur = schema.get("currency", "INR")
    sip_amt = f.numval(inputs.get("sip"), 10000)
    years = int(f.numval(inputs.get("years"), 10))
    crash = inputs.get("crash", "2008")
    drop = {"2008": -55, "2020": -38, "dotcom": -50}.get(crash, -40)

    months = years * 12
    crash_start = months // 3
    crash_len = 12

    def sim(action):
        bal = 0.0
        amt = sip_amt
        invested = 0.0
        for m in range(months):
            r = 0.12 / 12.0
            if crash_start <= m < crash_start + crash_len:
                r = (drop / 100.0) / crash_len
            if action == "pause" and crash_start <= m < crash_start + crash_len:
                amt_this = 0.0
            elif action == "stop" and m >= crash_start:
                amt_this = 0.0
            elif action == "panic" and m == crash_start:
                bal *= 0.7
                amt_this = 0.0
            elif action == "dip" and crash_start <= m < crash_start + crash_len:
                amt_this = amt * 1.5
            else:
                amt_this = amt
            bal = (bal + amt_this) * (1 + r)
            invested += amt_this
        return bal, invested

    actions = [("continue", "Continue SIP"), ("pause", "Pause SIP"), ("stop", "Stop SIP"), ("panic", "Panic sell"), ("dip", "Buy the dip")]
    rows = []
    chart_data = []
    labels = []
    for key, label in actions:
        b, inv = sim(key)
        rows.append([label, f.money(inv, 0, cur), f.money(b, 0, cur)])
        chart_data.append(round(b))
        labels.append(label)
    best = max(rows, key=lambda r: f.numval(r[2].replace("₹", "").replace(",", "")))
    return {
        "summary": f.summary("Best strategy through a {} crash".format(crash), best[0], "final value {}".format(best[2]), cur, "text"),
        "chart": f.chart("bar", labels, [{"label": "Final value", "data": chart_data}], True),
        "tables": {"compare": f.table(["Strategy", "Invested", "Final value"], rows, "Crash outcomes")},
    }


def inflation_time_machine(inputs, schema):
    cur = schema.get("currency", "INR")
    amount = f.numval(inputs.get("amount"), 100)
    then = int(f.numval(inputs.get("then"), 2000))
    now = int(f.numval(inputs.get("now"), 2026))
    cpi = {1970: 5, 1980: 12, 1990: 30, 2000: 55, 2010: 95, 2020: 140, 2026: 165}

    def interp(year):
        keys = sorted(cpi)
        if year <= keys[0]:
            return cpi[keys[0]]
        for i in range(1, len(keys)):
            if year <= keys[i]:
                a, b = keys[i - 1], keys[i]
                t = (year - a) / (b - a)
                return cpi[a] + t * (cpi[b] - cpi[a])
        return cpi[keys[-1]]

    factor = interp(now) / interp(then)
    equivalent = amount * factor
    rows = [[str(y), f.money(amount * interp(y) / interp(then), 2, cur)] for y in range(then, now + 1, 5)]
    return {
        "summary": f.summary("{} in {} equals".format(f.money(amount, 0, cur), then), equivalent,
                             "in {} at average inflation".format(now), cur),
        "cards": [f.card("Total inflation", f.pct((factor - 1) * 100, 1), "{} to {}".format(then, now), cur, "text")],
        "tables": {"values": f.table(["Year", "Equivalent value"], rows, "Over time")},
    }


def financial_health_score(inputs, schema):
    cur = schema.get("currency", "INR")
    income = f.numval(inputs.get("income"), 100000)
    savings = f.numval(inputs.get("savings"), 20000)
    emi_total = f.numval(inputs.get("emi"), 30000)
    emergency = f.numval(inputs.get("emergency"), 300000)
    insurance = f.numval(inputs.get("insurance"), 5000000)

    savings_rate = savings / income * 100 if income else 0
    debt_ratio = emi_total / income * 100 if income else 100
    em_months = emergency / (income * 0.7) if income else 0
    cover_years = insurance / (income * 12) if income else 0

    score = 0
    score += f.clamp(savings_rate / 30 * 30, 0, 30)
    score += f.clamp((40 - debt_ratio) / 40 * 25, 0, 25)
    score += f.clamp(em_months / 6 * 25, 0, 25)
    score += f.clamp(cover_years / 10 * 20, 0, 20)
    grade = "Excellent" if score >= 80 else "Good" if score >= 60 else "Fair" if score >= 40 else "Needs work"
    return {
        "summary": f.summary("Financial health score", "{:.0f}/100".format(score), grade, cur, "text"),
        "cards": [
            f.card("Savings rate", f.pct(savings_rate, 1), "", cur, "text"),
            f.card("Debt-to-income", f.pct(debt_ratio, 1), "", cur, "text"),
            f.card("Emergency cover", "{:.1f} months".format(em_months), "", cur, "text"),
            f.card("Life cover", "{:.1f} years".format(cover_years), "", cur, "text"),
        ],
        "milestones": [
            f.milestone("Save ≥ 30% of income", f.pct(savings_rate, 0), min(savings_rate / 30 * 100, 100), savings_rate >= 30),
            f.milestone("EMIs ≤ 40% of income", f.pct(debt_ratio, 0), min((40 - debt_ratio) / 40 * 100 + 50, 100), debt_ratio <= 40),
            f.milestone("6-month emergency fund", "{:.1f} months".format(em_months), min(em_months / 6 * 100, 100), em_months >= 6),
        ],
    }


def wedding_budget(inputs, schema):
    cur = schema.get("currency", "INR")
    budget = f.numval(inputs.get("budget"), 1500000)
    guests = f.numval(inputs.get("guests"), 300)
    alloc = [("Venue", 25), ("Catering", 25), ("Decor", 12), ("Attire", 8), ("Photography", 8),
             ("Jewellery", 10), ("Entertainment", 5), ("Misc", 7)]
    rows = [[name, "{}%".format(p), f.money(budget * p / 100.0, 0, cur)] for name, p in alloc]
    return {
        "summary": f.summary("Wedding budget", budget, "≈ {} per guest".format(f.money(budget / guests if guests else 0, 0, cur)), cur),
        "cards": [f.card("Guests", guests, "", cur, "int"), f.card("Per guest", budget / guests if guests else 0, "", cur)],
        "tables": {"alloc": f.table(["Category", "Share", "Amount"], rows, "Suggested allocation")},
        "chart": f.chart("pie", [n for n, _ in alloc], [{"label": "Budget", "data": [round(budget * p / 100.0) for _, p in alloc]}], True),
    }


def gold_compare(inputs, schema):
    return gold_investment(inputs, schema)


def rupee_decades(inputs, schema):
    cur = schema.get("currency", "INR")
    amount = f.numval(inputs.get("amount"), 100)
    return inflation_time_machine({"amount": amount, "then": 1970, "now": 2026}, schema)


def how_rich(inputs, schema):
    cur = schema.get("currency", "INR")
    monthly = f.numval(inputs.get("spend"), 50000)
    # illustrative HCES-style distribution
    brackets = [10000, 20000, 30000, 50000, 100000, 200000, 500000]
    pct = 0
    for b in brackets:
        if monthly >= b:
            pct += 100 / len(brackets)
    pct = min(99, max(5, pct))
    return {
        "summary": f.summary("Your spending percentile", "Top {:.0f}%".format(100 - pct), "of Indian households (illustrative)", cur, "text"),
        "cards": [f.card("Monthly spend", monthly, "", cur)],
        "note": "Based on an illustrative distribution of household consumption expenditure (HCES-style).",
    }


def term_insurance(inputs, schema):
    cur = schema.get("currency", "INR")
    annual_income = f.numval(inputs.get("income"), 1200000)
    age = f.numval(inputs.get("age"), 30)
    retire = f.numval(inputs.get("retire"), 60)
    loans = f.numval(inputs.get("loans"), 3000000)
    assets = f.numval(inputs.get("assets"), 2000000)
    children = f.numval(inputs.get("children"), 1)
    years = max(retire - age, 0)
    hlv = annual_income * years
    need = hlv + loans + children * 1000000 - assets
    need = max(need, 0)
    return {
        "summary": f.summary("Life cover you need", need, "Human Life Value method", cur),
        "cards": [
            f.card("Income replacement", annual_income * years, "{} years of income".format(f.int_(years)), cur),
            f.card("Outstanding loans", loans, "", cur),
            f.card("Existing assets", assets, "reduces the cover", cur),
        ],
        "stats": [f.stat("Recommended cover", f.money(need, 0, cur))],
    }


def health_insurance(inputs, schema):
    cur = schema.get("currency", "INR")
    family = int(f.numval(inputs.get("family"), 4))
    base = f.numval(inputs.get("base"), 500000)
    parents = f.numval(inputs.get("parents"), 1)
    city = inputs.get("city", "metro")
    city_factor = 1.5 if city == "metro" else 1.0
    cover = base * (1 + 0.25 * (family - 1))
    if parents:
        cover += 1000000
    cover *= city_factor
    return {
        "summary": f.summary("Recommended health cover", cover, "for {} members".format(family), cur),
        "cards": [f.card("Family members", family, "", cur, "int"), f.card("City loading", "{}x".format(city_factor), city, cur, "text")],
        "stats": [f.stat("Super top-up suggested", f.money(max(cover - base, 0), 0, cur), "beyond base policy")],
    }


def lic_endowment(inputs, schema):
    cur = schema.get("currency", "INR")
    premium = f.numval(inputs.get("premium"), 50000)
    years = f.numval(inputs.get("years"), 20)
    maturity = f.numval(inputs.get("maturity"), 1500000)
    from ..engine.finance import xirr as _xirr
    start = 2020
    flows = [(start + i, -premium) for i in range(int(years))]
    flows.append((start + int(years), maturity))
    irr = _xirr([(d, a) for d, a in flows])
    invested = premium * years
    return {
        "summary": f.summary("Policy real return (IRR)", f.pct((irr or 0) * 100, 2), "vs term + invest", cur, "text"),
        "cards": [
            f.card("Total premium paid", invested, "", cur),
            f.card("Maturity value", maturity, "", cur),
            f.card("Term + invest alternative", fv_annuity(premium, 0.12, int(years), True), "at 12% equity", cur),
        ],
        "stats": [f.stat("Net gain", f.money(maturity - invested, 0, cur))],
    }


def ulip_vs_mf(inputs, schema):
    cur = schema.get("currency", "INR")
    premium = f.numval(inputs.get("premium"), 100000)
    years = int(f.numval(inputs.get("years"), 15))
    ulip_return = f.numval(inputs.get("ulip_return"), 10)
    mf_return = f.numval(inputs.get("mf_return"), 12)
    charges = f.numval(inputs.get("charges"), 1.5)
    ulip_fv = fv_annuity(premium, (ulip_return - charges) / 100.0, years, True)
    mf_fv = fv_annuity(premium, mf_return / 100.0, years, True)
    rows = [["ULIP", f.money(ulip_fv, 0, cur)], ["Term + Mutual funds", f.money(mf_fv, 0, cur)]]
    return {
        "summary": f.summary("Better route over {} years".format(years), "Mutual funds" if mf_fv > ulip_fv else "ULIP",
                             "difference {}".format(f.money(abs(mf_fv - ulip_fv), 0, cur)), cur, "text"),
        "chart": f.chart("bar", ["ULIP", "Mutual funds"], [{"label": "Maturity value", "data": [round(ulip_fv), round(mf_fv)]}], True),
        "tables": {"compare": f.table(["Option", "Value"], rows, "Comparison")},
    }


ENGINES.update({
    "retirement-monte-carlo": retirement_monte_carlo,
    "emergency-planner": emergency_planner,
    "gold-investment": gold_investment,
    "sip-crash": sip_crash,
    "inflation-time-machine": inflation_time_machine,
    "financial-health-score": financial_health_score,
    "wedding-budget": wedding_budget,
    "gold-compare": gold_compare,
    "rupee-decades": rupee_decades,
    "how-rich": how_rich,
    "term-insurance": term_insurance,
    "health-insurance": health_insurance,
    "lic-endowment": lic_endowment,
    "ulip-vs-mf": ulip_vs_mf,
})

SCHEMAS.extend([
    {"slug": "retirement-monte-carlo-simulator", "engine": "retirement-monte-carlo", "category": "wealth",
     "title": "Retirement Monte Carlo Simulator", "h1": "Retirement Monte Carlo Simulator",
     "description": "Run 1,000 simulations of market returns to see if your corpus will last through retirement.",
     "keywords": "monte carlo retirement, corpus longevity, sequence risk", "related": ["swp-calculator", "fire-number-calculator"],
     "inputs": [
         {"id": "corpus", "label": "Starting corpus", "type": "number", "default": 5000000, "unit": "currency", "min": 100000, "max": 200000000, "step": 100000, "slider": True},
         {"id": "monthly", "label": "Monthly withdrawal", "type": "number", "default": 40000, "unit": "currency", "min": 5000, "max": 1000000, "step": 5000, "slider": True},
         {"id": "years", "label": "Retirement years", "type": "number", "default": 30, "unit": "years", "min": 5, "max": 50, "step": 1},
         {"id": "return", "label": "Expected return", "type": "number", "default": 9, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
         {"id": "volatility", "label": "Volatility", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 30, "step": 1},
         {"id": "inflation", "label": "Inflation", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 12, "step": 0.5},
     ],
     "content": {"how_it_works": ["Each trial draws random annual returns around the expected return; the success rate is the share where the corpus never hits zero."],
                 "faq": [{"q": "Why simulate instead of one average?", "a": "Sequence-of-returns risk means a bad early market can deplete a corpus even when the average return looks fine."}]}},
    {"slug": "emergency-fund-planner", "engine": "emergency-planner", "category": "wealth",
     "title": "Advanced Emergency Fund Planner", "h1": "Advanced Emergency Fund Planner",
     "description": "Build an emergency fund from essential spend, EMIs and a reduced discretionary allowance.",
     "keywords": "emergency fund planner, contingency buffer", "related": ["emergency-fund-calculator"],
     "inputs": [
         {"id": "essentials", "label": "Monthly essentials", "type": "number", "default": 30000, "unit": "currency", "min": 5000, "max": 500000, "step": 5000, "slider": True},
         {"id": "emis", "label": "Monthly EMIs", "type": "number", "default": 15000, "unit": "currency", "min": 0, "max": 500000, "step": 1000},
         {"id": "discretionary", "label": "Discretionary spend", "type": "number", "default": 10000, "unit": "currency", "min": 0, "max": 500000, "step": 1000},
         {"id": "months", "label": "Months of cover", "type": "number", "default": 6, "unit": "months", "min": 1, "max": 24, "step": 1, "slider": True},
     ],
     "content": {}},
    {"slug": "gold-investment-calculator", "engine": "gold-investment", "category": "wealth",
     "title": "Gold Investment Calculator: Physical vs ETF vs SGB", "h1": "Gold Investment Calculator",
     "description": "Compare physical gold, gold ETF and Sovereign Gold Bond after making charges, GST, expenses and tax.",
     "keywords": "gold investment calculator, sgb, gold etf, making charges", "related": ["lumpsum-calculator"],
     "inputs": [
         {"id": "amount", "label": "Investment amount", "type": "number", "default": 500000, "unit": "currency", "min": 10000, "max": 20000000, "step": 10000, "slider": True},
         {"id": "years", "label": "Holding period", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 30, "step": 1, "slider": True},
         {"id": "return", "label": "Gold price growth", "type": "number", "default": 9, "unit": "percent", "min": 0, "max": 20, "step": 0.5},
         {"id": "making", "label": "Making charges", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 30, "step": 1},
         {"id": "gst", "label": "GST", "type": "number", "default": 3, "unit": "percent", "min": 0, "max": 10, "step": 0.5},
     ],
     "content": {}},
    {"slug": "sip-market-crash-simulator", "engine": "sip-crash", "category": "wealth",
     "title": "SIP Market Crash Simulator: Stay Invested or Stop?", "h1": "SIP Market Crash Simulator",
     "description": "Replay a 2008, 2020 or dot-com style crash through your SIP and compare five choices.",
     "keywords": "sip crash simulator, stay invested, market crash, buy the dip", "related": ["sip-calculator", "lumpsum-calculator"],
     "inputs": [
         {"id": "sip", "label": "Monthly SIP", "type": "number", "default": 10000, "unit": "currency", "min": 500, "max": 500000, "step": 500, "slider": True},
         {"id": "years", "label": "Investment period", "type": "number", "default": 10, "unit": "years", "min": 3, "max": 30, "step": 1, "slider": True},
         {"id": "crash", "label": "Crash scenario", "type": "radio", "default": "2008", "options": [{"value": "2008", "label": "2008 (GFC)"}, {"value": "2020", "label": "2020 (COVID)"}, {"value": "dotcom", "label": "Dot-com"}]},
     ],
     "content": {"how_it_works": ["A crash is injected a third of the way through, then each strategy is simulated to maturity."]}},
    {"slug": "inflation-time-machine", "engine": "inflation-time-machine", "category": "wealth",
     "title": "Inflation Time Machine: What ₹100 Was Worth Then and Now", "h1": "Inflation Time Machine",
     "description": "See how the value of money changed between any two years using Indian CPI.",
     "keywords": "inflation time machine, value of money, cpi india", "related": ["inflation-calculator"],
     "inputs": [
         {"id": "amount", "label": "Amount", "type": "number", "default": 100, "unit": "currency", "min": 1, "max": 1000000, "step": 10},
         {"id": "then", "label": "From year", "type": "number", "default": 2000, "unit": "", "min": 1970, "max": 2026, "step": 1},
         {"id": "now", "label": "To year", "type": "number", "default": 2026, "unit": "", "min": 1970, "max": 2050, "step": 1},
     ],
     "content": {}},
    {"slug": "financial-health-score", "engine": "financial-health-score", "category": "wealth",
     "title": "Financial Health Score", "h1": "Financial Health Score",
     "description": "Score your savings, debt, emergency fund and insurance on a 0–100 scale.",
     "keywords": "financial health score, money checkup", "related": ["fire-number-calculator", "emergency-fund-calculator"],
     "inputs": [
         {"id": "income", "label": "Monthly income", "type": "number", "default": 100000, "unit": "currency", "min": 10000, "max": 5000000, "step": 5000, "slider": True},
         {"id": "savings", "label": "Monthly savings", "type": "number", "default": 20000, "unit": "currency", "min": 0, "max": 5000000, "step": 5000, "slider": True},
         {"id": "emi", "label": "Total monthly EMIs", "type": "number", "default": 30000, "unit": "currency", "min": 0, "max": 5000000, "step": 5000},
         {"id": "emergency", "label": "Emergency fund", "type": "number", "default": 300000, "unit": "currency", "min": 0, "max": 50000000, "step": 50000},
         {"id": "insurance", "label": "Life cover", "type": "number", "default": 5000000, "unit": "currency", "min": 0, "max": 100000000, "step": 500000},
     ],
     "content": {}},
    {"slug": "wedding-budget-planner", "engine": "wedding-budget", "category": "wealth",
     "title": "Wedding Budget Planner: Indian Wedding Cost Calculator", "h1": "Wedding Budget Planner",
     "description": "Split a wedding budget across venue, catering, decor, attire and more.",
     "keywords": "wedding budget planner, shaadi cost, indian wedding", "related": ["goal-planner-calculator"],
     "inputs": [
         {"id": "budget", "label": "Total budget", "type": "number", "default": 1500000, "unit": "currency", "min": 100000, "max": 50000000, "step": 100000, "slider": True},
         {"id": "guests", "label": "Number of guests", "type": "number", "default": 300, "unit": "guests", "min": 20, "max": 5000, "step": 10, "slider": True},
     ],
     "content": {}},
    {"slug": "gold-jewellery-vs-etf-sgb", "engine": "gold-compare", "category": "wealth",
     "title": "Gold Jewellery vs Gold ETF vs SGB vs Digital Gold", "h1": "Gold Jewellery vs ETF vs SGB",
     "description": "Compare gold routes after making charges, GST, expenses and tax.",
     "keywords": "gold jewellery vs etf, sgb vs digital gold", "related": ["gold-investment-calculator"],
     "inputs": [
         {"id": "amount", "label": "Investment amount", "type": "number", "default": 500000, "unit": "currency", "min": 10000, "max": 20000000, "step": 10000, "slider": True},
         {"id": "years", "label": "Holding period", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 30, "step": 1},
         {"id": "return", "label": "Gold price growth", "type": "number", "default": 9, "unit": "percent", "min": 0, "max": 20, "step": 0.5},
         {"id": "making", "label": "Making charges", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 30, "step": 1},
         {"id": "gst", "label": "GST", "type": "number", "default": 3, "unit": "percent", "min": 0, "max": 10, "step": 0.5},
     ],
     "content": {}},
    {"slug": "rupee-through-the-decades", "engine": "rupee-decades", "category": "wealth",
     "title": "₹100 Through the Decades: Rupee vs Prices Since 1970", "h1": "₹100 Through the Decades",
     "description": "See what ₹100 from 1970 is worth today, and how prices changed decade by decade.",
     "keywords": "rupee value decades, purchasing power, inflation history", "related": ["inflation-time-machine"],
     "inputs": [{"id": "amount", "label": "Amount", "type": "number", "default": 100, "unit": "currency", "min": 1, "max": 1000000, "step": 10}],
     "content": {}},
    {"slug": "how-rich-am-i-india", "engine": "how-rich", "category": "wealth",
     "title": "How Rich Am I in India? Your Spending Percentile", "h1": "How Rich Am I in India?",
     "description": "See where your monthly spending sits among Indian households (illustrative).",
     "keywords": "how rich am i, spending percentile, india income", "related": ["financial-health-score"],
     "inputs": [{"id": "spend", "label": "Monthly household spend", "type": "number", "default": 50000, "unit": "currency", "min": 5000, "max": 5000000, "step": 5000, "slider": True}],
     "content": {}},
    {"slug": "term-insurance-cover-calculator", "engine": "term-insurance", "category": "wealth",
     "title": "Term Insurance Calculator: How Much Life Cover Do I Need?", "h1": "Term Insurance Cover Calculator",
     "description": "Estimate your life cover using the Human Life Value method.",
     "keywords": "term insurance calculator, human life value, life cover", "related": ["health-insurance-cover-calculator"],
     "inputs": [
         {"id": "income", "label": "Annual income", "type": "number", "default": 1200000, "unit": "currency", "min": 100000, "max": 100000000, "step": 50000, "slider": True},
         {"id": "age", "label": "Current age", "type": "number", "default": 30, "unit": "years", "min": 18, "max": 65, "step": 1},
         {"id": "retire", "label": "Retirement age", "type": "number", "default": 60, "unit": "years", "min": 40, "max": 75, "step": 1},
         {"id": "loans", "label": "Outstanding loans", "type": "number", "default": 3000000, "unit": "currency", "min": 0, "max": 100000000, "step": 100000},
         {"id": "assets", "label": "Existing assets", "type": "number", "default": 2000000, "unit": "currency", "min": 0, "max": 100000000, "step": 100000},
         {"id": "children", "label": "Children", "type": "number", "default": 1, "unit": "", "min": 0, "max": 5, "step": 1},
     ],
     "content": {}},
    {"slug": "health-insurance-cover-calculator", "engine": "health-insurance", "category": "wealth",
     "title": "Health Insurance Calculator: How Much Cover for My Family?", "h1": "Health Insurance Cover Calculator",
     "description": "Estimate the health cover your family needs, including parents and city loading.",
     "keywords": "health insurance calculator, family floater, super top-up", "related": ["term-insurance-cover-calculator"],
     "inputs": [
         {"id": "family", "label": "Family members", "type": "number", "default": 4, "unit": "", "min": 1, "max": 10, "step": 1, "slider": True},
         {"id": "base", "label": "Base cover", "type": "number", "default": 500000, "unit": "currency", "min": 100000, "max": 10000000, "step": 100000, "slider": True},
         {"id": "parents", "label": "Include parents?", "type": "checkbox", "default": True},
         {"id": "city", "label": "City type", "type": "radio", "default": "metro", "options": [{"value": "metro", "label": "Metro"}, {"value": "nonmetro", "label": "Non-metro"}]},
     ],
     "content": {}},
    {"slug": "lic-endowment-policy-return-calculator", "engine": "lic-endowment", "category": "wealth",
     "title": "LIC / Endowment Policy Return Calculator: Real Return (IRR) vs Term + Invest", "h1": "Endowment Policy Return Calculator",
     "description": "Find the real IRR of an endowment policy and compare with term + equity investing.",
     "keywords": "lic return calculator, endowment irr, term plus invest", "related": ["ulip-vs-mutual-fund-calculator"],
     "inputs": [
         {"id": "premium", "label": "Annual premium", "type": "number", "default": 50000, "unit": "currency", "min": 5000, "max": 2000000, "step": 5000, "slider": True},
         {"id": "years", "label": "Policy term", "type": "number", "default": 20, "unit": "years", "min": 5, "max": 40, "step": 1, "slider": True},
         {"id": "maturity", "label": "Maturity value", "type": "number", "default": 1500000, "unit": "currency", "min": 10000, "max": 100000000, "step": 50000, "slider": True},
     ],
     "content": {}},
    {"slug": "ulip-vs-mutual-fund-calculator", "engine": "ulip-vs-mf", "category": "wealth",
     "title": "ULIP vs Mutual Fund Calculator: ULIP or Term Plan + SIP?", "h1": "ULIP vs Mutual Fund Calculator",
     "description": "Compare ULIP maturity against term + mutual fund over the same premium.",
     "keywords": "ulip vs mutual fund, ulip calculator, term plus sip", "related": ["lic-endowment-policy-return-calculator", "sip-calculator"],
     "inputs": [
         {"id": "premium", "label": "Annual premium", "type": "number", "default": 100000, "unit": "currency", "min": 10000, "max": 5000000, "step": 10000, "slider": True},
         {"id": "years", "label": "Term", "type": "number", "default": 15, "unit": "years", "min": 5, "max": 40, "step": 1, "slider": True},
         {"id": "ulip_return", "label": "ULIP gross return", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 20, "step": 0.5},
         {"id": "charges", "label": "ULIP charges", "type": "number", "default": 1.5, "unit": "percent", "min": 0, "max": 5, "step": 0.25},
         {"id": "mf_return", "label": "Mutual fund return", "type": "number", "default": 12, "unit": "percent", "min": 0, "max": 20, "step": 0.5},
     ],
     "content": {}},
])
