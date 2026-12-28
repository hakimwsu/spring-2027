"""Draw the NBA charts from results/. Written by Claude."""

import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from style import BLUE, GRAY, INK, ORANGE, SOFT, chart, dots, finish

R, F = HERE / "results", HERE / "figures"
S = json.loads((R / "summary.json").read_text())


def missing():
    m = S["missing"]
    fig, ax = chart("Losing the top scorer hurts most, then the top passer",
                    "Points lost per game when he sits out, with 95% range", (8.4, 3.7), "x")
    rows = [("others_missing", "Another regular", GRAY), ("passer_missing", "Top passer", ORANGE), ("scorer_missing", "Top scorer", BLUE)]
    for y, (key, _, color) in enumerate(rows):
        lost, se = -m["two_players"][key]["cost"], m["two_players"][key]["se"]
        ax.hlines(y, lost - 1.96 * se, lost + 1.96 * se, color=color, lw=2)
        dots(ax, [lost], [y], color, 100)
        ax.text(lost, y + 0.2, f"{lost:.1f}", ha="center")
    ax.axvline(0, color=SOFT, lw=1)
    ax.set(xlim=(-0.1, 4.4), ylim=(-0.5, 2.6), yticks=range(3), xticks=range(5), xlabel="Points lost per game")
    ax.set_yticklabels([r[1] for r in rows], color=INK)
    finish(fig, F / "1_missing.png")


def forecast():
    b, n = pd.read_csv(R / "forecast_bins.csv"), S["forecast"]["test"]["games"]
    b = b[b.games >= 30]
    fig, ax = chart("The forecast's chances can be taken at face value",
                    f"{n:,} games it had not seen, grouped by forecast chance", (6.6, 6.6), "both")
    ax.plot([0, 100], [0, 100], color=SOFT, lw=1.2, ls=(0, (6, 4)))
    ax.text(8, 62, "Dashed line:\na perfect forecast", color=SOFT, fontsize=10)
    dots(ax, 100 * b.said, 100 * b.happened, BLUE, 40 + b.games / 4)
    ax.text(68, 32, "Bigger dots:\nmore games", color=SOFT, fontsize=10)
    ax.set(xlabel="Forecast chance that the home side wins (%)", ylabel="How often it won (%)", xlim=(0, 100), ylim=(0, 100))
    ax.set_aspect("equal")
    finish(fig, F / "2_forecast.png")


if __name__ == "__main__":
    F.mkdir(exist_ok=True)
    missing()
    forecast()
