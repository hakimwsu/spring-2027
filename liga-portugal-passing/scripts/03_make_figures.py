"""Create Liga Portugal passing figures. Authored by Grok Bot."""

from __future__ import annotations


import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


import matplotlib.pyplot as plt
import pandas as pd

from paths import FIGURES, OUTPUTS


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
        }
    )


def fig_top_passers() -> None:
    top = pd.read_csv(OUTPUTS / "top_passes_attempted.csv").head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 6.5))
    ax.barh(top["player_name"] + " (" + top["teams"] + ")", top["passes_attempted"], color="#006600")
    ax.set_xlabel("Passes attempted")
    ax.set_title("Top 15 Liga Portugal passers by volume, 2025-26")
    fig.tight_layout()
    fig.savefig(FIGURES / "01_top_passers_volume.png", dpi=140)
    plt.close(fig)


def fig_accuracy() -> None:
    top = pd.read_csv(OUTPUTS / "top_pass_accuracy_min900.csv").head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 6.5))
    ax.barh(top["player_name"] + " (" + top["teams"] + ")", 100 * top["pass_accuracy"], color="#1f4e79")
    ax.set_xlabel("Pass accuracy (%)")
    ax.set_title("Highest pass accuracy, minimum 900 minutes, 2025-26")
    fig.tight_layout()
    fig.savefig(FIGURES / "02_top_pass_accuracy.png", dpi=140)
    plt.close(fig)


def fig_team_volume_points() -> None:
    team = pd.read_csv(OUTPUTS / "team_passing_concentration.csv")
    fig, ax = plt.subplots(figsize=(8.5, 6))
    ax.scatter(team["team_passes_attempted"], team["points"], s=60, color="#006600")
    for _, row in team.iterrows():
        ax.annotate(row["team_name"], (row["team_passes_attempted"], row["points"]), fontsize=8, xytext=(4, 3), textcoords="offset points")
    ax.set_xlabel("Team passes attempted")
    ax.set_ylabel("League points")
    ax.set_title("Team passing volume versus points, 2025-26")
    fig.tight_layout()
    fig.savefig(FIGURES / "03_team_passes_vs_points.png", dpi=140)
    plt.close(fig)


def fig_concentration() -> None:
    team = pd.read_csv(OUTPUTS / "team_passing_concentration.csv").sort_values("top1_share")
    fig, ax = plt.subplots(figsize=(9, 6.5))
    ax.barh(team["team_name"], 100 * team["top1_share"], color="#c0392b", label="Top-1 share")
    ax.barh(team["team_name"], 100 * (team["top3_share"] - team["top1_share"]), left=100 * team["top1_share"], color="#f5d76e", label="Next two combined")
    ax.set_xlabel("Share of team passes attempted (%)")
    ax.set_title("Passing concentration: top-1 and top-3 shares")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "04_passing_concentration.png", dpi=140)
    plt.close(fig)


def fig_accuracy_points() -> None:
    team = pd.read_csv(OUTPUTS / "team_passing_concentration.csv")
    fig, ax = plt.subplots(figsize=(8.5, 6))
    ax.scatter(100 * team["team_pass_accuracy"], team["points"], s=60, color="#1f4e79")
    for _, row in team.iterrows():
        ax.annotate(row["team_name"], (100 * row["team_pass_accuracy"], row["points"]), fontsize=8, xytext=(4, 3), textcoords="offset points")
    ax.set_xlabel("Team pass accuracy (%)")
    ax.set_ylabel("League points")
    ax.set_title("Team pass accuracy versus points, 2025-26")
    fig.tight_layout()
    fig.savefig(FIGURES / "05_accuracy_vs_points.png", dpi=140)
    plt.close(fig)


def fig_correlation_bars() -> None:
    corr = pd.read_csv(OUTPUTS / "correlations.csv")
    points = corr[corr["outcome"] == "points"].sort_values("pearson_r")
    fig, ax = plt.subplots(figsize=(9, 5.5))
    colors = ["#c0392b" if v < 0 else "#006600" for v in points["pearson_r"]]
    ax.barh(points["metric"], points["pearson_r"], color=colors)
    ax.axvline(0, color="black", linewidth=1)
    ax.set_xlabel("Pearson correlation with league points")
    ax.set_title("Passing metrics versus final points")
    fig.tight_layout()
    fig.savefig(FIGURES / "06_points_correlations.png", dpi=140)
    plt.close(fig)


def main() -> None:
    style()
    fig_top_passers()
    fig_accuracy()
    fig_team_volume_points()
    fig_concentration()
    fig_accuracy_points()
    fig_correlation_bars()
    print("Wrote figures to", FIGURES)


if __name__ == "__main__":
    main()
