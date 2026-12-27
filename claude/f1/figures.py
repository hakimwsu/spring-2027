"""Draw the F1 charts from results/. Written by Claude."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from style import BLUE, GRAY, INK, ORANGE, RED, SOFT, chart, dots, finish

R, F = HERE / "results", HERE / "figures"


def read(name):
    return pd.read_csv(R / f"{name}.csv")


def wear():
    t = read("hungary_2025_wear_points").query("laps >= 10")
    rate = json.loads((R / "summary.json").read_text())["hungary"][2]["wear_s_per_lap"]
    fig, ax = chart("Raw lap times hide tire wear", "Hungary 2025: average lap time by tire age, compared with a new tire")
    ax.plot(t.age, t.fitted, color=BLUE, lw=2)
    dots(ax, t.age, t.adjusted, BLUE, label="Fuel, traffic and driver removed")
    dots(ax, t.age, t.raw - t.raw.iloc[0], GRAY, label="Raw average")
    ax.annotate(f"+{rate:.3f} s for every lap on the tire", (28, rate * 28), (19.5, 0.5), color=INK,
                arrowprops={"arrowstyle": "-", "color": SOFT})
    ax.set(xlabel="Laps already done on this set of tires", ylabel="Seconds slower than a new tire")
    ax.legend(loc="upper left")
    finish(fig, F / "1_tire_wear.png")


def pit_lap():
    t = read("hungary_2025_pit_lap_curve")
    near = t[t.seconds_off_best <= 1].pit_lap
    fig, ax = chart("The exact pit lap barely matters near the middle", "Hungary 2025, one stop, Medium then Hard: race time lost against the best pit lap")
    ax.axvspan(near.min(), near.max(), color=BLUE, alpha=0.10, lw=0)
    ax.plot(t.pit_lap, t.seconds_off_best, color=BLUE, lw=2)
    at = t.set_index("pit_lap").seconds_off_best
    dots(ax, [31], [at[31]], ORANGE, 90)
    ax.annotate(f"Norris stopped on lap 31\n({at[31]:.1f} s off the best lap)", (31, at[31]), (8.6, 1.6),
                arrowprops={"arrowstyle": "-", "color": SOFT})
    ax.text((near.min() + near.max()) / 2, 14.2, f"Within 1 s of the best:\nlaps {near.min()} to {near.max()}", ha="center", color=INK)
    ax.set(xlabel="Lap of the pit stop", ylabel="Seconds lost", ylim=(-0.6, 25))
    finish(fig, F / "2_pit_lap.png")


def hungary():
    t = read("hungary").iloc[::-1].reset_index(drop=True)
    fig, ax = chart("Only 2025 was a coin flip", "Hungarian Grand Prix: best two-stop race minus best one-stop race, with 95% ranges", (8.4, 4.4), "x")
    ax.axvline(0, color=SOFT, lw=1.5, ls=(0, (6, 4)))
    color = [ORANGE if y == 2025 else BLUE for y in t.year]
    ax.hlines(t.index, t.low, t.high, color=color, lw=2)
    dots(ax, t.two_minus_one_s, t.index, color, 95)
    ax.set_yticks(t.index, [str(y) for y in t.year], color=INK, fontsize=12)
    for i, r in t.iterrows():
        ax.text(5.2, i, f"{r.two_or_more} of {r.finishers} finishers\nstopped at least twice", va="center", fontsize=10, color=INK)
    ax.set(xlabel="Seconds (left of zero: two stops faster)", xlim=(-17, 12), ylim=(-0.6, 3.6))
    ax.set_xticks([-15, -10, -5, 0, 5])
    finish(fig, F / "3_hungary_by_year.png")


def stop_index():
    t = read("all_races").query("safety_car_share < 0.05")
    fig, ax = chart("One number from the tire model tracks how often teams stop",
                    f"{len(t)} dry races with little safety-car time, 2022 to 2026. Line: the best number of stops in theory", (8.4, 5.4))
    ax.plot([0, 6, 6, 12, 12, 13.2], [1, 1, 2, 2, 3, 3], color=SOFT, lw=1.5, ls=(0, (6, 4)))
    main = (t.year == 2025) & (t.race == "Hungarian")
    dots(ax, t.stop_index[~main], t.mean_stops[~main], BLUE)
    dots(ax, t.stop_index[main], t.mean_stops[main], ORANGE, 95)
    names = {(2025, "Hungarian"): ("Hungary 2025", (8, -14)), (2022, "Spanish"): ("Spain 2022", (-72, 5)),
             (2023, "Bahrain"): ("Bahrain 2023", (9, 3)), (2024, "Las Vegas"): ("Las Vegas 2024", (-46, 11)),
             (2026, "Hungarian"): ("Hungary 2026", (9, 6)), (2023, "Belgian"): ("Belgium 2023", (-4, 10))}
    for r in t.itertuples():
        if (r.year, r.race) in names:
            text, shift = names[(r.year, r.race)]
            ax.annotate(text, (r.stop_index, r.mean_stops), shift, textcoords="offset points", fontsize=10)
    ax.set(xlabel="Stop index S = wear × laps² ÷ (2 × pit loss)", ylabel="Average stops per finisher", xlim=(0, 13.2), ylim=(0.85, 3.2))
    ax.set_yticks([1, 2, 3])
    ax.set_xticks([0, 2, 4, 6, 8, 10, 12])
    finish(fig, F / "4_stop_index.png")


def norris_piastri():
    t = read("norris_vs_piastri").set_index("part").difference
    parts = t.drop(["Total", "Unexplained", "Letting cars past"]).sort_values()
    fig, ax = chart("Piastri's extra stop paid off, until traffic took it back", "Hungary 2025: Norris's race time minus Piastri's, split into parts (seconds)", (8.4, 4.4), None)
    ax.barh(parts.index, parts, height=0.46, color=[BLUE if v < 0 else RED for v in parts])
    ax.plot([0, 0], [-0.45, len(parts) - 0.55], color=SOFT, lw=1)
    for i, v in enumerate(parts):
        ax.text(v + (0.5 if v > 0 else -0.5), i, f"{v:+.1f}", va="center", ha="left" if v > 0 else "right")
    ax.tick_params(axis="y", labelcolor=INK, labelsize=11.5)
    ax.set_xticks([])
    ax.spines[["bottom", "left"]].set_visible(False)
    ax.set_xlim(-24, 27)
    ax.set_ylim(-0.9, len(parts) - 0.4)
    ax.text(0, -0.75, f"Blue: Norris gained.  Red: Norris lost.  All parts add up to {t['Total']:.1f} s, his winning margin.", ha="center", color=SOFT, fontsize=10.5)
    finish(fig, F / "5_norris_vs_piastri.png")


def undercut():
    t = read("undercut_calibration")
    n = int(t.pairs.sum())
    fig, ax = chart("The model predicts what an early stop gains", f"{n} pairs of cars within 3 s of each other, in five equal groups (bars: ±2 standard errors)", (7.4, 5.4), "both")
    ax.plot([-1, 7], [-1, 7], color=SOFT, lw=1.5, ls=(0, (6, 4)))
    ax.text(3.35, 2.75, "Dashed line: perfect prediction", color=SOFT, fontsize=10)
    ax.errorbar(t.predicted, t.gain, yerr=2 * t.se, fmt="none", ecolor=BLUE, elinewidth=2)
    dots(ax, t.predicted, t.gain, BLUE, 95)
    ax.set(xlabel="Predicted gain (seconds)", ylabel="Actual gain (seconds)", xlim=(-1, 7), ylim=(-1, 7.4))
    finish(fig, F / "6_undercut.png")


if __name__ == "__main__":
    F.mkdir(exist_ok=True)
    for draw in (wear, pit_lap, hungary, stop_index, norris_piastri, undercut):
        draw()
