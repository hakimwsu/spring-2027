"""Interpolation and numerical integration, written out by hand. Written by Claude.

Every function handles many curves at once: Y has one row per game and one column per known time.
"""

import numpy as np


def straight_lines(x, Y, t):
    """Join neighbouring points with straight lines."""
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(x) - 2)
    w = (t - x[i]) / (x[i + 1] - x[i])
    return (1 - w) * Y[:, i] + w * Y[:, i + 1]


def tridiagonal(low, mid, up, D):
    """Solve a tridiagonal system by elimination: one sweep down, one sweep back up."""
    mid, D = mid.copy(), D.copy()
    for i in range(1, len(mid)):
        factor = low[i] / mid[i - 1]
        mid[i] -= factor * up[i - 1]
        D[:, i] -= factor * D[:, i - 1]
    D[:, -1] /= mid[-1]
    for i in range(len(mid) - 2, -1, -1):
        D[:, i] = (D[:, i] - up[i] * D[:, i + 1]) / mid[i]
    return D


def cubic_spline(x, Y, t):
    """Natural cubic spline: cubics that meet with matching slope and bend, and no bend at the ends."""
    h, slope = np.diff(x), np.diff(Y, axis=1) / np.diff(x)
    bend = np.zeros_like(Y, dtype=float)
    if len(x) > 2:
        bend[:, 1:-1] = tridiagonal(h[:-1], 2 * (h[:-1] + h[1:]), h[1:], 6 * np.diff(slope, axis=1))
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(x) - 2)
    a, b = x[i + 1] - t, t - x[i]
    return (bend[:, i] * a**3 + bend[:, i + 1] * b**3) / (6 * h[i]) + (Y[:, i] / h[i] - bend[:, i] * h[i] / 6) * a + (
        Y[:, i + 1] / h[i] - bend[:, i + 1] * h[i] / 6) * b


def polynomial(x, Y, t):
    """The single polynomial of degree n through n + 1 points (Lagrange, in barycentric form)."""
    scale = 4 / (x[-1] - x[0])  # keeps the products below from overflowing
    weight = np.array([1 / np.prod(scale * (xi - np.delete(x, i))) for i, xi in enumerate(x)])
    away = t[:, None] - x
    exact = away == 0
    k = weight / np.where(exact, 1, away)
    out = (Y @ k.T) / k.sum(axis=1)
    row, column = np.nonzero(exact)
    out[:, row] = Y[:, column]
    return out


def divided_differences(x, y):
    """Newton's coefficients: the top row of the divided difference table."""
    c = np.array(y, dtype=float)
    for k in range(1, len(x)):
        c[k:] = (c[k:] - c[k - 1 : -1]) / (x[k:] - x[: -k])
    return c


def trapezoid(Y, h):
    return h * (Y.sum(axis=1) - (Y[:, 0] + Y[:, -1]) / 2)


def simpson(Y, h):
    """Weights 1, 4, 2, 4, ..., 4, 1. Needs an even number of steps."""
    return h / 3 * (Y[:, 0] + 4 * Y[:, 1:-1:2].sum(axis=1) + 2 * Y[:, 2:-1:2].sum(axis=1) + Y[:, -1])
