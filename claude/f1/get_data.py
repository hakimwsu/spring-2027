"""Download lap-by-lap F1 race data and save one tidy CSV per season.

Written by Claude.

Source: the TracingInsights repositories (github.com/TracingInsights/2022 ... /2026),
which publish official F1 timing data under the Apache 2.0 licence. data/races.csv
lists every race and pins the exact commit, so the download is repeatable.

You only need this script to rebuild data/laps_*.csv. They are already in the repo.
"""

import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
URL = "https://raw.githubusercontent.com/TracingInsights/{year}/{commit}/{folder}/Race/session_laptimes.json"


def number(values):
    """The source writes missing numbers as the text 'None'."""
    return pd.to_numeric(pd.Series(values).replace("None", None), errors="coerce")


def download(race):
    url = URL.format(year=race.year, commit=race.source_commit, folder=urllib.parse.quote(race.folder))
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as reply:
                raw = json.load(reply)
            break
        except OSError:
            if attempt == 3:
                raise
    return pd.DataFrame(
        {
            "race": race.race,
            "driver": raw["drv"],
            "lap": number(raw["lap"]).astype(int),
            "time": number(raw["time"]),  # lap time, seconds
            "compound": raw["compound"],
            "stint": number(raw["stint"]),
            "tire_life": number(raw["life"]),  # laps on this set, counting this lap
            "status": [str(s) for s in raw["status"]],  # 1 = green; 4, 6, 7 = safety car; 5 = red flag
            "start": number(raw["lST"]),  # session clock when the lap began
            "end": number(raw["sesT"]),  # session clock when the lap ended
            "pit_in": number(raw["pin"]).notna().astype(int),
            "pit_out": number(raw["pout"]).notna().astype(int),
            "track_temp": number(raw["wTT"]),
        }
    )


def main():
    races = pd.read_csv(DATA / "races.csv")
    for year, group in races.groupby("year"):
        with ThreadPoolExecutor(6) as pool:
            laps = pd.concat(pool.map(download, group.itertuples(index=False)), ignore_index=True)
        laps.to_csv(DATA / f"laps_{year}.csv", index=False, lineterminator="\n")
        print(year, len(group), "races,", len(laps), "laps")


if __name__ == "__main__":
    main()
