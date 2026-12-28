"""MATH 453 project: circles of wins in the NBA and the Portuguese league. Written by Claude.

    python project.py      about 10 seconds, from the saved data

Writes results/ and figures/. The daily update calls daily() to refresh the last part of README.md.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1])]
from games import LEAGUES, load, put_daily, table, teams
from graphs import blocking_set, chain, fewest_upsets, full_circle, levels, pagerank, reachable, steps, trios, win_matrix

OUT, FIG = HERE / "results", HERE / "figures"
FIVE = ["Celtics", "Heat", "Jazz", "Rockets", "Warriors"]  # each pair had played exactly once


def save(d, name):
    d.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def describe(g):
    """Everything the page says about one league."""
    names = teams(g)
    W = win_matrix(g, names)
    order, upsets, bound = fewest_upsets(W)
    score, D = pagerank(W), steps(W)
    wins, losses = W.sum(axis=1), W.sum(axis=0)
    share = wins / np.maximum(wins + losses, 1)
    place = np.empty(len(names), dtype=int)
    place[np.argsort(-share, kind="stable")] = np.arange(len(names))
    n = len(names)
    ranking = pd.DataFrame({"team": names, "won": wins, "lost": losses, "pagerank": score,
                            "fewest_upsets_place": np.argsort(order) + 1}).sort_values("pagerank", ascending=False)
    return {
        "teams": n, "games_with_a_winner": int(W.sum()), "circles_of_three": len(trios(W)), "possible_trios": n * (n - 1) * (n - 2) // 6,
        "levels": [[names[i] for i in c] for c in levels(W)], "most_steps": int(D.max()) if (D >= 0).all() else None,
        "pairs_three_apart": int((D == 3).sum()), "fewest_upsets": upsets, "lower_bound": bound,
        "upsets_by_win_share": int(sum(W[i, j] for i in range(n) for j in range(n) if place[i] > place[j])),
        "top_five": list(ranking.team[:5]),
    }, ranking


def story(g):
    """When did the NBA become one group, and when did a circle through all 30 teams first exist?"""
    names, out = teams(g), {}
    for day in sorted(g.date.unique()):
        so_far = g[g.date <= day]
        if len(teams(so_far)) < len(names):
            continue
        W = win_matrix(so_far, names)
        when = {"date": str(pd.Timestamp(day).date()), "games": len(so_far)}
        if "one_group" not in out and len(levels(W)) == 1:
            stuck = blocking_set(W > 0)
            out["one_group"] = when | {"blocked_by": stuck and [[names[i] for i in part] for part in stuck]}
        path = full_circle(W)
        if path:
            out["full_circle"] = when | {"circle": [names[i] for i in path]}
            return out
    return out


def study():
    for d in (OUT, FIG):
        d.mkdir(exist_ok=True)
    summary = {}
    for league in LEAGUES:
        summary[league], ranking = describe(load(league))
        save(ranking, "ranking_" + ("nba" if league == "NBA" else "liga"))
    nba, liga = load("NBA"), load("Liga Portugal")
    summary["NBA"] |= story(nba)
    names = teams(liga)
    W = win_matrix(liga, names)
    rest = list(levels(W)[-1])
    path = full_circle(W[np.ix_(rest, rest)])
    summary["Liga Portugal"]["circle_of_the_rest"] = [names[rest[i]] for i in path]
    all_nba = teams(nba)
    N = win_matrix(nba, all_nba)
    summary["kings_beat_celtics"] = int(N[all_nba.index("Kings"), all_nba.index("Celtics")])

    five = nba[nba.home.isin(FIVE) & nba.away.isin(FIVE)]
    F = win_matrix(five, FIVE)
    summary["five_teams"] = {"games": len(five), "wins": F.sum(axis=1).tolist(), "trace_of_cube": int(np.trace(np.linalg.matrix_power(F, 3))),
                             "circles": [[FIVE[i] for i in t] for t in trios(F)], "full_circle": [FIVE[i] for i in full_circle(F)]}
    save(five[["date", "home", "away", "home_points", "away_points"]], "five_teams")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=lambda v: v.item()) + "\n")
    draw(summary)
    return summary


# ---------------------------------------------------------------- charts


def ring(ax, circle, radius, color, size, label_gap, centre=(0, 0)):
    """Teams around a circle, each with an arrow to the next one."""
    n = len(circle)
    angle = np.pi / 2 - 2 * np.pi * np.arange(n) / n
    x, y = centre[0] + radius * np.cos(angle), centre[1] + radius * np.sin(angle)
    for i in range(n):
        j = (i + 1) % n
        ax.annotate("", (x[j], y[j]), (x[i], y[i]), arrowprops={"arrowstyle": "-|>", "color": color, "lw": 1.6, "shrinkA": 5, "shrinkB": 5})
        side = "left" if np.cos(angle[i]) > 0.15 else "right" if np.cos(angle[i]) < -0.15 else "center"
        up = "bottom" if np.sin(angle[i]) > 0.9 else "top" if np.sin(angle[i]) < -0.9 else "center"
        ax.text(centre[0] + (radius + label_gap) * np.cos(angle[i]), centre[1] + (radius + label_gap) * np.sin(angle[i]), circle[i], ha=side, va=up, fontsize=size)
    ax.scatter(x, y, s=34, color=color, zorder=3)


def draw(summary):
    import matplotlib.pyplot as plt
    from style import BLUE, INK, ORANGE, SOFT

    fig, ax = plt.subplots(figsize=(8, 7.3))
    ring(ax, summary["NBA"]["full_circle"]["circle"], 1, BLUE, 11, 0.06)
    ax.text(0, 0.05, "Every arrow\nis a win", ha="center", va="center", fontsize=13, color=SOFT)
    ax.set(xlim=(-1.5, 1.5), ylim=(-1.15, 1.15))
    ax.set_aspect("equal")
    ax.axis("off")
    fig.suptitle("By November 4, all 30 NBA teams formed one circle", x=0.03, ha="left", fontsize=14, fontweight="bold")
    fig.text(0.03, 0.915, "Each team beat the next one, all the way around, after 121 games", fontsize=11, color=SOFT)
    fig.subplots_adjust(0.02, 0.01, 0.98, 0.9)
    fig.savefig(FIG / "1_nba_circle.png", facecolor="white")
    plt.close(fig)

    top, second, rest = summary["Liga Portugal"]["levels"]
    fig, ax = plt.subplots(figsize=(8, 8.8))
    ring(ax, summary["Liga Portugal"]["circle_of_the_rest"], 1, BLUE, 11, 0.07)
    for name, y, note in ((top[0], 2.55, "Nobody has beaten them"), (second[0], 1.95, "Only Porto have beaten them")):
        ax.scatter([0], [y], s=170, color=ORANGE, zorder=3)
        ax.text(0.12, y, name, va="center", fontsize=13, fontweight="bold", color=INK)
        ax.text(0.12, y - 0.13, note, va="center", fontsize=10.5, color=SOFT)
    for a, b in ((2.55, 1.95), (1.95, 1.27)):
        ax.annotate("", (0, b), (0, a), arrowprops={"arrowstyle": "-|>", "color": ORANGE, "lw": 2, "shrinkA": 9, "shrinkB": 9})
    ax.text(0, 0, "The other 16 form\none circle of wins", ha="center", va="center", fontsize=13, color=SOFT)
    ax.set(xlim=(-1.65, 1.65), ylim=(-1.2, 2.75))
    ax.set_aspect("equal")
    ax.axis("off")
    fig.suptitle("The Portuguese league has three levels", x=0.03, ha="left", fontsize=14, fontweight="bold")
    fig.text(0.03, 0.93, "Arrows are wins through December 27, 2026", fontsize=11, color=SOFT)
    fig.subplots_adjust(0.02, 0.01, 0.98, 0.93)
    fig.savefig(FIG / "2_liga_levels.png", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- daily


def and_list(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def daily():
    """Refresh the last part of the page with every game so far. Returns one line for the live page."""
    rows, notes = [], []
    found = {league: describe(load(league, live=True))[0] for league in LEAGUES}
    for label, value in (
        ("Games with a winner", lambda s: s["games_with_a_winner"]),
        ("Circles of three", lambda s: f"{s['circles_of_three']} of {s['possible_trios']:,} trios"),
        ("Groups where everyone can reach everyone", lambda s: len(s["levels"])),
        ("Most wins needed to link two teams", lambda s: s["most_steps"] or "some pairs have no link"),
        ("Upsets no ranking can avoid", lambda s: s["fewest_upsets"]),
        ("Top five by PageRank", lambda s: ", ".join(s["top_five"])),
    ):
        rows.append((label, *(value(found[league]) for league in LEAGUES)))
    for league in LEAGUES:
        groups = found[league]["levels"]
        if len(groups) > 1:
            g = load(league, live=True)
            names = teams(g)
            R = reachable(win_matrix(g, names))
            top, bottom = [names.index(t) for t in groups[0]], [names.index(t) for t in groups[-1]]
            text = "Levels in " + ("the NBA" if league == "NBA" else "Portugal") + ", best first: " + "; then ".join(
                and_list(c) if len(c) < 4 else f"a group of {len(c)}" for c in groups) + "."
            if R[top[0]].all() and R[:, bottom[0]].all():
                who = "the bottom group" if len(bottom) > 1 else groups[-1][0]
                text += f" One win by {'any team in ' if len(bottom) > 1 else ''}{who} over {' or '.join(groups[0])} would join every level into one."
            notes += [text, ""]
    last = max(load(league, live=True).date.max() for league in LEAGUES)
    put_daily(HERE / "README.md", [f"Through {last:%B} {last.day}.", "", *table(["", "NBA", "Portugal"], rows), "", *notes[:-1]])
    n, l = found["NBA"], found["Liga Portugal"]
    return f"no ranking of the NBA can avoid {n['fewest_upsets']} upsets, or {l['fewest_upsets']} in Portugal"


if __name__ == "__main__":
    print(json.dumps(study(), indent=1, ensure_ascii=False, default=lambda v: v.item()))
