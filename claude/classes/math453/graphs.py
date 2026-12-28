"""Graph theory tools, written out by hand. Written by Claude.

A league is a directed graph: one dot per team, and an arrow from the winner to the loser of every game.
W[i, j] is the number of times team i beat team j. Draws have no arrow.
"""

from collections import deque
from itertools import combinations

import numpy as np


def win_matrix(g, names):
    at = {n: i for i, n in enumerate(names)}
    W = np.zeros((len(names), len(names)), dtype=int)
    for r in g.itertuples():
        if r.margin:
            win, lose = (r.home, r.away) if r.margin > 0 else (r.away, r.home)
            W[at[win], at[lose]] += 1
    return W


def reachable(W):
    """Warshall's algorithm: which teams can team i reach by following arrows?"""
    R = (W > 0) | np.eye(len(W), dtype=bool)
    for k in range(len(W)):
        R |= np.outer(R[:, k], R[k])
    return R


def levels(W):
    """Strong components, best first. Two teams share one when each can reach the other."""
    R = reachable(W)
    both = R & R.T
    groups = {tuple(np.flatnonzero(row)) for row in both}
    return sorted(groups, key=lambda c: -R[c[0]].sum())  # whoever reaches more teams stands higher


def trios(W):
    """Every circle of three: A beat B, B beat C, C beat A."""
    B = W > 0
    return [(i, j, k) for i, j, k in combinations(range(len(W)), 3)
            if (B[i, j] and B[j, k] and B[k, i]) or (B[i, k] and B[k, j] and B[j, i])]


def steps(W):
    """Breadth-first search from every team: how many wins must be chained to get from i to j?"""
    n = len(W)
    D = np.full((n, n), -1)
    for i in range(n):
        D[i, i], line = 0, deque([i])
        while line:
            u = line.popleft()
            for v in np.flatnonzero(W[u]):
                if D[i, v] < 0:
                    D[i, v] = D[i, u] + 1
                    line.append(v)
    return D


def chain(W, a, b):
    """One shortest chain of wins from a to b."""
    before, line = {a: None}, deque([a])
    while line:
        u = line.popleft()
        for v in np.flatnonzero(W[u]):
            if v not in before:
                before[v] = u
                line.append(v)
    path = [b]
    while before.get(path[-1]) is not None:
        path.append(before[path[-1]])
    return path[::-1] if b in before else None


def blocking_set(B):
    """Hall's theorem. In a full circle every team needs its own team to beat.

    Tries to give each team a different victim with augmenting paths. If that fails, returns a set of
    teams that together have beaten too few different teams, and the teams they have beaten.
    """
    owner = {}

    def give(i, tried):
        for j in np.flatnonzero(B[i]):
            if j not in tried:
                tried.add(j)
                if j not in owner or give(owner[j], tried):
                    owner[j] = i
                    return True
        return False

    for i in range(len(B)):
        tried = set()
        if not give(i, tried):
            return sorted({i} | {owner[j] for j in tried}), sorted(tried)
    return None


def full_circle(W, limit=200_000):
    """A Hamiltonian cycle: a circle of wins through every team once. Returns None if there is none.

    Backtracking: extend the chain to the team with the fewest ways onward, and step back at a dead end.
    """
    B = W > 0
    n = len(B)
    if len(levels(W)) > 1 or blocking_set(B) or blocking_set(B.T):
        return None
    start = int(B.sum(axis=1).argmin())
    path, free, tries = [start], np.ones(n, dtype=bool), 0
    free[start] = False

    def extend():
        nonlocal tries
        tries += 1
        if tries > limit:
            raise RuntimeError("search limit reached")
        u = path[-1]
        if len(path) == n:
            return bool(B[u, start])
        if not free[B[:, start]].any():  # someone left must still be able to beat the first team
            return False
        for v in sorted(np.flatnonzero(B[u] & free), key=lambda v: (B[v] & free).sum()):
            free[v] = False
            path.append(int(v))
            if extend():
                return True
            path.pop()
            free[v] = True
        return False

    return path if extend() else None


def pagerank(W, damping=0.85, tolerance=1e-12):
    """Every loss is a vote for the winner, and votes from strong teams count more.

    The scores are the eigenvector of a matrix whose columns add to 1, found by power iteration.
    """
    n, losses = len(W), W.sum(axis=0)
    votes = np.where(losses > 0, W / np.maximum(losses, 1), 1 / n)
    x = np.full(n, 1 / n)
    while True:
        new = damping * votes @ x + (1 - damping) / n
        if np.abs(new - x).sum() < tolerance:
            return new
        x = new


def fewest_upsets(W):
    """The ranking with the fewest upsets, as an integer program solved by HiGHS.

    y[i, j] is 1 when i is ranked above j. Every trio needs y_ij + y_jk - y_ik between 0 and 1, which
    is what stops the ranking itself from going in a circle.
    Returns the order, the number of upsets, and the lower bound from the linear program without whole numbers.
    """
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import lil_matrix

    n = len(W)
    at = {p: k for k, p in enumerate(combinations(range(n), 2))}
    cost = np.array([W[j, i] - W[i, j] for i, j in at], dtype=float)
    A = lil_matrix((n * (n - 1) * (n - 2) // 6, len(at)))
    for row, (i, j, k) in enumerate(combinations(range(n), 3)):
        A[row, at[i, j]] = A[row, at[j, k]] = 1
        A[row, at[i, k]] = -1
    rules = LinearConstraint(A.tocsr(), 0, 1)
    base = sum(W[i, j] for i, j in at)
    whole = milp(cost, constraints=rules, integrality=np.ones(len(at)), bounds=Bounds(0, 1))
    loose = milp(cost, constraints=rules, bounds=Bounds(0, 1))
    above = np.zeros(n)
    for (i, j), k in at.items():
        above[i] += round(whole.x[k])
        above[j] += 1 - round(whole.x[k])
    return np.argsort(-above, kind="stable"), int(round(whole.fun + base)), loose.fun + base
