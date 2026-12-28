"""Fetch the bookmakers' chances to compare the forecast with, and check every score. Written by Claude.

Source: github.com/xgabora/Club-Football-Match-Data-2000-2025 (MIT License, Copyright (c) 2025 xgabora),
which takes its results and Bet365 odds from football-data.co.uk. It is about 45 MB and is
downloaded to a temporary folder, not saved in this repo.

Writes data/bookmakers.csv, one row per match of the five test seasons. Odds of 2.00, 3.50 and 4.00 become
1/2.00, 1/3.50 and 1/4.00, divided by their total so that they add up to 1.

You only need this script to rebuild that table. It is already in the repo.
"""

import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from forecast import DATA, TEST
from goals import pairs, result

URL = "https://raw.githubusercontent.com/xgabora/Club-Football-Match-Data-2000-2025/main/data/Matches.csv"
NAMES = {
    "AVS": "AVS Futebol", "Academico Viseu": "Académico de Viseu FC", "Alverca": "FC Alverca", "Arouca": "FC Arouca", "Aves": "CD Aves",
    "Belenenses": "Os Belenenses SAD", "Benfica": "SL Benfica", "Boavista": "Boavista FC", "Casa Pia": "Casa Pia AC", "Chaves": "GD Chaves",
    "Estoril": "GD Estoril Praia", "Estrela": "Club Foot Estrela", "Famalicao": "FC Famalicão", "Farense": "SC Farense", "Feirense": "CD Feirense",
    "Gil Vicente": "Gil Vicente FC", "Guimaraes": "Vitória SC Guimarães", "Maritimo": "CS Marítimo Funchal", "Moreirense": "Moreirense FC",
    "Nacional": "CD Nacional", "Pacos Ferreira": "FC Paços de Ferreira", "Portimonense": "Portimonense SC", "Porto": "FC Porto", "Rio Ave": "Rio Ave FC",
    "Santa Clara": "CD Santa Clara", "Setubal": "Vitória Setúbal FC", "Sp Braga": "Sporting Braga", "Sp Lisbon": "Sporting Clube de Portugal",
    "Tondela": "CD Tondela", "Vizela": "FC Vizela",
}


def main():
    path = Path(tempfile.gettempdir()) / "football_matches.csv"
    if not path.exists():
        urllib.request.urlretrieve(URL, path)
    other = pd.read_csv(path, usecols=["Division", "MatchDate", "HomeTeam", "AwayTeam", "FTHome", "FTAway", "OddHome", "OddDraw", "OddAway"], low_memory=False)
    other = other[other.Division.eq("P1") & other.MatchDate.ge("2016-08-01")]
    played = pd.to_datetime(other.MatchDate)
    # The 2019-20 season finished in July 2020, and every other one starts in August.
    other = other.assign(played=played, home=other.HomeTeam.map(NAMES), away=other.AwayTeam.map(NAMES),
                         season=[f"{d.year}-{d.year + 1}" if d.month >= 8 else f"{d.year - 1}-{d.year}" for d in played])

    mine = pairs(pd.read_csv(DATA / "team_matches.csv", parse_dates=["date"]))
    both = mine.merge(other, on=["season", "home", "away"])
    wrong = both[both.home_goals.ne(both.FTHome) | both.away_goals.ne(both.FTAway)]
    whole = mine[mine.season < "2026"]
    print(f"{len(both)} matches are in both sources and {len(both) - len(wrong)} scores agree.")
    print(f"{len(whole) - both.season.lt('2026').sum()} matches of the ten full seasons are missing from the second source.")

    odds = both[both.season.isin(TEST)]
    p = 1 / odds[["OddHome", "OddDraw", "OddAway"]].to_numpy()
    p /= p.sum(axis=1, keepdims=True)
    out = odds[["season", "date", "home", "away"]].assign(home_win=p[:, 0], draw=p[:, 1], away_win=p[:, 2])
    out.to_csv(DATA / "bookmakers.csv", index=False, float_format="%.4f", lineterminator="\n")
    print(f"Saved the bookmakers' chances for {len(out)} matches. Their favorite won {np.mean(p.argmax(axis=1) == result(odds)):.1%} of the time.")


if __name__ == "__main__":
    main()
