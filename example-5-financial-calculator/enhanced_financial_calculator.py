#!/usr/bin/env python3
"""enhanced_financial_calculator.py - the only financial calculator.

Self-contained: 66 validated base tools + 3 Decimal-precise tools = 69 tools.
Strict JSON output (rejects NaN/Infinity). CLI: --list, --self-test, <tool> <json>.
"""
"""
financial_adaptor.py - Finance tool adaptor for the RSI / IBM Granite CPU plugin layer.

CPU only, standard library only.
  tool_schemas()            -> function-calling JSON for the LLM
  dispatch(name, arguments) -> {"ok": True, "result": ...} or {"ok": False, "error": ...}
Conventions: rates are decimals (0.10 = 10%); cash flows[0] is time 0 (usually negative);
bond coupon_rate and yield_rate are annual; freq = payments per year.
"""
import inspect
import json
import math
import sys
from decimal import Decimal, getcontext

REGISTRY = {}


def tool(name, description):
    def deco(fn):
        REGISTRY[name] = {"fn": fn, "description": description}
        return fn
    return deco


_JSON_TYPES = {float: "number", int: "integer", str: "string", bool: "boolean", list: "array", dict: "object"}


def tool_schemas():
    out = []
    for name, meta in REGISTRY.items():
        props, required = {}, []
        for p in inspect.signature(meta["fn"]).parameters.values():
            props[p.name] = {"type": _JSON_TYPES.get(p.annotation, "string")}
            if p.default is inspect.Parameter.empty:
                required.append(p.name)
        out.append({"name": name, "description": meta["description"],
                    "parameters": {"type": "object", "properties": props, "required": required}})
    return out


def _clean(v):
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    return v


# First dispatch cleaned up (using canonical dispatch below)


# ---------- internal helpers ----------
def _div(a, b, label):
    if b == 0:
        raise ZeroDivisionError(f"{label}: denominator is zero")
    return a / b


def _bisect(f, a, b, tol=1e-12):
    fa, fb = f(a), f(b)
    if fa == 0: return a
    if fb == 0: return b
    if fa * fb > 0:
        raise ValueError("no sign change in bracket")
    for _ in range(300):
        m = (a + b) / 2
        fm = f(m)
        if fm == 0 or (b - a) / 2 < tol:
            return m
        if fa * fm < 0:
            b = m
        else:
            a, fa = m, fm
    return (a + b) / 2


def _find_rate(f, lo=-0.99, hi=10.0, step=0.01):
    """Scan for the first sign change of f, then refine by bisection."""
    prev_r, prev_v = lo, f(lo)
    if prev_v == 0:
        return lo
    r = lo
    while r < hi:
        r = min(r + step, hi)
        v = f(r)
        if v == 0:
            return r
        if prev_v * v < 0:
            return _bisect(f, prev_r, r)
        prev_r, prev_v = r, v
    raise ValueError("no rate found between -99% and 1000%")


def _npv(rate, cfs):
    if rate <= -1:
        raise ValueError("rate must be greater than -100%")
    return sum(cf / (1 + rate) ** t for t, cf in enumerate(cfs))


def _periods(years, freq):
    if freq <= 0:
        raise ValueError("freq/payments_per_year must be positive")
    n = int(round(years * freq))
    if n <= 0:
        raise ValueError("years too short: need at least one full period")
    return n


def _payback(cfs):
    if not cfs:
        return None
    if cfs[0] >= 0:
        return 0.0
    cum = 0.0
    for t, cf in enumerate(cfs):
        prev = cum
        cum += cf
        if t > 0 and prev < 0 and cum >= 0 and cf > 0:
            return (t - 1) + (-prev) / cf
    return None


# ======================= TIME VALUE OF MONEY =======================
@tool("present_value", "Present value of a single future amount: fv / (1+rate)^periods.")
def present_value(future_value: float, rate: float, periods: float):
    if rate <= -1:
        raise ValueError("rate must be greater than -100%")
    return future_value / (1 + rate) ** periods


@tool("future_value", "Future value of a single amount today: pv * (1+rate)^periods.")
def future_value(present_value: float, rate: float, periods: float):
    if rate <= -1:
        raise ValueError("rate must be greater than -100%")
    return present_value * (1 + rate) ** periods


@tool("npv", "Net present value of cash flows (index 0 = today) at a discount rate.")
def npv(rate: float, cashflows: list):
    return _npv(rate, cashflows)


@tool("irr", "Internal rate of return: the rate where NPV is zero. Needs at least one negative and one positive cash flow. Returns the first root found.")
def irr(cashflows: list):
    cfs = [float(c) for c in cashflows]
    if not (any(c < 0 for c in cfs) and any(c > 0 for c in cfs)):
        raise ValueError("IRR needs at least one negative and one positive cash flow")
    return _find_rate(lambda r: _npv(r, cfs))


@tool("xirr", "IRR for cash flows on actual dates. days[i] = days since the first date (days[0] = 0), annual basis 365.")
def xirr(cashflows: list, days: list):
    if not cashflows or len(days) != len(cashflows):
        raise ValueError("days and cashflows must be non-empty and of equal length")
    cfs = [float(c) for c in cashflows]
    if not (any(c < 0 for c in cfs) and any(c > 0 for c in cfs)):
        raise ValueError("XIRR needs at least one negative and one positive cash flow")
    ds = [float(d) for d in days]
    if ds[0] != 0:
        raise ValueError("days[0] must be 0 (days are relative to the first date)")
    if any(d < 0 for d in ds):
        raise ValueError("days must be non-negative")
    if any(b <= a for a, b in zip(ds, ds[1:])):
        raise ValueError("days must be strictly increasing")
    return _find_rate(lambda r: sum(cf / (1 + r) ** (d / 365) for cf, d in zip(cfs, ds)))


@tool("mirr", "Modified IRR: negative flows discounted at finance_rate, positive flows compounded at reinvest_rate.")
def mirr(cashflows: list, finance_rate: float, reinvest_rate: float):
    if finance_rate <= -1 or reinvest_rate <= -1:
        raise ValueError("rates must be greater than -100%")
    n = len(cashflows) - 1
    pv_neg = sum(cf / (1 + finance_rate) ** t for t, cf in enumerate(cashflows) if cf < 0)
    fv_pos = sum(cf * (1 + reinvest_rate) ** (n - t) for t, cf in enumerate(cashflows) if cf > 0)
    if pv_neg == 0 or n <= 0:
        raise ValueError("MIRR needs negative outflows and at least 1 period")
    return (fv_pos / -pv_neg) ** (1 / n) - 1


@tool("payback_period", "Years until cumulative cash flow turns positive, with interpolation. Returns None if it never pays back.")
def payback_period(cashflows: list):
    p = _payback(cashflows)
    return {"payback_years": p, "note": None if p is not None else "never pays back"}


@tool("discounted_payback_period", "Years until cumulative discounted cash flow turns positive. Returns None if it never does.")
def discounted_payback_period(rate: float, cashflows: list):
    if rate <= -1:
        raise ValueError("rate must be greater than -100%")
    p = _payback([cf / (1 + rate) ** t for t, cf in enumerate(cashflows)])
    return {"discounted_payback_years": p, "note": None if p is not None else "never pays back"}


@tool("profitability_index", "PV of future inflows divided by the initial outlay. Above 1 means value creation.")
def profitability_index(rate: float, cashflows: list):
    if not cashflows or cashflows[0] >= 0:
        raise ValueError("cashflows[0] must be a negative initial outlay")
    if rate <= -1:
        raise ValueError("rate must be greater than -100%")
    pv_in = sum(cf / (1 + rate) ** t for t, cf in enumerate(cashflows) if t > 0)
    return _div(pv_in, -cashflows[0], "profitability index: initial outlay")


@tool("annuity_payment", "Level payment that repays a loan. annual_rate is nominal; payments_per_year default 12.")
def annuity_payment(principal: float, annual_rate: float, years: float, payments_per_year: int = 12):
    n = _periods(years, payments_per_year)
    r = annual_rate / payments_per_year
    if r <= -1:
        raise ValueError("annual_rate must be greater than -payments_per_year")
    if r == 0:
        return principal / n
    return principal * r / (1 - (1 + r) ** -n)


@tool("amortization_schedule", "Full loan schedule: period, payment, interest, principal, balance. Limited to 1200 rows.")
def amortization_schedule(principal: float, annual_rate: float, years: float, payments_per_year: int = 12):
    n = _periods(years, payments_per_year)
    if n > 1200:
        raise ValueError("schedule too long (max 1200 payments)")
    r = annual_rate / payments_per_year
    pmt = annuity_payment(principal, annual_rate, years, payments_per_year)
    bal, rows = principal, []
    for k in range(1, n + 1):
        interest = bal * r
        princ = bal if k == n else pmt - interest
        pay = princ + interest
        bal = 0.0 if k == n else bal - princ
        rows.append({"period": k, "payment": pay, "interest": interest, "principal": princ, "balance": bal})
    return rows


# ======================= COST OF CAPITAL & VALUATION =======================
@tool("capm", "Cost of equity by CAPM: risk_free + beta * market_premium.")
def capm(risk_free: float, beta: float, market_premium: float):
    return risk_free + beta * market_premium


@tool("wacc", "Weighted average cost of capital from equity value, debt value, costs and tax rate.")
def wacc(equity_value: float, debt_value: float, cost_of_equity: float, cost_of_debt: float, tax_rate: float):
    v = equity_value + debt_value
    if v == 0:
        raise ValueError("total capital (equity + debt) is zero")
    return equity_value / v * cost_of_equity + debt_value / v * cost_of_debt * (1 - tax_rate)


@tool("gordon_growth_value", "Stock value by Gordon growth model: next_dividend / (required_return - growth). Requires required_return > growth.")
def gordon_growth_value(next_dividend: float, required_return: float, growth: float):
    if required_return <= growth:
        raise ValueError("required_return must be greater than growth")
    return next_dividend / (required_return - growth)


@tool("dcf_valuation", "Discounted cash flow: explicit free cash flows for years 1..N plus terminal value (Gordon). Returns enterprise value, equity value and per-share value.")
def dcf_valuation(free_cash_flows: list, discount_rate: float, terminal_growth: float,
                  net_debt: float = 0.0, shares_outstanding: float = 1.0):
    if not free_cash_flows:
        raise ValueError("free_cash_flows must not be empty")
    if shares_outstanding == 0:
        raise ValueError("shares_outstanding must not be zero")
    if discount_rate <= terminal_growth:
        raise ValueError("discount_rate must be greater than terminal_growth")
    n = len(free_cash_flows)
    pv_explicit = sum(cf / (1 + discount_rate) ** t for t, cf in enumerate(free_cash_flows, 1))
    tv = free_cash_flows[-1] * (1 + terminal_growth) / (discount_rate - terminal_growth)
    pv_tv = tv / (1 + discount_rate) ** n
    ev = pv_explicit + pv_tv
    equity = ev - net_debt
    return {"pv_explicit_cash_flows": pv_explicit, "terminal_value": tv, "pv_terminal_value": pv_tv,
            "enterprise_value": ev, "equity_value": equity,
            "value_per_share": equity / shares_outstanding,
            "terminal_share_of_value": pv_tv / ev if ev else None}


# ======================= BONDS =======================
@tool("bond_price", "Price of a fixed-coupon bond from face, coupon_rate (annual), yield_rate (annual), years, freq (coupons per year, default 2).")
def bond_price(face: float, coupon_rate: float, yield_rate: float, years: float, freq: int = 2):
    n = _periods(years, freq)
    if yield_rate <= -freq:
        raise ValueError("yield_rate must be greater than -freq")
    c, y = face * coupon_rate / freq, yield_rate / freq
    return sum(c / (1 + y) ** k for k in range(1, n + 1)) + face / (1 + y) ** n


@tool("bond_yield_to_maturity", "Yield to maturity (annual) implied by a bond's market price.")
def bond_yield_to_maturity(price: float, face: float, coupon_rate: float, years: float, freq: int = 2):
    if price <= 0:
        raise ValueError("price must be positive")
    return _find_rate(lambda y: bond_price(face, coupon_rate, y, years, freq) - price)


@tool("current_yield", "Annual coupon income divided by market price.")
def current_yield(annual_coupon: float, price: float):
    return _div(annual_coupon, price, "current yield: price")


@tool("macaulay_duration", "Macaulay duration in years: weighted average time to receive the bond's cash flows.")
def macaulay_duration(face: float, coupon_rate: float, yield_rate: float, years: float, freq: int = 2):
    n = _periods(years, freq)
    c, y = face * coupon_rate / freq, yield_rate / freq
    price = bond_price(face, coupon_rate, yield_rate, years, freq)
    weighted = sum((k / freq) * c / (1 + y) ** k for k in range(1, n + 1))
    weighted += (n / freq) * face / (1 + y) ** n
    return _div(weighted, price, "duration: price")


@tool("modified_duration", "Modified duration: percent price change per 1 percentage point of yield (approx).")
def modified_duration(face: float, coupon_rate: float, yield_rate: float, years: float, freq: int = 2):
    return macaulay_duration(face, coupon_rate, yield_rate, years, freq) / (1 + yield_rate / freq)


@tool("bond_convexity", "Bond convexity in periods squared, scaled per the standard formula.")
def bond_convexity(face: float, coupon_rate: float, yield_rate: float, years: float, freq: int = 2):
    n = _periods(years, freq)
    c, y = face * coupon_rate / freq, yield_rate / freq
    cfs = [c] * n
    cfs[-1] += face
    price = bond_price(face, coupon_rate, yield_rate, years, freq)
    total = sum(cf * k * (k + 1) / (1 + y) ** (k + 2) for k, cf in enumerate(cfs, 1))
    return _div(total, price * freq ** 2, "convexity: price")


@tool("bond_price_change_estimate", "Estimated % price change for a yield change, using duration and convexity: -D*dy + 0.5*C*dy^2.")
def bond_price_change_estimate(modified_dur: float, convexity: float, yield_change: float):
    return -modified_dur * yield_change + 0.5 * convexity * yield_change ** 2


# ======================= RATIOS =======================
@tool("pe_ratio", "Price-to-earnings ratio: price per share / earnings per share.")
def pe_ratio(price: float, earnings_per_share: float):
    return _div(price, earnings_per_share, "P/E: earnings per share")


@tool("peg_ratio", "PEG ratio: P/E divided by annual earnings growth in percent.")
def peg_ratio(pe: float, growth_percent: float):
    return _div(pe, growth_percent, "PEG: growth")


@tool("pb_ratio", "Price-to-book ratio: price per share / book value per share.")
def pb_ratio(price_per_share: float, book_value_per_share: float):
    return _div(price_per_share, book_value_per_share, "P/B: book value")


@tool("ps_ratio", "Price-to-sales ratio: market capitalization / revenue.")
def ps_ratio(market_cap: float, revenue: float):
    return _div(market_cap, revenue, "P/S: revenue")


@tool("enterprise_value", "Enterprise value = market cap + debt + preferred + minority interest - cash.")
def enterprise_value(market_cap: float, total_debt: float, cash: float,
                     minority_interest: float = 0.0, preferred_stock: float = 0.0):
    return market_cap + total_debt + preferred_stock + minority_interest - cash


@tool("ev_to_ebitda", "Enterprise value divided by EBITDA.")
def ev_to_ebitda(enterprise_value: float, ebitda: float):
    return _div(enterprise_value, ebitda, "EV/EBITDA: EBITDA")


@tool("ev_to_revenue", "Enterprise value divided by revenue.")
def ev_to_revenue(enterprise_value: float, revenue: float):
    return _div(enterprise_value, revenue, "EV/Revenue")


@tool("ebitda", "EBITDA = operating income + depreciation and amortization.")
def ebitda(operating_income: float, depreciation_amortization: float):
    return operating_income + depreciation_amortization


@tool("eps", "Earnings per share = net income / shares outstanding.")
def eps(net_income: float, shares_outstanding: float):
    return _div(net_income, shares_outstanding, "EPS: shares")


@tool("roe", "Return on equity = net income / shareholders' equity.")
def roe(net_income: float, shareholders_equity: float):
    return _div(net_income, shareholders_equity, "ROE: equity")


@tool("roa", "Return on assets = net income / total assets.")
def roa(net_income: float, total_assets: float):
    return _div(net_income, total_assets, "ROA: assets")


@tool("roic", "Return on invested capital = EBIT x (1 - tax rate) / invested capital.")
def roic(ebit: float, tax_rate: float, invested_capital: float):
    return _div(ebit * (1 - tax_rate), invested_capital, "ROIC: invested capital")


@tool("gross_margin", "Gross margin = (revenue - cost of revenue) / revenue.")
def gross_margin(revenue: float, cost_of_revenue: float):
    return _div(revenue - cost_of_revenue, revenue, "gross margin: revenue")


@tool("operating_margin", "Operating margin = operating income / revenue.")
def operating_margin(operating_income: float, revenue: float):
    return _div(operating_income, revenue, "operating margin: revenue")


@tool("net_margin", "Net profit margin = net income / revenue.")
def net_margin(net_income: float, revenue: float):
    return _div(net_income, revenue, "net margin: revenue")


@tool("current_ratio", "Current ratio = current assets / current liabilities.")
def current_ratio(current_assets: float, current_liabilities: float):
    return _div(current_assets, current_liabilities, "current ratio: liabilities")


@tool("quick_ratio", "Quick ratio = (cash + marketable securities + receivables) / current liabilities.")
def quick_ratio(cash: float, receivables: float, marketable_securities: float, current_liabilities: float):
    return _div(cash + receivables + marketable_securities, current_liabilities, "quick ratio: liabilities")


@tool("debt_to_equity", "Debt-to-equity = total debt / shareholders' equity.")
def debt_to_equity(total_debt: float, shareholders_equity: float):
    return _div(total_debt, shareholders_equity, "D/E: equity")


@tool("interest_coverage", "Interest coverage = EBIT / interest expense.")
def interest_coverage(ebit: float, interest_expense: float):
    return _div(ebit, interest_expense, "interest coverage: interest")


@tool("dividend_yield", "Dividend yield = dividend per share / price per share.")
def dividend_yield(dividend_per_share: float, price_per_share: float):
    return _div(dividend_per_share, price_per_share, "dividend yield: price")


@tool("payout_ratio", "Payout ratio = dividends paid / net income.")
def payout_ratio(dividends_paid: float, net_income: float):
    return _div(dividends_paid, net_income, "payout: net income")


@tool("asset_turnover", "Asset turnover = revenue / total assets.")
def asset_turnover(revenue: float, total_assets: float):
    return _div(revenue, total_assets, "asset turnover: assets")


@tool("equity_multiplier", "Equity multiplier = total assets / shareholders' equity.")
def equity_multiplier(total_assets: float, shareholders_equity: float):
    return _div(total_assets, shareholders_equity, "equity multiplier: equity")


@tool("dupont_roe", "DuPont ROE = net margin x asset turnover x equity multiplier.")
def dupont_roe(net_margin_value: float, asset_turnover_value: float, equity_multiplier_value: float):
    return net_margin_value * asset_turnover_value * equity_multiplier_value


@tool("inventory_turnover", "Inventory turnover = cost of revenue / average inventory.")
def inventory_turnover(cost_of_revenue: float, average_inventory: float):
    return _div(cost_of_revenue, average_inventory, "inventory turnover: inventory")


@tool("days_sales_outstanding", "Days sales outstanding = receivables / revenue x days in period (default 365).")
def days_sales_outstanding(receivables: float, revenue: float, days: float = 365.0):
    return _div(receivables, revenue, "DSO: revenue") * days


# ======================= STARTUP & UNIT ECONOMICS =======================
@tool("simple_roi", "Return on investment = (final value - cost) / cost.")
def simple_roi(final_value: float, cost: float):
    return _div(final_value - cost, cost, "ROI: cost")


@tool("cagr", "Compound annual growth rate from begin_value to end_value over years.")
def cagr(begin_value: float, end_value: float, years: float):
    if begin_value <= 0 or end_value < 0 or years <= 0:
        raise ValueError("need begin_value > 0, end_value >= 0, years > 0")
    return (end_value / begin_value) ** (1 / years) - 1


@tool("monthly_burn_rate", "Average monthly cash burn between two cash balances.")
def monthly_burn_rate(cash_start: float, cash_end: float, months: float):
    return _div(cash_start - cash_end, months, "burn rate: months")


@tool("runway_months", "Months of cash left at the current monthly burn.")
def runway_months(cash: float, monthly_burn: float):
    return _div(cash, monthly_burn, "runway: burn")


@tool("customer_acquisition_cost", "CAC = sales and marketing spend / new customers acquired.")
def customer_acquisition_cost(marketing_spend: float, new_customers: float):
    return _div(marketing_spend, new_customers, "CAC: customers")


@tool("customer_lifetime_value", "LTV = monthly revenue per customer x gross margin / monthly churn rate.")
def customer_lifetime_value(monthly_revenue_per_customer: float, gross_margin_rate: float, monthly_churn: float):
    return _div(monthly_revenue_per_customer * gross_margin_rate, monthly_churn, "LTV: churn")


@tool("ltv_to_cac", "LTV / CAC ratio. Above 3 is commonly considered healthy.")
def ltv_to_cac(ltv: float, cac: float):
    return _div(ltv, cac, "LTV/CAC: CAC")


@tool("cac_payback_months", "Months to recover CAC from gross-margin revenue per customer.")
def cac_payback_months(cac: float, monthly_revenue_per_customer: float, gross_margin_rate: float):
    return _div(cac, monthly_revenue_per_customer * gross_margin_rate, "CAC payback: margin")


@tool("break_even_units", "Units to sell to cover fixed costs: fixed costs / (price - variable cost per unit).")
def break_even_units(fixed_costs: float, price_per_unit: float, variable_cost_per_unit: float):
    return _div(fixed_costs, price_per_unit - variable_cost_per_unit, "break-even: contribution margin")


@tool("startup_roi_projection", "Project an investment: NPV, IRR, payback and total return multiple from one upfront cost and yearly cash flows.")
def startup_roi_projection(initial_investment: float, annual_cash_flows: list, discount_rate: float = 0.10):
    cfs = [-initial_investment] + list(annual_cash_flows)
    try:
        rate = _find_rate(lambda r: _npv(r, cfs))
    except ValueError:
        rate = None
    p = _payback(cfs)
    return {"npv": _npv(discount_rate, cfs), "irr": rate, "payback_years": p,
            "total_return_multiple": _div(sum(annual_cash_flows), initial_investment, "investment")}


# ======================= M&A =======================
@tool("purchase_premium", "Takeover premium = offer price / unaffected share price - 1.")
def purchase_premium(offer_price: float, unaffected_price: float):
    return _div(offer_price, unaffected_price, "premium: unaffected price") - 1


@tool("exchange_ratio", "Stock deal exchange ratio: acquirer shares issued per target share = offer price / acquirer price.")
def exchange_ratio(offer_price: float, acquirer_price: float):
    return _div(offer_price, acquirer_price, "exchange ratio: acquirer price")


@tool("accretion_dilution", "EPS impact of a deal: standalone vs pro forma EPS, with synergies and after-tax financing cost. Positive change = accretive.")
def accretion_dilution(acquirer_net_income: float, acquirer_shares: float, target_net_income: float,
                       new_shares_issued: float, after_tax_synergies: float = 0.0,
                       after_tax_financing_cost: float = 0.0):
    standalone = _div(acquirer_net_income, acquirer_shares, "standalone EPS: shares")
    pro_forma_ni = acquirer_net_income + target_net_income + after_tax_synergies - after_tax_financing_cost
    pro_forma = _div(pro_forma_ni, acquirer_shares + new_shares_issued, "pro forma shares")
    if standalone <= 0:
        return {"standalone_eps": standalone, "pro_forma_eps": pro_forma,
                "change_percent": None, "verdict": "n/m"}
    change = pro_forma / standalone - 1
    return {"standalone_eps": standalone, "pro_forma_eps": pro_forma, "change_percent": change * 100,
            "verdict": "accretive" if change > 0 else ("dilutive" if change < 0 else "neutral")}


@tool("goodwill", "Goodwill created in an acquisition = purchase price - fair value of net identifiable assets.")
def goodwill(purchase_price: float, fair_value_net_assets: float):
    return purchase_price - fair_value_net_assets


@tool("transaction_value", "Total cost of a deal = equity purchase price + net debt assumed + transaction fees.")
def transaction_value(equity_purchase_price: float, net_debt_assumed: float, transaction_fees: float = 0.0):
    return equity_purchase_price + net_debt_assumed + transaction_fees


@tool("synergy_value", "Present value of after-tax synergies, growing at growth_rate, less one-off integration costs. years=0 means perpetual.")
def synergy_value(annual_after_tax_synergies: float, discount_rate: float, growth_rate: float = 0.0,
                  years: int = 0, integration_costs: float = 0.0):
    if discount_rate <= growth_rate:
        raise ValueError("discount_rate must be greater than growth_rate")
    s, r, g = annual_after_tax_synergies, discount_rate, growth_rate
    if years == 0:
        pv = s / (r - g)
    else:
        pv = s / (r - g) * (1 - ((1 + g) / (1 + r)) ** years)
    return pv - integration_costs


@tool("merger_arbitrage_spread", "Spread between deal price and current price as a % of current price. Wider spread = market sees more deal risk.")
def merger_arbitrage_spread(deal_price: float, current_price: float):
    return _div(deal_price - current_price, current_price, "spread: current price")


# ======================= FINANCIAL MODEL =======================
@tool("simple_financial_model", "Five-year-style projection: revenue growth, EBITDA margin, depreciation, capex, working capital, tax; returns a yearly free-cash-flow table plus DCF value.")
def simple_financial_model(base_revenue: float, growth_rate: float, ebitda_margin: float, tax_rate: float,
                           capex_percent: float, depreciation_percent: float, working_capital_percent: float,
                           years: int, discount_rate: float, terminal_growth: float,
                           net_debt: float = 0.0, shares_outstanding: float = 1.0):
    rows, rev, prev_nwc, fcfs = [], base_revenue, base_revenue * working_capital_percent, []
    for y in range(1, years + 1):
        rev = rev * (1 + growth_rate)
        ebitda_y = rev * ebitda_margin
        dep = rev * depreciation_percent
        ebit = ebitda_y - dep
        nopat = ebit * (1 - tax_rate)
        capex = rev * capex_percent
        nwc = rev * working_capital_percent
        delta_nwc = nwc - prev_nwc
        prev_nwc = nwc
        fcf = nopat + dep - capex - delta_nwc
        fcfs.append(fcf)
        rows.append({"year": y, "revenue": rev, "ebitda": ebitda_y, "ebit": ebit, "nopat": nopat,
                     "capex": capex, "change_in_working_capital": delta_nwc, "free_cash_flow": fcf})
    valuation = dcf_valuation(fcfs, discount_rate, terminal_growth, net_debt, shares_outstanding)
    return {"projection": rows, "valuation": valuation}


# ======================= CLI for quick checks =======================

# ================= merged build =================
from decimal import Decimal, InvalidOperation, getcontext
getcontext().prec = 34
register = tool
import sys

def _dec(value, label):
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a finite decimal number")
    if not d.is_finite():
        raise ValueError(f"{label} must be finite")
    return d


def _dec_list(values, label, minimum=1):
    if not isinstance(values, (list, tuple)) or len(values) < minimum:
        raise ValueError(f"{label} must be a list of at least {minimum} numbers")
    return [_dec(v, label) for v in values]


@register("npv_decimal", "Net present value with Decimal arithmetic. Returns an exact decimal string.")
def npv_decimal(rate: float, cashflows: list):
    r = _dec(rate, "rate")
    cfs = _dec_list(cashflows, "cashflows")
    if r <= -1:
        raise ValueError("rate must be greater than -1")
    total = sum(cf / ((1 + r) ** i) for i, cf in enumerate(cfs))
    return str(total)


@register("future_value_decimal", "Future value with Decimal arithmetic. Returns an exact decimal string.")
def future_value_decimal(present_value: float, rate: float, periods: float):
    pv = _dec(present_value, "present_value")
    r = _dec(rate, "rate")
    n = _dec(periods, "periods")
    return str(pv * ((1 + r) ** n))


@register("annuity_payment_decimal", "Level annuity payment with Decimal arithmetic. Returns an exact decimal string.")
def annuity_payment_decimal(principal: float, annual_rate: float, years: float,
                            payments_per_year: int = 12):
    p = _dec(principal, "principal")
    annual = _dec(annual_rate, "annual_rate")
    yrs = _dec(years, "years")
    ppy = int(payments_per_year)
    if ppy <= 0:
        raise ValueError("payments_per_year must be positive")
    n = yrs * ppy
    if n <= 0:
        raise ValueError("years must be positive")
    r = annual / ppy
    if r <= -1:
        raise ValueError("annual_rate must be greater than -payments_per_year")
    if r == 0:
        return str(p / n)
    return str(p * r / (1 - (1 + r) ** (-n)))


# ---------------------------------------------------------------------


def _strict_json(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("calculation produced a non-finite result")
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("calculation produced a non-finite result")
        return str(value)
    if isinstance(value, (list, tuple)):
        return [_strict_json(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _strict_json(v) for k, v in value.items()}
    raise ValueError(f"non-JSON result type: {type(value).__name__}")


def dispatch(name, arguments=None):
    arguments = {} if arguments is None else arguments
    if not isinstance(name, str):
        return {"ok": False, "error": "tool name must be a string"}
    if not isinstance(arguments, dict):
        return {"ok": False, "error": "tool arguments must be a JSON object"}
    if name not in REGISTRY:
        return {"ok": False, "error": "unknown tool: " + name}
    try:
        result = REGISTRY[name]["fn"](**arguments)
        return {"ok": True, "result": _strict_json(result)}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def tool_schemas():
    schemas = []
    for name, meta in REGISTRY.items():
        props, required = {}, []
        for p in inspect.signature(meta["fn"]).parameters.values():
            schema = {"type": _JSON_TYPES.get(p.annotation, "string")}
            if p.default is inspect.Parameter.empty:
                required.append(p.name)
            else:
                schema["default"] = p.default
            props[p.name] = schema
        schemas.append({"name": name, "description": meta["description"],
                        "parameters": {"type": "object", "properties": props,
                                       "required": required, "additionalProperties": False}})
    return schemas


SELF_TEST = [
    ("npv", {"rate": 0.1, "cashflows": [-100, 110]}, 0.0),
    ("irr", {"cashflows": [-100, 110]}, 0.1),
    ("bond_price", {"face": 100, "coupon_rate": 0.05, "yield_rate": 0.05, "years": 10, "freq": 2}, 100.0),
    ("wacc", {"equity_value": 600, "debt_value": 400, "cost_of_equity": 0.1,
              "cost_of_debt": 0.05, "tax_rate": 0.25}, 0.075),
    ("gordon_growth_value", {"next_dividend": 2, "required_return": 0.1, "growth": 0.05}, 40.0),
    ("pe_ratio", {"price": 100, "earnings_per_share": 0}, "error"),
    ("npv_decimal", {"rate": 0.1, "cashflows": [-100, 110]}, "0E-33"),
    ("annuity_payment_decimal", {"principal": 1000, "annual_rate": 0.0, "years": 10,
                                 "payments_per_year": 1}, "100"),
]


def self_test():
    bad = 0
    for tool, args, want in SELF_TEST:
        out = dispatch(tool, args)
        if want == "error":
            good = out.get("ok") is False
        elif not out.get("ok"):
            good = False
        elif isinstance(want, float):
            good = abs(out["result"] - want) <= 1e-9 * max(1, abs(want))
        elif isinstance(want, str) and tool.endswith("_decimal"):
            good = abs(Decimal(out["result"]) - Decimal(want)) <= Decimal("1e-20")
        else:
            good = out["result"] == want
        if not good:
            bad += 1
            print(f"FAIL {tool}{args}: {out}")
    print(f"enhanced_financial self-test: {len(SELF_TEST) - bad}/{len(SELF_TEST)} passed, {len(REGISTRY)} tools")
    return bad == 0


def main(argv):
    if "--list" in argv:
        print(json.dumps(sorted(REGISTRY), indent=2))
        return 0
    if "--self-test" in argv or len(argv) < 3:
        return 0 if self_test() else 1
    tool, payload = argv[1], argv[2]
    try:
        args = json.loads(payload)
    except json.JSONDecodeError as e:
        print(json.dumps({"ok": False, "error": f"invalid JSON: {e}"}))
        return 2
    print(json.dumps(dispatch(tool, args), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
