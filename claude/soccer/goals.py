"""A goal model for the Portuguese league: Poisson regression fitted with Newton's method. Written by Claude.

    home side's goals ~ Poisson(exp(attack(home) - defence(away) + usual + home edge))
    visitors' goals   ~ Poisson(exp(attack(away) - defence(home) + usual))

No formula gives the best ratings directly, because the exponential makes the equations nonlinear.
Newton's method gets there in a few steps, and each step is one linear system H d = g:
g is the slope of the log-likelihood and H is minus its matrix of second derivatives.

Every club starts a season with the ratings it ended the last one with, and the matches pull it
away from there. A promoted club starts with the average ratings of the clubs that left.
"""

import numpy as np
import pandas as pd

SPREAD = 0.3  # how far a rating can drift in a season, as a standard deviation
KEEP = 1.0    # how much of last season's ratings a club keeps
MIX = 0.5     # learn half from the goals and half from the chances created. All three are chosen in forecast.py
LEVEL_SPREAD = 0.05  # the usual number of goals and the home edge barely move from year to year
FIRST_GUESS = {"usual": 0.14, "home_edge": 0.22}  # about 1.15 goals away and 1.43 at home, before any data


def pairs(t):
    """One row per match, from the table with one row per team per match."""
    home, away = (t[t.home.eq(side)].set_index("match") for side in (1, 0))
    return pd.DataFrame({
        "season": home.season, "date": home.date, "home": home.team, "away": home.opponent,
        "home_goals": home.goals, "away_goals": home.conceded, "home_chances": home.chance_value, "away_chances": away.chance_value,
    }).reset_index(drop=True)


def matrix(matches, clubs):
    """Two rows per match, the home side's goals first. Columns: attacks, defences, usual level, home edge."""
    n, m, row = len(clubs), len(matches), np.arange(len(matches))
    place = {c: i for i, c in enumerate(clubs)}
    home, away = (matches[side].map(place).to_numpy() for side in ("home", "away"))
    X = np.zeros((2 * m, 2 * n + 2))
    for rows, scorer, other in ((row, home, away), (row + m, away, home)):
        X[rows, scorer] = 1
        X[rows, n + other] = -1
    X[:, -2] = 1
    X[:m, -1] = 1
    return X


def learn_from(matches, mix=MIX):
    goals, chances = (np.concatenate([matches[f"{side}_{kind}"] for side in ("home", "away")]).astype(float) for kind in ("goals", "chances"))
    return (1 - mix) * goals + mix * chances


def begin(last, clubs, keep=KEEP):
    """The ratings a season starts from. last is what end() returned a year earlier, or None."""
    if last is None:
        return np.array([0.0] * 2 * len(clubs) + list(FIRST_GUESS.values()))
    old = pd.DataFrame(last["clubs"], index=["attack", "defence"]).T
    now = old.reindex(clubs)
    left = old[~old.index.isin(clubs)].mean()
    return np.concatenate([keep * now.fillna(left).T.to_numpy().ravel(), [last["usual"], last["home_edge"]]])


def end(w, clubs):
    n = len(clubs)
    return {"usual": w[-2], "home_edge": w[-1], "clubs": {c: [w[i], w[n + i]] for i, c in enumerate(clubs)}}


def fit(X, y, guess, spread=SPREAD, start=None):
    """The most likely ratings, held near the guess. Returns them with the number of Newton steps."""
    pull = np.full(len(guess), spread**-2.0)
    pull[-2:] = LEVEL_SPREAD**-2.0
    w = guess if start is None else start
    for step in range(1, 51):
        expected = np.exp(X @ w)
        g = X.T @ (y - expected) - pull * (w - guess)
        H = (X.T * expected) @ X + np.diag(pull)
        d = np.linalg.solve(H, g)
        w = w + d
        if np.abs(d).max() < 1e-10:
            return w, step
    raise RuntimeError("Newton's method did not settle")


def expected_goals(matches, clubs, w):
    return np.exp(matrix(matches, clubs) @ w).reshape(2, -1)


def walk(matches, last, keep=KEEP, spread=SPREAD, mix=MIX):
    """Go through a season day by day: forecast the day's matches first, then learn from them.

    Returns expected goals for both sides of every match, the clubs, and the ratings at the end.
    """
    clubs = sorted(set(matches.home) | set(matches.away))
    guess = w = begin(last, clubs, keep)
    X, y, dates = matrix(matches, clubs), learn_from(matches, mix), np.tile(matches.date.to_numpy(), 2)
    rate = np.zeros(len(X))
    for day in np.unique(dates):
        today, before = dates == day, dates < day
        if before.any():
            w = fit(X[before], y[before], guess, spread, w)[0]
        rate[today] = np.exp(X[today] @ w)
    return rate.reshape(2, -1), clubs, fit(X, y, guess, spread, w)[0]


def chances(home, away, most=15):
    """Chance of a home win, a draw and an away win, if both sides' goals follow Poisson distributions."""
    k = np.arange(most + 1)
    ways = np.cumprod(np.maximum(k, 1)).astype(float)  # k factorial
    p, q = (np.exp(-r[:, None]) * r[:, None] ** k / ways for r in (np.asarray(home, float), np.asarray(away, float)))
    score = p[:, :, None] * q[:, None, :]
    h, a = np.indices(score.shape[1:])
    out = np.stack([score[:, h > a].sum(1), score[:, h == a].sum(1), score[:, h < a].sum(1)], axis=1)
    return out / out.sum(axis=1, keepdims=True)


def result(matches):
    """0 for a home win, 1 for a draw, 2 for an away win."""
    return 1 - np.sign(matches.home_goals - matches.away_goals).to_numpy()


def brier(p, happened):
    """Brier score per match for three outcomes: the squared misses added up. Lower is better."""
    return ((p - np.eye(3)[happened]) ** 2).sum(axis=1)
