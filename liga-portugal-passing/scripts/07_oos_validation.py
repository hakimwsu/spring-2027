"""Out-of-sample prediction of 2025-26 team points from earlier Opta seasons.

Authored by Grok Bot.

Models are trained on earlier season-to-season transitions and then used to
predict 2025-26 points from 2024-25 features. Promoted 2025-26 clubs without a
2024-25 Primeira Liga season are excluded from the held-out test set and listed
in the output.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.preprocessing import StandardScaler

from paths import DATA, DATA_HIST, OUTPUTS_ADV


def load_season(season: str) -> pd.DataFrame:
    if season == "2025-2026":
        teams = pd.read_csv(DATA / "team_season_passing_and_table.csv")
        conc = pd.read_csv(OUTPUTS_ADV / "longitudinal_concentration_panel.csv")
        conc = conc[conc["season"] == season][["team_name", "top1_share", "top3_share", "pass_hhi", "pass_gini"]]
    else:
        folder = DATA_HIST / season.replace("-", "_")
        teams = pd.read_csv(folder / "team_season_passing_and_table.csv")
        conc = pd.read_csv(OUTPUTS_ADV / "longitudinal_concentration_panel.csv")
        conc = conc[conc["season"] == season][["team_name", "top1_share", "top3_share", "pass_hhi", "pass_gini"]]
    out = teams.merge(conc, on="team_name", how="left")
    out["season"] = season
    return out


def transition_frame(prev: pd.DataFrame, nxt: pd.DataFrame) -> pd.DataFrame:
    left = prev.rename(
        columns={
            "points": "prior_points",
            "team_passes_attempted": "prior_passes",
            "team_pass_accuracy": "prior_accuracy",
            "top1_share": "prior_top1_share",
            "pass_gini": "prior_gini",
            "pass_hhi": "prior_hhi",
        }
    )
    right = nxt[["team_name", "points"]].rename(columns={"points": "next_points"})
    return left.merge(right, on="team_name", how="inner")


def metrics(y_true, y_pred) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return {
        "n": int(len(y_true)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": float(mean_absolute_error(y_true, y_pred)),
    }


def fit_predict_ols(train: pd.DataFrame, test: pd.DataFrame, formula: str) -> np.ndarray:
    fit = smf.ols(formula, data=train).fit()
    return np.asarray(fit.predict(test), dtype=float)


def fit_predict_ridge(train: pd.DataFrame, test: pd.DataFrame, features: list[str]) -> np.ndarray:
    scaler = StandardScaler()
    x_train = scaler.fit_transform(train[features])
    x_test = scaler.transform(test[features])
    model = RidgeCV(alphas=np.logspace(-3, 3, 25))
    model.fit(x_train, train["next_points"].to_numpy())
    return np.asarray(model.predict(x_test), dtype=float)


def main() -> None:
    seasons = {
        "2022-2023": load_season("2022-2023"),
        "2023-2024": load_season("2023-2024"),
        "2024-2025": load_season("2024-2025"),
        "2025-2026": load_season("2025-2026"),
    }
    train = pd.concat(
        [
            transition_frame(seasons["2022-2023"], seasons["2023-2024"]),
            transition_frame(seasons["2023-2024"], seasons["2024-2025"]),
        ],
        ignore_index=True,
    )
    test = transition_frame(seasons["2024-2025"], seasons["2025-2026"])
    missing = sorted(set(seasons["2025-2026"]["team_name"]) - set(test["team_name"]))

    specs = {
        "prior_points_baseline": {
            "kind": "ols",
            "formula": "next_points ~ prior_points",
        },
        "passing_volume_concentration": {
            "kind": "ols",
            "formula": "next_points ~ prior_passes + prior_accuracy + prior_top1_share + prior_gini",
        },
        "combined_ols": {
            "kind": "ols",
            "formula": "next_points ~ prior_points + prior_passes + prior_accuracy + prior_top1_share + prior_gini",
        },
        "combined_ridge": {
            "kind": "ridge",
            "features": ["prior_points", "prior_passes", "prior_accuracy", "prior_top1_share", "prior_gini"],
        },
    }

    rows = []
    pred_rows = []
    for name, spec in specs.items():
        if spec["kind"] == "ols":
            pred = fit_predict_ols(train, test, spec["formula"])
        else:
            pred = fit_predict_ridge(train, test, spec["features"])
        scored = metrics(test["next_points"], pred)
        rows.append({"model": name, **scored, "train_n": int(len(train)), "test_season": "2025-2026"})
        for team, actual, hat in zip(test["team_name"], test["next_points"], pred):
            pred_rows.append(
                {
                    "model": name,
                    "team_name": team,
                    "actual_points_2025_26": float(actual),
                    "predicted_points_2025_26": float(hat),
                    "error": float(hat - actual),
                }
            )
        print(name, scored)

    table = pd.DataFrame(rows).sort_values("rmse")
    preds = pd.DataFrame(pred_rows)
    table.to_csv(OUTPUTS_ADV / "oos_points_validation.csv", index=False)
    preds.to_csv(OUTPUTS_ADV / "oos_points_predictions.csv", index=False)
    payload = {
        "train_transitions": ["2022-2023->2023-2024", "2023-2024->2024-2025"],
        "test_transition": "2024-2025->2025-2026",
        "train_n": int(len(train)),
        "test_n": int(len(test)),
        "excluded_2025_26_teams_without_prior_season": missing,
        "models": table.to_dict(orient="records"),
        "best_rmse_model": str(table.iloc[0]["model"]),
    }
    (OUTPUTS_ADV / "oos_points_validation.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
