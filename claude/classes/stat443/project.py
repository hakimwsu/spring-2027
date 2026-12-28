"""STAT 443 project: how much of a league table is luck? Written by Claude.

    python project.py      a few seconds, from the saved data

Writes results/ and figures/. The daily update calls daily() to refresh the last part of README.md.
"""

import json
import sys
from math import exp, factorial
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CLAUDE = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(CLAUDE)]
from games import LEAGUES, load, put_daily, record, table

DATA, OUT, FIG = HERE / "data", HERE / "results", HERE / "figures"


def save(d, name):
    d.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def results(league):
    """One row per team per game for ten seasons. NBA: win = 1, loss = 0. Portugal: points, 3, 1 or 0."""
    if league == "NBA":
        t = pd.read_csv(CLAUDE / "nba/data/team_games.csv")
        t["x"] = (t.points > t.conceded).astype(float)
    else:
        t = pd.read_csv(CLAUDE / "soccer/data/team_matches.csv")
        t = t[t.season < "2026"].rename(columns={"match": "game"})
        t["x"] = np.select([t.goals > t.conceded, t.goals == t.conceded], [3.0, 1.0], 0.0)
    t = t.sort_values(["season", "team", "date", "game"]).reset_index(drop=True)
    t["n"] = t.groupby(["season", "team"]).cumcount()
    return t


# ---------------------------------------------------------------- 1


def within_season(a):
    return a - a.groupby("season").transform("mean")


def split_variance(t):
    """Law of total variance: spread of final records = spread of true strength + luck.

    A team's average over n games has variance sigma^2 / n around its true strength. Average that over
    teams to get the luck part. What is left of the total is real.
    """
    team = t.groupby(["season", "team"]).x.agg(["mean", "var", "size"])
    seasons = team.index.get_level_values(0).nunique()
    total = (within_season(team["mean"]) ** 2).sum() / (len(team) - seasons)
    luck, one_game = (team["var"] / team["size"]).mean(), team["var"].mean()
    real = total - luck
    k = one_game / real  # after this many games the table is half luck
    halves = {}
    for name, part in (("odd_even", t.n % 2), ("first_second", (t.n >= t.groupby(["season", "team"]).n.transform("size") // 2).astype(int))):
        h = t.assign(part=part).groupby(["season", "team", "part"]).x.mean().unstack().groupby("season").transform(lambda v: v - v.mean())
        halves[name] = h[0].corr(h[1])
    half = team["size"].mean() / 2
    return {"team_seasons": len(team), "games_each": team["size"].mean(), "total_sd": total**0.5, "luck_sd": luck**0.5, "real_sd": real**0.5,
            "luck_share": luck / total, "one_game_variance": one_game, "half_luck_after": k,
            "halves_theory": half / (half + k), "halves_real": halves, "average": t.x.mean()}


def shrink_test(t, early):
    """Predict each team's remaining record from its first few games: as it stands, or pulled toward average.

    Each season is pulled with the k and the average of the other nine, so no season helps to judge itself.
    """
    others = {s: split_variance(t[t.season != s]) for s in t.season.unique()}
    rows = []
    for n in early:
        a = t[t.n < n].groupby(["season", "team"]).x.mean()
        b = t[t.n >= n].groupby(["season", "team"]).x.mean()
        season = a.index.get_level_values("season")
        k, average = (np.array([others[s][key] for s in season]) for key in ("half_luck_after", "average"))
        pulled = (n * a + k * average) / (n + k)
        rows.append({"games": n, "as_it_stands": np.sqrt(((a - b) ** 2).mean()), "pulled_to_average": np.sqrt(((pulled - b) ** 2).mean())})
    return rows


# ---------------------------------------------------------------- 2 and 3


def poisson(k, mean):
    return exp(-mean) * mean**k / factorial(k)


def goal_counts(m):
    """Compare goals per match with a Poisson count of the same mean."""
    from scipy.stats import chi2

    out, columns = {}, {}
    for name, x, top in (("total", m.home_goals + m.away_goals, 7), ("home", m.home_goals, 6), ("away", m.away_goals, 6)):
        seen = np.array([(x == k).sum() for k in range(top)] + [(x >= top).sum()])
        p = np.array([poisson(k, x.mean()) for k in range(top)])
        expected = len(x) * np.append(p, 1 - p.sum())
        stat = ((seen - expected) ** 2 / expected).sum()
        out[name] = {"mean": x.mean(), "variance": x.var(), "chi_square": stat, "degrees": top - 1, "p_value": chi2.sf(stat, top - 1)}
        columns[name] = (seen, expected)
    out["covariance"] = np.cov(m.home_goals, m.away_goals)[0, 1]
    out["correlation"] = m.home_goals.corr(m.away_goals)
    seen, expected = columns["total"]
    save(pd.DataFrame({"goals": [*range(7), "7 or more"], "matches": seen, "poisson": expected}), "goals_per_match")
    return out


def due(m, g):
    """Is a match with no goals yet more likely to see one soon?"""
    m = m.set_index("match")
    first = g.groupby("match").minute.min().reindex(m.index).fillna(np.inf)
    rows = []
    for a in range(0, 90, 15):
        long_enough = m.minutes >= a + 15
        scored = pd.Series(m.index.isin(g.match[g.minute.between(a, a + 15, inclusive="left")]), m.index)
        goalless = long_enough & (first >= a)
        p, q = scored[long_enough].mean(), scored[goalless].mean()
        rows.append({"from_minute": a, "matches": int(long_enough.sum()), "all_matches": p, "goalless_matches": int(goalless.sum()),
                     "goalless": q, "goalless_range": 1.96 * np.sqrt(q * (1 - q) / goalless.sum())})
    return pd.DataFrame(rows)


def study():
    for d in (OUT, FIG):
        d.mkdir(exist_ok=True)
    out = {}
    for league in LEAGUES:
        t = results(league)
        out[league] = split_variance(t)
        out[league]["shrink_test"] = shrink_test(t, (10, 20) if league == "NBA" else (5, 10))
    m, g = pd.read_csv(DATA / "matches.csv"), pd.read_csv(DATA / "goals.csv")
    out["goals"] = {"matches": len(m), "goals": len(g), "minutes_per_match": m.minutes.mean()} | goal_counts(m)
    late = due(m, g)
    save(late, "goalless")
    (OUT / "summary.json").write_text(json.dumps(out, indent=2, default=lambda v: v.item()) + "\n")
    draw(out, late)
    return out


# ---------------------------------------------------------------- charts


def draw(out, late):
    from style import BLUE, GRAY, INK, ORANGE, SOFT, chart, dots, finish

    fig, ax = chart("The table starts as luck and slowly becomes skill", "Share of the spread between teams that is luck, by games played")
    n = np.arange(1, 83)
    for league, color, label, end in (("NBA", BLUE, "NBA", 82), ("Liga Portugal", ORANGE, "Portugal", 34)):
        k = out[league]["half_luck_after"]
        x = n[n <= end]
        ax.plot(x, 100 * k / (k + x), color=color, lw=2)
        last = 100 * out[league]["luck_share"]
        dots(ax, [end], [last], color, 80)
        ax.annotate(f"{label}: {last:.0f}% luck\nafter {end} games", (end, last), (0, 14) if league == "NBA" else (-8, -35), textcoords="offset points",
                    ha="right", fontsize=11, color=INK)
        dots(ax, [k], [50], color, 50)
    ax.axhline(50, color=SOFT, lw=1.2, ls=(0, (6, 4)))
    ax.annotate("Half luck after 6 matches in Portugal,\n12 games in the NBA", (12, 50), (14, 22), textcoords="offset points", fontsize=11, color=SOFT)
    ax.set(xlabel="Games played", ylabel="Luck (%)", xlim=(0, 84), ylim=(0, 100))
    finish(fig, FIG / "1_luck.png")

    d = pd.read_csv(OUT / "goals_per_match.csv")
    fig, ax = chart("Goals per match follow a Poisson count", "3,060 Portuguese league matches, 2016-17 to 2025-26")
    ax.bar(d.goals, d.matches, width=0.7, color=BLUE, label="Real matches")
    dots(ax, d.goals, d.poisson, ORANGE, 90, label="Poisson with the same average")
    ax.set(xlabel="Goals in the match", ylabel="Matches")
    ax.legend(fontsize=11)
    finish(fig, FIG / "2_goals.png")

    fig, ax = chart("A goalless match is not \"due\" a goal", "Chance of a goal in the next 15 minutes, with 95% range for goalless matches", grid="y")
    x = late.from_minute + 7.5
    ax.vlines(x[1:] + 1, 100 * (late.goalless - late.goalless_range)[1:], 100 * (late.goalless + late.goalless_range)[1:], color=ORANGE, lw=2)
    dots(ax, x - 1, 100 * late.all_matches, GRAY, 90, label="All matches")
    dots(ax, x[1:] + 1, 100 * late.goalless[1:], ORANGE, 90, label="Still goalless")
    ax.set(xlabel="Minutes played", ylabel="Chance (%)", ylim=(20, 45), xticks=range(0, 91, 15))
    ax.legend(loc="upper left", fontsize=11)
    finish(fig, FIG / "3_not_due.png")


# ---------------------------------------------------------------- daily


def daily():
    """Refresh the last part of the page with every game so far. Returns one line for the live page."""
    s = json.loads((OUT / "summary.json").read_text())
    lines, said, last = [], [], None
    for league in LEAGUES:
        g = load(league, live=True)
        last = g.date.max() if last is None else max(last, g.date.max())
        win, draw_ = (1, 0) if league == "NBA" else (3, 1)
        sides = pd.concat([pd.DataFrame({"team": g[side], "x": np.select([sign * g.margin > 0, g.margin == 0], [win, draw_], 0),
                                         "won": sign * g.margin > 0, "drew": g.margin == 0}) for side, sign in (("home", 1), ("away", -1))])
        t = sides.groupby("team").agg(games=("x", "size"), points=("x", "sum"), won=("won", "sum"), drew=("drew", "sum"))
        k, average = s[league]["half_luck_after"], sides.x.mean()
        t["now"], t["guess"] = t.points / t.games, (t.points + k * average) / (t.games + k)
        t = t.sort_values("guess", ascending=False)
        luck = k / (k + t.games.mean())
        said.append(f"{luck:.0%} in {'the NBA' if league == 'NBA' else 'Portugal'}")
        pick = pd.concat([t.head(3), t.tail(2)])
        if league == "NBA":
            rows = [(n, record(r.won, r.games - r.won), f"{r.now:.0%}", f"**{r.guess:.0%}**") for n, r in zip(pick.index, pick.itertuples())]
            header = ["NBA", "Record", "Wins now", "Best guess of true strength"]
        else:
            rows = [(n, record(r.won, r.drew, r.games - r.won - r.drew), f"{r.now:.2f}", f"**{r.guess:.2f}**") for n, r in zip(pick.index, pick.itertuples())]
            header = ["Portugal", "Won, drew, lost", "Points per match now", "Best guess of true strength"]
        lines += [*table(header, rows), ""]
    text = f"about {said[0]} and {said[1]} of the spread between teams is still luck"
    put_daily(HERE / "README.md", [f"Through {last:%B} {last.day}, {text}. The best guess pulls each record toward average by that much. Top three and bottom two:", "", *lines[:-1]])
    return text


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, default=lambda v: v.item()))
