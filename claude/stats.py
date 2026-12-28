"""The regression used by both the soccer and the NBA study. Written by Claude."""

import numpy as np
import pandas as pd


class Regression:
    """Least squares with a separate level for every club-season and every opponent-season.

    The data needs the columns club, rival and match, one row per team per match.
    Standard errors are clustered two ways: by club-season, because a club's matches are
    related, and by match, because the two teams' rows are mirror images of each other.
    """

    def __init__(self, d, controls, team_level="club"):
        fixed = [pd.get_dummies(d[team_level]).to_numpy(float), pd.get_dummies(d.rival).to_numpy(float)[:, 1:]]
        self.d, self.names = d, controls
        self.Z = np.hstack([d[controls].to_numpy(float)] + fixed)
        self.inverse = np.linalg.pinv(self.Z.T @ self.Z)
        self.clubs, self.matches = pd.factorize(d.club)[0], pd.factorize(d.match)[0]

    def fit(self, outcome):
        y = self.d[outcome].to_numpy(float)
        b = self.inverse @ (self.Z.T @ y)
        k = len(self.names)
        rows = (self.Z * (y - self.Z @ b)[:, None]) @ self.inverse[:, :k]  # each row's pull on the answer

        def spread(groups):
            total = np.zeros((groups.max() + 1, k))
            np.add.at(total, groups, rows)
            return total.T @ total

        v = spread(self.clubs) + spread(self.matches) - rows.T @ rows
        return pd.Series(b[:k], self.names), pd.DataFrame(v, self.names, self.names)


def difference(b, v, first, second):
    """Effect of first minus effect of second, with a 95% range."""
    gap = b[first] - b[second]
    se = np.sqrt(v.loc[first, first] + v.loc[second, second] - 2 * v.loc[first, second])
    return {"gap": gap, "gap_low": gap - 1.96 * se, "gap_high": gap + 1.96 * se}


def compare(reg, outcome, first="top_missing", second="other_missing"):
    b, v = reg.fit(outcome)
    return {"top": b[first], "top_se": np.sqrt(v.loc[first, first]), "other": b[second],
            "other_se": np.sqrt(v.loc[second, second]), **difference(b, v, first, second)}


def effect(t, outcome, cause, extra=()):
    """Effect of one more unit of cause inside a club-season, opponent and venue allowed for."""
    b, v = Regression(t, [cause, *extra, "home"]).fit(outcome)
    se = np.sqrt(v.loc[cause, cause])
    return {"effect": b[cause], "low": b[cause] - 1.96 * se, "high": b[cause] + 1.96 * se}
