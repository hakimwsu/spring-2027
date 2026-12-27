"""Multi-season panel, passing-style decomposition, and 2026-27 power tracker.

Authored by Grok Bot.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json
from math import ceil

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import statsmodels.formula.api as smf
from scipy import stats

from liga_lib import (
    PLAYER_STATS_PATH,
    TEAM_MAP_2025,
    TEAM_MAP_2026,
    download,
    fill_count,
    gini_coefficient,
    team_concentration,
    write_season_extract,
    PLAYER_STATS_URL,
    FIXTURES_URL,
    FIXTURES_PATH,
)
from paths import DATA, DATA_2026, DATA_HIST, FIGURES, OUTPUTS_ADV

HIST_SEASONS = ["2022-2023", "2023-2024", "2024-2025"]
STYLE_COLS = [
    "match_id",
    "match_date",
    "player_id",
    "player_name",
    "position",
    "team_name",
    "season",
    "minsPlayed",
    "totalPass",
    "accuratePass",
    "totalAttAssist",
    "successfulFinalThirdPasses",
    "totalFinalThirdPasses",
    "fwdPass",
    "totalLongBalls",
    "accurateLongBalls",
    "totalCross",
    "accurateCross",
    "touches",
    "backwardPass",
    "finalThirdEntries",
    "progressiveCarries",
]


def historical_team_map(season: str) -> dict[str, str]:
    base = dict(TEAM_MAP_2025)
    base.update(
        {
            "Boavista FC": "Boavista",
            "FC Arouca": "Arouca",
            "SC Farense": "Farense",
            "Farense": "Farense",
            "Portimonense SAD": "Portimonense",
            "Portimonense": "Portimonense",
            "FC Vizela": "Vizela",
            "Vizela": "Vizela",
            "GD Chaves": "Chaves",
            "FC Paços de Ferreira": "Paços de Ferreira",
            "Marítimo M.": "Marítimo",
            "CS Marítimo": "Marítimo",
        }
    )
    if season == "2026-2027":
        return TEAM_MAP_2026
    return base


def build_team_map(season: str) -> dict[str, str]:
    from liga_lib import load_season_frames

    player_match, fixtures = load_season_frames(season, force=False)
    player_teams = sorted(player_match["team_name"].dropna().unique())
    fixture_teams = sorted(set(fixtures["home_team"]).union(set(fixtures["away_team"])))
    mapping = historical_team_map(season)
    for fixture_name in fixture_teams:
        if fixture_name in mapping:
            continue
        hits = [t for t in player_teams if t.lower() in fixture_name.lower() or fixture_name.lower() in t.lower()]
        if len(hits) == 1:
            mapping[fixture_name] = hits[0]
        elif fixture_name in player_teams:
            mapping[fixture_name] = fixture_name
    return mapping


def extract_historical() -> dict:
    download(PLAYER_STATS_URL, PLAYER_STATS_PATH, force=False)
    download(FIXTURES_URL, FIXTURES_PATH, force=False)
    status = {}
    for season in HIST_SEASONS:
        dest = DATA_HIST / season.replace("-", "_")
        dest.mkdir(parents=True, exist_ok=True)
        try:
            team_map = build_team_map(season)
            meta = write_season_extract(season, dest, team_map, force=False)
            status[season] = meta
        except Exception as exc:
            status[season] = {"season": season, "error": str(exc), "usable": False}
    (DATA_HIST / "SOURCE.json").write_text(json.dumps(status, indent=2) + "\n")
    return status


def season_concentration(season_dir: Path, season: str) -> pd.DataFrame:
    player_team = pd.read_csv(season_dir / "player_team_season_passing.csv")
    conc = team_concentration(player_team)
    conc["season"] = season
    return conc


def longitudinal_panel() -> pd.DataFrame:
    frames = []
    mapping = {
        "2022-2023": DATA_HIST / "2022_2023",
        "2023-2024": DATA_HIST / "2023_2024",
        "2024-2025": DATA_HIST / "2024_2025",
        "2025-2026": DATA,
        "2026-2027": DATA_2026,
    }
    for season, folder in mapping.items():
        path = folder / "player_team_season_passing.csv"
        if not path.exists():
            continue
        frames.append(season_concentration(folder, season))
    panel = pd.concat(frames, ignore_index=True)
    panel.to_csv(OUTPUTS_ADV / "longitudinal_concentration_panel.csv", index=False)
    stability = []
    seasons = sorted(panel["season"].unique())
    for metric in ("top1_share", "top3_share", "pass_hhi", "pass_gini"):
        for a, b in zip(seasons, seasons[1:]):
            left = panel[panel["season"] == a][["team_name", metric]]
            right = panel[panel["season"] == b][["team_name", metric]]
            merged = left.merge(right, on="team_name", suffixes=("_t", "_t1"))
            if len(merged) < 5:
                continue
            r, p = stats.pearsonr(merged[f"{metric}_t"], merged[f"{metric}_t1"])
            stability.append(
                {
                    "metric": metric,
                    "season_t": a,
                    "season_t1": b,
                    "n_overlap_teams": int(len(merged)),
                    "pearson_r": float(r),
                    "pearson_p": float(p),
                }
            )
    stab = pd.DataFrame(stability)
    stab.to_csv(OUTPUTS_ADV / "concentration_stability.csv", index=False)
    return panel


def player_volume_stability() -> pd.DataFrame:
    rows = []
    seasons = {
        "2024-2025": DATA_HIST / "2024_2025" / "player_season_passing.csv",
        "2025-2026": DATA / "player_season_passing.csv",
        "2026-2027": DATA_2026 / "player_season_passing.csv",
    }
    frames = {}
    for season, path in seasons.items():
        if path.exists():
            df = pd.read_csv(path)
            df["passes_p90"] = np.where(df["minutes"] > 0, 90.0 * df["passes_attempted"] / df["minutes"], np.nan)
            frames[season] = df[df["minutes"] >= 450][["player_id", "player_name", "passes_p90"]]
    keys = list(frames)
    for a, b in zip(keys, keys[1:]):
        merged = frames[a].merge(frames[b], on="player_id", suffixes=("_t", "_t1"))
        if len(merged) < 10:
            continue
        r, p = stats.pearsonr(merged["passes_p90_t"], merged["passes_p90_t1"])
        rows.append(
            {
                "season_t": a,
                "season_t1": b,
                "n_players": int(len(merged)),
                "pearson_r": float(r),
                "pearson_p": float(p),
            }
        )
    table = pd.DataFrame(rows)
    table.to_csv(OUTPUTS_ADV / "player_p90_stability.csv", index=False)
    return table


def empirical_bayes_priors() -> pd.DataFrame:
    """Shrink team strength toward the historical promoted-club mean."""
    hist_points = []
    for season, folder in (
        ("2022-2023", DATA_HIST / "2022_2023"),
        ("2023-2024", DATA_HIST / "2023_2024"),
        ("2024-2025", DATA_HIST / "2024_2025"),
        ("2025-2026", DATA),
    ):
        path = folder / "team_season_passing_and_table.csv"
        if path.exists():
            df = pd.read_csv(path)
            df["season"] = season
            hist_points.append(df[["season", "team_name", "points", "played"]])
    hist = pd.concat(hist_points, ignore_index=True)
    # Promoted clubs: present in season t but not in season t-1.
    promoted_points = []
    seasons = ["2023-2024", "2024-2025", "2025-2026"]
    prev = {"2023-2024": "2022-2023", "2024-2025": "2023-2024", "2025-2026": "2024-2025"}
    for season in seasons:
        now = set(hist.loc[hist["season"] == season, "team_name"])
        before = set(hist.loc[hist["season"] == prev[season], "team_name"])
        promoted = now - before
        promoted_points.extend(hist.loc[(hist["season"] == season) & (hist["team_name"].isin(promoted)), "points"].tolist())
    promo_mean = float(np.mean(promoted_points)) if promoted_points else float(hist["points"].mean())
    league_mean = float(hist.loc[hist["season"] == "2025-2026", "points"].mean())
    current = pd.read_csv(DATA_2026 / "team_season_passing_and_table.csv")
    prior = pd.read_csv(DATA / "team_season_passing_and_table.csv")[["team_name", "points"]].rename(columns={"points": "prior_points_raw"})
    merged = current.merge(prior, on="team_name", how="left")
    # Empirical Bayes: weight = played / (played + 10) toward observed prior or promoted mean.
    rows = []
    for _, row in merged.iterrows():
        promoted = pd.isna(row["prior_points_raw"])
        raw = promo_mean if promoted else float(row["prior_points_raw"])
        target = promo_mean if promoted else league_mean
        weight = 34.0 / (34.0 + 10.0) if not promoted else 0.0
        eb = weight * raw + (1.0 - weight) * target
        rows.append(
            {
                "team_name": row["team_name"],
                "promoted_2026_27": bool(promoted),
                "prior_points_raw": None if promoted else float(row["prior_points_raw"]),
                "promoted_prior_mean": promo_mean,
                "eb_prior_points": float(eb),
                "current_points": int(row["points"]),
            }
        )
    table = pd.DataFrame(rows)
    table.to_csv(OUTPUTS_ADV / "empirical_bayes_priors_2026_27.csv", index=False)
    payload = {
        "n_historical_promoted_club_seasons": len(promoted_points),
        "promoted_mean_points": promo_mean,
        "league_mean_2025_26": league_mean,
        "promoted_points_sample": promoted_points,
    }
    (OUTPUTS_ADV / "empirical_bayes_meta.json").write_text(json.dumps(payload, indent=2) + "\n")
    return table


def style_decomposition() -> dict:
    download(PLAYER_STATS_URL, PLAYER_STATS_PATH, force=False)
    schema_cols = pq.read_schema(PLAYER_STATS_PATH).names
    available = [c for c in STYLE_COLS if c in schema_cols]
    missing = [c for c in STYLE_COLS if c not in schema_cols]
    frames = []
    for season in ("2024-2025", "2025-2026", "2026-2027"):
        df = pq.read_table(
            PLAYER_STATS_PATH,
            columns=available,
            filters=[("competition", "=", "Primeira_Liga"), ("season", "=", season)],
        ).to_pandas()
        df = df[pd.to_numeric(df["minsPlayed"], errors="coerce").fillna(0) > 0].copy()
        for col in available:
            if col not in {"match_id", "match_date", "player_id", "player_name", "position", "team_name", "season"}:
                df[col] = fill_count(df[col])
        team = df.groupby("team_name", as_index=False).agg(
            passes=("totalPass", "sum"),
            completed=("accuratePass", "sum"),
            key_passes=("totalAttAssist", "sum"),
            final_third_completed=("successfulFinalThirdPasses", "sum"),
            forward_passes=("fwdPass", "sum") if "fwdPass" in df.columns else ("totalPass", "sum"),
            long_balls=("totalLongBalls", "sum") if "totalLongBalls" in df.columns else ("totalPass", "sum"),
            crosses=("totalCross", "sum") if "totalCross" in df.columns else ("totalPass", "sum"),
            touches=("touches", "sum") if "touches" in df.columns else ("totalPass", "sum"),
            backward_passes=("backwardPass", "sum") if "backwardPass" in df.columns else ("totalPass", "sum"),
            final_third_entries=("finalThirdEntries", "sum") if "finalThirdEntries" in df.columns else ("totalPass", "sum"),
        )
        # Recycling proxy: completed share and backward-pass share. Progression: final-third and forward.
        team["accuracy"] = team["completed"] / team["passes"]
        team["final_third_share"] = team["final_third_completed"] / team["passes"]
        team["forward_share"] = team["forward_passes"] / team["passes"]
        team["long_ball_share"] = team["long_balls"] / team["passes"]
        team["cross_share"] = team["crosses"] / team["passes"]
        team["backward_share"] = team["backward_passes"] / team["passes"]
        team["season"] = season
        frames.append(team)
    style = pd.concat(frames, ignore_index=True)
    style.to_csv(OUTPUTS_ADV / "passing_style_team_season.csv", index=False)

    results = {}
    for season, folder in (
        ("2025-2026", DATA / "team_season_passing_and_table.csv"),
        ("2026-2027", DATA_2026 / "team_season_passing_and_table.csv"),
        ("2024-2025", DATA_HIST / "2024_2025" / "team_season_passing_and_table.csv"),
    ):
        if not Path(folder).exists():
            continue
        table = pd.read_csv(folder)[["team_name", "points"]]
        merged = style[style["season"] == season].merge(table, on="team_name", how="inner")
        if len(merged) < 8:
            continue
        fit = smf.ols(
            "points ~ passes + accuracy + final_third_share + forward_share + long_ball_share + backward_share",
            data=merged,
        ).fit()
        results[season] = {
            "n": int(fit.nobs),
            "r_squared": float(fit.rsquared),
            "params": {k: float(v) for k, v in fit.params.items()},
            "pvalues": {k: float(v) for k, v in fit.pvalues.items()},
        }
        with open(OUTPUTS_ADV / f"style_ols_{season.replace('-', '_')}.txt", "w") as handle:
            handle.write(fit.summary().as_text() + "\n")
    payload = {"available_columns": available, "missing_columns": missing, "models": results}
    (OUTPUTS_ADV / "passing_style_summary.json").write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def power_and_tracker() -> dict:
    summary = json.loads((OUTPUTS_ADV / "2026_27_summary.json").read_text())
    match = pd.read_csv(OUTPUTS_ADV / "2026_27_match_level.csv")
    fit = smf.ols("points ~ top1_played + possession_proxy + home", data=match.dropna(subset=["possession_proxy"])).fit()
    coef = float(fit.params.get("top1_played[T.True]", np.nan))
    se = float(fit.bse.get("top1_played[T.True]", np.nan))
    n = int(fit.nobs)
    # Two-sided 80% power at alpha 0.05: n_needed based on observed SE scaling with 1/sqrt(n).
    z_a = stats.norm.ppf(0.975)
    z_b = stats.norm.ppf(0.80)
    if np.isfinite(coef) and np.isfinite(se) and se > 0 and coef != 0:
        n_needed = int(ceil(n * ((z_a + z_b) * se / abs(coef)) ** 2))
    else:
        n_needed = None
    remaining_team_matches = None if n_needed is None else max(0, n_needed - n)
    remaining_fixtures = None if remaining_team_matches is None else int(ceil(remaining_team_matches / 2))
    remaining_matchweeks = None if remaining_fixtures is None else int(ceil(remaining_fixtures / 9))
    fixtures = pd.read_csv(DATA_2026 / "fixtures_2026_2027.csv")
    played = fixtures[fixtures["match_status"].eq("Played")]
    tracker = (
        played.groupby("match_week", as_index=False)
        .agg(matches_played=("match_id", "nunique"), date_min=("match_date", "min"), date_max=("match_date", "max"))
        .sort_values("match_week")
    )
    tracker.to_csv(OUTPUTS_ADV / "matchweek_tracker_2026_27.csv", index=False)
    payload = {
        "n_team_matches": n,
        "coef_top1_played": coef,
        "se_top1_played": se,
        "p_top1_played": float(fit.pvalues.get("top1_played[T.True]", np.nan)),
        "alpha": 0.05,
        "power": 0.80,
        "n_team_matches_needed": n_needed,
        "additional_team_matches_needed": remaining_team_matches,
        "additional_fixtures_needed": remaining_fixtures,
        "additional_matchweeks_needed": remaining_matchweeks,
        "matches_played": int(played["match_id"].nunique()),
        "matches_remaining_in_season": int((fixtures["match_status"] != "Played").sum()),
        "refresh_note": "2026-27 refresh on 27 December 2026 still showed 134 played matches through 22 December 2026.",
    }
    (OUTPUTS_ADV / "power_analysis_2026_27.json").write_text(json.dumps(payload, indent=2) + "\n")
    md = [
        "# Liga Portugal 2026-27 matchweek tracker",
        "",
        "Authored by Grok Bot. Counts come from the pannadata Opta fixture extract. No results were invented.",
        "",
        f"- Played matches: **{payload['matches_played']}**",
        f"- Remaining scheduled fixtures: **{payload['matches_remaining_in_season']}**",
        f"- Leading-passer match effect: **{coef:.3f}** points (SE {se:.3f}, p = {payload['p_top1_played']:.3f})",
        f"- Team-matches needed for 80% power at α = 0.05: **{n_needed}**",
        f"- Additional fixtures needed: **{remaining_fixtures}**",
        f"- Additional matchweeks needed: **{remaining_matchweeks}**",
        "",
        "Refresh after each round:",
        "",
        "```bash",
        "python3 liga-portugal-passing/scripts/refresh_season.py --force",
        "python3 liga-portugal-passing/scripts/04_advanced_analysis.py",
        "python3 liga-portugal-passing/scripts/06_multiseason_maxout.py",
        "```",
        "",
        "| Matchweek | Matches played | First date | Last date |",
        "| ---: | ---: | --- | --- |",
    ]
    for _, row in tracker.iterrows():
        md.append(f"| {row['match_week']} | {int(row['matches_played'])} | {row['date_min']} | {row['date_max']} |")
    (OUTPUTS_ADV / "MATCHWEEK_TRACKER.md").write_text("\n".join(md) + "\n")
    (Path(__file__).resolve().parents[1] / "MATCHWEEK_TRACKER.md").write_text("\n".join(md) + "\n")
    return payload


def make_figures(panel: pd.DataFrame) -> None:
    fig_data = panel.groupby("season")[["top1_share", "pass_gini"]].mean()
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.plot(fig_data.index, fig_data["top1_share"], marker="o", label="Mean top-1 share")
    ax.plot(fig_data.index, fig_data["pass_gini"], marker="o", label="Mean Gini")
    ax.set_title("Year-to-year passing concentration, Primeira Liga")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "13_longitudinal_concentration.png", dpi=160)
    plt.close(fig)


def main() -> None:
    hist = extract_historical()
    panel = longitudinal_panel()
    players = player_volume_stability()
    eb = empirical_bayes_priors()
    style = style_decomposition()
    power = power_and_tracker()
    make_figures(panel)
    summary = {
        "historical_status": {k: {kk: vv for kk, vv in (v.items() if isinstance(v, dict) else []) if kk != "error"} | ({"error": v.get("error")} if isinstance(v, dict) and "error" in v else {}) for k, v in hist.items()},
        "n_panel_rows": int(len(panel)),
        "player_stability": players.to_dict(orient="records"),
        "n_eb_teams": int(len(eb)),
        "style_models": list(style.get("models", {})),
        "power": power,
    }
    (OUTPUTS_ADV / "multiseason_summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
