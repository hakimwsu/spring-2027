"""Linear-programming team ratings for NBA and Liga Portugal.

Authored by Grok Bot.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linprog

from simplex import solve_lp


def games_to_design(games: pd.DataFrame, teams: list[str], home_col: str, away_col: str, margin_col: str):
    index = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    m = len(games)
    A = np.zeros((m, n + 1))
    y = np.zeros(m)
    for k, row in enumerate(games.itertuples(index=False)):
        home = getattr(row, home_col)
        away = getattr(row, away_col)
        A[k, index[home]] = 1.0
        A[k, index[away]] = -1.0
        A[k, -1] = 1.0
        y[k] = float(getattr(row, margin_col))
    return A, y, index


def massey_l2(A: np.ndarray, y: np.ndarray) -> dict:
    n = A.shape[1] - 1
    # Constrained least squares: min ||A [r;h] - y|| with sum r = 0.
    # Solve KKT system.
    kkt = np.zeros((n + 2, n + 2))
    ata = A.T @ A
    kkt[: n + 1, : n + 1] = ata
    kkt[:n, n + 1] = 1.0
    kkt[n + 1, :n] = 1.0
    rhs = np.zeros(n + 2)
    rhs[: n + 1] = A.T @ y
    try:
        sol = np.linalg.solve(kkt, rhs)
    except np.linalg.LinAlgError:
        sol = np.linalg.lstsq(kkt, rhs, rcond=None)[0]
    ratings = sol[:n]
    ratings = ratings - ratings.mean()
    return {"ratings": ratings, "home_advantage": float(sol[n]), "method": "L2_Massey"}


def lad_l1_highs(A: np.ndarray, y: np.ndarray) -> dict:
    m, p = A.shape
    n = p - 1
    # vars: r[0:n], h, u[0:m], v[0:m]
    nvar = n + 1 + 2 * m
    c = np.zeros(nvar)
    c[n + 1 :] = 1.0
    A_eq = np.zeros((m + 1, nvar))
    b_eq = np.zeros(m + 1)
    A_eq[:m, :p] = A
    for k in range(m):
        A_eq[k, n + 1 + k] = -1.0
        A_eq[k, n + 1 + m + k] = 1.0
        b_eq[k] = y[k]
    A_eq[m, :n] = 1.0
    bounds = [(None, None)] * (n + 1) + [(0, None)] * (2 * m)
    result = linprog(c, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not result.success:
        raise RuntimeError(f"L1 HiGHS failed: {result.message}")
    ratings = result.x[:n]
    ratings = ratings - ratings.mean()
    residual = A @ np.concatenate([ratings, [result.x[n]]]) - y
    return {
        "ratings": ratings,
        "home_advantage": float(result.x[n]),
        "objective": float(np.sum(np.abs(residual))),
        "residuals": residual,
        "method": "L1_LAD",
        "success": True,
    }


def linf_highs(A: np.ndarray, y: np.ndarray) -> dict:
    m, p = A.shape
    n = p - 1
    # vars: r, h, t
    nvar = n + 2
    c = np.zeros(nvar)
    c[-1] = 1.0
    A_ub = np.zeros((2 * m, nvar))
    b_ub = np.zeros(2 * m)
    for k in range(m):
        A_ub[k, :p] = A[k]
        A_ub[k, -1] = -1.0
        b_ub[k] = y[k]
        A_ub[m + k, :p] = -A[k]
        A_ub[m + k, -1] = -1.0
        b_ub[m + k] = -y[k]
    A_eq = np.zeros((1, nvar))
    A_eq[0, :n] = 1.0
    bounds = [(None, None)] * (n + 1) + [(0, None)]
    result = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[0.0], bounds=bounds, method="highs")
    if not result.success:
        raise RuntimeError(f"Linf HiGHS failed: {result.message}")
    ratings = result.x[:n]
    ratings = ratings - ratings.mean()
    residual = A @ np.concatenate([ratings, [result.x[n]]]) - y
    dual = None
    if hasattr(result, "ineqlin") and result.ineqlin is not None:
        dual = np.asarray(result.ineqlin.marginals, dtype=float)
    binding = np.where(np.abs(np.abs(residual) - result.x[-1]) <= 1e-6)[0]
    return {
        "ratings": ratings,
        "home_advantage": float(result.x[n]),
        "objective": float(result.x[-1]),
        "residuals": residual,
        "binding_games": binding.tolist(),
        "dual_marginals": dual,
        "method": "Linf_Chebyshev",
        "success": True,
    }


def ranking_lp_highs(
    games: pd.DataFrame,
    teams: list[str],
    home_col: str,
    away_col: str,
    home_score: str,
    away_score: str,
    draw_band: float = 0.5,
) -> dict:
    """Soft-margin ranking LP. Wins want a rating gap of 1; draws want |r_h-r_a| <= draw_band."""
    index = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    decisive = []
    draws = []
    for row in games.itertuples(index=False):
        hs = float(getattr(row, home_score))
        aws = float(getattr(row, away_score))
        home = getattr(row, home_col)
        away = getattr(row, away_col)
        if hs == aws:
            draws.append((home, away))
            continue
        winner = home if hs > aws else away
        loser = away if hs > aws else home
        decisive.append((winner, loser))
    n_win = len(decisive)
    n_draw = len(draws)
    nvar = n + n_win + n_draw
    c = np.zeros(nvar)
    c[n:] = 1.0
    rows = []
    rhs = []
    for k, (winner, loser) in enumerate(decisive):
        row = np.zeros(nvar)
        # -(r_w - r_l + s) <= -1
        row[index[winner]] = -1.0
        row[index[loser]] = 1.0
        row[n + k] = -1.0
        rows.append(row)
        rhs.append(-1.0)
    for k, (home, away) in enumerate(draws):
        slack = n + n_win + k
        row1 = np.zeros(nvar)
        row1[index[home]] = 1.0
        row1[index[away]] = -1.0
        row1[slack] = -1.0
        rows.append(row1)
        rhs.append(draw_band)
        row2 = np.zeros(nvar)
        row2[index[home]] = -1.0
        row2[index[away]] = 1.0
        row2[slack] = -1.0
        rows.append(row2)
        rhs.append(draw_band)
    A_ub = np.vstack(rows) if rows else np.zeros((0, nvar))
    b_ub = np.asarray(rhs, dtype=float)
    A_eq = np.zeros((1, nvar))
    A_eq[0, :n] = 1.0
    bounds = [(None, None)] * n + [(0, None)] * (n_win + n_draw)
    result = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[0.0], bounds=bounds, method="highs")
    if not result.success:
        raise RuntimeError(f"ranking LP failed: {result.message}")
    ratings = result.x[:n]
    ratings = ratings - ratings.mean()
    win_slacks = result.x[n : n + n_win]
    draw_slacks = result.x[n + n_win :]
    return {
        "ratings": ratings,
        "objective": float(result.fun),
        "n_violations": int(np.sum(win_slacks > 1e-8)),
        "n_draw_violations": int(np.sum(draw_slacks > 1e-8)),
        "n_decisive": n_win,
        "n_draws": n_draw,
        "draw_band": draw_band,
        "method": "soft_margin_ranking_with_draws",
        "success": True,
    }


def l1_standard_form(A: np.ndarray, y: np.ndarray):
    """Convert a small L1 rating LP to min c x, Aeq x = b, x>=0."""
    m, p = A.shape
    n = p - 1
    # Use r_n = -sum_{i<n} r_i. Free vars: r_0..r_{n-2}, h. Split into +/-.
    n_free_r = n - 1
    n_free = n_free_r + 1
    # columns: free+ , free- , u, v
    nvar = 2 * n_free + 2 * m
    c = np.zeros(nvar)
    c[2 * n_free :] = 1.0
    Aeq = np.zeros((m, nvar))
    beq = y.copy()
    for k in range(m):
        # reconstruct coefficients for original r_i
        coeff = A[k, :n].copy()
        # r_n contribution: subtract A[k, n-1] from first n-1 ratings
        reduced = np.zeros(n_free)
        for i in range(n_free_r):
            reduced[i] = coeff[i] - coeff[n - 1]
        reduced[-1] = A[k, -1]
        Aeq[k, :n_free] = reduced
        Aeq[k, n_free : 2 * n_free] = -reduced
        Aeq[k, 2 * n_free + k] = -1.0
        Aeq[k, 2 * n_free + m + k] = 1.0
    return c, Aeq, beq, n_free_r


def recover_ratings_from_split(x: np.ndarray, n_free_r: int) -> tuple[np.ndarray, float]:
    n_free = n_free_r + 1
    free = x[:n_free] - x[n_free : 2 * n_free]
    ratings_head = free[:n_free_r]
    h = float(free[-1])
    last = -float(np.sum(ratings_head))
    ratings = np.concatenate([ratings_head, [last]])
    ratings = ratings - ratings.mean()
    return ratings, h


def verify_simplex_against_highs(A: np.ndarray, y: np.ndarray) -> dict:
    highs = lad_l1_highs(A, y)
    c, Aeq, beq, n_free_r = l1_standard_form(A, y)
    revised = solve_lp(c, Aeq, beq, method="revised")
    tableau = solve_lp(c, Aeq, beq, method="tableau")
    r_rev, h_rev = recover_ratings_from_split(revised.x, n_free_r)
    r_tab, h_tab = recover_ratings_from_split(tableau.x, n_free_r)
    return {
        "highs_objective": highs["objective"],
        "revised_status": revised.status,
        "tableau_status": tableau.status,
        "revised_objective": float(revised.fun),
        "tableau_objective": float(tableau.fun),
        "revised_obj_abs_diff": abs(float(revised.fun) - highs["objective"]),
        "tableau_obj_abs_diff": abs(float(tableau.fun) - highs["objective"]),
        "revised_rating_max_abs_diff": float(np.max(np.abs(r_rev - highs["ratings"]))),
        "tableau_rating_max_abs_diff": float(np.max(np.abs(r_tab - highs["ratings"]))),
        "revised_fit_max_abs_diff": float(np.max(np.abs((A @ np.concatenate([r_rev, [h_rev]])) - (A @ np.concatenate([highs["ratings"], [highs["home_advantage"]]])))))
        if revised.status == "optimal"
        else float("inf"),
        "tableau_fit_max_abs_diff": float(np.max(np.abs((A @ np.concatenate([r_tab, [h_tab]])) - (A @ np.concatenate([highs["ratings"], [highs["home_advantage"]]])))))
        if tableau.status == "optimal"
        else float("inf"),
        "revised_home_abs_diff": abs(h_rev - highs["home_advantage"]),
        "tableau_home_abs_diff": abs(h_tab - highs["home_advantage"]),
        "revised_nit": revised.nit,
        "tableau_nit": tableau.nit,
        "n_games": int(A.shape[0]),
        "n_teams": int(A.shape[1] - 1),
    }


def chronological_split(games: pd.DataFrame, date_col: str, train_frac: float = 0.7) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    ordered = games.sort_values([date_col]).reset_index(drop=True)
    dates = sorted(ordered[date_col].unique())
    cut_idx = max(1, int(np.floor(train_frac * len(dates))) - 1)
    cutoff = dates[cut_idx]
    train = ordered[ordered[date_col] <= cutoff].copy()
    test = ordered[ordered[date_col] > cutoff].copy()
    if train.empty or test.empty:
        raise RuntimeError("chronological split produced an empty side")
    return train, test, str(cutoff)


def evaluate_margin_model(A_test, y_test, ratings, home_advantage) -> dict:
    pred = A_test @ np.concatenate([ratings, [home_advantage]])
    err = pred - y_test
    decisive = y_test != 0
    if np.any(decisive):
        winner_acc = float(np.mean(np.sign(pred[decisive]) == np.sign(y_test[decisive])))
    else:
        winner_acc = float("nan")
    home_baseline = float(np.mean(y_test > 0))
    return {
        "n_test": int(len(y_test)),
        "n_decisive": int(np.sum(decisive)),
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err**2))),
        "winner_accuracy": winner_acc,
        "home_win_rate": home_baseline,
        "mean_predicted_margin": float(np.mean(pred)),
        "mean_actual_margin": float(np.mean(y_test)),
    }


def ratings_table(teams: list[str], ratings: np.ndarray, extra: dict | None = None) -> pd.DataFrame:
    frame = pd.DataFrame({"team": teams, "rating": ratings})
    if extra:
        for key, values in extra.items():
            frame[key] = values
    frame = frame.sort_values(["rating", "team"], ascending=[False, True]).reset_index(drop=True)
    frame["rank"] = np.arange(1, len(frame) + 1)
    return frame
