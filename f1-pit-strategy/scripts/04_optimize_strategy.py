"""Search 1-stop and 2-stop pit windows and estimate undercut windows.

Authored by Grok Bot.
"""

from __future__ import annotations


import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


import json
from itertools import product

import pandas as pd

from paths import DATA, OUTPUTS

# Soft was used for only 43 clean laps, and its degradation slope is not
# statistically distinguishable from zero. The primary search therefore uses
# Medium and Hard, the compounds that carried almost all racing laps.
PRIMARY_COMPOUNDS = ("MEDIUM", "HARD")
ALL_COMPOUNDS = ("SOFT", "MEDIUM", "HARD")
MIN_STINT = 8


def load_params() -> dict:
    return json.loads((OUTPUTS / "lap_model.json").read_text())


def lap_time(params: dict, lap: int, compound: str, tyre_age: float) -> float:
    intercept = params["field_average_intercept"]
    offset = {
        "SOFT": 0.0,
        "MEDIUM": params["compound_offset_medium_vs_soft"],
        "HARD": params["compound_offset_hard_vs_soft"],
    }[compound]
    deg = {
        "SOFT": params["deg_soft_s_per_lap"],
        "MEDIUM": params["deg_medium_s_per_lap"],
        "HARD": params["deg_hard_s_per_lap"],
    }[compound]
    return intercept + offset + deg * tyre_age + params["lap_number_coef"] * lap


def simulate_stints(params: dict, n_laps: int, pit_laps: list[int], compounds: tuple[str, ...], pit_loss: float) -> float:
    """pit_laps are in-laps (1-indexed). compounds length = stops + 1."""
    bounds = [1] + [p + 1 for p in pit_laps] 
    ends = pit_laps + [n_laps]
    total = 0.0
    for start, end, compound in zip(bounds, ends, compounds):
        age = 0
        for lap in range(start, end + 1):
            total += lap_time(params, lap, compound, age)
            age += 1
    total += pit_loss * len(pit_laps)
    # Lap 1 is included in the simulation even though it was excluded from fitting.
    return total


def search_strategies(
    params: dict, n_laps: int, pit_loss: float, compounds: tuple[str, ...]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows_1 = []
    for pit in range(MIN_STINT, n_laps - MIN_STINT + 1):
        for c1, c2 in product(compounds, compounds):
            if c1 == c2:
                continue  # dry races require two different compounds
            total = simulate_stints(params, n_laps, [pit], (c1, c2), pit_loss)
            rows_1.append(
                {
                    "stops": 1,
                    "pit_laps": str(pit),
                    "compounds": f"{c1}-{c2}",
                    "stint_lengths": f"{pit}-{n_laps - pit}",
                    "predicted_race_time_s": total,
                }
            )
    rows_2 = []
    for p1 in range(MIN_STINT, n_laps - 2 * MIN_STINT + 1):
        for p2 in range(p1 + MIN_STINT, n_laps - MIN_STINT + 1):
            for seq in product(compounds, compounds, compounds):
                if len(set(seq)) < 2:
                    continue
                total = simulate_stints(params, n_laps, [p1, p2], seq, pit_loss)
                rows_2.append(
                    {
                        "stops": 2,
                        "pit_laps": f"{p1},{p2}",
                        "compounds": "-".join(seq),
                        "stint_lengths": f"{p1}-{p2 - p1}-{n_laps - p2}",
                        "predicted_race_time_s": total,
                    }
                )
    one = pd.DataFrame(rows_1).sort_values("predicted_race_time_s")
    two = pd.DataFrame(rows_2).sort_values("predicted_race_time_s")
    return one, two


def undercut_table(params: dict, n_laps: int, pit_loss: float, start_compound: str, next_compound: str) -> pd.DataFrame:
    """Compare pitting on lap t versus staying out k extra laps, then pitting.

    The undercut is evaluated on laps t..t+k: the attacker pits at the end of lap t-wait,
    the defender stays out. We report the net time swing over a 3-lap response window.
    """
    rows = []
    for pit_lap in range(MIN_STINT, n_laps - MIN_STINT - 3):
        for response_gap in (1, 2, 3):
            # Attacker pits after `pit_lap`, defender after `pit_lap + response_gap`.
            attacker = 0.0
            defender = 0.0
            # Shared history is ignored; both cars are assumed to have the same age = pit_lap-1
            # at the start of the window's first racing lap after the attacker's stop.
            age_old = pit_lap  # defender still on original set during the response laps
            for k in range(response_gap):
                lap = pit_lap + 1 + k
                attacker += lap_time(params, lap, next_compound, k)  # out-lap treated as racing + pit loss separately
                defender += lap_time(params, lap, start_compound, age_old + k)
            attacker += pit_loss
            # After the window the defender also pits; add that pit loss so the comparison is
            # "who is ahead once both have stopped".
            defender += pit_loss
            swing = defender - attacker  # positive => attacker gains
            rows.append(
                {
                    "start_compound": start_compound,
                    "next_compound": next_compound,
                    "attacker_pit_lap": pit_lap,
                    "response_gap_laps": response_gap,
                    "net_undercut_gain_s": swing,
                    "undercut_works": swing > 0,
                }
            )
    return pd.DataFrame(rows)


def observed_strategies() -> pd.DataFrame:
    stints = pd.read_csv(DATA / "stints.csv")
    drivers = pd.read_csv(DATA / "drivers.csv")
    results = pd.read_csv(DATA / "session_result.csv")
    stints["driver_number"] = stints["driver_number"].astype(int)
    rows = []
    for driver, group in stints.groupby("driver_number"):
        group = group.sort_values("stint_number")
        compounds = "-".join(group["compound"].astype(str))
        stops = max(0, len(group) - 1)
        rows.append({"driver_number": int(driver), "stops": stops, "compounds": compounds})
    obs = pd.DataFrame(rows)
    obs = obs.merge(drivers[["driver_number", "name_acronym", "team_name"]], on="driver_number", how="left")
    obs = obs.merge(results[["driver_number", "position", "duration", "gap_to_leader"]], on="driver_number", how="left")
    return obs.sort_values("position")


def main() -> None:
    params = load_params()
    meta = json.loads((DATA / "session_meta.json").read_text())
    flagged = pd.read_csv(DATA / "laps_flagged.csv")
    n_laps = int(flagged["lap_number"].max())
    pit_loss = float(params["pit_loss"]["median_empirical_pit_loss_s"])

    one, two = search_strategies(params, n_laps, pit_loss, PRIMARY_COMPOUNDS)
    one.to_csv(OUTPUTS / "strategy_1stop.csv", index=False)
    two.to_csv(OUTPUTS / "strategy_2stop.csv", index=False)
    one_all, two_all = search_strategies(params, n_laps, pit_loss, ALL_COMPOUNDS)
    one_all.to_csv(OUTPUTS / "strategy_1stop_including_soft.csv", index=False)
    two_all.to_csv(OUTPUTS / "strategy_2stop_including_soft.csv", index=False)

    best_1 = one.iloc[0].to_dict()
    best_2 = two.iloc[0].to_dict()
    observed = observed_strategies()
    observed.to_csv(OUTPUTS / "observed_strategies.csv", index=False)

    undercuts = pd.concat(
        [
            undercut_table(params, n_laps, pit_loss, "MEDIUM", "HARD"),
            undercut_table(params, n_laps, pit_loss, "SOFT", "MEDIUM"),
            undercut_table(params, n_laps, pit_loss, "MEDIUM", "MEDIUM"),
        ],
        ignore_index=True,
    )
    undercuts.to_csv(OUTPUTS / "undercut_windows.csv", index=False)

    # Summarise the first pit lap where a 1-lap undercut becomes positive for Medium->Hard.
    mh = undercuts[(undercuts["start_compound"] == "MEDIUM") & (undercuts["next_compound"] == "HARD") & (undercuts["response_gap_laps"] == 1)]
    positive = mh[mh["undercut_works"]]
    undercut_summary = {
        "medium_to_hard_1lap_first_positive_pit_lap": int(positive["attacker_pit_lap"].min()) if len(positive) else None,
        "medium_to_hard_1lap_positive_share": float(mh["undercut_works"].mean()) if len(mh) else None,
        "best_medium_to_hard_1lap_gain_s": float(mh["net_undercut_gain_s"].max()) if len(mh) else None,
        "best_medium_to_hard_1lap_pit_lap": int(mh.loc[mh["net_undercut_gain_s"].idxmax(), "attacker_pit_lap"]) if len(mh) else None,
    }

    summary = {
        "race": meta["meeting_official_name"],
        "n_laps": n_laps,
        "pit_loss_s": pit_loss,
        "best_1stop": best_1,
        "best_2stop": best_2,
        "delta_2stop_minus_1stop_s": float(best_2["predicted_race_time_s"] - best_1["predicted_race_time_s"]),
        "preferred_stops": 1 if best_1["predicted_race_time_s"] <= best_2["predicted_race_time_s"] else 2,
        "compound_set": list(PRIMARY_COMPOUNDS),
        "observed_stop_counts": observed["stops"].value_counts().sort_index().to_dict(),
        "undercut": undercut_summary,
        "top5_1stop": one.head(5).to_dict(orient="records"),
        "top5_2stop": two.head(5).to_dict(orient="records"),
        "sensitivity_including_soft": {
            "best_1stop": one_all.iloc[0].to_dict(),
            "best_2stop": two_all.iloc[0].to_dict(),
            "note": (
                "Soft coefficients are weakly identified (43 clean laps; Soft deg p=0.17). "
                "Primary recommendations use Medium and Hard only."
            ),
        },
    }
    (OUTPUTS / "strategy_summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
