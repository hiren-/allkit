"""Reusable financial maths shared by calculators."""


def fv_lumpsum(principal, annual_rate, years):
    r = annual_rate / 100.0
    return principal * ((1 + r) ** years)


def fv_annuity(pmt, periodic_rate, periods, due=True):
    """Future value of a series of equal payments.

    periodic_rate is a fraction (e.g. 0.01 for 1% per period). due=True is annuity-due
    (payment at the start of each period), the SIP convention.
    """
    if periodic_rate == 0:
        fv = pmt * periods
    else:
        fv = pmt * (((1 + periodic_rate) ** periods - 1) / periodic_rate)
        if due:
            fv *= (1 + periodic_rate)
    return fv


def emi(principal, annual_rate, months):
    r = annual_rate / 100.0 / 12.0
    if r == 0:
        return principal / months if months else 0.0
    factor = (1 + r) ** months
    return principal * r * factor / (factor - 1)


def amortization(principal, annual_rate, months):
    """Return a list of dicts: {period, opening, payment, interest, principal, closing}."""
    r = annual_rate / 100.0 / 12.0
    pay = emi(principal, annual_rate, months)
    balance = principal
    rows = []
    for m in range(1, months + 1):
        interest = balance * r
        princ = pay - interest
        if m == months:
            princ = balance
            pay_m = princ + interest
        else:
            pay_m = pay
        closing = balance - princ
        rows.append({
            "period": m, "opening": balance, "payment": pay_m,
            "interest": interest, "principal": princ, "closing": max(closing, 0.0),
        })
        balance = closing
    return rows


def xirr(cashflows, guess=0.1):
    """cashflows: list of (date_ordinal, amount). Returns annualised rate or None."""
    if not cashflows:
        return None
    t0 = cashflows[0][0]

    def npv(rate):
        total = 0.0
        for d, amt in cashflows:
            years = (d - t0) / 365.0
            total += amt / ((1 + rate) ** years)
        return total

    lo, hi = -0.9999, 10.0
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if abs(f_mid) < 1e-7:
            return mid
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def real_value(nominal, inflation_rate, years):
    return nominal / ((1 + inflation_rate / 100.0) ** years)


def doubling_time(annual_rate):
    """Rule of 72 approximation, in years."""
    if annual_rate <= 0:
        return None
    return 72.0 / annual_rate


def future_cost(present_cost, inflation_rate, years):
    return present_cost * ((1 + inflation_rate / 100.0) ** years)
