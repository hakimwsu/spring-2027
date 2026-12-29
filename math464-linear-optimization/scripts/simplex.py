"""From-scratch two-phase tableau and revised simplex with Bland's rule.

Authored by Grok Bot.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

TOL = 1e-9


@dataclass
class SimplexResult:
    status: str
    x: np.ndarray
    fun: float
    nit: int
    method: str


def _prepare(A, b):
    A = np.array(A, dtype=float, copy=True)
    b = np.array(b, dtype=float, copy=True)
    for i in range(len(b)):
        if b[i] < 0:
            A[i] *= -1.0
            b[i] *= -1.0
    return A, b


def _bland_enter(reduced: np.ndarray) -> int | None:
    idx = np.where(reduced < -TOL)[0]
    return int(idx[0]) if len(idx) else None


def tableau_simplex_standard(c, A, b, max_iter: int = 20000) -> SimplexResult:
    c = np.asarray(c, dtype=float)
    A, b = _prepare(A, b)
    m, n = A.shape
    # Phase 1: minimize sum of artificials.
    tab = np.zeros((m + 1, n + m + 1))
    tab[:m, :n] = A
    tab[:m, n : n + m] = np.eye(m)
    tab[:m, -1] = b
    tab[m, n : n + m] = 1.0
    basis = list(range(n, n + m))
    for i, j in enumerate(basis):
        tab[m, :] -= tab[m, j] * tab[i, :]
    tab, basis, status, nit1 = _tableau_loop(tab, basis, max_iter)
    if status != "optimal":
        return SimplexResult(status, np.zeros(n), float("inf"), nit1, "tableau")
    x_full = _extract(tab, basis, n + m)
    if float(np.sum(x_full[n:])) > 1e-7:
        return SimplexResult("infeasible", np.zeros(n), float("inf"), nit1, "tableau")

    # Drive remaining artificials out of the basis when possible.
    for i, j in enumerate(list(basis)):
        if j < n:
            continue
        pivot_col = None
        for k in range(n):
            if abs(tab[i, k]) > TOL:
                pivot_col = k
                break
        if pivot_col is None:
            # Redundant row: keep a dummy artificial at zero.
            continue
        _pivot(tab, i, pivot_col)
        basis[i] = pivot_col

    # Phase 2 on original columns only.
    tab2 = np.zeros((m + 1, n + 1))
    tab2[:m, :n] = tab[:m, :n]
    tab2[:m, -1] = tab[:m, -1]
    basis2 = []
    used = set()
    for i, j in enumerate(basis):
        if j < n and j not in used:
            basis2.append(j)
            used.add(j)
        else:
            # Find a unit original column for this row if the stored basis was artificial.
            found = None
            for k in range(n):
                col = tab2[:m, k]
                if abs(col[i] - 1.0) <= 1e-7 and np.all(np.abs(np.delete(col, i)) <= 1e-7) and k not in used:
                    found = k
                    break
            if found is None:
                # Leave a placeholder; repair below.
                basis2.append(-1)
            else:
                basis2.append(found)
                used.add(found)
    if any(j < 0 for j in basis2) or len(set(basis2)) < m:
        repaired = _repair_basis(tab2[:m, :n], tab2[:m, -1])
        if repaired is None:
            return SimplexResult("numerical_failure", np.zeros(n), float("inf"), nit1, "tableau")
        tab2[:m, :], basis2 = repaired

    tab2[m, :n] = c
    tab2[m, -1] = 0.0
    for i, j in enumerate(basis2):
        tab2[m, :] -= tab2[m, j] * tab2[i, :]
    tab2, basis2, status2, nit2 = _tableau_loop(tab2, basis2, max_iter)
    x = _extract(tab2, basis2, n)
    return SimplexResult(status2, x, float(c @ x), nit1 + nit2, "tableau")


def _repair_basis(A, b):
    m, n = A.shape
    M = np.hstack([A.copy(), b.reshape(-1, 1)])
    basis = []
    row = 0
    for col in range(n):
        piv = None
        best = TOL
        for i in range(row, m):
            if abs(M[i, col]) > best:
                best = abs(M[i, col])
                piv = i
        if piv is None:
            continue
        M[[row, piv]] = M[[piv, row]]
        M[row] /= M[row, col]
        for i in range(m):
            if i != row:
                M[i] -= M[i, col] * M[row]
        basis.append(col)
        row += 1
        if row == m:
            break
    if row < m:
        return None
    tableau = np.zeros((m, n + 1))
    tableau[:, :n] = M[:, :n]
    tableau[:, -1] = M[:, -1]
    return tableau, basis


def _tableau_loop(tab, basis, max_iter):
    m = tab.shape[0] - 1
    n = tab.shape[1] - 1
    nit = 0
    for nit in range(1, max_iter + 1):
        enter = _bland_enter(tab[m, :n])
        if enter is None:
            return tab, basis, "optimal", nit
        ratios = []
        for i in range(m):
            if tab[i, enter] > TOL:
                ratios.append((tab[i, -1] / tab[i, enter], basis[i], i))
        if not ratios:
            return tab, basis, "unbounded", nit
        ratios.sort(key=lambda item: (item[0], item[1] if item[1] >= 0 else 10**9))
        leave = ratios[0][2]
        _pivot(tab, leave, enter)
        basis[leave] = enter
    return tab, basis, "iteration_limit", nit


def _pivot(tab, row, col) -> None:
    tab[row, :] /= tab[row, col]
    for i in range(tab.shape[0]):
        if i != row:
            tab[i, :] -= tab[i, col] * tab[row, :]


def _extract(tab, basis, n) -> np.ndarray:
    x = np.zeros(n)
    for i, j in enumerate(basis):
        if 0 <= j < n:
            x[j] = tab[i, -1]
    x[np.abs(x) < TOL] = 0.0
    return x


def revised_simplex_standard(c, A, b, max_iter: int = 20000) -> SimplexResult:
    c = np.asarray(c, dtype=float)
    A, b = _prepare(A, b)
    m, n = A.shape
    A1 = np.hstack([A, np.eye(m)])
    c1 = np.concatenate([np.zeros(n), np.ones(m)])
    basis = list(range(n, n + m))
    x1, status, nit1, basis = _revised_loop(c1, A1, b, basis, max_iter)
    if status != "optimal":
        return SimplexResult(status, np.zeros(n), float("inf"), nit1, "revised")
    if float(np.sum(x1[n:])) > 1e-7:
        return SimplexResult("infeasible", np.zeros(n), float("inf"), nit1, "revised")

    # Replace artificials still in the basis.
    for pos, j in enumerate(list(basis)):
        if j < n:
            continue
        B = A1[:, basis]
        for k in range(n):
            if k in basis:
                continue
            try:
                direction = np.linalg.solve(B, A1[:, k])
            except np.linalg.LinAlgError:
                continue
            if abs(direction[pos]) > TOL:
                basis[pos] = k
                break
    if any(j >= n for j in basis):
        # Drop redundant artificial rows if the remaining original columns span.
        keep_rows = [i for i, j in enumerate(basis) if j < n]
        if len(keep_rows) < m:
            A = A[keep_rows]
            b = b[keep_rows]
            m = len(keep_rows)
            basis = [basis[i] for i in keep_rows]
    if len(basis) != m or any(j >= n for j in basis):
        # Last resort: rebuild a nonsingular basis from original columns.
        rebuilt = _rebuild_revised_basis(A, b, n)
        if rebuilt is None:
            return SimplexResult("numerical_failure", np.zeros(n), float("inf"), nit1, "revised")
        basis = rebuilt

    x2, status2, nit2, _ = _revised_loop(c, A, b, basis, max_iter)
    x = x2[:n]
    return SimplexResult(status2, x, float(c @ x), nit1 + nit2, "revised")


def _rebuild_revised_basis(A, b, n):
    m = A.shape[0]
    basis = []
    for j in range(n):
        trial = basis + [j]
        if np.linalg.matrix_rank(A[:, trial], tol=1e-8) == len(trial):
            basis.append(j)
        if len(basis) == m:
            break
    if len(basis) != m:
        return None
    try:
        xb = np.linalg.solve(A[:, basis], b)
    except np.linalg.LinAlgError:
        return None
    if np.any(xb < -1e-6):
        return None
    return basis


def _revised_loop(c, A, b, basis, max_iter):
    m, n = A.shape
    basis = list(basis)
    x = np.zeros(n)
    nit = 0
    for nit in range(1, max_iter + 1):
        B = A[:, basis]
        try:
            xb = np.linalg.solve(B, b)
            y = np.linalg.solve(B.T, c[basis])
        except np.linalg.LinAlgError:
            return x, "numerical_failure", nit, basis
        xb = np.where(np.abs(xb) < TOL, 0.0, xb)
        if np.any(xb < -1e-6):
            return x, "numerical_failure", nit, basis
        reduced = c - A.T @ y
        for j in basis:
            reduced[j] = 0.0
        x[:] = 0.0
        for i, j in enumerate(basis):
            x[j] = max(float(xb[i]), 0.0)
        enter = _bland_enter(reduced)
        if enter is None:
            return x, "optimal", nit, basis
        try:
            direction = np.linalg.solve(B, A[:, enter])
        except np.linalg.LinAlgError:
            return x, "numerical_failure", nit, basis
        ratios = []
        for i, coeff in enumerate(direction):
            if coeff > TOL:
                ratios.append((xb[i] / coeff, basis[i], i))
        if not ratios:
            return x, "unbounded", nit, basis
        ratios.sort(key=lambda item: (item[0], item[1]))
        basis[ratios[0][2]] = enter
    return x, "iteration_limit", nit, basis


def solve_lp(c, A_eq, b_eq, method: str = "revised") -> SimplexResult:
    if method == "tableau":
        return tableau_simplex_standard(c, A_eq, b_eq)
    if method == "revised":
        return revised_simplex_standard(c, A_eq, b_eq)
    raise ValueError(method)
