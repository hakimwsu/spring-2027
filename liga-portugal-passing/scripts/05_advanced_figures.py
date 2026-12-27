"""Publication-grade Liga Portugal figures for both seasons.

Authored by Grok Bot.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib.pyplot as plt
import pandas as pd

from paths import FIGURES, OUTPUTS_ADV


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


def fig_gini_hhi(prefix: str, title: str, outfile: str) -> None:
    team = pd.read_csv(OUTPUTS_ADV / f"{prefix}_team_concentration.csv").sort_values("pass_gini")
    fig, axes = plt.subplots(1, 2, figsize=(11, 6))
    axes[0].barh(team["team_name"], team["pass_gini"], color="#1f4e79")
    axes[0].set_xlabel("Gini coefficient of attempted passes")
    axes[0].set_title(f"Pass-distribution Gini, {title}")
    axes[1].barh(team["team_name"], team["pass_hhi"], color="#006600")
    axes[1].set_xlabel("Herfindahl-Hirschman index")
    axes[1].set_title(f"Pass-distribution HHI, {title}")
    fig.tight_layout()
    fig.savefig(FIGURES / outfile, dpi=160)
    plt.close(fig)


def fig_zscores(prefix: str, title: str, outfile: str) -> None:
    z = pd.read_csv(OUTPUTS_ADV / f"{prefix}_position_zscores.csv")
    fig, ax = plt.subplots(figsize=(8.8, 5.6))
    colors = {"Defender": "#1f4e79", "Midfielder": "#006600", "Forward": "#c0392b"}
    for role, group in z.groupby("role"):
        ax.scatter(group["passes_attempted_p90"], group["pass_accuracy"], s=28, alpha=0.7, c=colors.get(role, "gray"), label=role)
    ax.set_xlabel("Passes attempted per 90")
    ax.set_ylabel("Pass accuracy")
    ax.set_title(f"Per-90 volume versus accuracy by role, {title}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / outfile, dpi=160)
    plt.close(fig)


def fig_impact(prefix: str, title: str, outfile: str) -> None:
    impact = pd.read_csv(OUTPUTS_ADV / f"{prefix}_top_passer_impact.csv")
    fig, ax = plt.subplots(figsize=(8.5, 5.4))
    ax.scatter(impact["points_below_median"], impact["points_above_median"], s=50, color="#1f4e79")
    lims = [0, 3]
    ax.plot(lims, lims, color="black", linewidth=1, linestyle="--")
    for _, row in impact.iterrows():
        ax.annotate(row["team_name"], (row["points_below_median"], row["points_above_median"]), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.set_xlabel("Mean points when #1 passer is below median volume")
    ax.set_ylabel("Mean points when #1 passer is at/above median volume")
    ax.set_title(f"Match points and the leading passer, {title}")
    fig.tight_layout()
    fig.savefig(FIGURES / outfile, dpi=160)
    plt.close(fig)


def fig_loo(prefix: str, title: str, outfile: str) -> None:
    team = pd.read_csv(OUTPUTS_ADV / f"{prefix}_team_concentration.csv")
    fig, ax = plt.subplots(figsize=(8.2, 5.4))
    ax.scatter(team["prior_points"] if "prior_points" in team.columns else team["team_passes_attempted"], team["points"], s=50, color="#006600")
    ax.set_xlabel("Prior-season points" if "prior_points" in team.columns else "Team passes attempted")
    ax.set_ylabel("Points")
    ax.set_title(f"Squad-strength control versus points, {title}")
    fig.tight_layout()
    fig.savefig(FIGURES / outfile, dpi=160)
    plt.close(fig)


def main() -> None:
    style()
    fig_gini_hhi("2025_26", "2025-26", "07_gini_hhi_2025_26.png")
    fig_zscores("2025_26", "2025-26", "08_position_volume_accuracy_2025_26.png")
    fig_impact("2025_26", "2025-26", "09_top_passer_match_points_2025_26.png")
    fig_gini_hhi("2026_27", "2026-27 to date", "10_gini_hhi_2026_27.png")
    fig_zscores("2026_27", "2026-27 to date", "11_position_volume_accuracy_2026_27.png")
    fig_impact("2026_27", "2026-27 to date", "12_top_passer_match_points_2026_27.png")
    print("Wrote advanced figures to", FIGURES)


if __name__ == "__main__":
    main()
