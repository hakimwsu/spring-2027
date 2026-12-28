"""Walk-forward validation and Elo sensitivity analysis for NBA win models."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import expit, logit

from nba_model import build_features, predict_fold

FIRST_TEST_SEASON = 2024
COMPLETE_SEASONS = frozenset({2024, 2025, 2026})
MODELS = ("home", "elo", "rest")
PROB_CLIP = 1e-6
BOOTSTRAP_DRAWS = 4000
BOOTSTRAP_SEED = 20270501
BASELINE_ELO = (20.0, 60.0, 2.0 / 3.0)
SENSITIVITY_SETTINGS = (
    BASELINE_ELO,
    (10.0, 60.0, 2.0 / 3.0),
    (30.0, 60.0, 2.0 / 3.0),
    (20.0, 30.0, 2.0 / 3.0),
    (20.0, 90.0, 2.0 / 3.0),
    (20.0, 60.0, 0.5),
    (20.0, 60.0, 1.0),
)


def _log_loss_terms(y: np.ndarray, p: np.ndarray | pd.Series) -> np.ndarray:
    probs = np.clip(np.asarray(p, dtype=float), PROB_CLIP, 1.0 - PROB_CLIP)
    return -(y * np.log(probs) + (1.0 - y) * np.log1p(-probs))


def _log_loss_diff(df: pd.DataFrame) -> np.ndarray:
    y = df["home_win"].to_numpy(dtype=float)
    return _log_loss_terms(y, df["p_rest"]) - _log_loss_terms(y, df["p_elo"])


def _walk_forward(
    games: pd.DataFrame, *, k: float, home_adv: float, carry: float
) -> tuple[pd.DataFrame, pd.DataFrame, list[int]]:
    features = build_features(games, k=k, home_adv=home_adv, carry=carry)
    if features.empty:
        raise ValueError("games must be non-empty.")
    seasons = sorted(int(s) for s in features["season"].unique())
    if not any(s < FIRST_TEST_SEASON for s in seasons):
        raise ValueError(f"games must include a training season before {FIRST_TEST_SEASON}.")
    test_seasons = [s for s in seasons if s >= FIRST_TEST_SEASON]
    if not test_seasons:
        raise ValueError(f"games must include a test season >= {FIRST_TEST_SEASON}.")
    if not any(s in COMPLETE_SEASONS for s in test_seasons):
        raise ValueError("games must include at least one complete test season in 2024-2026.")

    pred_folds, coef_folds = [], []
    for season in test_seasons:
        train = features.loc[features["season"] < season]
        test = features.loc[features["season"] == season]
        pred_df, coef_df = predict_fold(train, test)
        pred_df["home_win"] = (pred_df["home_pts"] > pred_df["away_pts"]).astype(np.int64)
        coef_df["season"] = np.int64(season)
        pred_folds.append(pred_df)
        coef_folds.append(coef_df)
    return pd.concat(pred_folds, ignore_index=True), pd.concat(coef_folds, ignore_index=True), test_seasons


def _recalibration_metrics(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    """Fit logit(P(Y=1|p)) = intercept + slope * logit(p) via damped Newton MLE."""
    x = logit(p)
    if np.unique(y).size < 2 or float(np.ptp(x)) <= 1e-12:
        return np.nan, np.nan
    pos, neg = x[y == 1.0], x[y == 0.0]
    if pos.min() >= neg.max() or neg.min() >= pos.max():
        return np.nan, np.nan

    mean_x, std_x = float(np.mean(x)), float(np.std(x))
    z = (x - mean_x) / std_x
    X = np.column_stack((np.ones(len(z), dtype=float), z))
    theta = np.array([float(logit(np.mean(y))), 0.0], dtype=float)
    for _ in range(100):
        eta = X @ theta
        mu = expit(eta)
        grad = (X.T @ (mu - y)) / len(z)
        if float(np.max(np.abs(grad))) < 1e-9:
            break
        hess = (X.T * (mu * (1.0 - mu))) @ X / len(z)
        if float(hess[0, 0] * hess[1, 1] - hess[0, 1] ** 2) <= 0.0:
            return np.nan, np.nan
        step = np.linalg.solve(hess, grad)
        if not np.isfinite(step).all():
            return np.nan, np.nan
        loss = float(np.mean(np.logaddexp(0.0, eta) - y * eta))
        dec = float(np.dot(grad, step))
        alpha = 1.0
        while alpha >= 1e-12:
            cand = theta - alpha * step
            cand_eta = X @ cand
            if float(np.mean(np.logaddexp(0.0, cand_eta) - y * cand_eta)) <= loss - 1e-4 * alpha * dec:
                theta = cand
                break
            alpha *= 0.5
        else:
            if float(np.max(np.abs(grad))) < 1e-6:
                break
            return np.nan, np.nan
    else:
        return np.nan, np.nan

    slope = float(theta[1] / std_x)
    intercept = float(theta[0] - slope * mean_x)
    return (intercept, slope) if np.isfinite(intercept) and np.isfinite(slope) else (np.nan, np.nan)


def _build_metrics(predictions: pd.DataFrame, test_seasons: list[int]) -> pd.DataFrame:
    rows = []
    for season in test_seasons:
        s_df = predictions.loc[predictions["season"] == season]
        y = s_df["home_win"].to_numpy(dtype=float)
        for model in MODELS:
            p = np.clip(s_df[f"p_{model}"].to_numpy(dtype=float), PROB_CLIP, 1.0 - PROB_CLIP)
            cal_int, cal_slope = _recalibration_metrics(y, p)
            rows.append({
                "season": int(season),
                "model": model,
                "n": int(len(y)),
                "log_loss": float(np.mean(_log_loss_terms(y, p))),
                "brier": float(np.mean((p - y) ** 2)),
                "accuracy": float(np.mean((p >= 0.5).astype(float) == y)),
                "calibration_intercept": cal_int,
                "calibration_slope": cal_slope,
            })
    return pd.DataFrame(rows)


def _build_comparisons(predictions: pd.DataFrame, test_seasons: list[int]) -> pd.DataFrame:
    """Compare rest minus elo log loss via stratified date-cluster bootstrap."""
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    rows = []
    complete_sums = np.zeros(BOOTSTRAP_DRAWS, dtype=float)
    complete_counts = np.zeros(BOOTSTRAP_DRAWS, dtype=float)
    complete_diff_sum = 0.0
    complete_n = 0

    for season in test_seasons:
        s_df = predictions.loc[predictions["season"] == season]
        diff = _log_loss_diff(s_df)
        dates = pd.to_datetime(s_df["date"]).dt.normalize().to_numpy()
        grouped = pd.DataFrame({"date": dates, "diff": diff}).groupby("date", sort=True)["diff"]
        date_sums = grouped.sum().to_numpy(dtype=float)
        date_counts = grouped.size().to_numpy(dtype=float)
        n_dates = len(date_sums)
        draws = rng.multinomial(n_dates, np.full(n_dates, 1.0 / n_dates), size=BOOTSTRAP_DRAWS)
        boot_sums = draws @ date_sums
        boot_counts = draws @ date_counts
        ci_low, ci_high = np.percentile(boot_sums / boot_counts, [2.5, 97.5])
        rows.append({
            "season": int(season),
            "n": int(len(diff)),
            "delta_log_loss": float(np.mean(diff)),
            "ci_low": float(ci_low),
            "ci_high": float(ci_high),
        })
        if season in COMPLETE_SEASONS:
            complete_sums += boot_sums
            complete_counts += boot_counts
            complete_diff_sum += float(np.sum(diff))
            complete_n += len(diff)

    comp_low, comp_high = np.percentile(complete_sums / complete_counts, [2.5, 97.5])
    rows.append({
        "season": "complete",
        "n": int(complete_n),
        "delta_log_loss": float(complete_diff_sum / complete_n),
        "ci_low": float(comp_low),
        "ci_high": float(comp_high),
    })
    return pd.DataFrame(rows)


def _build_sensitivity(
    games: pd.DataFrame, predictions: pd.DataFrame, test_seasons: list[int]
) -> pd.DataFrame:
    rows = []
    for k, home_adv, carry in SENSITIVITY_SETTINGS:
        if (k, home_adv, carry) == BASELINE_ELO:
            preds, seasons = predictions, test_seasons
        else:
            preds, _, seasons = _walk_forward(games, k=k, home_adv=home_adv, carry=carry)
        for season in seasons:
            delta = float(np.mean(_log_loss_diff(preds.loc[preds["season"] == season])))
            rows.append({"k": k, "home_adv": home_adv, "carry": carry, "season": int(season), "delta_log_loss": delta})
        comp_df = preds.loc[preds["season"].isin(COMPLETE_SEASONS)]
        rows.append({
            "k": k, "home_adv": home_adv, "carry": carry, "season": "complete",
            "delta_log_loss": float(np.mean(_log_loss_diff(comp_df))),
        })
    return pd.DataFrame(rows)


def evaluate(games: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Run expanding-window NBA validation and return all evaluation tables."""
    k0, home_adv0, carry0 = BASELINE_ELO
    predictions, coefficients, test_seasons = _walk_forward(games, k=k0, home_adv=home_adv0, carry=carry0)
    return {
        "predictions": predictions,
        "coefficients": coefficients,
        "metrics": _build_metrics(predictions, test_seasons),
        "comparisons": _build_comparisons(predictions, test_seasons),
        "sensitivity": _build_sensitivity(games, predictions, test_seasons),
    }
