"""Trading & Markets calculators: position sizing, risk, brokerage, F&O, options and levels."""
import math

from ..engine import format as f

CUR = "INR"
SQRT2 = math.sqrt(2.0)
SQRT2PI = math.sqrt(2.0 * math.pi)


# --------------------------------------------------------------------------- #
# Black-Scholes helpers
# --------------------------------------------------------------------------- #
def _npdf(x):
    return math.exp(-0.5 * x * x) / SQRT2PI


def _ncdf(x):
    return 0.5 * (1.0 + math.erf(x / SQRT2))


def _bs(spot, strike, rate, vol, years, kind="call"):
    """Full Black-Scholes greeks. ``vol`` and ``rate`` are decimals; ``years`` in years."""
    if spot <= 0 or strike <= 0 or years <= 0 or vol <= 0:
        return None
    srt = vol * math.sqrt(years)
    d1 = (math.log(spot / strike) + (rate + 0.5 * vol * vol) * years) / srt
    d2 = d1 - srt
    disc = math.exp(-rate * years)
    call = spot * _ncdf(d1) - strike * disc * _ncdf(d2)
    put = strike * disc * _ncdf(-d2) - spot * _ncdf(-d1)
    gamma = _npdf(d1) / (spot * srt)
    theta_base = -(spot * _npdf(d1) * vol) / (2.0 * math.sqrt(years))
    if kind == "call":
        delta = _ncdf(d1)
        theta = theta_base - rate * strike * disc * _ncdf(d2)
        rho = strike * years * disc * _ncdf(d2)
    else:
        delta = _ncdf(d1) - 1.0
        theta = theta_base + rate * strike * disc * _ncdf(-d2)
        rho = -strike * years * disc * _ncdf(-d2)
    return {
        "d1": d1, "d2": d2,
        "price": call if kind == "call" else put,
        "call": call, "put": put,
        "delta": delta, "gamma": gamma, "theta": theta, "vega": spot * _npdf(d1) * math.sqrt(years),
        "rho": rho,
    }


# --------------------------------------------------------------------------- #
# 1. position size
# --------------------------------------------------------------------------- #
def position_size(inputs, schema):
    capital = f.numval(inputs.get("capital"), 500000)
    risk_pct = f.numval(inputs.get("risk_pct"), 1)
    entry = f.numval(inputs.get("entry"), 1000)
    stop = f.numval(inputs.get("stop"), 980)
    target = f.numval(inputs.get("target"), 1060)

    risk_amount = capital * risk_pct / 100.0
    risk_per_share = abs(entry - stop)
    qty = int(math.floor(risk_amount / risk_per_share)) if risk_per_share > 0 else 0
    position_value = qty * entry
    actual_risk = qty * risk_per_share
    reward_per_share = abs(target - entry)
    potential_reward = qty * reward_per_share
    rr = (reward_per_share / risk_per_share) if risk_per_share > 0 else 0.0
    breakeven = (1.0 / (1.0 + rr) * 100.0) if rr > 0 else 0.0
    side = "Long" if entry >= stop else "Short"

    rows = [
        ["Capital", f.money(capital, 0, CUR)],
        ["Risk per trade ({})".format(f.num(risk_pct, 2) + "%"), f.money(risk_amount, 0, CUR)],
        ["Risk per share", f.money(risk_per_share, 2, CUR)],
        ["Position size", "{} shares".format(f.int_(qty))],
        ["Position value", f.money(position_value, 0, CUR)],
        ["Actual risk", f.money(actual_risk, 0, CUR)],
        ["Potential reward", f.money(potential_reward, 0, CUR)],
    ]
    return {
        "summary": f.summary("Position size", "{} shares".format(f.int_(qty)),
                             "risk {}".format(f.money(actual_risk, 0, CUR)), CUR, "text"),
        "cards": [
            f.card("Quantity", qty, "{} setup".format(side), CUR, "int"),
            f.card("Position value", position_value, "at entry {}".format(f.money(entry, 0, CUR)), CUR),
            f.card("Capital at risk", actual_risk, "{}% of capital".format(f.num(risk_pct, 2)), CUR),
            f.card("Potential reward", potential_reward, "at target {}".format(f.money(target, 0, CUR)), CUR),
            f.card("Risk-reward", f.ratio(rr), "break-even win {}%".format(f.num(breakeven, 1)), CUR, "text"),
        ],
        "tables": {"breakup": f.table(["Item", "Value"], rows, "Trade plan")},
        "exportTables": ["breakup"],
    }


# --------------------------------------------------------------------------- #
# 2. risk reward
# --------------------------------------------------------------------------- #
def risk_reward(inputs, schema):
    entry = f.numval(inputs.get("entry"), 1000)
    stop = f.numval(inputs.get("stop"), 980)
    target = f.numval(inputs.get("target"), 1060)
    qty = f.numval(inputs.get("qty"), 100)

    risk = abs(entry - stop)
    reward = abs(target - entry)
    rr = (reward / risk) if risk > 0 else 0.0
    risk_amount = risk * qty
    reward_amount = reward * qty
    breakeven = (risk / (risk + reward) * 100.0) if (risk + reward) > 0 else 0.0
    move_to_target = (reward / entry * 100.0) if entry else 0.0
    move_to_stop = (risk / entry * 100.0) if entry else 0.0

    rows = [
        ["Entry", f.money(entry, 2, CUR)],
        ["Stop loss", f.money(stop, 2, CUR)],
        ["Target", f.money(target, 2, CUR)],
        ["Risk / share", f.money(risk, 2, CUR)],
        ["Reward / share", f.money(reward, 2, CUR)],
        ["Risk-reward ratio", f.ratio(rr)],
        ["Break-even win rate", f.pct(breakeven, 1)],
    ]
    return {
        "summary": f.summary("Risk-reward ratio", f.ratio(rr),
                             "risking {} to make {}".format(f.money(risk_amount, 0, CUR), f.money(reward_amount, 0, CUR)),
                             CUR, "text"),
        "cards": [
            f.card("Risk ({} shares)".format(f.int_(qty)), risk_amount, "{}% adverse move".format(f.num(move_to_stop, 2)), CUR),
            f.card("Reward ({} shares)".format(f.int_(qty)), reward_amount, "{}% favourable move".format(f.num(move_to_target, 2)), CUR),
            f.card("Break-even win rate", f.pct(breakeven, 1), "to just break even", CUR, "text"),
        ],
        "stats": [
            f.stat("Risk per share", f.money(risk, 2, CUR)),
            f.stat("Reward per share", f.money(reward, 2, CUR)),
        ],
        "tables": {"plan": f.table(["Item", "Value"], rows, "Trade plan")},
        "exportTables": ["plan"],
    }


# --------------------------------------------------------------------------- #
# 3. drawdown recovery
# --------------------------------------------------------------------------- #
def drawdown_recovery(inputs, schema):
    dd = f.numval(inputs.get("drawdown"), 20)
    dd = f.clamp(dd, 0.0, 99.9)
    recovery = (1.0 / (1.0 - dd / 100.0) - 1.0) * 100.0 if dd < 100 else 0.0
    value_left = 100.0 * (1.0 - dd / 100.0)

    rows = []
    for p in [5, 10, 15, 20, 25, 30, 40, 50, 60, 75]:
        need = (1.0 / (1.0 - p / 100.0) - 1.0) * 100.0
        rows.append([f.pct(p, 0), f.money(100 - p, 0, CUR), f.pct(need, 1)])
    return {
        "summary": f.summary("Gain needed to recover", f.pct(recovery, 2),
                             "after a {} fall".format(f.pct(dd, 1)), CUR, "text"),
        "cards": [
            f.card("Drawdown", f.pct(dd, 1), "peak to trough", CUR, "text"),
            f.card("Recovery required", f.pct(recovery, 2), "on the lower value", CUR, "text"),
            f.card("Value left (per 100)", value_left, "of original capital", CUR, "num"),
        ],
        "tables": {"table": f.table(["Drawdown", "Value left (per 100)", "Gain to recover"], rows,
                                    "Recovery by drawdown")},
        "exportTables": ["table"],
    }


# --------------------------------------------------------------------------- #
# 4. averaging / pyramiding
# --------------------------------------------------------------------------- #
def averaging_pyramid(inputs, schema):
    tranches = []
    for i in (1, 2, 3):
        price = f.numval(inputs.get("price{}".format(i)), 0)
        qty = f.numval(inputs.get("qty{}".format(i)), 0)
        if qty > 0 and price > 0:
            tranches.append((price, qty))
    current = f.numval(inputs.get("current"), 0)

    total_qty = sum(q for _, q in tranches)
    invested = sum(p * q for p, q in tranches)
    avg = invested / total_qty if total_qty else 0.0

    rows = []
    run_qty = 0.0
    run_cost = 0.0
    for i, (p, q) in enumerate(tranches, start=1):
        run_qty += q
        run_cost += p * q
        rows.append([str(i), f.money(p, 2, CUR), f.int_(q), f.money(p * q, 0, CUR),
                     f.money(run_cost / run_qty if run_qty else 0, 2, CUR)])

    value = current * total_qty
    pnl = value - invested
    pnl_pct = (pnl / invested * 100.0) if invested else 0.0
    breakeven = avg

    cards = [
        f.card("Total quantity", total_qty, "across {} tranches".format(len(tranches)), CUR, "num"),
        f.card("Total invested", invested, "", CUR),
        f.card("Break-even price", breakeven, "average cost", CUR, "currency2"),
    ]
    if current > 0:
        cards.append(f.card("Unrealised P&L", pnl, "at {}".format(f.money(current, 2, CUR)), CUR))
        cards.append(f.card("Return", f.pct(pnl_pct, 2), "on invested capital", CUR, "text"))

    return {
        "summary": f.summary("Average cost", avg,
                             "{} shares for {}".format(f.int_(total_qty), f.money(invested, 0, CUR)), CUR, "currency2"),
        "cards": cards,
        "tables": {"tranches": f.table(["#", "Price", "Quantity", "Cost", "Running avg"], rows, "Averaging schedule")},
        "exportTables": ["tranches"],
    }


# --------------------------------------------------------------------------- #
# 5. Indian brokerage
# --------------------------------------------------------------------------- #
def _charges(buy_value, sell_value, trade_type):
    turnover = buy_value + sell_value
    intraday = trade_type == "intraday"
    # brokerage: discount-broker convention
    if intraday:
        brokerage = min(20.0, buy_value * 0.0003) + min(20.0, sell_value * 0.0003)
        stt = 0.00025 * sell_value
        stamp = 0.00003 * buy_value
    else:
        brokerage = 0.0
        stt = 0.001 * (buy_value + sell_value)
        stamp = 0.00015 * buy_value
    exchange = 0.0000297 * turnover          # NSE transaction charge
    sebi = 0.000001 * turnover               # ₹10 per crore
    gst = 0.18 * (brokerage + exchange + sebi)
    total = brokerage + stt + exchange + sebi + gst + stamp
    return {
        "brokerage": brokerage, "stt": stt, "exchange": exchange, "sebi": sebi,
        "gst": gst, "stamp": stamp, "total": total, "turnover": turnover,
        "stt_label": "0.025% (sell)" if intraday else "0.1% (buy & sell)",
    }


def indian_brokerage(inputs, schema):
    buy = f.numval(inputs.get("buy"), 1000)
    sell = f.numval(inputs.get("sell"), 1010)
    qty = f.numval(inputs.get("qty"), 100)
    trade_type = inputs.get("trade_type", "delivery")

    buy_value = buy * qty
    sell_value = sell * qty
    c = _charges(buy_value, sell_value, trade_type)
    gross = sell_value - buy_value
    net = gross - c["total"]
    net_pct = (net / buy_value * 100.0) if buy_value else 0.0
    breakeven = buy + c["total"] / qty if qty else buy

    rows = [
        ["Brokerage", f.money(c["brokerage"], 2, CUR)],
        ["STT ({})".format(c["stt_label"]), f.money(c["stt"], 2, CUR)],
        ["Exchange transaction charges", f.money(c["exchange"], 2, CUR)],
        ["SEBI turnover fee", f.money(c["sebi"], 2, CUR)],
        ["GST @ 18%", f.money(c["gst"], 2, CUR)],
        ["Stamp duty", f.money(c["stamp"], 2, CUR)],
        ["Total charges", f.money(c["total"], 2, CUR)],
    ]
    return {
        "summary": f.summary("Total charges", c["total"],
                             "{} order of {}".format(trade_type, f.money(c["turnover"], 0, CUR)), CUR, "currency2"),
        "cards": [
            f.card("Gross P&L", gross, "buy {} → sell {}".format(f.money(buy, 2, CUR), f.money(sell, 2, CUR)), CUR),
            f.card("Net P&L", net, "after all charges", CUR),
            f.card("Net return", f.pct(net_pct, 2), "on buy value", CUR, "text"),
            f.card("Break-even sell price", breakeven, "to recover costs", CUR, "currency2"),
        ],
        "tables": {"charges": f.table(["Charge", "Amount"], rows, "Charge break-up")},
        "exportTables": ["charges"],
    }


# --------------------------------------------------------------------------- #
# 6. F&O margin
# --------------------------------------------------------------------------- #
def fo_margin(inputs, schema):
    price = f.numval(inputs.get("price"), 22000)
    lot_size = f.numval(inputs.get("lot_size"), 50)
    lots = f.numval(inputs.get("lots"), 1)
    margin_pct = f.numval(inputs.get("margin_pct"), 12)

    qty = lot_size * lots
    notional = price * qty
    margin = notional * margin_pct / 100.0
    leverage = (notional / margin) if margin else 0.0

    rows = []
    for n in range(1, int(max(lots, 1)) + 1):
        exp = price * lot_size * n
        m = exp * margin_pct / 100.0
        rows.append([str(n), f.int_(lot_size), f.money(exp, 0, CUR), f.money(m, 0, CUR)])

    return {
        "summary": f.summary("Margin required", margin,
                             "for {} lot(s) of {}".format(f.int_(lots), f.money(price, 2, CUR)), CUR),
        "cards": [
            f.card("Contract value", notional, "{} × {} units".format(f.money(price, 2, CUR), f.int_(qty)), CUR),
            f.card("SPAN + exposure", f.pct(margin_pct, 2), "assumed margin rate", CUR, "text"),
            f.card("Margin blocked", margin, "cash required", CUR),
            f.card("Effective leverage", f.ratio(leverage), "notional ÷ margin", CUR, "text"),
        ],
        "tables": {"lots": f.table(["Lots", "Lot size", "Exposure", "Margin"], rows, "Margin by lots")},
        "exportTables": ["lots"],
    }


# --------------------------------------------------------------------------- #
# 7. MTF interest
# --------------------------------------------------------------------------- #
def mtf_interest(inputs, schema):
    amount = f.numval(inputs.get("amount"), 100000)
    rate = f.numval(inputs.get("rate"), 12)
    days = int(f.numval(inputs.get("days"), 30))
    compound = bool(inputs.get("compound", False))

    if compound:
        interest = amount * ((1 + rate / 100.0) ** (days / 365.0) - 1.0)
    else:
        interest = amount * rate / 100.0 * days / 365.0
    total = amount + interest
    daily = interest / days if days else 0.0

    rows = []
    for d in [1, 7, 10, 15, 30, 60, 90]:
        if compound:
            i = amount * ((1 + rate / 100.0) ** (d / 365.0) - 1.0)
        else:
            i = amount * rate / 100.0 * d / 365.0
        rows.append([str(d), f.money(i, 2, CUR), f.money(amount + i, 0, CUR)])

    return {
        "summary": f.summary("Interest payable", interest,
                             "{} for {} days at {}% p.a.".format("compound" if compound else "simple",
                                                                  f.int_(days), f.num(rate, 2)), CUR, "currency2"),
        "cards": [
            f.card("Funded amount", amount, "MTF position", CUR),
            f.card("Rate", f.pct(rate, 2), "per annum", CUR, "text"),
            f.card("Interest / day", daily, "approx.", CUR, "currency2"),
            f.card("Total repayment", total, "principal + interest", CUR),
        ],
        "tables": {"days": f.table(["Days", "Interest", "Total payable"], rows, "Interest by holding period")},
        "exportTables": ["days"],
    }


# --------------------------------------------------------------------------- #
# 8. option greeks
# --------------------------------------------------------------------------- #
def option_greeks(inputs, schema):
    spot = f.numval(inputs.get("spot"), 22000)
    strike = f.numval(inputs.get("strike"), 22000)
    rate = f.numval(inputs.get("rate"), 7)
    vol = f.numval(inputs.get("vol"), 20)
    days = f.numval(inputs.get("days"), 30)
    kind = inputs.get("kind", "call")

    years = days / 365.0
    r = rate / 100.0
    sigma = vol / 100.0
    g = _bs(spot, strike, r, sigma, years, kind)

    if not g:
        return {
            "summary": f.summary("Option Greeks", "—", "check spot, strike, volatility and days", CUR, "text"),
            "cards": [],
        }

    theta_day = g["theta"] / 365.0
    vega_pct = g["vega"] / 100.0
    rho_pct = g["rho"] / 100.0
    intrinsic = max(spot - strike, 0.0) if kind == "call" else max(strike - spot, 0.0)
    time_value = g["price"] - intrinsic

    rows = [
        ["Price", f.money(g["price"], 2, CUR)],
        ["Delta", f.num(g["delta"], 4)],
        ["Gamma", f.num(g["gamma"], 5)],
        ["Theta (per day)", f.money(theta_day, 2, CUR)],
        ["Vega (per 1% vol)", f.money(vega_pct, 2, CUR)],
        ["Rho (per 1% rate)", f.money(rho_pct, 2, CUR)],
        ["d1", f.num(g["d1"], 4)],
        ["d2", f.num(g["d2"], 4)],
    ]
    return {
        "summary": f.summary("{} price".format(kind.title()), g["price"],
                             "Black-Scholes · delta {}".format(f.num(g["delta"], 3)), CUR, "currency2"),
        "cards": [
            f.card("Delta", f.num(g["delta"], 4), "per {} move in spot".format(f.money(1, 0, CUR)), CUR, "text"),
            f.card("Gamma", f.num(g["gamma"], 5), "delta change per ₹1", CUR, "text"),
            f.card("Theta", theta_day, "value lost per day", CUR, "currency2"),
            f.card("Vega", vega_pct, "per 1% change in IV", CUR, "currency2"),
            f.card("Rho", rho_pct, "per 1% change in rate", CUR, "currency2"),
        ],
        "stats": [
            f.stat("Intrinsic value", f.money(intrinsic, 2, CUR)),
            f.stat("Time value", f.money(time_value, 2, CUR)),
        ],
        "tables": {"greeks": f.table(["Greek", "Value"], rows, "Greeks break-down")},
        "exportTables": ["greeks"],
    }


# --------------------------------------------------------------------------- #
# 9. implied volatility
# --------------------------------------------------------------------------- #
def implied_volatility(inputs, schema):
    spot = f.numval(inputs.get("spot"), 22000)
    strike = f.numval(inputs.get("strike"), 22000)
    rate = f.numval(inputs.get("rate"), 7)
    days = f.numval(inputs.get("days"), 30)
    market = f.numval(inputs.get("price"), 300)
    kind = inputs.get("kind", "call")

    years = days / 365.0
    r = rate / 100.0
    iv = None
    if years > 0 and spot > 0 and strike > 0 and market > 0:
        lo, hi = 0.0001, 5.0
        hi_price = _bs(spot, strike, r, hi, years, kind)
        if hi_price and hi_price["price"] >= market:
            for _ in range(200):
                mid = (lo + hi) / 2.0
                if _bs(spot, strike, r, mid, years, kind)["price"] < market:
                    lo = mid
                else:
                    hi = mid
            iv = (lo + hi) / 2.0

    if iv is None:
        return {
            "summary": f.summary("Implied volatility", "—", "no solution for this price", CUR, "text"),
            "cards": [],
        }

    g = _bs(spot, strike, r, iv, years, kind)
    intrinsic = max(spot - strike, 0.0) if kind == "call" else max(strike - spot, 0.0)
    rows = []
    for v in [iv * 0.5, iv * 0.75, iv, iv * 1.25, iv * 1.5]:
        p = _bs(spot, strike, r, v, years, kind)
        if p:
            rows.append([f.pct(v * 100, 2), f.money(p["price"], 2, CUR), f.num(p["delta"], 4)])

    return {
        "summary": f.summary("Implied volatility", f.pct(iv * 100, 2),
                             "market price {}".format(f.money(market, 2, CUR)), CUR, "text"),
        "cards": [
            f.card("Options price", market, "{} option".format(kind), CUR, "currency2"),
            f.card("Implied volatility", f.pct(iv * 100, 2), "annualised", CUR, "text"),
            f.card("Delta at IV", f.num(g["delta"], 4) if g else "—", "", CUR, "text"),
            f.card("Intrinsic value", intrinsic, "time value {}".format(f.money(g["price"] - intrinsic, 2, CUR)) if g else "", CUR, "currency2"),
        ],
        "tables": {"vol": f.table(["Volatility", "Price", "Delta"], rows, "Price sensitivity to volatility")},
        "exportTables": ["vol"],
    }


# --------------------------------------------------------------------------- #
# 10. pivot points
# --------------------------------------------------------------------------- #
def pivot_point(inputs, schema):
    high = f.numval(inputs.get("high"), 22500)
    low = f.numval(inputs.get("low"), 21800)
    close = f.numval(inputs.get("close"), 22200)
    rng = abs(high - low)

    p = (high + low + close) / 3.0
    r1 = 2 * p - low
    s1 = 2 * p - high
    r2 = p + rng
    s2 = p - rng
    r3 = high + 2 * (p - low)
    s3 = low - 2 * (high - p)

    rows = [
        ["R3", f.money(r3, 2, CUR)], ["R2", f.money(r2, 2, CUR)], ["R1", f.money(r1, 2, CUR)],
        ["Pivot (P)", f.money(p, 2, CUR)],
        ["S1", f.money(s1, 2, CUR)], ["S2", f.money(s2, 2, CUR)], ["S3", f.money(s3, 2, CUR)],
    ]
    return {
        "summary": f.summary("Classic pivot", p,
                             "from H {} / L {} / C {}".format(f.money(high, 0, CUR), f.money(low, 0, CUR), f.money(close, 0, CUR)),
                             CUR, "currency2"),
        "cards": [
            f.card("Resistance 1", r1, "first hurdle", CUR, "currency2"),
            f.card("Resistance 2", r2, "range target", CUR, "currency2"),
            f.card("Support 1", s1, "first cushion", CUR, "currency2"),
            f.card("Support 2", s2, "range target", CUR, "currency2"),
        ],
        "tables": {"levels": f.table(["Level", "Price"], rows, "Pivot levels")},
        "exportTables": ["levels"],
    }


# --------------------------------------------------------------------------- #
# 11. fibonacci retracement
# --------------------------------------------------------------------------- #
FIB_RATIOS = [
    (0.0, "0%"), (0.236, "23.6%"), (0.382, "38.2%"), (0.5, "50%"),
    (0.618, "61.8%"), (0.786, "78.6%"), (1.0, "100%"),
]


def fibonacci(inputs, schema):
    high = f.numval(inputs.get("high"), 22500)
    low = f.numval(inputs.get("low"), 21000)
    trend = inputs.get("trend", "up")
    rng = abs(high - low)

    rows = []
    for ratio, label in FIB_RATIOS:
        if trend == "down":
            level = low + rng * ratio
        else:
            level = high - rng * ratio
        rows.append([label, f.money(level, 2, CUR)])

    return {
        "summary": f.summary("Fibonacci retracement", "{} swing".format("down" if trend == "down" else "up"),
                             "H {} / L {} · range {}".format(f.money(high, 0, CUR), f.money(low, 0, CUR), f.money(rng, 0, CUR)),
                             CUR, "text"),
        "cards": [
            f.card("Swing high", high, "", CUR, "currency2"),
            f.card("Swing low", low, "", CUR, "currency2"),
            f.card("Range", rng, "", CUR, "currency2"),
            f.card("Golden ratio (61.8%)", high - rng * 0.618 if trend != "down" else low + rng * 0.618,
                   "key reversal zone", CUR, "currency2"),
        ],
        "tables": {"levels": f.table(["Retracement", "Price"], rows, "Fibonacci levels")},
        "exportTables": ["levels"],
    }


# --------------------------------------------------------------------------- #
# 12. CAGR
# --------------------------------------------------------------------------- #
def cagr(inputs, schema):
    begin = f.numval(inputs.get("begin"), 100000)
    end = f.numval(inputs.get("end"), 200000)
    years = f.numval(inputs.get("years"), 5)

    if begin > 0 and years > 0 and end > 0:
        c = (end / begin) ** (1.0 / years) - 1.0
    else:
        c = 0.0
    absolute = ((end - begin) / begin * 100.0) if begin else 0.0

    rows = []
    for y in range(0, int(years) + 1):
        v = begin * ((1 + c) ** y) if begin else 0.0
        rows.append([str(y), f.money(v, 0, CUR), f.money(v - begin, 0, CUR)])

    return {
        "summary": f.summary("CAGR", f.pct(c * 100.0, 2),
                             "{} → {} over {} years".format(f.short(begin, CUR), f.short(end, CUR), f.num(years, 1)),
                             CUR, "text"),
        "cards": [
            f.card("Beginning value", begin, "", CUR),
            f.card("Ending value", end, "", CUR),
            f.card("Absolute return", f.pct(absolute, 2), "simple growth", CUR, "text"),
            f.card("Annualised (CAGR)", f.pct(c * 100.0, 2), "compounded yearly", CUR, "text"),
            f.card("Multiple of money", f.ratio(end / begin if begin else 0), "", CUR, "text"),
        ],
        "chart": f.chart("line", ["Year {}".format(r[0]) for r in rows],
                         [{"label": "Value", "data": [round(begin * ((1 + c) ** i)) for i in range(len(rows))], "fill": True}],
                         True),
        "tables": {"year": f.table(["Year", "Value", "Gain"], rows, "Year-wise growth")},
        "exportTables": ["year"],
    }


# --------------------------------------------------------------------------- #
ENGINES = {
    "position-size": position_size,
    "risk-reward": risk_reward,
    "drawdown-recovery": drawdown_recovery,
    "averaging-pyramid": averaging_pyramid,
    "indian-brokerage": indian_brokerage,
    "fo-margin": fo_margin,
    "mtf-interest": mtf_interest,
    "option-greeks": option_greeks,
    "implied-volatility": implied_volatility,
    "pivot-point": pivot_point,
    "fibonacci": fibonacci,
    "cagr": cagr,
}


SCHEMAS = [
    {
        "slug": "position-size-calculator", "engine": "position-size", "category": "trading",
        "title": "Position Size Calculator",
        "h1": "Position Size Calculator",
        "description": "Work out how many shares to buy so that a single trade risks only a fixed percentage of your capital.",
        "keywords": "position size calculator, risk per trade, stop loss, share quantity, money management",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Risk-based share quantity", "Risk-reward and break-even win rate", "Works for long and short setups"],
        "inputs": [
            {"id": "capital", "label": "Trading capital", "type": "number", "default": 500000, "unit": "currency", "min": 10000, "max": 100000000, "step": 10000, "slider": True},
            {"id": "risk_pct", "label": "Risk per trade", "type": "number", "default": 1, "unit": "percent", "min": 0.1, "max": 10, "step": 0.1, "slider": True},
            {"id": "entry", "label": "Entry price", "type": "number", "default": 1000, "unit": "currency", "min": 1, "max": 1000000, "step": 1},
            {"id": "stop", "label": "Stop loss", "type": "number", "default": 980, "unit": "currency", "min": 0, "max": 1000000, "step": 1},
            {"id": "target", "label": "Target price", "type": "number", "default": 1060, "unit": "currency", "min": 0, "max": 1000000, "step": 1},
        ],
        "related": ["risk-reward-calculator", "drawdown-recovery-calculator", "indian-brokerage-calculator"],
        "content": {
            "how_it_works": [
                "The calculator first converts your risk tolerance into a rupee amount (capital × risk %).",
                "It then divides that amount by the per-share distance between your entry and stop loss to get the number of shares.",
            ],
            "formula": "Quantity = (Capital × Risk %) ÷ |Entry − Stop|\nRisk-reward = |Target − Entry| ÷ |Entry − Stop|",
            "how_to": [
                "Enter your total trading capital and the percentage you are willing to lose on one trade.",
                "Set your entry price and the stop loss where your idea is invalidated.",
                "Add a target to see the risk-reward ratio and the win rate you need to break even.",
            ],
            "faq": [
                {"q": "What risk per trade is sensible?", "a": "Most professionals risk 0.5%–2% of capital on a single trade. Newer traders should stay near the lower end."},
                {"q": "Why does position size shrink when the stop is far away?", "a": "A wider stop means more rupees lost per share, so fewer shares keep the total risk constant."},
            ],
        },
    },
    {
        "slug": "risk-reward-calculator", "engine": "risk-reward", "category": "trading",
        "title": "Risk-Reward Ratio Calculator",
        "h1": "Risk-Reward Calculator",
        "description": "Compare the risk and reward of a trade and find the win rate needed to break even.",
        "keywords": "risk reward calculator, risk reward ratio, break even win rate, trading",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Risk-reward ratio", "Break-even win rate", "Rupee risk and reward"],
        "inputs": [
            {"id": "entry", "label": "Entry price", "type": "number", "default": 1000, "unit": "currency", "min": 1, "max": 1000000, "step": 1},
            {"id": "stop", "label": "Stop loss", "type": "number", "default": 980, "unit": "currency", "min": 0, "max": 1000000, "step": 1},
            {"id": "target", "label": "Target price", "type": "number", "default": 1060, "unit": "currency", "min": 0, "max": 1000000, "step": 1},
            {"id": "qty", "label": "Quantity", "type": "number", "default": 100, "unit": "shares", "min": 1, "max": 1000000, "step": 1},
        ],
        "related": ["position-size-calculator", "drawdown-recovery-calculator"],
        "content": {
            "how_it_works": ["Risk is the distance from entry to stop; reward is the distance from entry to target. Dividing reward by risk gives the ratio."],
            "formula": "Risk-reward = |Target − Entry| ÷ |Entry − Stop|\nBreak-even win rate = Risk ÷ (Risk + Reward)",
            "how_to": ["Enter your entry, stop and target.", "Read the ratio: 1:2 means you aim to make twice what you risk.", "Check that your historical win rate is above the break-even rate."],
            "faq": [{"q": "Is a higher risk-reward always better?", "a": "Not by itself. A high ratio with a very low win rate can still lose money; the two must be read together."}],
        },
    },
    {
        "slug": "drawdown-recovery-calculator", "engine": "drawdown-recovery", "category": "trading",
        "title": "Drawdown Recovery Calculator",
        "h1": "Drawdown Recovery Calculator",
        "description": "See the percentage gain needed to recover from any drawdown in your portfolio.",
        "keywords": "drawdown calculator, recovery calculator, loss recovery, portfolio drawdown",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Gain needed to break even", "Recovery table for common drawdowns", "Highlights the maths of losses"],
        "inputs": [
            {"id": "drawdown", "label": "Drawdown", "type": "number", "default": 20, "unit": "percent", "min": 0, "max": 99, "step": 1, "slider": True},
        ],
        "related": ["position-size-calculator", "risk-reward-calculator", "cagr-calculator"],
        "content": {
            "how_it_works": ["A 20% fall leaves 80% of your capital, so recovering it needs a larger percentage gain than the loss itself."],
            "formula": "Recovery % = (1 ÷ (1 − Drawdown)) − 1",
            "how_to": ["Enter the peak-to-trough fall as a percentage.", "Read the larger gain required to return to your old high."],
            "faq": [{"q": "Why is recovery bigger than the loss?", "a": "The gain is earned on the smaller remaining capital, so it must be a larger percentage."}],
        },
    },
    {
        "slug": "averaging-pyramid-calculator", "engine": "averaging-pyramid", "category": "trading",
        "title": "Averaging & Pyramiding Calculator",
        "h1": "Average Cost Calculator",
        "description": "Find the weighted average cost of multiple buys and the price needed to break even.",
        "keywords": "averaging calculator, average cost, pyramiding, position averaging",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Weighted average cost", "Running average per tranche", "Break-even and unrealised P&L"],
        "inputs": [
            {"id": "price1", "label": "Tranche 1 price", "type": "number", "default": 100, "unit": "currency", "min": 0, "max": 1000000, "step": 0.5},
            {"id": "qty1", "label": "Tranche 1 quantity", "type": "number", "default": 100, "unit": "shares", "min": 0, "max": 1000000, "step": 1},
            {"id": "price2", "label": "Tranche 2 price", "type": "number", "default": 90, "unit": "currency", "min": 0, "max": 1000000, "step": 0.5},
            {"id": "qty2", "label": "Tranche 2 quantity", "type": "number", "default": 150, "unit": "shares", "min": 0, "max": 1000000, "step": 1},
            {"id": "price3", "label": "Tranche 3 price", "type": "number", "default": 80, "unit": "currency", "min": 0, "max": 1000000, "step": 0.5},
            {"id": "qty3", "label": "Tranche 3 quantity", "type": "number", "default": 200, "unit": "shares", "min": 0, "max": 1000000, "step": 1},
            {"id": "current", "label": "Current price (optional)", "type": "number", "default": 95, "unit": "currency", "min": 0, "max": 1000000, "step": 0.5},
        ],
        "related": ["position-size-calculator", "risk-reward-calculator", "cagr-calculator"],
        "content": {
            "how_it_works": ["Each buy is weighted by its quantity. The sum of cost divided by total quantity gives the average cost."],
            "formula": "Average cost = Σ(Price × Quantity) ÷ Σ(Quantity)",
            "how_to": ["Enter the price and quantity of each buy.", "The running average shows how each tranche moves your cost.", "Add a current price to see unrealised profit or loss."],
            "faq": [{"q": "Is averaging down always wise?", "a": "Only if the original thesis still holds. Averaging into a falling stock can concentrate risk."}],
        },
    },
    {
        "slug": "indian-brokerage-calculator", "engine": "indian-brokerage", "category": "trading",
        "title": "Indian Brokerage & Charges Calculator",
        "h1": "Brokerage Calculator (India)",
        "description": "Estimate brokerage, STT, exchange charges, GST, SEBI fee and stamp duty for delivery and intraday equity trades.",
        "keywords": "brokerage calculator, stt, stamp duty, exchange charges, intraday charges, delivery charges",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Delivery and intraday rates", "All statutory charges", "Net P&L and break-even price"],
        "inputs": [
            {"id": "buy", "label": "Buy price", "type": "number", "default": 1000, "unit": "currency", "min": 0, "max": 1000000, "step": 0.5},
            {"id": "sell", "label": "Sell price", "type": "number", "default": 1010, "unit": "currency", "min": 0, "max": 1000000, "step": 0.5},
            {"id": "qty", "label": "Quantity", "type": "number", "default": 100, "unit": "shares", "min": 1, "max": 1000000, "step": 1},
            {"id": "trade_type", "label": "Trade type", "type": "radio", "default": "delivery", "options": [{"value": "delivery", "label": "Delivery"}, {"value": "intraday", "label": "Intraday"}]},
        ],
        "related": ["position-size-calculator", "mtf-interest-calculator", "fo-margin-calculator"],
        "content": {
            "how_it_works": [
                "Equity trades attract several charges: brokerage, securities transaction tax (STT), exchange transaction charges, SEBI turnover fee, GST and stamp duty.",
                "Rates differ for delivery (investor) and intraday (speculative) trades, so switch the trade type to compare.",
            ],
            "formula": "Total = Brokerage + STT + Exchange + SEBI + GST (18%) + Stamp duty\nGST = 18% × (Brokerage + Exchange + SEBI)",
            "how_to": ["Enter buy and sell prices and quantity.", "Choose delivery or intraday.", "Read the total charges and the net profit after costs."],
            "faq": [
                {"q": "Who charges these fees?", "a": "Brokerage goes to your broker; STT, stamp duty, exchange charges and SEBI fees are statutory."},
                {"q": "Why is intraday STT lower?", "a": "Intraday STT is 0.025% on the sell side only; delivery STT is 0.1% on both buy and sell."},
            ],
        },
    },
    {
        "slug": "fo-margin-calculator", "engine": "fo-margin", "category": "trading",
        "title": "F&O Margin Calculator",
        "h1": "F&O Margin Calculator",
        "description": "Estimate the SPAN plus exposure margin and effective leverage for futures and options positions.",
        "keywords": "f&o margin calculator, span margin, exposure margin, futures leverage, options margin",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Contract value and exposure", "SPAN + exposure margin", "Effective leverage"],
        "inputs": [
            {"id": "price", "label": "Futures / premium price", "type": "number", "default": 22000, "unit": "currency", "min": 1, "max": 1000000, "step": 1, "slider": True},
            {"id": "lot_size", "label": "Lot size", "type": "number", "default": 50, "unit": "units", "min": 1, "max": 100000, "step": 1},
            {"id": "lots", "label": "Number of lots", "type": "number", "default": 1, "unit": "lots", "min": 1, "max": 100, "step": 1},
            {"id": "margin_pct", "label": "Margin rate (SPAN + exposure)", "type": "number", "default": 12, "unit": "percent", "min": 1, "max": 100, "step": 0.5, "slider": True},
        ],
        "related": ["indian-brokerage-calculator", "option-greeks-calculator", "mtf-interest-calculator"],
        "content": {
            "how_it_works": ["Exchanges collect a SPAN margin for daily price risk plus an exposure margin for extreme moves. Together they are a percentage of contract value."],
            "formula": "Contract value = Price × Lot size × Lots\nMargin = Contract value × Margin rate\nLeverage = Contract value ÷ Margin",
            "how_to": ["Enter the contract price, lot size and number of lots.", "Set the combined margin rate from your broker's margin file.", "Read the cash margin blocked and your effective leverage."],
            "faq": [{"q": "Why does margin change daily?", "a": "SPAN margin depends on volatility; the exchange recalculates it at least daily, so the requirement moves with the market."}],
        },
    },
    {
        "slug": "mtf-interest-calculator", "engine": "mtf-interest", "category": "trading",
        "title": "MTF Interest Calculator",
        "h1": "Margin Trading Facility (MTF) Interest Calculator",
        "description": "Calculate the interest on a margin trading facility position over any holding period.",
        "keywords": "mtf calculator, margin trading facility interest, funded position, brokerage interest",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Simple or compound interest", "Interest per day", "Holding-period table"],
        "inputs": [
            {"id": "amount", "label": "Funded amount", "type": "number", "default": 100000, "unit": "currency", "min": 1000, "max": 100000000, "step": 5000, "slider": True},
            {"id": "rate", "label": "Interest rate (p.a.)", "type": "number", "default": 12, "unit": "percent", "min": 1, "max": 36, "step": 0.5, "slider": True},
            {"id": "days", "label": "Holding period", "type": "number", "default": 30, "unit": "days", "min": 1, "max": 730, "step": 1, "slider": True},
            {"id": "compound", "label": "Compound the interest", "type": "checkbox", "default": False},
        ],
        "related": ["indian-brokerage-calculator", "fo-margin-calculator", "position-size-calculator"],
        "content": {
            "how_it_works": ["An MTF position is funded by your broker; interest accrues on the funded amount for as long as the position is held."],
            "formula": "Simple: Interest = Amount × Rate × Days ÷ 365\nCompound: Interest = Amount × ((1 + Rate)^(Days/365) − 1)",
            "how_to": ["Enter the amount your broker funded.", "Set the annual interest rate quoted by your broker.", "Enter how many days you plan to hold the position."],
            "faq": [{"q": "When is MTF interest charged?", "a": "Typically daily, on the outstanding funded amount, and collected when you close the position or at a monthly settlement."}],
        },
    },
    {
        "slug": "option-greeks-calculator", "engine": "option-greeks", "category": "trading",
        "title": "Option Greeks Calculator (Black-Scholes)",
        "h1": "Option Greeks Calculator",
        "description": "Compute Black-Scholes price, delta, gamma, theta, vega and rho for a call or put option.",
        "keywords": "option greeks calculator, black scholes, delta gamma theta vega rho, options pricing",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Full set of Greeks", "Call and put", "Intrinsic and time value"],
        "inputs": [
            {"id": "spot", "label": "Spot price", "type": "number", "default": 22000, "unit": "currency", "min": 1, "max": 10000000, "step": 10},
            {"id": "strike", "label": "Strike price", "type": "number", "default": 22000, "unit": "currency", "min": 1, "max": 10000000, "step": 10},
            {"id": "rate", "label": "Risk-free rate", "type": "number", "default": 7, "unit": "percent", "min": 0, "max": 20, "step": 0.25},
            {"id": "vol", "label": "Implied volatility", "type": "number", "default": 20, "unit": "percent", "min": 1, "max": 200, "step": 1, "slider": True},
            {"id": "days", "label": "Days to expiry", "type": "number", "default": 30, "unit": "days", "min": 1, "max": 730, "step": 1, "slider": True},
            {"id": "kind", "label": "Option type", "type": "radio", "default": "call", "options": [{"value": "call", "label": "Call"}, {"value": "put", "label": "Put"}]},
        ],
        "related": ["implied-volatility-calculator", "fo-margin-calculator", "risk-reward-calculator"],
        "content": {
            "how_it_works": [
                "The Black-Scholes model values an option from the spot price, strike, time to expiry, volatility and the risk-free rate.",
                "The Greeks measure how that value changes as each input moves: delta with spot, gamma with delta, theta with time, vega with volatility and rho with rates.",
            ],
            "formula": "d1 = [ln(S/K) + (r + σ²/2)T] ÷ (σ√T)\nd2 = d1 − σ√T\nCall = S·N(d1) − K·e^(−rT)·N(d2)",
            "how_to": ["Enter the spot and strike prices.", "Set the risk-free rate, implied volatility and days to expiry.", "Choose call or put and read the Greeks."],
            "faq": [
                {"q": "What does delta mean?", "a": "Delta is the change in option price for a ₹1 move in the underlying; 0.5 means about 50 paise per rupee."},
                {"q": "Why is theta negative for buyers?", "a": "Options lose time value as expiry approaches, which works against option buyers."},
            ],
        },
    },
    {
        "slug": "implied-volatility-calculator", "engine": "implied-volatility", "category": "trading",
        "title": "Implied Volatility Calculator",
        "h1": "Implied Volatility Calculator",
        "description": "Back out the implied volatility that makes the Black-Scholes price equal the market price.",
        "keywords": "implied volatility calculator, iv, black scholes, option pricing",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Solves volatility from market price", "Bisection method", "Price sensitivity table"],
        "inputs": [
            {"id": "spot", "label": "Spot price", "type": "number", "default": 22000, "unit": "currency", "min": 1, "max": 10000000, "step": 10},
            {"id": "strike", "label": "Strike price", "type": "number", "default": 22000, "unit": "currency", "min": 1, "max": 10000000, "step": 10},
            {"id": "rate", "label": "Risk-free rate", "type": "number", "default": 7, "unit": "percent", "min": 0, "max": 20, "step": 0.25},
            {"id": "days", "label": "Days to expiry", "type": "number", "default": 30, "unit": "days", "min": 1, "max": 730, "step": 1, "slider": True},
            {"id": "price", "label": "Market option price", "type": "number", "default": 300, "unit": "currency", "min": 0.05, "max": 1000000, "step": 1},
            {"id": "kind", "label": "Option type", "type": "radio", "default": "call", "options": [{"value": "call", "label": "Call"}, {"value": "put", "label": "Put"}]},
        ],
        "related": ["option-greeks-calculator", "fo-margin-calculator"],
        "content": {
            "how_it_works": ["Implied volatility is the volatility that makes the theoretical Black-Scholes price match the traded price. It is found by repeated bisection."],
            "formula": "Find σ such that BS(S, K, r, σ, T) = Market price",
            "how_to": ["Enter the spot, strike, rate and days to expiry.", "Type the option's traded price.", "Read the annualised implied volatility."],
            "faq": [{"q": "Why can IV rise without the market moving?", "a": "IV reflects expected future movement; uncertainty and event risk push it up even in a flat market."}],
        },
    },
    {
        "slug": "pivot-point-calculator", "engine": "pivot-point", "category": "trading",
        "title": "Pivot Point Calculator (Classic)",
        "h1": "Pivot Point Calculator",
        "description": "Calculate classic pivot points, three resistances and three supports from the previous day's high, low and close.",
        "keywords": "pivot point calculator, support resistance, classic pivot, day trading levels",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["Classic pivot formula", "R1–R3 and S1–S3", "Intraday support and resistance"],
        "inputs": [
            {"id": "high", "label": "Previous high", "type": "number", "default": 22500, "unit": "currency", "min": 1, "max": 1000000, "step": 1},
            {"id": "low", "label": "Previous low", "type": "number", "default": 21800, "unit": "currency", "min": 1, "max": 1000000, "step": 1},
            {"id": "close", "label": "Previous close", "type": "number", "default": 22200, "unit": "currency", "min": 1, "max": 1000000, "step": 1},
        ],
        "related": ["fibonacci-calculator", "position-size-calculator", "risk-reward-calculator"],
        "content": {
            "how_it_works": ["The classic pivot is the average of the previous session's high, low and close; the levels around it act as intraday support and resistance."],
            "formula": "P = (H + L + C) ÷ 3\nR1 = 2P − L, S1 = 2P − H\nR2 = P + (H − L), S2 = P − (H − L)",
            "how_to": ["Enter yesterday's high, low and close.", "Read the pivot and the three levels above and below.", "Use them to plan intraday entries and exits."],
            "faq": [{"q": "Which timeframe is used?", "a": "Classic pivots most commonly use the previous day's data, but the same formula works for weekly or monthly pivots."}],
        },
    },
    {
        "slug": "fibonacci-calculator", "engine": "fibonacci", "category": "trading",
        "title": "Fibonacci Retracement Calculator",
        "h1": "Fibonacci Retracement Calculator",
        "description": "Plot Fibonacci retracement levels between a swing high and low for either an up or down trend.",
        "keywords": "fibonacci calculator, retracement levels, golden ratio, support resistance",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["23.6% to 78.6% levels", "Up and down trends", "Golden-ratio zone"],
        "inputs": [
            {"id": "high", "label": "Swing high", "type": "number", "default": 22500, "unit": "currency", "min": 1, "max": 1000000, "step": 1},
            {"id": "low", "label": "Swing low", "type": "number", "default": 21000, "unit": "currency", "min": 1, "max": 1000000, "step": 1},
            {"id": "trend", "label": "Trend", "type": "radio", "default": "up", "options": [{"value": "up", "label": "Uptrend (retrace down)"}, {"value": "down", "label": "Downtrend (retrace up)"}]},
        ],
        "related": ["pivot-point-calculator", "risk-reward-calculator", "position-size-calculator"],
        "content": {
            "how_it_works": ["Fibonacci retracements divide the distance between a swing high and low by the key ratios to find likely pullback levels."],
            "formula": "Uptrend level = High − (High − Low) × Ratio\nDowntrend level = Low + (High − Low) × Ratio",
            "how_to": ["Enter the swing high and low.", "Choose the prevailing trend.", "Watch the 38.2%–61.8% zone for entries."],
            "faq": [{"q": "Why is 61.8% important?", "a": "It is the golden ratio; many traders treat the 61.8% level as the last defence of a trend."}],
        },
    },
    {
        "slug": "cagr-calculator", "engine": "cagr", "category": "trading",
        "title": "CAGR Calculator",
        "h1": "CAGR Calculator",
        "description": "Find compound annual growth rate from beginning value, ending value and holding period.",
        "keywords": "cagr calculator, compound annual growth rate, annualised return, investment growth",
        "reviewed_on": "1 Dec 2026",
        "highlights": ["CAGR in one step", "Absolute vs annualised return", "Year-wise growth table"],
        "inputs": [
            {"id": "begin", "label": "Beginning value", "type": "number", "default": 100000, "unit": "currency", "min": 1, "max": 100000000, "step": 1000, "slider": True},
            {"id": "end", "label": "Ending value", "type": "number", "default": 200000, "unit": "currency", "min": 1, "max": 100000000, "step": 1000, "slider": True},
            {"id": "years", "label": "Holding period", "type": "number", "default": 5, "unit": "years", "min": 0.5, "max": 50, "step": 0.5, "slider": True},
        ],
        "related": ["drawdown-recovery-calculator", "risk-reward-calculator", "position-size-calculator"],
        "content": {
            "how_it_works": ["CAGR is the single yearly rate at which the beginning value would grow to the ending value over the holding period."],
            "formula": "CAGR = (Ending ÷ Beginning)^(1 ÷ Years) − 1",
            "how_to": ["Enter the starting and ending values.", "Set the number of years (or a fraction).", "Compare CAGR across investments of different lengths."],
            "faq": [{"q": "How is CAGR different from absolute return?", "a": "Absolute return ignores time; CAGR spreads the total growth evenly across each year."}],
        },
    },
]
