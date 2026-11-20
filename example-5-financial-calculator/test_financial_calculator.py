"""Run: python -m unittest -v test_financial_calculator"""
import json, math, random, subprocess, sys, unittest
from decimal import Decimal
from pathlib import Path
import enhanced_financial_calculator as m

SCRIPT = Path(m.__file__).resolve()

class Base(unittest.TestCase):
    def ok(self, tool, **args):
        out = m.dispatch(tool, args)
        self.assertTrue(out.get("ok"), f"{tool} failed: {out}")
        json.dumps(out["result"], allow_nan=False)  # every success must be strict JSON
        return out["result"]
    def err(self, tool, **args):
        out = m.dispatch(tool, args)
        self.assertFalse(out.get("ok"), f"{tool} unexpectedly succeeded: {out}")
        self.assertIsInstance(out["error"], str)
        return out["error"]
    def almost(self, a, b, tol=1e-9):
        self.assertTrue(abs(a - b) <= tol * max(1.0, abs(b)), f"{a} != {b}")

# ---- golden values, hand/closed-form verified -------------------------------
GOLDEN = [
 ("present_value", {"future_value": 1000, "rate": 0.1, "periods": 2}, 826.4462809917355),
 ("future_value", {"present_value": 1000, "rate": 0.1, "periods": 2}, 1210.0),
 ("npv", {"rate": 0.1, "cashflows": [-100, 60, 60]}, 4.132231404958678),
 ("irr", {"cashflows": [-100, 110]}, 0.1),
 ("irr", {"cashflows": [-100, 0, 121]}, 0.1),
 ("xirr", {"cashflows": [-100, 110], "days": [0, 365]}, 0.1),
 ("mirr", {"cashflows": [-100, 60, 60], "finance_rate": 0.1, "reinvest_rate": 0.1}, 0.1224972160321824),
 ("profitability_index", {"rate": 0.1, "cashflows": [-100, 60, 60]}, 1.0413223140495868),
 ("annuity_payment", {"principal": 1000, "annual_rate": 0.12, "years": 1, "payments_per_year": 12}, 88.84878867834167),
 ("annuity_payment", {"principal": 1200, "annual_rate": 0.0, "years": 1, "payments_per_year": 12}, 100.0),
 ("capm", {"risk_free": 0.03, "beta": 1.2, "market_premium": 0.06}, 0.102),
 ("wacc", {"equity_value": 600, "debt_value": 400, "cost_of_equity": 0.1, "cost_of_debt": 0.05, "tax_rate": 0.25}, 0.075),
 ("gordon_growth_value", {"next_dividend": 2, "required_return": 0.1, "growth": 0.05}, 40.0),
 ("bond_price", {"face": 100, "coupon_rate": 0.05, "yield_rate": 0.05, "years": 10, "freq": 2}, 100.0),
 ("bond_price", {"face": 100, "coupon_rate": 0.0, "yield_rate": 0.05, "years": 10, "freq": 1}, 61.39132535407591),
 ("bond_price", {"face": 100, "coupon_rate": 0.06, "yield_rate": 0.05, "years": 10, "freq": 2}, 107.79458114282515),
 ("current_yield", {"annual_coupon": 5, "price": 95}, 0.05263157894736842),
 ("macaulay_duration", {"face": 100, "coupon_rate": 0.0, "yield_rate": 0.05, "years": 10, "freq": 2}, 10.0),
 ("modified_duration", {"face": 100, "coupon_rate": 0.0, "yield_rate": 0.05, "years": 10, "freq": 2}, 9.75609756097561),
 ("bond_convexity", {"face": 100, "coupon_rate": 0.0, "yield_rate": 0.05, "years": 10, "freq": 2}, 99.94051160023796),
 ("bond_price_change_estimate", {"modified_dur": 5, "convexity": 30, "yield_change": 0.01}, -0.0485),
 ("pe_ratio", {"price": 100, "earnings_per_share": 5}, 20),
 ("peg_ratio", {"pe": 20, "growth_percent": 10}, 2),
 ("pb_ratio", {"price_per_share": 50, "book_value_per_share": 25}, 2),
 ("ps_ratio", {"market_cap": 1000, "revenue": 500}, 2),
 ("enterprise_value", {"market_cap": 1000, "total_debt": 300, "cash": 100, "minority_interest": 50, "preferred_stock": 20}, 1270),
 ("ev_to_ebitda", {"enterprise_value": 1270, "ebitda": 127}, 10),
 ("ev_to_revenue", {"enterprise_value": 1270, "revenue": 635}, 2),
 ("ebitda", {"operating_income": 100, "depreciation_amortization": 20}, 120),
 ("eps", {"net_income": 100, "shares_outstanding": 50}, 2),
 ("roe", {"net_income": 100, "shareholders_equity": 500}, 0.2),
 ("roa", {"net_income": 100, "total_assets": 1000}, 0.1),
 ("roic", {"ebit": 100, "tax_rate": 0.25, "invested_capital": 500}, 0.15),
 ("gross_margin", {"revenue": 100, "cost_of_revenue": 60}, 0.4),
 ("operating_margin", {"operating_income": 20, "revenue": 100}, 0.2),
 ("net_margin", {"net_income": 10, "revenue": 100}, 0.1),
 ("current_ratio", {"current_assets": 200, "current_liabilities": 100}, 2),
 ("quick_ratio", {"cash": 50, "receivables": 30, "marketable_securities": 20, "current_liabilities": 100}, 1),
 ("debt_to_equity", {"total_debt": 300, "shareholders_equity": 600}, 0.5),
 ("interest_coverage", {"ebit": 100, "interest_expense": 20}, 5),
 ("dividend_yield", {"dividend_per_share": 2, "price_per_share": 100}, 0.02),
 ("payout_ratio", {"dividends_paid": 30, "net_income": 100}, 0.3),
 ("asset_turnover", {"revenue": 500, "total_assets": 1000}, 0.5),
 ("equity_multiplier", {"total_assets": 1000, "shareholders_equity": 500}, 2),
 ("dupont_roe", {"net_margin_value": 0.1, "asset_turnover_value": 0.5, "equity_multiplier_value": 2}, 0.1),
 ("inventory_turnover", {"cost_of_revenue": 600, "average_inventory": 100}, 6),
 ("days_sales_outstanding", {"receivables": 100, "revenue": 730}, 50),
 ("simple_roi", {"final_value": 150, "cost": 100}, 0.5),
 ("cagr", {"begin_value": 100, "end_value": 200, "years": 5}, 0.148698354997035),
 ("cagr", {"begin_value": 100, "end_value": 0, "years": 5}, -1.0),
 ("monthly_burn_rate", {"cash_start": 1000, "cash_end": 400, "months": 6}, 100),
 ("runway_months", {"cash": 600, "monthly_burn": 100}, 6),
 ("customer_acquisition_cost", {"marketing_spend": 1000, "new_customers": 10}, 100),
 ("customer_lifetime_value", {"monthly_revenue_per_customer": 50, "gross_margin_rate": 0.8, "monthly_churn": 0.05}, 800),
 ("ltv_to_cac", {"ltv": 800, "cac": 100}, 8),
 ("cac_payback_months", {"cac": 100, "monthly_revenue_per_customer": 50, "gross_margin_rate": 0.8}, 2.5),
 ("break_even_units", {"fixed_costs": 1000, "price_per_unit": 10, "variable_cost_per_unit": 6}, 250),
 ("purchase_premium", {"offer_price": 30, "unaffected_price": 25}, 0.2),
 ("exchange_ratio", {"offer_price": 30, "acquirer_price": 60}, 0.5),
 ("goodwill", {"purchase_price": 500, "fair_value_net_assets": 400}, 100),
 ("transaction_value", {"equity_purchase_price": 500, "net_debt_assumed": 100, "transaction_fees": 20}, 620),
 ("synergy_value", {"annual_after_tax_synergies": 10, "discount_rate": 0.1, "integration_costs": 5}, 95.0),
 ("synergy_value", {"annual_after_tax_synergies": 10, "discount_rate": 0.1, "years": 1}, 9.090909090909093),
 ("merger_arbitrage_spread", {"deal_price": 30, "current_price": 28}, 0.07142857142857142),
]

class TestGolden(Base):
    def test_golden_values(self):
        for tool, args, want in GOLDEN:
            with self.subTest(tool=tool, args=args):
                self.almost(self.ok(tool, **args), want)

class TestRegistry(Base):
    def test_69_tools_and_schemas(self):
        self.assertEqual(len(m.REGISTRY), 69)
        schemas = m.tool_schemas()
        self.assertEqual(len(schemas), 69)
        json.dumps(schemas)
        for s in schemas:
            p = s["parameters"]
            self.assertFalse(p["additionalProperties"])
            for r in p["required"]:
                self.assertIn(r, p["properties"])
            for v in p["properties"].values():
                self.assertIn(v["type"], {"number", "integer", "string", "boolean", "array", "object"})

class TestDictTools(Base):
    def test_payback(self):
        self.almost(self.ok("payback_period", cashflows=[-100, 50, 60])["payback_years"], 1.8333333333333333)
        out = self.ok("payback_period", cashflows=[-100, -10])
        self.assertIsNone(out["payback_years"]); self.assertIsNotNone(out["note"])
    def test_discounted_payback(self):
        self.almost(self.ok("discounted_payback_period", rate=0.1, cashflows=[-100, 60, 60])["discounted_payback_years"], 1.9166666666666667)
    def test_dcf(self):
        v = self.ok("dcf_valuation", free_cash_flows=[100], discount_rate=0.1, terminal_growth=0.05, net_debt=200, shares_outstanding=10)
        self.almost(v["terminal_value"], 2100); self.almost(v["enterprise_value"], 2000)
        self.almost(v["equity_value"], 1800); self.almost(v["value_per_share"], 180)
        self.almost(v["terminal_share_of_value"], 0.9545454545454545)
        self.almost(v["enterprise_value"], v["pv_explicit_cash_flows"] + v["pv_terminal_value"])
    def test_projection(self):
        p = self.ok("startup_roi_projection", initial_investment=100, annual_cash_flows=[60, 60], discount_rate=0.1)
        self.almost(p["npv"], 4.132231404958678)
        self.almost(p["irr"], 6 / (math.sqrt(69) - 3) - 1)   # closed form
        self.almost(p["payback_years"], 1.6666666666666665); self.almost(p["total_return_multiple"], 1.2)
    def test_accretion(self):
        n = self.ok("accretion_dilution", acquirer_net_income=100, acquirer_shares=100, target_net_income=50, new_shares_issued=50)
        self.assertEqual(n["verdict"], "neutral"); self.almost(n["change_percent"], 0)
        a = self.ok("accretion_dilution", acquirer_net_income=100, acquirer_shares=100, target_net_income=50, new_shares_issued=50, after_tax_synergies=15)
        self.assertEqual(a["verdict"], "accretive"); self.almost(a["change_percent"], 10)
        d = self.ok("accretion_dilution", acquirer_net_income=100, acquirer_shares=100, target_net_income=10, new_shares_issued=50)
        self.assertEqual(d["verdict"], "dilutive")
    def test_model(self):
        out = self.ok("simple_financial_model", base_revenue=1000, growth_rate=0.1, ebitda_margin=0.2, tax_rate=0.25,
                      capex_percent=0.05, depreciation_percent=0.03, working_capital_percent=0.1,
                      years=2, discount_rate=0.1, terminal_growth=0.03)
        rows = out["projection"]
        self.assertEqual(len(rows), 2)
        self.almost(rows[0]["free_cash_flow"], 108.25); self.almost(rows[1]["free_cash_flow"], 119.075)
        v = out["valuation"]
        self.almost(v["enterprise_value"], v["pv_explicit_cash_flows"] + v["pv_terminal_value"])
    def test_amortization(self):
        rows = self.ok("amortization_schedule", principal=1000, annual_rate=0.12, years=1, payments_per_year=12)
        self.assertEqual(len(rows), 12)
        self.almost(sum(r["principal"] for r in rows), 1000)
        self.almost(rows[-1]["balance"], 0); self.almost(rows[0]["interest"], 10)
        bal = 1000.0
        for r in rows:
            self.almost(r["interest"], bal * 0.01)
            self.almost(r["payment"], r["interest"] + r["principal"])
            bal -= r["principal"]
        z = self.ok("amortization_schedule", principal=1200, annual_rate=0.0, years=1, payments_per_year=12)
        for r in z: self.almost(r["payment"], 100)

class TestProperties(Base):
    def test_pv_fv_roundtrip(self):
        for r in (0.0, 0.05, 0.12):
            for n in (1, 5, 10):
                pv = self.ok("present_value", future_value=1234.5, rate=r, periods=n)
                self.almost(self.ok("future_value", present_value=pv, rate=r, periods=n), 1234.5)
    def test_npv_at_irr_is_zero(self):
        for cfs in ([-100, 110], [-100, 60, 60], [-50, 0, 0, 80]):
            r = self.ok("irr", cashflows=cfs)
            self.almost(self.ok("npv", rate=r, cashflows=cfs), 0, 1e-8)
    def test_ytm_roundtrip(self):
        for y in (0.02, 0.07, 0.15):
            p = self.ok("bond_price", face=100, coupon_rate=0.06, yield_rate=y, years=7, freq=2)
            self.almost(self.ok("bond_yield_to_maturity", price=p, face=100, coupon_rate=0.06, years=7, freq=2), y, 1e-8)
    def test_dupont_identity(self):
        nm = self.ok("net_margin", net_income=10, revenue=100)
        at = self.ok("asset_turnover", revenue=100, total_assets=200)
        em = self.ok("equity_multiplier", total_assets=200, shareholders_equity=50)
        self.almost(self.ok("dupont_roe", net_margin_value=nm, asset_turnover_value=at, equity_multiplier_value=em),
                    self.ok("roe", net_income=10, shareholders_equity=50))

class TestDecimal(Base):
    def test_exact_zero(self):
        self.assertEqual(Decimal(self.ok("npv_decimal", rate=0.1, cashflows=[-100, 110])), 0)  # float npv leaves residue
    def test_fv_exact(self):
        self.assertEqual(Decimal(self.ok("future_value_decimal", present_value=1000, rate=0.1, periods=2)), Decimal("1210"))
    def test_zero_rate(self):
        self.assertEqual(Decimal(self.ok("annuity_payment_decimal", principal=1000, annual_rate=0.0, years=10, payments_per_year=1)), 100)
    def test_matches_float(self):
        d = Decimal(self.ok("annuity_payment_decimal", principal=1000, annual_rate=0.12, years=1, payments_per_year=12))
        f = self.ok("annuity_payment", principal=1000, annual_rate=0.12, years=1, payments_per_year=12)
        self.almost(float(d), f)
        rng = random.Random(7)
        for _ in range(25):
            r, cfs = rng.uniform(0, 0.3), [rng.uniform(-100, 100) for _ in range(5)]
            self.almost(float(Decimal(self.ok("npv_decimal", rate=r, cashflows=cfs))), self.ok("npv", rate=r, cashflows=cfs))

class TestErrorContracts(Base):
    def test_dispatch_contract(self):
        self.assertFalse(m.dispatch("nope")["ok"])
        self.assertFalse(m.dispatch(123)["ok"])
        self.assertFalse(m.dispatch("npv", [])["ok"])
        self.assertFalse(m.dispatch("npv", {"rate": 0.1})["ok"])                      # missing arg
        self.assertFalse(m.dispatch("npv", {"rate": 0.1, "cashflows": [], "x": 1})["ok"])  # extra arg
    def test_domain_errors(self):
        cases = [
            ("pe_ratio", {"price": 100, "earnings_per_share": 0}),
            ("runway_months", {"cash": 100, "monthly_burn": 0}),
            ("break_even_units", {"fixed_costs": 100, "price_per_unit": 5, "variable_cost_per_unit": 5}),
            ("npv", {"rate": -1, "cashflows": [-100, 110]}),
            ("irr", {"cashflows": [100, 110]}),
            ("gordon_growth_value", {"next_dividend": 2, "required_return": 0.05, "growth": 0.05}),
            ("dcf_valuation", {"free_cash_flows": [100], "discount_rate": 0.05, "terminal_growth": 0.05}),
            ("synergy_value", {"annual_after_tax_synergies": 10, "discount_rate": 0.05, "growth_rate": 0.05}),
            ("npv", {"rate": float("nan"), "cashflows": [-100, 110]}),
            ("future_value", {"present_value": 1e308, "rate": 10.0, "periods": 2}),   # inf result rejected
            ("npv_decimal", {"rate": "abc", "cashflows": [1]}),
            ("npv_decimal", {"rate": 0.1, "cashflows": "nope"}),
            ("future_value_decimal", {"present_value": float("nan"), "rate": 0.1, "periods": 2}),
            ("annuity_payment_decimal", {"principal": 1000, "annual_rate": 0.1, "years": 1, "payments_per_year": 0}),
            ("amortization_schedule", {"principal": 1000, "annual_rate": 0.1, "years": 200}),
        ]
        for tool, args in cases:
            with self.subTest(tool=tool): self.err(tool, **args)

class TestAuditRegressions(Base):
    """Each maps to a finding; these FAIL on the unpatched build."""
    def test_R2_ytm_negative_yield(self):
        self.almost(self.ok("bond_yield_to_maturity", price=100 / 0.99**5, face=100, coupon_rate=0.0, years=5, freq=1), -0.01, 1e-8)
    def test_R2_ytm_high_yield(self):
        self.almost(self.ok("bond_yield_to_maturity", price=6.4, face=100, coupon_rate=0.0, years=3, freq=1), 1.5, 1e-8)
    def test_R2_ytm_zero_yield(self):
        self.almost(self.ok("bond_yield_to_maturity", price=100, face=100, coupon_rate=0.0, years=5, freq=1), 0.0, 1e-8)
    def test_R3_complex_never_escapes(self):
        self.err("cagr", begin_value=-100, end_value=50, years=3)
        with self.assertRaises(ValueError): m._strict_json(1 + 2j)
    def test_R4_decimal_rate_domain(self):
        self.err("npv_decimal", rate=-2, cashflows=[-100, 110])
    def test_R5_payback_nonnegative_start(self):
        self.assertEqual(self.ok("payback_period", cashflows=[100, -10, 20])["payback_years"], 0.0)
    def test_R6_bisect_endpoint_root(self):
        self.almost(m._bisect(lambda x: x - 0.25, 0.25, 1.0), 0.25)
    def test_R7_xirr_empty(self):
        self.err("xirr", cashflows=[], days=[])
    def test_R7b_xirr_bad_days(self):
        self.err("xirr", cashflows=[-100, 110], days=[1, 0])
        self.err("xirr", cashflows=[-100, 110], days=[-1, 0])
    def test_R8b_annuity_rate_domain(self):
        self.err("annuity_payment", principal=1000, annual_rate=-1, years=1, payments_per_year=1)
    def test_R8_period_validation(self):
        self.err("annuity_payment", principal=1000, annual_rate=0.1, years=0)
        self.err("bond_price", face=100, coupon_rate=0.05, yield_rate=0.05, years=0)
        self.err("annuity_payment", principal=1000, annual_rate=0.1, years=1, payments_per_year=0)
    def test_R9_dcf_guards(self):
        self.err("dcf_valuation", free_cash_flows=[], discount_rate=0.1, terminal_growth=0.03)
        self.err("dcf_valuation", free_cash_flows=[100], discount_rate=0.1, terminal_growth=0.03, shares_outstanding=0)
    def test_R10_pi_requires_outlay(self):
        self.err("profitability_index", rate=0.1, cashflows=[100, 50])
    def test_R11_accretion_negative_base(self):
        out = self.ok("accretion_dilution", acquirer_net_income=-100, acquirer_shares=100, target_net_income=50, new_shares_issued=0)
        self.assertEqual(out["verdict"], "n/m")

class TestCLI_R1(Base):
    """All of these crash with NameError on the unpatched build (missing import json)."""
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60)
    def test_list(self):
        p = self.run_cli("--list")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(json.loads(p.stdout)), 69)
    def test_self_test(self):
        p = self.run_cli("--self-test")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("69 tools", p.stdout)
    def test_tool_call(self):
        p = self.run_cli("npv", '{"rate": 0.1, "cashflows": [-100, 110]}')
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertTrue(out["ok"]); self.almost(out["result"], 0)
    def test_bad_json_exit_2(self):
        self.assertEqual(self.run_cli("npv", "{bad").returncode, 2)
    def test_unknown_tool(self):
        self.assertFalse(json.loads(self.run_cli("nope", "{}").stdout)["ok"])

class TestFuzz(Base):
    def test_all_69_tools_never_crash_and_stay_strict_json(self):
        rng = random.Random(0)
        def num(): return rng.choice([0.0, -1.0, 0.1, 100.0, -100.0, 1e6, rng.uniform(-50, 50)])
        def val(t):
            if t == "number": return num()
            if t == "integer": return rng.choice([0, 1, 2, 12, 30, -3])
            if t == "array": return [num() for _ in range(rng.randint(0, 6))]
            if t == "boolean": return rng.choice([True, False])
            return "x"
        for s in m.tool_schemas():
            for _ in range(8):
                props, req = s["parameters"]["properties"], s["parameters"]["required"]
                args = {k: val(v["type"]) for k, v in props.items() if k in req or rng.random() < 0.5}
                out = m.dispatch(s["name"], args)     # must never raise
                self.assertIsInstance(out, dict); self.assertIn("ok", out)
                if out["ok"]: json.dumps(out["result"], allow_nan=False)
                else: self.assertIsInstance(out["error"], str)

if __name__ == "__main__":
    unittest.main(verbosity=2)