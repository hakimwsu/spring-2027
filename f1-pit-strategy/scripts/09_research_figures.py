"""Publication-grade figures for the multi-race F1 research report.

Authored by Grok Bot.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from f1_lib import BENCHMARK_RACES
from paths import BENCHMARK, FIGURES, RESEARCH

COMPOUND_COLORS = {"SOFT": "#c0392b", "MEDIUM": "#d4a017", "HARD": "#4d4d4d"}


def style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.grid": True,
            "grid.alpha": 0.25,
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )


def fig_deg_ranking() -> None:
    diag = json.loads((RESEARCH / "model_diagnostics.json").read_text())
    rank = pd.DataFrame(diag["degradation_ranking"]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    colors = ["#c0392b" if c == "high" else "#1f4e79" for c in rank["empirical_deg_class"]]
    ax.barh(rank["slug"], rank["mean_medium_hard_deg"], color=colors)
    ax.set_xlabel("Mean Medium/Hard linear degradation (s/lap)")
    ax.set_title("Empirical tyre degradation across the dry-race benchmark")
    fig.tight_layout()
    fig.savefig(FIGURES / "07_benchmark_degradation.png", dpi=160)
    plt.close(fig)


def fig_model_comparison() -> None:
    comp = pd.read_csv(RESEARCH / "model_comparison.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for model, group in comp.groupby("model"):
        axes[0].plot(group["race"], group["aic"], marker="o", label=model)
        axes[1].plot(group["race"], group["cv_rmse"], marker="o", label=model)
    axes[0].set_title("AIC by degradation model")
    axes[1].set_title("5-fold CV RMSE by degradation model")
    for ax in axes:
        ax.tick_params(axis="x", rotation=30)
        ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "08_model_comparison.png", dpi=160)
    plt.close(fig)


def fig_residuals() -> None:
    fit = pd.read_csv(RESEARCH / "2025_hungary_laps_with_fit.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6))
    axes[0].scatter(fit["fitted_linear"], fit["resid_linear"], s=10, alpha=0.35, color="#1f4e79")
    axes[0].axhline(0, color="black", linewidth=1)
    axes[0].set_xlabel("Fitted lap time (s)")
    axes[0].set_ylabel("Residual (s)")
    axes[0].set_title("2025 Hungary linear-model residuals")
    axes[1].hist(fit["resid_linear"], bins=30, color="#1f4e79", alpha=0.85)
    axes[1].set_xlabel("Residual (s)")
    axes[1].set_title("Residual distribution")
    fig.tight_layout()
    fig.savefig(FIGURES / "09_hungary_residuals.png", dpi=160)
    plt.close(fig)


def fig_stint_curves() -> None:
    fig, ax = plt.subplots(figsize=(8.8, 5.2))
    for spec in BENCHMARK_RACES:
        clean = pd.read_csv(BENCHMARK / spec["slug"] / "laps_clean.csv")
        med = clean[clean["compound"].isin(["MEDIUM", "HARD"])].groupby("tyre_age")["lap_duration"].median()
        # Demean by race so circuits with different lap lengths can share an axis.
        ax.plot(med.index, med.values - med.iloc[0], marker="o", markersize=3, label=spec["slug"])
    ax.set_xlabel("Tyre age (laps)")
    ax.set_ylabel("Median lap time minus age-0 median (s)")
    ax.set_title("Fuel-uncorrected stint curves, Medium and Hard laps")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "10_stint_curves.png", dpi=160)
    plt.close(fig)


def fig_monte_carlo() -> None:
    mc = json.loads((RESEARCH / "monte_carlo_summary.json").read_text())
    n = len(BENCHMARK_RACES)
    ncols = 3
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(12, 3.4 * nrows), sharey=False)
    axes_flat = np.atleast_1d(axes).ravel()
    for ax, spec in zip(axes_flat, BENCHMARK_RACES):
        draws = pd.read_csv(RESEARCH / f"{spec['slug']}_monte_carlo_draws.csv")
        data = [
            draws.loc[draws["strategy"] == "one_stop", "race_time_s"],
            draws.loc[draws["strategy"] == "two_stop", "race_time_s"],
        ]
        ax.boxplot(data, tick_labels=["1-stop", "2-stop"], showfliers=False)
        p = mc["races"][spec["slug"]]["comparisons"]["p_2stop_beats_1stop"]
        ax.set_title(f"{spec['slug']}\nP(2-stop faster)={p:.2f}")
        ax.set_ylabel("Simulated race time (s)")
    for ax in axes_flat[n:]:
        ax.axis("off")
    fig.suptitle("Monte Carlo race-time distributions, 2,000 draws per strategy", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES / "11_monte_carlo_strategy.png", dpi=160)
    plt.close(fig)


def fig_undercut_overcut() -> None:
    mc = json.loads((RESEARCH / "monte_carlo_summary.json").read_text())
    rows = []
    for slug, rec in mc["races"].items():
        rows.append(
            {
                "race": slug,
                "undercut": rec["comparisons"]["p_undercut_beats_baseline"],
                "overcut": rec["comparisons"]["p_overcut_beats_baseline"],
            }
        )
    frame = pd.DataFrame(rows)
    x = np.arange(len(frame))
    fig, ax = plt.subplots(figsize=(9.2, 5.0))
    ax.bar(x - 0.18, frame["undercut"], width=0.36, label="Undercut beats baseline", color="#1f4e79")
    ax.bar(x + 0.18, frame["overcut"], width=0.36, label="Overcut beats baseline", color="#c0392b")
    ax.axhline(0.5, color="black", linewidth=1, linestyle="--")
    ax.set_xticks(x)
    ax.set_xticklabels(frame["race"], rotation=25, ha="right")
    ax.set_ylabel("Win probability")
    ax.set_ylim(0, 1)
    ax.set_title("Undercut and overcut win probabilities versus the modal 1-stop")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "12_undercut_overcut.png", dpi=160)
    plt.close(fig)


def main() -> None:
    style()
    fig_deg_ranking()
    fig_model_comparison()
    fig_residuals()
    fig_stint_curves()
    fig_monte_carlo()
    fig_undercut_overcut()
    print("Wrote research figures to", FIGURES)


if __name__ == "__main__":
    main()
