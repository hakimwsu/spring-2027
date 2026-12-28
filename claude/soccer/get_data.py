"""Turn 5.6 million Portuguese league match events into four small tables. Written by Claude.

Source: the public pannadata release of Opta match data
(github.com/peteowen1/pannadata, release "opta-latest"). It is about 200 MB and is
downloaded to a temporary folder, not saved in this repo.

Writes to data/
    team_matches.csv    one row per team per match
    player_matches.csv  one row per player per match he appeared in
    players.csv         player numbers and names
    threat_grid.csv     how dangerous each part of the pitch is (see fit_threat)
    scoring_grid.csv    how often a shot from each part of the pitch goes in

You only need this script to rebuild those tables. They are already in the repo.
"""

import json
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
CACHE = Path(tempfile.gettempdir()) / "opta"
RELEASE = "https://github.com/peteowen1/pannadata/releases/download/opta-latest/"
SEASONS = [f"{y}-{y + 1}" for y in range(2016, 2027)]  # the last one is still being played
GRID_SEASONS = [s for s in SEASONS if s < "2025"]  # 2025-26 is scored with a grid it did not shape

PASS, OFF, ON, CARD, LINEUP, SHOTS, GOAL = 1, 18, 19, 17, 34, [13, 14, 15, 16], 16
# Opta marks details of an event with numbered qualifiers.
PASS_FLAGS = {"cross": 2, "free_kick": 5, "corner": 6, "throw_in": 107, "goal_kick": 124, "keeper_throw": 123, "key_pass": 210}
SHOT_FLAGS = {"penalty": 9, "own_goal": 28, "from_free_kick": 26}
NX, NY = 16, 12


def fetch(name, fresh=False):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / name
    if fresh or not path.exists():
        print("Downloading", name)
        urllib.request.urlretrieve(RELEASE + name, path)
    return path


def has(qualifiers, number):
    return qualifiers.astype(object).str.contains(f'"{number}":', regex=False).to_numpy()


def zone(x, y):
    """Pitch square (0 to 191) for coordinates on Opta's 0-100 scale, attacking towards x = 100."""
    col = np.clip((np.asarray(x) * NX / 100).astype(int), 0, NX - 1)
    row = np.clip((np.asarray(y) * NY / 100).astype(int), 0, NY - 1)
    return col * NY + row


def open_play(p):
    return ~(p.free_kick | p.corner | p.throw_in | p.goal_kick | p.keeper_throw)


def fit_threat(passes, shots):
    """Expected threat: the chance that a team with the ball in square i goes on to score.

    A Markov chain. From square i a team shoots with probability s_i and scores with
    probability g_i, or passes, reaching square j with probability T_ij. A lost ball is worth 0.
    So  x = s*g + T x,  which is the linear system  (I - T) x = s*g.
    """
    p, o = passes[open_play(passes)], shots[~(shots.penalty | shots.own_goal | shots.from_free_kick)]
    n = NX * NY
    start, shot = zone(p.x, p.y), zone(o.x, o.y)
    actions = np.bincount(start, minlength=n) + np.bincount(shot, minlength=n)
    goals = np.bincount(shot, weights=o.type_id.eq(GOAL), minlength=n)
    done = p.outcome.eq(1).to_numpy()
    moves = np.zeros((n, n))
    np.add.at(moves, (start[done], zone(p.end_x, p.end_y)[done]), 1)
    threat = np.linalg.solve(np.eye(n) - moves / actions[:, None], goals / actions)
    return threat, goals / np.maximum(np.bincount(shot, minlength=n), 1)


def read_events(seasons, fresh=False):
    columns = ["season", "match_id", "team_id", "player_id", "player_name", "type_id", "minute", "period_id",
               "x", "y", "end_x", "end_y", "outcome", "qualifier_json"]
    path = fetch("events_Primeira_Liga.parquet", fresh)
    passes, shots, other = [], [], []
    for season in seasons:
        e = pd.read_parquet(path, columns=columns, filters=[("season", "=", season)])
        e = e[e.period_id.isin([1, 2]) | e.type_id.eq(LINEUP)]
        for kind, flags, store in ((e.type_id.eq(PASS), PASS_FLAGS, passes), (e.type_id.isin(SHOTS), SHOT_FLAGS, shots)):
            part = e[kind & e.period_id.isin([1, 2])].copy()
            for name, number in flags.items():
                part[name] = has(part.qualifier_json, number)
            store.append(part.drop(columns="qualifier_json"))
        other.append(e[e.type_id.isin([OFF, ON, CARD, LINEUP])])
        print(season, len(passes[-1]), "passes")
    return (pd.concat(x, ignore_index=True) for x in (passes, shots, other))


def read_lineups(other):
    """Who started, each player's line, and minutes played (stoppage time not counted)."""
    rows, broken = [], []
    for r in other[other.type_id.eq(LINEUP)].itertuples():
        q = json.loads(r.qualifier_json)
        if q.get("30") is None:
            broken.append(r.match_id)  # one match has no player list
            continue
        for player, slot, line in zip(q["30"].split(", "), q["131"].split(", "), q["44"].split(", ")):
            rows.append((r.season, r.match_id, r.team_id, player, int(slot) > 0, int(line)))
    t = pd.DataFrame(rows, columns=["season", "match_id", "team_id", "player_id", "started", "line"])
    red = other.type_id.eq(CARD) & (has(other.qualifier_json, 32) | has(other.qualifier_json, 33))
    key = pd.MultiIndex.from_frame(t[["match_id", "player_id"]])

    def minute(kind):
        return other[kind].groupby(["match_id", "player_id"]).minute.min().reindex(key).to_numpy()

    off, on = np.fmin(minute(other.type_id.eq(OFF)), minute(red)), minute(other.type_id.eq(ON))
    first = np.where(t.started, 0, on)
    t["minutes"] = np.nan_to_num(np.clip(np.fmin(off, 90) - np.fmin(first, 90), 0, 90)) * (t.started | ~np.isnan(on))
    t["came_on"] = ~np.isnan(on)
    t["line"] = t.line.map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}).fillna("SUB")
    return t[t.started | t.came_on], set(broken)


def save_grid(values, name):
    grid = pd.DataFrame(values.reshape(NX, NY), columns=[f"y{i}" for i in range(NY)])
    grid.rename_axis("x").to_csv(DATA / f"{name}.csv", float_format="%.5f", lineterminator="\n")


def saved_grids():
    return tuple(pd.read_csv(DATA / f"{name}.csv", index_col="x").to_numpy().ravel() for name in ("threat_grid", "scoring_grid"))


def build(seasons, folder, grids=None, fresh=False):
    """Write the tables for these seasons into folder. Without saved grids, fit and save new ones."""
    folder.mkdir(exist_ok=True)
    passes, shots, other = read_events(seasons, fresh)
    lineups, broken = read_lineups(other)
    passes = passes[~passes.match_id.isin(broken)]
    shots = shots[~shots.match_id.isin(broken) & ~shots.own_goal]

    if grids is None:
        grids = fit_threat(passes[passes.season.isin(GRID_SEASONS)], shots[shots.season.isin(GRID_SEASONS)])
        save_grid(grids[0], "threat_grid")
        save_grid(grids[1], "scoring_grid")
    threat, scoring = grids

    # Opta's "total pass" leaves out crosses, throw-ins and goalkeeper throws.
    passes["counted"] = ~(passes.cross | passes.throw_in | passes.keeper_throw)
    passes["done"] = passes.counted & passes.outcome.eq(1)
    passes["half"] = passes.counted & passes.period_id.eq(1)
    gained = threat[zone(passes.end_x, passes.end_y)] - threat[zone(passes.x, passes.y)]
    passes["threat"] = np.where(passes.outcome.eq(1) & open_play(passes), gained, 0.0)
    shots["chance"] = np.where(shots.penalty, 0.78, scoring[zone(shots.x, shots.y)])

    # Matches, numbered in date order.
    f = pd.read_parquet(fetch("opta_fixtures.parquet", fresh),
                        filters=[("competition", "=", "Primeira_Liga"), ("season", "in", seasons), ("match_status", "=", "Played")])
    f = f[~f.match_id.isin(broken) & f.match_id.isin(passes.match_id)].sort_values(["match_date", "match_id"]).reset_index(drop=True)
    f["match"], f["date"] = f.index + 1, f.match_date.str[:10]
    sides = []
    for us, them, home in (("home", "away", 1), ("away", "home", 0)):
        sides.append(pd.DataFrame({
            "season": f.season, "match": f.match, "date": f.date, "match_id": f.match_id,
            "team_id": f[f"{us}_team_id"], "team": f[f"{us}_team"], "opponent": f[f"{them}_team"], "home": home,
            "goals": f[f"{us}_score"], "conceded": f[f"{them}_score"],
            "goals_half": f[f"{us}_score_ht"], "conceded_half": f[f"{them}_score_ht"],
        }))
    teams = pd.concat(sides)
    side = ["match_id", "team_id"]
    by_team = passes.groupby(side)
    teams = (teams.set_index(side)
             .join(by_team.agg(passes=("counted", "sum"), completed=("done", "sum"), passes_half=("half", "sum"), threat=("threat", "sum")))
             .join(shots.groupby(side).agg(shots=("chance", "size"), chance_value=("chance", "sum"))).reset_index())
    teams[["shots", "chance_value"]] = teams[["shots", "chance_value"]].fillna(0)
    whole = ["goals", "conceded", "goals_half", "conceded_half", "passes", "completed", "passes_half", "shots"]
    teams[whole] = teams[whole].astype(float).astype(int)
    names = teams.drop_duplicates("team_id", keep="last").set_index("team_id").team  # one name per club

    who = passes.groupby(side + ["player_id"]).agg(
        passes=("counted", "sum"), completed=("done", "sum"), key_passes=("key_pass", "sum"), threat=("threat", "sum"))
    players = lineups.set_index(side + ["player_id"]).join(who).fillna({"passes": 0, "completed": 0, "key_passes": 0, "threat": 0}).reset_index()
    players = players.merge(teams[side + ["match"]], on=side)
    label = passes.groupby("player_id").player_name.agg(lambda s: s.value_counts().index[0])
    number = {p: i + 1 for i, p in enumerate(sorted(players.player_id.unique()))}
    pd.DataFrame({"player": number.values(), "name": [label.get(p, "") for p in number], "opta_id": number.keys()}).to_csv(
        folder / "players.csv", index=False, lineterminator="\n")

    players = players.assign(player=players.player_id.map(number), team=players.team_id.map(names), started=players.started.astype(int))
    for c in ("minutes", "passes", "completed", "key_passes"):
        players[c] = players[c].astype(int)
    players[["season", "match", "team", "player", "line", "started", "minutes", "passes", "completed", "key_passes", "threat"]].sort_values(
        ["match", "team", "started", "player"], ascending=[True, True, False, True]).to_csv(
        folder / "player_matches.csv", index=False, float_format="%.4f", lineterminator="\n")
    rename = dict(zip(teams.team, teams.team_id.map(names)))
    teams = teams.assign(team=teams.team.map(rename), opponent=teams.opponent.map(rename))
    teams[["season", "match", "date", "team", "opponent", "home"] + whole + ["threat", "chance_value"]].sort_values(
        ["match", "home"], ascending=[True, False]).to_csv(folder / "team_matches.csv", index=False, float_format="%.4f", lineterminator="\n")
    print(len(f), "matches,", len(players), "player-matches,", len(number), "players; skipped", len(broken))


if __name__ == "__main__":
    build(SEASONS, DATA)
