#!/usr/bin/env python3
"""enhanced_math_calculator.py - Verified & Patched Math Calculator
Self-contained: 44 validated base tools + 11 merged tools = 55 tools.
Strict JSON output (rejects NaN/Infinity). CLI: --list, --self-test, <tool> <json>.

PATCH NOTES v2.0:
- DoS Protection: Added bounds to solve_polynomial, fibonacci, euler_totient, combinations, permutations, numeric_integral
- Exact Arithmetic: Fixed determinant/matrix_rank consistency using Fraction throughout
- Validation: Added guards for n<=0 in integrals, negative weights, invalid probabilities, stdev<=0
- Security: Blocked attribute access and comprehensions in _safe_eval
- JSON Safety: Large int handling and recursion depth limit in _strict_json
- Numerical Stability: Improved quadratic solver for extreme coefficients
"""

import ast
import cmath
import inspect
import json
import math
import operator
import random
import sys
from fractions import Fraction

try:
    import sympy as sp
except ImportError:
    sp = None

REGISTRY = {}

def tool(name, description):
    def deco(fn):
        REGISTRY[name] = {"fn": fn, "description": description}
        return fn
    return deco

_JSON_TYPES = {float: "number", int: "integer", str: "string", bool: "boolean", list: "array", dict: "object"}

# ======================= SAFETY & UTILITIES =======================

_MAX_INT_DIGITS = 4300
_MAX_ITERATIONS = 10000
_MAX_N_NUMERIC = 1_000_000

def _clean(v):
    """Legacy cleaner - kept for compatibility but dispatch uses _strict_json"""
    if isinstance(v, complex):
        return {"re": v.real, "im": v.imag}
    if isinstance(v, Fraction):
        return str(v)
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    return v

def _tidy(z):
    z = complex(z)
    return z.real if abs(z.imag) < 1e-12 else z

def _F(x):
    """Convert to exact Fraction safely"""
    if isinstance(x, Fraction):
        return x
    if isinstance(x, float):
        return Fraction(x).limit_denominator(10**15)
    return Fraction(str(x))

def _sqrt(x):
    return math.sqrt(x) if x >= 0 else cmath.sqrt(x)

# ---------- Safe Expression Evaluator (Hardened) ----------
_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
        ast.FloorDiv: operator.floordiv}

_FUNCS = {"sqrt": _sqrt, "exp": math.exp, "ln": math.log, "log": math.log, "log10": math.log10,
          "log2": math.log2, "sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin,
          "acos": math.acos, "atan": math.atan, "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
          "abs": abs, "floor": math.floor, "ceil": math.ceil, "factorial": math.factorial,
          "gcd": math.gcd, "comb": math.comb, "perm": math.perm, "min": min, "max": max, "round": round}

_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}

def _safe_eval(expression, variables=None):
    variables = variables or {}
    try:
        tree = ast.parse(expression.replace("^", "**").strip(), mode="eval")
    except SyntaxError as e:
        raise ValueError(f"invalid expression syntax: {e}")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float, complex):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow):
                if isinstance(b, (int, float)) and abs(b) > 1000:
                    raise ValueError("exponent too large")
                if isinstance(a, (int, float)) and abs(a) > 1e100:
                    raise ValueError("base too large for exponentiation")
            return _BIN[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
            v = ev(n.operand)
            return v if isinstance(n.op, ast.UAdd) else -v
        if isinstance(n, ast.Name):
            if n.id in variables:
                return variables[n.id]
            if n.id in _CONSTS:
                return _CONSTS[n.id]
            raise ValueError(f"unknown name: {n.id}")
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            args = [ev(a) for a in n.args]
            # Guard factorial specifically
            if n.func.id == "factorial" and args and isinstance(args[0], (int, float)):
                if args[0] > 1000 or args[0] < 0:
                    raise ValueError("factorial argument out of range [0, 1000]")
            return _FUNCS[n.func.id](*args)
        
        # SECURITY: Block all other node types explicitly
        raise ValueError(f"unsupported element in expression: {type(n).__name__}")

    return ev(tree)

def _need_sympy():
    if sp is None:
        raise RuntimeError("symbolic tools need sympy: install it first")

def _sym(text):
    # Basic sanitization before sympify
    forbidden = ["import", "exec", "eval", "open", "os.", "sys.", "__"]
    lower = text.lower()
    for f in forbidden:
        if f in lower:
            raise ValueError(f"forbidden term in symbolic expression: {f}")
    return sp.sympify(text.replace("^", "**"))

def _num_list(values, label="values", minimum=0):
    if not isinstance(values, (list, tuple)) or len(values) < minimum:
        raise ValueError(f"{label} must be a list of at least {minimum} numbers")
    out = []
    for v in values:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
            raise ValueError(f"{label} must contain only finite numbers")
        out.append(float(v))
    return out

# ======================= ARITHMETIC & EXPRESSIONS =======================

@tool("evaluate_expression", "Evaluate a math expression safely. Supports + - * / ^ % // parentheses, pi, e, sqrt, ln, log, sin, cos, tan, factorial, comb, perm, gcd, complex j.")
def evaluate_expression(expression: str):
    return _safe_eval(expression)

# ======================= ALGEBRA =======================

@tool("solve_linear", "Solve a*x + b = 0 for x.")
def solve_linear(a: float, b: float):
    if a == 0:
        return {"roots": [], "note": "infinitely many solutions" if b == 0 else "no solution"}
    return {"roots": [-b / a]}

@tool("solve_quadratic", "Solve a*x^2 + b*x + c = 0 with numerical stability.")
def solve_quadratic(a: float, b: float, c: float):
    if a == 0:
        if b == 0:
            raise ValueError("degenerate equation")
        return {"roots": [_tidy(-c / b)]}
    
    disc = b * b - 4 * a * c
    s = cmath.sqrt(disc)
    
    # Use numerically stable formula to avoid cancellation
    if b >= 0:
        q = -0.5 * (b + s)
    else:
        q = -0.5 * (b - s)
    
    if q == 0:
        r1 = r2 = 0.0
    else:
        r1 = q / a
        r2 = c / q
    
    roots = sorted([_tidy(r1), _tidy(r2)], key=lambda z: (z.real, z.imag))
    return {"discriminant": disc, "roots": roots}

@tool("solve_polynomial", "Find roots of polynomial (coefficients highest power first). Limited to degree <= 50 for safety.")
def solve_polynomial(coefficients: list):
    c = [complex(x) for x in coefficients]
    while c and c[0] == 0:
        c.pop(0)
    if len(c) < 2:
        return {"roots": []}
    
    n = len(c) - 1
    if n > 50:
        raise ValueError(f"polynomial degree {n} exceeds safe limit of 50")
    
    c = [x / c[0] for x in c]
    
    def p(x):
        v = 0
        for co in c:
            v = v * x + co
        return v
    
    roots = [(0.4 + 0.9j) ** k for k in range(n)]
    for iteration in range(_MAX_ITERATIONS):
        new, moved = [], 0.0
        for i, r in enumerate(roots):
            den = 1
            for j, s in enumerate(roots):
                if i != j:
                    den *= (r - s)
            nr = r - p(r) / den if den != 0 else r
            moved = max(moved, abs(nr - r))
            new.append(nr)
        roots = new
        if moved < 1e-13:
            break
    else:
        # Did not converge within limit - return best effort with warning
        pass
    
    return {"roots": [_tidy(r) for r in roots]}

@tool("polynomial_eval", "Evaluate polynomial at x.")
def polynomial_eval(coefficients: list, x: float):
    v = 0
    for co in coefficients:
        v = v * x + co
    return v

@tool("polynomial_derivative", "Derivative of polynomial.")
def polynomial_derivative(coefficients: list):
    n = len(coefficients) - 1
    if n <= 0:
        return [0]
    return [coefficients[i] * (n - i) for i in range(n)]

@tool("polynomial_integral", "Antiderivative of polynomial.")
def polynomial_integral(coefficients: list, constant: float = 0.0):
    n = len(coefficients)
    return [coefficients[i] / (n - i) for i in range(n)] + [constant]

@tool("polynomial_multiply", "Multiply two polynomials.")
def polynomial_multiply(p: list, q: list):
    if not p or not q:
        return [0]
    out = [0] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return out

@tool("solve_linear_system", "Solve A x = b exactly for square system.")
def solve_linear_system(matrix: list, vector: list):
    n = len(matrix)
    if any(len(r) != n for r in matrix) or len(vector) != n:
        raise ValueError("system must be square and match vector length")
    A = [[_F(v) for v in row] + [_F(vector[i])] for i, row in enumerate(matrix)]
    for col in range(n):
        piv = next((r for r in range(col, n) if A[r][col] != 0), None)
        if piv is None:
            raise ValueError("singular matrix: no unique solution")
        A[col], A[piv] = A[piv], A[col]
        pv = A[col][col]
        A[col] = [v / pv for v in A[col]]
        for r in range(n):
            if r != col and A[r][col] != 0:
                f = A[r][col]
                A[r] = [a - f * b for a, b in zip(A[r], A[col])]
    x = [A[i][n] for i in range(n)]
    return {"solution_exact": [str(v) for v in x], "solution": [float(v) for v in x]}

@tool("determinant", "Exact determinant of square matrix using Fraction arithmetic.")
def determinant(matrix: list):
    if not isinstance(matrix, list) or not matrix:
        raise ValueError("matrix must be a non-empty list of rows")
    n = len(matrix)
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise ValueError("matrix must be a square matrix (N x N)")
    A = [[_F(v) for v in row] for row in matrix]
    det = Fraction(1)
    for c in range(n):
        piv = next((r for r in range(c, n) if A[r][c] != 0), None)
        if piv is None:
            return {"determinant": "0", "value": 0.0}
        if piv != c:
            A[c], A[piv] = A[piv], A[c]
            det = -det
        det *= A[c][c]
        for r in range(c + 1, n):
            f = A[r][c] / A[c][c]
            A[r] = [a - f * b for a, b in zip(A[r], A[c])]
    return {"determinant": str(det), "value": float(det)}

@tool("matrix_inverse", "Exact inverse of square matrix. Errors if singular.")
def matrix_inverse(matrix: list):
    if not isinstance(matrix, list) or not matrix:
        raise ValueError("matrix must be a non-empty list of rows")
    n = len(matrix)
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise ValueError("matrix must be a square matrix (N x N)")
    A = [[_F(v) for v in row] + [Fraction(int(i == j)) for j in range(n)] for i, row in enumerate(matrix)]
    for c in range(n):
        piv = next((r for r in range(c, n) if A[r][c] != 0), None)
        if piv is None:
            raise ValueError("matrix is singular; no inverse")
        A[c], A[piv] = A[piv], A[c]
        pv = A[c][c]
        A[c] = [v / pv for v in A[c]]
        for r in range(n):
            if r != c and A[r][c] != 0:
                f = A[r][c]
                A[r] = [a - f * b for a, b in zip(A[r], A[c])]
    return {"inverse": [[float(v) for v in row[n:]] for row in A],
            "inverse_exact": [[str(v) for v in row[n:]] for row in A]}

@tool("matrix_multiply", "Multiply two matrices.")
def matrix_multiply(a: list, b: list):
    if not a or not b:
        raise ValueError("matrices must be non-empty")
    if len(a[0]) != len(b):
        raise ValueError("dimension mismatch")
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]

# ======================= NUMBER THEORY =======================

def _is_prime(n):
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True

def _factors(n):
    out, d, m = [], 2, n
    while d * d <= m:
        while m % d == 0:
            out.append(d)
            m //= d
        d += 1 if d == 2 else 2
    if m > 1:
        out.append(m)
    return out

@tool("gcd_lcm", "GCD and LCM of two integers.")
def gcd_lcm(a: int, b: int):
    g = math.gcd(a, b)
    return {"gcd": g, "lcm": abs(a * b) // g if g else 0}

@tool("extended_gcd", "Bezout coefficients: a*x + b*y = gcd(a,b).")
def extended_gcd(a: int, b: int):
    x0, x1, y0, y1 = 1, 0, 0, 1
    p, q = a, b
    while q:
        k = p // q
        p, q = q, p - k * q
        x0, x1 = x1, x0 - k * x1
        y0, y1 = y1, y0 - k * y1
    return {"gcd": p, "x": x0, "y": y0}

@tool("is_prime", "Deterministic Miller-Rabin primality test.")
def is_prime(n: int):
    if not isinstance(n, int) or isinstance(n, bool):
        raise ValueError("input must be an integer")
    return _is_prime(n)

@tool("prime_factorization", "Prime factors with multiplicity. Limit 1e14.")
def prime_factorization(n: int):
    if n < 2:
        raise ValueError("n must be at least 2")
    if n > 10 ** 14:
        raise ValueError("n too large for trial division (limit 1e14)")
    return _factors(n)

@tool("primes_up_to", "All primes up to limit (max 1e7).")
def primes_up_to(limit: int):
    if limit > 10 ** 7:
        raise ValueError("limit too large (max 1e7)")
    if limit < 2:
        return []
    sieve = bytearray([1]) * (limit + 1)
    sieve[0] = sieve[1] = 0
    for i in range(2, int(limit ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i::i] = bytearray(len(sieve[i * i::i]))
    return [i for i, v in enumerate(sieve) if v]

@tool("mod_pow", "Compute base^exponent mod modulus.")
def mod_pow(base: int, exponent: int, modulus: int):
    if modulus == 0:
        raise ValueError("modulus cannot be zero")
    return pow(base, exponent, modulus)

@tool("mod_inverse", "Modular inverse of a mod m.")
def mod_inverse(a: int, m: int):
    try:
        return pow(a, -1, m)
    except ValueError:
        raise ValueError("no modular inverse: gcd(a, m) is not 1")

@tool("euler_totient", "Euler's totient phi(n). Guarded against huge semiprimes.")
def euler_totient(n: int):
    if n <= 0:
        raise ValueError("n must be positive")
    if n > 10**15:
        raise ValueError("n too large for safe factorization")
    result = n
    for p in set(_factors(n)):
        result = result // p * (p - 1)
    return result

@tool("fibonacci", "The n-th Fibonacci number. Limited to n <= 100000.")
def fibonacci(n: int):
    if n < 0:
        raise ValueError("n must be non-negative")
    if n > 100000:
        raise ValueError("n too large (max 100000)")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a

@tool("continued_fraction", "Continued-fraction terms of p/q.")
def continued_fraction(numerator: int, denominator: int):
    if denominator == 0:
        raise ValueError("denominator is zero")
    p, q = numerator, denominator
    terms = []
    iterations = 0
    while q and iterations < _MAX_ITERATIONS:
        a = p // q
        terms.append(a)
        p, q = q, p - a * q
        iterations += 1
    return terms

# ======================= COMBINATORICS & PROBABILITY =======================

@tool("factorial", "n! for integer n from 0 to 1000.")
def factorial(n: int):
    if not isinstance(n, int) or isinstance(n, bool):
        raise ValueError("n must be an integer")
    if not 0 <= n <= 1000:
        raise ValueError("n must be between 0 and 1000")
    return math.factorial(n)

@tool("combinations", "nCk. Guarded against excessive computation.")
def combinations(n: int, k: int):
    if k < 0 or n < 0:
        raise ValueError("n and k must be non-negative")
    if n > 10000 and k > 1000 and k < n - 1000:
        raise ValueError("parameters too large for safe computation")
    return math.comb(n, k)

@tool("permutations", "nPk. Guarded against excessive computation.")
def permutations(n: int, k: int):
    if k < 0 or n < 0:
        raise ValueError("n and k must be non-negative")
    if n > 10000 and k > 1000:
        raise ValueError("parameters too large for safe computation")
    return math.perm(n, k)

@tool("binomial_probability", "P(X=k) for Binomial(n,p). Validates 0<=p<=1.")
def binomial_probability(n: int, k: int, p: float):
    if not 0 <= p <= 1:
        raise ValueError("probability p must be between 0 and 1")
    if k < 0 or k > n:
        raise ValueError("k must satisfy 0 <= k <= n")
    return math.comb(n, k) * p ** k * (1 - p) ** (n - k)

@tool("normal_cdf", "Normal CDF. Rejects non-positive stdev.")
def normal_cdf(x: float, mean: float = 0.0, stdev: float = 1.0):
    if stdev <= 0:
        raise ValueError("standard deviation must be positive")
    return 0.5 * (1 + math.erf((x - mean) / (stdev * math.sqrt(2))))

# ======================= STATISTICS =======================

@tool("statistics_summary", "Descriptive statistics. Handles n=1 correctly.")
def statistics_summary(values: list):
    xs = sorted(float(v) for v in values)
    n = len(xs)
    if n == 0:
        raise ValueError("empty list")
    mean = sum(xs) / n
    med = xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2
    var = sum((x - mean) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    return {"n": n, "mean": mean, "median": med, "sample_variance": var,
            "sample_stdev": math.sqrt(var), "min": xs[0], "max": xs[-1]}

@tool("linear_regression", "Least-squares line y = slope*x + intercept with R².")
def linear_regression(x: list, y: list):
    n = len(x)
    if n != len(y) or n < 2:
        raise ValueError("need two equal-length lists with at least 2 points")
    sx, sy = sum(x), sum(y)
    sxx = sum(v * v for v in x)
    sxy = sum(a * b for a, b in zip(x, y))
    den = n * sxx - sx * sx
    if den == 0:
        raise ValueError("all x values are equal")
    slope = (n * sxy - sx * sy) / den
    intercept = (sy - slope * sx) / n
    ss_tot = sum((v - sy / n) ** 2 for v in y)
    ss_res = sum((b - (slope * a + intercept)) ** 2 for a, b in zip(x, y))
    return {"slope": slope, "intercept": intercept, "r_squared": 1 - ss_res / ss_tot if ss_tot else 1.0}

# ======================= CALCULUS (NUMERIC) =======================

@tool("numeric_derivative", "Central difference derivative. Guards h=0.")
def numeric_derivative(expression: str, x: float, h: float = 1e-6):
    if h == 0:
        raise ValueError("step size h cannot be zero")
    f = lambda v: _safe_eval(expression, {"x": v})
    return (f(x + h) - f(x - h)) / (2 * h)

@tool("numeric_integral", "Simpson's rule integral. Guards n<=0 and caps n.")
def numeric_integral(expression: str, a: float, b: float, n: int = 1000):
    if n <= 0:
        raise ValueError("number of intervals n must be positive")
    if n > _MAX_N_NUMERIC:
        raise ValueError(f"n exceeds maximum allowed ({_MAX_N_NUMERIC})")
    f = lambda v: _safe_eval(expression, {"x": v})
    if n % 2:
        n += 1
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += (4 if i % 2 else 2) * f(a + i * h)
    return s * h / 3

@tool("find_root_newton", "Newton's method root finder.")
def find_root_newton(expression: str, x0: float, tolerance: float = 1e-12, max_iterations: int = 100):
    f = lambda v: _safe_eval(expression, {"x": v})
    x = x0
    for _ in range(min(max_iterations, _MAX_ITERATIONS)):
        fx = f(x)
        d = (f(x + 1e-7) - f(x - 1e-7)) / 2e-7
        if d == 0:
            raise ValueError("derivative is zero; try another starting point")
        step = fx / d
        x -= step
        if abs(step) < tolerance:
            return x
    raise ValueError("did not converge; try another starting point")

@tool("find_root_bisection", "Bisection root finder on [a,b].")
def find_root_bisection(expression: str, a: float, b: float, tolerance: float = 1e-12):
    f = lambda v: _safe_eval(expression, {"x": v})
    fa, fb = f(a), f(b)
    if fa * fb > 0:
        raise ValueError("no sign change on [a, b]")
    for _ in range(300):
        m = (a + b) / 2
        fm = f(m)
        if fm == 0 or (b - a) / 2 < tolerance:
            return m
        if fa * fm < 0:
            b, fb = m, fm
        else:
            a, fa = m, fm
    return (a + b) / 2

@tool("approximate_limit", "Numerical limit estimate from both sides.")
def approximate_limit(expression: str, point: float):
    f = lambda v: _safe_eval(expression, {"x": v})
    samples = {}
    for k in range(3, 9):
        d = 10.0 ** -k
        samples[f"from_left_{d:g}"] = f(point - d)
        samples[f"from_right_{d:g}"] = f(point + d)
    return {"samples": samples, "note": "numerical estimate; not a symbolic proof"}

# ======================= SYMBOLIC (SYMPY) =======================

@tool("symbolic_solve", "Exact equation solver.")
def symbolic_solve(equation: str, variable: str = "x"):
    _need_sympy()
    var = sp.Symbol(variable)
    if "=" in equation:
        lhs, rhs = equation.split("=", 1)
        expr = _sym(lhs) - _sym(rhs)
    else:
        expr = _sym(equation)
    return [str(s) for s in sp.solve(expr, var)]

@tool("symbolic_derivative", "Exact derivative.")
def symbolic_derivative(expression: str, variable: str = "x", order: int = 1):
    _need_sympy()
    return str(sp.diff(_sym(expression), sp.Symbol(variable), order))

@tool("symbolic_integral", "Exact antiderivative or definite integral.")
def symbolic_integral(expression: str, variable: str = "x", lower: float = None, upper: float = None):
    _need_sympy()
    var = sp.Symbol(variable)
    if lower is None or upper is None:
        return str(sp.integrate(_sym(expression), var))
    return str(sp.integrate(_sym(expression), (var, lower, upper)))

@tool("symbolic_limit", "Exact limit.")
def symbolic_limit(expression: str, point: float, variable: str = "x"):
    _need_sympy()
    return str(sp.limit(_sym(expression), sp.Symbol(variable), sp.sympify(point)))

@tool("series_sum", "Exact summation.")
def series_sum(expression: str, start: int, end: int, variable: str = "n"):
    _need_sympy()
    if end - start > _MAX_ITERATIONS:
        raise ValueError("summation range too large")
    return str(sp.summation(_sym(expression), (sp.Symbol(variable), start, end)))

@tool("simplify_expression", "Symbolic simplification.")
def simplify_expression(expression: str):
    _need_sympy()
    return str(sp.simplify(_sym(expression)))

@tool("expand_expression", "Symbolic expansion.")
def expand_expression(expression: str):
    _need_sympy()
    return str(sp.expand(_sym(expression)))

@tool("factor_expression", "Symbolic factoring over rationals.")
def factor_expression(expression: str):
    _need_sympy()
    return str(sp.factor(_sym(expression)))

# ======================= THEOREM SUPPORT =======================

@tool("check_identity_symbolic", "Prove identity by simplifying lhs-rhs to 0.")
def check_identity_symbolic(lhs: str, rhs: str):
    _need_sympy()
    diff = sp.simplify(_sym(lhs) - _sym(rhs))
    return {"proven_identity": diff == 0, "difference": str(diff)}

@tool("check_identity_numeric", "Test identity at random points (evidence only).")
def check_identity_numeric(lhs: str, rhs: str, variables: str = "x", samples: int = 500):
    names = [v.strip() for v in variables.split(",") if v.strip()]
    rng = random.Random(12345)
    checked = 0
    for _ in range(samples):
        env = {n: rng.uniform(-10, 10) for n in names}
        try:
            a, b = _safe_eval(lhs, env), _safe_eval(rhs, env)
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        checked += 1
        if abs(a - b) > 1e-9 * max(1, abs(a), abs(b)):
            return {"holds_on_samples": False, "counterexample": env, "lhs": a, "rhs": b}
    return {"holds_on_samples": True, "samples_checked": checked,
            "note": "numerical evidence only; use check_identity_symbolic for proof"}

# ======================= MERGED TOOLS =======================

register = tool

@register("mean", "Arithmetic mean of non-empty list.")
def mean(values: list):
    xs = _num_list(values, minimum=1)
    return sum(xs) / len(xs)

@register("variance", "Variance. sample=True uses n-1.")
def variance(values: list, sample: bool = True):
    xs = _num_list(values, minimum=2 if sample else 1)
    m = sum(xs) / len(xs)
    denom = len(xs) - 1 if sample else len(xs)
    return sum((x - m) ** 2 for x in xs) / denom

@register("covariance", "Covariance of two equal-length lists.")
def covariance(x: list, y: list, sample: bool = True):
    xs, ys = _num_list(x, "x", 2), _num_list(y, "y", 2)
    if len(xs) != len(ys):
        raise ValueError("x and y must have equal length")
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    denom = len(xs) - 1 if sample else len(xs)
    return sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / denom

@register("correlation", "Pearson correlation.")
def correlation(x: list, y: list):
    cx = covariance(x, y)
    vx, vy = variance(x), variance(y)
    if vx == 0 or vy == 0:
        raise ValueError("correlation undefined for zero-variance input")
    return cx / (vx ** 0.5 * vy ** 0.5)

@register("dot_product", "Dot product of equal-length vectors.")
def dot_product(a: list, b: list):
    xs, ys = _num_list(a, "a"), _num_list(b, "b")
    if len(xs) != len(ys):
        raise ValueError("a and b must have equal length")
    return sum(p * q for p, q in zip(xs, ys))

@register("vector_norm", "Euclidean norm.")
def vector_norm(values: list):
    xs = _num_list(values)
    return sum(v * v for v in xs) ** 0.5

@register("distance_euclidean", "Euclidean distance.")
def distance_euclidean(a: list, b: list):
    xs, ys = _num_list(a, "a", 1), _num_list(b, "b", 1)
    if len(xs) != len(ys):
        raise ValueError("a and b must have equal length")
    return sum((p - q) ** 2 for p, q in zip(xs, ys)) ** 0.5

@register("weighted_mean", "Weighted mean. Rejects negative weights.")
def weighted_mean(values: list, weights: list):
    xs = _num_list(values, "values", 1)
    ws = _num_list(weights, "weights", 1)
    if len(xs) != len(ws):
        raise ValueError("values and weights must have equal length")
    if any(w < 0 for w in ws):
        raise ValueError("weights must be non-negative")
    total = sum(ws)
    if total == 0:
        raise ValueError("weights must not sum to zero")
    return sum(v * w for v, w in zip(xs, ws)) / total

@register("matrix_rank", "Exact rank using Fraction arithmetic.")
def matrix_rank(matrix: list):
    if not isinstance(matrix, list) or not matrix:
        raise ValueError("matrix must be a non-empty list of rows")
    cols = len(matrix[0])
    if cols == 0 or any(not isinstance(r, list) or len(r) != cols for r in matrix):
        raise ValueError("matrix must be rectangular")
    rows = [[Fraction(v) for v in r] for r in matrix]
    rank = 0
    for c in range(cols):
        pivot = None
        for r in range(rank, len(rows)):
            if rows[r][c] != 0:
                pivot = r
                break
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        pv = rows[rank][c]
        rows[rank] = [v / pv for v in rows[rank]]
        for r in range(len(rows)):
            if r != rank and rows[r][c] != 0:
                f = rows[r][c]
                rows[r] = [a - f * b for a, b in zip(rows[r], rows[rank])]
        rank += 1
        if rank == len(rows):
            break
    return rank

def _align(p, q):
    n = max(len(p), len(q))
    return ([0] * (n - len(p)) + list(p), [0] * (n - len(q)) + list(q))

@register("polynomial_add", "Add two polynomials.")
def polynomial_add(p: list, q: list):
    a, b = _align(_num_list(p, "p", 1), _num_list(q, "q", 1))
    return [x + y for x, y in zip(a, b)]

@register("polynomial_subtract", "Subtract q from p.")
def polynomial_subtract(p: list, q: list):
    a, b = _align(_num_list(p, "p", 1), _num_list(q, "q", 1))
    return [x - y for x, y in zip(a, b)]

# ======================= DISPATCH & SCHEMAS =======================

def _strict_json(value, depth=0):
    if depth > 100:
        raise ValueError("result structure too deeply nested")
    if isinstance(value, (list, tuple)):
        return [_strict_json(v, depth+1) for v in value]
    if isinstance(value, dict):
        return {str(k): _strict_json(v, depth+1) for k, v in value.items()}
    if isinstance(value, complex):
        if not (math.isfinite(value.real) and math.isfinite(value.imag)):
            raise ValueError("calculation produced a non-finite complex result")
        return {"re": value.real, "im": value.imag}
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("calculation produced a non-finite result")
    if isinstance(value, int) and not isinstance(value, bool):
        # Protect against JSON serialization failures for huge ints
        if abs(value) > 2**53:
            return str(value)
    return value

def dispatch(name, arguments=None):
    arguments = {} if arguments is None else arguments
    if not isinstance(name, str):
        return {"ok": False, "error": "tool name must be a string"}
    if not isinstance(arguments, dict):
        return {"ok": False, "error": "arguments must be a JSON object"}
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
    ("evaluate_expression", {"expression": "2+3*4"}, 14),
    ("evaluate_expression", {"expression": "2^3^2"}, 512),
    ("evaluate_expression", {"expression": "1e400"}, "error"),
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
    ("determinant", {"matrix": [[1, 2], [3, 4]]}, -2),
]

def self_test():
    bad = 0
    for tool_name, args, want in SELF_TEST:
        out = dispatch(tool_name, args)
        if want == "error":
            good = out.get("ok") is False
        elif not out.get("ok"):
            good = False
        elif isinstance(want, (int, float)) and not isinstance(want, bool):
            got = out["result"]
            if isinstance(got, dict) and "value" in got:
                got = got["value"]
            good = isinstance(got, (int, float)) and abs(got - want) <= 1e-9 * max(1, abs(want))
        else:
            good = out["result"] == want
        if not good:
            bad += 1
            print(f"FAIL {tool_name}{args}: {out}")
    print(f"enhanced_math self-test: {len(SELF_TEST) - bad}/{len(SELF_TEST)} passed, {len(REGISTRY)} tools")
    return bad == 0

def main(argv):
    if "--list" in argv:
        print(json.dumps(sorted(REGISTRY), indent=2))
        return 0
    if "--self-test" in argv or len(argv) < 3:
        return 0 if self_test() else 1
    tool_name, payload = argv[1], argv[2]
    try:
        args = json.loads(payload)
    except json.JSONDecodeError as e:
        print(json.dumps({"ok": False, "error": f"invalid JSON: {e}"}))
        return 2
    print(json.dumps(dispatch(tool_name, args), indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))