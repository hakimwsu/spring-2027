"""Choose the settings of the goal model, then test it on seasons it has not seen. Written by Claude.

  1. settings  chosen on 2017-18 to 2020-21
  2. test      2021-22 to 2025-26, against the bookmakers and against always giving the usual shares

Writes results/forecast.json, forecast_settings.csv, forecast_test.csv and ratings_2025-26.json.
The live page starts from those ratings.
"""

import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from goals import KEEP, MIX, SPREAD, begin, brier, chances, end, fit, learn_from, matrix, pairs, result, walk

HERE = Path(__file__).resolve().parent
DATA, OUT = HERE / "data", HERE / "results"
TUNE = ["2017-2018", "2018-2019", "2019-2020", "2020-2021"]
TEST = ["2021-2022", "2022-2023", "2023-2024", "2024-2025", "2025-2026"]
NEW = "2026-2027"


def save(table, name):
    table.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def run(seasons, **settings):
    """Forecast season after season. Returns the chances of every match and each season's final ratings."""
    last, said, ratings = None, {}, {}
    for name, m in seasons.items():
        rate, clubs, w = walk(m, last, **settings)
        last = ratings[name] = end(w, clubs)
        said[name] = chances(*rate)
    return said, ratings


def score(p, y):
    return {"matches": len(y), "right": np.mean(p.argmax(axis=1) == y), "brier": brier(p, y).mean(), "log_loss": -np.log(p[np.arange(len(y)), y]).mean()}


def versus(a, b):
    """Average difference per match with a 95% range."""
    d = a - b
    se = d.std(ddof=1) / np.sqrt(len(d))
    return {"gap": d.mean(), "low": d.mean() - 1.96 * se, "high": d.mean() + 1.96 * se}


def main():
    seasons = {s: m.reset_index(drop=True) for s, m in pairs(pd.read_csv(DATA / "team_matches.csv", parse_dates=["date"])).groupby("season")}
    happened = {s: result(m) for s, m in seasons.items()}
    early = {s: m for s, m in seasons.items() if s <= TUNE[-1]}
    grid = []
    for spread, keep, mix in itertools.product((0.2, 0.3, 0.4), (0.8, 0.9, 1.0), (0.0, 0.5, 1.0)):
        said = run(early, spread=spread, keep=keep, mix=mix)[0]
        loss = score(np.vstack([said[s] for s in TUNE]), np.concatenate([happened[s] for s in TUNE]))["log_loss"]
        grid.append({"spread": spread, "ratings_kept": keep, "weight_on_chances": mix, "log_loss": loss})
    best = min(grid, key=lambda row: row["log_loss"])
    assert (best["spread"], best["ratings_kept"], best["weight_on_chances"]) == (SPREAD, KEEP, MIX), "goals.py does not use the best settings"
    save(pd.DataFrame(grid), "forecast_settings")

    said, ratings = run(seasons)
    (OUT / "ratings_2025-26.json").write_text(json.dumps(ratings[TEST[-1]], indent=1, ensure_ascii=False) + "\n")
    past = np.concatenate([happened[s] for s in seasons if s <= TUNE[-1]])
    usual = np.bincount(past, minlength=3) / len(past)
    odds = pd.read_csv(DATA / "bookmakers.csv").set_index(["season", "home", "away"])[["home_win", "draw", "away_win"]]
    rows, parts = [], {"forecast": [], "usual": [], "bookmakers": []}
    for s in TEST:
        m = seasons[s]
        each = {"forecast": said[s], "usual": np.tile(usual, (len(m), 1)), "bookmakers": odds.loc[list(zip(m.season, m.home, m.away))].to_numpy()}
        rows.append({"season": s, "matches": len(m), **{f"{k}_{what}": score(p, happened[s])[what] for what in ("brier", "right") for k, p in each.items()}})
        for k, p in each.items():
            parts[k].append(p)
    save(pd.DataFrame(rows), "forecast_test")
    p, y = {k: np.vstack(v) for k, v in parts.items()}, np.concatenate([happened[s] for s in TEST])
    missed = {k: brier(v, y) for k, v in p.items()}
    favorite, big = p["forecast"].max(axis=1), p["forecast"].max(axis=1) > 0.7

    m = seasons[TEST[-1]]
    clubs = sorted(set(m.home))
    X, start = matrix(m, clubs), begin(ratings[TEST[-2]], clubs)
    w, steps = fit(X, learn_from(m), start)
    top = sorted(ratings[NEW]["clubs"].items(), key=lambda c: -sum(c[1]))
    summary = {
        "settings": best, "test": {k: score(v, y) for k, v in p.items()},
        "forecast_minus_bookmakers": versus(missed["forecast"], missed["bookmakers"]),
        "forecast_minus_usual": versus(missed["forecast"], missed["usual"]),
        "share_of_the_way_to_bookmakers": (missed["usual"].mean() - missed["forecast"].mean()) / (missed["usual"].mean() - missed["bookmakers"].mean()),
        "draws": {"said": p["forecast"][:, 1].mean(), "happened": np.mean(y == 1), "picked": int(np.sum(p["forecast"].argmax(axis=1) == 1))},
        "favorites_over_70": {"matches": int(big.sum()), "said": favorite[big].mean(), "won": np.mean(p["forecast"].argmax(axis=1)[big] == y[big])},
        "this_season": score(said[NEW], happened[NEW]),
        "home_edge_in_goals": np.exp(ratings[TEST[-1]]["home_edge"]), "newton_steps_for_one_season": steps,
        "unknowns": len(w), "equations_per_season": len(X), "strongest_now": {c: r for c, r in top[:3]},
    }
    text = json.dumps(summary, indent=2, ensure_ascii=False, default=lambda v: v.item())
    (OUT / "forecast.json").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
