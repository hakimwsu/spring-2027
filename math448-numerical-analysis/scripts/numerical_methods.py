"""Interpolation and quadrature methods for NBA score progressions.

Authored by Grok Bot.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.polynomial.polynomial import polyval
from scipy.interpolate import CubicSpline


def as_float_array(values) -> np.ndarray:
    return np.asarray(values, dtype=float)


def lagrange_interpolate(x_nodes, y_nodes, x_eval) -> np.ndarray:
    """Evaluate the Lagrange interpolant of degree n-1."""
    x_nodes = as_float_array(x_nodes)
    y_nodes = as_float_array(y_nodes)
    x_eval = as_float_array(x_eval)
    n = len(x_nodes)
    if n != len(y_nodes):
        raise ValueError("node arrays must have the same length")
    if n == 0:
        raise ValueError("need at least one node")
    result = np.zeros_like(x_eval, dtype=float)
    for j in range(n):
        basis = np.ones_like(x_eval, dtype=float)
        for m in range(n):
            if m == j:
                continue
            denom = x_nodes[j] - x_nodes[m]
            if denom == 0:
                raise ValueError("interpolation nodes must be unique")
            basis *= (x_eval - x_nodes[m]) / denom
        result += y_nodes[j] * basis
    return result


def chebyshev_nodes(n: int, a: float, b: float) -> np.ndarray:
    if n < 1:
        raise ValueError("n must be positive")
    k = np.arange(1, n + 1)
    cheb = np.cos((2 * k - 1) * np.pi / (2 * n))
    return 0.5 * (a + b) + 0.5 * (b - a) * cheb


def equispaced_nodes(n: int, a: float, b: float) -> np.ndarray:
    if n < 1:
        raise ValueError("n must be positive")
    if n == 1:
        return np.array([0.5 * (a + b)])
    return np.linspace(a, b, n)


def piecewise_linear(x_nodes, y_nodes, x_eval) -> np.ndarray:
    x_nodes = as_float_array(x_nodes)
    y_nodes = as_float_array(y_nodes)
    order = np.argsort(x_nodes)
    return np.interp(as_float_array(x_eval), x_nodes[order], y_nodes[order])


def cubic_spline(x_nodes, y_nodes, x_eval, bc_type: str) -> np.ndarray:
    x_nodes = as_float_array(x_nodes)
    y_nodes = as_float_array(y_nodes)
    order = np.argsort(x_nodes)
    spline = CubicSpline(x_nodes[order], y_nodes[order], bc_type=bc_type)
    return spline(as_float_array(x_eval))


def rmse(y_true, y_pred) -> float:
    y_true = as_float_array(y_true)
    y_pred = as_float_array(y_pred)
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def max_abs(y_true, y_pred) -> float:
    return float(np.max(np.abs(as_float_array(y_true) - as_float_array(y_pred))))


def leave_one_out_errors(x, y, method: str) -> dict:
    x = as_float_array(x)
    y = as_float_array(y)
    n = len(x)
    if n < 4:
        raise ValueError("leave-one-out needs at least 4 nodes")
    preds = np.empty(n - 2)
    truths = np.empty(n - 2)
    for i, idx in enumerate(range(1, n - 1)):
        mask = np.ones(n, dtype=bool)
        mask[idx] = False
        preds[i] = interpolate_at(x[mask], y[mask], np.array([x[idx]]), method)[0]
        truths[i] = y[idx]
    return {"rmse": rmse(truths, preds), "max_abs": max_abs(truths, preds), "n": int(len(truths))}


def interpolate_at(x_nodes, y_nodes, x_eval, method: str) -> np.ndarray:
    if method == "piecewise_linear":
        return piecewise_linear(x_nodes, y_nodes, x_eval)
    if method == "natural_cubic":
        return cubic_spline(x_nodes, y_nodes, x_eval, "natural")
    if method == "not_a_knot_cubic":
        return cubic_spline(x_nodes, y_nodes, x_eval, "not-a-knot")
    if method == "lagrange":
        return lagrange_interpolate(x_nodes, y_nodes, x_eval)
    raise ValueError(f"unknown interpolation method: {method}")


def runge_function(x) -> np.ndarray:
    x = as_float_array(x)
    return 1.0 / (1.0 + 25.0 * x * x)


def runge_experiment(degrees=(4, 8, 12, 16)) -> list[dict]:
    grid = np.linspace(-1.0, 1.0, 401)
    truth = runge_function(grid)
    rows = []
    for n in degrees:
        n_nodes = n + 1
        eq = equispaced_nodes(n_nodes, -1.0, 1.0)
        ch = np.sort(chebyshev_nodes(n_nodes, -1.0, 1.0))
        eq_pred = lagrange_interpolate(eq, runge_function(eq), grid)
        ch_pred = lagrange_interpolate(ch, runge_function(ch), grid)
        spline_pred = cubic_spline(eq, runge_function(eq), grid, "natural")
        rows.append(
            {
                "degree": n,
                "n_nodes": n_nodes,
                "equispaced_max_abs": max_abs(truth, eq_pred),
                "chebyshev_max_abs": max_abs(truth, ch_pred),
                "natural_spline_max_abs": max_abs(truth, spline_pred),
            }
        )
    return rows


def composite_trapezoid(y, dx: float) -> float:
    y = as_float_array(y)
    if len(y) < 2:
        raise ValueError("trapezoid needs at least two samples")
    return float(dx * (0.5 * y[0] + np.sum(y[1:-1]) + 0.5 * y[-1]))


def composite_simpson(y, dx: float) -> float:
    y = as_float_array(y)
    n = len(y) - 1
    if n < 2 or n % 2:
        raise ValueError("Simpson needs an even number of intervals")
    return float(dx / 3.0 * (y[0] + y[-1] + 4.0 * np.sum(y[1:-1:2]) + 2.0 * np.sum(y[2:-1:2])))


def romberg(func, a: float, b: float, max_level: int = 6) -> tuple[float, np.ndarray]:
    table = np.zeros((max_level, max_level))
    for k in range(max_level):
        n = 2**k
        xs = np.linspace(a, b, n + 1)
        table[k, 0] = composite_trapezoid(func(xs), (b - a) / n)
        for j in range(1, k + 1):
            table[k, j] = table[k, j - 1] + (table[k, j - 1] - table[k - 1, j - 1]) / (4**j - 1)
    return float(table[max_level - 1, max_level - 1]), table


def adaptive_simpson(func, a: float, b: float, tol: float = 1e-8, max_depth: int = 20) -> float:
    def simpson(fa, fm, fb, left, right):
        return (right - left) / 6.0 * (fa + 4.0 * fm + fb)

    def recurse(left, right, fa, fm, fb, whole, depth):
        mid = 0.5 * (left + right)
        f_left_mid = func(0.5 * (left + mid))
        f_right_mid = func(0.5 * (mid + right))
        left_s = simpson(fa, f_left_mid, fm, left, mid)
        right_s = simpson(fm, f_right_mid, fb, mid, right)
        if depth <= 0 or abs(left_s + right_s - whole) <= 15.0 * tol:
            return left_s + right_s + (left_s + right_s - whole) / 15.0
        return recurse(left, mid, fa, f_left_mid, fm, left_s, depth - 1) + recurse(
            mid, right, fm, f_right_mid, fb, right_s, depth - 1
        )

    fa, fb = float(func(a)), float(func(b))
    fm = float(func(0.5 * (a + b)))
    whole = simpson(fa, fm, fb, a, b)
    return float(recurse(a, b, fa, fm, fb, whole, max_depth))


def empirical_order(errors: list[float]) -> list[float]:
    orders = []
    for coarse, fine in zip(errors, errors[1:]):
        if coarse <= 0 or fine <= 0:
            orders.append(float("nan"))
        else:
            orders.append(float(np.log(coarse / fine) / np.log(2.0)))
    return orders


def sample_step_margin(elapsed, margin, grid) -> np.ndarray:
    elapsed = as_float_array(elapsed)
    margin = as_float_array(margin)
    grid = as_float_array(grid)
    idx = np.searchsorted(elapsed, grid, side="right") - 1
    idx = np.clip(idx, 0, len(margin) - 1)
    return margin[idx]


def exact_step_integral(elapsed, margin, t_end: float) -> float:
    elapsed = as_float_array(elapsed)
    margin = as_float_array(margin)
    total = 0.0
    for i in range(len(elapsed) - 1):
        total += margin[i] * (elapsed[i + 1] - elapsed[i])
    if t_end > elapsed[-1]:
        total += margin[-1] * (t_end - elapsed[-1])
    return float(total)


def lead_areas(elapsed, margin, t_end: float) -> dict:
    elapsed = as_float_array(elapsed)
    margin = as_float_array(margin)
    pos = 0.0
    neg = 0.0
    sq = 0.0
    signed = 0.0
    for i in range(len(elapsed) - 1):
        dt = elapsed[i + 1] - elapsed[i]
        value = margin[i]
        signed += value * dt
        sq += (value * value) * dt
        if value > 0:
            pos += value * dt
        elif value < 0:
            neg += value * dt
    if t_end > elapsed[-1]:
        dt = t_end - elapsed[-1]
        value = margin[-1]
        signed += value * dt
        sq += (value * value) * dt
        if value > 0:
            pos += value * dt
        elif value < 0:
            neg += value * dt
    rms = float(np.sqrt(sq / t_end)) if t_end > 0 else float("nan")
    return {
        "signed_integral": float(signed),
        "positive_lead_area": float(pos),
        "negative_lead_area": float(neg),
        "rms_margin": rms,
        "t_end": float(t_end),
    }


@dataclass
class QuadratureStudy:
    n_intervals: list[int]
    trapezoid: list[float]
    simpson: list[float]
    trapezoid_abs_err: list[float]
    simpson_abs_err: list[float]
    trapezoid_order: list[float]
    simpson_order: list[float]


def quadrature_convergence(func, a: float, b: float, exact: float, levels=(4, 5, 6, 7, 8)) -> QuadratureStudy:
    n_intervals = [2**k for k in levels]
    trap, simp, trap_err, simp_err = [], [], [], []
    for n in n_intervals:
        xs = np.linspace(a, b, n + 1)
        ys = func(xs)
        tval = composite_trapezoid(ys, (b - a) / n)
        sval = composite_simpson(ys, (b - a) / n)
        trap.append(tval)
        simp.append(sval)
        trap_err.append(abs(tval - exact))
        simp_err.append(abs(sval - exact))
    return QuadratureStudy(
        n_intervals=n_intervals,
        trapezoid=trap,
        simpson=simp,
        trapezoid_abs_err=trap_err,
        simpson_abs_err=simp_err,
        trapezoid_order=empirical_order(trap_err),
        simpson_order=empirical_order(simp_err),
    )


def monomial_integral_check() -> dict:
    """Sanity integrals used by tests: ∫_0^1 x^2 dx = 1/3 and ∫_0^π sin = 2."""
    xs = np.linspace(0.0, 1.0, 101)
    trap = composite_trapezoid(xs**2, 0.01)
    simp = composite_simpson(xs**2, 0.01)
    rom, _ = romberg(lambda x: np.sin(x), 0.0, np.pi, max_level=6)
    ad = adaptive_simpson(lambda x: float(np.sin(x)), 0.0, np.pi, tol=1e-10)
    return {
        "trap_x2": trap,
        "simp_x2": simp,
        "romberg_sin": rom,
        "adaptive_sin": ad,
        "polyval_example": float(polyval(0.5, [0.0, 0.0, 1.0])),
    }
