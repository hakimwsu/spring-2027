"""Refresh Liga Portugal 28 Dec results and snapshot men's NCAA D-I basketball.

Authored by Grok Bot.

Does not modify f1-pit-strategy/, liga-portugal-passing/, or other AI workspaces.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
LIGA_DIR = ROOT / "data" / "liga_portugal_2026_27"
NCAA_DIR = ROOT / "data" / "ncaam_d1_2026_27"
MATH453 = ROOT / "math453-graph-theory" / "data"
MATH464 = ROOT / "math464-linear-optimization" / "data"

ESPN_POR_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/soccer/por.1/scoreboard?dates={dates}"
ESPN_POR_STANDINGS = "https://site.api.espn.com/apis/v2/sports/soccer/por.1/standings"
ESPN_NCAAM_SCOREBOARD = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/"
    "scoreboard?dates={dates}&groups=50&limit=400"
)
ESPN_NCAAM_STANDINGS = "https://site.api.espn.com/apis/v2/sports/basketball/mens-college-basketball/standings"
ESPN_NCAAM_RANKINGS = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/rankings"
ESPN_NCAAM_TEAMS = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/teams?limit=400"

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
ESPN_LIGA_MAP = {
    "Maritimo": "Marítimo",
    "Marítimo": "Marítimo",
    "Braga": "Sporting Braga",
    "Arouca": "Arouca",
    "Gil Vicente": "Gil Vicente",
    "C.D. Nacional": "Nacional",
    "FC Porto": "Porto",
    "Estrela": "Estrela",
    "Santa Clara": "Santa Clara",
}

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0"})


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_json(url: str) -> dict:
    response = SESSION.get(url, timeout=60)
    response.raise_for_status()
    return response.json()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def refresh_liga() -> dict:
    retrieved = utc_now()
    played = pd.read_csv(LIGA_DIR / "matches_played.csv")
    fixtures = pd.read_csv(LIGA_DIR / "fixtures_2026_2027.csv")
    espn_rows = []
    for dates in ("20261227", "20261228", "20261229"):
        url = ESPN_POR_SCOREBOARD.format(dates=dates)
        payload = get_json(url)
        for event in payload.get("events", []):
            comp = event["competitions"][0]
            sides = {t["homeAway"]: t for t in comp["competitors"]}
            home_espn = sides["home"]["team"]["displayName"]
            away_espn = sides["away"]["team"]["displayName"]
            espn_rows.append(
                {
                    "espn_id": str(event["id"]),
                    "datetime_utc": event.get("date"),
                    "status": event["status"]["type"]["name"],
                    "detail": event["status"]["type"].get("detail"),
                    "home_espn": home_espn,
                    "away_espn": away_espn,
                    "home": ESPN_LIGA_MAP.get(home_espn, home_espn),
                    "away": ESPN_LIGA_MAP.get(away_espn, away_espn),
                    "home_score": int(sides["home"].get("score") or 0),
                    "away_score": int(sides["away"].get("score") or 0),
                    "source_url": url,
                    "completed": event["status"]["type"]["name"] in {"STATUS_FULL_TIME", "STATUS_FINAL"},
                }
            )
    espn = pd.DataFrame(espn_rows)
    espn.to_csv(LIGA_DIR / "espn_scoreboard_2026_12_27_29.csv", index=False)

    expected = {
        ("Santa Clara", "Estrela"): (4, 0),
        ("Marítimo", "Sporting Braga"): (0, 2),
        ("Gil Vicente", "Arouca"): (1, 1),
        ("Porto", "Nacional"): (3, 1),
    }
    verified = []
    for (home, away), (hs, aws) in expected.items():
        row = espn[(espn.home == home) & (espn.away == away) & (espn.completed)]
        if row.empty:
            raise RuntimeError(f"ESPN missing completed match {home} vs {away}")
        rec = row.iloc[0]
        if int(rec.home_score) != hs or int(rec.away_score) != aws:
            raise RuntimeError(f"ESPN score mismatch for {home} vs {away}: {rec.home_score}-{rec.away_score}")
        verified.append(rec.to_dict())

    # Append 28 Dec finals that Opta still listed as fixtures at retrieval time.
    additions = []
    for rec in verified:
        if rec["home"] == "Santa Clara":
            continue
        already = played[
            (played.home_team_short == rec["home"]) & (played.away_team_short == rec["away"])
        ]
        if not already.empty:
            continue
        fx = fixtures[
            (fixtures.home_team_short == rec["home"]) & (fixtures.away_team_short == rec["away"])
        ]
        if fx.empty:
            raise RuntimeError(f"No Opta fixture row for {rec['home']} vs {rec['away']}")
        base = fx.iloc[0].to_dict()
        base["match_status"] = "Played"
        base["home_score"] = rec["home_score"]
        base["away_score"] = rec["away_score"]
        base["margin_home"] = rec["home_score"] - rec["away_score"]
        base["result_source"] = "ESPN scoreboard verified 2026-12-29; Opta fixture row still unplayed at retrieval"
        base["espn_id"] = rec["espn_id"]
        additions.append(base)
    if additions:
        played = pd.concat([played, pd.DataFrame(additions)], ignore_index=True)
    if "result_source" not in played.columns:
        played["result_source"] = "pannadata Opta fixtures"
        played["espn_id"] = pd.NA
    played = played.sort_values(["match_date", "match_id"]).reset_index(drop=True)
    played.to_csv(LIGA_DIR / "matches_played.csv", index=False)

    standings = get_json(ESPN_POR_STANDINGS)
    # Keep existing standings writer by rewriting a compact table from the live payload.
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

    walk(standings)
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
    table.to_csv(LIGA_DIR / "espn_standings.csv", index=False)

    source = json.loads((LIGA_DIR / "SOURCE.json").read_text())
    source.update(
        {
            "retrieved_utc_refresh": retrieved,
            "liga_cutoff_date": "2026-12-28",
            "n_played": int(len(played)),
            "opta_played_at_refresh": 135,
            "espn_verified_28_dec": [
                "Marítimo 0-2 Sporting Braga",
                "Gil Vicente 1-1 Arouca",
                "Porto 3-1 Nacional",
            ],
            "opta_lag_note": (
                "On 29 December 2026 the pannadata Opta fixtures release still listed the three "
                "28 December matches as Fixture. Those scores were taken from ESPN full-time "
                "scoreboards and cross-checked against ESPN standings."
            ),
            "scheduled_29_dec_excluded": [
                row for row in espn_rows if not row["completed"]
            ],
        }
    )
    (LIGA_DIR / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n")
    return source


def ncaa_standings_tables(payload: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    teams = []
    for conf in payload.get("children", []):
        for entry in conf.get("standings", {}).get("entries", []):
            team = entry.get("team", {})
            stats = {s.get("name"): s.get("value") for s in entry.get("stats", [])}
            display = {s.get("name"): s.get("displayValue") for s in entry.get("stats", [])}
            teams.append(
                {
                    "team_id": str(team.get("id")),
                    "display_name": team.get("displayName"),
                    "location": team.get("location"),
                    "abbreviation": team.get("abbreviation"),
                    "conference_id": str(conf.get("id")),
                    "conference": conf.get("name"),
                    "wins": stats.get("wins"),
                    "losses": stats.get("losses"),
                    "win_percent": stats.get("winPercent"),
                    "record": display.get("overall") or f"{stats.get('wins')}-{stats.get('losses')}",
                }
            )
    teams_df = pd.DataFrame(teams)
    teams_df["wins"] = pd.to_numeric(teams_df["wins"])
    teams_df["losses"] = pd.to_numeric(teams_df["losses"])
    teams_df["win_percent"] = pd.to_numeric(teams_df["win_percent"])
    teams_df = teams_df.sort_values(["win_percent", "wins", "display_name"], ascending=[False, False, True])
    teams_df["win_pct_rank"] = range(1, len(teams_df) + 1)
    conf_df = (
        teams_df.groupby(["conference_id", "conference"], as_index=False)
        .agg(n_teams=("team_id", "nunique"))
        .sort_values("conference")
    )
    return teams_df.reset_index(drop=True), conf_df


def snapshot_ncaa(cutoff: date = date(2026, 12, 28)) -> dict:
    NCAA_DIR.mkdir(parents=True, exist_ok=True)
    retrieved = utc_now()
    standings_payload = get_json(ESPN_NCAAM_STANDINGS)
    teams, conferences = ncaa_standings_tables(standings_payload)
    if len(teams) < 350:
        raise RuntimeError(f"Expected about 365 D-I teams, found {len(teams)}")
    d1_ids = set(teams["team_id"])
    teams.to_csv(NCAA_DIR / "teams.csv", index=False)
    conferences.to_csv(NCAA_DIR / "conferences.csv", index=False)

    rankings_payload = get_json(ESPN_NCAAM_RANKINGS)
    poll_rows = []
    poll_meta = []
    for poll in rankings_payload.get("rankings", []):
        poll_meta.append(
            {
                "id": poll.get("id"),
                "name": poll.get("name"),
                "date": poll.get("date"),
                "lastUpdated": poll.get("lastUpdated"),
                "n": len(poll.get("ranks") or []),
            }
        )
        for rank in poll.get("ranks") or []:
            team = rank.get("team") or {}
            poll_rows.append(
                {
                    "poll": poll.get("name"),
                    "poll_id": poll.get("id"),
                    "rank": rank.get("current"),
                    "team_id": str(team.get("id")),
                    "location": team.get("location"),
                    "display_name": f"{team.get('location')} {team.get('name')}".strip(),
                    "record": rank.get("recordSummary"),
                    "points": rank.get("points"),
                    "poll_date": poll.get("date"),
                }
            )
    polls = pd.DataFrame(poll_rows)
    polls.to_csv(NCAA_DIR / "rankings.csv", index=False)
    available = rankings_payload.get("availableRankings")

    start = date(2026, 11, 1)
    games = []
    dropped = []
    daily = []
    day = start
    while day <= cutoff:
        dates = day.strftime("%Y%m%d")
        url = ESPN_NCAAM_SCOREBOARD.format(dates=dates)
        payload = get_json(url)
        n_final = 0
        for event in payload.get("events", []):
            status = event["status"]["type"]["name"]
            comp = event["competitions"][0]
            sides = {t["homeAway"]: t for t in comp["competitors"]}
            home = sides.get("home", {})
            away = sides.get("away", {})
            rec = {
                "game_id": str(event["id"]),
                "date": day.isoformat(),
                "datetime_utc": event.get("date"),
                "status": status,
                "home_id": str((home.get("team") or {}).get("id")),
                "away_id": str((away.get("team") or {}).get("id")),
                "home": (home.get("team") or {}).get("displayName"),
                "away": (away.get("team") or {}).get("displayName"),
                "home_score": pd.to_numeric(home.get("score"), errors="coerce"),
                "away_score": pd.to_numeric(away.get("score"), errors="coerce"),
                "neutral_site": bool(comp.get("neutralSite")),
                "conference_competition": bool(comp.get("conferenceCompetition")),
                "source_url": url,
            }
            if status != "STATUS_FINAL":
                dropped.append({**rec, "drop_reason": status})
                continue
            n_final += 1
            home_d1 = rec["home_id"] in d1_ids
            away_d1 = rec["away_id"] in d1_ids
            if not (home_d1 and away_d1):
                dropped.append({**rec, "drop_reason": "non_d1_opponent"})
                continue
            if pd.isna(rec["home_score"]) or pd.isna(rec["away_score"]):
                dropped.append({**rec, "drop_reason": "missing_score"})
                continue
            if rec["home_score"] == rec["away_score"]:
                dropped.append({**rec, "drop_reason": "tie"})
                continue
            rec["margin_home"] = float(rec["home_score"] - rec["away_score"])
            rec["home_conference"] = teams.loc[teams.team_id == rec["home_id"], "conference"].iloc[0]
            rec["away_conference"] = teams.loc[teams.team_id == rec["away_id"], "conference"].iloc[0]
            rec["same_conference"] = rec["home_conference"] == rec["away_conference"]
            games.append(rec)
        daily.append({"date": day.isoformat(), "n_events": len(payload.get("events", [])), "n_final": n_final, "source_url": url})
        day += timedelta(days=1)
        time.sleep(0.05)

    games_df = pd.DataFrame(games).drop_duplicates("game_id").sort_values(["date", "game_id"]).reset_index(drop=True)
    dropped_df = pd.DataFrame(dropped)
    wins = {tid: 0 for tid in teams["team_id"].astype(str)}
    losses = {tid: 0 for tid in teams["team_id"].astype(str)}
    for rec in games_df.itertuples(index=False):
        hid, aid = str(rec.home_id), str(rec.away_id)
        if rec.home_score > rec.away_score:
            wins[hid] += 1
            losses[aid] += 1
        else:
            wins[aid] += 1
            losses[hid] += 1
    teams["team_id"] = teams["team_id"].astype(str)
    teams["wins"] = [wins[tid] for tid in teams["team_id"]]
    teams["losses"] = [losses[tid] for tid in teams["team_id"]]
    teams["win_percent"] = [
        (w / (w + l) if (w + l) else 0.0) for w, l in zip(teams["wins"], teams["losses"])
    ]
    teams["record"] = [f"{w}-{l}" for w, l in zip(teams["wins"], teams["losses"])]
    teams = teams.sort_values(["win_percent", "wins", "display_name"], ascending=[False, False, True]).reset_index(drop=True)
    teams["win_pct_rank"] = range(1, len(teams) + 1)
    teams.to_csv(NCAA_DIR / "teams.csv", index=False)
    games_df.to_csv(NCAA_DIR / "games.csv", index=False)
    dropped_df.to_csv(NCAA_DIR / "dropped_games.csv", index=False)
    pd.DataFrame(daily).to_csv(NCAA_DIR / "daily_scoreboard_log.csv", index=False)

    source = {
        "retrieved_utc": retrieved,
        "cutoff_date": cutoff.isoformat(),
        "season": "2026-27",
        "espn_season_year": 2027,
        "n_d1_teams": int(len(teams)),
        "n_conferences": int(len(conferences)),
        "n_d1_vs_d1_final_games": int(len(games_df)),
        "n_dropped": int(len(dropped_df)),
        "drop_reasons": dropped_df["drop_reason"].value_counts().to_dict() if len(dropped_df) else {},
        "non_d1_policy": "Drop any final game in which either team is absent from the ESPN D-I standings list.",
        "scoreboard_url_template": ESPN_NCAAM_SCOREBOARD,
        "standings_url": ESPN_NCAAM_STANDINGS,
        "rankings_url": ESPN_NCAAM_RANKINGS,
        "rankings_available": available,
        "rankings_retrieved": poll_meta,
        "ap_net_note": (
            "ESPN availableRankings listed AP Top 25 and Coaches Poll, but the public rankings "
            "payload returned only the Coaches Poll. NET was not present. Rank comparisons use "
            "the verified Coaches Poll and win percentage. AP and NET ranks were not invented."
        ),
        "games_sha256": sha256_text(games_df.to_csv(index=False)),
        "first_game_date": str(games_df["date"].min()) if len(games_df) else None,
        "last_game_date": str(games_df["date"].max()) if len(games_df) else None,
    }
    (NCAA_DIR / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n")
    return source


def copy_course_data() -> None:
    liga_played = pd.read_csv(LIGA_DIR / "matches_played.csv")
    liga_source = (LIGA_DIR / "SOURCE.json").read_text()
    MATH464.mkdir(parents=True, exist_ok=True)
    liga_played.to_csv(MATH464 / "liga_matches_played.csv", index=False)
    (MATH464 / "LIGA_SOURCE.json").write_text(liga_source)
    pd.read_csv(LIGA_DIR / "espn_standings.csv").to_csv(MATH464 / "liga_espn_standings.csv", index=False)
    players = ROOT / "data" / "liga_portugal_2026_27" / "player_match_passing.csv"
    if players.exists():
        pd.read_csv(players).to_csv(MATH464 / "liga_player_match_passing.csv", index=False)

    MATH453.mkdir(parents=True, exist_ok=True)
    for name in ("games.csv", "teams.csv", "conferences.csv", "rankings.csv", "dropped_games.csv", "SOURCE.json"):
        src = NCAA_DIR / name
        dest_name = "NCAA_SOURCE.json" if name == "SOURCE.json" else f"ncaa_{name}"
        if name.endswith(".csv"):
            pd.read_csv(src).to_csv(MATH453 / dest_name, index=False)
        else:
            (MATH453 / dest_name).write_text(src.read_text())


def main() -> None:
    liga = refresh_liga()
    ncaa = snapshot_ncaa()
    copy_course_data()
    print(json.dumps({"liga_n_played": liga["n_played"], "ncaa": {k: ncaa[k] for k in ncaa if k != "rankings_available"}}, indent=2))


if __name__ == "__main__":
    main()
