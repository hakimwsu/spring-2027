"""NBA team ratings by least squares, updated game by game with a QR factorization. Written by Claude.

    home side's winning margin = strength(home) - strength(away) + home court + rest + luck

Each game is one row of a matrix A and one number in b, and the ratings w are the least-squares
answer to A w = b. If A = QR, where the columns of Q are an orthonormal basis for the column
space of A, that answer solves the small triangular system R w = Q'b.

New games do not need a fresh start. Stack their rows under R and factor again: the result is
the same as refitting every game so far.
"""

import math

import numpy as np

KEEP = 0.7     # how much of last season's strength a club keeps
WEIGHT = 12    # last season counts like this many games of evidence. Both were chosen in analyze.py
FIRST_GUESS = (2.8, 2.0)  # points for home court and for facing a tired team, before any data
FIRST_WEIGHT = 25


def begin(last, keep=KEEP, weight=WEIGHT):
    """Start a season from last season's ratings, written as a few made-up rows of A and b."""
    guess = np.concatenate([keep * last[:-2], last[-2:]])
    R = np.diag(np.sqrt([weight] * (len(last) - 2) + [FIRST_WEIGHT] * 2))
    return R, R @ guess


def add_games(R, z, A, b):
    Q, R = np.linalg.qr(np.vstack([R, A]))
    return R, Q.T @ np.concatenate([z, b])


def matrix(games, clubs):
    """One row per game: +1 for the home club, -1 for the visitors, then home court and rest."""
    A = np.zeros((len(games), len(clubs) + 2))
    row = np.arange(len(games))
    A[row, [clubs.index(c) for c in games.home]] = 1
    A[row, [clubs.index(c) for c in games.away]] = -1
    A[:, -2] = 1 - games.neutral
    A[:, -1] = games.away_tired - games.home_tired
    return A


def walk(games, clubs, last, keep=KEEP, weight=WEIGHT):
    """Go through a season day by day: forecast the day's games first, then learn from them.

    Returns the expected home margin of every game and the ratings at the end.
    """
    R, z = begin(last, keep, weight)
    A = matrix(games, clubs)
    b = (games.home_points - games.away_points).to_numpy(float)
    dates = games.date.to_numpy()
    expected = np.zeros(len(games))
    for day in np.unique(dates):
        today = dates == day
        expected[today] = A[today] @ np.linalg.solve(R, z)
        R, z = add_games(R, z, A[today], b[today])
    return expected, np.linalg.solve(R, z)


def chance(expected, typical_miss):
    """Chance that the home side wins, if misses follow a bell curve."""
    return 0.5 * (1 + np.vectorize(math.erf, otypes=[float])(np.asarray(expected) / (typical_miss * math.sqrt(2))))
