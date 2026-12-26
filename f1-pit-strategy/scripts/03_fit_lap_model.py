"""Fit a lap-time model and estimate empirical pit-lane time loss.

Authored by Grok Bot.

Model (OLS with driver fixed effects):

    t_{i,l} = alpha_i
              + beta_M * 1[Medium]
              + beta_H * 1[Hard]
              + delta_S * age * 1[Soft]
              + delta_M * age * 1[Medium]
              + delta_H * age * 1[Hard]
              + gamma * lap
              + eps

Soft is the reference compound. Fuel-burn gain per lap is -gamma if gamma < 0.
Tyre age is laps already completed on the current set.
"""

from __future__ import annotations


import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from paths import DATA, OUTPUTS


def estimate_pit_loss(flagged: pd.DataFrame, pits: pd.DataFrame, clean: pd.DataFrame) -> dict:
    pits = pits.copy()
    pits["driver_number"] = pits["driver_number"].astype(int)
    pits["lap_number"] = pd.to_numeric(pits["lap_number"], errors="coerce")
    pits["lane_duration"] = pd.to_numeric(pits["lane_duration"], errors="coerce")
    pits["pit_duration"] = pd.to_numeric(pits["pit_duration"], errors="coerce")

    driver_pace = clean.groupby("driver_number")["lap_duration"].median()
    rows = []
    for _, pit in pits.iterrows():
        driver = int(pit["driver_number"])
        in_lap = pit["lap_number"]
        if pd.isna(in_lap):
            continue
        in_lap = int(in_lap)
        out_lap = in_lap + 1
        dlap = flagged[flagged["driver_number"] == driver]
        in_time = dlap.loc[dlap["lap_number"] == in_lap, "lap_duration"]
        out_time = dlap.loc[dlap["lap_number"] == out_lap, "lap_duration"]
        pace = driver_pace.get(driver, np.nan)
        if in_time.empty or out_time.empty or pd.isna(pace):
            continue
        in_time = float(in_time.iloc[0])
        out_time = float(out_time.iloc[0])
        if pd.isna(in_time) or pd.isna(out_time):
            continue
        # Time lost relative to two representative racing laps.
        loss = (in_time + out_time) - 2.0 * float(pace)
        rows.append(
            {
                "driver_number": driver,
                "in_lap": in_lap,
                "out_lap": out_lap,
                "in_lap_time": in_time,
                "out_lap_time": out_time,
                "driver_median_clean_lap": float(pace),
                "lane_duration": None if pd.isna(pit["lane_duration"]) else float(pit["lane_duration"]),
                "empirical_pit_loss": loss,
            }
        )
    detail = pd.DataFrame(rows)
    # Drop implausible recoveries / red-flag-like values; keep a robust central estimate.
    plausible = detail[(detail["empirical_pit_loss"] > 10) & (detail["empirical_pit_loss"] < 40)]
    summary = {
        "n_pit_events_matched": int(len(detail)),
        "n_plausible": int(len(plausible)),
        "median_empirical_pit_loss_s": float(plausible["empirical_pit_loss"].median()) if len(plausible) else None,
        "mean_empirical_pit_loss_s": float(plausible["empirical_pit_loss"].mean()) if len(plausible) else None,
        "median_lane_duration_s": float(detail["lane_duration"].median()) if detail["lane_duration"].notna().any() else None,
        "mean_lane_duration_s": float(detail["lane_duration"].mean()) if detail["lane_duration"].notna().any() else None,
    }
    detail.to_csv(OUTPUTS / "pit_loss_events.csv", index=False)
    return summary


def main() -> None:
    clean = pd.read_csv(DATA / "laps_clean.csv")
    flagged = pd.read_csv(DATA / "laps_flagged.csv")
    pits = pd.read_csv(DATA / "pits.csv")

    clean["compound"] = pd.Categorical(clean["compound"], categories=["SOFT", "MEDIUM", "HARD"])
    clean["driver_number"] = clean["driver_number"].astype(int)
    model = smf.ols(
        "lap_duration ~ C(driver_number) + C(compound) + tyre_age:C(compound) + lap_number",
        data=clean,
    ).fit()

    coef = model.params.to_dict()
    bse = model.bse.to_dict()
    pvalues = model.pvalues.to_dict()

    driver_intercepts = {
        k.replace("C(driver_number)[T.", "").rstrip("]"): float(v)
        for k, v in coef.items()
        if k.startswith("C(driver_number)")
    }
    # Reference driver is the first category in the model.
    ref_driver = str(sorted(clean["driver_number"].unique())[0])
    base_intercept = float(coef["Intercept"])
    mean_driver_effect = float(np.mean([0.0] + list(driver_intercepts.values())))
    field_intercept = base_intercept + mean_driver_effect

    fitted = {
        "n_obs": int(model.nobs),
        "r_squared": float(model.rsquared),
        "adj_r_squared": float(model.rsquared_adj),
        "reference_compound": "SOFT",
        "reference_driver_number": ref_driver,
        "intercept_reference_driver": base_intercept,
        "field_average_intercept": field_intercept,
        "compound_offset_medium_vs_soft": float(coef.get("C(compound)[T.MEDIUM]", np.nan)),
        "compound_offset_hard_vs_soft": float(coef.get("C(compound)[T.HARD]", np.nan)),
        "deg_soft_s_per_lap": float(coef.get("tyre_age:C(compound)[SOFT]", np.nan)),
        "deg_medium_s_per_lap": float(coef.get("tyre_age:C(compound)[MEDIUM]", np.nan)),
        "deg_hard_s_per_lap": float(coef.get("tyre_age:C(compound)[HARD]", np.nan)),
        "lap_number_coef": float(coef["lap_number"]),
        "fuel_gain_s_per_lap": float(-coef["lap_number"]),
        "std_errors": {k: float(v) for k, v in bse.items() if not k.startswith("C(driver_number)")},
        "p_values": {k: float(v) for k, v in pvalues.items() if not k.startswith("C(driver_number)")},
        "equation": (
            "lap_time = alpha_driver + beta_compound + delta_compound * tyre_age "
            "+ gamma * lap_number + error"
        ),
    }

    pit_summary = estimate_pit_loss(flagged, pits, clean)
    fitted["pit_loss"] = pit_summary

    clean = clean.copy()
    clean["fitted_lap"] = model.fittedvalues
    clean["residual"] = model.resid
    clean.to_csv(OUTPUTS / "laps_with_fit.csv", index=False)
    (OUTPUTS / "lap_model.json").write_text(json.dumps(fitted, indent=2) + "\n")
    with open(OUTPUTS / "lap_model_summary.txt", "w") as handle:
        handle.write(model.summary().as_text())
        handle.write("\n")

    print(json.dumps({k: fitted[k] for k in fitted if k not in {"std_errors", "p_values"}}, indent=2))
    print("pit_loss", json.dumps(pit_summary, indent=2))


if __name__ == "__main__":
    main()
