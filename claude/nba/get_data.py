"""Download ESPN's NBA box scores and boil them down to three small tables. Written by Claude.

    python get_data.py

Source: the sportsdataverse-data releases (https://github.com/sportsdataverse/sportsdataverse-data),
which collect ESPN's box scores every day. Ten seasons are about 10 MB.

Data: SportsDataverse (sportsdataverse.org), CC BY 4.0.

Writes to data/:
    games.csv        one row per regular-season game, for the forecast
    team_games.csv   one row per team per game, for the passing questions
    regulars.csv     one row per regular per season, with the top passer and top scorer marked
    sources.csv      fingerprint of every file used, because the source replaces files when it rebuilds them

A season is named by the year it ends: 2026 means 2025-26. Playoffs and the NBA Cup final are left out.
"""

import hashlib
import tempfile
import urllib.request
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
CACHE = Path(tempfile.gettempdir()) / "nba"
RELEASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
FILES = {
    "players": "espn_nba_player_boxscores/player_box_{}.parquet",
    "teams": "espn_nba_team_boxscores/team_box_{}.parquet",
    "schedule": "espn_nba_schedules/nba_schedule_{}.parquet",
    "plays": "espn_nba_pbp/play_by_play_{}.parquet",
}
SEASONS = range(2017, 2027)
CLUBS = range(1, 31)  # ESPN's numbers for the 30 clubs. All-Star teams have other numbers.
START_SHARE = 0.35  # a "regular" starts at least 35% of his club's games, the same bar as in soccer


def fetch(kind, year, fresh=False, columns=None):
    CACHE.mkdir(exist_ok=True)
    name = FILES[kind].format(year)
    path = CACHE / name.split("/")[-1]
    if fresh or not path.exists():
        part = path.with_suffix(".part")
        urllib.request.urlretrieve(RELEASE + name, part)
        part.replace(path)
    return pd.read_parquet(path, columns=columns)


def read_schedule(year, fresh=False, kinds=(2,)):
    """One row per game, played or still to come. ESPN's kinds: 2 regular season, 5 play-in, 3 playoffs."""
    s = fetch("schedule", year, fresh)
    s = s[s.season_type.isin(kinds) & s.home_id.astype(int).isin(CLUBS) & s.away_id.astype(int).isin(CLUBS)]
    tip = pd.to_datetime(s.date, utc=True)
    day = tip.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    bubble = day.between("2020-07-30", "2020-08-14")  # every game was in Orlando
    g = pd.DataFrame({
        "season": year, "game": s.game_id.astype(int), "date": day, "tip_off": tip,
        "home": s.home_short_display_name, "away": s.away_short_display_name,
        "neutral": (s.neutral_site.astype(bool) | bubble).astype(int), "played": s.status_type_completed.astype(bool),
        "status": s.status_type_name, "home_points": s.home_score.astype(int), "away_points": s.away_score.astype(int),
        "cup_final": s.notes_headline.fillna("").str.contains("Championship") & day.dt.month.eq(12),
    })
    g = g[~g.status.isin(["STATUS_POSTPONED", "STATUS_CANCELED"])].sort_values(["date", "game"]).reset_index(drop=True)
    # Tired legs: did each side also play the day before?
    busy = {(d + pd.Timedelta(days=1), c) for side in ("home", "away") for d, c in zip(g.date, g[side])}
    for side in ("home", "away"):
        g[f"{side}_tired"] = [int((d, c) in busy) for d, c in zip(g.date, g[side])]
    return g[~g.cup_final].drop(columns="cup_final").reset_index(drop=True)


def read_box_scores(schedule, year, fresh=False):
    """Team rows and player rows for every finished game with a full box score."""
    done = schedule[schedule.played].set_index("game")
    t = fetch("teams", year, fresh)
    t = t.assign(game=t.game_id.astype(int), team=t.team_short_display_name)
    t = t[t.game.isin(done.index)]
    t = t[t.groupby("game").team.transform("nunique").eq(2)]
    home = t.team_home_away.eq("home").to_numpy()
    g = done.loc[t.game]
    t = pd.DataFrame({
        "season": year, "game": t.game.to_numpy(), "date": g.date.to_numpy(), "team": t.team.to_numpy(),
        "opponent": g.away.where(home, g.home).to_numpy(), "home": (home & g.neutral.eq(0).to_numpy()).astype(int),
        "points": t.team_score.astype(int).to_numpy(), "conceded": t.opponent_team_score.astype(int).to_numpy(),
        "assists": t.assists.astype(int).to_numpy(), "baskets": t.field_goals_made.astype(int).to_numpy(),
        "tired": g.home_tired.where(home, g.away_tired).to_numpy(), "rival_tired": g.away_tired.where(home, g.home_tired).to_numpy(),
    }).sort_values(["date", "game", "team"]).reset_index(drop=True)

    p = fetch("players", year, fresh)
    p = p.assign(game=p.game_id.astype(int), team=p.team_short_display_name, minutes=p.minutes.fillna(0))
    p = p[p.game.isin(t.game) & p.minutes.gt(0)]
    p = pd.DataFrame({
        "season": year, "game": p.game, "team": p.team, "player": p.athlete_id.astype(int), "name": p.athlete_display_name,
        "started": p.starter.astype(int), "minutes": p.minutes, "assists": p.assists.astype(int), "points": p.points.astype(int),
    }).merge(t[["game", "team", "date"]], on=["game", "team"])
    return t, p


def find_regulars(t, p):
    """Players who start often enough, with each club's top passer and top scorer per 36 minutes marked."""
    who = ["season", "team"]
    r = p.groupby(who + ["player", "name"]).agg(
        games=("minutes", "size"), starts=("started", "sum"), minutes=("minutes", "sum"),
        assists=("assists", "sum"), points=("points", "sum")).reset_index()
    r = r.join(t.groupby(who).size().rename("club_games"), on=who)
    r = r[r.starts >= START_SHARE * r.club_games].reset_index(drop=True)
    for stat, label in (("assists", "top_passer"), ("points", "top_scorer")):
        r[f"{stat}_per_36"] = 36 * r[stat] / r.minutes
        r[label] = r.groupby(who)[f"{stat}_per_36"].rank(ascending=False, method="first").eq(1).astype(int)
    return r


def add_missing(t, p, r):
    """For every team and game, count the regulars who sat out.

    A game only counts as missed between his first and last appearance for the club that season.
    Before he arrived or after he left goes in its own column, not_there.
    """
    who = ["season", "team", "player"]
    span = p.groupby(who).date.agg(["min", "max"])
    x = t[["season", "game", "date", "team"]].merge(r[who + ["games", "minutes", "top_passer", "top_scorer"]], on=["season", "team"]).join(span, on=who)
    x["absent"] = ~pd.MultiIndex.from_frame(x[["game", "player"]]).isin(pd.MultiIndex.from_frame(p[["game", "player"]]))
    inside = x.date.between(x["min"], x["max"])
    x["missed"] = x.absent & inside
    x["passer_missing"] = x.missed & x.top_passer.eq(1)
    x["scorer_missing"] = x.missed & x.top_scorer.eq(1)
    x["others_missing"] = x.missed & x.top_passer.eq(0) & x.top_scorer.eq(0)
    x["not_there"] = x.absent & ~inside
    x["minutes_missing"] = x.missed * x.minutes / x.games
    columns = ["passer_missing", "scorer_missing", "others_missing", "not_there", "minutes_missing"]
    return t.join(x.groupby(["game", "team"])[columns].sum(), on=["game", "team"]).fillna(dict.fromkeys(columns, 0)).astype(
        dict.fromkeys(columns[:4], int))


def main():
    DATA.mkdir(exist_ok=True)
    games, teams, regulars = [], [], []
    for year in SEASONS:
        s = read_schedule(year)
        t, p = read_box_scores(s, year)
        r = find_regulars(t, p)
        games.append(s[s.game.isin(t.game)])
        teams.append(add_missing(t, p, r))
        regulars.append(r)
        print(year, len(games[-1]), "games,", t.team.nunique(), "clubs,", len(r), "regulars")
    keep = ["season", "game", "date", "home", "away", "neutral", "home_tired", "away_tired", "home_points", "away_points"]
    for table, name in ((pd.concat(games)[keep], "games"), (pd.concat(teams), "team_games"), (pd.concat(regulars), "regulars")):
        table.to_csv(DATA / f"{name}.csv", index=False, float_format="%.2f", lineterminator="\n")
    files = [CACHE / f.format(year).split("/")[-1] for year in SEASONS for f in (FILES["players"], FILES["teams"], FILES["schedule"])]
    pd.DataFrame({"file": [f.name for f in files], "sha256": [hashlib.sha256(f.read_bytes()).hexdigest() for f in files]}).to_csv(
        DATA / "sources.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    main()
