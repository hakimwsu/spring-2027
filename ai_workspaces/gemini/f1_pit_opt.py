"""Fuel-corrected tyre degradation and pit-window optimization for 2025 Hungary.

Uses ``data/f1/2025_hungary.csv`` (filtered to ``keep_for_model == True``) and
follows the linear fixed-effects specification in ``SPEC.md`` (§2.1):

    t_{il} = alpha_i + beta_{c(il)} + delta_{c(il)} * a_{il} + gamma * l + eps_{il}

Outputs saved under ``ai_workspaces/gemini/outputs/``:
    - hungary_2025_degradation_params.csv
    - hungary_2025_strategy_grid.csv
    - hungary_2025_comparison.csv
    - 01_degradation_curves.png
    - 02_pit_window_optimization.png
    - 03_strategy_comparison.png

Example:
    python ai_workspaces/gemini/f1_pit_opt.py
"""

from __future__ import annotations

import argparse
import itertools
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = REPO_ROOT / "data" / "f1" / "2025_hungary.csv"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"

COMPOUND_ORDER = ["SOFT", "MEDIUM", "HARD"]
COMPOUND_COLORS = {"SOFT": "#d62728", "MEDIUM": "#e0a800", "HARD": "#3b4252"}
MIN_STINT_LAPS = 8
PRIMARY_COMPOUNDS = ("MEDIUM", "HARD")


def fit_degradation_ols(clean_df: pd.DataFrame) -> dict:
    """Fit linear OLS with driver fixed effects, compound offsets, slopes, and fuel term."""
    df = clean_df.copy()
    df["compound"] = pd.Categorical(
        df["compound"],
        categories=[c for c in COMPOUND_ORDER if c in set(df["compound"].dropna())],
    )
    compounds = list(df["compound"].cat.categories)
    drivers = sorted(df["driver"].dropna().unique())
    ref_compound = "SOFT" if "SOFT" in compounds else compounds[0]

    # Build design matrix: intercept + non-ref drivers + non-ref compounds + compound*tyre_life + lap_number
    cols: list[np.ndarray] = [np.ones(len(df))]
    names: list[str] = ["intercept"]

    driver_col_names = []
    for drv in drivers[1:]:
        col_name = f"driver_{drv}"
        cols.append((df["driver"] == drv).to_numpy(dtype=float))
        names.append(col_name)
        driver_col_names.append((drv, col_name))

    compound_offset_names = {}
    for comp in compounds:
        if comp == ref_compound:
            continue
        col_name = f"compound_{comp}"
        cols.append((df["compound"] == comp).to_numpy(dtype=float))
        names.append(col_name)
        compound_offset_names[comp] = col_name

    slope_names = {}
    tyre_life = df["tyre_life"].to_numpy(dtype=float)
    for comp in compounds:
        col_name = f"deg_{comp}"
        mask = (df["compound"] == comp).to_numpy(dtype=float)
        cols.append(mask * tyre_life)
        names.append(col_name)
        slope_names[comp] = col_name

    lap_num = df["lap_number"].to_numpy(dtype=float)
    cols.append(lap_num)
    names.append("lap_number")

    X = np.column_stack(cols)
    y = df["lap_time_s"].to_numpy(dtype=float)
    n, k = X.shape

    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    rss = float(np.sum(resid**2))
    tss = float(np.sum((y - y.mean()) ** 2))
    df_resid = n - k
    sigma2 = rss / df_resid
    cov = sigma2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    t_vals = beta / se
    p_vals = 2.0 * stats.t.sf(np.abs(t_vals), df=df_resid)
    t_crit = float(stats.t.ppf(0.975, df=df_resid))

    r2 = 1.0 - rss / tss
    adj_r2 = 1.0 - (1.0 - r2) * (n - 1) / df_resid
    rmse = float(np.sqrt(rss / n))
    aic = float(n * np.log(rss / n) + 2.0 * k)
    bic = float(n * np.log(rss / n) + k * np.log(n))

    idx = {name: i for i, name in enumerate(names)}
    intercept = float(beta[idx["intercept"]])
    gamma = float(beta[idx["lap_number"]])

    driver_effects = {drivers[0]: 0.0}
    for drv, col_name in driver_col_names:
        driver_effects[drv] = float(beta[idx[col_name]])
    mean_driver_effect = float(np.mean(list(driver_effects.values())))

    # Compound baseline pace relative to reference driver, then shift to field average.
    compound_offsets = {}
    compound_slopes = {}
    param_rows = []
    for comp in compounds:
        c_off = 0.0 if comp == ref_compound else float(beta[idx[compound_offset_names[comp]]])
        s_idx = idx[slope_names[comp]]
        slope = float(beta[s_idx])
        slope_se = float(se[s_idx])
        compound_offsets[comp] = c_off
        compound_slopes[comp] = slope
        param_rows.append(
            {
                "term": f"deg_slope_{comp}",
                "compound": comp,
                "n_clean_laps": int((df["compound"] == comp).sum()),
                "estimate": slope,
                "std_error": slope_se,
                "ci_low_95": slope - t_crit * slope_se,
                "ci_high_95": slope + t_crit * slope_se,
                "t_stat": float(t_vals[s_idx]),
                "p_value": float(p_vals[s_idx]),
                "compound_offset_vs_ref_s": c_off,
                "base_pace_field_mean_s": intercept + mean_driver_effect + c_off,
            }
        )

    fuel_idx = idx["lap_number"]
    fuel_se = float(se[fuel_idx])
    param_rows.append(
        {
            "term": "fuel_burn_lap_number_gamma",
            "compound": "ALL",
            "n_clean_laps": n,
            "estimate": gamma,
            "std_error": fuel_se,
            "ci_low_95": gamma - t_crit * fuel_se,
            "ci_high_95": gamma + t_crit * fuel_se,
            "t_stat": float(t_vals[fuel_idx]),
            "p_value": float(p_vals[fuel_idx]),
            "compound_offset_vs_ref_s": np.nan,
            "base_pace_field_mean_s": np.nan,
        }
    )

    params_df = pd.DataFrame(param_rows)
    params_df["n_obs"] = n
    params_df["n_params"] = k
    params_df["r_squared"] = r2
    params_df["adj_r_squared"] = adj_r2
    params_df["rmse_s"] = rmse
    params_df["aic"] = aic
    params_df["bic"] = bic

    # Fuel- and driver-adjusted lap time (anchored to field-average driver at lap 1).
    drv_eff_vec = df["driver"].map(driver_effects).to_numpy(dtype=float)
    df["fuel_corrected_lap_s"] = (
        df["lap_time_s"].to_numpy(dtype=float)
        - (drv_eff_vec - mean_driver_effect)
        - gamma * (lap_num - 1.0)
    )
    df["predicted_lap_s"] = X @ beta
    df["residual_s"] = resid

    return {
        "n": n,
        "k": k,
        "r2": r2,
        "adj_r2": adj_r2,
        "rmse": rmse,
        "aic": aic,
        "bic": bic,
        "intercept": intercept,
        "gamma": gamma,
        "fuel_gain_per_lap_s": -gamma,
        "ref_compound": ref_compound,
        "compounds": compounds,
        "compound_offsets": compound_offsets,
        "compound_slopes": compound_slopes,
        "driver_effects": driver_effects,
        "mean_driver_effect": mean_driver_effect,
        "params_df": params_df,
        "df_fitted": df,
        "beta": beta,
        "cov": cov,
        "names": names,
        "idx": idx,
        "t_crit": t_crit,
    }


def predict_strategy_time(
    model: dict,
    stint_compounds: tuple[str, ...],
    pit_laps: tuple[int, ...],
    race_laps: int,
    pit_loss_s: float | list[float],
    driver: str | None = None,
) -> float:
    """Compute predicted total race time for a given compound sequence and pit laps."""
    if len(stint_compounds) != len(pit_laps) + 1:
        raise ValueError("Expected len(stint_compounds) == len(pit_laps) + 1.")

    drv_eff = (
        model["driver_effects"][driver]
        if driver is not None
        else model["mean_driver_effect"]
    )
    base = model["intercept"] + drv_eff
    gamma = model["gamma"]

    boundaries = [0, *pit_laps, race_laps]
    total_time = 0.0
    for s_idx, comp in enumerate(stint_compounds):
        start_lap = boundaries[s_idx] + 1
        end_lap = boundaries[s_idx + 1]
        stint_len = end_lap - start_lap + 1
        if stint_len <= 0:
            raise ValueError("Invalid stint boundaries.")
        laps = np.arange(start_lap, end_lap + 1, dtype=float)
        tyre_age = np.arange(0, stint_len, dtype=float)
        total_time += float(
            np.sum(
                base
                + model["compound_offsets"][comp]
                + model["compound_slopes"][comp] * tyre_age
                + gamma * laps
            )
        )

    if isinstance(pit_loss_s, (list, tuple)):
        total_time += float(np.sum(pit_loss_s))
    else:
        total_time += float(pit_loss_s) * len(pit_laps)
    return total_time


def search_strategies(
    model: dict,
    race_laps: int,
    pit_loss_s: float,
    compounds: tuple[str, ...] = PRIMARY_COMPOUNDS,
    min_stint_laps: int = MIN_STINT_LAPS,
) -> pd.DataFrame:
    """Enumerate all feasible dry 1-stop and 2-stop strategies."""
    rows = []

    # 1-stop strategies (>= 2 distinct compounds)
    for seq in itertools.product(compounds, repeat=2):
        if len(set(seq)) < 2:
            continue
        for p1 in range(min_stint_laps, race_laps - min_stint_laps + 1):
            t = predict_strategy_time(model, seq, (p1,), race_laps, pit_loss_s)
            rows.append(
                {
                    "n_stops": 1,
                    "strategy": "-".join(seq),
                    "stint_1": seq[0],
                    "stint_2": seq[1],
                    "stint_3": "",
                    "pit_lap_1": p1,
                    "pit_lap_2": pd.NA,
                    "stint_len_1": p1,
                    "stint_len_2": race_laps - p1,
                    "stint_len_3": pd.NA,
                    "pit_loss_total_s": pit_loss_s,
                    "predicted_race_time_s": t,
                }
            )

    # 2-stop strategies (>= 2 distinct compounds)
    for seq in itertools.product(compounds, repeat=3):
        if len(set(seq)) < 2:
            continue
        for p1 in range(min_stint_laps, race_laps - 2 * min_stint_laps + 1):
            for p2 in range(p1 + min_stint_laps, race_laps - min_stint_laps + 1):
                t = predict_strategy_time(model, seq, (p1, p2), race_laps, pit_loss_s)
                rows.append(
                    {
                        "n_stops": 2,
                        "strategy": "-".join(seq),
                        "stint_1": seq[0],
                        "stint_2": seq[1],
                        "stint_3": seq[2],
                        "pit_lap_1": p1,
                        "pit_lap_2": p2,
                        "stint_len_1": p1,
                        "stint_len_2": p2 - p1,
                        "stint_len_3": race_laps - p2,
                        "pit_loss_total_s": 2.0 * pit_loss_s,
                        "predicted_race_time_s": t,
                    }
                )

    grid = pd.DataFrame(rows)
    best_all = float(grid["predicted_race_time_s"].min())
    best_1 = float(grid.loc[grid["n_stops"] == 1, "predicted_race_time_s"].min())
    best_2 = float(grid.loc[grid["n_stops"] == 2, "predicted_race_time_s"].min())

    grid["delta_vs_best_overall_s"] = grid["predicted_race_time_s"] - best_all
    grid["delta_vs_best_1stop_s"] = grid["predicted_race_time_s"] - best_1
    grid["delta_vs_best_2stop_s"] = grid["predicted_race_time_s"] - best_2
    grid = grid.sort_values("predicted_race_time_s").reset_index(drop=True)
    return grid


def extract_actual_strategy(raw_df: pd.DataFrame, driver: str) -> dict:
    """Recover a driver's actual stint sequence, pit laps, and empirical pit losses."""
    sub = raw_df.loc[raw_df["driver"] == driver].sort_values("lap_number").copy()
    if sub.empty:
        raise ValueError(f"Driver '{driver}' not found in dataset.")

    stints = (
        sub.groupby("stint", sort=True, as_index=False)
        .agg(
            compound=("compound", lambda s: s.dropna().mode().iloc[0]),
            start_lap=("lap_number", "min"),
            end_lap=("lap_number", "max"),
            n_laps=("lap_number", "count"),
        )
        .sort_values("stint")
    )
    pits = sub.loc[sub["is_pit_in_lap"] == True].sort_values("lap_number")  # noqa: E712
    pit_laps = tuple(int(x) for x in pits["lap_number"].tolist())
    pit_losses = [float(x) for x in pits["empirical_pit_loss_s"].tolist()]
    stint_compounds = tuple(str(x) for x in stints["compound"].tolist())
    actual_total_lap_sum = float(sub["lap_time_s"].sum()) if sub["lap_time_s"].notna().all() else np.nan

    return {
        "driver": driver,
        "team": str(sub["team"].dropna().iloc[0]),
        "stint_compounds": stint_compounds,
        "strategy": "-".join(stint_compounds),
        "n_stops": len(pit_laps),
        "pit_laps": pit_laps,
        "pit_losses_s": pit_losses,
        "actual_lap_sum_s": actual_total_lap_sum,
        "max_lap": int(sub["lap_number"].max()),
        "stints_df": stints,
    }


def make_degradation_plot(model: dict, out_path: Path) -> None:
    df = model["df_fitted"]
    idx = model["idx"]
    cov = model["cov"]
    t_crit = model["t_crit"]
    ref_comp = model["ref_compound"]

    fig, ax = plt.subplots(figsize=(9.5, 5.6), dpi=160)
    fig.patch.set_facecolor("white")

    for comp in model["compounds"]:
        sub = df.loc[df["compound"] == comp]
        color = COMPOUND_COLORS.get(comp, "#555555")
        ax.scatter(
            sub["tyre_life"],
            sub["fuel_corrected_lap_s"],
            s=18,
            alpha=0.38,
            color=color,
            edgecolors="none",
        )

        x_grid = np.linspace(float(sub["tyre_life"].min()), float(sub["tyre_life"].max()), 80)
        base_field = model["intercept"] + model["mean_driver_effect"] + model["compound_offsets"][comp]
        slope = model["compound_slopes"][comp]
        # Anchor curve at lap 1 to match fuel_corrected_lap_s
        y_grid = base_field + slope * x_grid + model["gamma"] * 1.0

        # Pointwise 95% CI for compound offset + slope term at fixed lap=1
        slope_idx = idx[f"deg_{comp}"]
        if comp == ref_comp:
            var_line = (x_grid**2) * cov[slope_idx, slope_idx]
        else:
            off_idx = idx[f"compound_{comp}"]
            var_line = (
                cov[off_idx, off_idx]
                + (x_grid**2) * cov[slope_idx, slope_idx]
                + 2.0 * x_grid * cov[off_idx, slope_idx]
            )
        ci = t_crit * np.sqrt(np.maximum(var_line, 0.0))

        ax.plot(
            x_grid,
            y_grid,
            color=color,
            linewidth=2.3,
            label=f"{comp}: +{slope:.3f} s/lap (n={len(sub)})",
        )
        ax.fill_between(x_grid, y_grid - ci, y_grid + ci, color=color, alpha=0.14)

    ax.set_title(
        f"2025 Hungarian GP — Fuel-Corrected Tyre Degradation\n"
        f"Driver fixed effects, R² = {model['r2']:.3f}, fuel gain = {model['fuel_gain_per_lap_s']:.3f} s/lap",
        fontsize=12,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Tyre life (completed laps on set)", fontsize=10.5)
    ax.set_ylabel("Fuel- & driver-adjusted lap time (s, anchored to lap 1)", fontsize=10.5)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(frameon=True, facecolor="white", edgecolor="#dddddd", fontsize=9.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def make_pit_window_plot(
    grid: pd.DataFrame,
    best_1: pd.Series,
    best_2: pd.Series,
    ver_actual: dict,
    nor_actual: dict,
    pit_loss_s: float,
    out_path: Path,
) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9), dpi=160)
    fig.patch.set_facecolor("white")

    # Panel 1: 1-stop curves
    ax = axes[0]
    g1 = grid.loc[grid["n_stops"] == 1].copy()
    for strat, color in [("HARD-MEDIUM", "#3b4252"), ("MEDIUM-HARD", "#e0a800")]:
        sub = g1.loc[g1["strategy"] == strat].sort_values("pit_lap_1")
        ax.plot(
            sub["pit_lap_1"],
            sub["delta_vs_best_overall_s"],
            linewidth=2.2,
            color=color,
            label=strat,
        )
    ax.axvline(
        int(best_1["pit_lap_1"]),
        color="#2a9d8f",
        linestyle="--",
        linewidth=1.5,
        label=f"Best 1-stop: lap {int(best_1['pit_lap_1'])}",
    )
    ax.axvline(
        nor_actual["pit_laps"][0],
        color="#ff7f0e",
        linestyle=":",
        linewidth=1.8,
        label=f"NOR actual ({nor_actual['strategy']}): lap {nor_actual['pit_laps'][0]}",
    )
    ax.set_title("1-Stop Pit Window\n(Δ vs. Best Overall)", fontsize=11, fontweight="bold")
    ax.set_xlabel("Pit lap", fontsize=10)
    ax.set_ylabel("Predicted time penalty vs. best (s)", fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(fontsize=8.2, frameon=True, facecolor="white", edgecolor="#dddddd")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel 2: Best 2-stop sequence heatmap (typically HARD-MEDIUM-HARD)
    def _plot_heatmap(ax_hm, strat_name: str, title: str, marker: tuple[int, int], marker_label: str, marker_color: str) -> None:
        sub = grid.loc[(grid["n_stops"] == 2) & (grid["strategy"] == strat_name)].copy()
        piv = sub.pivot(index="pit_lap_1", columns="pit_lap_2", values="delta_vs_best_overall_s")
        arr = np.ma.masked_invalid(piv.to_numpy(dtype=float))
        vmin = float(np.nanmin(piv.to_numpy(dtype=float)))
        vmax = float(min(np.nanpercentile(piv.to_numpy(dtype=float), 95), vmin + 12.0))
        im = ax_hm.imshow(
            arr,
            origin="lower",
            aspect="auto",
            extent=[
                float(piv.columns.min()) - 0.5,
                float(piv.columns.max()) + 0.5,
                float(piv.index.min()) - 0.5,
                float(piv.index.max()) + 0.5,
            ],
            cmap="viridis_r",
            vmin=vmin,
            vmax=vmax,
        )
        ax_hm.scatter(
            [marker[1]],
            [marker[0]],
            s=90,
            color=marker_color,
            edgecolors="white",
            linewidths=1.5,
            zorder=5,
            label=marker_label,
        )
        ax_hm.set_title(title, fontsize=11, fontweight="bold")
        ax_hm.set_xlabel("Pit lap 2", fontsize=10)
        ax_hm.set_ylabel("Pit lap 1", fontsize=10)
        ax_hm.legend(fontsize=8.2, loc="lower right", frameon=True, facecolor="white")
        cbar = fig.colorbar(im, ax=ax_hm, fraction=0.046, pad=0.04)
        cbar.set_label("Δ vs. best overall (s)", fontsize=8.5)

    _plot_heatmap(
        axes[1],
        str(best_2["strategy"]),
        f"Best 2-Stop: {best_2['strategy']}",
        (int(best_2["pit_lap_1"]), int(best_2["pit_lap_2"])),
        f"Optimal ({int(best_2['pit_lap_1'])}, {int(best_2['pit_lap_2'])})",
        "#e63946",
    )
    _plot_heatmap(
        axes[2],
        ver_actual["strategy"],
        f"VER Sequence: {ver_actual['strategy']}",
        (ver_actual["pit_laps"][0], ver_actual["pit_laps"][1]),
        f"VER actual ({ver_actual['pit_laps'][0]}, {ver_actual['pit_laps'][1]})",
        "#1e90ff",
    )

    fig.suptitle(
        f"2025 Hungarian GP — Pit-Window Optimization (Empirical Pit Loss = {pit_loss_s:.3f} s)",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def make_comparison_plot(comp_df: pd.DataFrame, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9.8, 4.7), dpi=160)
    fig.patch.set_facecolor("white")

    plot_df = comp_df.copy()
    labels = [
        f"{row['label']}\n({row['strategy']}, {'lap' if int(row['n_stops']) == 1 else 'laps'} {row['pit_laps']})"
        for _, row in plot_df.iterrows()
    ]
    deltas = plot_df["delta_vs_best_field_mean_s"].to_numpy(dtype=float)
    colors = ["#2a9d8f", "#457b9d", "#1e90ff", "#ff7f0e"][: len(plot_df)]

    y_pos = np.arange(len(plot_df))
    bars = ax.barh(y_pos, deltas, color=colors, height=0.56, edgecolor="#222222", linewidth=0.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9.5)
    ax.invert_yaxis()

    pad = max(0.3, float(np.max(deltas)) * 0.14)
    ax.set_xlim(0, max(1.0, float(np.max(deltas)) + pad))
    for bar, val in zip(bars, deltas):
        ax.text(
            val + 0.08,
            bar.get_y() + bar.get_height() / 2.0,
            f"+{val:.2f} s" if val > 0.005 else "0.00 s (Best)",
            va="center",
            fontsize=9.2,
            fontweight="bold",
        )

    ax.set_title(
        "2025 Hungarian GP — Optimal Strategies vs. Actual VER & NOR Plans\n"
        "(Evaluated on identical field-mean pace and 20.936 s median pit loss)",
        fontsize=11,
        fontweight="bold",
        pad=10,
    )
    ax.set_xlabel("Predicted race-time penalty vs. best strategy (s)", fontsize=10)
    ax.grid(True, axis="x", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def run_optimization(input_csv: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_csv(input_csv)
    clean_df = raw_df.loc[raw_df["keep_for_model"] == True].copy()  # noqa: E712
    race_laps = int(raw_df["lap_number"].max())

    pit_rows = raw_df.loc[raw_df["is_pit_in_lap"] == True]  # noqa: E712
    median_pit_loss_s = float(pit_rows["empirical_pit_loss_s"].median())

    model = fit_degradation_ols(clean_df)
    model["params_df"].to_csv(output_dir / "hungary_2025_degradation_params.csv", index=False)

    grid = search_strategies(
        model=model,
        race_laps=race_laps,
        pit_loss_s=median_pit_loss_s,
        compounds=PRIMARY_COMPOUNDS,
        min_stint_laps=MIN_STINT_LAPS,
    )
    grid.to_csv(output_dir / "hungary_2025_strategy_grid.csv", index=False)

    best_1 = grid.loc[grid["n_stops"] == 1].iloc[0]
    best_2 = grid.loc[grid["n_stops"] == 2].iloc[0]
    best_overall = grid.iloc[0]

    # Near-optimal windows (within 0.5 s of each optimum)
    win_1 = grid.loc[
        (grid["n_stops"] == 1)
        & (grid["strategy"] == best_1["strategy"])
        & (grid["predicted_race_time_s"] <= best_1["predicted_race_time_s"] + 0.5)
    ]
    win_2 = grid.loc[
        (grid["n_stops"] == 2)
        & (grid["strategy"] == best_2["strategy"])
        & (grid["predicted_race_time_s"] <= best_2["predicted_race_time_s"] + 0.5)
    ]

    ver_actual = extract_actual_strategy(raw_df, "VER")
    nor_actual = extract_actual_strategy(raw_df, "NOR")

    best_1_seq = (str(best_1["stint_1"]), str(best_1["stint_2"]))
    best_1_pits = (int(best_1["pit_lap_1"]),)
    best_2_seq = (str(best_2["stint_1"]), str(best_2["stint_2"]), str(best_2["stint_3"]))
    best_2_pits = (int(best_2["pit_lap_1"]), int(best_2["pit_lap_2"]))

    comp_rows = [
        {
            "label": "Optimal 1-Stop",
            "strategy": str(best_1["strategy"]),
            "n_stops": 1,
            "pit_laps": str(best_1_pits[0]),
            "field_mean_time_s": float(best_1["predicted_race_time_s"]),
            "actual_driver_pace_time_s": np.nan,
            "actual_lap_sum_s": np.nan,
            "empirical_pit_losses_s": f"{median_pit_loss_s:.3f}",
        },
        {
            "label": "Optimal 2-Stop",
            "strategy": str(best_2["strategy"]),
            "n_stops": 2,
            "pit_laps": f"{best_2_pits[0]}/{best_2_pits[1]}",
            "field_mean_time_s": float(best_2["predicted_race_time_s"]),
            "actual_driver_pace_time_s": np.nan,
            "actual_lap_sum_s": np.nan,
            "empirical_pit_losses_s": f"{median_pit_loss_s:.3f}/{median_pit_loss_s:.3f}",
        },
        {
            "label": "VER Actual",
            "strategy": ver_actual["strategy"],
            "n_stops": ver_actual["n_stops"],
            "pit_laps": "/".join(str(x) for x in ver_actual["pit_laps"]),
            "field_mean_time_s": predict_strategy_time(
                model, ver_actual["stint_compounds"], ver_actual["pit_laps"], race_laps, median_pit_loss_s
            ),
            "actual_driver_pace_time_s": predict_strategy_time(
                model,
                ver_actual["stint_compounds"],
                ver_actual["pit_laps"],
                race_laps,
                ver_actual["pit_losses_s"],
                driver="VER",
            ),
            "actual_lap_sum_s": ver_actual["actual_lap_sum_s"],
            "empirical_pit_losses_s": "/".join(f"{x:.3f}" for x in ver_actual["pit_losses_s"]),
        },
        {
            "label": "NOR Actual",
            "strategy": nor_actual["strategy"],
            "n_stops": nor_actual["n_stops"],
            "pit_laps": "/".join(str(x) for x in nor_actual["pit_laps"]),
            "field_mean_time_s": predict_strategy_time(
                model, nor_actual["stint_compounds"], nor_actual["pit_laps"], race_laps, median_pit_loss_s
            ),
            "actual_driver_pace_time_s": predict_strategy_time(
                model,
                nor_actual["stint_compounds"],
                nor_actual["pit_laps"],
                race_laps,
                nor_actual["pit_losses_s"],
                driver="NOR",
            ),
            "actual_lap_sum_s": nor_actual["actual_lap_sum_s"],
            "empirical_pit_losses_s": "/".join(f"{x:.3f}" for x in nor_actual["pit_losses_s"]),
        },
    ]

    comp_df = pd.DataFrame(comp_rows)
    best_time = float(best_overall["predicted_race_time_s"])
    comp_df["delta_vs_best_field_mean_s"] = comp_df["field_mean_time_s"] - best_time
    comp_df.to_csv(output_dir / "hungary_2025_comparison.csv", index=False)

    # Plots
    make_degradation_plot(model, output_dir / "01_degradation_curves.png")
    make_pit_window_plot(
        grid=grid,
        best_1=best_1,
        best_2=best_2,
        ver_actual=ver_actual,
        nor_actual=nor_actual,
        pit_loss_s=median_pit_loss_s,
        out_path=output_dir / "02_pit_window_optimization.png",
    )
    make_comparison_plot(comp_df, output_dir / "03_strategy_comparison.png")

    # Console summary
    print("=== 2025 Hungarian GP — Fuel-Corrected Tyre Degradation (OLS, Driver FE) ===")
    print(
        f"Clean laps: {model['n']} | Race laps: {race_laps} | "
        f"R² = {model['r2']:.3f} (Adj. R² = {model['adj_r2']:.3f}) | "
        f"RMSE = {model['rmse']:.3f} s"
    )
    print(
        f"Fuel-burn gain: {model['fuel_gain_per_lap_s']:.4f} s/lap "
        f"(gamma = {model['gamma']:.4f} s/lap)"
    )
    print(f"Median empirical pit loss: {median_pit_loss_s:.3f} s (n = {len(pit_rows)} stops)")
    print()
    for _, row in model["params_df"].iterrows():
        if row["compound"] == "ALL":
            continue
        print(
            f"  {row['compound']:<6} | n={int(row['n_clean_laps']):>3} | "
            f"deg = {row['estimate']:.4f} ± {row['std_error']:.4f} s/lap "
            f"(95% CI {row['ci_low_95']:.4f} to {row['ci_high_95']:.4f}, p={row['p_value']:.2e})"
        )

    print("\n=== Optimal Pit Windows (MEDIUM/HARD, min stint = 8 laps) ===")
    print(
        f"  Best 1-stop: {best_1['strategy']} | pit lap {int(best_1['pit_lap_1'])} | "
        f"time = {best_1['predicted_race_time_s']:.2f} s | "
        f"window (≤+0.5 s): laps {int(win_1['pit_lap_1'].min())}–{int(win_1['pit_lap_1'].max())}"
    )
    print(
        f"  Best 2-stop: {best_2['strategy']} | pit laps {int(best_2['pit_lap_1'])}/{int(best_2['pit_lap_2'])} | "
        f"time = {best_2['predicted_race_time_s']:.2f} s | "
        f"window (≤+0.5 s): p1={int(win_2['pit_lap_1'].min())}–{int(win_2['pit_lap_1'].max())}, "
        f"p2={int(win_2['pit_lap_2'].min())}–{int(win_2['pit_lap_2'].max())}"
    )
    gap_2_minus_1 = float(best_2["predicted_race_time_s"] - best_1["predicted_race_time_s"])
    winner = "2-stop" if gap_2_minus_1 < 0 else "1-stop"
    print(f"  Deterministic winner: {winner} (2-stop minus 1-stop = {gap_2_minus_1:+.3f} s)")

    print("\n=== Optimal vs. Actual VER & NOR (field-mean pace, 20.936 s pit loss) ===")
    cols_show = [
        "label",
        "strategy",
        "pit_laps",
        "field_mean_time_s",
        "delta_vs_best_field_mean_s",
        "empirical_pit_losses_s",
        "actual_lap_sum_s",
    ]
    print(comp_df[cols_show].to_string(index=False))

    # Also evaluate optimal strategies on each driver's own pace for direct reference
    for drv, actual in [("VER", ver_actual), ("NOR", nor_actual)]:
        opt_1_t = predict_strategy_time(model, best_1_seq, best_1_pits, race_laps, median_pit_loss_s, driver=drv)
        opt_2_t = predict_strategy_time(model, best_2_seq, best_2_pits, race_laps, median_pit_loss_s, driver=drv)
        act_t_med = predict_strategy_time(model, actual["stint_compounds"], actual["pit_laps"], race_laps, median_pit_loss_s, driver=drv)
        print(
            f"  {drv} pace check (median pit loss): actual {actual['strategy']} "
            f"({actual['pit_laps']}) = {act_t_med:.2f} s | best 1-stop = {opt_1_t:.2f} s | "
            f"best 2-stop = {opt_2_t:.2f} s"
        )

    print(f"\nSaved outputs to {output_dir}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Estimate 2025 Hungary tyre degradation and optimal pit windows."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_optimization(args.input, args.output_dir)
