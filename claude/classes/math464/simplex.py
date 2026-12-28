"""The simplex method, written out by hand, and the linear programs that rate teams with it. Written by Claude."""

import numpy as np


def simplex(A, b, c, basis, rule="largest", tolerance=1e-9):
    """Minimize c'x with Ax = b and x >= 0, starting from a vertex.

    basis lists one column per row, and those columns must give a feasible start. Each step:
      1. find a variable that would lower the total if it grew from zero (negative reduced cost)
      2. raise it until some basic variable hits zero (ratio test)
      3. swap the two, which moves to a neighbouring vertex
    rule "largest" enters the most negative reduced cost. rule "bland" enters the first negative one,
    which is slower but can never go around in circles. "largest" switches to it while it is stuck.
    """
    m = len(b)
    basis = np.array(basis)
    T = np.linalg.solve(A[:, basis], np.column_stack([A, b]))  # the tableau, seen from the starting vertex
    cost = np.append(c, 0.0) - c[basis] @ T  # reduced costs, with minus the total at the end
    path, stuck = [-cost[-1]], 0
    while True:
        ready = np.flatnonzero(cost[:-1] < -tolerance)
        if not len(ready):
            break
        enter = ready[0] if rule == "bland" or stuck > 2 * m else ready[cost[ready].argmin()]
        column = T[:, enter]
        up = column > tolerance
        if not up.any():
            raise ValueError("the total can fall forever")
        ratio = np.full(m, np.inf)
        ratio[up] = T[up, -1] / column[up]
        tied = np.flatnonzero(ratio <= ratio.min() + 1e-12)
        leave = tied[basis[tied].argmin()]
        T[leave] /= T[leave, enter]
        others = T[:, enter].copy()
        others[leave] = 0
        T -= np.outer(others, T[leave])
        cost -= cost[enter] * T[leave]
        basis[leave] = enter
        stuck = stuck + 1 if ratio.min() < 1e-12 else 0  # a degenerate step changes the basis but not the total
        path.append(-cost[-1])
    x = np.zeros(A.shape[1])
    x[basis] = T[:, -1]
    return {"x": x, "total": -cost[-1], "pivots": len(path) - 1, "path": path, "basis": basis,
            "dual": np.linalg.solve(A[:, basis].T, c[basis])}


def design(g, names, home_court=True):
    """One row per game: +1 for the home team, -1 for the visitors, then home court."""
    at = {n: i for i, n in enumerate(names)}
    M = np.zeros((len(g), len(names) + home_court))
    row = np.arange(len(g))
    M[row, [at[h] for h in g.home]] = 1
    M[row, [at[a] for a in g.away]] = -1
    if home_court:
        M[:, -1] = g.home_court
    return M


def least_absolute(M, margin, rule="largest", start=None):
    """Ratings with the smallest total miss, as a linear program.

    A miss is split into two parts that cannot be negative: over (the home side did better than its
    rating says) and under. Minimize the sum of over + under, where
        M r + over - under = margin.
    Ratings may be negative, so each is written as plus - minus. The first team is fixed at 0, because
    only differences matter. Rating everyone 0 gives a starting vertex, so no phase one is needed.
    """
    free = M[:, 1:]
    m, n = free.shape
    A = np.hstack([free, -free, np.eye(m), -np.eye(m)])
    c = np.concatenate([np.zeros(2 * n), np.ones(2 * m)])
    if start is None:
        basis = 2 * n + np.arange(m) + m * (margin < 0)
    else:  # yesterday's answer, plus one row for each new game
        old, k = start["basis"], len(start["basis"])
        basis = np.where(old < 2 * n + k, old, old + m - k)
        r = start["x"][:n] - start["x"][n : 2 * n]
        late = np.arange(k, m)
        basis = np.concatenate([basis, 2 * n + late + m * (margin[late] - free[late] @ r < 0)])
    s = simplex(A, margin, c, basis, rule)
    r = np.concatenate([[0], s["x"][:n] - s["x"][n : 2 * n]])
    s["ratings"] = centre(r, M)
    s["miss"] = margin - M @ r
    return s


def centre(r, M):
    """Shift the ratings so the average team is 0. A last column with no -1 in it is home court, not a team."""
    teams = M.shape[1] - (1 if (M[:, -1] >= 0).all() else 0)
    r = r.copy()
    r[:teams] -= r[:teams].mean()
    return r


def least_squares(M, margin):
    """Ratings with the smallest total squared miss, averaging 0."""
    zero_sum = np.append(np.ones(M.shape[1] - 1), 0)
    return np.linalg.lstsq(np.vstack([M, zero_sum]), np.append(margin, 0), rcond=None)[0]


def smallest_worst_miss(M, margin):
    """Ratings that make the single worst miss as small as possible: another linear program, solved by HiGHS."""
    from scipy.optimize import linprog

    m, n = M.shape
    one = np.ones((m, 1))
    s = linprog(np.append(np.zeros(n), 1), A_ub=np.block([[M, -one], [-M, -one]]), b_ub=np.concatenate([margin, -margin]),
                bounds=[(0, 0)] + [(None, None)] * (n - 1) + [(0, None)], method="highs")
    return centre(s.x[:n], M)
