"""Fetch Liga Portugal 2025-26 passing data from the public pannadata Opta release.

Authored by Grok Bot.

Live FBref pages returned HTTP 403 from this environment, and archived FBref
HTML snapshots contained empty passing cells. The cleaned CSVs therefore come
from the publicly downloadable Opta parquet files published by pannadata:

https://github.com/peteowen1/pannadata/releases/tag/opta-latest

Competition: Primeira_Liga
Season: 2025-2026 (complete: 306 matches, 8 Aug 2025 to 16 May 2026)
"""

from __future__ import annotations


import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


import json
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import requests

from paths import CACHE, DATA

PLAYER_STATS_URL = (
    "https://github.com/peteowen1/pannadata/releases/download/opta-latest/opta_player_stats.parquet"
)
FIXTURES_URL = (
    "https://github.com/peteowen1/pannadata/releases/download/opta-latest/opta_fixtures.parquet"
)
PLAYER_STATS_PATH = CACHE / "opta_player_stats.parquet"
FIXTURES_PATH = CACHE / "opta_fixtures.parquet"

PLAYER_COLS = [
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
]


def download(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 1_000_000:
        print(f"Using cached {dest}")
        return
    print(f"Downloading {url}")
    with requests.get(url, stream=True, timeout=180) as response:
        response.raise_for_status()
        with dest.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1 << 20):
                if chunk:
                    handle.write(chunk)
    print(f"Saved {dest} ({dest.stat().st_size} bytes)")


def fill_count(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0)


def build_league_table(fixtures: pd.DataFrame) -> pd.DataFrame:
    rows = []
    played = fixtures[fixtures["match_status"].eq("Played")].copy()
    played["home_score"] = pd.to_numeric(played["home_score"], errors="coerce")
    played["away_score"] = pd.to_numeric(played["away_score"], errors="coerce")
    teams = sorted(set(played["home_team"]) | set(played["away_team"]))
    for team in teams:
        home = played[played["home_team"] == team]
        away = played[played["away_team"] == team]
        gf = int(home["home_score"].sum() + away["away_score"].sum())
        ga = int(home["away_score"].sum() + away["home_score"].sum())
        wins = int((home["home_score"] > home["away_score"]).sum() + (away["away_score"] > away["home_score"]).sum())
        draws = int((home["home_score"] == home["away_score"]).sum() + (away["away_score"] == away["home_score"]).sum())
        losses = int((home["home_score"] < home["away_score"]).sum() + (away["away_score"] < away["home_score"]).sum())
        points = 3 * wins + draws
        rows.append(
            {
                "fixture_team_name": team,
                "played": wins + draws + losses,
                "wins": wins,
                "draws": draws,
                "losses": losses,
                "goals_for": gf,
                "goals_against": ga,
                "goal_difference": gf - ga,
                "points": points,
            }
        )
    table = pd.DataFrame(rows).sort_values(
        ["points", "goal_difference", "goals_for"], ascending=False
    ).reset_index(drop=True)
    table["position"] = table.index + 1
    return table


# Fixture names and player-stats names differ slightly in the Opta feed.
TEAM_MAP = {
    "AVS Futebol": "AVS",
    "CD Nacional": "Nacional",
    "CD Santa Clara": "Santa Clara",
    "CD Tondela": "Tondela",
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


def main() -> None:
    download(PLAYER_STATS_URL, PLAYER_STATS_PATH)
    download(FIXTURES_URL, FIXTURES_PATH)

    player_match = pq.read_table(
        PLAYER_STATS_PATH,
        columns=PLAYER_COLS,
        filters=[("competition", "=", "Primeira_Liga"), ("season", "=", "2025-2026")],
    ).to_pandas()
    fixtures = pq.read_table(
        FIXTURES_PATH,
        filters=[("competition", "=", "Primeira_Liga"), ("season", "=", "2025-2026")],
    ).to_pandas()

    count_cols = [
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
    ]
    for col in count_cols:
        player_match[col] = fill_count(player_match[col])

    player_match = player_match[player_match["minsPlayed"] > 0].copy()
    player_match["pass_accuracy"] = player_match.apply(
        lambda r: (r["accuratePass"] / r["totalPass"]) if r["totalPass"] else pd.NA, axis=1
    )

    season_player_team = (
        player_match.groupby(["player_id", "team_name"], as_index=False)
        .agg(
            player_name=("player_name", lambda s: s.mode().iloc[0] if len(s.mode()) else s.iloc[0]),
            position=("position", lambda s: s.mode().iloc[0] if len(s.mode()) else s.iloc[0]),
            matches=("match_id", "nunique"),
            minutes=("minsPlayed", "sum"),
            passes_attempted=("totalPass", "sum"),
            passes_completed=("accuratePass", "sum"),
            key_passes=("totalAttAssist", "sum"),
            final_third_passes_attempted=("totalFinalThirdPasses", "sum"),
            final_third_passes_completed=("successfulFinalThirdPasses", "sum"),
            forward_passes=("fwdPass", "sum"),
            progressive_carries=("progressiveCarries", "sum"),
            big_chances_created=("bigChanceCreated", "sum"),
            assists=("goalAssist", "sum"),
        )
    )
    season_player_team["pass_accuracy"] = (
        season_player_team["passes_completed"] / season_player_team["passes_attempted"]
    ).where(season_player_team["passes_attempted"] > 0)

    season_player = (
        player_match.groupby(["player_id"], as_index=False)
        .agg(
            player_name=("player_name", lambda s: s.mode().iloc[0] if len(s.mode()) else s.iloc[0]),
            teams=("team_name", lambda s: " / ".join(sorted(set(s)))),
            position=("position", lambda s: s.mode().iloc[0] if len(s.mode()) else s.iloc[0]),
            matches=("match_id", "nunique"),
            minutes=("minsPlayed", "sum"),
            passes_attempted=("totalPass", "sum"),
            passes_completed=("accuratePass", "sum"),
            key_passes=("totalAttAssist", "sum"),
            final_third_passes_completed=("successfulFinalThirdPasses", "sum"),
            progressive_carries=("progressiveCarries", "sum"),
            assists=("goalAssist", "sum"),
        )
    )
    season_player["pass_accuracy"] = (
        season_player["passes_completed"] / season_player["passes_attempted"]
    ).where(season_player["passes_attempted"] > 0)

    team_passing = (
        season_player_team.groupby("team_name", as_index=False)
        .agg(
            players_used=("player_id", "nunique"),
            team_passes_attempted=("passes_attempted", "sum"),
            team_passes_completed=("passes_completed", "sum"),
            team_key_passes=("key_passes", "sum"),
            team_final_third_completed=("final_third_passes_completed", "sum"),
        )
    )
    team_passing["team_pass_accuracy"] = (
        team_passing["team_passes_completed"] / team_passing["team_passes_attempted"]
    )

    table = build_league_table(fixtures)
    table["team_name"] = table["fixture_team_name"].map(TEAM_MAP)
    if table["team_name"].isna().any():
        missing = table.loc[table["team_name"].isna(), "fixture_team_name"].tolist()
        raise RuntimeError(f"Unmapped fixture team names: {missing}")

    team = team_passing.merge(table, on="team_name", how="left")
    if team["points"].isna().any():
        raise RuntimeError("League table merge failed for some teams")

    player_match.to_csv(DATA / "player_match_passing.csv", index=False)
    season_player_team.to_csv(DATA / "player_team_season_passing.csv", index=False)
    season_player.to_csv(DATA / "player_season_passing.csv", index=False)
    team.to_csv(DATA / "team_season_passing_and_table.csv", index=False)
    fixtures.to_csv(DATA / "fixtures_2025_2026.csv", index=False)

    meta = {
        "source": "pannadata Opta GitHub release opta-latest",
        "player_stats_url": PLAYER_STATS_URL,
        "fixtures_url": FIXTURES_URL,
        "competition": "Primeira_Liga",
        "season": "2025-2026",
        "n_player_match_rows": int(len(player_match)),
        "n_matches": int(player_match["match_id"].nunique()),
        "n_players": int(season_player["player_id"].nunique()),
        "n_teams": int(team["team_name"].nunique()),
        "date_min": str(player_match["match_date"].min()),
        "date_max": str(player_match["match_date"].max()),
        "fbref_note": (
            "FBref live pages returned HTTP 403; Internet Archive snapshots of the "
            "2025-26 passing table had empty pass cells. Opta counts are used instead."
        ),
        "progressive_note": (
            "This Opta player_stats extract does not include FBref progressive-pass "
            "counts. Successful final-third passes and key passes are used as the "
            "available progression/chance-creation measures."
        ),
    }
    (DATA / "SOURCE.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
