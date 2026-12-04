"""Government scheme calculators.

Covers small-savings schemes (PPF, SSY, NSC, KVP, SCSS, POMIS, post-office TD/RD),
pension schemes (NPS, UPS, APY, EPF/VPF, gratuity), housing/insurance schemes
(PMAY, PMJJBY, PMSBY) plus pay-commission and DA-arrears projections.

Rates below are the current-ish small-savings / scheme rates and are repeated in
each calculator's copy so the assumptions stay visible to the reader.
"""
from ..engine import format as f
from ..engine.finance import fv_lumpsum, fv_annuity

CUR = "INR"

# Post-office time-deposit rates by tenure (years).
TD_RATES = {1: 6.9, 2: 7.0, 3: 7.1, 5: 7.5}
RD_RATE = 6.7

# Atal Pension Yojana: monthly contribution per Rs 1,000 of monthly pension, by entry age.
APY_TABLE = {
    18: 42, 19: 46, 20: 50, 21: 54, 22: 59, 23: 64, 24: 70, 25: 76,
    26: 82, 27: 89, 28: 97, 29: 105, 30: 116, 31: 126, 32: 137, 33: 149,
    34: 162, 35: 181, 36: 198, 37: 216, 38: 236, 39: 258, 40: 291,
}


def _deposit_schedule(annual_deposit, rate, years, deposit_years=None, opening=0.0):
    """Annual compounding with a deposit at the start of each year.

    The balance grows as ``(opening + deposit) * (1 + rate)`` each year, which is
    how small-savings schemes such as PPF and SSY credit interest.
    """
    r = rate / 100.0
    bal = float(opening)
    invested = float(opening)
    rows = []
    for y in range(1, years + 1):
        dep = annual_deposit if (deposit_years is None or y <= deposit_years) else 0.0
        bal += dep
        invested += dep
        interest = bal * r
        bal += interest
        rows.append({"year": y, "deposit": dep, "interest": interest,
                     "invested": invested, "balance": bal})
    return rows


def _growth_chart(rows, labels_key="Year"):
    return f.chart(
        "line",
        ["{} {}".format(labels_key, r["year"]) for r in rows],
        [
            {"label": "Balance", "data": [round(r["balance"]) for r in rows], "fill": True},
            {"label": "Invested", "data": [round(r["invested"]) for r in rows], "dashed": True},
        ],
        True,
    )


# --------------------------------------------------------------------------- #
# Small savings                                                        #
# --------------------------------------------------------------------------- #
def ppf(inputs, schema):
    dep = f.numval(inputs.get("yearly_deposit"), 150000)
    years = int(f.numval(inputs.get("years"), 15))
    rate = f.numval(inputs.get("rate"), 7.1)
    rows = _deposit_schedule(dep, rate, years)
    maturity = rows[-1]["balance"]
    invested = rows[-1]["invested"]
    interest = maturity - invested
    tbl = [[str(r["year"]), f.money(r["deposit"], 0, CUR), f.money(r["interest"], 0, CUR),
            f.money(r["invested"], 0, CUR), f.money(r["balance"], 0, CUR)] for r in rows]
    return {
        "summary": f.summary("Maturity value in {} years".format(years), maturity,
                             "{} invested · {} interest".format(f.short(invested, CUR), f.short(interest, CUR)), CUR),
        "cards": [
            f.card("Yearly deposit", dep, "deposits for {} years".format(years), CUR),
            f.card("Total invested", invested, "", CUR),
            f.card("Interest earned", interest, "at {}% p.a.".format(rate), CUR),
            f.card("Maturity value", maturity, "tax-free (EEE)", CUR),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 1), "compounded annually"),
            f.stat("Tenure", "{} years".format(years), "extendable in 5-year blocks"),
        ],
        "chart": _growth_chart(rows),
        "tables": {"year": f.table(["Year", "Deposit", "Interest", "Total invested", "Balance"], tbl,
                                   "Year-wise PPF statement")},
        "exportTables": ["year"],
    }


def ssy(inputs, schema):
    dep = f.numval(inputs.get("yearly_deposit"), 150000)
    rate = f.numval(inputs.get("rate"), 8.2)
    years = int(f.numval(inputs.get("years"), 21))
    deposit_years = int(f.numval(inputs.get("deposit_years"), 15))
    rows = _deposit_schedule(dep, rate, years, deposit_years)
    maturity = rows[-1]["balance"]
    invested = rows[-1]["invested"]
    interest = maturity - invested
    tbl = [[str(r["year"]), f.money(r["deposit"], 0, CUR), f.money(r["interest"], 0, CUR),
            f.money(r["invested"], 0, CUR), f.money(r["balance"], 0, CUR)] for r in rows]
    return {
        "summary": f.summary("Maturity value in {} years".format(years), maturity,
                             "{} invested over {} years".format(f.short(invested, CUR), deposit_years), CUR),
        "cards": [
            f.card("Yearly deposit", dep, "for first {} years".format(deposit_years), CUR),
            f.card("Total invested", invested, "", CUR),
            f.card("Interest earned", interest, "at {}% p.a.".format(rate), CUR),
            f.card("Maturity value", maturity, "tax-free (EEE)", CUR),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 1), "compounded annually"),
            f.stat("Account matures", "{} years".format(years), "from opening"),
        ],
        "chart": _growth_chart(rows),
        "tables": {"year": f.table(["Year", "Deposit", "Interest", "Total invested", "Balance"], tbl,
                                   "Year-wise Sukanya Samriddhi statement")},
        "exportTables": ["year"],
    }


def nsc(inputs, schema):
    amount = f.numval(inputs.get("amount"), 100000)
    rate = f.numval(inputs.get("rate"), 7.7)
    years = int(f.numval(inputs.get("years"), 5))
    maturity = fv_lumpsum(amount, rate, years)
    rows = []
    for y in range(1, years + 1):
        v = fv_lumpsum(amount, rate, y)
        rows.append([str(y), f.money(v, 0, CUR), f.money(v - amount, 0, CUR)])
    return {
        "summary": f.summary("Maturity value in {} years".format(years), maturity,
                             "{} invested · {} interest".format(f.short(amount, CUR), f.short(maturity - amount, CUR)), CUR),
        "cards": [
            f.card("Investment", amount, "", CUR),
            f.card("Interest earned", maturity - amount, "at {}% p.a.".format(rate), CUR),
            f.card("Maturity value", maturity, "tax-free under 80C", CUR),
        ],
        "stats": [f.stat("Interest rate", f.pct(rate, 1), "compounded annually")],
        "chart": _growth_chart([{"year": y + 1, "balance": fv_lumpsum(amount, rate, y + 1), "invested": amount}
                                for y in range(years)]),
        "tables": {"year": f.table(["Year", "Value", "Interest"], rows, "Year-wise NSC growth")},
        "exportTables": ["year"],
    }


def kvp(inputs, schema):
    amount = f.numval(inputs.get("amount"), 100000)
    rate = f.numval(inputs.get("rate"), 7.5)
    months = f.numval(inputs.get("months"), 115)
    maturity = amount * ((1 + rate / 100.0) ** (months / 12.0))
    rows = []
    for m in range(12, int(months) + 1, 12):
        rows.append([str(m // 12), f.money(amount * ((1 + rate / 100.0) ** (m / 12.0)), 0, CUR)])
    rows.append(["{:.1f}".format(months / 12.0), f.money(maturity, 0, CUR)])
    return {
        "summary": f.summary("Maturity value", maturity,
                             "money roughly doubles in {:.0f} months".format(months), CUR),
        "cards": [
            f.card("Investment", amount, "", CUR),
            f.card("Maturity value", maturity, "at {}% p.a.".format(rate), CUR),
            f.card("Gain", maturity - amount, "tax-free", CUR),
            f.card("Multiple of money", f.ratio(maturity / amount if amount else 0), "", CUR, "text"),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 1), "compounded annually"),
            f.stat("Maturity period", "{:.0f} months".format(months), "9 years 7 months"),
        ],
        "tables": {"year": f.table(["Year", "Value"], rows, "Year-wise KVP value")},
        "exportTables": ["year"],
    }


def scss(inputs, schema):
    amount = f.numval(inputs.get("amount"), 1500000)
    rate = f.numval(inputs.get("rate"), 8.2)
    years = int(f.numval(inputs.get("years"), 5))
    quarterly = amount * rate / 100.0 / 4.0
    annual = quarterly * 4.0
    total = annual * years
    rows = []
    for y in range(1, years + 1):
        rows.append([str(y), f.money(quarterly, 0, CUR), f.money(annual, 0, CUR), f.money(annual * y, 0, CUR)])
    return {
        "summary": f.summary("Interest per quarter", quarterly,
                             "on {} at {}% p.a.".format(f.short(amount, CUR), rate), CUR),
        "cards": [
            f.card("Deposit", amount, "up to ₹30 lakh for a couple", CUR),
            f.card("Interest per month", annual / 12.0, "paid quarterly", CUR),
            f.card("Interest per quarter", quarterly, "", CUR),
            f.card("Total interest in {} years".format(years), total, "", CUR),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 1), "paid quarterly"),
            f.stat("Tenure", "{} years".format(years), "extendable by 3 years"),
        ],
        "tables": {"year": f.table(["Year", "Per quarter", "Per year", "Cumulative interest"], rows,
                                   "Payout schedule")},
        "exportTables": ["year"],
    }


def pomis(inputs, schema):
    amount = f.numval(inputs.get("amount"), 900000)
    rate = f.numval(inputs.get("rate"), 7.4)
    years = int(f.numval(inputs.get("years"), 5))
    monthly = amount * rate / 100.0 / 12.0
    annual = monthly * 12.0
    rows = []
    for y in range(1, years + 1):
        rows.append([str(y), f.money(monthly, 0, CUR), f.money(annual, 0, CUR), f.money(annual * y, 0, CUR)])
    return {
        "summary": f.summary("Monthly income", monthly,
                             "on {} at {}% p.a.".format(f.short(amount, CUR), rate), CUR),
        "cards": [
            f.card("Deposit", amount, "up to ₹9 lakh / ₹15 lakh joint", CUR),
            f.card("Monthly income", monthly, "", CUR),
            f.card("Annual income", annual, "", CUR),
            f.card("Total income in {} years".format(years), annual * years, "", CUR),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 1), "paid monthly"),
            f.stat("Tenure", "{} years".format(years), "5-year scheme"),
        ],
        "tables": {"year": f.table(["Year", "Per month", "Per year", "Cumulative income"], rows,
                                   "Monthly income schedule")},
        "exportTables": ["year"],
    }


def post_office_td_rd(inputs, schema):
    mode = inputs.get("mode", "td")
    amount = f.numval(inputs.get("amount"), 100000)
    years = int(f.numval(inputs.get("years"), 5))
    if mode == "rd":
        rate = f.numval(inputs.get("rate"), RD_RATE)
        bal = 0.0
        invested = 0.0
        rows = []
        for m in range(1, years * 12 + 1):
            bal += amount
            invested += amount
            if m % 3 == 0:  # interest compounded quarterly
                bal *= (1 + rate / 100.0 / 4.0)
            if m % 12 == 0:
                rows.append([str(m // 12), f.money(invested, 0, CUR), f.money(bal - invested, 0, CUR),
                             f.money(bal, 0, CUR)])
        maturity = bal
        return {
            "summary": f.summary("RD maturity value in {} years".format(years), maturity,
                                 "{} deposited monthly at {}% p.a.".format(f.money(amount, 0, CUR), rate), CUR),
            "cards": [
                f.card("Monthly deposit", amount, "", CUR),
                f.card("Total invested", invested, "", CUR),
                f.card("Interest earned", maturity - invested, "at {}% p.a.".format(rate), CUR),
                f.card("Maturity value", maturity, "compounded quarterly", CUR),
            ],
            "stats": [f.stat("Interest rate", f.pct(rate, 1), "compounded quarterly")],
            "tables": {"year": f.table(["Year", "Total invested", "Interest", "Balance"], rows,
                                       "Year-wise RD statement")},
            "exportTables": ["year"],
        }
    rate = f.numval(inputs.get("rate"), TD_RATES.get(years, 7.5))
    maturity = fv_lumpsum(amount, rate, years)
    rows = []
    for y in range(1, years + 1):
        v = fv_lumpsum(amount, rate, y)
        rows.append([str(y), f.money(v, 0, CUR), f.money(v - amount, 0, CUR)])
    return {
        "summary": f.summary("TD maturity value in {} years".format(years), maturity,
                             "{} invested at {}% p.a.".format(f.money(amount, 0, CUR), rate), CUR),
        "cards": [
            f.card("Deposit", amount, "", CUR),
            f.card("Interest earned", maturity - amount, "at {}% p.a.".format(rate), CUR),
            f.card("Maturity value", maturity, "compounded quarterly", CUR),
        ],
        "stats": [
            f.stat("Interest rate", f.pct(rate, 1), "{} year TD".format(years)),
            f.stat("Type", "Time Deposit", "post-office TD"),
        ],
        "tables": {"year": f.table(["Year", "Value", "Interest"], rows, "Year-wise TD growth")},
        "exportTables": ["year"],
    }


# --------------------------------------------------------------------------- #
# Pension schemes                                                       #
# --------------------------------------------------------------------------- #
def nps(inputs, schema):
    age = f.numval(inputs.get("age"), 30)
    ret = f.numval(inputs.get("retirement_age"), 60)
    monthly = f.numval(inputs.get("monthly_contribution"), 5000)
    rate = f.numval(inputs.get("return"), 10)
    existing = f.numval(inputs.get("existing_corpus"), 0)
    annuity_pct = f.numval(inputs.get("annuity_pct"), 40)
    annuity_rate = f.numval(inputs.get("annuity_return"), 6)

    years = max(int(round(ret - age)), 1)
    r = rate / 100.0 / 12.0
    fv_contrib = fv_annuity(monthly, r, years * 12, due=True)
    corpus = fv_lumpsum(existing, rate, years) + fv_contrib
    annuity_corpus = corpus * annuity_pct / 100.0
    lumpsum = corpus - annuity_corpus
    annual_pension = annuity_corpus * annuity_rate / 100.0
    monthly_pension = annual_pension / 12.0

    total_invested = monthly * years * 12 + existing
    rows = []
    for y in range(1, years + 1):
        v = fv_lumpsum(existing, rate, y) + fv_annuity(monthly, r, y * 12, due=True)
        rows.append([str(y), f.money(total_invested if y == years else monthly * y * 12 + existing, 0, CUR),
                     f.money(v, 0, CUR)])
    return {
        "summary": f.summary("Corpus at age {}".format(f.int_(ret)), corpus,
                             "{} annuity · {} lumpsum".format(f.short(annuity_corpus, CUR), f.short(lumpsum, CUR)), CUR),
        "cards": [
            f.card("Projected corpus", corpus, "at {}% p.a.".format(rate), CUR),
            f.card("Lumpsum ({}%)".format(f.int_(100 - annuity_pct)), lumpsum, "withdrawable at 60", CUR),
            f.card("Annuity corpus ({}%)".format(f.int_(annuity_pct)), annuity_corpus, "", CUR),
            f.card("Monthly pension", monthly_pension, "at {}% annuity return".format(annuity_rate), CUR),
        ],
        "stats": [
            f.stat("Years to retirement", f.int_(years), "age {} to {}".format(f.int_(age), f.int_(ret))),
            f.stat("Total contribution", f.money(total_invested, 0, CUR), "employee + employer"),
            f.stat("Annual pension", f.money(annual_pension, 0, CUR), "for life"),
        ],
        "chart": f.chart("line", ["Year {}".format(i) for i in range(1, years + 1)],
                         [{"label": "Corpus",
                           "data": [round(fv_lumpsum(existing, rate, y) + fv_annuity(monthly, r, y * 12, due=True))
                                    for y in range(1, years + 1)], "fill": True}], True),
        "tables": {"year": f.table(["Year", "Cumulative contribution", "Corpus"], rows,
                                   "Year-wise NPS accumulation")},
        "exportTables": ["year"],
    }


def ups_vs_nps(inputs, schema):
    basic = f.numval(inputs.get("basic_pay"), 50000)
    years = f.numval(inputs.get("qualifying_years"), 25)
    age = f.numval(inputs.get("age"), 35)
    ret = f.numval(inputs.get("retirement_age"), 60)
    nps_monthly = f.numval(inputs.get("nps_contribution"), 10000)
    nps_rate = f.numval(inputs.get("nps_return"), 10)
    annuity_rate = f.numval(inputs.get("annuity_return"), 6)
    annuity_pct = f.numval(inputs.get("annuity_pct"), 40)

    # UPS: assured pension = 50% of average basic of last 12 months, pro-rated for
    # service below 25 years (minimum 10 years).
    ups_factor = min(years, 25) / 25.0 if years >= 10 else 0.0
    ups_pension = 0.5 * basic * ups_factor
    ups_lumpsum = basic * 0.10 * (years * 2)  # illustrative: 1/10th of pay per 6 months

    # NPS: project remaining-service contributions, then annuitise the mandatory share.
    service_years = max(int(round(ret - age)), 1)
    r = nps_rate / 100.0 / 12.0
    corpus = fv_annuity(nps_monthly, r, service_years * 12, due=True)
    nps_annuity = corpus * annuity_pct / 100.0
    nps_lumpsum = corpus - nps_annuity
    nps_pension = nps_annuity * annuity_rate / 100.0 / 12.0

    rows = [
        ["Monthly pension", f.money(ups_pension, 0, CUR), f.money(nps_pension, 0, CUR)],
        ["Assured?", "Yes (50% of last basic)", "No (market-linked)"],
        ["Lump sum", f.money(ups_lumpsum, 0, CUR), f.money(nps_lumpsum, 0, CUR)],
        ["Corpus built", "Not applicable", f.money(corpus, 0, CUR)],
        ["Contribution", "10% employee + 18.9% govt", "10% employee + 14% govt (max)"],
        ["Coverage", "Central govt employees", "All citizens (18-70)"],
    ]
    return {
        "summary": f.summary("UPS assured monthly pension", ups_pension,
                             "vs NPS pension of {}".format(f.money(nps_pension, 0, CUR)), CUR),
        "cards": [
            f.card("UPS monthly pension", ups_pension, "{} yrs service".format(f.int_(years)), CUR),
            f.card("NPS monthly pension", nps_pension, "{}% annuitised".format(f.int_(annuity_pct)), CUR),
            f.card("UPS lump sum", ups_lumpsum, "illustrative", CUR),
            f.card("NPS lumpsum", nps_lumpsum, "taxable as per rules", CUR),
        ],
        "stats": [
            f.stat("UPS eligibility", "Yes" if years >= 10 else "No (needs 10 yrs)", "minimum 10 years service"),
            f.stat("NPS corpus", f.money(corpus, 0, CUR), "at {}% p.a.".format(nps_rate)),
        ],
        "tables": {"compare": f.table(["Parameter", "UPS", "NPS"], rows, "UPS vs NPS")},
        "exportTables": ["compare"],
    }


def apy(inputs, schema):
    age = int(f.clamp(f.numval(inputs.get("age"), 30), 18, 40))
    pension = f.numval(inputs.get("pension"), 3000)
    per1000 = APY_TABLE.get(age, APY_TABLE[30])
    monthly = per1000 * (pension / 1000.0)
    annual = monthly * 12.0
    govt = min(annual * 0.5, 1000.0)  # govt co-contributes 50%, capped at ₹1,000/yr
    rows = []
    for slab in (1000, 2000, 3000, 4000, 5000):
        rows.append([f.money(slab, 0, CUR), f.money(per1000 * slab / 1000.0, 0, CUR),
                     f.money(per1000 * slab / 1000.0 * 12.0, 0, CUR)])
    return {
        "summary": f.summary("Monthly contribution at age {}".format(age), monthly,
                             "for a pension of {} / month".format(f.money(pension, 0, CUR)), CUR),
        "cards": [
            f.card("Monthly contribution", monthly, "until age 60", CUR),
            f.card("Yearly contribution", annual, "", CUR),
            f.card("Pension from 60", pension, "for life", CUR),
            f.card("Govt co-contribution", govt, "50% up to ₹1,000/yr", CUR),
        ],
        "stats": [
            f.stat("Entry age", f.int_(age), "18-40 years"),
            f.stat("Pension guaranteed", f.money(pension, 0, CUR), "plus same to spouse"),
        ],
        "tables": {"slabs": f.table(["Monthly pension", "Monthly contribution", "Yearly contribution"], rows,
                                    "Contribution by pension slab at your age")},
        "exportTables": ["slabs"],
    }


def epf(inputs, schema):
    salary = f.numval(inputs.get("monthly_salary"), 30000)
    years = int(f.numval(inputs.get("years"), 10))
    emp_pct = f.numval(inputs.get("employee_pct"), 12)
    er_pct = f.numval(inputs.get("employer_pct"), 12)
    interest = f.numval(inputs.get("interest"), 8.25)
    eps = bool(inputs.get("eps", True))

    wage_cap = 15000.0
    employee = salary * emp_pct / 100.0
    if eps:
        eps_amount = 0.0833 * min(salary, wage_cap)
        employer_epf = salary * er_pct / 100.0 - eps_amount
    else:
        eps_amount = 0.0
        employer_epf = salary * er_pct / 100.0

    bal = 0.0
    total_emp = 0.0
    total_er = 0.0
    total_int = 0.0
    rows = []
    for y in range(1, years + 1):
        for _ in range(12):
            bal += employee + employer_epf
            total_emp += employee
            total_er += employer_epf
        i = bal * interest / 100.0
        bal += i
        total_int += i
        rows.append([str(y), f.money(total_emp, 0, CUR), f.money(total_er, 0, CUR),
                     f.money(i, 0, CUR), f.money(bal, 0, CUR)])
    return {
        "summary": f.summary("EPF corpus in {} years".format(years), bal,
                             "{} employee + {} employer".format(f.short(total_emp, CUR), f.short(total_er, CUR)), CUR),
        "cards": [
            f.card("Employee contribution / month", employee, "{}% of basic".format(f.int_(emp_pct)), CUR),
            f.card("Employer to EPF / month", employer_epf, "{}% less EPS".format(f.int_(er_pct)), CUR),
            f.card("EPS contribution / month", eps_amount, "8.33% capped at ₹15,000", CUR),
            f.card("Interest earned", total_int, "at {}% p.a.".format(interest), CUR),
        ],
        "stats": [
            f.stat("Total employee share", f.money(total_emp, 0, CUR)),
            f.stat("Total employer share", f.money(total_er, 0, CUR)),
        ],
        "tables": {"year": f.table(["Year", "Employee", "Employer", "Interest", "Balance"], rows,
                                   "Year-wise EPF statement")},
        "exportTables": ["year"],
    }


def gratuity(inputs, schema):
    salary = f.numval(inputs.get("monthly_salary"), 50000)
    years_in = f.numval(inputs.get("years"), 10)
    covered = bool(inputs.get("covered", True))
    ceiling = 2000000.0

    if covered:
        years_credit = int(years_in) + (1 if (years_in - int(years_in)) > 0.5 else 0)
        amount = (15.0 / 26.0) * salary * years_credit
    else:
        years_credit = years_in
        amount = (15.0 / 30.0) * salary * years_in

    exempt = min(amount, ceiling)
    taxable = max(amount - ceiling, 0.0)
    rows = []
    for y in range(1, int(max(years_in, 1)) + 1):
        if covered:
            v = (15.0 / 26.0) * salary * y
        else:
            v = (15.0 / 30.0) * salary * y
        rows.append([str(y), f.money(v, 0, CUR), f.money(min(v, ceiling), 0, CUR), f.money(max(v - ceiling, 0), 0, CUR)])
    return {
        "summary": f.summary("Gratuity payable", amount,
                             "{} years at {} / month".format(f.num(years_credit, 1), f.money(salary, 0, CUR)), CUR),
        "cards": [
            f.card("Gratuity amount", amount, "15/26 × salary × years" if covered else "15/30 × salary × years", CUR),
            f.card("Tax-exempt", exempt, "up to ₹20 lakh", CUR),
            f.card("Taxable", taxable, "above the statutory ceiling", CUR),
        ],
        "stats": [
            f.stat("Last drawn salary", f.money(salary, 0, CUR), "basic + DA"),
            f.stat("Service counted", f.num(years_credit, 1), "years"),
            f.stat("Covered by Act", "Yes" if covered else "No", "Payment of Gratuity Act"),
        ],
        "tables": {"year": f.table(["Years", "Gratuity", "Exempt", "Taxable"], rows, "Gratuity by service length")},
        "exportTables": ["year"],
    }


# --------------------------------------------------------------------------- #
# Housing & insurance                                                   #
# --------------------------------------------------------------------------- #
def pmay(inputs, schema):
    income = f.numval(inputs.get("annual_income"), 600000)
    loan = f.numval(inputs.get("loan_amount"), 2000000)
    if income <= 600000:
        slab, cap, rate, max_sub = "EWS / LIG", 600000.0, 6.5, 267280.0
    elif income <= 1200000:
        slab, cap, rate, max_sub = "MIG-I", 900000.0, 4.0, 235068.0
    elif income <= 1800000:
        slab, cap, rate, max_sub = "MIG-II", 1200000.0, 3.0, 230156.0
    else:
        slab, cap, rate, max_sub = None, 0.0, 0.0, 0.0

    eligible = min(loan, cap) if cap else 0.0
    subsidy = (max_sub * eligible / cap) if cap else 0.0
    rows = [
        ["EWS / LIG", "Up to ₹6 L", "6.5%", "₹2.67 L"],
        ["MIG-I", "₹6 L - ₹12 L", "4.0%", "₹2.35 L"],
        ["MIG-II", "₹12 L - ₹18 L", "3.0%", "₹2.30 L"],
    ]
    cards = [
        f.card("Applicable slab", slab or "Not eligible", "on income of {}".format(f.money(income, 0, CUR)), CUR, "text"),
        f.card("Eligible loan for subsidy", eligible, "capped at {}".format(f.money(cap, 0, CUR)) if cap else "—", CUR),
        f.card("Estimated interest subsidy", subsidy, "credited upfront (NPV)", CUR),
    ]
    return {
        "summary": f.summary("Estimated PMAY interest subsidy", subsidy,
                             "{} at {}% for 20 years".format(slab or "no slab", f.num(rate, 1)), CUR),
        "cards": cards,
        "stats": [
            f.stat("Annual income", f.money(income, 0, CUR)),
            f.stat("Loan amount", f.money(loan, 0, CUR)),
        ],
        "tables": {"slabs": f.table(["Slab", "Annual income", "Subsidy rate", "Max subsidy"], rows,
                                    "PMAY-CLSS subsidy slabs")},
        "exportTables": ["slabs"],
    }


def pm_insurance(inputs, schema):
    age = f.numval(inputs.get("age"), 30)
    members = int(f.numval(inputs.get("members"), 1))
    years = int(f.numval(inputs.get("years"), 1))
    jjby_ok = 18 <= age <= 50
    sby_ok = 18 <= age <= 70
    jjby_premium = 436.0 * members * years
    sby_premium = 20.0 * members * years
    cover = 200000.0 * members
    rows = [
        ["PMJJBY (life)", f.money(200000 * members, 0, CUR), f.money(436 * members, 0, CUR),
         "18-50 years", "Yes" if jjby_ok else "No"],
        ["PMSBY (accident)", f.money(200000 * members, 0, CUR), f.money(20 * members, 0, CUR),
         "18-70 years", "Yes" if sby_ok else "No"],
    ]
    return {
        "summary": f.summary("Total annual premium", jjby_premium + sby_premium,
                             "for {} member(s)".format(members), CUR),
        "cards": [
            f.card("PMJJBY premium / year", 436.0 * members, "₹436 per member", CUR),
            f.card("PMSBY premium / year", 20.0 * members, "₹20 per member", CUR),
            f.card("Life cover", cover if jjby_ok else 0, "₹2 lakh per member", CUR),
            f.card("Accident cover", cover if sby_ok else 0, "₹2 lakh per member", CUR),
        ],
        "stats": [
            f.stat("Members covered", f.int_(members)),
            f.stat("Premium over {} year(s)".format(years), f.money((jjby_premium + sby_premium), 0, CUR)),
        ],
        "tables": {"plans": f.table(["Plan", "Cover", "Premium / year", "Entry age", "Eligible"], rows,
                                    "PMJJBY & PMSBY")},
        "exportTables": ["plans"],
    }


def sukanya_vs_ppf(inputs, schema):
    dep = f.numval(inputs.get("yearly_deposit"), 150000)
    ssy_rate = f.numval(inputs.get("ssy_rate"), 8.2)
    ppf_rate = f.numval(inputs.get("ppf_rate"), 7.1)
    ssy_rows = _deposit_schedule(dep, ssy_rate, 21, 15)
    ppf_rows = _deposit_schedule(dep, ppf_rate, 15)
    ssy_mat = ssy_rows[-1]["balance"]
    ppf_mat = ppf_rows[-1]["balance"]
    ssy_inv = ssy_rows[-1]["invested"]
    ppf_inv = ppf_rows[-1]["invested"]
    rows = [
        ["Tenure", "21 years", "15 years"],
        ["Deposit period", "15 years", "15 years"],
        ["Interest rate", f.pct(ssy_rate, 1), f.pct(ppf_rate, 1)],
        ["Total invested", f.money(ssy_inv, 0, CUR), f.money(ppf_inv, 0, CUR)],
        ["Maturity value", f.money(ssy_mat, 0, CUR), f.money(ppf_mat, 0, CUR)],
        ["Interest earned", f.money(ssy_mat - ssy_inv, 0, CUR), f.money(ppf_mat - ppf_inv, 0, CUR)],
    ]
    max_years = 21
    return {
        "summary": f.summary("SSY maturity (21 yrs)", ssy_mat,
                             "vs PPF {} in 15 years".format(f.money(ppf_mat, 0, CUR)), CUR),
        "cards": [
            f.card("SSY maturity", ssy_mat, "8.2% · 21 years", CUR),
            f.card("PPF maturity", ppf_mat, "7.1% · 15 years", CUR),
            f.card("SSY extra interest", (ssy_mat - ssy_inv) - (ppf_mat - ppf_inv), "over PPF", CUR),
        ],
        "stats": [
            f.stat("SSY invested", f.money(ssy_inv, 0, CUR)),
            f.stat("PPF invested", f.money(ppf_inv, 0, CUR)),
        ],
        "chart": f.chart("line", ["Year {}".format(i) for i in range(1, max_years + 1)],
                         [{"label": "SSY",
                           "data": [round(r["balance"]) for r in ssy_rows]},
                          {"label": "PPF (15 yr)",
                           "data": [round(ppf_rows[i]["balance"]) if i < len(ppf_rows) else round(ppf_mat)
                                    for i in range(max_years)]}], True),
        "tables": {"compare": f.table(["Parameter", "Sukanya Samriddhi", "PPF"], rows, "SSY vs PPF")},
        "exportTables": ["compare"],
    }


# --------------------------------------------------------------------------- #
# Pay commission & DA                                                   #
# --------------------------------------------------------------------------- #
def eighth_pay_commission(inputs, schema):
    basic = f.numval(inputs.get("current_basic"), 45000)
    fitment = f.numval(inputs.get("fitment"), 1.92)
    da = f.numval(inputs.get("da"), 0)
    revised = basic * fitment
    increase = revised - basic
    rows = []
    for fac in (1.5, 1.8, 1.92, 2.0, 2.28, 2.57):
        rows.append(["{:.2f}".format(fac), f.money(basic * fac, 0, CUR), f.money(basic * fac - basic, 0, CUR)])
    return {
        "summary": f.summary("Projected revised basic pay", revised,
                             "at a fitment factor of {:.2f}".format(fitment) + " (illustrative)", CUR),
        "cards": [
            f.card("Current basic pay", basic, "", CUR),
            f.card("Projected basic pay", revised, "fitment {:.2f}".format(fitment), CUR),
            f.card("Monthly increase", increase, "before DA", CUR),
            f.card("Annual increase", increase * 12, "", CUR),
        ],
        "stats": [
            f.stat("Fitment factor", "{:.2f}".format(fitment), "7th CPC used 2.57"),
            f.stat("DA accounted", f.pct(da, 0), "merged before fitment"),
            f.stat("Illustrative", "Yes", "not an official projection"),
        ],
        "tables": {"scenarios": f.table(["Fitment factor", "Revised basic", "Increase"], rows,
                                        "Fitment scenarios (illustrative)")},
        "exportTables": ["scenarios"],
    }


def da_arrears(inputs, schema):
    basic = f.numval(inputs.get("basic_pay"), 45000)
    da = f.numval(inputs.get("da_increase"), 4)
    months = int(f.numval(inputs.get("months"), 3))
    monthly = basic * da / 100.0
    arrears = monthly * months
    rows = []
    for m in range(1, months + 1):
        rows.append([str(m), f.money(basic, 0, CUR), f.money(monthly, 0, CUR), f.money(monthly * m, 0, CUR)])
    return {
        "summary": f.summary("DA arrears payable", arrears,
                             "{} months at {}% of basic".format(months, f.num(da, 1)), CUR),
        "cards": [
            f.card("Basic pay", basic, "", CUR),
            f.card("DA increase", "{:.1f}%".format(da), "of basic pay", CUR, "text"),
            f.card("Monthly DA", monthly, "", CUR),
            f.card("Arrears for {} months".format(months), arrears, "", CUR),
        ],
        "stats": [
            f.stat("DA amount per month", f.money(monthly, 0, CUR)),
            f.stat("Arrears period", "{} months".format(months)),
            f.stat("Illustrative", "Yes", "actual rates notified by govt"),
        ],
        "tables": {"month": f.table(["Month", "Basic", "DA / month", "Cumulative arrears"], rows,
                                    "Month-wise DA arrears")},
        "exportTables": ["month"],
    }


# --------------------------------------------------------------------------- #
# Eligibility checker                                                   #
# --------------------------------------------------------------------------- #
def eligibility(inputs, schema):
    age = f.numval(inputs.get("age"), 30)
    income = f.numval(inputs.get("annual_income"), 400000)
    category = inputs.get("category", "general")
    gender = inputs.get("gender", "male")
    occupation = inputs.get("occupation", "salaried")
    area = inputs.get("area", "urban")
    _ = (category, area)  # reserved for future rule refinement

    schemes = [
        {"name": "Public Provident Fund (PPF)", "benefit": "7.1% tax-free, 15 years", "ok": True,
         "why": "Open to every resident individual"},
        {"name": "National Savings Certificate (NSC)", "benefit": "7.7% for 5 years", "ok": True,
         "why": "Open to every resident individual"},
        {"name": "Kisan Vikas Patra (KVP)", "benefit": "7.5%, money doubles in ~115 months", "ok": True,
         "why": "Open to every resident individual"},
        {"name": "Post Office Monthly Income (POMIS)", "benefit": "7.4% monthly payout", "ok": age >= 18,
         "why": "Age 18+"},
        {"name": "Sukanya Samriddhi (SSY)", "benefit": "8.2% tax-free, 21 years", "ok": gender == "female" and age <= 10,
         "why": "Girl child below 10 years"},
        {"name": "Senior Citizens' Savings (SCSS)", "benefit": "8.2% quarterly payout", "ok": age >= 60,
         "why": "Age 60+"},
        {"name": "Atal Pension Yojana (APY)", "benefit": "₹1,000-₹5,000 monthly pension", "ok": 18 <= age <= 40,
         "why": "Age 18-40"},
        {"name": "National Pension System (NPS)", "benefit": "Market-linked retirement corpus", "ok": 18 <= age <= 70,
         "why": "Age 18-70"},
        {"name": "Employees' Provident Fund (EPF)", "benefit": "12% + 12% with 8.25% interest", "ok": occupation == "salaried",
         "why": "Salaried employment"},
        {"name": "Gratuity", "benefit": "15/26 × salary × years", "ok": occupation == "salaried",
         "why": "Salaried with 5+ years service"},
        {"name": "Unified Pension Scheme (UPS)", "benefit": "Assured 50% pension", "ok": occupation == "government",
         "why": "Central government employees"},
        {"name": "PM Awas Yojana (PMAY)", "benefit": "Up to ₹2.67 lakh interest subsidy", "ok": income <= 1800000,
         "why": "Annual income up to ₹18 lakh"},
        {"name": "PMJJBY (life insurance)", "benefit": "₹2 lakh cover at ₹436/year", "ok": 18 <= age <= 50,
         "why": "Age 18-50 with bank account"},
        {"name": "PMSBY (accident insurance)", "benefit": "₹2 lakh cover at ₹20/year", "ok": 18 <= age <= 70,
         "why": "Age 18-70 with bank account"},
    ]

    eligible = [s for s in schemes if s["ok"]]
    ineligible = [s for s in schemes if not s["ok"]]
    rows_ok = [[s["name"], s["benefit"], s["why"]] for s in eligible]
    rows_no = [[s["name"], s["benefit"], s["why"]] for s in ineligible]

    return {
        "summary": f.summary("Schemes you may be eligible for", len(eligible),
                             "out of {} checked · income {}".format(len(schemes), f.money(income, 0, CUR)), CUR, "int"),
        "cards": [
            f.card("Eligible schemes", len(eligible), "based on your profile", CUR, "int"),
            f.card("Not eligible", len(ineligible), "see table below", CUR, "int"),
            f.card("Your age", age, "years", CUR, "int"),
            f.card("Annual income", income, "", CUR),
        ],
        "stats": [
            f.stat("Employment", str(occupation).replace("_", " ").title()),
            f.stat("Area", str(area).replace("_", " ").title()),
        ],
        "tables": {
            "eligible": f.table(["Scheme", "Benefit", "Why you qualify"], rows_ok, "Eligible schemes"),
            "not_eligible": f.table(["Scheme", "Benefit", "Reason"], rows_no, "Not eligible") if rows_no else
            f.table(["Scheme", "Benefit", "Reason"], [], "Not eligible"),
        },
        "exportTables": ["eligible", "not_eligible"],
    }


ENGINES = {
    "ppf": ppf,
    "ssy": ssy,
    "nsc": nsc,
    "kvp": kvp,
    "scss": scss,
    "pomis": pomis,
    "post-office-td-rd": post_office_td_rd,
    "nps": nps,
    "ups-vs-nps": ups_vs_nps,
    "apy": apy,
    "epf": epf,
    "gratuity": gratuity,
    "pmay": pmay,
    "pm-insurance": pm_insurance,
    "sukanya-vs-ppf": sukanya_vs_ppf,
    "eighth-pay-commission": eighth_pay_commission,
    "da-arrears": da_arrears,
    "eligibility": eligibility,
}


SCHEMAS = [
    {
        "slug": "government-scheme-eligibility-checker", "engine": "eligibility", "category": "govt-schemes",
        "title": "Government Scheme Eligibility Checker",
        "h1": "Government Scheme Eligibility Checker",
        "description": "Enter your age, income, gender and occupation to see which Indian government savings, pension and insurance schemes you qualify for.",
        "keywords": "government scheme eligibility, ppf eligibility, sss eligibility, apy, pmay, pmjjby, pension schemes",
        "highlights": ["14 central schemes checked at once", "Profile-based eligibility table", "Savings, pension & insurance schemes"],
        "inputs": [
            {"id": "age", "label": "Your age", "type": "number", "default": 30, "unit": "years", "min": 1, "max": 100, "step": 1, "slider": True},
            {"id": "annual_income", "label": "Annual income", "type": "number", "default": 400000, "unit": "currency", "min": 0, "max": 5000000, "step": 50000, "slider": True},
            {"id": "gender", "label": "Gender", "type": "radio", "default": "male", "options": ["male", "female", "other"]},
            {"id": "category", "label": "Category", "type": "radio", "default": "general", "options": ["general", "obc", "sc", "st", "ews"]},
            {"id": "occupation", "label": "Occupation", "type": "radio", "default": "salaried", "options": ["salaried", "self_employed", "government", "unorganised", "student", "retired"]},
            {"id": "area", "label": "Area", "type": "radio", "default": "urban", "options": ["urban", "rural"]},
        ],
        "related": ["ppf-calculator", "nps-calculator", "apy-calculator", "pmay-calculator"],
        "content": {
            "how_it_works": ["Your age, income, gender, category and occupation are matched against the eligibility rules of major central schemes.",
                             "The checker lists schemes you qualify for and explains why, plus schemes you do not currently qualify for."],
            "formula": "Eligibility is rule-based (age bands, income limits, gender, occupation) rather than a single formula.",
            "how_to": ["Enter your age and annual income accurately.", "Choose your occupation and area.", "Review the eligible-schemes table to plan your investments."],
            "faq": [
                {"q": "Is this a guarantee of eligibility?", "a": "No. It is an indicative check; final eligibility depends on the specific scheme's notified rules and documentation."},
                {"q": "Which schemes are covered?", "a": "PPF, NSC, KVP, POMIS, SSY, SCSS, APY, NPS, EPF, gratuity, UPS, PMAY and the PMJJBY/PMSBY insurance schemes."},
            ],
        },
    },
    {
        "slug": "nps-calculator", "engine": "nps", "category": "govt-schemes",
        "title": "NPS Calculator (National Pension System)",
        "h1": "NPS Calculator",
        "description": "Project your NPS corpus at 60, the mandatory 40% annuity and the lumpsum, and the monthly pension you can draw.",
        "keywords": "nps calculator, national pension system, nps corpus, annuity pension, tax saving",
        "highlights": ["Corpus projection to age 60", "40% annuity & 60% lumpsum split", "Monthly pension estimate"],
        "inputs": [
            {"id": "age", "label": "Current age", "type": "number", "default": 30, "unit": "years", "min": 18, "max": 60, "step": 1, "slider": True},
            {"id": "retirement_age", "label": "Retirement age", "type": "number", "default": 60, "unit": "years", "min": 40, "max": 75, "step": 1},
            {"id": "monthly_contribution", "label": "Monthly contribution", "type": "number", "default": 5000, "unit": "currency", "min": 500, "max": 500000, "step": 500, "slider": True},
            {"id": "return", "label": "Expected return (p.a.)", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 15, "step": 0.5, "slider": True},
            {"id": "existing_corpus", "label": "Existing NPS corpus", "type": "number", "default": 0, "unit": "currency", "min": 0, "max": 50000000, "step": 10000},
            {"id": "annuity_pct", "label": "Amount annuitised", "type": "number", "default": 40, "unit": "percent", "min": 40, "max": 100, "step": 5, "slider": True},
            {"id": "annuity_return", "label": "Annuity return", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 12, "step": 0.5},
        ],
        "related": ["ups-vs-nps-calculator", "apy-calculator", "ppf-calculator", "epf-calculator"],
        "content": {
            "how_it_works": ["Contributions compound monthly until age 60 (or your chosen retirement age).",
                             "At exit, at least 40% of the corpus must buy an annuity; the remaining up to 60% is paid as a tax-free lumpsum.",
                             "The pension is the annuity corpus multiplied by the annuity rate."],
            "formula": "Corpus = FV(contributions) + FV(existing)   ·   Pension = Annuity corpus × annuity rate",
            "how_to": ["Set your current age and planned retirement age.", "Enter your monthly NPS contribution (employee + employer).", "Use a blended return such as 10% and an annuity rate near 6%."],
            "faq": [
                {"q": "How much must I annuitise?", "a": "A minimum of 40% of the corpus must be used to buy an annuity; the rest can be withdrawn."},
                {"q": "Is NPS tax-free?", "a": "NPS offers deductions under 80CCD and is EET — contributions and growth are tax-free, but the lumpsum is taxable beyond the exempt limit for non-employee contributions."},
            ],
        },
    },
    {
        "slug": "ups-vs-nps-calculator", "engine": "ups-vs-nps", "category": "govt-schemes",
        "title": "UPS vs NPS Calculator",
        "h1": "UPS vs NPS Calculator",
        "description": "Compare the Unified Pension Scheme's assured pension with NPS market-linked returns and pension for central government employees.",
        "keywords": "ups vs nps, unified pension scheme, nps comparison, government pension, assured pension",
        "highlights": ["Assured 50% UPS pension", "NPS corpus & annuity pension", "Side-by-side comparison table"],
        "inputs": [
            {"id": "basic_pay", "label": "Last drawn basic pay", "type": "number", "default": 50000, "unit": "currency", "min": 10000, "max": 500000, "step": 5000, "slider": True},
            {"id": "qualifying_years", "label": "Qualifying service", "type": "number", "default": 25, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "age", "label": "Current age", "type": "number", "default": 35, "unit": "years", "min": 18, "max": 60, "step": 1},
            {"id": "retirement_age", "label": "Retirement age", "type": "number", "default": 60, "unit": "years", "min": 40, "max": 70, "step": 1},
            {"id": "nps_contribution", "label": "Monthly NPS contribution", "type": "number", "default": 10000, "unit": "currency", "min": 500, "max": 500000, "step": 500, "slider": True},
            {"id": "nps_return", "label": "NPS return (p.a.)", "type": "number", "default": 10, "unit": "percent", "min": 0, "max": 15, "step": 0.5},
            {"id": "annuity_pct", "label": "Amount annuitised", "type": "number", "default": 40, "unit": "percent", "min": 40, "max": 100, "step": 5},
            {"id": "annuity_return", "label": "Annuity return", "type": "number", "default": 6, "unit": "percent", "min": 0, "max": 12, "step": 0.5},
        ],
        "related": ["nps-calculator", "8th-pay-commission-calculator", "da-arrears-calculator", "gratuity-calculator"],
        "content": {
            "how_it_works": ["UPS gives an assured pension of 50% of the average basic pay of the last 12 months, pro-rated for service below 25 years (minimum 10 years).",
                             "NPS builds a market-linked corpus; at least 40% is annuitised and the pension depends on the annuity rate.",
                             "Both require contributions — UPS by the employee and government, NPS by employee with a capped government share."],
            "formula": "UPS pension = 50% × basic × min(service,25)/25   ·   NPS pension = 40% × corpus × annuity rate",
            "how_to": ["Enter your last drawn basic pay and qualifying service.", "Set your NPS contribution and expected return.", "Compare the assured UPS pension with the projected NPS pension."],
            "faq": [
                {"q": "Who is eligible for UPS?", "a": "Central government employees who joined before the cut-off and opt for the Unified Pension Scheme, with at least 10 years of qualifying service."},
                {"q": "Is UPS better than NPS?", "a": "UPS offers an assured, inflation-indexed pension; NPS can build a larger corpus in rising markets but carries investment risk."},
            ],
        },
    },
    {
        "slug": "apy-calculator", "engine": "apy", "category": "govt-schemes",
        "title": "Atal Pension Yojana (APY) Calculator",
        "h1": "Atal Pension Yojana Calculator",
        "description": "Find your monthly APY contribution for a guaranteed pension of ₹1,000 to ₹5,000 based on your age of joining.",
        "keywords": "apy calculator, atal pension yojana, guaranteed pension, unorganised sector, apy contribution",
        "highlights": ["Guaranteed pension ₹1,000-₹5,000", "Age-based contribution table", "Government co-contribution shown"],
        "inputs": [
            {"id": "age", "label": "Age of joining", "type": "number", "default": 30, "unit": "years", "min": 18, "max": 40, "step": 1, "slider": True},
            {"id": "pension", "label": "Desired monthly pension", "type": "radio", "default": 3000, "options": [1000, 2000, 3000, 4000, 5000]},
        ],
        "related": ["nps-calculator", "ppf-calculator", "scss-calculator", "government-scheme-eligibility-checker"],
        "content": {
            "how_it_works": ["APY guarantees a fixed monthly pension from age 60 in return for contributions between ages 18 and 40.",
                             "The contribution is fixed per ₹1,000 of pension and rises with the age of joining — join early to pay less.",
                             "The government co-contributes 50% of the contribution, capped at ₹1,000 a year, for eligible subscribers."],
            "formula": "Monthly contribution = contribution per ₹1,000 (by age) × pension ÷ 1,000",
            "how_to": ["Enter your current age (18-40).", "Pick the monthly pension you want from ₹1,000 to ₹5,000.", "Check the contribution and the government's co-contribution."],
            "faq": [
                {"q": "Who can join APY?", "a": "Any Indian citizen aged 18-40 with a savings bank account; it is aimed at the unorganised sector."},
                {"q": "What pension does my spouse get?", "a": "The same pension is paid to the spouse after the subscriber, and the corpus is returned to nominees."},
            ],
        },
    },
    {
        "slug": "epf-calculator", "engine": "epf", "category": "govt-schemes",
        "title": "EPF Calculator (Employees' Provident Fund)",
        "h1": "EPF Calculator",
        "description": "Estimate your EPF corpus from employee and employer contributions with the 8.33% EPS split and 8.25% interest.",
        "keywords": "epf calculator, provident fund, eps, vpf, epf interest, retirement corpus",
        "highlights": ["Employee 12% + employer 12%", "8.33% EPS split (capped)", "Year-wise EPF statement"],
        "inputs": [
            {"id": "monthly_salary", "label": "Monthly basic + DA", "type": "number", "default": 30000, "unit": "currency", "min": 1000, "max": 1000000, "step": 1000, "slider": True},
            {"id": "years", "label": "Years of service", "type": "number", "default": 10, "unit": "years", "min": 1, "max": 40, "step": 1, "slider": True},
            {"id": "employee_pct", "label": "Employee contribution", "type": "number", "default": 12, "unit": "percent", "min": 12, "max": 100, "step": 1},
            {"id": "employer_pct", "label": "Employer contribution", "type": "number", "default": 12, "unit": "percent", "min": 12, "max": 20, "step": 0.5},
            {"id": "interest", "label": "EPF interest rate", "type": "number", "default": 8.25, "unit": "percent", "min": 0, "max": 15, "step": 0.05},
            {"id": "eps", "label": "Include EPS split (8.33% capped at ₹15,000)", "type": "checkbox", "default": True},
        ],
        "related": ["gratuity-calculator", "nps-calculator", "ppf-calculator", "8th-pay-commission-calculator"],
        "content": {
            "how_it_works": ["The employee contributes 12% of basic + DA to EPF; the employer contributes 12%, of which 8.33% (capped at a ₹15,000 wage) is diverted to the EPS pension scheme.",
                             "Interest is credited annually on the accumulated balance — currently about 8.25%."],
            "formula": "EPF corpus = Σ (employee + employer-EPF) compounded annually at the EPF rate",
            "how_to": ["Enter your monthly basic + DA, not your gross salary.", "Keep the interest rate near 8.25% unless you know the notified rate.", "Enable the EPS split to see the pension diversion."],
            "faq": [
                {"q": "What is the EPS wage ceiling?", "a": "8.33% of wages up to ₹15,000 per month (₹1,250) goes to EPS; the balance of the employer share stays in EPF."},
                {"q": "Is EPF interest taxable?", "a": "Interest is tax-free up to a contribution of ₹2.5 lakh a year; above that it is taxable."},
            ],
        },
    },
    {
        "slug": "gratuity-calculator", "engine": "gratuity", "category": "govt-schemes",
        "title": "Gratuity Calculator",
        "h1": "Gratuity Calculator",
        "description": "Calculate gratuity under the Payment of Gratuity Act with the 15/26 formula, the ₹20 lakh ceiling and tax exemption.",
        "keywords": "gratuity calculator, payment of gratuity act, 15 26 rule, gratuity ceiling, retirement benefit",
        "highlights": ["15/26 × salary × years", "₹20 lakh statutory ceiling", "Taxable & exempt split"],
        "inputs": [
            {"id": "monthly_salary", "label": "Last drawn basic + DA", "type": "number", "default": 50000, "unit": "currency", "min": 1000, "max": 1000000, "step": 1000, "slider": True},
            {"id": "years", "label": "Years of service", "type": "number", "default": 10, "unit": "years", "min": 0.5, "max": 45, "step": 0.5, "slider": True},
            {"id": "covered", "label": "Covered by Payment of Gratuity Act", "type": "checkbox", "default": True},
        ],
        "related": ["epf-calculator", "nps-calculator", "8th-pay-commission-calculator", "da-arrears-calculator"],
        "content": {
            "how_it_works": ["For establishments covered by the Act, gratuity is 15/26 of the last drawn basic + DA for each completed year of service; a part-year over six months counts as one full year.",
                             "The statutory tax exemption is capped at ₹20 lakh over a lifetime."],
            "formula": "Gratuity = 15/26 × last salary × years (covered)   ·   15/30 × last salary × years (not covered)",
            "how_to": ["Enter basic + DA only, excluding allowances.", "Enter your total service in years (fractions allowed).", "Tick the Act coverage box as applicable to your employer."],
            "faq": [
                {"q": "When is gratuity payable?", "a": "On retirement, resignation or death, after at least five years of continuous service (with exceptions for death or disability)."},
                {"q": "Is gratuity tax-free?", "a": "Yes, up to ₹20 lakh for covered employees; amounts above are taxed as salary income."},
            ],
        },
    },
    {
        "slug": "ppf-calculator", "engine": "ppf", "category": "govt-schemes",
        "title": "PPF Calculator (Public Provident Fund)",
        "h1": "PPF Calculator",
        "description": "Project your PPF maturity over 15 years at 7.1% compounded annually, with the year-wise interest statement.",
        "keywords": "ppf calculator, public provident fund, 15 years, tax free, 80c, small savings",
        "highlights": ["7.1% compounded annually", "15-year tenure", "Year-wise interest & balance"],
        "inputs": [
            {"id": "yearly_deposit", "label": "Yearly deposit", "type": "number", "default": 150000, "unit": "currency", "min": 500, "max": 150000, "step": 500, "slider": True},
            {"id": "years", "label": "Tenure", "type": "number", "default": 15, "unit": "years", "min": 1, "max": 50, "step": 1},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 7.1, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
        ],
        "related": ["ssy-calculator", "sukanya-vs-ppf-calculator", "nsc-calculator", "nps-calculator"],
        "content": {
            "how_it_works": ["Deposits made during a year earn interest for the whole year; interest is compounded annually.",
                             "The scheme runs for 15 years and can be extended in 5-year blocks. Interest and maturity are fully tax-free (EEE)."],
            "formula": "Balanceₙ = (Balanceₙ₋₁ + deposit) × (1 + r)",
            "how_to": ["Enter your annual contribution (₹500 to ₹1.5 lakh).", "Keep the tenure at 15 years unless you are projecting extensions.", "Use the current 7.1% rate."],
            "faq": [
                {"q": "What is the PPF limit?", "a": "Minimum ₹500 and maximum ₹1.5 lakh in a financial year; you can invest in one lump sum or up to 12 instalments."},
                {"q": "Can I extend PPF?", "a": "Yes, for blocks of five years, with or without further deposits, at the prevailing rate."},
            ],
        },
    },
    {
        "slug": "ssy-calculator", "engine": "ssy", "category": "govt-schemes",
        "title": "Sukanya Samriddhi Yojana (SSY) Calculator",
        "h1": "Sukanya Samriddhi Calculator",
        "description": "Project the SSY maturity over 21 years at 8.2% with deposits for the first 15 years.",
        "keywords": "sukanya samriddhi calculator, ssy, girl child scheme, 8.2%, tax free, 21 years",
        "highlights": ["8.2% compounded annually", "Deposit 15 years, matures in 21", "Fully tax-free (EEE)"],
        "inputs": [
            {"id": "yearly_deposit", "label": "Yearly deposit", "type": "number", "default": 150000, "unit": "currency", "min": 250, "max": 150000, "step": 500, "slider": True},
            {"id": "deposit_years", "label": "Deposit period", "type": "number", "default": 15, "unit": "years", "min": 1, "max": 21, "step": 1},
            {"id": "years", "label": "Maturity period", "type": "number", "default": 21, "unit": "years", "min": 1, "max": 25, "step": 1},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 8.2, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
        ],
        "related": ["ppf-calculator", "sukanya-vs-ppf-calculator", "nsc-calculator", "kvp-calculator"],
        "content": {
            "how_it_works": ["A parent or guardian opens the account for a girl child below 10 years.",
                             "Deposits are made for 15 years and the account matures 21 years after opening, compounding annually."],
            "formula": "Balanceₙ = (Balanceₙ₋₁ + deposit for first 15 yrs) × (1 + r)",
            "how_to": ["Enter the annual deposit (₹250 to ₹1.5 lakh).", "Keep 15 deposit years and a 21-year maturity for a standard account.", "Use the current 8.2% rate."],
            "faq": [
                {"q": "What are the SSY limits?", "a": "Minimum ₹250 and maximum ₹1.5 lakh a year; deposits run for 15 years."},
                {"q": "Is SSY tax-free?", "a": "Yes — contributions qualify under Section 80C and the interest and maturity proceeds are exempt."},
            ],
        },
    },
    {
        "slug": "nsc-calculator", "engine": "nsc", "category": "govt-schemes",
        "title": "NSC Calculator (National Savings Certificate)",
        "h1": "NSC Calculator",
        "description": "Calculate the maturity value of a 5-year National Savings Certificate at 7.7% compounded annually.",
        "keywords": "nsc calculator, national savings certificate, 5 years, 7.7%, tax saving, 80c",
        "highlights": ["7.7% compounded annually", "5-year fixed tenure", "Deduction under Section 80C"],
        "inputs": [
            {"id": "amount", "label": "Investment amount", "type": "number", "default": 100000, "unit": "currency", "min": 1000, "max": 10000000, "step": 1000, "slider": True},
            {"id": "years", "label": "Tenure", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 10, "step": 1},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 7.7, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
        ],
        "related": ["kvp-calculator", "ppf-calculator", "post-office-td-rd-calculator", "scss-calculator"],
        "content": {
            "how_it_works": ["NSC is a fixed-tenure post-office certificate that compounds interest annually and pays at maturity.",
                             "The investment qualifies for a Section 80C deduction; accrued interest is taxable but deemed reinvested."],
            "formula": "Maturity = P × (1 + r)^n",
            "how_to": ["Enter the amount you plan to invest in the certificate.", "The standard tenure is 5 years.", "Use the current 7.7% rate."],
            "faq": [
                {"q": "Can I withdraw NSC early?", "a": "No, NSC cannot be withdrawn before maturity except on death, court order or forfeiture."},
                {"q": "Is NSC taxable?", "a": "The amount invested qualifies under 80C; interest is taxable as income from other sources but is reinvested and also qualifies under 80C."},
            ],
        },
    },
    {
        "slug": "kvp-calculator", "engine": "kvp", "category": "govt-schemes",
        "title": "KVP Calculator (Kisan Vikas Patra)",
        "h1": "Kisan Vikas Patra Calculator",
        "description": "See how Kisan Vikas Patra at 7.5% doubles your money in about 115 months.",
        "keywords": "kvp calculator, kisan vikas patra, doubles money, 7.5%, post office savings",
        "highlights": ["Money doubles in ~115 months", "7.5% compounded annually", "Available in ₹1,000+ denominations"],
        "inputs": [
            {"id": "amount", "label": "Investment amount", "type": "number", "default": 100000, "unit": "currency", "min": 1000, "max": 10000000, "step": 1000, "slider": True},
            {"id": "months", "label": "Maturity period", "type": "number", "default": 115, "unit": "months", "min": 12, "max": 300, "step": 1, "slider": True},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 7.5, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
        ],
        "related": ["nsc-calculator", "post-office-td-rd-calculator", "ppf-calculator", "scss-calculator"],
        "content": {
            "how_it_works": ["KVP is a post-office savings certificate that compounds annually and is designed to double the invested amount.",
                             "At 7.5% the doubling period works out to about 115 months (9 years 7 months)."],
            "formula": "Maturity = P × (1 + r)^(months ÷ 12)",
            "how_to": ["Enter the amount you want to invest.", "Keep the maturity at 115 months to see the standard doubling.", "Adjust the rate if the notified rate changes."],
            "faq": [
                {"q": "Does KVP double my money?", "a": "Yes, at the current rate the maturity value is about twice the investment over the notified period."},
                {"q": "Can KVP be transferred?", "a": "Yes, KVP can be transferred to another person or post office subject to the scheme rules."},
            ],
        },
    },
    {
        "slug": "scss-calculator", "engine": "scss", "category": "govt-schemes",
        "title": "SCSS Calculator (Senior Citizens' Savings Scheme)",
        "h1": "Senior Citizens' Savings Scheme Calculator",
        "description": "Work out the quarterly interest from a Senior Citizens' Savings Scheme deposit at 8.2%.",
        "keywords": "scss calculator, senior citizens savings scheme, 8.2%, quarterly interest, 60 years",
        "highlights": ["8.2% paid quarterly", "5-year tenure, extendable", "Deposit up to ₹30 lakh"],
        "inputs": [
            {"id": "amount", "label": "Deposit amount", "type": "number", "default": 1500000, "unit": "currency", "min": 1000, "max": 3000000, "step": 1000, "slider": True},
            {"id": "years", "label": "Tenure", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 8, "step": 1},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 8.2, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
        ],
        "related": ["pomis-calculator", "post-office-td-rd-calculator", "nsc-calculator", "government-scheme-eligibility-checker"],
        "content": {
            "how_it_works": ["SCSS is for individuals aged 60 and above (55+ for some retirees) and pays interest every quarter.",
                             "The maximum deposit is ₹15 lakh for an individual and ₹30 lakh jointly. It can be extended by three years."],
            "formula": "Quarterly interest = Deposit × rate ÷ 4",
            "how_to": ["Enter the deposit amount within the scheme limits.", "Use the standard five-year tenure.", "Read the per-quarter payout in the schedule."],
            "faq": [
                {"q": "Who is eligible for SCSS?", "a": "Individuals aged 60+, or 55+ for those who retired on superannuation or under VRS, subject to conditions."},
                {"q": "How is interest paid?", "a": "Interest is credited quarterly on fixed dates; TDS applies if interest exceeds the threshold."},
            ],
        },
    },
    {
        "slug": "pomis-calculator", "engine": "pomis", "category": "govt-schemes",
        "title": "POMIS Calculator (Post Office Monthly Income Scheme)",
        "h1": "Post Office Monthly Income Scheme Calculator",
        "description": "Find the monthly income from a Post Office Monthly Income Scheme deposit at 7.4%.",
        "keywords": "pomis calculator, post office monthly income scheme, 7.4%, monthly income, 5 years",
        "highlights": ["7.4% paid monthly", "5-year tenure", "Up to ₹9 lakh / ₹15 lakh joint"],
        "inputs": [
            {"id": "amount", "label": "Deposit amount", "type": "number", "default": 900000, "unit": "currency", "min": 1000, "max": 1500000, "step": 1000, "slider": True},
            {"id": "years", "label": "Tenure", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 5, "step": 1},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 7.4, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
        ],
        "related": ["scss-calculator", "post-office-td-rd-calculator", "nsc-calculator", "kvp-calculator"],
        "content": {
            "how_it_works": ["POMIS pays a fixed monthly income on the deposit for five years, with the principal returned at maturity.",
                             "The maximum deposit is ₹9 lakh for a single account and ₹15 lakh for a joint account."],
            "formula": "Monthly income = Deposit × rate ÷ 12",
            "how_to": ["Enter your deposit within the scheme limits.", "Use the fixed five-year tenure.", "Check the monthly and cumulative income."],
            "faq": [
                {"q": "What is the POMIS limit?", "a": "₹9 lakh for a single account and ₹15 lakh for a joint account (including the other holder's deposits)."},
                {"q": "Can I withdraw early?", "a": "Withdrawal before maturity attracts a penalty, and no interest is paid if closed within a year."},
            ],
        },
    },
    {
        "slug": "post-office-td-rd-calculator", "engine": "post-office-td-rd", "category": "govt-schemes",
        "title": "Post Office TD & RD Calculator",
        "h1": "Post Office TD & RD Calculator",
        "description": "Calculate maturity for a post-office Time Deposit or Recurring Deposit with quarterly compounding.",
        "keywords": "post office td calculator, post office rd calculator, time deposit, recurring deposit, small savings",
        "highlights": ["Time Deposit & Recurring Deposit modes", "Quarterly compounding", "Year-wise statement"],
        "inputs": [
            {"id": "mode", "label": "Deposit type", "type": "radio", "default": "td", "options": [{"value": "td", "label": "Time Deposit (TD)"}, {"value": "rd", "label": "Recurring Deposit (RD)"}]},
            {"id": "amount", "label": "Deposit / monthly amount", "type": "number", "default": 100000, "unit": "currency", "min": 100, "max": 10000000, "step": 1000, "slider": True},
            {"id": "years", "label": "Tenure", "type": "number", "default": 5, "unit": "years", "min": 1, "max": 5, "step": 1},
            {"id": "rate", "label": "Interest rate", "type": "number", "default": 7.5, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
        ],
        "related": ["nsc-calculator", "kvp-calculator", "pomis-calculator", "scss-calculator"],
        "content": {
            "how_it_works": ["Time Deposit accepts a lump sum for a fixed term; Recurring Deposit accepts equal monthly deposits.",
                             "Interest is compounded quarterly at the rate notified for the chosen tenure.",
                             "Current TD rates are about 6.9% (1 yr), 7.0% (2 yr), 7.1% (3 yr) and 7.5% (5 yr); RD is about 6.7%."],
            "formula": "TD: M = P × (1 + r/4)^(4n)   ·   RD: monthly deposits compounded quarterly",
            "how_to": ["Choose Time Deposit for a lump sum or Recurring Deposit for monthly savings.", "Enter the amount and tenure.", "Use the rate shown for your tenure."],
            "faq": [
                {"q": "What is the minimum deposit?", "a": "TD can be opened with as little as ₹1,000; RD needs a monthly deposit from ₹100."},
                {"q": "Can I withdraw early?", "a": "Premature withdrawal is allowed with a penalty of 1-2% on the applicable rate."},
            ],
        },
    },
    {
        "slug": "pmay-calculator", "engine": "pmay", "category": "govt-schemes",
        "title": "PMAY Calculator (Pradhan Mantri Awas Yojana)",
        "h1": "PMAY Calculator",
        "description": "Estimate the PMAY interest subsidy on your home loan for EWS/LIG, MIG-I and MIG-II income slabs.",
        "keywords": "pmay calculator, pradhan mantri awas yojana, home loan subsidy, clss, mig, lig",
        "highlights": ["Subsidy up to ₹2.67 lakh", "EWS/LIG, MIG-I & MIG-II slabs", "Income-based slab detection"],
        "inputs": [
            {"id": "annual_income", "label": "Annual household income", "type": "number", "default": 600000, "unit": "currency", "min": 0, "max": 3000000, "step": 50000, "slider": True},
            {"id": "loan_amount", "label": "Home loan amount", "type": "number", "default": 2000000, "unit": "currency", "min": 100000, "max": 10000000, "step": 100000, "slider": True},
        ],
        "related": ["government-scheme-eligibility-checker", "pm-insurance-calculator", "nps-calculator", "gratuity-calculator"],
        "content": {
            "how_it_works": ["PMAY's Credit Linked Subsidy Scheme gives an upfront interest subsidy on home loans to EWS/LIG, MIG-I and MIG-II households.",
                             "The subsidy rate and eligible loan cap depend on income: EWS/LIG 6.5% on ₹6 lakh, MIG-I 4% on ₹9 lakh and MIG-II 3% on ₹12 lakh.",
                             "The subsidy is the net present value of the interest saved and is credited to the loan account."],
            "formula": "Subsidy = maximum slab subsidy × (eligible loan ÷ slab cap)",
            "how_to": ["Enter your annual household income.", "Enter your proposed home loan amount.", "The slab and estimated subsidy are chosen automatically."],
            "faq": [
                {"q": "Who is eligible for PMAY?", "a": "Households without a pucca house, with income up to ₹18 lakh, buying or constructing their first home."},
                {"q": "What is the maximum subsidy?", "a": "About ₹2.67 lakh for EWS/LIG, ₹2.35 lakh for MIG-I and ₹2.30 lakh for MIG-II."},
            ],
        },
    },
    {
        "slug": "pm-insurance-calculator", "engine": "pm-insurance", "category": "govt-schemes",
        "title": "PM Insurance Calculator (PMJJBY & PMSBY)",
        "h1": "PMJJBY & PMSBY Calculator",
        "description": "Work out the premium and cover for the Pradhan Mantri Jeevan Jyoti Bima Yojana and Suraksha Bima Yojana.",
        "keywords": "pmjjby, pmsby, pm insurance calculator, 2 lakh insurance, 436, 20 rupees",
        "highlights": ["₹2 lakh life cover at ₹436/year", "₹2 lakh accident cover at ₹20/year", "Age-based eligibility"],
        "inputs": [
            {"id": "age", "label": "Age", "type": "number", "default": 30, "unit": "years", "min": 18, "max": 70, "step": 1, "slider": True},
            {"id": "members", "label": "Number of members", "type": "number", "default": 1, "unit": "members", "min": 1, "max": 20, "step": 1},
            {"id": "years", "label": "Years", "type": "number", "default": 1, "unit": "years", "min": 1, "max": 20, "step": 1},
        ],
        "related": ["pmay-calculator", "government-scheme-eligibility-checker", "nps-calculator", "gratuity-calculator"],
        "content": {
            "how_it_works": ["PMJJBY offers a life cover of ₹2 lakh for a yearly premium of ₹436, open to bank account holders aged 18-50.",
                             "PMSBY offers accidental death and disability cover of ₹2 lakh for ₹20 a year, for ages 18-70.",
                             "Both are auto-debited annually from the linked bank account."],
            "formula": "PMJJBY premium = ₹436 × members × years   ·   PMSBY premium = ₹20 × members × years",
            "how_to": ["Enter your age to check eligibility.", "Set the number of members to cover.", "Review the total premium and combined cover."],
            "faq": [
                {"q": "What is the cover under PMJJBY?", "a": "₹2 lakh is paid to the nominee on death from any cause; the premium is ₹436 a year."},
                {"q": "What does PMSBY cover?", "a": "₹2 lakh for accidental death or total disability and ₹1 lakh for partial disability, at ₹20 a year."},
            ],
        },
    },
    {
        "slug": "sukanya-vs-ppf-calculator", "engine": "sukanya-vs-ppf", "category": "govt-schemes",
        "title": "Sukanya Samriddhi vs PPF Calculator",
        "h1": "Sukanya Samriddhi vs PPF Calculator",
        "description": "Compare SSY at 8.2% over 21 years with PPF at 7.1% over 15 years for the same annual deposit.",
        "keywords": "sukanya vs ppf, ssy vs ppf, best small savings, 8.2% vs 7.1%, tax free",
        "highlights": ["Same deposit, two schemes", "SSY 21 years vs PPF 15 years", "Comparison chart & table"],
        "inputs": [
            {"id": "yearly_deposit", "label": "Yearly deposit", "type": "number", "default": 150000, "unit": "currency", "min": 500, "max": 150000, "step": 500, "slider": True},
            {"id": "ssy_rate", "label": "SSY rate", "type": "number", "default": 8.2, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
            {"id": "ppf_rate", "label": "PPF rate", "type": "number", "default": 7.1, "unit": "percent", "min": 1, "max": 12, "step": 0.1},
        ],
        "related": ["ssy-calculator", "ppf-calculator", "nsc-calculator", "government-scheme-eligibility-checker"],
        "content": {
            "how_it_works": ["Both schemes compound annually and are fully tax-free, but SSY pays a higher rate for a longer 21-year term while PPF matures in 15 years.",
                             "This calculator runs the same annual deposit through both and compares the maturity values."],
            "formula": "Balanceₙ = (Balanceₙ₋₁ + deposit) × (1 + r) for each scheme",
            "how_to": ["Enter the annual deposit you can afford.", "Keep the default current rates or test your own.", "Compare the maturity values and interest earned."],
            "faq": [
                {"q": "Which gives more, SSY or PPF?", "a": "SSY usually matures higher because of its higher rate and longer term, but it is only for a girl child below 10."},
                {"q": "Are both tax-free?", "a": "Yes, both enjoy exempt-exempt-exempt status, and deposits qualify under Section 80C."},
            ],
        },
    },
    {
        "slug": "8th-pay-commission-calculator", "engine": "eighth-pay-commission", "category": "govt-schemes",
        "title": "8th Pay Commission Calculator (Illustrative)",
        "h1": "8th Pay Commission Calculator",
        "description": "Project your revised basic pay under the 8th Pay Commission using illustrative fitment factors and compare scenarios.",
        "keywords": "8th pay commission calculator, fitment factor, pay revision, central government salary, illustrative",
        "highlights": ["Illustrative fitment factors", "Scenario comparison table", "Monthly and annual increase"],
        "inputs": [
            {"id": "current_basic", "label": "Current basic pay", "type": "number", "default": 45000, "unit": "currency", "min": 5000, "max": 500000, "step": 1000, "slider": True},
            {"id": "fitment", "label": "Fitment factor", "type": "number", "default": 1.92, "unit": "x", "min": 1, "max": 3, "step": 0.01, "slider": True},
            {"id": "da", "label": "DA merged before fitment", "type": "number", "default": 0, "unit": "percent", "min": 0, "max": 100, "step": 1},
        ],
        "related": ["da-arrears-calculator", "gratuity-calculator", "nps-calculator", "epf-calculator"],
        "content": {
            "how_it_works": ["A pay commission recommends a fitment factor that multiplies the existing basic pay (after merging DA) to arrive at the revised pay.",
                             "The 7th CPC used a fitment factor of 2.57. This calculator is illustrative and lets you test other factors such as 1.92, 2.0 or 2.28.",
                             "Actual recommendations will be notified by the government and may differ."],
            "formula": "Revised basic pay = Current basic pay × fitment factor",
            "how_to": ["Enter your current basic pay.", "Try illustrative fitment factors to see the range of outcomes.", "Add the DA percentage already merged into pay, if any."],
            "faq": [
                {"q": "Is this the official 8th CPC figure?", "a": "No — it is illustrative only. The 8th Pay Commission's recommendations will be notified separately."},
                {"q": "What fitment factor is expected?", "a": "Public estimates range widely (roughly 1.9 to 2.6); no official factor has been notified."},
            ],
        },
    },
    {
        "slug": "da-arrears-calculator", "engine": "da-arrears", "category": "govt-schemes",
        "title": "DA Arrears Calculator",
        "h1": "DA Arrears Calculator",
        "description": "Calculate dearness allowance arrears on basic pay for a given DA increase and number of months.",
        "keywords": "da arrears calculator, dearness allowance, 7th cpc da, salary arrears, government employee",
        "highlights": ["Month-wise arrears", "Works for any DA increase", "Simple basic-pay calculation"],
        "inputs": [
            {"id": "basic_pay", "label": "Basic pay", "type": "number", "default": 45000, "unit": "currency", "min": 5000, "max": 500000, "step": 1000, "slider": True},
            {"id": "da_increase", "label": "DA increase", "type": "number", "default": 4, "unit": "percent", "min": 0, "max": 50, "step": 1, "slider": True},
            {"id": "months", "label": "Arrears period", "type": "number", "default": 3, "unit": "months", "min": 1, "max": 36, "step": 1, "slider": True},
        ],
        "related": ["8th-pay-commission-calculator", "gratuity-calculator", "epf-calculator", "nps-calculator"],
        "content": {
            "how_it_works": ["Dearness Allowance is a percentage of basic pay revised twice a year. When a revision is notified late, the difference is paid as arrears.",
                             "Arrears for a period equal the DA amount per month multiplied by the number of months in that period."],
            "formula": "Arrears = Basic pay × DA% ÷ 100 × months",
            "how_to": ["Enter your basic pay.", "Enter the DA rate that was due for the period.", "Set the number of months of arrears."],
            "faq": [
                {"q": "Is DA arrears taxable?", "a": "Yes, DA arrears are taxed in the year they are paid, though relief under Section 89 may be available."},
                {"q": "How often is DA revised?", "a": "Normally twice a year, effective January and July, based on the All India Consumer Price Index."},
            ],
        },
    },
]
