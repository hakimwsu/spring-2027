"""Draw the soccer charts from results/. Written by Claude."""

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from style import BLUE, GRAY, INK, ORANGE, SOFT, chart, dots, finish

R, F = HERE / "results", HERE / "figures"
S = json.loads((R / "summary.json").read_text())


def volume_and_danger():
    t = pd.read_csv(R / "players_2025_26.csv")
    fig, ax = chart("The busiest passers are not the dangerous ones",
                    "2025-26 regulars: share of the team's passes and of its passing danger while on the pitch", (8.4, 6.0), "both")
    x, y = 100 * t.passes_share, 100 * t.threat_share
    other = ~(t.top_passer | t.top_creator)
    dots(ax, x[other], y[other], GRAY, 34, label="Other regulars")
    dots(ax, x[t.top_creator], y[t.top_creator], BLUE, 80, label="Most dangerous passer at each club")
    dots(ax, x[t.top_passer], y[t.top_passer], ORANGE, 80, label="Busiest passer at each club")
    equal = 100 / 11
    ax.axvline(equal, color=SOFT, lw=1.2, ls=(0, (6, 4)), label="An equal share for 11 players (9.1%)")
    ax.axhline(equal, color=SOFT, lw=1.2, ls=(0, (6, 4)))
    for name, shift in {"Gonçalo Inácio": (0, 9), "J. Bednarek": (6, -14), "J. Holsgrove": (-28, 10)}.items():
        r = t[t.name.eq(name)].iloc[0]
        ax.annotate(name, (100 * r.passes_share, 100 * r.threat_share), shift, textcoords="offset points", fontsize=9.5, color=INK)
    lead = t[t.top_creator].sort_values("threat_share").iloc[-1]
    ax.annotate(lead["name"], (100 * lead.passes_share, 100 * lead.threat_share), (9, -3), textcoords="offset points", fontsize=9.5)
    ax.set(xlabel="Share of team passes (%)", ylabel="Share of passing danger (%)", xlim=(1, 19.5), ylim=(min(-4, y.min() - 1), y.max() + 15))
    ax.legend(loc="upper right", fontsize=10)
    finish(fig, F / "1_volume_and_danger.png")


def absence():
    a = S["absence"]
    e = a["effects"]["points"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(9.6, 4.3), gridspec_kw={"width_ratios": [1.15, 1]})
    usual, lost = a["his_passes_per_start"], a["team_passes_lost"]
    left.barh([0], [usual - lost], height=0.34, color=BLUE)
    left.barh([0], [lost], left=[usual - lost + 0.35], height=0.34, color=ORANGE)
    left.text((usual - lost) / 2, 0, f"{usual - lost:.1f} made by others", ha="center", va="center", color="white", fontsize=11)
    left.text(usual - lost / 2, 0.27, f"{lost:.1f} lost", ha="center", fontsize=11)
    left.set(xlim=(0, usual + 1.5), ylim=(-0.75, 0.75), xticks=[], yticks=[])
    left.spines[:].set_visible(False)
    left.set_title(f"His {usual:.1f} passes mostly get replaced", loc="left", fontsize=13, fontweight="bold", pad=26)
    left.text(0, 1.03, "Passes per match when the busiest passer does not start", transform=left.transAxes, fontsize=10, color=SOFT)
    right.grid(axis="x")
    right.axvline(0, color=SOFT, lw=1)
    for y, who, color in ((1, "top", ORANGE), (0, "other", BLUE)):
        v, se = -e[who], e[f"{who}_se"]
        right.hlines(y, v - 1.96 * se, v + 1.96 * se, color=color, lw=2)
        dots(right, [v], [y], color, 95)
        right.text(v, y + 0.16, f"{v:.2f}", ha="center")
    right.set(yticks=[1, 0], ylim=(-0.6, 1.6), xlim=(-0.02, 0.32), xlabel="Points lost per match, with 95% range")
    right.set_yticklabels(["Busiest passer\nmissing", "Any other\nregular missing"], color=INK)
    right.set_title("Not clearly worse than losing others", loc="left", fontsize=13, fontweight="bold", pad=26)
    right.text(0, 1.03, f"{a['club_seasons']} club-seasons, same club with and without him", transform=right.transAxes, fontsize=10, color=SOFT)
    finish(fig, F / "2_without_him.png")


def two_answers():
    clubs, bins = pd.read_csv(R / "clubs_pass_share.csv"), pd.read_csv(R / "within_club_bins.csv")
    p = S["passing_winning"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 4.9))
    for ax in (left, right):
        ax.grid()
    left.set_ylabel("Goal difference per match")
    right.set_ylabel("Goal difference against expected")
    dots(left, clubs.pass_share, clubs.goal_difference, BLUE, 34)
    b = p["between_clubs"]["goals_per_match_per_point_of_share"]
    x = np.array([clubs.pass_share.min(), clubs.pass_share.max()])
    left.plot(x, b * (x - clubs.pass_share.mean()), color=INK, lw=2)
    left.set_xlabel("Average share of the passes (%)")
    left.set_title("Clubs that pass more are better...", loc="left", fontsize=13, fontweight="bold", pad=26)
    left.text(0, 1.03, f"Each dot is one club's season ({len(clubs)} in all)", transform=left.transAxes, fontsize=10, color=SOFT)
    right.axhline(0, color=SOFT, lw=1)
    w = p["within_club_goal_difference"]["effect"]
    x = np.array([bins.share.min(), bins.share.max()])
    right.plot(x, w * x, color=INK, lw=2)
    right.errorbar(bins.share, bins.goal_difference, yerr=2 * bins.se, fmt="none", ecolor=ORANGE, elinewidth=2)
    dots(right, bins.share, bins.goal_difference, ORANGE, 80)
    right.set_xlabel("Share of the passes above or below normal (points)")
    right.set_title("...but not on the days they pass more", loc="left", fontsize=13, fontweight="bold", pad=26)
    right.text(0, 1.03, "Same club against its own normal, opponent and venue removed", transform=right.transAxes, fontsize=10, color=SOFT)
    finish(fig, F / "3_passing_and_winning.png")


def forecast():
    t = pd.read_csv(R / "forecast_test.csv")
    fig, ax = chart("Close behind the bookmakers in every season", "Average miss per match (Brier score). Further left is better", (8.4, 4.2), "x")
    y = np.arange(len(t))[::-1]
    ax.hlines(y, t.bookmakers_brier, t.usual_brier, color=GRAY, lw=1.5, alpha=0.6)
    for column, color, name, side in (("usual_brier", GRAY, "Always the usual shares", "center"), ("forecast_brier", BLUE, "This forecast", "left"),
                                      ("bookmakers_brier", ORANGE, "Bookmakers", "right")):
        dots(ax, t[column], y, color, 85)
        ax.text(t[column][0], y[0] + 0.3, name, ha=side, fontsize=10.5)
    ax.set(yticks=y, ylim=(-0.6, len(t) - 0.2), xlim=(0.49, 0.69), xticks=[0.5, 0.55, 0.6, 0.65], xlabel="Brier score")
    ax.set_yticklabels([f"{s[:4]}-{s[-2:]}" for s in t.season], color=INK)
    finish(fig, F / "4_forecast.png")


if __name__ == "__main__":
    F.mkdir(exist_ok=True)
    forecast()
    volume_and_danger()
    absence()
    two_answers()
