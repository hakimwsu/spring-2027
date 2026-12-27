"""Out-of-sample validation of linear, quadratic, and piecewise tyre models.

Authored by Grok Bot.

Two held-out designs are reported for every dry benchmark race:
- 5-fold cross-validated RMSE and MAE
- temporal holdout: train on the first 70% of race laps, test on the last 30%
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.model_selection import KFold

from f1_lib import BENCHMARK_RACES, add_cliff, formula_for, prepare_model_frame
from paths import BENCHMARK, RESEARCH


def mae(y_true, y_pred) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return float(np.mean(np.abs(y_true - y_pred)))


def rmse(y_true, y_pred) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def score_split(train: pd.DataFrame, test: pd.DataFrame, formula: str) -> tuple[float, float, int]:
    model = smf.ols(formula, data=train).fit()
    pred = model.predict(test)
    mask = pred.notna()
    if int(mask.sum()) == 0:
        return float("nan"), float("nan"), 0
    y = test.loc[mask, "lap_duration"]
    return rmse(y, pred[mask]), mae(y, pred[mask]), int(mask.sum())


def kfold_scores(frame: pd.DataFrame, formula: str, n_splits: int = 5, seed: int = 2027) -> dict:
    kf = KFold(n_splits=n_splits, shuffle=True, random_state=seed)
    rmses, maes = [], []
    for train_idx, test_idx in kf.split(frame):
        r, m, n = score_split(frame.iloc[train_idx], frame.iloc[test_idx], formula)
        if n:
            rmses.append(r)
            maes.append(m)
    return {
        "cv_rmse": float(np.mean(rmses)) if rmses else None,
        "cv_mae": float(np.mean(maes)) if maes else None,
        "cv_folds": len(rmses),
    }


def temporal_scores(frame: pd.DataFrame, formula: str) -> dict:
    cutoff = float(frame["lap_number"].quantile(0.70))
    train = frame[frame["lap_number"] <= cutoff]
    test = frame[frame["lap_number"] > cutoff]
    r, m, n = score_split(train, test, formula)
    return {
        "holdout_cutoff_lap": cutoff,
        "holdout_n_train": int(len(train)),
        "holdout_n_test": n,
        "holdout_rmse": r,
        "holdout_mae": m,
    }


def main() -> None:
    diagnostics = json.loads((RESEARCH / "model_diagnostics.json").read_text())
    rows = []
    for spec in BENCHMARK_RACES:
        clean = pd.read_csv(BENCHMARK / spec["slug"] / "laps_clean.csv")
        counts = clean["compound"].value_counts()
        clean = clean[clean["compound"].isin(counts[counts >= 20].index)].copy()
        frame = prepare_model_frame(clean)
        knot = diagnostics["per_race"][spec["slug"]]["driver_fe"]["cliff_knot"]
        frames = {
            "linear": (frame, formula_for("linear")),
            "quadratic": (frame, formula_for("quadratic")),
            "piecewise": (add_cliff(frame, knot), formula_for("piecewise")),
        }
        for kind, (data, formula) in frames.items():
            cv = kfold_scores(data, formula)
            hold = temporal_scores(data, formula)
            rows.append(
                {
                    "race": spec["slug"],
                    "model": kind,
                    "n_obs": int(len(data)),
                    "cliff_knot": knot if kind == "piecewise" else None,
                    **cv,
                    **hold,
                }
            )
            print(spec["slug"], kind, "cv_rmse", None if cv["cv_rmse"] is None else round(cv["cv_rmse"], 3), "holdout_rmse", round(hold["holdout_rmse"], 3))
    table = pd.DataFrame(rows)
    table.to_csv(RESEARCH / "oos_validation.csv", index=False)
    summary = (
        table.groupby("model")[["cv_rmse", "cv_mae", "holdout_rmse", "holdout_mae"]]
        .mean()
        .reset_index()
        .sort_values("holdout_rmse")
    )
    summary.to_csv(RESEARCH / "oos_validation_summary.csv", index=False)
    preferred = (
        table.sort_values(["race", "holdout_rmse"])
        .groupby("race", as_index=False)
        .first()[["race", "model", "holdout_rmse", "holdout_mae", "cv_rmse", "cv_mae"]]
    )
    preferred.to_csv(RESEARCH / "oos_validation_preferred.csv", index=False)
    payload = {
        "n_races": int(table["race"].nunique()),
        "mean_by_model": summary.to_dict(orient="records"),
        "preferred_by_holdout_rmse": preferred.to_dict(orient="records"),
        "best_mean_holdout_model": str(summary.iloc[0]["model"]),
    }
    (RESEARCH / "oos_validation.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(summary.to_string(index=False))
    print("preferred counts", preferred["model"].value_counts().to_dict())


if __name__ == "__main__":
    main()
