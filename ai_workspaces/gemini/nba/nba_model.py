"""Pregame NBA feature engineering and walk-forward logistic win models.

Feature signs and conventions
-----------------------------
- ``elo_diff = home_elo - away_elo`` (pregame Elo difference, excluding HCA).
  Positive values favor the home team. The Elo update applies a fixed ``+60``
  home-court adjustment solely to the expected win probability.
- ``home_rest``, ``away_rest``: days off capped to ``[0, 3]``, with season
  openers assigned the neutral value ``1.0``.
- ``rest_diff = home_rest - away_rest``. Positive values mean the home team is
  more rested than the away team.
- ``home_b2b``, ``away_b2b``: binary ``1`` for zero actual days off, else ``0``
  (always ``0`` for season openers).
- ``b2b_diff = home_b2b - away_b2b``. Positive values mean the home team is on a
  back-to-back while the away team is not (expected negative coefficient).

Defaults
--------
- Elo: start ``1500.0``, home adjustment ``+60.0`` (update expectation only),
  ``K = 20.0``, scale ``400.0``, season carryover ``2/3`` of deviation from
  ``1500.0``.
- Rest: capped to ``[0, 3]``, season opener neutral ``1`` day off, reset each
  season. If optional ``home_rest_days`` and ``away_rest_days`` columns are
  provided (actual uncapped days off, missing = opener, e.g., to account for
  excluded NBA Cup finals), they are used instead of regular-season date gaps.
- Logistic models: mean negative log-likelihood with L2 ridge penalty
  ``1e-6`` on non-intercept coefficients, solved via ``scipy.optimize.minimize``
  (``L-BFGS-B``) using analytic gradients. Probabilities are clipped to
  ``[1e-6, 1 - 1e-6]`` for log scoring.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

# Elo defaults
ELO_INIT = 1500.0
ELO_HOME_ADV = 60.0
ELO_K = 20.0
ELO_SCALE = 400.0
ELO_SEASON_CARRY = 2.0 / 3.0

# Rest defaults
REST_MIN = 0
REST_MAX = 3
OPENER_REST_DAYS = 1

# Model defaults
DEFAULT_RIDGE_LAMBDA = 1e-6
DEFAULT_PROB_CLIP = 1e-6

_REQUIRED_GAME_COLS = (
    "season",
    "game_id",
    "date",
    "home",
    "away",
    "home_pts",
    "away_pts",
)
_FEATURE_COLS = ("elo_diff", "rest_diff", "b2b_diff")
_ADDED_FEATURE_COLS = (
    "home_elo",
    "away_elo",
    "elo_diff",
    "home_rest",
    "away_rest",
    "rest_diff",
    "home_b2b",
    "away_b2b",
    "b2b_diff",
)
_ELO_TERMS = ("intercept", "elo_diff_400")
_REST_TERMS = ("intercept", "elo_diff_400", "rest_diff", "b2b_diff")


def _parse_dates(series: pd.Series, label: str) -> pd.Series:
    if series.isna().any():
        raise ValueError(f"{label} column 'date' contains missing values.")
    if pd.api.types.is_datetime64_any_dtype(series):
        parsed = pd.to_datetime(series)
    else:
        parsed = pd.to_datetime(series, format="%Y-%m-%d", errors="raise")
    if parsed.isna().any():
        raise ValueError(f"{label} column 'date' contains invalid dates.")
    return parsed


def _rest_from_explicit(raw_days: object) -> tuple[float, int]:
    """Convert an explicit uncapped days-off value (missing = opener)."""
    if pd.isna(raw_days):
        return float(OPENER_REST_DAYS), 0
    days_off = float(raw_days)
    if not np.isfinite(days_off) or days_off < 0.0 or not days_off.is_integer():
        raise ValueError(f"Rest days must be nonnegative integers, got {raw_days!r}.")
    capped = float(min(max(days_off, float(REST_MIN)), float(REST_MAX)))
    b2b = 1 if days_off == 0.0 else 0
    return capped, b2b


def _rest_from_date_gap(
    prev_date: pd.Timestamp | None,
    game_date: pd.Timestamp,
) -> tuple[float, int]:
    """Convert gap since a team's previous game in the same season."""
    if prev_date is None:
        return float(OPENER_REST_DAYS), 0
    days_off = (game_date - prev_date).days - 1
    clamped = min(max(days_off, REST_MIN), REST_MAX)
    return float(clamped), 1 if clamped == 0 else 0


def build_features(
    games: pd.DataFrame,
    *,
    k: float = ELO_K,
    home_adv: float = ELO_HOME_ADV,
    carry: float = ELO_SEASON_CARRY,
) -> pd.DataFrame:
    """Build strictly pregame Elo, rest, and back-to-back features.

    Parameters
    ----------
    games : pd.DataFrame
        One row per regular-season NBA game with required columns ``season``
        (integer ending year), ``game_id`` (str), ``date`` (``YYYY-MM-DD``),
        ``home``, ``away``, ``home_pts``, ``away_pts``. Optional columns
        ``home_rest_days`` and ``away_rest_days`` may be supplied together as
        actual uncapped days off (missing values denote season openers) so
        excluded games such as NBA Cup finals are reflected accurately.

    k, home_adv, carry : float
        Prespecified Elo update size, home adjustment and offseason retention.

    Returns
    -------
    pd.DataFrame
        A copy of ``games`` sorted ascending by ``(date, game_id)`` with a
        reset integer index, preserving all original columns and adding
        ``home_elo``, ``away_elo``, ``elo_diff``, ``home_rest``, ``away_rest``,
        ``rest_diff``, ``home_b2b``, ``away_b2b``, and ``b2b_diff``.

    Notes
    -----
    All emitted features are strictly pregame and deterministic; team Elo
    ratings and last-played dates are updated only after a game's features are
    recorded. On each new season, Elo ratings carry ``2/3`` of their deviation
    from ``1500.0`` and derived rest tracking resets.
    """
    if not np.isfinite([k, home_adv, carry]).all() or k <= 0 or not 0 <= carry <= 1:
        raise ValueError("Invalid Elo settings.")
    missing = [col for col in _REQUIRED_GAME_COLS if col not in games.columns]
    if missing:
        raise ValueError(f"games is missing required columns: {missing}")

    has_home_rest = "home_rest_days" in games.columns
    has_away_rest = "away_rest_days" in games.columns
    if has_home_rest != has_away_rest:
        raise ValueError(
            "Optional columns 'home_rest_days' and 'away_rest_days' must be supplied together."
        )
    use_explicit_rest = has_home_rest

    df = games.copy().reset_index(drop=True)
    if df.empty:
        for col in _ADDED_FEATURE_COLS:
            dtype = "int64" if col.endswith("_b2b") else "float64"
            df[col] = pd.Series(dtype=dtype)
        return df

    for col in _REQUIRED_GAME_COLS:
        if df[col].isna().any():
            raise ValueError(f"games column '{col}' contains missing values.")
    if not pd.api.types.is_integer_dtype(df["season"]):
        raise ValueError("games column 'season' must contain integers.")

    sort_dates = _parse_dates(df["date"], "games")
    game_ids_str = df["game_id"].astype(str)
    if game_ids_str.duplicated().any():
        raise ValueError("games contains duplicate 'game_id' values.")

    order = (
        pd.DataFrame({"_date": sort_dates, "_game_id": game_ids_str})
        .sort_values(["_date", "_game_id"], kind="mergesort")
        .index
    )
    df = df.iloc[order].reset_index(drop=True)
    sort_dates = sort_dates.iloc[order].reset_index(drop=True)

    appearances = pd.concat([df[["date", side]].rename(columns={side: "team"})
                             for side in ("home", "away")])
    if appearances.duplicated().any():
        raise ValueError("Multiple appearances by a team on the same date.")
    seasons = df["season"].to_numpy()
    dates = sort_dates.tolist()
    homes = df["home"].to_numpy()
    aways = df["away"].to_numpy()
    home_pts_arr = df["home_pts"].to_numpy(dtype=float)
    away_pts_arr = df["away_pts"].to_numpy(dtype=float)

    if not (np.isfinite(home_pts_arr).all() and np.isfinite(away_pts_arr).all()):
        raise ValueError("games contains non-finite scores in 'home_pts'/'away_pts'.")
    if (df["home"] == df["away"]).any():
        raise ValueError("games contains rows where 'home' equals 'away'.")
    if (home_pts_arr == away_pts_arr).any():
        raise ValueError("games contains tied scores, which are invalid for regular season NBA.")

    if use_explicit_rest:
        home_rest_raw = df["home_rest_days"].to_numpy(dtype=object)
        away_rest_raw = df["away_rest_days"].to_numpy(dtype=object)

    n_games = len(df)
    home_elo_out = np.empty(n_games, dtype=float)
    away_elo_out = np.empty(n_games, dtype=float)
    home_rest_out = np.empty(n_games, dtype=float)
    away_rest_out = np.empty(n_games, dtype=float)
    home_b2b_out = np.empty(n_games, dtype=np.int64)
    away_b2b_out = np.empty(n_games, dtype=np.int64)

    elo: dict[object, float] = {}
    last_game_date: dict[object, pd.Timestamp] = {}
    current_season: int | None = None

    for i in range(n_games):
        season = int(seasons[i])
        if current_season is None:
            current_season = season
        elif season < current_season:
            raise ValueError(
                "Seasons must be non-decreasing when games are sorted by (date, game_id)."
            )
        elif season > current_season:
            # Regress all tracked ratings toward ELO_INIT and reset rest tracking.
            elo = {
                team: ELO_INIT + carry * (rating - ELO_INIT)
                for team, rating in elo.items()
            }
            last_game_date.clear()
            current_season = season

        home_team = homes[i]
        away_team = aways[i]
        game_date = dates[i]

        # 1. Emit strictly pregame Elo features.
        h_elo = elo.get(home_team, ELO_INIT)
        a_elo = elo.get(away_team, ELO_INIT)
        home_elo_out[i] = h_elo
        away_elo_out[i] = a_elo

        # 2. Emit strictly pregame rest and back-to-back features.
        if use_explicit_rest:
            h_rest, h_b2b = _rest_from_explicit(home_rest_raw[i])
            a_rest, a_b2b = _rest_from_explicit(away_rest_raw[i])
        else:
            h_rest, h_b2b = _rest_from_date_gap(last_game_date.get(home_team), game_date)
            a_rest, a_b2b = _rest_from_date_gap(last_game_date.get(away_team), game_date)

        home_rest_out[i] = h_rest
        away_rest_out[i] = a_rest
        home_b2b_out[i] = h_b2b
        away_b2b_out[i] = a_b2b

        # 3. Update postgame state using current game outcome and date.
        expected_home = 1.0 / (
            1.0 + 10.0 ** (-((h_elo + home_adv) - a_elo) / ELO_SCALE)
        )
        home_win = 1.0 if home_pts_arr[i] > away_pts_arr[i] else 0.0
        delta = k * (home_win - expected_home)
        elo[home_team] = h_elo + delta
        elo[away_team] = a_elo - delta

        if not use_explicit_rest:
            last_game_date[home_team] = game_date
            last_game_date[away_team] = game_date

    df["home_elo"] = home_elo_out
    df["away_elo"] = away_elo_out
    df["elo_diff"] = home_elo_out - away_elo_out
    df["home_rest"] = home_rest_out
    df["away_rest"] = away_rest_out
    df["rest_diff"] = home_rest_out - away_rest_out
    df["home_b2b"] = home_b2b_out
    df["away_b2b"] = away_b2b_out
    df["b2b_diff"] = home_b2b_out - away_b2b_out
    return df


def _validate_feature_frame(df: pd.DataFrame, label: str) -> None:
    if df.empty:
        raise ValueError(f"{label} must be non-empty.")
    missing = [col for col in _FEATURE_COLS if col not in df.columns]
    if missing:
        raise ValueError(f"{label} is missing required feature columns: {missing}")
    for col in _FEATURE_COLS:
        if df[col].isna().any():
            raise ValueError(f"{label} column '{col}' contains missing values.")
        vals = df[col].to_numpy(dtype=float)
        if not np.isfinite(vals).all():
            raise ValueError(f"{label} column '{col}' contains non-finite values.")


def _validate_chronological_split(train: pd.DataFrame, test: pd.DataFrame) -> None:
    """Ensure train strictly precedes test chronologically with no overlap."""
    if "date" not in train.columns or "date" not in test.columns:
        raise ValueError("Both train and test must contain a 'date' column.")

    train_dates = _parse_dates(train["date"], "train")
    test_dates = _parse_dates(test["date"], "test")
    train_max_date = train_dates.max()
    test_min_date = test_dates.min()

    if "game_id" in train.columns and "game_id" in test.columns:
        if train["game_id"].isna().any() or test["game_id"].isna().any():
            raise ValueError("train/test column 'game_id' contains missing values.")
        train_ids = train["game_id"].astype(str).to_numpy()
        test_ids = test["game_id"].astype(str).to_numpy()
        if set(train_ids) & set(test_ids):
            raise ValueError("Chronological split invalid: train and test share game_id values.")
    if train_max_date >= test_min_date:
        raise ValueError(
            "Chronological split invalid: train must strictly precede test dates."
        )


def _extract_target(df: pd.DataFrame, label: str) -> np.ndarray:
    if "home_pts" in df.columns and "away_pts" in df.columns:
        if df["home_pts"].isna().any() or df["away_pts"].isna().any():
            raise ValueError(f"{label} contains missing scores in 'home_pts'/'away_pts'.")
        home_pts = df["home_pts"].to_numpy(dtype=float)
        away_pts = df["away_pts"].to_numpy(dtype=float)
        if not (np.isfinite(home_pts).all() and np.isfinite(away_pts).all()):
            raise ValueError(f"{label} contains non-finite scores in 'home_pts'/'away_pts'.")
        if (home_pts == away_pts).any():
            raise ValueError(
                f"{label} contains tied scores, which are invalid for regular season NBA."
            )
        return (home_pts > away_pts).astype(float)
    if "home_win" in df.columns:
        if df["home_win"].isna().any():
            raise ValueError(f"{label} contains missing values in 'home_win'.")
        y = df["home_win"].to_numpy(dtype=float)
        if not np.isin(y, (0.0, 1.0)).all():
            raise ValueError(f"{label} column 'home_win' must contain only 0 and 1.")
        return y
    raise ValueError(f"{label} must contain 'home_pts' and 'away_pts' (or 'home_win').")


def _design_matrix(df: pd.DataFrame, terms: tuple[str, ...]) -> np.ndarray:
    n_rows = len(df)
    columns = []
    for term in terms:
        if term == "intercept":
            values = np.ones(n_rows, dtype=float)
        elif term == "elo_diff_400":
            values = df["elo_diff"].to_numpy(dtype=float) / ELO_SCALE
        else:
            values = df[term].to_numpy(dtype=float)
        columns.append(values)
    return np.column_stack(columns)


def _fit_logistic_ridge(
    X: np.ndarray,
    y: np.ndarray,
    ridge_lambda: float,
) -> np.ndarray:
    """Fit logistic regression by minimizing mean NLL + L2 penalty on slopes."""
    n_samples, n_features = X.shape

    def loss_and_grad(beta: np.ndarray) -> tuple[float, np.ndarray]:
        eta = X @ beta
        nll = np.mean(np.logaddexp(0.0, eta) - y * eta)
        penalty = 0.5 * ridge_lambda * float(np.dot(beta[1:], beta[1:]))
        loss = float(nll + penalty)

        grad = (X.T @ (expit(eta) - y)) / n_samples
        grad[1:] += ridge_lambda * beta[1:]
        return loss, grad

    result = minimize(
        fun=loss_and_grad,
        x0=np.zeros(n_features, dtype=float),
        jac=True,
        method="L-BFGS-B",
        options={"ftol": 1e-12, "gtol": 1e-8, "maxiter": 1000},
    )
    if not result.success:
        raise RuntimeError(f"Logistic regression failed to converge: {result.message}")
    return result.x


def predict_fold(
    train: pd.DataFrame,
    test: pd.DataFrame,
    *,
    ridge_lambda: float = DEFAULT_RIDGE_LAMBDA,
    prob_clip: float = DEFAULT_PROB_CLIP,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit home-rate, Elo, and Elo+rest models on ``train`` and score ``test``.

    Parameters
    ----------
    train : pd.DataFrame
        Training feature frame produced by :func:`build_features` (must include
        ``date``, ``elo_diff``, ``rest_diff``, ``b2b_diff``, and outcomes via
        ``home_pts``/``away_pts`` or ``home_win``).
    test : pd.DataFrame
        Chronologically later test feature frame. ``train`` and ``test`` must
        have strictly separated dates. Test outcomes are never read.
    ridge_lambda : float, default ``1e-6``
        Non-negative L2 penalty weight on non-intercept logistic coefficients.
    prob_clip : float, default ``1e-6``
        Symmetric clipping bound in ``(0, 0.5)`` for log-loss scoring.

    Returns
    -------
    predictions : pd.DataFrame
        Copy of ``test`` preserving all original columns and index, plus:
        - ``p_home``: constant training home-win frequency baseline.
        - ``p_elo``: logistic regression on ``intercept`` and ``elo_diff / 400``.
        - ``p_rest``: logistic regression on ``intercept``, ``elo_diff / 400``,
          ``rest_diff``, and ``b2b_diff``.
        All probabilities are clipped to ``[prob_clip, 1 - prob_clip]``.
    coefficients : pd.DataFrame
        Long table with columns ``model``, ``term``, ``estimate``:
        - ``home``: ``home_win_rate`` (probability scale).
        - ``elo``: ``intercept``, ``elo_diff_400`` (log-odds scale; positive
          ``elo_diff_400`` favors the home team).
        - ``rest``: ``intercept``, ``elo_diff_400``, ``rest_diff``,
          ``b2b_diff`` (log-odds scale; positive ``rest_diff`` and negative
          ``b2b_diff`` favor the home team).
    """
    if not np.isfinite(ridge_lambda) or ridge_lambda < 0.0:
        raise ValueError(f"ridge_lambda must be finite and >= 0, got {ridge_lambda!r}.")
    if not np.isfinite(prob_clip) or not (0.0 < prob_clip < 0.5):
        raise ValueError(f"prob_clip must be in (0, 0.5), got {prob_clip!r}.")

    _validate_feature_frame(train, "train")
    _validate_feature_frame(test, "test")
    _validate_chronological_split(train, test)

    y_train = _extract_target(train, "train")

    if np.unique(y_train).size < 2:
        raise ValueError("Training needs both home and away wins.")

    # Constant home-win-rate baseline
    p_home_raw = float(np.mean(y_train))
    p_home_clipped = float(np.clip(p_home_raw, prob_clip, 1.0 - prob_clip))

    # Elo logistic model: intercept + elo_diff / 400
    X_train_elo = _design_matrix(train, _ELO_TERMS)
    X_test_elo = _design_matrix(test, _ELO_TERMS)
    beta_elo = _fit_logistic_ridge(X_train_elo, y_train, ridge_lambda)
    p_elo = np.clip(expit(X_test_elo @ beta_elo), prob_clip, 1.0 - prob_clip)

    # Elo + rest logistic model: intercept + elo_diff / 400 + rest_diff + b2b_diff
    X_train_rest = _design_matrix(train, _REST_TERMS)
    X_test_rest = _design_matrix(test, _REST_TERMS)
    beta_rest = _fit_logistic_ridge(X_train_rest, y_train, ridge_lambda)
    p_rest = np.clip(expit(X_test_rest @ beta_rest), prob_clip, 1.0 - prob_clip)

    predictions = test.copy()
    predictions["p_home"] = np.full(len(test), p_home_clipped, dtype=float)
    predictions["p_elo"] = p_elo
    predictions["p_rest"] = p_rest

    coef_rows = [("home", "home_win_rate", p_home_raw)]
    coef_rows.extend(
        ("elo", term, float(est)) for term, est in zip(_ELO_TERMS, beta_elo)
    )
    coef_rows.extend(
        ("rest", term, float(est)) for term, est in zip(_REST_TERMS, beta_rest)
    )
    coefficients = pd.DataFrame(coef_rows, columns=["model", "term", "estimate"])

    return predictions, coefficients
