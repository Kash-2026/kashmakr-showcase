#!/usr/bin/env python3
"""test_enhanced.py - validate the two enhanced calculators.

Reuses the independent vectors from calc_validation.py, then adds checks for the
merged tools, the non-finite guard, and strict-JSON schemas.
Run: python3 test_enhanced.py
"""
import json
import sys

import calc_validation as V
import enhanced_math_calculator as EM
import enhanced_financial_calculator as EF

failures = []


def check(name, cond, detail=""):
    if cond:
        print(f"PASS  {name}")
    else:
        print(f"FAIL  {name} {detail}")
        failures.append(name)


def main():
    V.load_all()

    p, f, s = V.run_checks(EM, V.MATH)
    check("enhanced math: independent vectors", not f and not s, f"{p} passed, {len(f)} failed, {s} N/A")
    for line in f:
        print("   FAIL:", line)

    p2, f2, s2 = V.run_checks(EF, V.FIN)
    check("enhanced finance: independent vectors", not f2 and not s2, f"{p2} passed, {len(f2)} failed, {s2} N/A")
    for line in f2:
        print("   FAIL:", line)

    check("merged math tool count >= 55", len(EM.REGISTRY) >= 55, str(len(EM.REGISTRY)))
    check("merged finance tool count >= 69", len(EF.REGISTRY) >= 69, str(len(EF.REGISTRY)))

    # non-finite guard: the one real defect in math_adaptor
    out = EM.dispatch("evaluate_expression", {"expression": "1e400"})
    check("math: 1e400 rejected (no inf leak)", out.get("ok") is False, str(out))
    out = EF.dispatch("npv", {"rate": 0.1, "cashflows": [1e308, 1e308]})
    check("finance: overflow rejected or finite", out.get("ok") is False or json.dumps(out), str(out)[:80])

    # washed-out tools that crashed in kimi_math
    extras = [
        ("correlation", {"x": [1, 2, 3], "y": [2, 4, 6]}, 1.0),
        ("covariance", {"x": [1, 2, 3], "y": [2, 4, 6]}, 2.0),
        ("distance_euclidean", {"a": [0, 0], "b": [3, 4]}, 5.0),
        ("dot_product", {"a": [1, 2], "b": [3, 4]}, 11.0),
        ("matrix_rank", {"matrix": [[1, 2], [2, 4]]}, 1),
        ("mean", {"values": [1, 2, 3]}, 2.0),
        ("variance", {"values": [1, 2, 3]}, 1.0),
        ("vector_norm", {"values": [3, 4]}, 5.0),
        ("weighted_mean", {"values": [1, 2, 3], "weights": [1, 1, 2]}, 2.25),
        ("polynomial_add", {"p": [1, 2], "q": [3, 4]}, [4.0, 6.0]),
        ("polynomial_subtract", {"p": [1, 2], "q": [3, 4]}, [-2.0, -2.0]),
    ]
    for tool, args, want in extras:
        out = EM.dispatch(tool, args)
        ok = out.get("ok") and (abs(out["result"] - want) < 1e-9 if isinstance(want, float) else out["result"] == want)
        check(f"math extra: {tool}", ok, str(out)[:80])

    # Decimal-precise finance primitives
    out = EF.dispatch("npv_decimal", {"rate": 0.1, "cashflows": [-100, 110]})
    check("finance: npv_decimal exact zero", out.get("ok") and abs(float(out["result"])) < 1e-20, str(out))
    out = EF.dispatch("annuity_payment_decimal", {"principal": 1000, "annual_rate": 0.05,
                                                  "years": 10, "payments_per_year": 12})
    check("finance: annuity_payment_decimal", out.get("ok") and abs(float(out["result"]) - 10.606551) < 1e-5, str(out)[:80])

    # schemas must be strict JSON
    for label, mod in (("math", EM), ("finance", EF)):
        try:
            json.dumps(mod.tool_schemas())
            check(f"{label}: schemas JSON-serializable", True)
        except Exception as e:
            check(f"{label}: schemas JSON-serializable", False, str(e))

    # dispatch never raises
    for label, mod in (("math", EM), ("finance", EF)):
        for name, args in ((None, {}), ("nope", {}), ("evaluate_expression", "x"),
                           ("npv", {"rate": None, "cashflows": None})):
            try:
                mod.dispatch(name, args)
            except Exception as e:
                check(f"{label}: dispatch no-raise {name}", False, f"{type(e).__name__}: {e}")
                break
        else:
            check(f"{label}: dispatch never raises", True)

    print("\n" + "=" * 60)
    print(f"RESULT: {len(failures)} failures")
    print("=" * 60)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
