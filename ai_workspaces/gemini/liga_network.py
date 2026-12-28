"""Liga Portugal player contribution & passing concentration analytics.

Approach 1 (exact aggregate metrics — no invented directed pass edges).
Analyzes the complete 2025-26 baseline and the live 2026-27 season strictly
separately using committed Opta player-match and fixture CSVs under
``liga-portugal-passing/data/``.

Outputs saved to ``ai_workspaces/gemini/outputs/liga_portugal/``:
    For each season slug (``2025_26``, ``2026_27``):
    - <slug>_team_concentration.csv
    - <slug>_leave_one_out.csv
    - <slug>_player_rankings.csv
    - <slug>_match_level.csv
    - <slug>_leader_absence_summary.csv
    - <slug>_match_ols.csv
    - <slug>_concentration_overview.png
    - <slug>_top_contributors.png
    - <slug>_leader_absence.png

Example:
    python ai_workspaces/gemini/liga_network.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats


REPO_ROOT = Path(__file__).resolve().parents[2]
LIGA_DATA_ROOT = REPO_ROOT / "liga-portugal-passing" / "data"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "outputs" / "liga_portugal"

MIN_MINUTES_Z = 450
POSITION_GROUP = {
    "Goalkeeper": "Goalkeeper",
    "Defender": "Defender",
    "Wing Back": "Defender",
    "Defensive Midfielder": "Midfielder",
    "Midfielder": "Midfielder",
    "Attacking Midfielder": "Midfielder",
    "Striker": "Forward",
    "Forward": "Forward",
    "Substitute": "Substitute",
}
ROLE_COLORS = {
    "Defender": "#457b9d",
    "Midfielder": "#2a9d8f",
    "Forward": "#e76f51",
}

SEASONS = [
    {
        "slug": "2025_26",
        "label": "2025-26 (Complete Baseline)",
        "data_dir": LIGA_DATA_ROOT,
        "fixtures_file": "fixtures_2025_2026.csv",
    },
    {
        "slug": "2026_27",
        "label": "2026-27 (Live / Incomplete)",
        "data_dir": LIGA_DATA_ROOT / "2026_2027",
        "fixtures_file": "fixtures_2026_2027.csv",
    },
]


def gini_coefficient(values: np.ndarray) -> float:
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return float("nan")
    total = float(np.sum(x))
    if total <= 0.0:
        return 0.0
    x = np.sort(x)
    n = len(x)
    idx = np.arange(1, n + 1, dtype=float)
    return float((2.0 * np.sum(idx * x) / (n * total)) - (n + 1.0) / n)


def shannon_entropy(shares: np.ndarray) -> tuple[float, float, float]:
    """Return (H_nats, H_normalized, exp(H_nats))."""
    p = np.asarray(shares, dtype=float)
    p = p[p > 0.0]
    if len(p) == 0:
        return float("nan"), float("nan"), float("nan")
    h = float(-np.sum(p * np.log(p)))
    h_norm = float(h / np.log(len(p))) if len(p) > 1 else 0.0
    return h, h_norm, float(np.exp(h))


def concentration_metrics(pass_counts: np.ndarray) -> dict[str, float]:
    x = np.asarray(pass_counts, dtype=float)
    x = x[np.isfinite(x)]
    total = float(np.sum(x))
    if len(x) == 0 or total <= 0.0:
        return {
            "top1_share": np.nan,
            "top3_share": np.nan,
            "pass_hhi": np.nan,
            "effective_passers": np.nan,
            "pass_gini": np.nan,
            "shannon_entropy_nats": np.nan,
            "shannon_entropy_norm": np.nan,
            "entropy_effective_passers": np.nan,
            "share_sum": np.nan,
        }
    x_desc = np.sort(x)[::-1]
    shares = x_desc / total
    hhi = float(np.sum(shares**2))
    h_nats, h_norm, h_eff = shannon_entropy(shares)
    return {
        "top1_share": float(shares[0]),
        "top3_share": float(np.sum(shares[:3])),
        "pass_hhi": hhi,
        "effective_passers": float(1.0 / hhi) if hhi > 0 else np.nan,
        "pass_gini": gini_coefficient(x),
        "shannon_entropy_nats": h_nats,
        "shannon_entropy_norm": h_norm,
        "entropy_effective_passers": h_eff,
        "share_sum": float(np.sum(shares)),
    }


def modal_role(positions: pd.Series) -> str:
    roles = positions.dropna().astype(str)
    non_sub = roles[roles.ne("Substitute") & roles.ne("")]
    src = non_sub if len(non_sub) else roles
    if src.empty:
        return "Unknown"
    mode = src.mode()
    raw = mode.iloc[0] if len(mode) else src.iloc[0]
    return POSITION_GROUP.get(raw, raw)


def fit_ols(df: pd.DataFrame, y_col: str, x_cols: list[str], model_label: str) -> pd.DataFrame:
    """Exact OLS via numpy/scipy returning tidy coefficient table."""
    sub = df[[y_col, *x_cols]].dropna().copy()
    n = len(sub)
    X = np.column_stack([np.ones(n), *[sub[c].to_numpy(dtype=float) for c in x_cols]])
    y = sub[y_col].to_numpy(dtype=float)
    names = ["intercept", *x_cols]
    k = X.shape[1]
    df_resid = n - k

    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    rss = float(np.sum(resid**2))
    tss = float(np.sum((y - y.mean()) ** 2))
    sigma2 = rss / df_resid
    cov = sigma2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    t_vals = beta / se
    p_vals = 2.0 * stats.t.sf(np.abs(t_vals), df=df_resid)
    t_crit = float(stats.t.ppf(0.975, df=df_resid))
    r2 = 1.0 - rss / tss if tss > 0 else np.nan
    adj_r2 = 1.0 - (1.0 - r2) * (n - 1) / df_resid if np.isfinite(r2) else np.nan

    rows = []
    for i, name in enumerate(names):
        rows.append(
            {
                "model": model_label,
                "outcome": y_col,
                "term": name,
                "estimate": float(beta[i]),
                "std_error": float(se[i]),
                "ci_low_95": float(beta[i] - t_crit * se[i]),
                "ci_high_95": float(beta[i] + t_crit * se[i]),
                "t_stat": float(t_vals[i]),
                "p_value": float(p_vals[i]),
                "n_obs": n,
                "r_squared": r2,
                "adj_r_squared": adj_r2,
            }
        )
    return pd.DataFrame(rows)


def compute_team_concentration(
    player_team: pd.DataFrame, teams: pd.DataFrame
) -> pd.DataFrame:
    rows = []
    for team, grp in player_team.groupby("team_name"):
        grp = grp.sort_values("passes_attempted", ascending=False).reset_index(drop=True)
        metrics = concentration_metrics(grp["passes_attempted"].to_numpy(dtype=float))
        top1 = grp.iloc[0]
        rows.append(
            {
                "team_name": team,
                "top1_player": top1["player_name"],
                "top1_player_id": top1["player_id"],
                "top1_passes": int(round(float(top1["passes_attempted"]))),
                "top3_players": " | ".join(grp.head(3)["player_name"].tolist()),
                "n_players_with_passes": int((grp["passes_attempted"] > 0).sum()),
                **metrics,
            }
        )
    conc_df = pd.DataFrame(rows).merge(teams, on="team_name", how="left")
    conc_df = conc_df.sort_values("pass_hhi", ascending=False).reset_index(drop=True)
    return conc_df


def compute_leave_one_out(
    player_team: pd.DataFrame, conc_df: pd.DataFrame
) -> pd.DataFrame:
    base_lookup = conc_df.set_index("team_name")
    rows = []
    for team, grp in player_team.groupby("team_name"):
        grp = grp.sort_values("passes_attempted", ascending=False).reset_index(drop=True)
        base = base_lookup.loc[team]
        total_pass = float(grp["passes_attempted"].sum())
        total_key = float(grp["key_passes"].sum())
        total_ft = float(grp["final_third_passes_completed"].sum())
        all_passes = grp["passes_attempted"].to_numpy(dtype=float)

        for i in range(len(grp)):
            row = grp.iloc[i]
            rem = np.delete(all_passes, i)
            loo = concentration_metrics(rem)
            p_att = float(row["passes_attempted"])
            if p_att <= 0:
                continue
            rows.append(
                {
                    "team_name": team,
                    "player_id": row["player_id"],
                    "player_name": row["player_name"],
                    "role": row["role"],
                    "minutes": float(row["minutes"]),
                    "passes_attempted": p_att,
                    "team_share": p_att / total_pass if total_pass > 0 else np.nan,
                    "share_key_passes": float(row["key_passes"]) / total_key if total_key > 0 else np.nan,
                    "share_final_third_completed": (
                        float(row["final_third_passes_completed"]) / total_ft if total_ft > 0 else np.nan
                    ),
                    "is_team_leader": bool(i == 0),
                    "base_top1_share": float(base["top1_share"]),
                    "loo_top1_share": loo["top1_share"],
                    "delta_top1_share": loo["top1_share"] - float(base["top1_share"]),
                    "base_hhi": float(base["pass_hhi"]),
                    "loo_hhi": loo["pass_hhi"],
                    "delta_hhi": loo["pass_hhi"] - float(base["pass_hhi"]),
                    "base_effective_passers": float(base["effective_passers"]),
                    "loo_effective_passers": loo["effective_passers"],
                    "delta_effective_passers": loo["effective_passers"] - float(base["effective_passers"]),
                    "base_gini": float(base["pass_gini"]),
                    "loo_gini": loo["pass_gini"],
                    "delta_gini": loo["pass_gini"] - float(base["pass_gini"]),
                    "base_shannon_entropy_nats": float(base["shannon_entropy_nats"]),
                    "loo_shannon_entropy_nats": loo["shannon_entropy_nats"],
                    "delta_shannon_entropy_nats": (
                        loo["shannon_entropy_nats"] - float(base["shannon_entropy_nats"])
                    ),
                }
            )
    loo_df = pd.DataFrame(rows).sort_values("team_share", ascending=False).reset_index(drop=True)
    return loo_df


def compute_player_rankings(
    player_team: pd.DataFrame, min_minutes: int = MIN_MINUTES_Z
) -> pd.DataFrame:
    df = player_team.copy()
    for col, src in [
        ("passes_attempted_p90", "passes_attempted"),
        ("key_passes_p90", "key_passes"),
        ("final_third_completed_p90", "final_third_passes_completed"),
    ]:
        if col not in df.columns:
            df[col] = np.where(df["minutes"] > 0, 90.0 * df[src] / df["minutes"], np.nan)

    df = df.loc[
        (df["minutes"] >= min_minutes)
        & (df["role"].isin(["Defender", "Midfielder", "Forward"]))
    ].copy()

    z_metrics = [
        "passes_attempted_p90",
        "pass_accuracy",
        "key_passes_p90",
        "final_third_completed_p90",
    ]
    for metric in z_metrics:
        z_col = f"{metric}_z"
        df[z_col] = df.groupby("role")[metric].transform(
            lambda s: (s - s.mean()) / s.std(ddof=0) if s.std(ddof=0) > 0 else 0.0
        )

    df["volume_accuracy_z"] = 0.5 * (
        df["passes_attempted_p90_z"] + df["pass_accuracy_z"]
    )
    df["progression_z"] = 0.5 * (
        df["key_passes_p90_z"] + df["final_third_completed_p90_z"]
    )
    df["composite_z"] = df[[f"{m}_z" for m in z_metrics]].mean(axis=1)
    df = df.sort_values("composite_z", ascending=False).reset_index(drop=True)
    df["rank_overall"] = np.arange(1, len(df) + 1)
    df["rank_in_role"] = df.groupby("role").cumcount() + 1
    return df


def compute_match_level_and_impact(
    player_match: pd.DataFrame,
    fixtures: pd.DataFrame,
    teams: pd.DataFrame,
    conc_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    team_map = dict(zip(teams["fixture_team_name"], teams["team_name"]))
    played = fixtures.loc[fixtures["match_status"].eq("Played")].copy()
    played["home_short"] = played["home_team"].map(team_map)
    played["away_short"] = played["away_team"].map(team_map)
    if played["home_short"].isna().any() or played["away_short"].isna().any():
        missing = sorted(
            set(played.loc[played["home_short"].isna(), "home_team"])
            | set(played.loc[played["away_short"].isna(), "away_team"])
        )
        raise ValueError(f"Unmapped fixture team names: {missing}")

    played["home_score"] = pd.to_numeric(played["home_score"], errors="coerce")
    played["away_score"] = pd.to_numeric(played["away_score"], errors="coerce")

    leader_map = dict(zip(conc_df["team_name"], conc_df["top1_player_id"]))
    leader_name_map = dict(zip(conc_df["team_name"], conc_df["top1_player"]))

    team_match_passes = (
        player_match.groupby(["match_id", "team_name"], as_index=False)["totalPass"]
        .sum()
        .rename(columns={"totalPass": "team_passes"})
    )
    leader_match = (
        player_match.groupby(["match_id", "team_name", "player_id"], as_index=False)["totalPass"]
        .sum()
        .rename(columns={"totalPass": "player_match_passes"})
    )

    rows = []
    for _, fx in played.iterrows():
        mid = fx["match_id"]
        match_date = fx["match_date"]
        h_team, a_team = fx["home_short"], fx["away_short"]
        hs, as_ = int(fx["home_score"]), int(fx["away_score"])
        for team, opp, gf, ga, is_home in [
            (h_team, a_team, hs, as_, 1),
            (a_team, h_team, as_, hs, 0),
        ]:
            pts = 3 if gf > ga else (1 if gf == ga else 0)
            lid = leader_map[team]
            l_row = leader_match.loc[
                (leader_match["match_id"] == mid)
                & (leader_match["team_name"] == team)
                & (leader_match["player_id"] == lid)
            ]
            l_played = int(len(l_row) > 0)
            l_passes = float(l_row["player_match_passes"].iloc[0]) if l_played else 0.0
            rows.append(
                {
                    "match_id": mid,
                    "match_date": match_date,
                    "team_name": team,
                    "opponent": opp,
                    "home": is_home,
                    "goals_for": gf,
                    "goals_against": ga,
                    "goal_difference": gf - ga,
                    "points": pts,
                    "leader_player_id": lid,
                    "leader_player": leader_name_map[team],
                    "leader_played": l_played,
                    "leader_passes": l_passes,
                }
            )

    mdf = pd.DataFrame(rows)
    mdf = mdf.merge(team_match_passes, on=["match_id", "team_name"], how="left")
    opp_passes = team_match_passes.rename(
        columns={"team_name": "opponent", "team_passes": "opp_passes"}
    )
    mdf = mdf.merge(opp_passes, on=["match_id", "opponent"], how="left")
    total_match_pass = mdf["team_passes"] + mdf["opp_passes"]
    mdf["possession_proxy"] = np.where(
        total_match_pass > 0, mdf["team_passes"] / total_match_pass, np.nan
    )

    # Leader above own median volume (among matches played)
    med_map = (
        mdf.loc[mdf["leader_played"] == 1]
        .groupby("team_name")["leader_passes"]
        .median()
        .to_dict()
    )
    mdf["leader_above_own_median"] = np.where(
        mdf["leader_played"] == 1,
        (mdf["leader_passes"] > mdf["team_name"].map(med_map)).astype(float),
        np.nan,
    )

    # Per-team summary
    team_rows = []
    for team, grp in mdf.groupby("team_name"):
        played_g = grp.loc[grp["leader_played"] == 1]
        missed_g = grp.loc[grp["leader_played"] == 0]
        mean_p = float(played_g["points"].mean()) if len(played_g) else np.nan
        mean_m = float(missed_g["points"].mean()) if len(missed_g) else np.nan
        team_rows.append(
            {
                "team_name": team,
                "leader_player": leader_name_map[team],
                "matches_total": int(len(grp)),
                "matches_played": int(len(played_g)),
                "matches_missed": int(len(missed_g)),
                "mean_points_played": mean_p,
                "mean_points_missed": mean_m,
                "points_diff_played_minus_missed": (
                    mean_p - mean_m if np.isfinite(mean_p) and np.isfinite(mean_m) else np.nan
                ),
                "mean_passes_played": float(played_g["team_passes"].mean()) if len(played_g) else np.nan,
                "mean_passes_missed": float(missed_g["team_passes"].mean()) if len(missed_g) else np.nan,
                "mean_poss_played": float(played_g["possession_proxy"].mean()) if len(played_g) else np.nan,
                "mean_poss_missed": float(missed_g["possession_proxy"].mean()) if len(missed_g) else np.nan,
            }
        )
    summary_df = pd.DataFrame(team_rows).sort_values(
        "points_diff_played_minus_missed", ascending=False
    ).reset_index(drop=True)

    # League-wide OLS models matching SPEC.md §2.2
    ols_tables = [
        fit_ols(mdf, "points", ["leader_played", "possession_proxy", "home"], "points_model"),
        fit_ols(mdf, "goal_difference", ["leader_played", "possession_proxy", "home"], "gd_model"),
        fit_ols(mdf, "team_passes", ["leader_played", "possession_proxy", "home"], "passes_model"),
    ]
    ols_df = pd.concat(ols_tables, ignore_index=True)

    return mdf, summary_df, ols_df


def make_concentration_plot(conc_df: pd.DataFrame, label: str, out_path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.8), dpi=160)
    fig.patch.set_facecolor("white")

    # Left: Gini vs Effective Number of Passers (1/HHI), colored by points
    ax = axes[0]
    sc = ax.scatter(
        conc_df["effective_passers"],
        conc_df["pass_gini"],
        c=conc_df["points"],
        cmap="viridis",
        s=95,
        edgecolors="#222222",
        linewidths=0.6,
        zorder=3,
    )
    xs = conc_df["effective_passers"].to_numpy(dtype=float)
    ys = conc_df["pass_gini"].to_numpy(dtype=float)
    x_span = float(xs.max() - xs.min()) or 1.0
    y_span = float(ys.max() - ys.min()) or 1.0
    ax.set_xlim(xs.min() - 0.08 * x_span, xs.max() + 0.14 * x_span)
    ax.set_ylim(ys.min() - 0.08 * y_span, ys.max() + 0.08 * y_span)

    # Simple deterministic label placement to reduce collisions on dense clusters.
    placed: list[tuple[float, float]] = []
    candidate_offsets = [
        (0.0, 0.028),
        (0.0, -0.030),
        (0.030, 0.018),
        (-0.045, 0.022),
        (0.035, -0.022),
        (-0.055, -0.022),
        (0.0, 0.052),
        (0.0, -0.052),
        (0.055, 0.035),
        (-0.075, 0.035),
        (0.055, -0.038),
        (-0.075, -0.038),
    ]
    order = np.argsort(ys)[::-1]
    for idx_i in order:
        row = conc_df.iloc[idx_i]
        xi, yi = float(xs[idx_i]), float(ys[idx_i])
        nx, ny = (xi - xs.min()) / x_span, (yi - ys.min()) / y_span
        best_pos = (nx, ny + 0.028)
        best_score = -1.0
        for dx, dy in candidate_offsets:
            # Prefer labels that stay inside the padded axes and away from other labels/points.
            cx, cy = nx + dx, ny + dy
            if cx > 0.90 or cx < -0.04 or cy > 1.04 or cy < -0.04:
                continue
            min_d = min(
                [np.hypot((cx - px) * 1.1, (cy - py) * 2.1) for px, py in placed],
                default=9.9,
            )
            if min_d > best_score:
                best_score = min_d
                best_pos = (cx, cy)
            if min_d > 0.14:
                break
        placed.append(best_pos)
        lx = xs.min() + best_pos[0] * x_span
        ly = ys.min() + best_pos[1] * y_span
        ha = "right" if best_pos[0] > 0.80 else ("left" if best_pos[0] < 0.05 else "center")
        ax.annotate(
            row["team_name"],
            (xi, yi),
            xytext=(lx, ly),
            ha=ha,
            va="center",
            fontsize=7.3,
            alpha=0.92,
            arrowprops={"arrowstyle": "-", "color": "#888888", "lw": 0.55, "alpha": 0.7},
            zorder=4,
        )
    cbar = fig.colorbar(sc, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("League points", fontsize=9)
    ax.set_title("Pass Inequality (Gini) vs. Effective Passers (1/HHI)", fontsize=10.8, fontweight="bold")
    ax.set_xlabel("Effective number of passers (1 / HHI)", fontsize=10)
    ax.set_ylabel("Gini coefficient", fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Right: Horizontal bar of Top-1 share annotated with Shannon entropy H
    ax2 = axes[1]
    plot_c = conc_df.sort_values("top1_share", ascending=True)
    y_pos = np.arange(len(plot_c))
    bars = ax2.barh(
        y_pos,
        plot_c["top1_share"] * 100.0,
        color="#3b6e8c",
        height=0.68,
        edgecolor="#222222",
        linewidth=0.4,
    )
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(plot_c["team_name"], fontsize=8.8)
    max_x = float((plot_c["top1_share"] * 100.0).max())
    ax2.set_xlim(0, max_x * 1.32)
    for bar, (_, row) in zip(bars, plot_c.iterrows()):
        ax2.text(
            bar.get_width() + 0.25,
            bar.get_y() + bar.get_height() / 2.0,
            f"{row['top1_share']*100:.1f}%  (H={row['shannon_entropy_nats']:.2f})",
            va="center",
            fontsize=7.8,
        )
    ax2.set_title("Top-1 Passer Share & Shannon Entropy (nats)", fontsize=10.8, fontweight="bold")
    ax2.set_xlabel("Top-1 passer share of team attempts (%)", fontsize=10)
    ax2.grid(True, axis="x", linestyle="--", alpha=0.35)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle(f"Liga Portugal {label} — Team Passing Concentration", fontsize=12.8, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def make_contributors_plot(
    rank_df: pd.DataFrame, loo_df: pd.DataFrame, label: str, out_path: Path
) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(15.0, 6.2), dpi=160)
    fig.patch.set_facecolor("white")

    # Left: Top 15 by composite position-adjusted z-score
    ax = axes[0]
    top_r = rank_df.head(15).iloc[::-1]
    lbls = [f"{r['player_name']} ({r['team_name']}, {r['role'][0]})" for _, r in top_r.iterrows()]
    colors = [ROLE_COLORS.get(r["role"], "#666666") for _, r in top_r.iterrows()]
    bars = ax.barh(np.arange(len(top_r)), top_r["composite_z"], color=colors, height=0.68, edgecolor="#222", linewidth=0.4)
    ax.set_yticks(np.arange(len(top_r)))
    ax.set_yticklabels(lbls, fontsize=8.3)
    for bar, val in zip(bars, top_r["composite_z"]):
        ax.text(val + 0.04, bar.get_y() + bar.get_height() / 2.0, f"{val:.2f}", va="center", fontsize=7.8)
    ax.set_xlim(0, float(top_r["composite_z"].max()) * 1.18)
    ax.set_title(f"Top 15 Composite Position Z-Score (min {MIN_MINUTES_Z} min)", fontsize=10.6, fontweight="bold")
    ax.set_xlabel("Mean z-score: vol/90, acc, key/90, final-3rd/90", fontsize=9.5)
    ax.grid(True, axis="x", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Legend for roles
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=c, label=r) for r, c in ROLE_COLORS.items()
    ]
    ax.legend(handles=handles, loc="lower right", fontsize=8.2, frameon=True, facecolor="white")

    # Right: Top 15 players by team pass share (with leave-one-out delta HHI)
    ax2 = axes[1]
    top_l = loo_df.head(15).iloc[::-1]
    lbls2 = [f"{r['player_name']} ({r['team_name']})" for _, r in top_l.iterrows()]
    bars2 = ax2.barh(
        np.arange(len(top_l)),
        top_l["team_share"] * 100.0,
        color="#5c6b73",
        height=0.68,
        edgecolor="#222",
        linewidth=0.4,
    )
    ax2.set_yticks(np.arange(len(top_l)))
    ax2.set_yticklabels(lbls2, fontsize=8.3)
    max_s = float((top_l["team_share"] * 100.0).max())
    ax2.set_xlim(0, max_s * 1.38)
    for bar, (_, r) in zip(bars2, top_l.iterrows()):
        ax2.text(
            bar.get_width() + 0.2,
            bar.get_y() + bar.get_height() / 2.0,
            f"{r['team_share']*100:.1f}%  (ΔHHI {r['delta_hhi']:+.4f})",
            va="center",
            fontsize=7.6,
        )
    ax2.set_title("Top 15 Single-Player Share & Leave-One-Out ΔHHI", fontsize=10.6, fontweight="bold")
    ax2.set_xlabel("Share of team attempted passes (%)", fontsize=9.5)
    ax2.grid(True, axis="x", linestyle="--", alpha=0.35)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle(f"Liga Portugal {label} — Player Contributions & Dependency", fontsize=12.6, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def make_leader_absence_plot(
    mdf: pd.DataFrame, summary_df: pd.DataFrame, ols_df: pd.DataFrame, label: str, out_path: Path
) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.4), dpi=160)
    fig.patch.set_facecolor("white")

    # Left: Overall mean points when leader played vs missed (95% CI)
    ax = axes[0]
    p_vals = mdf.loc[mdf["leader_played"] == 1, "points"].to_numpy(dtype=float)
    m_vals = mdf.loc[mdf["leader_played"] == 0, "points"].to_numpy(dtype=float)
    means = [float(np.mean(p_vals)), float(np.mean(m_vals))]
    ses = [
        float(stats.sem(p_vals)) * 1.96 if len(p_vals) > 1 else 0.0,
        float(stats.sem(m_vals)) * 1.96 if len(m_vals) > 1 else 0.0,
    ]
    bars = ax.bar(
        [f"Leader Played\n(n={len(p_vals)})", f"Leader Missed\n(n={len(m_vals)})"],
        means,
        yerr=ses,
        capsize=6,
        color=["#2a9d8f", "#e76f51"],
        width=0.52,
        edgecolor="#222",
        linewidth=0.6,
    )
    for bar, mu, err in zip(bars, means, ses):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            mu + err + 0.05,
            f"{mu:.2f} pts",
            ha="center",
            va="bottom",
            fontsize=9.8,
            fontweight="bold",
        )

    ols_row = ols_df.loc[(ols_df["model"] == "points_model") & (ols_df["term"] == "leader_played")].iloc[0]
    ax.set_title(
        f"Mean Team Points: Played vs. Missed\n"
        f"OLS adj. effect = {ols_row['estimate']:+.3f} pts (p = {ols_row['p_value']:.3f})",
        fontsize=10.6,
        fontweight="bold",
    )
    ax.set_ylabel("Points per match (mean ± 95% CI)", fontsize=10)
    top_y = max(mu + err for mu, err in zip(means, ses))
    ax.set_ylim(0, top_y + 0.35)
    ax.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Right: Per-team played minus missed points (clubs with >=1 missed match)
    ax2 = axes[1]
    sub = summary_df.dropna(subset=["points_diff_played_minus_missed"]).sort_values(
        "points_diff_played_minus_missed", ascending=True
    )
    if len(sub):
        vals = sub["points_diff_played_minus_missed"].to_numpy(dtype=float)
        colors = ["#2a9d8f" if v >= 0 else "#e76f51" for v in vals]
        ax2.barh(np.arange(len(sub)), vals, color=colors, height=0.66, edgecolor="#222", linewidth=0.4)
        ax2.axvline(0.0, color="#222222", linewidth=0.9)
        ax2.set_yticks(np.arange(len(sub)))
        ax2.set_yticklabels(
            [f"{r['team_name']} (missed {int(r['matches_missed'])})" for _, r in sub.iterrows()],
            fontsize=8.1,
        )
    ax2.set_title("Per-Club Points Diff (Played − Missed)", fontsize=10.6, fontweight="bold")
    ax2.set_xlabel("Mean points difference per match", fontsize=10)
    ax2.grid(True, axis="x", linestyle="--", alpha=0.35)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle(
        f"Liga Portugal {label} — Leading-Passer Absence Contrast (Observational, Non-Causal)",
        fontsize=12.2,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def run_season(cfg: dict, output_dir: Path) -> None:
    slug = cfg["slug"]
    label = cfg["label"]
    data_dir: Path = cfg["data_dir"]

    player_match = pd.read_csv(data_dir / "player_match_passing.csv")
    player_team = pd.read_csv(data_dir / "player_team_season_passing.csv")
    teams = pd.read_csv(data_dir / "team_season_passing_and_table.csv")
    fixtures = pd.read_csv(data_dir / cfg["fixtures_file"])

    # Consistently recover non-substitute modal role from player-match rows
    roles = (
        player_match.groupby(["player_id", "team_name"])["position"]
        .apply(modal_role)
        .rename("role")
        .reset_index()
    )
    player_team = player_team.merge(roles, on=["player_id", "team_name"], how="left")
    player_team["role"] = player_team["role"].fillna("Unknown")

    conc_df = compute_team_concentration(player_team, teams)
    loo_df = compute_leave_one_out(player_team, conc_df)
    rank_df = compute_player_rankings(player_team, min_minutes=MIN_MINUTES_Z)
    mdf, absence_df, ols_df = compute_match_level_and_impact(player_match, fixtures, teams, conc_df)

    conc_df.to_csv(output_dir / f"{slug}_team_concentration.csv", index=False)
    loo_df.to_csv(output_dir / f"{slug}_leave_one_out.csv", index=False)
    rank_df.to_csv(output_dir / f"{slug}_player_rankings.csv", index=False)
    mdf.to_csv(output_dir / f"{slug}_match_level.csv", index=False)
    absence_df.to_csv(output_dir / f"{slug}_leader_absence_summary.csv", index=False)
    ols_df.to_csv(output_dir / f"{slug}_match_ols.csv", index=False)

    make_concentration_plot(conc_df, label, output_dir / f"{slug}_concentration_overview.png")
    make_contributors_plot(rank_df, loo_df, label, output_dir / f"{slug}_top_contributors.png")
    make_leader_absence_plot(mdf, absence_df, ols_df, label, output_dir / f"{slug}_leader_absence.png")

    # Console summary
    n_matches = int(fixtures["match_status"].eq("Played").sum())
    print(f"\n==================== LIGA PORTUGAL {label} ====================")
    print(f"Matches: {n_matches} ({len(mdf)} team-matches) | Teams: {len(conc_df)} | Qualifying players (≥{MIN_MINUTES_Z} min): {len(rank_df)}")
    print(
        f"League mean concentration: "
        f"Top-1 = {conc_df['top1_share'].mean():.3f} | "
        f"Top-3 = {conc_df['top3_share'].mean():.3f} | "
        f"HHI = {conc_df['pass_hhi'].mean():.4f} | "
        f"Eff. passers (1/HHI) = {conc_df['effective_passers'].mean():.2f} | "
        f"Gini = {conc_df['pass_gini'].mean():.3f} | "
        f"Entropy H = {conc_df['shannon_entropy_nats'].mean():.3f} nats"
    )
    print("\nMost concentrated clubs (highest HHI):")
    print(
        conc_df[["team_name", "top1_player", "top1_share", "top3_share", "pass_hhi", "effective_passers", "pass_gini", "shannon_entropy_nats", "points"]]
        .head(5)
        .to_string(index=False)
    )
    print("\nLeast concentrated clubs (lowest HHI):")
    print(
        conc_df[["team_name", "top1_player", "top1_share", "top3_share", "pass_hhi", "effective_passers", "pass_gini", "shannon_entropy_nats", "points"]]
        .tail(3)
        .to_string(index=False)
    )
    print(f"\nTop 8 players by composite position-adjusted z-score (≥{MIN_MINUTES_Z} min):")
    print(
        rank_df[
            ["rank_overall", "player_name", "team_name", "role", "minutes", "passes_attempted_p90", "pass_accuracy", "key_passes_p90", "final_third_completed_p90", "composite_z"]
        ]
        .head(8)
        .to_string(index=False)
    )
    print("\nTop 5 single-player share / leave-one-out concentration impacts:")
    print(
        loo_df[
            ["player_name", "team_name", "passes_attempted", "team_share", "delta_top1_share", "delta_hhi", "delta_effective_passers", "delta_gini"]
        ]
        .head(5)
        .to_string(index=False)
    )
    p_vals = mdf.loc[mdf["leader_played"] == 1, "points"].to_numpy(dtype=float)
    m_vals = mdf.loc[mdf["leader_played"] == 0, "points"].to_numpy(dtype=float)
    t_stat, welch_p = stats.ttest_ind(p_vals, m_vals, equal_var=False)
    pts_ols = ols_df.loc[(ols_df["model"] == "points_model") & (ols_df["term"] == "leader_played")].iloc[0]
    pass_ols = ols_df.loc[(ols_df["model"] == "passes_model") & (ols_df["term"] == "leader_played")].iloc[0]
    print(
        f"\nLeader-absence contrast (observational, non-causal): "
        f"Played mean={np.mean(p_vals):.3f} (n={len(p_vals)}) vs. "
        f"Missed mean={np.mean(m_vals):.3f} (n={len(m_vals)}), "
        f"unadj. diff={np.mean(p_vals)-np.mean(m_vals):+.3f} pts (Welch p={welch_p:.4f})"
    )
    print(
        f"  OLS (points ~ leader + poss_proxy + home): "
        f"coef={pts_ols['estimate']:+.3f} ± {pts_ols['std_error']:.3f} pts "
        f"(95% CI {pts_ols['ci_low_95']:+.3f} to {pts_ols['ci_high_95']:+.3f}, p={pts_ols['p_value']:.4f}, R²={pts_ols['r_squared']:.3f})"
    )
    print(
        f"  OLS (team_passes ~ leader + poss_proxy + home): "
        f"coef={pass_ols['estimate']:+.1f} passes (p={pass_ols['p_value']:.4f}, R²={pass_ols['r_squared']:.3f})"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Liga Portugal player contribution and passing concentration analytics."
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for cfg in SEASONS:
        run_season(cfg, args.output_dir)
    print(f"\nSaved all tables and plots to {args.output_dir}")


if __name__ == "__main__":
    main()
