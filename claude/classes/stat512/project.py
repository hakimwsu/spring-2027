"""STAT 512 project: tired legs, thin air and empty arenas in the NBA. Written by Claude.

    python project.py      about 5 seconds, from the saved data

Writes results/ and figures/. The daily update calls daily() to refresh the last part of README.md.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CLAUDE = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(CLAUDE)]
from games import load, put_daily, table

OUT, FIG = HERE / "results", HERE / "figures"
HIGH = ["Nuggets", "Jazz"]  # Denver and Salt Lake City, the two arenas far above sea level
EMPTY = 2021  # the 2020-21 season, played mostly without crowds


def save(d, name):
    d.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


class Model:
    """Least squares with the treatments first and the blocks after them.

    A block is one team in one season. A game gets +1 for the home block and -1 for the visitors, so the
    treatments are judged after the strength of both teams has been taken out.
    """

    def __init__(self, y, treatments, blocks=None):
        self.k = treatments.shape[1]
        X = treatments if blocks is None else np.hstack([treatments, blocks])
        self.inverse = np.linalg.pinv(X.T @ X)
        b = self.inverse @ (X.T @ y)
        self.sse = float(((y - X @ b) ** 2).sum())
        self.df = len(y) - np.linalg.matrix_rank(X)
        self.variance = self.sse / self.df
        self.effect = b[: self.k]
        self.cov = self.variance * self.inverse[: self.k, : self.k]

    def contrast(self, weights):
        """Estimate, standard error, t and two-sided p for a weighted sum of the treatments."""
        from scipy.stats import t

        w = np.asarray(weights, dtype=float)
        value, se = w @ self.effect, np.sqrt(w @ self.cov @ w)
        return {"estimate": value, "se": se, "t": value / se, "p": 2 * t.sf(abs(value / se), self.df)}


def f_test(small, big):
    """Do the extra treatments in the big model explain more than chance would?"""
    from scipy.stats import f

    d = small.df - big.df
    value = (small.sse - big.sse) / d / big.variance
    return {"F": value, "df": [int(d), int(big.df)], "p": f.sf(value, d, big.df)}


def block_matrix(g):
    names = sorted({f"{s}|{t}" for side in ("home", "away") for s, t in zip(g.season, g[side])})
    at = {n: i for i, n in enumerate(names)}
    B = np.zeros((len(g), len(names)))
    row = np.arange(len(g))
    B[row, [at[f"{s}|{t}"] for s, t in zip(g.season, g.home)]] = 1
    B[row, [at[f"{s}|{t}"] for s, t in zip(g.season, g.away)]] = -1
    return B


def study():
    for d in (OUT, FIG):
        d.mkdir(exist_ok=True)
    g = pd.read_csv(CLAUDE / "nba/data/games.csv")
    g = g[g.neutral.eq(0)].reset_index(drop=True)
    y = (g.home_points - g.away_points).to_numpy(float)
    one, home, away = np.ones(len(g)), g.home_tired.to_numpy(float), g.away_tired.to_numpy(float)
    B = block_matrix(g)

    # 1. Tired legs: two factors with two levels each
    cells = g.assign(margin=y).groupby(["home_tired", "away_tired"]).margin.agg(["size", "mean", "std"]).reset_index()
    save(cells, "cells")
    factorial = np.column_stack([one, home, away, home * away])
    plain, blocked = Model(y, factorial), Model(y, factorial, B)
    additive = Model(y, factorial[:, :3], B)
    out = {"games": len(g), "teams_seasons": B.shape[1], "tired": {
        "home_tired": additive.contrast([0, 1, 0]), "away_tired": additive.contrast([0, 0, 1]), "interaction": blocked.contrast([0, 0, 0, 1]),
        "same_size": additive.contrast([0, 1, 1]),
        "residual_sd_without_blocks": plain.variance**0.5, "residual_sd_with_blocks": blocked.variance**0.5,
        "efficiency": plain.variance / blocked.variance}}

    # 2. Thirty arenas
    names = sorted(g.home.unique())
    A = (g.home.to_numpy()[:, None] == np.array(names)).astype(float)
    tired = np.column_stack([home, away])
    arenas = Model(y, np.hstack([A, tired]), B)
    same = Model(y, np.column_stack([one, tired]), B)
    zeros = [0, 0]
    rows = []
    for i, n in enumerate(names):
        w = np.full(30, -1 / 29)
        w[i] = 1
        rows.append({"team": n, "home_edge": arenas.effect[i], "se": arenas.cov[i, i] ** 0.5, **{f"against_rest_{k}": v for k, v in arenas.contrast([*w, *zeros]).items()}})
    edges = pd.DataFrame(rows).sort_values("home_edge", ascending=False)
    save(edges, "arenas")
    high = np.array([n in HIGH for n in names])
    smallest = edges.against_rest_p.min()
    out["arenas"] = {
        "average_edge": arenas.effect[:30].mean(), "all_equal": f_test(same, arenas), "best": edges.team.iloc[0], "best_edge": edges.home_edge.iloc[0],
        "smallest_p": smallest, "bonferroni_line": 0.05 / 30, "chance_one_of_30_looks_this_special": 1 - (1 - smallest) ** 30,
        "altitude": arenas.contrast([*np.where(high, 1 / high.sum(), -1 / (~high).sum()), *zeros]),
        "high_average": arenas.effect[:30][high].mean(), "rest_average": arenas.effect[:30][~high].mean(),
        "games_per_arena": len(g) / 30,
    }

    # 3. Ten seasons, one of them without crowds
    seasons = sorted(g.season.unique())
    S = (g.season.to_numpy()[:, None] == np.array(seasons)).astype(float)
    by_season = Model(y, np.hstack([S, tired]), B)
    save(pd.DataFrame({"season": seasons, "home_edge": by_season.effect[:10], "se": np.sqrt(np.diag(by_season.cov)[:10])}), "seasons")
    empty = np.array([s == EMPTY for s in seasons])
    line = np.arange(10) - 4.5
    out["seasons"] = {
        "all_equal": f_test(same, by_season), "empty_edge": by_season.effect[:10][empty][0], "other_average": by_season.effect[:10][~empty].mean(),
        "empty_against_rest": by_season.contrast([*np.where(empty, 1, -1 / 9), *zeros]),
        "trend_per_season": by_season.contrast([*(line / (line**2).sum()), *zeros]),
    }

    # 4. How many games would it take?
    from scipy.stats import norm

    need = norm.ppf(0.975) + norm.ppf(0.8)
    sd = arenas.variance**0.5
    out["power"] = {"sd": sd, "games_to_see_1_point": (need * sd) ** 2, "games_to_see_2_points": (need * sd / 2) ** 2,
                    "smallest_visible_with_one_arena": need * edges.se.mean()}
    (OUT / "summary.json").write_text(json.dumps(out, indent=2, default=lambda v: v.item()) + "\n")
    draw(out, cells, edges)
    return out


# ---------------------------------------------------------------- charts


def draw(out, cells, edges):
    from style import BLUE, GRAY, INK, ORANGE, SOFT, chart, dots, finish

    fig, ax = chart("Tired legs cost about 2 points on either side", "Average winning margin of the home team, 11,864 games", (7.6, 4.8))
    for tired, color, label in ((0, BLUE, "Home team rested"), (1, ORANGE, "Home team tired")):
        c = cells[cells.home_tired.eq(tired)]
        ax.vlines([0, 1], c["mean"] - 1.96 * c["std"] / np.sqrt(c["size"]), c["mean"] + 1.96 * c["std"] / np.sqrt(c["size"]), color=color, lw=2)
        ax.plot([0, 1], c["mean"], color=color, lw=2)
        dots(ax, [0, 1], c["mean"], color, 90)
        ax.annotate(label, (1, c["mean"].iloc[1]), (14, -4), textcoords="offset points", fontsize=11, color=INK)
    ax.axhline(0, color=SOFT, lw=1)
    ax.set(xticks=[0, 1], xlim=(-0.25, 1.6), ylabel="Home margin (points)")
    ax.set_xticklabels(["Visitors rested", "Visitors tired"], color=INK)
    finish(fig, FIG / "1_tired_legs.png")

    e = edges.sort_values("home_edge").reset_index(drop=True)
    fig, ax = chart("The two high-altitude teams top the list", "Points gained by playing at home, with 95% range", (7.2, 9.4), "x")
    ax.texts[0].set_y(1.014)
    high = e.team.isin(HIGH)
    for mask, color in ((~high, GRAY), (high, ORANGE)):
        ax.hlines(e.index[mask], (e.home_edge - 1.96 * e.se)[mask], (e.home_edge + 1.96 * e.se)[mask], color=color, lw=2)
        dots(ax, e.home_edge[mask], e.index[mask], color, 70)
    average = out["arenas"]["average_edge"]
    ax.axvline(average, color=SOFT, lw=1.2, ls=(0, (6, 4)))
    ax.text(average + 0.1, -1.55, f"average {average:.1f}", color=SOFT, fontsize=10)
    ax.set(yticks=e.index, ylim=(-1.9, 29.8), xlabel="Home edge (points)")
    ax.set_yticklabels(e.team, color=INK)
    finish(fig, FIG / "2_arenas.png")


# ---------------------------------------------------------------- daily


def daily():
    """Refresh the last part of the page with every game so far. Returns one line for the live page."""
    g = load("NBA", live=True)
    busy = {(d + pd.Timedelta(days=1), t) for side in ("home", "away") for d, t in zip(g.date, g[side])}
    for side in ("home", "away"):
        g[f"{side}_tired"] = [(d, t) in busy for d, t in zip(g.date, g[side])]
    g = g[g.neutral.eq(0)]
    old = pd.read_csv(OUT / "cells.csv")
    rows = []
    for c in old.itertuples():
        now = g[g.home_tired.eq(bool(c.home_tired)) & g.away_tired.eq(bool(c.away_tired))]
        what = {(0, 0): "Both rested", (0, 1): "Only visitors tired", (1, 0): "Only home team tired", (1, 1): "Both tired"}[(c.home_tired, c.away_tired)]
        rows.append((what, f"{c.mean:+.1f}", f"{now.margin.mean():+.1f}" if len(now) else "", len(now)))
    last = g.date.max()
    average = g.margin.mean()
    put_daily(HERE / "README.md", [
        f"Through {last:%B} {last.day}, home teams have won by {average:+.1f} points on average this season, over {len(g)} games.", "",
        *table(["Average home margin", "Ten seasons", "This season", "Games"], rows), "",
        "Small groups swing a lot: with 50 games, an average can be off by 4 points through luck alone."])
    return f"home teams are {average:+.1f} points better than their visitors this season"


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, default=lambda v: v.item()))
