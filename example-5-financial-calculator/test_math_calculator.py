#!/usr/bin/env python3
"""test_math_calculator.py - Comprehensive Unit & Regression Test Suite for Math Calculator."""
import json
import math
import unittest
import enhanced_math_calculator as m


class TestMathCalculator(unittest.TestCase):

    def ok(self, tool, **args):
        out = m.dispatch(tool, args)
        self.assertTrue(out.get("ok"), f"{tool} failed: {out}")
        json.dumps(out["result"], allow_nan=False)
        return out["result"]

    def err(self, tool, **args):
        out = m.dispatch(tool, args)
        self.assertFalse(out.get("ok"), f"{tool} unexpectedly succeeded: {out}")
        self.assertIsInstance(out["error"], str)
        return out["error"]

    def almost(self, a, b, tol=1e-9):
        self.assertTrue(abs(a - b) <= tol * max(1.0, abs(b)), f"{a} != {b}")

    # Core Arithmetic & Expressions
    def test_evaluate_expression(self):
        self.almost(self.ok("evaluate_expression", expression="2 + 3 * 4"), 14.0)
        self.almost(self.ok("evaluate_expression", expression="2^3^2"), 512.0)
        self.err("evaluate_expression", expression="1/0")
        self.err("evaluate_expression", expression="1e400")
        self.err("evaluate_expression", expression="__import__('os').system('id')")
        self.err("evaluate_expression", expression="[x for x in (1, 2)]")

    # Algebra & Solvers
    def test_solvers(self):
        r = self.ok("solve_linear", a=2, b=-6)
        self.almost(r["roots"][0], 3.0)

        q = self.ok("solve_quadratic", a=1, b=-3, c=2)
        self.assertEqual(sorted(q["roots"]), [1.0, 2.0])

        q_c = self.ok("solve_quadratic", a=1, b=0, c=1)
        self.almost(abs(q_c["roots"][0]["im"]), 1.0)
        q_zero = self.ok("solve_quadratic", a=1, b=0, c=0)
        self.assertEqual(q_zero["roots"], [0.0, 0.0])

        poly = self.ok("solve_polynomial", coefficients=[1, 0, -1])
        self.assertEqual(sorted(poly["roots"]), [-1.0, 1.0])

    # Number Theory & Combinatorics
    def test_number_theory(self):
        self.assertTrue(self.ok("is_prime", n=2**31 - 1))
        self.assertFalse(self.ok("is_prime", n=561))
        self.assertFalse(self.ok("is_prime", n=-7))
        self.assertFalse(self.ok("is_prime", n=1))

        factors = self.ok("prime_factorization", n=360)
        self.assertEqual(factors, [2, 2, 2, 3, 3, 5])
        self.err("prime_factorization", n=1)

        gcd_res = self.ok("gcd_lcm", a=12, b=18)
        self.assertEqual(gcd_res["gcd"], 6)
        self.assertEqual(gcd_res["lcm"], 36)

        self.assertEqual(self.ok("factorial", n=5), 120)
        self.err("factorial", n=1001)  # DoS guard
        self.err("factorial", n=-1)

        self.assertEqual(self.ok("fibonacci", n=10), 55)
        self.err("fibonacci", n=100001)  # DoS guard
        self.err("fibonacci", n=-1)

    # Matrix Operations
    def test_matrices(self):
        det = self.ok("determinant", matrix=[[1, 2], [3, 4]])
        self.almost(det["value"], -2.0)

        # Ragged matrix guards
        self.err("determinant", matrix=[[1, 2], [3]])
        self.err("matrix_inverse", matrix=[[1, 2], [3]])
        self.err("matrix_inverse", matrix=[[1, 2], [2, 4]])  # singular

        rank = self.ok("matrix_rank", matrix=[[1, 2], [2, 4]])
        self.assertEqual(rank, 1)

        mult = self.ok("matrix_multiply", a=[[1, 2]], b=[[3], [4]])
        self.assertEqual(mult, [[11]])
        self.err("matrix_multiply", a=[[1, 2]], b=[[3, 4]])  # dim mismatch

    # Calculus & Statistics
    def test_calculus_and_stats(self):
        m = self.ok("mean", values=[1, 2, 3, 4, 5])
        self.almost(m, 3.0)

        v = self.ok("variance", values=[1, 2, 3, 4, 5])
        self.almost(v, 2.5)

        norm = self.ok("vector_norm", values=[3, 4])
        self.almost(norm, 5.0)

        dist = self.ok("distance_euclidean", a=[0, 0], b=[3, 4])
        self.almost(dist, 5.0)


if __name__ == "__main__":
    unittest.main()
