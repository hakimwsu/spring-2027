"""Forecast the 2027 season before it starts, then score it race by race. Written by Claude.

    python season_2027.py forecast   build results/forecast_2027.csv (refuses to overwrite it)
    python season_2027.py update     download any new 2027 races, analyse them, score the forecast

The forecast was frozen on 26 December 2026. Do not rebuild it once the season has
started: a forecast only counts if it was written down first.

How it works
  * Two of the three numbers in the stop index S = wear * laps^2 / (2 * pit loss) change in 2027.
    Races drop from 305 km to 290 km, and Pirelli's new tires wore 10 to 20 percent faster in testing.
  * Each track's wear and pit loss are averaged over its earlier dry races. Wear is raised by 15 percent.
  * A logistic curve turns S into the chance that the average finisher stops at least 1.5 times, which
    is this project's meaning of "a two-stop race". The curve is fitted to races from 2023 to 2026,
    each forecast only from races before it.
"""

import math
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

import get_data
from analyze import race_row, save, usable
from model import DATA, add_traffic, load_laps, stop_index

RESULTS = Path(__file__).resolve().parent / "results"
WEAR_CHANGE = 1.15
OLD_KM, NEW_KM = 305, 290
FIXED_LAPS = {"Monaco": 78}  # Monaco is exempt from the distance rule
NO_FORECAST = {
    "Monaco": "no dry, uninterrupted race here since 2022",
    "Portimao": "no race here since 2022",
    "Istanbul": "no race here since 2022",
    "Qatar": "a tire-life limit has forced the number of stops",
}
TWO_STOP = 1.5


def past_average(races, circuit, before):
    """Average wear and pit loss from a track's earlier dry races."""
    past = races[races.circuit.eq(circuit) & races.year.lt(before)]
    return (past.wear_s_per_lap.mean(), past.pit_loss_s.mean(), len(past)) if len(past) else None


def backtest(races):
    """Forecast each past race using only the races before it."""
    rows = []
    for r in races.itertuples():
        past = past_average(races, r.circuit, r.year)
        if past:
            wear, pit, _ = past
            rows.append((r.year, r.race, stop_index(wear, r.laps, pit), r.mean_stops, int(r.mean_stops >= TWO_STOP)))
    return pd.DataFrame(rows, columns=["year", "race", "index_forecast", "mean_stops", "two_stop"])


def chance_curve(history):
    return sm.GLM(history.two_stop, sm.add_constant(history.index_forecast), family=sm.families.Binomial()).fit()


def chance(curve, index):
    return curve.predict(np.c_[np.ones(np.size(index)), np.atleast_1d(index)])


def forecast():
    path = RESULTS / "forecast_2027.csv"
    if path.exists():
        sys.exit("The 2027 forecast is already frozen in results/forecast_2027.csv. Not overwriting it.")
    races = pd.read_csv(RESULTS / "all_races.csv")
    history = backtest(races)
    curve = chance_curve(history)

    rows = []
    for r in pd.read_csv(DATA / "calendar_2027.csv").itertuples():
        old = FIXED_LAPS.get(r.circuit, math.ceil(OLD_KM / r.lap_km))
        new = FIXED_LAPS.get(r.circuit, math.ceil(NEW_KM / r.lap_km))
        row = {"round": r.round, "date": r.date, "race": r.race, "circuit": r.circuit, "laps_2026_rule": old, "laps_2027": new}
        past = None if r.circuit in NO_FORECAST else past_average(races, r.circuit, 2027)
        if past:
            wear, pit, n = past
            index = stop_index(wear * WEAR_CHANGE, new, pit)
            row |= {"past_races": n, "index_if_nothing_changed": stop_index(wear, old, pit), "index_2027": index,
                    "chance_two_stop": chance(curve, index)[0], "note": ""}
        else:
            row["note"] = NO_FORECAST.get(r.circuit, "no dry, uninterrupted race here since 2022")
        rows.append(row)
    table = pd.DataFrame(rows)
    table["past_races"] = table.past_races.astype("Int64")
    save(table, "forecast_2027")

    # What do the two rule changes do together? Average over the tracks with a forecast.
    known = table[table.index_2027.notna()]
    shorter = (known.laps_2027 / known.laps_2026_rule) ** 2
    rules = []
    for rise in (0, 5, 10, 15, 20):
        same_length = known.index_if_nothing_changed * (1 + rise / 100)
        rules.append({
            "wear_rise_percent": rise,
            "index_change_old_distance_percent": rise,
            "index_change_new_distance_percent": 100 * ((1 + rise / 100) * shorter.mean() - 1),
            "expected_two_stop_races_old_distance": chance(curve, same_length).sum(),
            "expected_two_stop_races_new_distance": chance(curve, same_length * shorter).sum(),
        })
    save(pd.DataFrame(rules).assign(races=len(known)), "rule_change_2027")
    print(pd.DataFrame(rules).round(2).to_string(index=False), "\nWear rise that exactly cancels the shorter races:",
          round(100 * (1 / shorter.mean() - 1), 1), "percent\n")

    # How good was the same method on seasons that have already happened?
    held = np.zeros(len(history))
    for year in history.year.unique():
        test = history.year.eq(year)
        held[test] = chance(chance_curve(history[~test]), history.index_forecast[test])
    base = np.array([history.two_stop[history.year.ne(y)].mean() for y in history.year])
    skill = pd.DataFrame({
        "forecast": ["stop index", "always the average rate"],
        "races": len(history),
        "brier_score": [((held - history.two_stop) ** 2).mean(), ((base - history.two_stop) ** 2).mean()],
    })
    save(skill, "forecast_backtest")
    print(table.to_string(index=False), "\n\nSame method on 2023-2026 (lower is better)\n", skill.to_string(index=False))


def find_new_races(calendar, year, already):
    """Races with timing data online that are not saved here yet."""
    source = f"https://github.com/TracingInsights/{year}"
    reply = subprocess.run(["git", "ls-remote", source, "HEAD"], capture_output=True, text=True)
    if reply.returncode or not reply.stdout:
        return pd.DataFrame()
    commit, found = reply.stdout.split()[0], []
    held = calendar.date.le(str(date.today()))
    for race in calendar[held & ~calendar.race.isin(already)].itertuples():
        row = pd.Series({"year": year, "race": race.race, "circuit": race.circuit,
                         "folder": f"{race.race} Grand Prix", "source_commit": commit})
        try:
            laps = get_data.download(row)
        except OSError:
            continue  # cancelled, or not uploaded yet
        found.append((row, laps))
    return found


def score(calendar, year, laps):
    """Analyse every race so far and compare it with the frozen forecast."""
    plan = pd.read_csv(RESULTS / "forecast_2027.csv") if year == 2027 else None
    rows = []
    for race in calendar[calendar.race.isin(laps.race.unique())].itertuples():
        g = laps[laps.race.eq(race.race)]
        row = {"round": race.round, "race": race.race}
        if usable((year, race.race), g) and (result := race_row(add_traffic(g))):
            row |= {k: result[k] for k in ("laps", "wear_s_per_lap", "pit_loss_s", "stop_index", "mean_stops", "safety_car_share")}
            row["two_stop"] = int(result["mean_stops"] >= TWO_STOP)
        else:
            row["note"] = "not scored: wet, red-flagged, stops set by a rule, or too few stops to time"
        rows.append(row)
    table = pd.DataFrame(rows)
    if plan is not None and "two_stop" in table:
        table = table.merge(plan[["race", "index_2027", "chance_two_stop"]], on="race", how="left")
        table["brier"] = (table.chance_two_stop - table.two_stop) ** 2
    return table


def update():
    year, path = 2027, DATA / "laps_2027.csv"
    calendar = pd.read_csv(DATA / "calendar_2027.csv")
    saved = pd.read_csv(path, dtype={"status": str}) if path.exists() else pd.DataFrame(columns=["race"])
    new = find_new_races(calendar, year, set(saved.race))
    if not len(new) and not len(saved):
        print("No 2027 race data yet. The season opens in Bahrain on 14 March 2027.")
        return
    if len(new):
        pd.concat([saved] + [laps for _, laps in new]).to_csv(path, index=False, lineterminator="\n")
        listed = pd.read_csv(DATA / "races.csv")
        pd.concat([listed, pd.DataFrame([row for row, _ in new])]).to_csv(DATA / "races.csv", index=False, lineterminator="\n")
    table = score(calendar, year, load_laps([year]))
    save(table, "season_2027")
    print("New races:", [row.race for row, _ in new] or "none", "\n", table.to_string(index=False))
    if "brier" in table and table.brier.notna().any():
        print(f"\nBrier score so far: {table.brier.mean():.3f} (0.25 is what you get by always saying 50 percent)")


if __name__ == "__main__":
    commands = {"forecast": forecast, "update": update}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
