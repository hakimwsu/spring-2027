"""Turn ESPN play-by-play into lead curves. Written by Claude.

    python get_data.py

Data: SportsDataverse (sportsdataverse.org), CC BY 4.0. Downloads about 100 MB.

Writes to data/:
    score_curves.csv        every change of the lead in the 2026-27 games up to 27 December 2026
    average_lead_past.csv   average lead of every game from 2023-24 to 2025-26
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CLAUDE = HERE.parents[1]
sys.path.append(str(HERE.parent))
from games import load

DATA = HERE / "data"
COLUMNS = ["game_id", "season_type", "period_number", "clock_minutes", "clock_seconds", "home_score", "away_score"]


def lead_changes(nba, year, fresh=False):
    """game, second (0 to 2880, more in overtime) and margin (home minus away), once per change of the lead."""
    p = nba.fetch("plays", year, fresh, COLUMNS)
    p = p.rename(columns={"game_id": "game"})
    period = p.period_number
    left = 60 * p.clock_minutes.astype(float) + p.clock_seconds.astype(float)
    p["second"] = np.where(period <= 4, 720 * period, 2880 + 300 * (period - 4)) - left
    p["margin"] = p.home_score - p.away_score
    p["length"] = 2880 + 300 * (p.groupby("game").period_number.transform("max") - 4)
    return p.loc[p.margin.ne(p.groupby("game").margin.shift().fillna(0)), ["game", "second", "margin", "length"]].reset_index(drop=True)


def average_lead(c):
    """The exact area under each lead curve, divided by the length of the game."""
    until = c.groupby("game").second.shift(-1).fillna(c.length)
    return (c.margin * (until - c.second) / c.length).groupby(c.game).sum()


def main():
    sys.path.append(str(CLAUDE / "nba"))
    import importlib.util

    spec = importlib.util.spec_from_file_location("nba_data", CLAUDE / "nba/get_data.py")
    nba = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nba)
    DATA.mkdir(exist_ok=True)
    now = lead_changes(nba, 2027)
    now[now.game.isin(load("NBA").game)].to_csv(DATA / "score_curves.csv", index=False, float_format="%g", lineterminator="\n")
    known = pd.read_csv(CLAUDE / "nba/data/games.csv").game
    past = pd.concat([average_lead(lead_changes(nba, y)) for y in (2024, 2025, 2026)]).rename("average_lead")
    past[past.index.isin(known)].rename_axis("game").reset_index().to_csv(
        DATA / "average_lead_past.csv", index=False, float_format="%.4f", lineterminator="\n")


if __name__ == "__main__":
    main()
