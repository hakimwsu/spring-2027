"""Clean Hungarian GP 2025 laps for pace modelling.

Authored by Grok Bot.

Filters:
- missing lap times
- lap 1
- pit-in laps and pit-out laps
- safety-car / VSC laps (none deployed in this race; logic is still applied)
- laps slower than 107% of the driver's median remaining lap time
"""

from __future__ import annotations


import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


import json

import numpy as np
import pandas as pd

from paths import DATA, OUTPUTS

DRY_COMPOUNDS = {"SOFT", "MEDIUM", "HARD"}


def sc_vsc_laps(race_control: pd.DataFrame) -> set[int]:
    """Return lap numbers that fall inside a Safety Car or VSC window."""
    if race_control.empty:
        return set()
    rc = race_control.copy()
    rc["lap_number"] = pd.to_numeric(rc.get("lap_number"), errors="coerce")
    active = False
    flagged: set[int] = set()
    current_lap = None
    for _, row in rc.sort_values(["lap_number", "date"], na_position="last").iterrows():
        message = str(row.get("message") or "").upper()
        lap = row.get("lap_number")
        if pd.notna(lap):
            current_lap = int(lap)
        starts = (
            ("SAFETY CAR DEPLOYED" in message)
            or ("VIRTUAL SAFETY CAR DEPLOYED" in message)
            or ("VSC DEPLOYED" in message)
        )
        ends = (
            "SAFETY CAR IN THIS LAP" in message
            or "VIRTUAL SAFETY CAR ENDING" in message
            or "VSC ENDING" in message
            or message.strip() == "SAFETY CAR ENDING"
        )
        if starts:
            active = True
        if active and current_lap is not None:
            flagged.add(current_lap)
        if ends:
            if current_lap is not None:
                flagged.add(current_lap)
            active = False
    return flagged


def attach_stints(laps: pd.DataFrame, stints: pd.DataFrame) -> pd.DataFrame:
    laps = laps.copy()
    stints = stints.copy()
    laps["driver_number"] = laps["driver_number"].astype(int)
    stints["driver_number"] = stints["driver_number"].astype(int)
    stints["lap_start"] = pd.to_numeric(stints["lap_start"], errors="coerce")
    stints["lap_end"] = pd.to_numeric(stints["lap_end"], errors="coerce")
    stints["tyre_age_at_start"] = pd.to_numeric(stints["tyre_age_at_start"], errors="coerce").fillna(0)

    pieces = []
    for driver, driver_laps in laps.groupby("driver_number"):
        driver_stints = stints[stints["driver_number"] == driver].sort_values("stint_number")
        assigned = driver_laps.copy()
        assigned["stint_number"] = np.nan
        assigned["compound"] = pd.NA
        assigned["tyre_age"] = np.nan
        assigned["stint_lap"] = np.nan
        for _, stint in driver_stints.iterrows():
            if pd.isna(stint["lap_start"]) or pd.isna(stint["lap_end"]):
                continue
            mask = assigned["lap_number"].between(int(stint["lap_start"]), int(stint["lap_end"]))
            assigned.loc[mask, "stint_number"] = stint["stint_number"]
            assigned.loc[mask, "compound"] = stint["compound"]
            assigned.loc[mask, "stint_lap"] = assigned.loc[mask, "lap_number"] - int(stint["lap_start"]) + 1
            assigned.loc[mask, "tyre_age"] = (
                assigned.loc[mask, "stint_lap"] - 1 + float(stint["tyre_age_at_start"])
            )
        pieces.append(assigned)
    return pd.concat(pieces, ignore_index=True)


def main() -> None:
    laps = pd.read_csv(DATA / "laps_raw.csv")
    stints = pd.read_csv(DATA / "stints.csv")
    pits = pd.read_csv(DATA / "pits.csv")
    drivers = pd.read_csv(DATA / "drivers.csv")
    race_control = pd.read_csv(DATA / "race_control.csv")
    weather = pd.read_csv(DATA / "weather.csv")

    laps["lap_number"] = pd.to_numeric(laps["lap_number"], errors="coerce")
    laps["lap_duration"] = pd.to_numeric(laps["lap_duration"], errors="coerce")
    laps["is_pit_out_lap"] = laps["is_pit_out_lap"].astype(str).str.lower().isin(["true", "1"])
    pits["lap_number"] = pd.to_numeric(pits["lap_number"], errors="coerce")
    pits["driver_number"] = pits["driver_number"].astype(int)

    merged = attach_stints(laps, stints)
    merged = merged.merge(
        drivers[["driver_number", "name_acronym", "full_name", "team_name"]],
        on="driver_number",
        how="left",
    )

    pit_in = set(zip(pits["driver_number"], pits["lap_number"].astype("Int64")))
    merged["is_pit_in_lap"] = [
        (int(d), int(l)) in pit_in if pd.notna(l) else False
        for d, l in zip(merged["driver_number"], merged["lap_number"])
    ]
    sc_laps = sc_vsc_laps(race_control)
    merged["is_sc_vsc_lap"] = merged["lap_number"].isin(sc_laps)
    merged["is_lap_1"] = merged["lap_number"].eq(1)
    merged["missing_time"] = merged["lap_duration"].isna()
    merged["unknown_compound"] = ~merged["compound"].isin(DRY_COMPOUNDS)

    # 107% rule on remaining candidate racing laps, per driver.
    candidate = merged[
        ~merged["missing_time"]
        & ~merged["is_lap_1"]
        & ~merged["is_pit_out_lap"]
        & ~merged["is_pit_in_lap"]
        & ~merged["is_sc_vsc_lap"]
    ]
    medians = candidate.groupby("driver_number")["lap_duration"].median()
    merged["driver_median_lap"] = merged["driver_number"].map(medians)
    merged["is_outlier_107"] = merged["lap_duration"] > (1.07 * merged["driver_median_lap"])

    merged["keep_for_model"] = (
        ~merged["missing_time"]
        & ~merged["is_lap_1"]
        & ~merged["is_pit_out_lap"]
        & ~merged["is_pit_in_lap"]
        & ~merged["is_sc_vsc_lap"]
        & ~merged["unknown_compound"]
        & ~merged["is_outlier_107"]
        & merged["tyre_age"].notna()
    )

    clean = merged[merged["keep_for_model"]].copy()
    clean = clean.sort_values(["driver_number", "lap_number"])

    rain_samples = int(pd.to_numeric(weather["rainfall"], errors="coerce").fillna(0).gt(0).sum())
    summary = {
        "raw_laps": int(len(merged)),
        "clean_laps": int(len(clean)),
        "removed_missing_time": int(merged["missing_time"].sum()),
        "removed_lap_1": int(merged["is_lap_1"].sum()),
        "removed_pit_out": int(merged["is_pit_out_lap"].sum()),
        "removed_pit_in": int(merged["is_pit_in_lap"].sum()),
        "sc_vsc_laps": sorted(sc_laps),
        "removed_sc_vsc": int(merged["is_sc_vsc_lap"].sum()),
        "removed_outlier_107": int((merged["is_outlier_107"] & ~merged["missing_time"]).sum()),
        "rainfall_samples": rain_samples,
        "compounds_clean": clean["compound"].value_counts().to_dict(),
        "max_lap": int(merged["lap_number"].max()),
    }

    merged.to_csv(DATA / "laps_flagged.csv", index=False)
    clean.to_csv(DATA / "laps_clean.csv", index=False)
    (OUTPUTS / "clean_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
