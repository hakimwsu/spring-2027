"""MATH 448 project: rebuild NBA games from a few known scores, and measure who controlled them. Written by Claude.

    python project.py      about 10 seconds, from the saved data

Writes results/ and figures/. The daily update calls daily() to refresh the last part of README.md.
"""

import json
import sys
from math import erf, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1])]
from curves import cubic_spline, polynomial, simpson, straight_lines, trapezoid
from games import LIVE, load, put_daily, table
from get_data import average_lead, lead_changes

DATA, OUT, FIG = HERE / "data", HERE / "results", HERE / "figures"
GAME = 2880  # seconds in 48 minutes


def save(d, name):
    d.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def typical(error):
    return np.sqrt(np.mean(error**2))


def by_second(c):
    """One row per game, one column per second of regulation: the home side's lead."""
    second, rows, games = np.arange(GAME + 1), [], []
    for game, d in c.groupby("game"):
        at = np.searchsorted(d.second.to_numpy(), second, side="right") - 1
        rows.append(np.where(at >= 0, d.margin.to_numpy()[at], 0))
        games.append(game)
    return np.array(rows, dtype=float), games


def interpolation(M):
    """Know the score at n + 1 moments. How far off is the rebuilt curve in between?"""
    second, rows = np.arange(GAME + 1.0), []
    for n in (2, 4, 6, 8, 12, 16, 24, 32, 48):
        even = np.linspace(0, GAME, n + 1)
        Y = M[:, even.round().astype(int)]
        special = (GAME / 2 * (1 - np.cos((2 * np.arange(n + 1) + 1) * np.pi / (2 * n + 2)))).round()  # Chebyshev points
        rows.append({"known_scores": n + 1, "straight_lines": typical(straight_lines(even, Y, second) - M),
                     "cubic_spline": typical(cubic_spline(even, Y, second) - M), "polynomial": typical(polynomial(even, Y, second) - M),
                     "polynomial_chebyshev": typical(polynomial(special, M[:, special.astype(int)], second) - M)})
    return pd.DataFrame(rows)


def bell(z):
    return np.exp(-z * z / 2) / sqrt(2 * np.pi)


def integration(M, spread, z=0.9):
    """Error of both rules on the lead curves, and on a smooth curve where the textbook orders should hold."""
    exact, smooth = M[:, :-1].mean(axis=1), erf(z / sqrt(2)) / 2
    rows = []
    for n in (2, 4, 8, 16, 32, 48, 96):
        Y = M[:, np.linspace(0, GAME, n + 1).round().astype(int)]
        S = bell(np.linspace(0, z, n + 1))[None, :]
        rows.append({"steps": n, "trapezoid": typical(trapezoid(Y, 1 / n) - exact), "simpson": typical(simpson(Y, 1 / n) - exact),
                     "random_walk_trapezoid": spread / (n * sqrt(12)), "random_walk_simpson": spread / (n * 3),
                     "smooth_trapezoid": abs(trapezoid(S, z / n)[0] - smooth), "smooth_simpson": abs(simpson(S, z / n)[0] - smooth)})
    return pd.DataFrame(rows)


def order(d, column):
    """Slope on log axes: 2 means that halving the step cuts the error by four."""
    return -np.polyfit(np.log(d.steps), np.log(d[column]), 1)[0]


def control(c, g):
    """Average lead of every game, from the home side and from the winner."""
    x = g.set_index("game").join(average_lead(c).rename("average_lead"))
    x["winner_average_lead"] = x.average_lead * np.sign(x.margin)
    return x.reset_index()


def forecast_check():
    """Do ratings built on average leads predict better than ratings built on final margins?"""
    from nba.model import FIRST_GUESS, add_games, begin, chance, matrix, walk

    g = pd.read_csv(HERE.parents[1] / "nba/data/games.csv", parse_dates=["date"])
    g = g.merge(pd.read_csv(DATA / "average_lead_past.csv"), on="game", how="left")
    g["margin"] = g.home_points - g.away_points
    clubs, last = sorted(g.home.unique()), np.array([0.0] * 30 + list(FIRST_GUESS))
    for _, d in g[g.season < 2024].groupby("season"):
        last = walk(d.reset_index(drop=True), clubs, last)[1]
    known = g.average_lead.notna()
    size = np.polyfit(g.average_lead[known], g.margin[known], 1)[0]  # one point of average lead is worth this much margin
    out = {}
    for name, b in (("final_margin", g.margin), ("average_lead", (size * g.average_lead).where(known, g.margin))):
        w, expected = last, []
        for _, d in g[g.season >= 2024].groupby("season"):
            R, z = begin(w)
            A = matrix(d, clubs)
            for day in np.unique(d.date):
                today = (d.date == day).to_numpy()
                expected.append(A[today] @ np.linalg.solve(R, z))
                R, z = add_games(R, z, A[today], b[d.index[today]].to_numpy(float))
            w = np.linalg.solve(R, z)
        e, m = np.concatenate(expected), g.margin[g.season >= 2024].to_numpy()
        p = chance(e, typical(m - e))
        out[name] = {"games": len(m), "right": np.mean((p > 0.5) == (m > 0)), "brier": np.mean((p - (m > 0)) ** 2)}
    past = g[known]
    out["winner_trailed_on_average"] = (past.average_lead * past.margin < 0).mean()
    out["past_games"] = int(known.sum())
    return out


def study():
    for d in (OUT, FIG):
        d.mkdir(exist_ok=True)
    c, g = pd.read_csv(DATA / "score_curves.csv"), load("NBA")
    M, ids = by_second(c)
    spread = M[:, -1].std()
    rebuilt, area, x = interpolation(M), integration(M, spread), control(c, g)
    save(rebuilt, "interpolation")
    area.to_csv(OUT / "integration.csv", index=False, float_format="%.6g", lineterminator="\n")
    save(x[["game", "date", "home", "away", "margin", "average_lead", "winner_average_lead"]].sort_values("winner_average_lead"), "control")
    behind = x.winner_average_lead < 0
    summary = {
        "games": len(x), "known_scores": dict(zip(rebuilt.known_scores.astype(str), rebuilt.drop(columns="known_scores").to_dict("records"))),
        "spread_at_the_end": spread, "orders": {k: order(area, k) for k in ("trapezoid", "simpson", "smooth_trapezoid", "smooth_simpson")},
        "simpson_over_trapezoid": (area.simpson / area.trapezoid).tolist(), "random_walk_ratio": sqrt(4 / 3),
        "winner_behind_on_average": int(behind.sum()), "share_behind": behind.mean(),
        "average_lead_vs_margin": x.average_lead.corr(x.margin), "past": forecast_check(),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=lambda v: v.item()) + "\n")
    draw(M, ids, g, rebuilt, area)
    return summary


# ---------------------------------------------------------------- charts


def draw(M, ids, g, rebuilt, area):
    import matplotlib.pyplot as plt
    from style import BLUE, GRAY, INK, ORANGE, RED, SOFT, chart, finish

    second, minute = np.arange(GAME + 1.0), np.arange(GAME + 1) / 60
    y = M[ids.index(401909093)]  # Cavaliers at 76ers, 22 October
    x = np.linspace(0, GAME, 5)
    Y = y[x.astype(int)][None, :]
    fig, ax = chart("The 76ers trailed by 24 at halftime and won by 8", "76ers' lead on October 22, and two curves drawn from the quarter scores alone")
    ax.axhline(0, color=SOFT, lw=1)
    ax.step(minute, y, where="post", color=GRAY, lw=2, label="Real lead")
    ax.plot(minute, straight_lines(x, Y, second)[0], color=BLUE, lw=2, label="Straight lines")
    ax.plot(minute, cubic_spline(x, Y, second)[0], color=ORANGE, lw=2, label="Cubic spline")
    ax.plot(x / 60, Y[0], "o", color=INK, ms=7, zorder=5, clip_on=False, label="Known scores")
    mean = y[:-1].mean()
    ax.axhline(mean, color=SOFT, lw=1.2, ls=(0, (6, 4)))
    ax.text(47.8, mean + 0.6, f"Average lead {mean:.1f}", ha="right", color=SOFT, fontsize=10)
    ax.set(xlabel="Minutes played", xlim=(0, 48), xticks=range(0, 49, 12), ylabel="76ers' lead (points)")
    ax.legend(loc="lower right", fontsize=10, ncol=2)
    finish(fig, FIG / "1_one_game.png")

    fig, ax = chart("Straight lines win. One big polynomial explodes.", "Typical error of the rebuilt lead, in points, over 477 games")
    for column, label, color in (("polynomial", "One polynomial, evenly spaced scores", RED), ("polynomial_chebyshev", "One polynomial, Chebyshev spacing", GRAY),
                                 ("cubic_spline", "Cubic spline", ORANGE), ("straight_lines", "Straight lines", BLUE)):
        d = rebuilt[rebuilt[column] < 40]
        ax.plot(d.known_scores, d[column], "-o", color=color, lw=2, ms=6, label=label)
    ax.set(yscale="log", ylim=(1, 30), xlim=(0, 51), xlabel="Number of known scores", ylabel="Error (points)", yticks=[1, 2, 5, 10, 20])
    ax.set_yticklabels(["1", "2", "5", "10", "20"])
    ax.minorticks_off()
    ax.annotate("off the chart: 181 points at 17,\n1.8 million at 33", (13, 24.2), (14.6, 18), fontsize=10, color=SOFT)
    ax.legend(loc="upper right", fontsize=10, bbox_to_anchor=(1, 0.72))
    finish(fig, FIG / "2_interpolation.png")

    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.8))
    for ax, a, b, title in ((axes[0], "smooth_trapezoid", "smooth_simpson", "A smooth curve"), (axes[1], "trapezoid", "simpson", "Real NBA leads")):
        ax.grid(axis="y")
        ax.plot(area.steps, area[a], "-o", color=BLUE, lw=2, ms=6, label="Trapezoid rule")
        ax.plot(area.steps, area[b], "-o", color=ORANGE, lw=2, ms=6, label="Simpson's rule")
        ax.set(xscale="log", yscale="log", xlabel="Number of steps", xticks=[2, 4, 8, 16, 32, 96])
        ax.set_xticklabels(["2", "4", "8", "16", "32", "96"])
        ax.minorticks_off()
        ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    axes[0].set_ylabel("Error")
    axes[1].set_yticks([0.1, 0.3, 1, 3])
    axes[1].set_yticklabels(["0.1", "0.3", "1", "3"])
    axes[1].set_ylabel("Error in average lead (points)")
    axes[1].legend(fontsize=10)
    fig.suptitle("Simpson's rule loses its edge on a jumpy curve", x=0.02, ha="left", fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "3_integration.png", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- daily


def daily(nba):
    """Refresh the last part of the page with every game so far. Returns one line for the live page."""
    g = load("NBA", live=True)
    c = lead_changes(nba, 2027, fresh=True)
    x = control(c[c.game.isin(g.game)], g)
    x = x[x.average_lead.notna()].sort_values(["date", "game"])
    x[["game", "date", "home", "away", "margin", "average_lead"]].to_csv(LIVE / "nba_average_leads.csv", index=False, float_format="%.2f", lineterminator="\n")
    x["winner"] = np.where(x.margin > 0, x.home, x.away)
    x["loser"] = np.where(x.margin > 0, x.away, x.home)
    behind, last = x[x.winner_average_lead < 0], x[x.date == x.date.max()]
    steal = x.loc[x.winner_average_lead.idxmin()]
    day = lambda d: f"{d:%B} {d.day}"
    rows = [(f"**{r.winner}** over {r.loser}", f"{abs(r.margin)}", f"{r.winner_average_lead:+.1f}") for r in last.sort_values("winner_average_lead").itertuples()]
    line = f"the winner was behind on average in {len(behind)} of {len(x)} NBA games ({len(behind) / len(x):.0%})"
    put_daily(HERE / "README.md", [
        f"Through {day(x.date.max())}, {line}. The biggest steal: the {steal.winner} beat the {steal.loser} on {day(steal.date)} after trailing by {-steal.winner_average_lead:.1f} on average.", "",
        *table([f"Games on {day(x.date.max())}", "Won by", "Winner's average lead"], rows), "",
        "All games: [nba_average_leads.csv](../../live/nba_average_leads.csv)"])
    return line


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, default=lambda v: v.item()))
