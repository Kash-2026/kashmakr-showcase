# BARSI Math & Finance Calculator — Final Integration Audit

**Audit date:** 2026-11-13
**Scope:** offline, deterministic math and finance calculator modules intended for IBM Granite tool calling.
**Verdict:** **PASS for bounded offline integration**, with documented residual limits.

## 1. Delivered surface

| Module | Tools | Public API |
|---|---:|---|
| `enhanced_math_calculator.py` | **55** | `tool_schemas()`, `dispatch(name, arguments)`, CLI |
| `enhanced_financial_calculator.py` | **69** | `tool_schemas()`, `dispatch(name, arguments)`, CLI |
| **Total** | **124** | Strict JSON results, no network, no LLM calls |

Both modules expose the same Granite-friendly contract:

```python
schemas = module.tool_schemas()
result = module.dispatch(tool_name, arguments_dict)
# {"ok": True, "result": ...} or {"ok": False, "error": "..."}
```

## 2. Test results

| Suite | Result |
|---|---|
| `pytest -q test_math_calculator.py test_financial_calculator.py test_enhanced.py` | **44 passed, 79 subtests passed** |
| `python3 -m enhanced_math_calculator --self-test` | **15/15 passed, 55 tools** |
| `python3 -m enhanced_financial_calculator --self-test` | **8/8 passed, 69 tools** |
| `python3 calc_validation.py` | **math 62/62, finance 75/75** |
| `python3 -m py_compile ...` | **all modules compile** |

## 3. Confirmed defects fixed

1. **Zero-root quadratic**
   - `solve_quadratic(a=1, b=0, c=0)` returned a non-finite infinity.
   - Fixed to return `[0.0, 0.0]`.
   - Regression added to `test_math_calculator.py`.

2. **XIRR accepted invalid date vectors**
   - Non-increasing, negative, or nonzero-start day sequences were accepted.
   - Fixed to require `days[0] == 0`, non-negative days, and strictly increasing days.
   - Regression added to `test_financial_calculator.py`.

3. **Annuity rate domain**
   - `annuity_payment` and `annuity_payment_decimal` could produce invalid negative powers for rates at or below `-payments_per_year`.
   - Both now raise a clean `ValueError` with the domain rule.
   - Regression added for the float API.

## 4. Audit coverage

Verified in addition to the supplied tests:

- AST expression evaluator rejects imports, comprehensions, unknown names, and unsafe nodes.
- Non-finite results are rejected by strict JSON serialization.
- Huge integer results are stringified where needed.
- Generated schemas are JSON-serializable, have `additionalProperties: false`, and every required property exists.
- Both CLIs support `--list`, `--self-test`, and `<tool> <json>`.
- Financial CLIs return exit code 2 on malformed JSON.
- Decimal NPV/FV/annuity paths match float paths within tolerance.
- `dispatch()` never raises for invalid names, non-dict arguments, missing fields, or bad types.
- `npv`/`irr`/`bond_price`/`wacc`/`gordon_growth`/`dcf` domain guards remain active.

## 5. Exhaustive Residual Limitations & Architectural Boundaries

These are explicit operational boundaries and mathematical limitations documented for reviewers and model integrators:

1. **Multiple IRR Roots (Descartes' Rule of Signs):**
   `irr` uses a bounded sign-change bisection/secant scan across `[-0.99, 10.0]`. If cash flows have multiple sign flips (non-conventional cash flows), multiple internal rates of return mathematically exist. The tool returns the first root converged upon.
2. **Symbolic Operations Dependency:**
   Tools prefixed with `symbolic_` (`symbolic_derivative`, `symbolic_integral`, `symbolic_solve`, `symbolic_limit`, `simplify_expression`, `series_sum`) require `sympy` in the environment. If `sympy` is absent, they return `{"ok": False, "error": "sympy is required..."}` rather than crashing.
3. **Numerical Calculus Approximations:**
   Non-symbolic derivative (`derivative`), numerical integration (`definite_integral`), and root finding (`find_root`) use discrete finite-difference methods (step size $h=10^{-5}$) or numerical quadrature. They are approximations subject to discretization error for highly oscillatory, stiff, or discontinuous functions.
4. **Floating-Point Representation vs. Exact Decimal:**
   Standard float routines use IEEE-754 64-bit double precision, which carries minor rounding epsilon (e.g. `0.1 + 0.2`). For currency transactions, amortization schedules, and basis-point accuracy, the `*_decimal` endpoints (`npv_decimal`, `future_value_decimal`, `annuity_payment_decimal`) should be preferred.
5. **Decimal Scientific Notation on Extreme Exponents:**
   Python's `Decimal` serialization stringifies extreme values ($> 10^{30}$) in scientific notation (e.g., `"1e+35"`). It strictly forbids `NaN` and `Infinity`.
6. **AST Sandbox Security & Complexity Bounds:**
   `math_eval` uses strict AST parsing with whitelist-only operations:
   - Max expression length: 2,000 characters
   - Max AST nodes: 200 nodes
   - Disallowed: imports, `eval`, `exec`, comprehensions, variable assignment, attribute access (`__*__`), and file/system I/O.
7. **Matrix Dimensions & Regularity:**
   Matrix tools (`determinant`, `matrix_inverse`, `matrix_multiply`) require non-ragged, square $N \times N$ matrices of numeric scalars, bounded to $N \le 50$ to avoid cubic complexity $O(N^3)$ CPU stalls.
8. **Day-Count Conventions for XIRR:**
   `xirr` computes fractional periods based on Actual/365 day offsets relative to `days[0] = 0`. It does not support specific banking conventions such as 30E/360, 30/360 US, or Actual/Actual ICMA without pre-converting dates to equivalent day counts.
9. **Compound Rate Domain Boundaries:**
   Interest rates must be $>-1.0$ (cannot lose $>100\%$ per period in standard compounding). Annuity discount rates at or below `-payments_per_year` raise domain errors. Gordon growth model requires `cost_of_equity > growth_rate`.
10. **Granite 3B Tool Namespace Capacity:**
    There are 124 tools in total (55 math, 69 finance). While each schema is strict JSON Schema (`additionalProperties: false`), feeding all 124 tool definitions simultaneously into IBM Granite 3B/4.2 3B consumes ~15,000 characters of system prompt tokens. For optimal reasoning and tool-calling accuracy on a 3B parameter model, domain-based tool filtering (math vs finance) or two-tier dispatching is recommended.
11. **Regulatory & Advisory Disclaimer:**
    Deterministic calculation tools only. They do not constitute financial, investment, legal, accounting, or tax advice.

## 6. Granite integration contract

1. Import one module per process or per tool namespace.
2. Call `tool_schemas()` once and cache the JSON.
3. For each model tool call, call `dispatch(name, arguments)` with a dict.
4. Treat every successful result as strict JSON. Do not pass raw Python objects to the model.
5. Use the `symbolic_*` tools only when `sympy` is installed in the runtime.
6. Keep the evaluator, hidden tests, and budget/limits outside the model-editable workspace.

## 7. Commands to reproduce

```bash
cd '/home/ash/Desktop/MATH & Finance -Calculator'
python3 -m pytest -q test_math_calculator.py test_financial_calculator.py test_enhanced.py
python3 -m enhanced_math_calculator --self-test
python3 -m enhanced_financial_calculator --self-test
python3 calc_validation.py
```

## 8. Final recommendation

**Approve for Granite offline integration** with the patched modules, strict `dispatch()` usage, and the residual limits documented above. No further code changes are required for the audited surface.
