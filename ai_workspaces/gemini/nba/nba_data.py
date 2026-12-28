"""Build the Gemini NBA sample from ESPN team boxes distributed by sportsdataverse.

Use --source-dir DIR for offline team_box_2023.csv through team_box_2027.csv,
or --fetch to read those releases over HTTPS. Outputs default to data/ beside
this script. games.csv has one row per regular-season game, by season ending
year and Eastern game date. Rest counts full calendar days off since the team's
previous game this season, including Cup finals. Blank means a season opener.
sources.csv tracks original byte hashes, coverage, excluded games and score
checks. The live release can change even when the date cutoff stays fixed.
"""

import argparse
import csv
import hashlib
import io
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.request import urlopen

BASE = ("https://github.com/sportsdataverse/sportsdataverse-data/releases/"
        "download/espn_nba_team_boxscores/")
CUTOFF = date(2026, 12, 26)
CUPS = {2024: "401607495", 2025: "401734908", 2026: "401809839", 2027: "401909456"}
# ESPN franchise IDs 1 through 30, in numeric order.
TEAMS = dict(enumerate(
    "ATL BOS NO CHI CLE DAL DEN DET GS HOU IND LAC LAL MIA MIL "
    "MIN BKN NY ORL PHI PHX POR SAC SA OKC UTAH WSH TOR MEM CHA".split(), 1))


def check_pair(game_id, pair):
    """Require reciprocal records before selecting the home perspective."""
    if len(pair) != 2 or {r["team_home_away"] for r in pair} != {"home", "away"}:
        raise ValueError(f"{game_id}: expected one home and one away row")
    home, away = sorted(pair, key=lambda r: r["team_home_away"], reverse=True)
    for r, other in ((home, away), (away, home)):
        pts, opp = int(r["team_score"]), int(other["team_score"])
        if (r["game_date"] != other["game_date"]
                or r["game_date_time"] != other["game_date_time"]
                or r["game_date"] != r["game_date_time"][:10]
                or r["team_id"] == other["team_id"]
                or r["opponent_team_id"] != other["team_id"]
                or r["opponent_team_abbreviation"] != other["team_abbreviation"]
                or int(r["opponent_team_score"]) != opp or pts == opp or pts <= 0
                or r["team_winner"] != str(pts > opp).lower()):
            raise ValueError(f"{game_id}: inconsistent date, team, score or result")
    return home, away


def points_from_shooting(r):
    return (2 * int(r["field_goals_made"]) + int(r["three_point_field_goals_made"])
            + int(r["free_throws_made"]))


def season_games(raw, season, seen):
    pairs = defaultdict(list)
    excluded, after = set(), set()
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        gid = row["game_id"]
        day = date.fromisoformat(row["game_date"])
        if not gid.isdigit() or int(row["season"]) != season:
            raise ValueError(f"Invalid game ID or season in {season}: {gid}")
        if day > CUTOFF:
            after.add(gid)
        elif row["season_type"] != "2":
            excluded.add(gid)
        else:
            pairs[gid].append(row)

    records, exhibitions, flags = [], [], []
    last, played = {}, Counter()
    cup = CUPS.get(season)
    if cup and cup not in pairs:
        raise ValueError(f"{season}: missing Cup final {cup}")
    for gid in sorted(pairs, key=lambda g: (pairs[g][0]["game_date"], g)):
        if gid in seen or gid in excluded or gid in after:
            raise ValueError(f"{gid}: conflicting game ID")
        seen.add(gid)
        home, away = check_pair(gid, pairs[gid])
        ids = [int(r["team_id"]) for r in (home, away)]
        if all(i not in TEAMS for i in ids):
            exhibitions.append(gid)
            continue
        day = date.fromisoformat(home["game_date"])
        if not date(season - 1, 10, 1) <= day <= date(season, 4, 30):
            raise ValueError(f"{gid}: outside regular-season date range")
        game = dict(season=season, game_id=gid, date=day)
        for side, team, row in zip(("home", "away"), ids, (home, away)):
            if TEAMS.get(team) != row["team_abbreviation"] or last.get(team) == day:
                raise ValueError(f"{gid}: unknown team or duplicate team/date fixture")
            game[side] = TEAMS[team]
            game[side + "_pts"] = int(row["team_score"])
            game[side + "_rest_days"] = (day - last[team]).days - 1 if team in last else ""
            last[team] = day
        if gid == cup:  # Physical activity only. No target or rating update.
            continue
        if any(points_from_shooting(r) != int(r["team_score"]) for r in (home, away)):
            flags.append(gid)  # Retain the reciprocal final scores and winner.
        played.update(ids)
        records.append(game)

    if set(played) != set(TEAMS) or (season < 2027 and set(played.values()) != {82}):
        raise ValueError(f"{season}: unexpected team coverage or incomplete season")
    stats = dict(first_date=records[0]["date"], last_date=records[-1]["date"],
                 games=len(records), non_type2_games=len(excluded), after_cutoff_games=len(after),
                 exhibition_ids="|".join(exhibitions), cup_final_id=cup or "",
                 shooting_score_mismatch_ids="|".join(flags))
    return records, stats


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--source-dir", type=Path)
    source.add_argument("--fetch", action="store_true")
    parser.add_argument("--retrieved-on", type=date.fromisoformat,
                        help="Original UTC download date for local files (YYYY-MM-DD)")
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent / "data")
    args = parser.parse_args()
    games, sources, seen = [], [], set()
    for season in range(2023, 2028):
        name = f"team_box_{season}.csv"
        url = BASE + name
        if args.fetch:
            with urlopen(url, timeout=60) as response:
                raw = response.read()
            retrieved = datetime.now(timezone.utc).date()
        else:
            raw = (args.source_dir / name).read_bytes()
            retrieved = args.retrieved_on or ""
        rows, stats = season_games(raw, season, seen)
        games.extend(rows)
        sources.append(dict(season=season, url=url, retrieved_utc=retrieved, cutoff=CUTOFF,
                            sha256=hashlib.sha256(raw).hexdigest(), **stats))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.out_dir / "games.csv", games,
              "season game_id date home away home_pts away_pts home_rest_days away_rest_days".split())
    write_csv(args.out_dir / "sources.csv", sources, list(sources[0]))
    print(f"Validated {len(games):,} regular-season games through {games[-1]['date']}.")


if __name__ == "__main__":
    main()
