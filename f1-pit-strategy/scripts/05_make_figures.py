"""Create F1 pit-strategy figures. Authored by Grok Bot."""

from __future__ import annotations


import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


import json

import matplotlib.pyplot as plt
import pandas as pd

from paths import DATA, FIGURES, OUTPUTS

COMPOUND_COLORS = {"SOFT": "#e10600", "MEDIUM": "#f5d76e", "HARD": "#d0d0d0"}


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


def fig_clean_pace() -> None:
    clean = pd.read_csv(DATA / "laps_clean.csv")
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for compound, group in clean.groupby("compound"):
        ax.scatter(
            group["lap_number"],
            group["lap_duration"],
            s=10,
            alpha=0.35,
            c=COMPOUND_COLORS.get(compound, "gray"),
            label=compound,
            edgecolors="none",
        )
    ax.set_xlabel("Race lap")
    ax.set_ylabel("Lap time (s)")
    ax.set_title("2025 Hungarian GP clean-air racing laps by compound")
    ax.legend(title="Compound")
    fig.tight_layout()
    fig.savefig(FIGURES / "01_clean_lap_times.png", dpi=140)
    plt.close(fig)


def fig_degradation() -> None:
    fit = pd.read_csv(OUTPUTS / "laps_with_fit.csv")
    fig, ax = plt.subplots(figsize=(9, 5.5))
    for compound, group in fit.groupby("compound"):
        grouped = group.groupby("tyre_age")["lap_duration"].median()
        ax.plot(grouped.index, grouped.values, marker="o", label=compound, color=COMPOUND_COLORS.get(compound, "gray"))
    ax.set_xlabel("Tyre age (laps already completed)")
    ax.set_ylabel("Median lap time (s)")
    ax.set_title("Observed tyre-age pace by compound")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "02_tyre_degradation.png", dpi=140)
    plt.close(fig)


def fig_strategy_windows() -> None:
    one = pd.read_csv(OUTPUTS / "strategy_1stop.csv")
    two = pd.read_csv(OUTPUTS / "strategy_2stop.csv")
    best1 = one.groupby("pit_laps")["predicted_race_time_s"].min()
    best1.index = best1.index.astype(int)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.plot(best1.index, best1.values, color="#1f4e79", label="Best 1-stop at each pit lap")
    ax.axhline(two["predicted_race_time_s"].min(), color="#c0392b", linestyle="--", label="Best 2-stop overall")
    ax.set_xlabel("1-stop pit lap")
    ax.set_ylabel("Predicted race time (s)")
    ax.set_title("Optimal 1-stop pit window versus best 2-stop")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "03_pit_window_1stop.png", dpi=140)
    plt.close(fig)

    two = two.copy()
    two[["p1", "p2"]] = two["pit_laps"].str.split(",", expand=True).astype(int)
    # Best time for each (p1, p2) pair.
    heat = two.groupby(["p1", "p2"])["predicted_race_time_s"].min().reset_index()
    pivot = heat.pivot(index="p1", columns="p2", values="predicted_race_time_s")
    fig, ax = plt.subplots(figsize=(8.5, 6.5))
    image = ax.imshow(pivot.values, origin="lower", aspect="auto", cmap="viridis_r")
    ax.set_xticks(range(0, len(pivot.columns), 4))
    ax.set_xticklabels(pivot.columns[::4])
    ax.set_yticks(range(0, len(pivot.index), 4))
    ax.set_yticklabels(pivot.index[::4])
    ax.set_xlabel("Second pit lap")
    ax.set_ylabel("First pit lap")
    ax.set_title("Best 2-stop predicted time by pit-lap pair")
    fig.colorbar(image, ax=ax, label="Predicted race time (s)")
    fig.tight_layout()
    fig.savefig(FIGURES / "04_pit_window_2stop.png", dpi=140)
    plt.close(fig)


def fig_undercut() -> None:
    under = pd.read_csv(OUTPUTS / "undercut_windows.csv")
    mh = under[(under["start_compound"] == "MEDIUM") & (under["next_compound"] == "HARD")]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    for gap, group in mh.groupby("response_gap_laps"):
        ax.plot(group["attacker_pit_lap"], group["net_undercut_gain_s"], label=f"{gap}-lap response")
    ax.axhline(0, color="black", linewidth=1)
    ax.set_xlabel("Attacker pit lap")
    ax.set_ylabel("Undercut gain after both cars stop (s)")
    ax.set_title("Medium-to-Hard undercut window")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "05_undercut_window.png", dpi=140)
    plt.close(fig)


def fig_observed() -> None:
    obs = pd.read_csv(OUTPUTS / "observed_strategies.csv")
    fig, ax = plt.subplots(figsize=(8, 5))
    counts = obs["stops"].value_counts().sort_index()
    ax.bar(counts.index.astype(str), counts.values, color="#1f4e79")
    ax.set_xlabel("Observed pit stops")
    ax.set_ylabel("Drivers")
    ax.set_title("Observed stop counts, 2025 Hungarian GP")
    fig.tight_layout()
    fig.savefig(FIGURES / "06_observed_stop_counts.png", dpi=140)
    plt.close(fig)


def main() -> None:
    style()
    fig_clean_pace()
    fig_degradation()
    fig_strategy_windows()
    fig_undercut()
    fig_observed()
    summary = json.loads((OUTPUTS / "strategy_summary.json").read_text())
    print("Wrote figures to", FIGURES)
    print("Preferred stops:", summary["preferred_stops"])


if __name__ == "__main__":
    main()
