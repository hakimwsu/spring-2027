"""The lap-time model and the pit-strategy maths. Written by Claude.

One lap by one driver is modelled as

    lap time = driver's own pace
             + tire compound offset
             + wear * (laps already done on this set)
             + fuel * (lap number)              <- cars get lighter, so this is negative
             + traffic (gap to the car ahead: under 1 s, 1-2 s, 2-3 s)
             + time lost letting a car past
             + noise

It is ordinary least squares. Standard errors are clustered by driver, because
one driver's laps are not independent of each other.
"""

from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
SLICKS = ["HARD", "MEDIUM", "SOFT"]
TRAFFIC = ["gap<1", "gap1-2", "gap2-3", "lapped", "passed"]
MIN_STINT = 8  # shortest stint the strategy search will consider


# ---------------------------------------------------------------- data


def load_laps(years=range(2022, 2027)):
    laps = pd.concat(
        [pd.read_csv(DATA / f"laps_{y}.csv", dtype={"status": str}).assign(year=y) for y in years],
        ignore_index=True,
    )
    return laps.assign(compound=laps.compound.fillna("None"))  # tire not recorded


def add_traffic(laps):
    """Measure, from the timing line, who each car was stuck behind on each lap.

    gap     seconds to the car physically ahead when the lap began (any car, even a lapped one)
    lapped  cars a lap or more up that got past during the lap (blue flags)
    passed  cars on the same lap that got past
    """
    d = laps.sort_values(["driver", "lap"]).reset_index(drop=True)
    start, end = d.start.to_numpy(), d.end.to_numpy()
    driver, lap = d.driver.to_numpy(object), d.lap.to_numpy()
    order = np.argsort(start, kind="stable")
    crossings = start[order]

    gap = np.full(len(d), np.nan)
    for k, i in enumerate(order):
        j = k - 1
        while j >= 0 and driver[order[j]] == driver[i]:
            j -= 1
        if j >= 0 and lap[i] > 1:
            gap[i] = start[i] - crossings[j]

    # If another car starts AND finishes a lap inside this lap, it overtook this car.
    lapped, passed = np.zeros(len(d)), np.zeros(len(d))
    for i in range(len(d)):
        first = np.searchsorted(crossings, start[i], side="right")
        last = np.searchsorted(crossings, end[i], side="left")
        for j in order[first:last]:
            if driver[j] != driver[i] and end[j] < end[i]:
                if lap[j] > lap[i]:
                    lapped[i] += 1
                else:
                    passed[i] += 1
    d["gap"], d["lapped"], d["passed"] = gap, lapped, passed
    d["age"] = d.tire_life - 1  # laps already completed on this set
    d["in_lap"] = d.pit_in.eq(1)
    d["out_lap"] = d.pit_out.eq(1) & d.lap.gt(1)
    return d


def clean_laps(d):
    """Normal green-flag racing laps only."""
    c = d[
        d.lap.gt(1) & ~d.in_lap & ~d.out_lap & d.status.eq("1")
        & d.compound.isin(SLICKS) & d[["time", "age", "gap"]].notna().all(axis=1)
    ]
    c = c[c.time < 1.07 * c.groupby("driver").time.transform("median")]
    c = c[c.groupby("compound").time.transform("size") >= 30]
    return c[c.groupby("driver").time.transform("size") >= 8].copy()


# ---------------------------------------------------------------- model


class LapModel:
    """Least-squares fit of the lap-time model for one race.

    by_compound=True gives each compound its own wear rate.
    traffic=False leaves the traffic terms out.
    """

    def __init__(self, clean, by_compound=False, traffic=True):
        self.by_compound, self.traffic = by_compound, traffic
        self.drivers = sorted(clean.driver.unique())
        self.compounds = [k for k in SLICKS if k in set(clean.compound)]
        wear = [f"wear_{k}" for k in self.compounds] if by_compound else ["wear"]
        self.names = (
            [f"driver_{x}" for x in self.drivers]
            + [f"offset_{k}" for k in self.compounds[1:]]
            + wear + ["fuel"] + (TRAFFIC if traffic else [])
        )
        self.X = self.design(clean)
        self.y = clean.time.to_numpy()
        self.groups = pd.factorize(clean.driver)[0]
        self.beta = np.linalg.lstsq(self.X, self.y, rcond=None)[0]
        self.b = pd.Series(self.beta, self.names)
        residual = self.y - self.X @ self.beta
        self.r2 = 1 - (residual**2).sum() / ((self.y - self.y.mean()) ** 2).sum()

    def design(self, laps, clear_air=False):
        who = laps.driver.to_numpy(object)[:, None] == np.array(self.drivers, object)
        tire = (laps.compound.to_numpy(object)[:, None] == np.array(self.compounds, object)).astype(float)
        age = laps.age.to_numpy(float)[:, None]
        parts = [who.astype(float), tire[:, 1:], tire * age if self.by_compound else age,
                 laps.lap.to_numpy(float)[:, None]]
        if self.traffic:
            g = laps.gap.to_numpy(float)
            t = np.c_[g <= 1, (g > 1) & (g <= 2), (g > 2) & (g <= 3), laps.lapped, laps.passed].astype(float)
            parts.append(np.zeros_like(t) if clear_air else t)
        return np.hstack(parts)

    def standard_errors(self):
        """Cluster-robust (by driver) standard errors."""
        residual = self.y - self.X @ self.beta
        bread = np.linalg.pinv(self.X.T @ self.X)
        n, k, g = *self.X.shape, self.groups.max() + 1
        scores = np.zeros((g, k))
        np.add.at(scores, self.groups, self.X * residual[:, None])
        v = bread @ (scores.T @ scores) @ bread * g / (g - 1) * (n - 1) / (n - k)
        return pd.Series(np.sqrt(np.diag(v)), self.names)

    def tire_cost(self, n_laps):
        """Seconds lost to tires over a stint of 0..n_laps laps, for each compound."""
        n = np.arange(n_laps + 1)
        return {
            k: (self.b[f"offset_{k}"] if i else 0.0) * n
            + (self.b[f"wear_{k}"] if self.by_compound else self.b["wear"]) * n * (n - 1) / 2
            for i, k in enumerate(self.compounds)
        }


def green_stops(d, model):
    """Every stop whose in-lap and out-lap were both under green.

    Returns a table (driver, lap, time of the two laps together) and the matching
    design rows, so that loss = time - rows @ coefficients.
    """
    table, rows = [], []
    for driver, g in d[d.driver.isin(model.drivers)].groupby("driver"):
        g = g.set_index("lap")
        for lap in g.index[g.in_lap]:
            if lap == 1 or lap + 1 not in g.index:
                continue
            two = g.loc[[lap, lap + 1]]
            if two.status.eq("1").all() and two.compound.isin(model.compounds).all() and two.time.notna().all():
                two = two.reset_index().assign(driver=driver)
                table.append((driver, lap, two.time.sum()))
                rows.append(model.design(two, clear_air=True).sum(axis=0))
    return pd.DataFrame(table, columns=["driver", "lap", "time"]), np.array(rows)


def pit_losses(d, model):
    """Time each green-flag stop cost, compared with the model's clear-air laps."""
    table, rows = green_stops(d, model)
    return table.assign(loss=table.time - rows @ model.beta) if len(table) else table.assign(loss=[])


# ---------------------------------------------------------------- strategy


def stop_index(wear, n_laps, pit_loss):
    """S = wear * laps^2 / (2 * pit loss). One stop is best below 6, two from 6 to 12, three from 12 to 20."""
    return wear * n_laps**2 / (2 * pit_loss)


def best_stops(s):
    """Number of stops (at least one, as the rules require) that minimises S/(k+1) + k."""
    k = np.arange(1, 8)
    return int(k[np.argmin(s / (k + 1) + k)])


def search(cost, n_laps, pit_loss, compounds=("HARD", "MEDIUM")):
    """Best one-stop and two-stop race, trying every pit lap. Two compounds must be used."""
    a, b = compounds
    n = np.arange(MIN_STINT, n_laps - MIN_STINT + 1)
    one = cost[a][n] + cost[b][n_laps - n] + pit_loss
    best_one = {"time": one.min(), a: int(n[one.argmin()]), b: int(n_laps - n[one.argmin()])}
    i, j = np.meshgrid(n, n, indexing="ij")
    ok = n_laps - i - j >= MIN_STINT
    i, j = i[ok], j[ok]
    best_two = {"time": np.inf}
    for twice, once in ((a, b), (b, a)):
        two = cost[twice][i] + cost[twice][j] + cost[once][n_laps - i - j] + 2 * pit_loss
        m = two.argmin()
        if two[m] < best_two["time"]:
            best_two = {"time": two[m], "stints": sorted([int(i[m]), int(j[m]), int(n_laps - i[m] - j[m])]),
                        "used_twice": twice}
    return best_one, best_two
