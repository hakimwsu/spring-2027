"""MATH 464 project: rate teams with linear programming and the simplex method. Written by Claude.

    python project.py      about 30 seconds, from the saved data

Writes results/ and figures/. The daily update calls daily() to refresh the last part of README.md.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CLAUDE = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "math453"), str(CLAUDE)]
from games import LEAGUES, load, put_daily, table, teams
from graphs import fewest_upsets, pagerank, win_matrix
from simplex import design, least_absolute, least_squares, smallest_worst_miss

OUT, FIG = HERE / "results", HERE / "figures"
METHODS = {"least_squares": "Least squares", "least_absolute": "Smallest total miss (LP)", "win_share": "Win percentage",
           "pagerank": "PageRank", "fewest_upsets": "Fewest upsets", "smallest_worst": "Smallest worst miss (LP)"}


def save(d, name):
    d.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def rate(g, column="margin"):
    """Both ratings of one league, as a table, plus the solved linear program."""
    g = g.sort_values(["date", "home"]).reset_index(drop=True)
    names, y = teams(g), g[column].to_numpy(float)
    M = design(g, names)
    lp = least_absolute(M, y)
    d = pd.DataFrame({"team": names, "lp": lp["ratings"][:-1], "least_squares": least_squares(M, y)[:-1]})
    return d.sort_values("lp", ascending=False).reset_index(drop=True), lp, g, M, y


def check_duality(lp, M, y):
    d = lp["dual"]
    return {"total_miss": lp["total"], "dual_value": d @ y, "largest_price": np.abs(d).max(),
            "largest_imbalance": np.abs(M[:, 1:].T @ d).max(), "exact_games": int((np.abs(lp["miss"]) < 1e-7).sum()), "free_ratings": M.shape[1] - 1}


def blowout(g, M, y, extra=30):
    """Make the biggest blowout of the season even bigger. Whose ratings move?"""
    k = int(np.abs(y).argmax())
    bigger = y.copy()
    bigger[k] += extra * np.sign(y[k])
    winner = g.home[k] if y[k] > 0 else g.away[k]
    i = teams(g).index(winner)
    a, b = least_absolute(M, y)["ratings"], least_absolute(M, bigger)["ratings"]
    return {"winner": winner, "loser": g.away[k] if y[k] > 0 else g.home[k], "date": str(g.date[k].date()), "margin": abs(y[k]), "extra": extra,
            "lp_change": b[i] - a[i], "least_squares_change": least_squares(M, bigger)[i] - least_squares(M, y)[i]}


# ---------------------------------------------------------------- which method predicts best?


def past_seasons(league):
    if league == "NBA":
        g = pd.read_csv(CLAUDE / "nba/data/games.csv", parse_dates=["date"])
        g["margin"], g["home_court"] = g.home_points - g.away_points, 1 - g.neutral
        return g[["season", "date", "home", "away", "margin", "home_court"]]
    t = pd.read_csv(CLAUDE / "soccer/data/team_matches.csv", parse_dates=["date"])
    t = t[t.season < "2026"]
    h, a = t[t.home.eq(1)].set_index("match"), t[t.home.eq(0)].set_index("match")
    return pd.DataFrame({"season": h.season, "date": h.date, "home": h.team, "away": h.opponent, "margin": h.goals - h.conceded,
                         "home_court": 1, "chances": h.chance_value - a.chance_value}).reset_index(drop=True)


def scores(g, column):
    """Every method's score for every team, from the games given."""
    names, y = teams(g), g[column].to_numpy(float)
    M, W = design(g, names), win_matrix(g, names)
    order, _, _ = fewest_upsets(W)
    draws = pd.concat([g.home[g.margin == 0], g.away[g.margin == 0]]).value_counts().reindex(names).fillna(0).to_numpy()
    played = W.sum(axis=0) + W.sum(axis=1) + draws
    return names, {"least_squares": least_squares(M, y)[:-1], "least_absolute": least_absolute(M, y)["ratings"][:-1],
                   "win_share": (W.sum(axis=1) + draws / 2) / played, "pagerank": pagerank(W), "fewest_upsets": -np.argsort(order).astype(float),
                   "smallest_worst": smallest_worst_miss(M, y)[:-1]}


def compare(league, column="margin"):
    """Rate the teams on the first half of each season, then pick winners in the second half."""
    rows = []
    for season, g in past_seasons(league).groupby("season"):
        g = g.sort_values("date", kind="stable").reset_index(drop=True)
        early, late = g[: len(g) // 2], g[len(g) // 2 :]
        names, found = scores(early, column)
        late = late[late.margin != 0]
        home, away = late.home.map(names.index), late.away.map(names.index)
        for method, s in found.items():
            gap = s[home] - s[away]
            picked = np.where(np.abs(gap) < 1e-9, 0.5, (gap > 0) == (late.margin > 0))  # a tie counts as half
            rows.append({"league": league, "input": "goals" if column == "margin" and league != "NBA" else "points" if league == "NBA" else column,
                         "season": season, "method": method, "games": len(late), "right": picked.sum(), "ties": int((np.abs(gap) < 1e-9).sum())})
    return pd.DataFrame(rows)


def totals(d):
    t = d.groupby(["league", "input", "method"])[["games", "right", "ties"]].sum().reset_index()
    t["percent"] = 100 * t.right / t.games
    # How far is each method from least squares? The range comes from resampling the ten seasons.
    share = d.pivot_table(index=["league", "input", "season"], columns="method", values="right")
    games = d.groupby(["league", "input", "season"]).games.first()
    rng, gaps = np.random.default_rng(464), []
    for (league, kind), s in share.groupby(level=[0, 1]):
        n, pick = games.loc[s.index].to_numpy(), rng.integers(0, len(s), (4000, len(s)))
        for method in s:
            gap = (s[method] - s.least_squares).to_numpy()
            low, high = np.percentile(100 * gap[pick].sum(axis=1) / n[pick].sum(axis=1), [2.5, 97.5])
            gaps.append({"league": league, "input": kind, "method": method, "gap": 100 * gap.sum() / n.sum(), "low": low, "high": high})
    return t.merge(pd.DataFrame(gaps)).sort_values(["league", "input", "percent"], ascending=[True, True, False])


def study():
    for d in (OUT, FIG):
        d.mkdir(exist_ok=True)
    out, tables, paths = {}, {}, {}
    for league in LEAGUES:
        d, lp, g, M, y = rate(load(league))
        tables[league] = d
        save(d, "ratings_" + ("nba" if league == "NBA" else "liga"))
        slow = least_absolute(M, y, "bland")
        paths[league] = (lp["path"], slow["path"])
        flat = least_absolute(design(g, teams(g), home_court=False), y)["ratings"]
        before = int((g.date < g.date.max()).sum())
        warm = least_absolute(M, y, start=least_absolute(M[:before], y[:before]))
        out[league] = check_duality(lp, M, y) | {
            "games": len(g), "pivots": lp["pivots"], "pivots_bland": slow["pivots"], "home_court": lp["ratings"][-1],
            "furthest_from_whole_number_without_home_court": np.abs((flat - flat[0]) - (flat - flat[0]).round()).max(),
            "new_games_last_day": len(g) - before, "pivots_from_yesterday": warm["pivots"], "blowout": blowout(g, M, y),
            "different_ratings": int(d.lp.round(6).nunique()),
        }
    d = load("NBA")
    m = np.where(d.home.eq("76ers"), d.margin, -d.margin)[d.home.eq("76ers") | d.away.eq("76ers")]
    out["76ers"] = {"won": int((m > 0).sum()), "lost": int((m < 0).sum()), "average": m.mean(), "median": np.median(m), "worst": sorted(m)[:3]}
    by_season = pd.concat([compare("NBA"), compare("Liga Portugal"), compare("Liga Portugal", "chances")])
    t = totals(by_season)
    save(t, "methods")
    out["methods"] = {f"{k[0]}, {k[1]}": dict(zip(s.method, s.percent)) for k, s in t.groupby(["league", "input"])}
    (OUT / "summary.json").write_text(json.dumps(out, indent=2, default=lambda v: v.item()) + "\n")
    draw(tables["NBA"], paths["NBA"], t)
    return out


# ---------------------------------------------------------------- charts


def draw(d, paths, t):
    import matplotlib.pyplot as plt
    from style import BLUE, GRAY, INK, ORANGE, SOFT, chart, dots, finish

    fig, ax = chart("The two ratings disagree most about the 76ers", "Points better or worse than an average team, through December 27", (7.2, 6.6), "both")
    ax.plot([-13, 11], [-13, 11], color=SOFT, lw=1.2, ls=(0, (6, 4)))
    apart = (d.lp - d.least_squares).abs()
    far = apart.nlargest(4).index
    dots(ax, d.least_squares.drop(far), d.lp.drop(far), GRAY, 60)
    dots(ax, d.least_squares[far], d.lp[far], ORANGE, 80)
    for i in far:
        ax.annotate(d.team[i], (d.least_squares[i], d.lp[i]), (9, -4), textcoords="offset points", fontsize=11, color=INK)
    ax.text(-12.3, 7.6, "Above the line: better by LP,\nwhich shrugs off blowouts", color=SOFT, fontsize=10)
    ax.set(xlabel="Least squares rating", ylabel="Linear programming rating", xlim=(-13, 12), ylim=(-13, 11))
    finish(fig, FIG / "1_two_ratings.png")

    fig, ax = chart("Both rules reach the same best answer", "Total miss over 477 NBA games after each step of the simplex method")
    fast, slow = paths
    ax.plot(range(len(slow)), slow, color=ORANGE, lw=2)
    ax.plot(range(len(fast)), fast, color=BLUE, lw=2)
    for path, color, text, shift in ((fast, BLUE, "Largest coefficient", (-6, 34)), (slow, ORANGE, "Bland's rule", (-4, 14))):
        dots(ax, [len(path) - 1], [path[-1]], color, 70)
        ax.annotate(f"{text}:\n{len(path) - 1} steps", (len(path) - 1, path[-1]), shift, textcoords="offset points", ha="center", fontsize=10.5, color=INK)
    ax.set(xlabel="Steps", ylabel="Total miss (points)", xlim=(0, len(slow) + 40))
    finish(fig, FIG / "2_simplex.png")

    fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.6), sharey=True)
    order = list(METHODS)[::-1]
    for ax, league, kind, title, span in ((axes[0], "NBA", "points", "NBA: 5,990 games", (56, 65)), (axes[1], "Liga Portugal", "goals", "Portugal: 1,163 matches", (65, 71))):
        s = t[t.league.eq(league) & t.input.eq(kind)].set_index("method").percent[order]
        ax.grid(axis="x")
        colors = [BLUE if m in ("least_absolute", "smallest_worst") else GRAY for m in order]
        dots(ax, s, range(len(order)), colors, 90)
        for y, v in enumerate(s):
            ax.text(v, y + 0.22, f"{v:.1f}", ha="center", fontsize=10)
        ax.set(yticks=range(len(order)), ylim=(-0.5, len(order) - 0.3), xlim=span, xlabel="Later games picked right (%)")
        ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    axes[0].set_yticklabels([METHODS[m] for m in order], color=INK)
    fig.suptitle("Least squares is hard to beat", x=0.02, ha="left", fontsize=14, fontweight="bold")
    fig.text(0.02, 0.895, "Rated on the first half of ten seasons, tested on the second half. Blue: linear programs", fontsize=10.5, color=SOFT)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(FIG / "3_methods.png", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- daily


def daily():
    """Refresh the last part of the page with every game so far. Returns one line for the live page."""
    lines, last = [], None
    best = {}
    for league in LEAGUES:
        g = load(league, live=True)
        # Goals are whole numbers and leave most clubs tied, so soccer is rated on the value of its shots.
        d, lp, g, M, y = rate(g, "margin" if league == "NBA" else "chances")
        last = max(last, g.date.max()) if last is not None else g.date.max()
        k = int(np.abs(lp["miss"]).argmax())
        best[league] = d.team[0]
        title = "NBA, points" if league == "NBA" else "Portugal, chance value (about one goal each)"
        rows = [(i + 1, r.team, f"{r.lp:+.1f}" if league == "NBA" else f"{r.lp:+.2f}", f"{r.least_squares:+.1f}" if league == "NBA" else f"{r.least_squares:+.2f}")
                for i, r in enumerate(d.head(5).itertuples())]
        lines += [f"**{title}**", "", *table(["", "Team", "LP rating", "Least squares"], rows), "",
                  f"{lp['pivots']} simplex steps for {len(g)} games. The result that fits worst: {g.away[k]} at {g.home[k]} on {g.date[k]:%B} {g.date[k].day}.", ""]
    put_daily(HERE / "README.md", [f"Through {last:%B} {last.day}.", "", *lines[:-1]])
    return f"the linear program rates the {best['NBA']} and {best['Liga Portugal']} highest"


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, default=lambda v: v.item()))
