"""Save the time of every goal in ten seasons of the Portuguese league. Written by Claude.

    python get_data.py

Uses the same Opta events as claude/soccer (about 200 MB, downloaded once). Writes to data/:
    goals.csv     match, minute: minutes really played before the goal, stoppage time included
    matches.csv   match, season, home_goals, away_goals, minutes played
"""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CLAUDE = HERE.parents[1]
GOAL = 16


def main():
    spec = importlib.util.spec_from_file_location("soccer_data", CLAUDE / "soccer/get_data.py")
    soccer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(soccer)
    seasons = [s for s in soccer.SEASONS if s < "2026"]
    e = pd.read_parquet(soccer.fetch("events_Primeira_Liga.parquet"), columns=["match_id", "type_id", "minute", "second", "period_id"],
                        filters=[("season", "in", seasons), ("period_id", "in", [1, 2])])
    e["time"] = e.minute + e.second / 60 - 45 * (e.period_id - 1)
    e = e[e.time.between(0, 65)]  # one match has an event stamped at 10,080 minutes
    length = e.groupby(["match_id", "period_id"]).time.max().unstack().clip(lower=45)
    f = pd.read_parquet(soccer.fetch("opta_fixtures.parquet"), filters=[
        ("competition", "=", "Primeira_Liga"), ("season", "in", seasons), ("match_status", "=", "Played")]).sort_values(["match_date", "match_id"])
    f["match"] = np.arange(1, len(f) + 1)
    number = f.set_index("match_id").match
    g = e[e.type_id.eq(GOAL)].copy()
    g["minute"] = g.time + np.where(g.period_id.eq(2), g.match_id.map(length[1]), 0)
    g["match"] = g.match_id.map(number)
    HERE.joinpath("data").mkdir(exist_ok=True)
    g.sort_values(["match", "minute"])[["match", "minute"]].to_csv(HERE / "data/goals.csv", index=False, float_format="%.2f", lineterminator="\n")
    pd.DataFrame({"match": f.match, "season": f.season, "home_goals": f.home_score.astype(int), "away_goals": f.away_score.astype(int),
                  "minutes": f.match_id.map(length.sum(axis=1))}).to_csv(HERE / "data/matches.csv", index=False, float_format="%.2f", lineterminator="\n")
    print(len(f), "matches,", len(g), "goals,", int(f.home_score.astype(int).sum() + f.away_score.astype(int).sum()), "in the official scores")


if __name__ == "__main__":
    main()
