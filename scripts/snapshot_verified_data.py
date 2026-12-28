"""Snapshot verified 2026-27 NBA and Liga Portugal data for the math baselines.

Authored by Grok Bot.

Reads public ESPN / SportsDataverse / pannadata Opta endpoints, writes clean
CSV/JSON snapshots with source URLs and retrieval timestamps, and never invents
scores. Existing f1-pit-strategy/ and liga-portugal-passing/ files are not
modified.

    python3 scripts/snapshot_verified_data.py
    python3 scripts/snapshot_verified_data.py --skip-pbp
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
NBA_DIR = ROOT / "data" / "nba_2026_27"
LIGA_DIR = ROOT / "data" / "liga_portugal_2026_27"
PBP_DIR = ROOT / "math448-numerical-analysis" / "data" / "pbp"

TEAM_BOX_URL = (
    "https://github.com/sportsdataverse/sportsdataverse-data/releases/"
    "download/espn_nba_team_boxscores/team_box_2027.csv"
)
ESPN_NBA_SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={game_id}"
ESPN_NBA_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={dates}"
ESPN_NBA_STANDINGS = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings"
ESPN_POR_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/soccer/por.1/scoreboard?dates={dates}"
ESPN_POR_STANDINGS = "https://site.api.espn.com/apis/v2/sports/soccer/por.1/standings"
OPTA_FIXTURES_URL = (
    "https://github.com/peteowen1/pannadata/releases/download/opta-latest/opta_fixtures.parquet"
)
OPTA_PLAYERS_URL = (
    "https://github.com/peteowen1/pannadata/releases/download/opta-latest/opta_player_stats.parquet"
)

CUP_FINAL_ID = "401909456"
NBA_TEAMS = [
    "ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS",
    "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NO", "NY",
    "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SA", "TOR", "UTAH", "WSH",
]
LIGA_TEAM_MAP = {
    "Académico de Viseu FC": "Académico de Viseu",
    "CD Nacional": "Nacional",
    "CD Santa Clara": "Santa Clara",
    "CS Marítimo Funchal": "Marítimo",
    "Casa Pia AC": "Casa Pia",
    "Club Foot Estrela": "Estrela",
    "FC Alverca": "Alverca",
    "FC Arouca": "Arouca",
    "FC Famalicão": "Famalicão",
    "FC Porto": "Porto",
    "GD Estoril Praia": "Estoril",
    "Gil Vicente FC": "Gil Vicente",
    "Moreirense FC": "Moreirense",
    "Rio Ave FC": "Rio Ave",
    "SL Benfica": "Benfica",
    "Sporting Braga": "Sporting Braga",
    "Sporting Clube de Portugal": "Sporting CP",
    "Vitória SC Guimarães": "Vitória Guimarães",
}

# Deterministic representative 2026-27 games for play-by-play.
PBP_GAMES = {
    "401909088": "opening_night_BOS_at_DET",
    "401909959": "largest_margin_NO_at_GS",
    "401910024": "one_point_POR_at_NY",
    "401909312": "most_lead_changes_HOU_at_DEN",
    "401910194": "MEM_at_LAC_2026_12_26",
    "401910204": "one_point_MIN_at_GS_2026_12_27",
    "401909456": "nba_cup_final_SA_at_BOS",
    "401937111": "fifty_point_CLE_at_MIA",
}

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0"})


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def get_bytes(url: str, timeout: int = 180) -> bytes:
    response = SESSION.get(url, timeout=timeout)
    response.raise_for_status()
    return response.content


def get_json(url: str, timeout: int = 60) -> dict:
    response = SESSION.get(url, timeout=timeout)
    response.raise_for_status()
    return response.json()


def clock_to_seconds(display: str) -> float:
    text = str(display).strip()
    if not text:
        return 0.0
    if ":" in text:
        minutes, seconds = text.split(":")
        return 60.0 * float(minutes) + float(seconds)
    return float(text)


def elapsed_seconds(period: int, clock_display: str) -> float:
    remaining = clock_to_seconds(clock_display)
    if period <= 4:
        length = 12.0 * 60.0
        start = (period - 1) * length
    else:
        length = 5.0 * 60.0
        start = 4 * 12.0 * 60.0 + (period - 5) * length
    return start + (length - remaining)


def pair_nba_games(box: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for game_id, pair in box.groupby("game_id", sort=False):
        if len(pair) != 2:
            raise RuntimeError(f"{game_id}: expected two team rows")
        home = pair[pair["team_home_away"] == "home"].iloc[0]
        away = pair[pair["team_home_away"] == "away"].iloc[0]
        home_pts = int(home["team_score"])
        away_pts = int(away["team_score"])
        if home_pts == away_pts:
            raise RuntimeError(f"{game_id}: tied final score")
        rows.append(
            {
                "game_id": str(game_id),
                "season": 2027,
                "date": str(home["game_date"]),
                "datetime_et": str(home["game_date_time"]),
                "home": str(home["team_abbreviation"]),
                "away": str(away["team_abbreviation"]),
                "home_pts": home_pts,
                "away_pts": away_pts,
                "margin_home": home_pts - away_pts,
                "home_win": int(home_pts > away_pts),
                "home_largest_lead": pd.to_numeric(home.get("largest_lead"), errors="coerce"),
                "away_largest_lead": pd.to_numeric(away.get("largest_lead"), errors="coerce"),
                "lead_changes": pd.to_numeric(home.get("lead_changes"), errors="coerce"),
                "is_cup_final": str(game_id) == CUP_FINAL_ID,
                "season_type": int(home["season_type"]),
            }
        )
    games = pd.DataFrame(rows).sort_values(["date", "game_id"]).reset_index(drop=True)
    unknown = sorted(set(games["home"]).union(games["away"]) - set(NBA_TEAMS))
    if unknown:
        raise RuntimeError(f"Unexpected NBA abbreviations: {unknown}")
    return games


def espn_nba_standings_table(payload: dict) -> pd.DataFrame:
    rows = []
    for conf in payload.get("children", []):
        for entry in conf.get("standings", {}).get("entries", []):
            stats = {s.get("name"): s.get("value") for s in entry.get("stats", [])}
            display = {s.get("name"): s.get("displayValue") for s in entry.get("stats", [])}
            team = entry.get("team", {})
            rows.append(
                {
                    "abbreviation": team.get("abbreviation"),
                    "display_name": team.get("displayName"),
                    "conference": conf.get("name"),
                    "wins": stats.get("wins"),
                    "losses": stats.get("losses"),
                    "win_percent": stats.get("winPercent"),
                    "playoff_seed": stats.get("playoffSeed"),
                    "points_for": stats.get("pointsFor"),
                    "points_against": stats.get("pointsAgainst"),
                    "differential": stats.get("differential") or stats.get("pointDifferential"),
                    "record": display.get("overall") or display.get("total"),
                }
            )
    table = pd.DataFrame(rows)
    table["wins"] = pd.to_numeric(table["wins"])
    table["losses"] = pd.to_numeric(table["losses"])
    table["win_percent"] = pd.to_numeric(table["win_percent"])
    table = table.sort_values(["win_percent", "wins", "abbreviation"], ascending=[False, False, True])
    table["rank"] = range(1, len(table) + 1)
    return table.reset_index(drop=True)


def espn_por_standings_table(payload: dict) -> pd.DataFrame:
    entries = []

    def walk(obj):
        if isinstance(obj, dict):
            if "entries" in obj and isinstance(obj["entries"], list):
                entries.extend(obj["entries"])
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    walk(payload)
    rows = []
    seen = set()
    for entry in entries:
        team = entry.get("team", {})
        name = team.get("displayName")
        if not name or name in seen:
            continue
        seen.add(name)
        stats = {s.get("name"): s.get("value") for s in entry.get("stats", [])}
        rows.append(
            {
                "espn_name": name,
                "rank": stats.get("rank"),
                "points": stats.get("points"),
                "played": stats.get("gamesPlayed"),
                "wins": stats.get("wins"),
                "draws": stats.get("ties"),
                "losses": stats.get("losses"),
                "goals_for": stats.get("pointsFor"),
                "goals_against": stats.get("pointsAgainst"),
                "goal_difference": stats.get("pointDifferential"),
            }
        )
    table = pd.DataFrame(rows)
    for col in ["rank", "points", "played", "wins", "draws", "losses", "goals_for", "goals_against", "goal_difference"]:
        table[col] = pd.to_numeric(table[col], errors="coerce")
    return table.sort_values("rank").reset_index(drop=True)


def extract_pbp(game_id: str, payload: dict) -> tuple[pd.DataFrame, dict]:
    header = payload.get("header", {})
    competitions = header.get("competitions") or [{}]
    competitors = competitions[0].get("competitors") or []
    sides = {c.get("homeAway"): c for c in competitors}
    home = sides.get("home", {})
    away = sides.get("away", {})
    meta = {
        "game_id": game_id,
        "home": (home.get("team") or {}).get("abbreviation"),
        "away": (away.get("team") or {}).get("abbreviation"),
        "home_score": int(home.get("score") or 0),
        "away_score": int(away.get("score") or 0),
        "home_linescores": [int(x.get("displayValue") or 0) for x in home.get("linescores") or []],
        "away_linescores": [int(x.get("displayValue") or 0) for x in away.get("linescores") or []],
        "source_url": ESPN_NBA_SUMMARY.format(game_id=game_id),
        "n_plays": len(payload.get("plays") or []),
    }
    rows = []
    for play in payload.get("plays") or []:
        period = int((play.get("period") or {}).get("number") or 0)
        clock = (play.get("clock") or {}).get("displayValue") or "0:00"
        rows.append(
            {
                "game_id": game_id,
                "sequence": int(play.get("sequenceNumber") or 0),
                "period": period,
                "clock": clock,
                "elapsed_seconds": elapsed_seconds(period, clock) if period else 0.0,
                "home_score": int(play.get("homeScore") or 0),
                "away_score": int(play.get("awayScore") or 0),
                "scoring_play": bool(play.get("scoringPlay")),
                "score_value": int(play.get("scoreValue") or 0),
                "wallclock": play.get("wallclock"),
                "text": play.get("text"),
            }
        )
    frame = pd.DataFrame(rows)
    if frame.empty:
        raise RuntimeError(f"{game_id}: ESPN summary contained no plays")
    frame["margin_home"] = frame["home_score"] - frame["away_score"]
    return frame, meta


def snapshot_nba(skip_pbp: bool) -> dict:
    NBA_DIR.mkdir(parents=True, exist_ok=True)
    retrieved = utc_now()
    raw = get_bytes(TEAM_BOX_URL)
    box_path = NBA_DIR / "team_box_2027.csv"
    box_path.write_bytes(raw)
    box = pd.read_csv(BytesIO(raw))
    games = pair_nba_games(box)
    games.to_csv(NBA_DIR / "games.csv", index=False)
    analysis = games[~games["is_cup_final"]].copy()
    analysis.to_csv(NBA_DIR / "games_regular_season.csv", index=False)

    # Cross-check a sample of completed ESPN scoreboards.
    espn_checks = []
    for dates in ["20261226", "20261227"]:
        url = ESPN_NBA_SCOREBOARD.format(dates=dates)
        payload = get_json(url)
        for event in payload.get("events", []):
            comp = event["competitions"][0]
            sides = {t["homeAway"]: t for t in comp["competitors"]}
            espn_checks.append(
                {
                    "game_id": str(event["id"]),
                    "date_utc": event.get("date"),
                    "status": event["status"]["type"]["name"],
                    "home": sides["home"]["team"]["abbreviation"],
                    "away": sides["away"]["team"]["abbreviation"],
                    "home_pts": int(sides["home"].get("score") or 0),
                    "away_pts": int(sides["away"].get("score") or 0),
                    "source_url": url,
                }
            )
    checks = pd.DataFrame(espn_checks)
    checks.to_csv(NBA_DIR / "espn_scoreboard_checks.csv", index=False)
    merged = checks.merge(games, on="game_id", suffixes=("_espn", "_box"))
    mismatches = merged[
        (merged["home_pts_espn"] != merged["home_pts_box"])
        | (merged["away_pts_espn"] != merged["away_pts_box"])
        | (merged["home_espn"] != merged["home_box"])
        | (merged["away_espn"] != merged["away_box"])
    ]
    if len(mismatches):
        raise RuntimeError(f"ESPN/SportsDataverse score mismatches: {len(mismatches)}")

    standings_payload = get_json(ESPN_NBA_STANDINGS)
    standings = espn_nba_standings_table(standings_payload)
    standings.to_csv(NBA_DIR / "espn_standings.csv", index=False)

    scheduled = get_json(ESPN_NBA_SCOREBOARD.format(dates="20261228"))
    future_rows = []
    for event in scheduled.get("events", []):
        comp = event["competitions"][0]
        sides = {t["homeAway"]: t for t in comp["competitors"]}
        future_rows.append(
            {
                "game_id": str(event["id"]),
                "datetime_utc": event.get("date"),
                "status": event["status"]["type"]["name"],
                "home": sides["home"]["team"]["abbreviation"],
                "away": sides["away"]["team"]["abbreviation"],
                "source_url": ESPN_NBA_SCOREBOARD.format(dates="20261228"),
            }
        )
    pd.DataFrame(future_rows).to_csv(NBA_DIR / "scheduled_2026_12_28.csv", index=False)

    pbp_meta = []
    if not skip_pbp:
        PBP_DIR.mkdir(parents=True, exist_ok=True)
        for game_id, slug in PBP_GAMES.items():
            url = ESPN_NBA_SUMMARY.format(game_id=game_id)
            payload = get_json(url)
            frame, meta = extract_pbp(game_id, payload)
            box_row = games[games["game_id"] == game_id]
            if box_row.empty:
                raise RuntimeError(f"PBP game {game_id} missing from team box snapshot")
            box_row = box_row.iloc[0]
            if int(box_row["home_pts"]) != meta["home_score"] or int(box_row["away_pts"]) != meta["away_score"]:
                raise RuntimeError(f"{game_id}: PBP final score disagrees with team box")
            if frame.iloc[-1]["home_score"] != meta["home_score"] or frame.iloc[-1]["away_score"] != meta["away_score"]:
                raise RuntimeError(f"{game_id}: last play score disagrees with header")
            out = PBP_DIR / f"{game_id}_{slug}.csv"
            frame.to_csv(out, index=False)
            meta.update(
                {
                    "slug": slug,
                    "file": str(out.relative_to(ROOT)),
                    "retrieved_utc": utc_now(),
                    "date": str(box_row["date"]),
                    "is_cup_final": bool(box_row["is_cup_final"]),
                }
            )
            (PBP_DIR / f"{game_id}_{slug}.json").write_text(json.dumps(meta, indent=2) + "\n")
            pbp_meta.append(meta)
            time.sleep(0.15)

    source = {
        "retrieved_utc": retrieved,
        "nba_cutoff_date": str(games["date"].max()),
        "n_completed_games_including_cup_final": int(len(games)),
        "n_regular_season_games_excluding_cup_final": int((~games["is_cup_final"]).sum()),
        "cup_final_id": CUP_FINAL_ID,
        "cup_final_note": (
            "ESPN lists 401909456 as season type 2 with headline 'NBA Cup Championship'. "
            "Gemini's 26 December snapshot excluded this final from Elo updates. "
            "Ranking and rating baselines exclude it; MATH 448 keeps a play-by-play snapshot."
        ),
        "team_box_url": TEAM_BOX_URL,
        "team_box_sha256": sha256_bytes(raw),
        "espn_standings_url": ESPN_NBA_STANDINGS,
        "espn_scoreboard_check_dates": ["2026-12-26", "2026-12-27"],
        "espn_scoreboard_checks_matched": int(len(merged)),
        "pbp_games": pbp_meta,
        "gemini_branch_read": "origin/gemini/nba-analysis ai_workspaces/gemini/nba/data/games.csv",
        "gemini_cutoff": "2026-12-26",
        "gemini_n_games": 465,
        "note": "Gemini 465 games are a verified subset of this snapshot; 12 games on 2026-12-27 plus the Cup final account for the difference.",
    }
    (NBA_DIR / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n")
    return source


def snapshot_liga() -> dict:
    LIGA_DIR.mkdir(parents=True, exist_ok=True)
    retrieved = utc_now()
    fixtures_raw = get_bytes(OPTA_FIXTURES_URL)
    players_raw = get_bytes(OPTA_PLAYERS_URL)
    (LIGA_DIR / "opta_fixtures.parquet").write_bytes(fixtures_raw)
    fixtures = pd.read_parquet(BytesIO(fixtures_raw))
    players = pd.read_parquet(
        BytesIO(players_raw),
        columns=[
            "match_id",
            "match_date",
            "player_id",
            "player_name",
            "position",
            "team_id",
            "team_name",
            "competition",
            "season",
            "minsPlayed",
            "totalPass",
            "accuratePass",
            "totalAttAssist",
            "totalFinalThirdPasses",
            "successfulFinalThirdPasses",
            "fwdPass",
            "progressiveCarries",
            "bigChanceCreated",
            "goalAssist",
            "gameStarted",
        ],
    )
    liga_fx = fixtures[
        (fixtures["competition"] == "Primeira_Liga") & (fixtures["season"] == "2026-2027")
    ].copy()
    liga_fx["home_team_short"] = liga_fx["home_team"].map(LIGA_TEAM_MAP)
    liga_fx["away_team_short"] = liga_fx["away_team"].map(LIGA_TEAM_MAP)
    if liga_fx["home_team_short"].isna().any() or liga_fx["away_team_short"].isna().any():
        missing = sorted(
            set(liga_fx.loc[liga_fx["home_team_short"].isna(), "home_team"]).union(
                set(liga_fx.loc[liga_fx["away_team_short"].isna(), "away_team"])
            )
        )
        raise RuntimeError(f"Unmapped Liga team names: {missing}")
    liga_fx.to_csv(LIGA_DIR / "fixtures_2026_2027.csv", index=False)
    played = liga_fx[liga_fx["match_status"] == "Played"].copy()
    played["home_score"] = pd.to_numeric(played["home_score"])
    played["away_score"] = pd.to_numeric(played["away_score"])
    played["margin_home"] = played["home_score"] - played["away_score"]
    played.to_csv(LIGA_DIR / "matches_played.csv", index=False)

    liga_players = players[
        (players["competition"] == "Primeira_Liga") & (players["season"] == "2026-2027")
    ].copy()
    liga_players.to_csv(LIGA_DIR / "player_match_passing.csv", index=False)

    santa = played[
        (played["home_team"] == "CD Santa Clara") & (played["away_team"] == "Club Foot Estrela")
    ]
    if santa.empty:
        raise RuntimeError("Santa Clara vs Estrela 2026-12-27 not found in Opta fixtures")
    santa = santa.iloc[0]
    if str(santa["match_date"])[:10] != "2026-12-27" or int(santa["home_score"]) != 4 or int(santa["away_score"]) != 0:
        raise RuntimeError("Santa Clara vs Estrela result did not match the verified 4-0 score")
    santa_players = liga_players[liga_players["match_id"] == santa["match_id"]]
    pass_totals = santa_players.groupby("team_name")["totalPass"].sum().to_dict()
    if pass_totals.get("Santa Clara") != 384 or pass_totals.get("Estrela") != 340:
        raise RuntimeError(f"Santa Clara/Estrela pass totals were {pass_totals}, expected 384 vs 340")

    espn_por = get_json(ESPN_POR_SCOREBOARD.format(dates="20261227"))
    espn_events = []
    for event in espn_por.get("events", []):
        comp = event["competitions"][0]
        sides = {t["homeAway"]: t for t in comp["competitors"]}
        espn_events.append(
            {
                "espn_id": str(event["id"]),
                "date_utc": event.get("date"),
                "status": event["status"]["type"]["name"],
                "home": sides["home"]["team"]["displayName"],
                "away": sides["away"]["team"]["displayName"],
                "home_score": int(sides["home"].get("score") or 0),
                "away_score": int(sides["away"].get("score") or 0),
                "source_url": ESPN_POR_SCOREBOARD.format(dates="20261227"),
            }
        )
    pd.DataFrame(espn_events).to_csv(LIGA_DIR / "espn_scoreboard_2026_12_27.csv", index=False)
    if not espn_events or espn_events[0]["home_score"] != 4 or espn_events[0]["away_score"] != 0:
        raise RuntimeError("ESPN did not confirm Santa Clara 4-0 Estrela on 2026-12-27")

    standings = espn_por_standings_table(get_json(ESPN_POR_STANDINGS))
    standings.to_csv(LIGA_DIR / "espn_standings.csv", index=False)

    live = get_json(ESPN_POR_SCOREBOARD.format(dates="20261228"))
    live_rows = []
    for event in live.get("events", []):
        comp = event["competitions"][0]
        sides = {t["homeAway"]: t for t in comp["competitors"]}
        live_rows.append(
            {
                "espn_id": str(event["id"]),
                "datetime_utc": event.get("date"),
                "status": event["status"]["type"]["name"],
                "detail": event["status"]["type"].get("detail"),
                "home": sides["home"]["team"]["displayName"],
                "away": sides["away"]["team"]["displayName"],
                "home_score": sides["home"].get("score"),
                "away_score": sides["away"].get("score"),
                "source_url": ESPN_POR_SCOREBOARD.format(dates="20261228"),
                "note": "In-progress or scheduled at snapshot time; excluded from baseline fits.",
            }
        )
    pd.DataFrame(live_rows).to_csv(LIGA_DIR / "espn_2026_12_28_excluded.csv", index=False)

    source = {
        "retrieved_utc": retrieved,
        "liga_cutoff_date": str(played["match_date"].max()),
        "n_played": int(len(played)),
        "n_scheduled": int(len(liga_fx)),
        "n_player_match_rows": int(len(liga_players)),
        "n_matches_with_player_stats": int(liga_players["match_id"].nunique()),
        "matchweek_16_played": 1,
        "santa_clara_vs_estrela": {
            "match_id": str(santa["match_id"]),
            "date": str(santa["match_date"]),
            "score": "Santa Clara 4-0 Estrela",
            "opta_passes": {"Santa Clara": 384, "Estrela": 340},
            "espn_event": espn_events[0]["espn_id"] if espn_events else None,
        },
        "opta_fixtures_url": OPTA_FIXTURES_URL,
        "opta_player_stats_url": OPTA_PLAYERS_URL,
        "opta_fixtures_sha256": sha256_bytes(fixtures_raw),
        "opta_player_stats_sha256": sha256_bytes(players_raw),
        "espn_por_standings_url": ESPN_POR_STANDINGS,
        "baseline_main_repo_cutoff": "liga-portugal-passing 2026-27 extract through 2026-12-22, 134 matches",
        "excluded_in_progress": live_rows,
        "note": (
            "Baseline fits use completed Opta matches only. Matches still in progress on "
            "2026-12-28 are listed and excluded to prevent leakage."
        ),
    }
    (LIGA_DIR / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n")
    # Keep the large player parquet out of git; the cleaned CSV is the committed extract.
    (LIGA_DIR / "opta_fixtures.parquet").unlink(missing_ok=True)
    return source


def copy_course_data() -> None:
    nba_games = pd.read_csv(NBA_DIR / "games.csv")
    nba_regular = pd.read_csv(NBA_DIR / "games_regular_season.csv")
    liga_played = pd.read_csv(LIGA_DIR / "matches_played.csv")
    liga_players = pd.read_csv(LIGA_DIR / "player_match_passing.csv")
    for dest in (
        ROOT / "math448-numerical-analysis" / "data",
        ROOT / "math453-graph-theory" / "data",
        ROOT / "math464-linear-optimization" / "data",
    ):
        dest.mkdir(parents=True, exist_ok=True)
        nba_games.to_csv(dest / "nba_games.csv", index=False)
        nba_regular.to_csv(dest / "nba_games_regular_season.csv", index=False)
        liga_played.to_csv(dest / "liga_matches_played.csv", index=False)
        (dest / "NBA_SOURCE.json").write_text((NBA_DIR / "SOURCE.json").read_text())
        (dest / "LIGA_SOURCE.json").write_text((LIGA_DIR / "SOURCE.json").read_text())
    liga_players.to_csv(ROOT / "math453-graph-theory" / "data" / "liga_player_match_passing.csv", index=False)
    pd.read_csv(NBA_DIR / "espn_standings.csv").to_csv(
        ROOT / "math453-graph-theory" / "data" / "nba_espn_standings.csv", index=False
    )
    pd.read_csv(LIGA_DIR / "espn_standings.csv").to_csv(
        ROOT / "math453-graph-theory" / "data" / "liga_espn_standings.csv", index=False
    )
    pd.read_csv(NBA_DIR / "espn_standings.csv").to_csv(
        ROOT / "math464-linear-optimization" / "data" / "nba_espn_standings.csv", index=False
    )
    pd.read_csv(LIGA_DIR / "espn_standings.csv").to_csv(
        ROOT / "math464-linear-optimization" / "data" / "liga_espn_standings.csv", index=False
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Snapshot verified 2026-27 sports data.")
    parser.add_argument("--skip-pbp", action="store_true")
    args = parser.parse_args()
    nba = snapshot_nba(skip_pbp=args.skip_pbp)
    liga = snapshot_liga()
    copy_course_data()
    print(json.dumps({"nba": nba, "liga": {k: liga[k] for k in liga if k != "excluded_in_progress"}}, indent=2))


if __name__ == "__main__":
    main()
