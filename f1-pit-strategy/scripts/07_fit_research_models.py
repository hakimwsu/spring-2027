"""Compare linear, quadratic, and piecewise tyre-degradation models.

Authored by Grok Bot.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json

import pandas as pd
import statsmodels.formula.api as smf

from f1_lib import (
    BENCHMARK_RACES,
    extract_linear_params,
    fit_ols,
    formula_for,
    model_bundle,
    prepare_model_frame,
)
from paths import BENCHMARK, RESEARCH


def load_clean(slug: str) -> pd.DataFrame:
    clean = pd.read_csv(BENCHMARK / slug / "laps_clean.csv")
    clean["race_slug"] = slug
    return clean


def main() -> None:
    per_race = {}
    frames = []
    for spec in BENCHMARK_RACES:
        clean = load_clean(spec["slug"])
        counts = clean["compound"].value_counts()
        keep_compounds = counts[counts >= 20].index
        clean = clean[clean["compound"].isin(keep_compounds)].copy()
        frame = prepare_model_frame(clean)
        frames.append(frame)
        driver_bundle = model_bundle(frame, fe="driver")
        team_bundle = model_bundle(frame, fe="team")
        linear = fit_ols(frame, formula_for("linear", fe="driver"))
        params = extract_linear_params(linear, frame)
        pit_summary = json.loads((BENCHMARK / spec["slug"] / "clean_summary.json").read_text())["pit_loss"]
        mean_deg = float(
            pd.Series(
                [params["deg_medium_s_per_lap"], params["deg_hard_s_per_lap"]]
            ).mean()
        )
        per_race[spec["slug"]] = {
            "spec": spec,
            "n_clean": int(len(frame)),
            "linear_params": params,
            "mean_medium_hard_deg": mean_deg,
            "pit_loss": pit_summary,
            "driver_fe": driver_bundle,
            "team_fe": team_bundle,
        }
        fitted = frame.copy()
        fitted["fitted_linear"] = linear.fittedvalues
        fitted["resid_linear"] = linear.resid
        fitted.to_csv(RESEARCH / f"{spec['slug']}_laps_with_fit.csv", index=False)
        print(spec["slug"], "preferred AIC", driver_bundle["preferred_by_aic"], "mean deg", round(mean_deg, 4))

    pooled = pd.concat(frames, ignore_index=True)
    pooled["race_slug"] = pooled["race_slug"].astype(str)
    pooled_formula_linear = (
        "lap_duration ~ C(race_slug) + C(driver_number) + C(compound) "
        "+ lap_number + tyre_age:C(compound)"
    )
    pooled_linear = smf.ols(pooled_formula_linear, data=pooled).fit()
    pooled_quad = smf.ols(pooled_formula_linear + " + tyre_age2:C(compound)", data=pooled).fit()

    deg_rank = sorted(
        (
            {
                "slug": slug,
                "mean_medium_hard_deg": rec["mean_medium_hard_deg"],
                "prior_deg_class": rec["spec"]["prior_deg_class"],
            }
            for slug, rec in per_race.items()
        ),
        key=lambda r: r["mean_medium_hard_deg"],
        reverse=True,
    )
    median_deg = float(pd.Series([r["mean_medium_hard_deg"] for r in deg_rank]).median())
    for row in deg_rank:
        row["empirical_deg_class"] = "high" if row["mean_medium_hard_deg"] >= median_deg else "low"

    comparison_rows = []
    for slug, rec in per_race.items():
        for kind, model in rec["driver_fe"]["models"].items():
            comparison_rows.append(
                {
                    "race": slug,
                    "model": kind,
                    "n_obs": model["n_obs"],
                    "r_squared": model["r_squared"],
                    "adj_r_squared": model["adj_r_squared"],
                    "rmse": model["rmse"],
                    "aic": model["aic"],
                    "bic": model["bic"],
                    "cv_rmse": model["cv"]["mean_rmse"],
                    "cliff_knot": model["cliff_knot"],
                }
            )
    comparison = pd.DataFrame(comparison_rows)
    comparison.to_csv(RESEARCH / "model_comparison.csv", index=False)

    payload = {
        "per_race": per_race,
        "degradation_ranking": deg_rank,
        "pooled": {
            "n_obs": int(pooled_linear.nobs),
            "linear_r_squared": float(pooled_linear.rsquared),
            "linear_aic": float(pooled_linear.aic),
            "quadratic_r_squared": float(pooled_quad.rsquared),
            "quadratic_aic": float(pooled_quad.aic),
            "linear_formula": pooled_formula_linear,
        },
    }
    (RESEARCH / "model_diagnostics.json").write_text(json.dumps(payload, indent=2, default=str) + "\n")
    print("Wrote", RESEARCH / "model_diagnostics.json")
    print(comparison.groupby("model")[["aic", "cv_rmse", "rmse"]].mean())


if __name__ == "__main__":
    main()
