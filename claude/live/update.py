"""Bring the live page up to date: NBA, Portuguese league, Formula 1 and the class projects. Written by Claude.

    python claude/live/update.py

It downloads the newest data, analyses every new game, saves forecasts before each NBA and Portuguese
game starts and rewrites README.md in this folder. It is safe to run at any time: with nothing new, nothing
changes. If one sport fails, the others still update and the command ends with an error.

What it writes here:
    README.md            the page to read
    nba_games.csv        every NBA game since 25 December 2026, when this project started
    nba_season.csv       every NBA result of 2026-27, for the class projects
    nba_forecasts.csv    forecasts saved before tip-off. A row is never changed once its game has started
    nba_teams.csv        each team's strength, top passer, and record with and without him
    soccer_matches.csv   every Portuguese league match of 2026-27
    soccer_forecasts.csv forecasts saved before kickoff, under the same rule
    soccer_clubs.csv     each club's passing, points and busiest passer
    soccer/              the tables behind those two, in the same format as claude/soccer/data
    nba.png, soccer.png

It also refreshes the last part of each page in claude/classes/.
"""

import importlib.util
import json
import re
import subprocess
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

LIVE = Path(__file__).resolve().parent
CLAUDE = LIVE.parent
sys.path[:0] = [str(CLAUDE), str(CLAUDE / "nba")]
from model import chance, matrix, walk
from stats import effect
from style import BLUE, INK, ORANGE, SOFT, chart, dots, finish

PACIFIC = ZoneInfo("America/Los_Angeles")
START = pd.Timestamp("2026-12-25")  # the project's first commit
NBA_SEASON, SOCCER_SEASON = 2027, "2026-2027"
AHEAD = {"nba": pd.Timedelta(days=2), "soccer": pd.Timedelta(days=4)}  # save forecasts early, in case a daily run is late or missed
OUTCOMES = ["home_win", "draw", "away_win"]
REGULAR = 0.35  # a regular starts at least 35% of his club's games
SHORT = {"Club Foot Estrela": "Estrela da Amadora", "CS Marítimo Funchal": "Marítimo", "GD Estoril Praia": "Estoril",
         "Sporting Braga": "Braga", "Sporting Clube de Portugal": "Sporting", "Vitória SC Guimarães": "Vitória SC"}


def tool(project, name):
    """Load claude/<project>/<name>.py under its own name, because every project has a get_data.py."""
    spec = importlib.util.spec_from_file_location(f"{project}_{name}".replace("/", "_"), CLAUDE / project / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def save(table, name):
    table.to_csv(LIVE / f"{name}.csv", index=False, float_format="%.3f", lineterminator="\n")


def known(name, columns):
    """Keys of the rows already saved, to tell which games are new."""
    path = LIVE / f"{name}.csv"
    return set(map(tuple, pd.read_csv(path, dtype=str)[columns].to_numpy())) if path.exists() else set()


def store_forecasts(name, new, key, start):
    """Add these forecasts to the saved ones. Only pass games that have not started: no other row is ever changed."""
    path = LIVE / f"{name}_forecasts.csv"
    old = pd.read_csv(path, dtype=str) if path.exists() else pd.DataFrame(columns=new.columns)

    def label(d):
        return pd.MultiIndex.from_frame(d[key])

    same = new.merge(old, on=list(new.columns[:-1]))  # unchanged forecasts keep the time they were first saved
    new = new[~label(new).isin(label(same))]
    out = pd.concat([old[~label(old).isin(label(new))], new]).sort_values([start, *key])
    out.to_csv(path, index=False, lineterminator="\n")
    return out


def long_day(d):
    return f"{d:%A}, {d:%B} {d.day}"


def short_day(d):
    return f"{d:%b} {d.day}"


def stack(*parts):
    """Several lines in one table cell, one per team, so nothing breaks in an odd place on a phone."""
    return "<br>".join(map(str, parts))


def one_line(text):
    return text.replace(" ", "&nbsp;")


def chance_cells(names, shares):
    """Two table cells with one line per outcome. The most likely one is bold."""
    bold = ["**{}**" if c == max(shares) else "{}" for c in shares]
    return stack(*(b.format(one_line(n)) for b, n in zip(bold, names))), stack(*(b.format(f"{c:.0%}") for b, c in zip(bold, shares)))


def how_each_did(rows, file, first_column):
    """A folded list of the forecasts that have been scored, newest first."""
    more = ["", f"The {len(rows) - 18} before that are in {file}."] if len(rows) > 18 else []
    return folded("How each forecast did", [*table([first_column, "Forecast"], rows[:18]), *more])


def pick_and_mark(name, share, right):
    return one_line(f"{name} {share:.0%} {'✓' if right else '✗'}")


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]


def folded(title, lines):
    return ["<details>", f"<summary>{title}</summary>", "", *lines, "", "</details>", ""]


def count(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


# ---------------------------------------------------------------- NBA


def nba(now):
    data = tool("nba", "get_data")
    season = data.read_schedule(NBA_SEASON, fresh=True, kinds=(2, 5, 3))
    t, p = data.read_box_scores(season, NBA_SEASON, fresh=True)
    done = season[season.game.isin(t.game)].reset_index(drop=True)
    t["win"] = (t.points > t.conceded).astype(int)

    begin = pd.read_csv(CLAUDE / "nba/results/ratings_2026.csv")
    clubs, typical = list(begin.name[:-3]), begin.points.iloc[-1]
    done["expected"], ratings = walk(done, clubs, begin.points[:-1].to_numpy())
    done["home_chance"] = chance(done.expected, typical)

    forecasts = save_forecasts(season, clubs, ratings, typical, now)
    save(done[["game", "date", "home", "away", "neutral", "home_points", "away_points"]], "nba_season")
    before = known("nba_games", ["game"])
    games = nba_games(done, t, p, forecasts)
    save(games, "nba_games")
    stars = top_passers(t, p, done, data)
    strength = pd.DataFrame({"team": clubs, "strength": ratings[: len(clubs)]})
    record = t.groupby("team").win.agg(won="sum", played="size").reset_index()
    table_ = strength.merge(record, on="team").merge(stars["clubs"], on="team").sort_values("strength", ascending=False)
    save(table_, "nba_teams")
    draw_nba(table_, done.date.max())

    late = season[~season.played & (season.tip_off < now - pd.Timedelta(hours=14))]
    late = pd.concat([late, season[season.played & ~season.game.isin(t.game)]])
    new = games[[(str(g),) not in before for g in games.game]]
    news = f"NBA: {count(len(new), 'new game')}" + (f" (last played {games.date.max():%Y-%m-%d})" if len(games) else "")
    scored = games[games.forecast.eq("saved before tip-off")]
    news += f"; {count(int((forecasts.tip_off > now).sum()), 'forecast')} saved for games to come"
    if len(scored):
        news += f"; forecast right on {int(scored.right.sum())} of {len(scored)}"
    if len(late):
        news += f"; waiting for {count(len(late), 'box score')}"
    return nba_page(season, games, done, forecasts, stars, table_, t, late, now), news


def save_forecasts(season, clubs, ratings, typical, now):
    """Forecast every game that starts in the next two days. Games that have started keep the forecast they had."""
    soon = season[~season.played & (season.tip_off > now) & (season.tip_off <= now + AHEAD["nba"])].sort_values(["tip_off", "game"])
    expected = matrix(soon.reset_index(drop=True), clubs) @ ratings
    out = store_forecasts("nba", pd.DataFrame({
        "game": soon.game.astype(str), "tip_off": soon.tip_off.dt.strftime("%Y-%m-%dT%H:%MZ"), "away": soon.away, "home": soon.home,
        "expected_home_margin": [f"{e:.1f}" for e in expected], "home_chance": [f"{c:.3f}" for c in chance(expected, typical)],
        "saved": now.strftime("%Y-%m-%dT%H:%MZ"),
    }, columns=["game", "tip_off", "away", "home", "expected_home_margin", "home_chance", "saved"]), ["game"], "tip_off")
    return out.assign(game=out.game.astype(int), tip_off=pd.to_datetime(out.tip_off), home_chance=out.home_chance.astype(float),
                      expected_home_margin=out.expected_home_margin.astype(float))


def nba_games(done, t, p, forecasts):
    """One row per game since the project started, with each side's assists and leading passer."""
    g = done[done.date >= START]
    team = t.set_index(["game", "team"]).assists
    lead = p.sort_values(["assists", "minutes"], ascending=False).drop_duplicates(["game", "team"]).set_index(["game", "team"])
    out = g[["game", "date", "away", "home", "away_points", "home_points"]].copy()
    for side in ("away", "home"):
        key = list(zip(g.game, g[side]))
        out[f"{side}_assists"] = team.loc[key].to_numpy()
        out[f"{side}_top_passer"] = lead.name.loc[key].to_numpy()
        out[f"{side}_top_passer_assists"] = lead.assists.loc[key].to_numpy()
    # A forecast saved in time counts. For older games, show what the model says using only the games before.
    early = g[["game"]].merge(forecasts[["game", "expected_home_margin", "home_chance"]], on="game", how="left").set_index(g.index)
    in_time = early.home_chance.notna()
    out["expected_home_margin"] = early.expected_home_margin.where(in_time, g.expected)
    out["home_chance"] = early.home_chance.where(in_time, g.home_chance)
    out["forecast"] = np.where(in_time, "saved before tip-off", "worked out afterwards")
    out["right"] = ((out.home_chance > 0.5) == (out.home_points > out.away_points)).astype(int)
    return out.reset_index(drop=True)


def top_passers(t, p, done, data):
    """Each team's top passer this season, and how the team does with and without him."""
    now_at = p.sort_values("date").groupby("player").team.last()
    here = p[p.player.map(now_at).eq(p.team)]  # leave out players who have moved on
    r = data.find_regulars(t, here)
    top = r[r.top_passer.eq(1)]
    first = here.groupby(["team", "player"]).date.min()
    home = done.set_index("game")
    x = t.merge(top[["team", "player"]], on="team")
    x = x[x.date.to_numpy() >= first.loc[list(zip(x.team, x.player))].to_numpy()]
    x["with_him"] = pd.MultiIndex.from_frame(x[["game", "player"]]).isin(pd.MultiIndex.from_frame(p[["game", "player"]]))
    expected = home.expected.loc[x.game].to_numpy() * np.where(x.team.eq(home.home.loc[x.game].to_numpy()), 1, -1)
    x["surprise"] = x.points - x.conceded - expected
    wins = {k: d.groupby("team").win.agg(won="sum", played="size") for k, d in x.groupby("with_him")}
    club = top[["team", "name", "games", "assists", "assists_per_36", "top_scorer"]].set_index("team")
    club["assists_per_game"] = club.assists / club.games
    on = x[x.with_him].groupby("team").assists.sum()
    club["share_of_team_assists"] = club.assists / on
    for k, label in ((True, "with_him"), (False, "without_him")):
        side = wins.get(k, pd.DataFrame(columns=["won", "played"]))
        club[f"{label}_won"], club[f"{label}_lost"] = side.won, side.played - side.won
    fill = [c for c in club if c.startswith("with")]
    club[fill] = club[fill].fillna(0).astype(int)
    out = x[~x.with_him]
    gap = out.surprise.mean()
    spread = np.sqrt((((out.surprise - gap).groupby(out.team).sum()) ** 2).sum()) / max(len(out), 1)
    club = club.rename(columns={"name": "top_passer", "games": "games_played", "top_scorer": "also_top_scorer"}).drop(columns="assists")
    return {"clubs": club.reset_index(), "missed": len(out), "won": int(out.win.sum()), "gap": gap, "low": gap - 1.96 * spread, "high": gap + 1.96 * spread}


def last_name(name):
    parts = name.split()
    return " ".join(parts[-2:]) if parts[-1] in ("Jr.", "Sr.", "II", "III", "IV") else parts[-1]


def pick(row):
    return (row.home, row.home_chance) if row.home_chance >= 0.5 else (row.away, 1 - row.home_chance)


def final_score(g):
    sides = [(g.away, g.away_points), (g.home, g.home_points)]
    return stack(*(one_line(f"**{n} {s}**" if s == max(g.away_points, g.home_points) else f"{n} {s}") for n, s in sides))


def nba_rows(games):
    return table(["Game", "Assists", "Most assists"], [
        (final_score(g), stack(g.away_assists, g.home_assists),
         stack(f"{last_name(g.away_top_passer)} {g.away_top_passer_assists}", f"{last_name(g.home_top_passer)} {g.home_top_passer_assists}"))
        for g in games.itertuples()])


def nba_page(season, games, done, forecasts, stars, clubs, t, late, now):
    past = json.loads((CLAUDE / "nba/results/summary.json").read_text())
    study = tool("nba", "analyze")
    more = study.more_assists(t.assign(match=t.game)[t.date >= START])
    lines = [f"**{count(len(games), 'game')} since December 25**, when this project started. Every one is in [nba_games.csv](nba_games.csv).", ""]

    coming = forecasts[forecasts.tip_off > now]
    coming = coming[coming.game.isin(season[~season.played].game)]
    if len(coming):
        local = coming.tip_off.dt.tz_convert(PACIFIC)
        day = local.dt.date.min()
        rows = []
        for (r, at) in zip(coming.itertuples(), local):
            if at.date() == day:
                rows.append((one_line(f"{at:%-I:%M %p}"), *chance_cells((r.away, r.home), (1 - r.home_chance, r.home_chance))))
        lines += [f"### Next: {long_day(day)}", "", *table(["Pacific", "Visitors, then home", "Forecast"], rows), "",
                  "Forecasts are saved before tip-off and never changed once a game starts.", ""]
    else:
        later = season[~season.played & (season.tip_off > now)].tip_off
        lines += [f"Next games: {long_day(later.min().tz_convert(PACIFIC))}." if len(later) else "No more games are on the schedule yet.", ""]
    scored = games[games.forecast.str.startswith("saved")]
    if len(scored):
        won = scored.home_points > scored.away_points
        brier = ((scored.home_chance - won) ** 2).mean()
        lines += [f"**Record so far: right on {int(scored.right.sum())} of {len(scored)}.** The Brier score is {brier:.3f}. Lower is better: "
                  f"a coin flip scores 0.250, and this model scored {past['forecast']['test']['brier']:.3f} over four past seasons.", ""]
        lines += how_each_did([(final_score(g), pick_and_mark(*pick(g), g.right)) for g in scored.iloc[::-1].itertuples()], "nba_games.csv", "Game")

    if len(games):
        days = [(d, g) for d, g in games.groupby("date")][::-1]
        lines += [f"### Results: {long_day(days[0][0])}", "", *nba_rows(days[0][1]), ""]
        for d, g in days[1:7]:
            lines += folded(f"{long_day(d)}: {count(len(g), 'game')}", nba_rows(g))
    if len(late):
        lines += ["Still waiting for: " + ", ".join(f"{g.away} at {g.home} ({short_day(g.date)})" for g in late.itertuples()) + ".", ""]

    old, level = past["missing"]["effects"]["margin"], len(games) - more["games"]
    lines += ["### What the passing says", "",
              f"- **More assists, more wins.** Since December 25 the side with more assists has won {more['won']} of {count(more['games'], 'game')}"
              + (f", with {level} more level on assists" if level else "")
              + f". Over ten seasons it won {past['winning']['side_with_more_assists']['share']:.0%}."]
    if stars["missed"]:
        clear = "" if stars["low"] * stars["high"] > 0 else " That is too few games to be sure."
        lines.append(f"- **Missing the top passer.** This season teams are {stars['won']}–{stars['missed'] - stars['won']} without him and finish "
                     f"{abs(stars['gap']):.1f} points {'below' if stars['gap'] < 0 else 'above'} the forecast on average "
                     f"(95% range {stars['low']:+.1f} to {stars['high']:+.1f}).{clear} Over ten seasons the cost was {-old['top']:.1f} points. [Full study](../nba/REPORT.md)")
    rows = [(c.team, c.top_passer, f"{c.assists_per_game:.1f}", f"{c.share_of_team_assists:.0%}", f"{c.with_him_won}–{c.with_him_lost}",
             f"{c.without_him_won}–{c.without_him_lost}" if c.without_him_won + c.without_him_lost else "") for c in clubs.sort_values("assists_per_36", ascending=False).itertuples()]
    lines += ["", *folded("Top passer on every team", table(["Team", "Top passer", "Assists a game", "Share of team's assists", "With him", "Without"], rows)),
              "![Strength of every NBA team](nba.png)"]
    return lines


def draw_nba(clubs, last):
    c = clubs.sort_values("strength").reset_index(drop=True)
    fig, ax = chart(f"The {c.team.iloc[-1]} are the strongest team right now", f"Points better or worse than an average team, through {short_day(last)}", (7.2, 9.4), "x")
    ax.texts[0].set_y(1.014)  # a tall chart needs the second line closer to the axes
    ax.axvline(0, color=SOFT, lw=1)
    ax.hlines(c.index, 0, c.strength, color=BLUE, lw=2, alpha=0.35)
    dots(ax, c.strength, c.index, BLUE, 70)
    ax.set(yticks=c.index, ylim=(-0.8, len(c) - 0.2), xlabel="Points per game")
    ax.set_yticklabels(c.team, color=INK)
    finish(fig, LIVE / "nba.png")


# ---------------------------------------------------------------- Portuguese league


def short(club):
    return SHORT.get(club) or re.sub(r"\b(FC|SC|CD|AC|SL)\b", "", club).strip()


def brief(club):
    """Estrela for Estrela da Amadora, so that a phone can keep a club and its score on one line."""
    return re.sub(" d[ae] .*", "", club)


def scoreline(m):
    return [one_line(f"{brief(club)} **{goals}**") for club, goals in ((m.home, m.home_goals), (m.away, m.away_goals))]


def surname(name):
    """Kiwior for J. Kiwior, van Breemen for F. van Breemen. Names such as Zé Vitor stay whole."""
    parts = name.split()
    first = next((i for i, part in enumerate(parts) if i and part.islower()), len(parts) - 1)
    return name if parts[0] == "Zé" else " ".join(parts[first:])


def soccer(now):
    data, study = tool("soccer", "get_data"), tool("soccer", "analyze")
    data.build([SOCCER_SEASON], LIVE / "soccer", data.saved_grids(), fresh=True)
    t, p = study.load(LIVE / "soccer")
    before = known("soccer_matches", ["date", "home", "away"])
    f = pd.read_parquet(data.fetch("opta_fixtures.parquet"), filters=[("competition", "=", "Primeira_Liga"), ("season", "=", SOCCER_SEASON)])
    f["date"] = pd.to_datetime(f.match_date.str[:10])
    seen = {(d, h) for d, h in zip(t.date, t.team)}
    todo = f[[(d, h) not in seen for d, h in zip(f.date, f.home_team)]].sort_values("date")

    model = tool("soccer", "goals")
    played = model.pairs(t)
    begin = json.loads((CLAUDE / "soccer/results/ratings_2025-26.json").read_text())
    rate, names, ratings = model.walk(played, begin)
    forecasts = soccer_forecasts(todo, names, ratings, model, now)
    matches = soccer_matches(t, p, model.chances(*rate), model.result(played), forecasts)
    save(matches, "soccer_matches")
    s = study.season_totals(t, p)
    s = s[s.started.ge(REGULAR * s.club.map(t.groupby("club").size())) & s.line.ne("GK")]
    top, danger = study.top_of(s, "passes_per_90"), study.top_of(s, "threat_per_90")
    clubs = soccer_clubs(t, p, top, danger)
    save(clubs, "soccer_clubs")
    draw_soccer(clubs, t.date.max())

    today = pd.Timestamp(now.astimezone(ZoneInfo("Europe/Lisbon")).date())
    late = todo[todo.date < today]
    new = matches[[tuple(k) not in before for k in matches[["date", "home", "away"]].astype(str).to_numpy()]]
    news = f"Portuguese league: {count(len(new), 'new match', 'new matches')}"
    if 0 < len(new) <= 12:
        news += " (" + "; ".join(f"{m.home} {m.home_goals}–{m.away_goals} {m.away}, {m.date:%Y-%m-%d}" for m in new.itertuples()) + ")"
    news += f"; {len(matches)} this season; {count(int((forecasts.kickoff > now).sum()), 'forecast')} saved for matches to come"
    scored = matches[matches.forecast.eq("saved before kickoff")]
    if len(scored):
        news += f"; forecast right on {int(scored.right.sum())} of {len(scored)}"
    if len(late):
        news += f"; waiting for {count(len(late), 'match', 'matches')}"
    return soccer_page(study, t, matches, top, danger, clubs, todo, forecasts, model, now), news


def kickoffs(f):
    """Kickoff times in UTC. Opta gives local time, and Santa Clara play in the Azores, an hour behind Lisbon.

    Without a time, count the match as started when its day begins, so a forecast can never be late.
    """
    local = pd.to_datetime(f.local_date.fillna(f.match_date.str[:10]) + " " + f.local_time.fillna("00:00:00"))
    zones = np.where(f.home_team.eq("CD Santa Clara"), "Atlantic/Azores", "Europe/Lisbon")
    return pd.Series([d.tz_localize(z).tz_convert("UTC") for d, z in zip(local, zones)], f.index, dtype="datetime64[ns, UTC]")


def soccer_forecasts(todo, names, ratings, model, now):
    """Forecast every match of the next four days. Matches that have started keep the forecast they had."""
    soon = todo.assign(kickoff=kickoffs(todo))
    soon = soon[(soon.kickoff > now) & (soon.kickoff <= now + AHEAD["soccer"])].rename(columns={"home_team": "home", "away_team": "away"})
    home, away = model.expected_goals(soon, names, ratings)
    p = model.chances(home, away)
    out = store_forecasts("soccer", pd.DataFrame({
        "kickoff": soon.kickoff.dt.strftime("%Y-%m-%dT%H:%MZ"), "home": soon.home.map(short), "away": soon.away.map(short),
        "expected_home_goals": [f"{g:.2f}" for g in home], "expected_away_goals": [f"{g:.2f}" for g in away],
        "home_win": [f"{c:.3f}" for c in p[:, 0]], "draw": [f"{c:.3f}" for c in p[:, 1]], "away_win": [f"{c:.3f}" for c in p[:, 2]],
        "saved": now.strftime("%Y-%m-%dT%H:%MZ"),
    }, columns=["kickoff", "home", "away", "expected_home_goals", "expected_away_goals", *OUTCOMES, "saved"]), ["home", "away"], "kickoff")
    return out.assign(kickoff=pd.to_datetime(out.kickoff), **{c: out[c].astype(float) for c in OUTCOMES})


def soccer_matches(t, p, afterwards, happened, forecasts):
    """One row per match: score, passes, who had the most of the ball and the danger, and the forecast."""
    out = t[t.home.eq(1)].set_index("match")
    away = t[t.home.eq(0)].set_index("match")
    busy = p.sort_values(["passes", "minutes"], ascending=False).drop_duplicates(["match", "team"]).set_index(["match", "team"])
    risky = p.sort_values(["threat", "minutes"], ascending=False).drop_duplicates(["match", "team"]).set_index(["match", "team"])
    m = pd.DataFrame({"date": out.date, "home": out.team.map(short), "away": out.opponent.map(short), "home_goals": out.goals, "away_goals": out.conceded,
                      "home_passes": out.passes, "away_passes": away.passes, "home_pass_share": out.pass_share,
                      "home_chance_value": out.chance_value, "away_chance_value": away.chance_value})
    for side, d in (("home", out), ("away", away)):
        key = list(zip(d.index, d.team))
        m[f"{side}_busiest"] = busy.name.loc[key].to_numpy()
        m[f"{side}_busiest_passes"] = busy.passes.loc[key].to_numpy()
        m[f"{side}_busiest_share"] = 100 * m[f"{side}_busiest_passes"] / m[f"{side}_passes"]
        m[f"{side}_most_dangerous"] = risky.name.loc[key].to_numpy()
    m = m.reset_index(drop=True)
    # A forecast saved in time counts. For older matches, show what the model says using only the matches before.
    early = m[["home", "away"]].merge(forecasts[["home", "away", *OUTCOMES]], on=["home", "away"], how="left")[OUTCOMES].to_numpy()
    in_time = ~np.isnan(early[:, 0])
    m[OUTCOMES] = np.where(in_time[:, None], early, afterwards)
    m["forecast"] = np.where(in_time, "saved before kickoff", "worked out afterwards")
    m["right"] = (m[OUTCOMES].to_numpy().argmax(axis=1) == happened).astype(int)
    return m


def soccer_clubs(t, p, top, danger):
    c = t.groupby("team").agg(matches=("points", "size"), points=("points", "sum"), pass_share=("pass_share", "mean"), goal_difference=("goal_difference", "sum"))
    top, danger = top.set_index("team"), danger.set_index("team")
    c["busiest"], c["passes_per_90"], c["share_of_passes"], c["share_of_danger"] = top.name, top.passes_per_90, top.passes_share, top.threat_share
    c["most_dangerous"], c["his_share_of_danger"] = danger.name, danger.threat_share
    starts = p[p.started.eq(1)]
    x = t.merge(top.player.rename("player").reset_index(), on="team")
    x = x[x.match.to_numpy() >= starts.groupby(["team", "player"]).match.min().loc[list(zip(x.team, x.player))].to_numpy()]
    x["with_him"] = pd.MultiIndex.from_frame(x[["match", "player"]]).isin(pd.MultiIndex.from_frame(starts[["match", "player"]]))
    for flag, label in ((True, "with_him"), (False, "without_him")):
        d = x[x.with_him.eq(flag)].groupby("team").points.agg(["size", "sum"])
        c[f"{label}_matches"], c[f"{label}_points"] = d["size"], d["sum"]
    fill = [k for k in c if k.startswith("with")]
    c[fill] = c[fill].fillna(0).astype(int)
    c.index = c.index.map(short)
    return c.rename_axis("club").reset_index().sort_values(["points", "goal_difference"], ascending=False)


def soccer_page(study, t, matches, top, danger, clubs, todo, forecasts, model, now):
    past = json.loads((CLAUDE / "soccer/results/summary.json").read_text())
    old, ten = past["passing_winning"], past["shares"]["ten_seasons"]
    between = study.between_clubs(t)[1]
    within = effect(t, "goal_difference", "pass_share")
    lead = effect(t, "pass_share_second", "lead_half", ["pass_share_half"])
    both = int(top.set_index("club").player.eq(danger.set_index("club").player).sum())
    more = t[t.pass_share > 50]
    won, drew = int(more.points.eq(3).sum()), int(more.points.eq(1).sum())

    lines = [f"**Every match of 2026-27: {len(matches)} so far**, through {long_day(t.date.max())}. All of them are in [soccer_matches.csv](soccer_matches.csv).", ""]
    started = kickoffs(todo) <= now
    waiting, coming = todo[started], todo[~started]
    ahead = coming[["home_team", "away_team"]].apply(lambda c: c.map(short)).merge(forecasts, left_on=["home_team", "away_team"], right_on=["home", "away"])
    if len(coming) and not len(ahead):
        first = coming[coming.date.eq(coming.date.min())]
        lines += [f"Next, {short_day(first.date.iloc[0])}: " + ", ".join(f"{short(f.home_team)} v {short(f.away_team)}" for f in first.itertuples()) + ".", ""]
    if len(ahead):
        ahead = ahead.sort_values(["kickoff", "home"])
        rows = []
        for r, at in zip(ahead.itertuples(), ahead.kickoff.dt.tz_convert(PACIFIC)):
            rows.append((stack(one_line(short_day(at)), one_line(f"{at:%-I:%M %p}")), *chance_cells((r.home, "Draw", r.away), (r.home_win, r.draw, r.away_win))))
        lines += ["### Next matches", "", *table(["Pacific", "Home win, draw or away win", "Forecast"], rows), "",
                  "Forecasts are saved before kickoff and never changed once a match starts.", ""]
    scored = matches[matches.forecast.str.startswith("saved")]
    if len(scored):
        test = json.loads((CLAUDE / "soccer/results/forecast.json").read_text())["test"]
        missed = model.brier(scored[OUTCOMES].to_numpy(), model.result(scored)).mean()
        lines += [f"**Record so far: right on {int(scored.right.sum())} of {len(scored)}.** The Brier score is {missed:.3f}. Lower is better: always giving "
                  f"the league's usual shares scores {test['usual']['brier']:.3f}, and this model scored {test['forecast']['brier']:.3f} over five past seasons.", ""]
        rows = []
        for m in scored.iloc[::-1].itertuples():
            share, name = max((m.home_win, brief(m.home)), (m.draw, "Draw"), (m.away_win, brief(m.away)))
            rows.append((stack(*scoreline(m)), pick_and_mark(name, share, m.right)))
        lines += how_each_did(rows, "soccer_matches.csv", "Match")
    lines += ["### Latest matches", ""]
    rows = [(stack(short_day(m.date), *scoreline(m)), stack("&nbsp;", m.home_passes, m.away_passes),
             stack("&nbsp;", *(one_line(f"{surname(name)} {n}") for name, n in ((m.home_busiest, m.home_busiest_passes), (m.away_busiest, m.away_busiest_passes)))))
            for m in matches.iloc[::-1].head(9).itertuples()]
    lines += [*table(["Match", "Passes", "Busiest passer"], rows), ""]
    if len(waiting):
        lines += ["Still waiting for: " + ", ".join(f"{short(f.home_team)} v {short(f.away_team)} ({short_day(f.date)})" for f in waiting.itertuples()) + ".", ""]
    slope = "goals_per_match_per_point_of_share"
    pairs = [(old["between_clubs"][slope], between[slope]), (old["within_club_goal_difference"]["effect"], within["effect"]),
             (old["goal_lead_on_later_pass_share"]["effect"], lead["effect"])]
    verdict = "So far, yes." if all(x * y > 0 for x, y in pairs) else "Not fully: at least one number below has changed sign."
    lines += ["### Does this season look like the last ten?", "", verdict, "",
              *table(["", "Ten seasons", "2026-27"], [
                  ("1% more of the passes, one club against another", f"{pairs[0][0]:+.2f} goals", f"{pairs[0][1]:+.2f} goals"),
                  ("1% more of the passes, same club on another day", f"{pairs[1][0]:+.2f} goals", f"{pairs[1][1]:+.2f} goals"),
                  ("Each goal of half-time lead, on second-half pass share", f"{pairs[2][0]:+.1f}%", f"{pairs[2][1]:+.1f}%"),
                  ("Busiest passer's share of his team's passes", f"{ten['top_passer_share_of_passes']:.0%}", f"{top.passes_share.mean():.0%}"),
                  ("His share of its passing danger", f"{ten['top_passer_share_of_threat']:.0%}", f"{top.threat_share.mean():.0%}"),
                  ("Clubs where he is also the most dangerous passer", f"{ten['same_player_leads_both']} of {ten['clubs']}", f"{both} of {len(top)}"),
              ]), "",
              f"The side with more passes has won {won}, drawn {drew} and lost {len(more) - won - drew}. [Full study](../soccer/REPORT.md)", ""]

    def per_match(points, matches):
        return f"{points / matches:.1f} ({matches})" if matches else ""

    rows = [(c.club, c.busiest, f"{c.passes_per_90:.0f}", f"{c.share_of_passes:.0%}", f"{c.share_of_danger:.0%}",
             per_match(c.with_him_points, c.with_him_matches), per_match(c.without_him_points, c.without_him_matches)) for c in clubs.itertuples()]
    lines += [*folded("Busiest passer at every club", [
        *table(["Club", "Busiest passer", "Passes per 90", "Share of passes", "Share of danger", "Points a match with him", "Without"], rows), "",
        "In league order. Shares are for the minutes he played. Matches in brackets."]), "![Passing and points in 2026-27](soccer.png)"]
    return lines


def draw_soccer(clubs, last):
    c = clubs.assign(per_match=clubs.points / clubs.matches).sort_values("pass_share").reset_index(drop=True)
    link = c.pass_share.corr(c.per_match)
    title = "Clubs that keep the ball take more points" if link > 0.4 else "Keeping the ball is not bringing more points this season"
    fig, (left, right) = plt.subplots(1, 2, figsize=(8.4, 6.4), sharey=True)
    for ax, column, color, label in ((left, "pass_share", BLUE, "Share of the passes (%)"), (right, "per_match", ORANGE, "Points per match")):
        ax.grid(axis="x")
        dots(ax, c[column], c.index, color, 70)
        ax.set_xlabel(label)
    left.axvline(50, color=SOFT, lw=1)
    left.set(yticks=c.index, ylim=(-0.7, len(c) - 0.3))
    left.set_yticklabels(c.club, color=INK)
    right.set_xlim(0, 3.1)
    fig.suptitle(title, x=0.02, ha="left", fontsize=14, fontweight="bold")
    fig.text(0.02, 0.925, f"2026-27 through {short_day(last)}, clubs in order of passing", fontsize=10.5, color=SOFT)
    fig.tight_layout(rect=(0, 0, 1, 0.965))
    fig.savefig(LIVE / "soccer.png", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- Formula 1


def f1(now):
    folder = CLAUDE / "f1"
    run = subprocess.run([sys.executable, "season_2027.py", "update"], cwd=folder, capture_output=True, text=True)
    if run.returncode:
        raise RuntimeError(run.stderr[-2000:])
    plan = pd.read_csv(folder / "results/forecast_2027.csv", parse_dates=["date"])
    today = pd.Timestamp(now.astimezone(PACIFIC).date())
    path = folder / "results/season_2027.csv"
    lines, news = [], "F1: no 2027 races yet"
    if path.exists():
        s = pd.read_csv(path)
        rows = []
        for r in s.itertuples():
            if pd.isna(getattr(r, "two_stop", np.nan)):
                rows.append((r.race, "", "not scored"))
            else:
                said = "no forecast" if pd.isna(r.chance_two_stop) else f"{r.chance_two_stop:.0%}"
                rows.append((r.race, said, f"{r.mean_stops:.1f}"))
        lines += [*table(["Race", "Forecast chance of two stops", "Average stops"], rows), ""]
        news = f"F1: {count(len(s), 'race')} in"
        if "brier" in s and s.brier.notna().any():
            lines += [f"Brier score so far: **{s.brier.mean():.3f}** over {count(int(s.brier.notna().sum()), 'race')} (lower is better, a coin flip scores 0.250).", ""]
            news += f", Brier score {s.brier.mean():.3f}"
    ahead = plan[plan.date >= today]
    if len(ahead):
        r = ahead.iloc[0]
        opener = "The 2027 season opens with" if not path.exists() else "Next is"
        said = f"The forecast puts the chance of a mostly two-stop race at **{r.chance_two_stop:.0%}**." if pd.notna(r.chance_two_stop) else f"There is no forecast for it: {r.note}."
        lines.append(f"{opener} the {r.race} Grand Prix on {long_day(r.date)}. {said} "
                     "All the forecasts were [saved in December](../f1/results/forecast_2027.csv), before the season. [Full study](../f1/REPORT.md)")
    return lines, news


# ---------------------------------------------------------------- class projects


def class_projects(now):
    """Refresh the daily part of every class page, using the results saved above."""
    today = [
        ("math448", "MATH 448", "Numerical Analysis", tool("classes/math448", "project").daily(tool("nba", "get_data"))),
        ("math453", "MATH 453", "Graph Theory", tool("classes/math453", "project").daily()),
        ("math464", "MATH 464", "Linear Optimization", tool("classes/math464", "project").daily()),
        ("stat443", "STAT 443", "Applied Probability", tool("classes/stat443", "project").daily()),
        ("stat512", "STAT 512", "Design and ANOVA", tool("classes/stat512", "project").daily()),
        ("stat530", "STAT 530", "Regression", tool("classes/stat530", "project").daily()),
    ]
    rows = [(f"[{code}](../classes/{folder}/README.md)<br>{title}", line[0].upper() + line[1:]) for folder, code, title, line in today]
    return table(["Class", "Today"], rows), "Class projects: refreshed"


# ---------------------------------------------------------------- the page

ABOUT = """## How this page works

`update.py` runs once a day. It adds every finished game, then saves forecasts for the NBA games of the next two days and the Portuguese matches of the next four.

- **NBA forecast:** every team gets a strength rating, fitted by least squares to the winning margins so far. Home court and a game the night before also count. It does not know about injuries. [How it was tested](../nba/REPORT.md)
- **Soccer forecast:** every club gets an attack and a defence rating from its goals and chances so far. They give each side's expected goals, and from those the chance of each result. It does not know about injuries either. [How it was tested](../soccer/REPORT.md)
- **Assists stand in for passes in the NBA**, because box scores do not count passes. "Top passer" means the most assists in that game, or per 36 minutes over the season.
- **Soccer passes** leave out crosses, throw-ins and goalkeeper throws, as Opta does. "Danger" is how much a player's passes raise the chance of scoring.
- **Late data:** a game posted late is picked up the next day.
- **Proof:** each forecast is stored with the time it was saved, in [nba_forecasts.csv](nba_forecasts.csv) and [soccer_forecasts.csv](soccer_forecasts.csv). The History button on GitHub shows that it was there before the game.

**Sources.** NBA data: [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (sportsdataverse.org), CC BY 4.0, from ESPN box scores. Soccer: Opta events from [pannadata](https://github.com/peteowen1/pannadata). F1: timing from [TracingInsights](https://github.com/TracingInsights).

Written by Claude."""


def main():
    now = pd.Timestamp(datetime.now(timezone.utc))
    path = LIVE / "README.md"
    old = path.read_text() if path.exists() else ""
    parts, failed = [], []
    for name, job in (("NBA", nba), ("Portuguese league", soccer), ("Formula 1", f1), ("Class projects", class_projects)):
        try:
            lines, news = job(now)
            parts.append("\n".join([f"## {name}", "", *lines]))
            print(news)
        except Exception:
            traceback.print_exc()
            failed.append(name)
            kept = re.search(rf"^## {name}\n.*?(?=^## )", old, re.S | re.M)  # keep yesterday's section
            parts.append(kept.group(0).strip() if kept else f"## {name}\n\nNo data yet.")
    body = "\n\n".join(parts + [ABOUT]) + "\n"
    if body not in old:
        at = now.tz_convert(PACIFIC)
        path.write_text(f"# Live results\n\nUpdated {long_day(at)}, {at.year}, {at:%-I:%M %p} Pacific.\n\n{body}")
        print("Page updated.")
    else:
        print("Nothing new, page unchanged.")
    if failed:
        sys.exit("FAILED: " + ", ".join(failed))


if __name__ == "__main__":
    main()
