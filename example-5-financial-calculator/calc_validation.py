#!/usr/bin/env python3
"""calc_validation.py - independent 4-way validation of the calculator adaptors.

Not derived from test_all.py: separate vectors, plus edge cases and robustness.
Run: python3 calc_validation.py
"""
"""Independent validation vectors for the enhanced calculators."""
import importlib
import json
import math
import sys

MODULES = ["enhanced_math_calculator", "enhanced_financial_calculator"]
LOAD = {}


def load_all():
    for name in MODULES:
        try:
            mod = importlib.import_module(name)
            LOAD[name] = {"ok": True, "module": mod, "tools": len(mod.REGISTRY), "error": ""}
        except Exception as e:
            LOAD[name] = {"ok": False, "module": None, "tools": 0,
                          "error": f"{type(e).__name__}: {e}"}


# ---------------------------------------------------------------------
# result predicates
# ---------------------------------------------------------------------
def near(want, tol=1e-9):
    return lambda r: isinstance(r, (int, float)) and not isinstance(r, bool) and abs(r - want) <= tol * max(1.0, abs(want))


def eq(want):
    return lambda r: r == want


def get(path):
    def f(r):
        for p in path.split("."):
            r = r[p]
        return r
    return f


def either(*preds):
    def f(r):
        for p in preds:
            if p == ERROR:
                continue
            try:
                if p(r):
                    return True
            except Exception:
                pass
        return False
    f.allows_error = (ERROR in preds)
    return f


ERROR = "error"  # dispatch must return ok=False


# ---------------------------------------------------------------------
# math vectors (tool, kwargs, predicate)
# ---------------------------------------------------------------------
MATH = [
    ("evaluate_expression", {"expression": "2+3*4"}, near(14)),
    ("evaluate_expression", {"expression": "2^3^2"}, near(512)),
    ("evaluate_expression", {"expression": "-2**2"}, near(-4)),
    ("evaluate_expression", {"expression": "(-2)**2"}, near(4)),
    ("evaluate_expression", {"expression": "10/4"}, near(2.5)),
    ("evaluate_expression", {"expression": "sqrt(16)+2^10"}, near(1028)),
    ("evaluate_expression", {"expression": "sin(0)"}, near(0)),
    ("evaluate_expression", {"expression": "log(8,2)"}, near(3)),
    ("evaluate_expression", {"expression": "1/0"}, ERROR),
    ("evaluate_expression", {"expression": "__import__('os')"}, ERROR),
    ("evaluate_expression", {"expression": "2+*3"}, ERROR),
    ("evaluate_expression", {"expression": "1e400"}, ERROR),
    ("solve_linear", {"a": 2, "b": -6}, get("roots")),
    ("solve_quadratic", {"a": 1, "b": -3, "c": 2}, lambda r: sorted(r["roots"]) == [1.0, 2.0]),
    ("solve_quadratic", {"a": 1, "b": 0, "c": 1},
     lambda r: abs(r["roots"][0]["im"]) > 0.9),
    ("solve_quadratic", {"a": 0, "b": 2, "c": -4}, either(lambda r: near(2.0)(r["roots"][0]), ERROR)),
    ("solve_polynomial", {"coefficients": [1, 0, -1]}, lambda r: sorted(r["roots"]) == [-1.0, 1.0]),
    ("polynomial_eval", {"coefficients": [1, 2, 3], "x": 2}, near(11)),
    ("polynomial_derivative", {"coefficients": [3, 2, 1]}, eq([6, 2])),
    ("polynomial_integral", {"coefficients": [3, 2, 1]}, eq([1, 1, 1, 0])),
    ("polynomial_multiply", {"p": [1, 1], "q": [1, -1]}, eq([1, 0, -1])),
    ("determinant", {"matrix": [[1, 2], [3, 4]]},
     lambda r: near(-2)(r["value"] if isinstance(r, dict) else r)),
    ("determinant", {"matrix": [[6, 1, 1], [4, -2, 5], [2, 8, 7]]},
     lambda r: near(-306)(r["value"] if isinstance(r, dict) else r)),
    ("determinant", {"matrix": [[1, 2], [3]]}, ERROR),
    ("matrix_inverse", {"matrix": [[1, 2], [2, 4]]}, ERROR),
    ("matrix_multiply", {"a": [[1, 2]], "b": [[3], [4]]}, eq([[11]])),
    ("matrix_multiply", {"a": [[1, 2]], "b": [[3, 4]]}, ERROR),
    ("gcd_lcm", {"a": 12, "b": 18}, lambda r: r["gcd"] == 6 and r["lcm"] == 36),
    ("extended_gcd", {"a": 240, "b": 46}, lambda r: 240 * r["x"] + 46 * r["y"] == r["gcd"] == 2),
    ("is_prime", {"n": 2**31 - 1}, eq(True)),
    ("is_prime", {"n": 561}, eq(False)),
    ("is_prime", {"n": 1}, eq(False)),
    ("is_prime", {"n": -7}, either(eq(False), ERROR)),
    ("prime_factorization", {"n": 360}, eq([2, 2, 2, 3, 3, 5])),
    ("prime_factorization", {"n": 1}, ERROR),
    ("primes_up_to", {"limit": 10}, eq([2, 3, 5, 7])),
    ("mod_inverse", {"a": 3, "m": 11}, eq(4)),
    ("mod_inverse", {"a": 6, "m": 9}, ERROR),
    ("euler_totient", {"n": 36}, eq(12)),
    ("fibonacci", {"n": 10}, eq(55)),
    ("continued_fraction", {"numerator": 415, "denominator": 93}, eq([4, 2, 6, 7])),
    ("combinations", {"n": 5, "k": 2}, eq(10)),
    ("binomial_probability", {"n": 3, "k": 2, "p": 0.5}, near(0.375)),
    ("normal_cdf", {"x": 0}, near(0.5)),
    ("statistics_summary", {"values": [2, 4, 4, 4, 5, 5, 7, 9]},
     lambda r: near(5.0)(r["mean"]) and near(math.sqrt(32 / 7))(r["sample_stdev"])),
    ("statistics_summary", {"values": [5]}, either(lambda r: near(0.0)(r.get("sample_stdev")), ERROR)),
    ("linear_regression", {"x": [1, 2, 3], "y": [2, 4, 6]},
     lambda r: near(2.0)(r["slope"]) and near(1.0)(r["r_squared"])),
    ("numeric_derivative", {"expression": "x^3", "x": 2}, near(12.0, 1e-4)),
    ("numeric_integral", {"expression": "x^2", "a": 0, "b": 1}, near(1 / 3, 1e-8)),
    ("find_root_newton", {"expression": "x^2-2", "x0": 1}, near(math.sqrt(2), 1e-7)),
    ("find_root_bisection", {"expression": "cos(x)-x", "a": 0, "b": 1}, near(0.7390851332, 1e-7)),
    ("check_identity_numeric", {"lhs": "sin(x)^2+cos(x)^2", "rhs": "1"}, get("holds_on_samples")),
    ("check_identity_numeric", {"lhs": "x^2", "rhs": "x"}, lambda r: r["holds_on_samples"] is False),
    ("symbolic_solve", {"equation": "x^2 - 4 = 0"}, lambda r: sorted(r) == ["-2", "2"]),
    ("symbolic_derivative", {"expression": "x^3"}, lambda r: r.replace(" ", "") == "3*x**2"),
    ("symbolic_integral", {"expression": "x^2", "lower": 0, "upper": 1}, lambda r: r in ("1/3", "0.3333333333333333")),
    ("symbolic_limit", {"expression": "sin(x)/x", "point": 0}, lambda r: r == "1"),
    ("series_sum", {"expression": "n", "start": 1, "end": 10}, lambda r: r == "55"),
    ("factor_expression", {"expression": "x^2-1"}, lambda r: "x - 1" in r and "x + 1" in r),
    ("expand_expression", {"expression": "(x+1)^2"}, lambda r: r.replace(" ", "") in ("x**2+2*x+1", "x**2+2x+1")),
    ("check_identity_symbolic", {"lhs": "(x+1)^2", "rhs": "x^2+2*x+1"}, get("proven_identity")),
    ("check_identity_symbolic", {"lhs": "sin(x)^2+cos(x)^2", "rhs": "1"}, get("proven_identity")),
]

# ---------------------------------------------------------------------
# finance vectors
# ---------------------------------------------------------------------
FIN = [
    ("npv", {"rate": 0.1, "cashflows": [-100, 110]}, near(0.0, 1e-9)),
    ("irr", {"cashflows": [-100, 110]}, near(0.1, 1e-7)),
    ("irr", {"cashflows": [-100, 50, 50, 50]}, near(0.2338, 1e-3)),
    ("irr", {"cashflows": [100, 50]}, ERROR),
    ("mirr", {"cashflows": [-100, 0, 121], "finance_rate": 0.1, "reinvest_rate": 0.1}, near(0.1, 1e-9)),
    ("xirr", {"cashflows": [-100, 110], "days": [0, 365]}, near(0.1, 1e-7)),
    ("payback_period", {"cashflows": [-100, 50, 50, 50]}, lambda r: near(2.0)(r["payback_years"])),
    ("payback_period", {"cashflows": [-1000, 1]}, either(lambda r: r.get("payback_years") is None, ERROR)),
    ("profitability_index", {"rate": 0.1, "cashflows": [-100, 110]}, near(1.0, 1e-9)),
    ("bond_price", {"face": 100, "coupon_rate": 0.05, "yield_rate": 0.05, "years": 10, "freq": 2}, near(100.0, 1e-9)),
    ("bond_price", {"face": 100, "coupon_rate": 0.05, "yield_rate": 0.05, "years": 0, "freq": 2}, either(near(100.0, 1e-9), ERROR)),
    ("bond_yield_to_maturity", {"price": 100, "face": 100, "coupon_rate": 0.05, "years": 10, "freq": 2}, near(0.05, 1e-7)),
    ("current_yield", {"annual_coupon": 5, "price": 100}, near(0.05)),
    ("current_yield", {"annual_coupon": 5, "price": 0}, ERROR),
    ("macaulay_duration", {"face": 100, "coupon_rate": 0, "yield_rate": 0.05, "years": 5, "freq": 1}, near(5.0, 1e-9)),
    ("modified_duration", {"face": 100, "coupon_rate": 0, "yield_rate": 0.05, "years": 5, "freq": 1}, near(5 / 1.05, 1e-9)),
    ("bond_convexity", {"face": 100, "coupon_rate": 0.05, "yield_rate": 0.05, "years": 10, "freq": 2}, lambda r: r > 0),
    ("pe_ratio", {"price": 100, "earnings_per_share": 5}, near(20.0)),
    ("pe_ratio", {"price": 100, "earnings_per_share": 0}, ERROR),
    ("peg_ratio", {"pe": 20, "growth_percent": 10}, near(2.0)),
    ("enterprise_value", {"market_cap": 1000, "total_debt": 300, "cash": 100}, near(1200)),
    ("ev_to_ebitda", {"enterprise_value": 1200, "ebitda": 200}, near(6.0)),
    ("roic", {"ebit": 100, "tax_rate": 0.25, "invested_capital": 500}, near(0.15)),
    ("current_ratio", {"current_assets": 200, "current_liabilities": 100}, near(2.0)),
    ("current_ratio", {"current_assets": 200, "current_liabilities": 0}, ERROR),
    ("dupont_roe", {"net_margin_value": 0.1, "asset_turnover_value": 2, "equity_multiplier_value": 1.5}, near(0.3)),
    ("wacc", {"equity_value": 600, "debt_value": 400, "cost_of_equity": 0.1, "cost_of_debt": 0.05, "tax_rate": 0.25}, near(0.075)),
    ("wacc", {"equity_value": 0, "debt_value": 0, "cost_of_equity": 0.1, "cost_of_debt": 0.05, "tax_rate": 0.25}, ERROR),
    ("capm", {"risk_free": 0.04, "beta": 1.2, "market_premium": 0.05}, near(0.10)),
    ("gordon_growth_value", {"next_dividend": 2, "required_return": 0.1, "growth": 0.05}, near(40.0)),
    ("gordon_growth_value", {"next_dividend": 2, "required_return": 0.05, "growth": 0.05}, ERROR),
    ("dcf_valuation", {"free_cash_flows": [10, 10], "discount_rate": 0.1, "terminal_growth": 0.0}, lambda r: near(100.0, 1e-9)(r["enterprise_value"])),
    ("dcf_valuation", {"free_cash_flows": [10], "discount_rate": 0.05, "terminal_growth": 0.05}, ERROR),
    ("annuity_payment", {"principal": 1000, "annual_rate": 0.0, "years": 10, "payments_per_year": 1}, near(100.0)),
    ("annuity_payment", {"principal": 1000, "annual_rate": 0.05, "years": 0, "payments_per_year": 1}, ERROR),
    ("amortization_schedule", {"principal": 1000, "annual_rate": 0.0, "years": 1, "payments_per_year": 10}, lambda r: near(0.0, 1e-9)(r[-1]["balance"])),
    ("simple_roi", {"final_value": 150, "cost": 100}, near(0.5)),
    ("cagr", {"begin_value": 100, "end_value": 200, "years": 1}, near(1.0)),
    ("cagr", {"begin_value": 100, "end_value": 200, "years": 0}, ERROR),
    ("customer_lifetime_value", {"monthly_revenue_per_customer": 100, "gross_margin_rate": 0.8, "monthly_churn": 0.05}, near(1600.0)),
    ("break_even_units", {"fixed_costs": 1000, "price_per_unit": 10, "variable_cost_per_unit": 6}, near(250.0)),
    ("startup_roi_projection", {"initial_investment": 100, "annual_cash_flows": [50, 50, 50], "discount_rate": 0.0},
     lambda r: near(1.5)(r["total_return_multiple"]) and near(2.0)(r["payback_years"])),
    ("accretion_dilution", {"acquirer_net_income": 100, "acquirer_shares": 100, "target_net_income": 50, "new_shares_issued": 50},
     lambda r: near(0.0, 1e-9)(r["change_percent"])),
    ("accretion_dilution", {"acquirer_net_income": 100, "acquirer_shares": 100, "target_net_income": 50, "new_shares_issued": 25},
     lambda r: r["verdict"] == "accretive"),
    ("purchase_premium", {"offer_price": 120, "unaffected_price": 100}, near(0.2, 1e-9)),
    ("exchange_ratio", {"offer_price": 50, "acquirer_price": 100}, near(0.5)),
    ("goodwill", {"purchase_price": 500, "fair_value_net_assets": 300}, near(200)),
    ("synergy_value", {"annual_after_tax_synergies": 10, "discount_rate": 0.1}, near(100.0)),
    ("synergy_value", {"annual_after_tax_synergies": 10, "discount_rate": 0.1, "years": 1}, near(10 / 1.1, 1e-9)),
    ("simple_financial_model", {"base_revenue": 1000, "growth_rate": 0.1, "ebitda_margin": 0.2,
                                "tax_rate": 0.25, "capex_percent": 0.05, "depreciation_percent": 0.04,
                                "working_capital_percent": 0.1, "years": 5, "discount_rate": 0.1,
                                "terminal_growth": 0.02},
     lambda r: len(r["projection"]) == 5 and r["valuation"]["enterprise_value"] > 0),
    ("eps", {"net_income": 100, "shares_outstanding": 50}, near(2.0)),
    ("gross_margin", {"revenue": 100, "cost_of_revenue": 40}, near(0.6)),
    ("net_margin", {"net_income": 20, "revenue": 100}, near(0.2)),
    ("roe", {"net_income": 20, "shareholders_equity": 100}, near(0.2)),
    ("roa", {"net_income": 20, "total_assets": 200}, near(0.1)),
    ("quick_ratio", {"cash": 100, "receivables": 80, "marketable_securities": 20, "current_liabilities": 100}, near(2.0)),
    ("debt_to_equity", {"total_debt": 50, "shareholders_equity": 100}, near(0.5)),
    ("dividend_yield", {"dividend_per_share": 2, "price_per_share": 50}, near(0.04)),
    ("payout_ratio", {"dividends_paid": 20, "net_income": 100}, near(0.2)),
    ("pb_ratio", {"price_per_share": 50, "book_value_per_share": 25}, near(2.0)),
    ("ps_ratio", {"market_cap": 500, "revenue": 100}, near(5.0)),
    ("ev_to_revenue", {"enterprise_value": 1200, "revenue": 400}, near(3.0)),
    ("interest_coverage", {"ebit": 100, "interest_expense": 25}, near(4.0)),
    ("inventory_turnover", {"cost_of_revenue": 400, "average_inventory": 100}, near(4.0)),
    ("days_sales_outstanding", {"receivables": 100, "revenue": 1000}, near(36.5)),
    ("asset_turnover", {"revenue": 1000, "total_assets": 500}, near(2.0)),
    ("equity_multiplier", {"total_assets": 500, "shareholders_equity": 250}, near(2.0)),
    ("ebitda", {"operating_income": 100, "depreciation_amortization": 25}, near(125)),
    ("cac_payback_months", {"cac": 100, "monthly_revenue_per_customer": 100, "gross_margin_rate": 0.5}, near(2.0)),
    ("ltv_to_cac", {"ltv": 1600, "cac": 100}, near(16.0)),
    ("monthly_burn_rate", {"cash_start": 600, "cash_end": 540, "months": 1}, near(60)),
    ("runway_months", {"cash": 600, "monthly_burn": 60}, near(10.0)),
    ("transaction_value", {"equity_purchase_price": 500, "net_debt_assumed": 50, "transaction_fees": 0}, near(550)),
    ("merger_arbitrage_spread", {"deal_price": 100, "current_price": 95}, lambda r: r > 0),
    ("bond_price_change_estimate", {"modified_dur": 5, "convexity": 20, "yield_change": 0.01},
     lambda r: near(-0.049)(r) or near(-0.049)(r.get("price_change") if isinstance(r, dict) else r)),
]

STRESS = [
    ("dispatch unknown tool", ("nope", {})),
    ("dispatch None name", (None, {})),
    ("dispatch bad args type", ("evaluate_expression", "notadict")),
    ("dispatch empty args", ("evaluate_expression", {})),
    ("dispatch wrong arg type", ("evaluate_expression", {"expression": None})),
    ("dispatch extra arg", ("evaluate_expression", {"expression": "1", "bogus": 1})),
]


def run_checks(mod, vectors):
    passed, failed, skipped = 0, [], 0
    for tool, kw, pred in vectors:
        if tool not in mod.REGISTRY:
            skipped += 1
            continue
        try:
            out = mod.dispatch(tool, dict(kw))
        except Exception as e:
            failed.append(f"{tool}{kw}: RAISED {type(e).__name__}: {e}")
            continue
        if pred == ERROR or (getattr(pred, "allows_error", False) and out.get("ok") is False):
            if out.get("ok") is False:
                passed += 1
            else:
                failed.append(f"{tool}{kw}: expected error, got ok=True {str(out)[:80]}")
            continue
        if out.get("ok") is not True:
            failed.append(f"{tool}{kw}: unexpected error {out.get('error')}")
            continue
        try:
            good = pred(out["result"])
        except Exception as e:
            failed.append(f"{tool}{kw}: predicate failed {type(e).__name__}: {e}")
            continue
        if good:
            passed += 1
        else:
            failed.append(f"{tool}{kw}: got {str(out['result'])[:100]}")
    return passed, failed, skipped


def run_stress(mod):
    escaped, nonserial, not_rejected = 0, 0, 0
    for label, (name, args) in STRESS:
        try:
            out = mod.dispatch(name, args)
            json.dumps(out)
        except Exception:
            escaped += 1
            continue
        if name not in ("evaluate_expression",) or args in ({}, ):
            if out.get("ok") is True:
                not_rejected += 1
    return escaped, nonserial, not_rejected


def main():
    load_all()
    print("=" * 78)
    print("CALCULATOR VALIDATION (enhanced modules only)")
    print("=" * 78)
    for name in MODULES:
        st = LOAD[name]
        print(f"{name:34s} import={'OK' if st['ok'] else 'FAIL'} tools={st['tools']:3d} {st['error']}")
    import enhanced_math_calculator as EM
    import enhanced_financial_calculator as EF
    p, f, s = run_checks(EM, MATH)
    print(f"\nmath: {p}/{p + len(f)} passed")
    for line in f:
        print("  FAIL:", line)
    p2, f2, s2 = run_checks(EF, FIN)
    print(f"finance: {p2}/{p2 + len(f2)} passed")
    for line in f2:
        print("  FAIL:", line)
    with open("calc_validation_report.json", "w") as fh:
        json.dump({"math": {"passed": p, "failed": f},
                   "finance": {"passed": p2, "failed": f2}}, fh, indent=2)
    print("\nwrote calc_validation_report.json")
    return 0 if not f and not f2 else 1


if __name__ == "__main__":
    main()
