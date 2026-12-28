"""Run the NBA analysis and write everything to results/. Written by Claude.

  1. missing    what changes when a club's top passer sits out?
  2. winning    do clubs that pass more win more?
  3. forecast   choose the rating settings on 2018-2022, then test them on 2023-2026

"Top passer" means the regular with the most assists per 36 minutes, because box scores do not count passes.
"""

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from model import FIRST_GUESS, KEEP, WEIGHT, begin, chance, matrix, walk
from stats import Regression, compare, difference

DATA, OUT = HERE / "data", HERE / "results"
TUNE, TEST = range(2018, 2023), range(2023, 2027)


def save(table, name):
    table.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def load():
    g = pd.read_csv(DATA / "games.csv", parse_dates=["date"])
    r = pd.read_csv(DATA / "regulars.csv")
    return g, prepare(pd.read_csv(DATA / "team_games.csv", parse_dates=["date"]), r), r


def prepare(t, r):
    t = t.assign(club=t.season.astype(str) + "|" + t.team, rival=t.season.astype(str) + "|" + t.opponent, match=t.game,
                 margin=t.points - t.conceded, assist_rate=100 * t.assists / t.baskets)
    t["win"] = (t.margin > 0).astype(int)
    both = r[r.top_passer.eq(1)].set_index(["season", "team"]).top_scorer
    t["one_star"] = both.reindex(pd.MultiIndex.from_frame(t[["season", "team"]])).to_numpy()  # top passer is also top scorer
    t["other_missing"] = t.others_missing + t.scorer_missing * (1 - t.one_star)  # any regular but the top passer
    return t


# ---------------------------------------------------------------- 1

SETTING = ["not_there", "home", "tired", "rival_tired"]
SPLIT = ["passer_missing", "scorer_missing", "others_missing"]


def missing(t, r):
    simple = Regression(t, ["passer_missing", "other_missing"] + SETTING)
    effects = {y: compare(simple, y, "passer_missing", "other_missing") for y in ("margin", "win", "assists", "assist_rate")}
    two = t[t.one_star.eq(0)]
    b, v = Regression(two, SPLIT + SETTING).fit("margin")
    se = np.sqrt(np.diag(v))
    split = {name: {"cost": b[name], "se": se[i]} for i, name in enumerate(SPLIT)}

    # Late in the season some clubs rest players or lose on purpose, so one check stops before that.
    cut = pd.to_datetime(np.where(t.season.eq(2021), "2021-04-01", t.season.astype(str) + "-02-20"))
    early, plain = t[t.date < cut], ["passer_missing", "other_missing"]
    versions = [
        ("Main version", t, plain),
        ("Seasons 2016-17 to 2020-21", t[t.season <= 2021], plain),
        ("Seasons 2021-22 to 2025-26", t[t.season > 2021], plain),
        ("Games before late February", early, plain),
        ("Clubs whose top passer is not their top scorer", two, SPLIT),
        ("All clubs, top scorer counted separately", t, SPLIT),
    ]
    rows = []
    for name, d, causes in versions:
        c = compare(Regression(d, causes + SETTING), "margin", "passer_missing", causes[-1])
        rows.append({"version": name, "team_games": len(d), "passer": c["top"], "another_regular": c["other"],
                     "gap": c["gap"], "low": c["gap_low"], "high": c["gap_high"]})
    save(pd.DataFrame(rows), "missing_checks")
    top, rest = r[r.top_passer.eq(1)], r[r.top_passer.eq(0) & r.top_scorer.eq(0)]
    usual = (top.assists / top.games).mean()
    return {"club_seasons": len(top), "games_missed": int(t.passer_missing.sum()), "effects": effects,
            "his_points_per_36": top.points_per_36.mean(), "other_regulars_points_per_36": rest.points_per_36.mean(),
            "his_assists_per_game": usual, "share_replaced": 1 + effects["assists"]["top"] / usual,
            "clubs_with_two_different_players": int(top.top_scorer.eq(0).sum()), "two_players": split,
            "scorer_minus_passer": difference(b, v, "scorer_missing", "passer_missing"),
            "passer_minus_other": difference(b, v, "passer_missing", "others_missing")}


# ---------------------------------------------------------------- 2


def more_assists(t):
    """In games where one side has more assists, how often does it win?"""
    x = t.merge(t[["match", "team", "assists"]].rename(columns={"team": "opponent", "assists": "rival_assists"}), on=["match", "opponent"])
    x = x[x.assists > x.rival_assists]
    return {"games": len(x), "won": int(x.win.sum()), "share": x.win.mean()}


def winning(t):
    c = t.groupby("club").agg(margin=("margin", "mean"), assists=("assists", "mean"), assist_rate=("assist_rate", "mean"))
    n = len(c)
    low = [np.tanh(np.arctanh(c.assist_rate.corr(c.margin)) + s * 1.96 / np.sqrt(n - 3)) for s in (-1, 1)]
    return {"side_with_more_assists": more_assists(t), "club_seasons": n, "assists_vs_margin": c.assists.corr(c.margin),
            "assist_rate_vs_margin": c.assist_rate.corr(c.margin), "assist_rate_low": low[0], "assist_rate_high": low[1]}


# ---------------------------------------------------------------- 3


def run(seasons, clubs, keep=KEEP, weight=WEIGHT):
    """Forecast season after season. Each season's typical miss comes from the three before it."""
    last = np.array([0.0] * len(clubs) + list(FIRST_GUESS))
    rows, misses = [], {}
    for year, g in seasons.items():
        expected, last = walk(g, clubs, last, keep, weight)
        margin = (g.home_points - g.away_points).to_numpy(float)
        before = [m for y, m in misses.items() if y >= year - 3]
        if before:
            typical = np.sqrt(np.mean(np.concatenate(before) ** 2))
            rows.append(pd.DataFrame({"season": year, "expected": expected, "margin": margin, "chance": chance(expected, typical)}))
        misses[year] = margin - expected
    typical = np.sqrt(np.mean(np.concatenate([misses[y] for y in list(seasons)[-3:]]) ** 2))
    return pd.concat(rows), last, typical


def score(f):
    won = f.margin > 0
    return {"games": len(f), "right": ((f.chance > 0.5) == won).mean(), "brier": ((f.chance - won) ** 2).mean(),
            "log_loss": -np.log(np.where(won, f.chance, 1 - f.chance)).mean(), "average_miss": (f.margin - f.expected).abs().mean(),
            "home_won": won.mean()}


def forecast(g):
    clubs = sorted(g.home.unique())
    seasons = {y: d.reset_index(drop=True) for y, d in g.groupby("season")}
    early = {y: d for y, d in seasons.items() if y < TEST[0]}
    grid = [{"games_of_weight": w, "strength_kept": k, "log_loss": score(run(early, clubs, k, w)[0])["log_loss"]}
            for w, k in itertools.product((4, 8, 12, 16, 24), (0.5, 0.6, 0.7, 0.8, 0.9))]
    save(pd.DataFrame(grid), "forecast_settings")
    best = min(grid, key=lambda row: row["log_loss"])
    assert (best["games_of_weight"], best["strength_kept"]) == (WEIGHT, KEEP), "model.py does not use the best settings"

    f, last, typical = run(seasons, clubs)
    test = f[f.season.isin(TEST)]
    base = f[f.season.isin(TUNE)].margin.gt(0).mean()  # always say the home side's usual chance
    save(pd.DataFrame([{"season": y, **score(d)} for y, d in test.groupby("season")]), "forecast_test")
    bins = test.assign(bin=np.floor(test.chance * 10) / 10, won=test.margin > 0).groupby("bin").agg(
        games=("won", "size"), said=("chance", "mean"), happened=("won", "mean")).reset_index()
    save(bins, "forecast_bins")

    # Adding games one day at a time must give the same ratings as fitting the whole season at once.
    final = seasons[max(seasons)]
    before = run({y: d for y, d in seasons.items() if y < max(seasons)}, clubs)[1]
    R, z = begin(before)
    A, b = matrix(final, clubs), (final.home_points - final.away_points).to_numpy(float)
    whole = np.linalg.lstsq(np.vstack([R, A]), np.concatenate([z, b]), rcond=None)[0]

    save(pd.DataFrame({"name": clubs + ["home court", "rest", "typical miss"], "points": [*last, typical]}), "ratings_2026")
    won = test.margin > 0
    return {"settings": best, "test": score(test), "test_since_2024": score(test[test.season >= 2024]),
            "always_home_brier": ((base - won) ** 2).mean(), "typical_miss": typical, "home_court": last[-2],
            "rest": last[-1], "largest_gap_from_full_refit": np.abs(whole - last).max()}


def main():
    OUT.mkdir(exist_ok=True)
    g, t, r = load()
    summary = {"games": len(g), "missing": missing(t, r), "winning": winning(t), "forecast": forecast(g)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=lambda v: v.item()) + "\n")
    print(json.dumps(summary, indent=2, default=lambda v: v.item()))


if __name__ == "__main__":
    main()
