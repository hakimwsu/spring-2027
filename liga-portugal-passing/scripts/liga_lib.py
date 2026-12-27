"""Shared Liga Portugal fetch, cleaning, and metric helpers.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import requests

from paths import CACHE, DATA, DATA_2026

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
    "gameStarted",
]

TEAM_MAP_2025 = {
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

TEAM_MAP_2026 = {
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

POSITION_GROUP = {
    "Goalkeeper": "Goalkeeper",
    "Defender": "Defender",
    "Wing Back": "Defender",
    "Defensive Midfielder": "Midfielder",
    "Midfielder": "Midfielder",
    "Attacking Midfielder": "Midfielder",
    "Striker": "Forward",
    "Substitute": "Substitute",
}


def download(url: str, dest: Path, force: bool = False) -> None:
    if dest.exists() and dest.stat().st_size > 1_000_000 and not force:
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


def gini_coefficient(values: np.ndarray) -> float:
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return float("nan")
    if np.allclose(x, 0):
        return 0.0
    x = np.sort(x)
    n = len(x)
    index = np.arange(1, n + 1)
    return float((2.0 * np.sum(index * x) / (n * np.sum(x))) - (n + 1) / n)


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


def load_season_frames(season: str, force: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    download(PLAYER_STATS_URL, PLAYER_STATS_PATH, force=force)
    download(FIXTURES_URL, FIXTURES_PATH, force=force)
    player_match = pq.read_table(
        PLAYER_STATS_PATH,
        columns=PLAYER_COLS,
        filters=[("competition", "=", "Primeira_Liga"), ("season", "=", season)],
    ).to_pandas()
    fixtures = pq.read_table(
        FIXTURES_PATH,
        filters=[("competition", "=", "Primeira_Liga"), ("season", "=", season)],
    ).to_pandas()
    return player_match, fixtures


def clean_player_match(player_match: pd.DataFrame) -> pd.DataFrame:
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
    out = player_match.copy()
    for col in count_cols:
        out[col] = fill_count(out[col])
    out = out[out["minsPlayed"] > 0].copy()
    out["pass_accuracy"] = out.apply(
        lambda r: (r["accuratePass"] / r["totalPass"]) if r["totalPass"] else pd.NA, axis=1
    )
    return out


def modal_role(positions: pd.Series) -> str:
    roles = positions.dropna().astype(str)
    non_sub = roles[roles.ne("Substitute") & roles.ne("")]
    source = non_sub if len(non_sub) else roles
    if source.empty:
        return "Unknown"
    mode = source.mode()
    raw = mode.iloc[0] if len(mode) else source.iloc[0]
    return POSITION_GROUP.get(raw, raw)


def aggregate_season(player_match: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    season_player_team = (
        player_match.groupby(["player_id", "team_name"], as_index=False)
        .agg(
            player_name=("player_name", lambda s: s.mode().iloc[0] if len(s.mode()) else s.iloc[0]),
            position=("position", modal_role),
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
    season_player_team["passes_attempted_p90"] = np.where(
        season_player_team["minutes"] > 0,
        90.0 * season_player_team["passes_attempted"] / season_player_team["minutes"],
        np.nan,
    )
    season_player_team["key_passes_p90"] = np.where(
        season_player_team["minutes"] > 0,
        90.0 * season_player_team["key_passes"] / season_player_team["minutes"],
        np.nan,
    )
    season_player_team["final_third_completed_p90"] = np.where(
        season_player_team["minutes"] > 0,
        90.0 * season_player_team["final_third_passes_completed"] / season_player_team["minutes"],
        np.nan,
    )

    season_player = (
        player_match.groupby(["player_id"], as_index=False)
        .agg(
            player_name=("player_name", lambda s: s.mode().iloc[0] if len(s.mode()) else s.iloc[0]),
            teams=("team_name", lambda s: " / ".join(sorted(set(s)))),
            position=("position", modal_role),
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
    return season_player_team, season_player, team_passing


def team_concentration(player_team: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for team, group in player_team.groupby("team_name"):
        group = group.sort_values("passes_attempted", ascending=False)
        total = float(group["passes_attempted"].sum())
        shares = (group["passes_attempted"] / total).to_numpy() if total else np.zeros(len(group))
        top1 = group.iloc[0]
        rows.append(
            {
                "team_name": team,
                "top1_player": top1["player_name"],
                "top1_player_id": top1["player_id"],
                "top1_passes": int(top1["passes_attempted"]),
                "top1_share": float(top1["passes_attempted"] / total) if total else None,
                "top3_players": " | ".join(group.head(3)["player_name"].tolist()),
                "top3_share": float(group.head(3)["passes_attempted"].sum() / total) if total else None,
                "pass_hhi": float(np.sum(shares ** 2)),
                "pass_gini": gini_coefficient(group["passes_attempted"].to_numpy()),
                "share_sum": float(np.sum(shares)),
                "n_players_with_passes": int((group["passes_attempted"] > 0).sum()),
            }
        )
    return pd.DataFrame(rows)


def write_season_extract(season: str, dest: Path, team_map: dict[str, str], force: bool = False) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    player_match, fixtures = load_season_frames(season, force=force)
    player_match = clean_player_match(player_match)
    season_player_team, season_player, team_passing = aggregate_season(player_match)
    played = fixtures[fixtures["match_status"].eq("Played")].copy()
    table = build_league_table(played)
    table["team_name"] = table["fixture_team_name"].map(team_map)
    if table["team_name"].isna().any():
        missing = table.loc[table["team_name"].isna(), "fixture_team_name"].tolist()
        raise RuntimeError(f"Unmapped fixture team names for {season}: {missing}")
    team = team_passing.merge(table, on="team_name", how="left")
    if team["points"].isna().any():
        raise RuntimeError(f"League table merge failed for {season}")

    slug = season.replace("-", "_")
    player_match.to_csv(dest / "player_match_passing.csv", index=False)
    season_player_team.to_csv(dest / "player_team_season_passing.csv", index=False)
    season_player.to_csv(dest / "player_season_passing.csv", index=False)
    team.to_csv(dest / "team_season_passing_and_table.csv", index=False)
    fixtures.to_csv(dest / f"fixtures_{slug}.csv", index=False)
    meta = {
        "source": "pannadata Opta GitHub release opta-latest",
        "player_stats_url": PLAYER_STATS_URL,
        "fixtures_url": FIXTURES_URL,
        "competition": "Primeira_Liga",
        "season": season,
        "n_player_match_rows": int(len(player_match)),
        "n_matches_with_player_stats": int(player_match["match_id"].nunique()),
        "n_played_fixtures": int(len(played)),
        "n_scheduled_fixtures": int(len(fixtures)),
        "n_players": int(season_player["player_id"].nunique()),
        "n_teams": int(team["team_name"].nunique()),
        "date_min": str(player_match["match_date"].min()) if len(player_match) else None,
        "date_max": str(player_match["match_date"].max()) if len(player_match) else None,
        "complete": int(len(played)) == 306 and int(player_match["match_id"].nunique()) == 306,
    }
    (dest / "SOURCE.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta


def season_dirs() -> dict[str, Path]:
    return {"2025-2026": DATA, "2026-2027": DATA_2026}
