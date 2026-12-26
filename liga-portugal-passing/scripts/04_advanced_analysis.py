"""A-grade passing contribution metrics, match impact, and regression diagnostics.

Authored by Grok Bot.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_squared_error
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.outliers_influence import variance_inflation_factor

from liga_lib import TEAM_MAP_2025, TEAM_MAP_2026, gini_coefficient, modal_role, team_concentration
from paths import DATA, DATA_2026, OUTPUTS_ADV

MIN_MINUTES_Z = 450


def load_season(season: str) -> dict[str, pd.DataFrame]:
    root = DATA if season == "2025-2026" else DATA_2026
    fixtures_name = "fixtures_2025_2026.csv" if season == "2025-2026" else "fixtures_2026_2027.csv"
    return {
        "player_match": pd.read_csv(root / "player_match_passing.csv"),
        "player_team": pd.read_csv(root / "player_team_season_passing.csv"),
        "players": pd.read_csv(root / "player_season_passing.csv"),
        "teams": pd.read_csv(root / "team_season_passing_and_table.csv"),
        "fixtures": pd.read_csv(root / fixtures_name),
        "team_map": TEAM_MAP_2025 if season == "2025-2026" else TEAM_MAP_2026,
    }


def add_roles(player_match: pd.DataFrame, player_team: pd.DataFrame) -> pd.DataFrame:
    roles = (
        player_match.groupby(["player_id", "team_name"])["position"]
        .apply(modal_role)
        .rename("role")
        .reset_index()
    )
    out = player_team.merge(roles, on=["player_id", "team_name"], how="left")
    out["role"] = out["role"].fillna("Unknown")
    if "passes_attempted_p90" not in out.columns:
        out["passes_attempted_p90"] = np.where(out["minutes"] > 0, 90.0 * out["passes_attempted"] / out["minutes"], np.nan)
        out["key_passes_p90"] = np.where(out["minutes"] > 0, 90.0 * out["key_passes"] / out["minutes"], np.nan)
        out["final_third_completed_p90"] = np.where(
            out["minutes"] > 0, 90.0 * out["final_third_passes_completed"] / out["minutes"], np.nan
        )
    return out


def position_zscores(player_team: pd.DataFrame) -> pd.DataFrame:
    metrics = [
        "passes_attempted_p90",
        "pass_accuracy",
        "key_passes_p90",
        "final_third_completed_p90",
    ]
    frame = player_team[player_team["minutes"] >= MIN_MINUTES_Z].copy()
    frame = frame[frame["role"].isin(["Defender", "Midfielder", "Forward"])]
    for metric in metrics:
        frame[f"{metric}_z"] = frame.groupby("role")[metric].transform(
            lambda s: (s - s.mean()) / s.std(ddof=0) if s.std(ddof=0) else 0.0
        )
    return frame.sort_values("passes_attempted_p90_z", ascending=False)


def match_table(player_match: pd.DataFrame, fixtures: pd.DataFrame, team_map: dict[str, str]) -> pd.DataFrame:
    played = fixtures[fixtures["match_status"].eq("Played")].copy()
    played["home_team_short"] = played["home_team"].map(team_map)
    played["away_team_short"] = played["away_team"].map(team_map)
    team_match = (
        player_match.groupby(["match_id", "team_name"], as_index=False)
        .agg(team_passes=("totalPass", "sum"), team_completed=("accuratePass", "sum"), n_players=("player_id", "nunique"))
    )
    rows = []
    for _, fx in played.iterrows():
        home = fx["home_team_short"]
        away = fx["away_team_short"]
        if pd.isna(home) or pd.isna(away):
            continue
        hs = float(fx["home_score"])
        aws = float(fx["away_score"])
        home_pts = 3 if hs > aws else 1 if hs == aws else 0
        away_pts = 3 if aws > hs else 1 if hs == aws else 0
        home_passes = team_match.loc[(team_match["match_id"] == fx["match_id"]) & (team_match["team_name"] == home), "team_passes"]
        away_passes = team_match.loc[(team_match["match_id"] == fx["match_id"]) & (team_match["team_name"] == away), "team_passes"]
        hp = float(home_passes.iloc[0]) if len(home_passes) else np.nan
        ap = float(away_passes.iloc[0]) if len(away_passes) else np.nan
        total = hp + ap if pd.notna(hp) and pd.notna(ap) else np.nan
        rows.append(
            {
                "match_id": fx["match_id"],
                "match_date": fx["match_date"],
                "team_name": home,
                "opponent": away,
                "home": 1,
                "goals_for": hs,
                "goals_against": aws,
                "goal_difference": hs - aws,
                "points": home_pts,
                "team_passes": hp,
                "opp_passes": ap,
                "possession_proxy": hp / total if total else np.nan,
            }
        )
        rows.append(
            {
                "match_id": fx["match_id"],
                "match_date": fx["match_date"],
                "team_name": away,
                "opponent": home,
                "home": 0,
                "goals_for": aws,
                "goals_against": hs,
                "goal_difference": aws - hs,
                "points": away_pts,
                "team_passes": ap,
                "opp_passes": hp,
                "possession_proxy": ap / total if total else np.nan,
            }
        )
    return pd.DataFrame(rows)


def top_passer_impact(player_match: pd.DataFrame, conc: pd.DataFrame, matches: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    leaders = conc[["team_name", "top1_player_id", "top1_player"]].copy()
    appearances = player_match.merge(leaders, on="team_name", how="left")
    leader_rows = appearances[appearances["player_id"] == appearances["top1_player_id"]].copy()
    leader_match = leader_rows.groupby(["team_name", "match_id"], as_index=False).agg(
        top1_minutes=("minsPlayed", "sum"),
        top1_passes=("totalPass", "sum"),
    )
    medians = leader_match.groupby("team_name")["top1_passes"].median().rename("top1_median_passes")
    merged = matches.merge(leaders, on="team_name", how="left").merge(leader_match, on=["team_name", "match_id"], how="left")
    merged = merged.merge(medians, on="team_name", how="left")
    merged["top1_played"] = merged["top1_minutes"].fillna(0) > 0
    merged["top1_above_median"] = merged["top1_played"] & (merged["top1_passes"] >= merged["top1_median_passes"])

    summary_rows = []
    for team, group in merged.groupby("team_name"):
        played = group[group["top1_played"]]
        missed = group[~group["top1_played"]]
        high = group[group["top1_above_median"]]
        low = group[group["top1_played"] & ~group["top1_above_median"]]
        summary_rows.append(
            {
                "team_name": team,
                "top1_player": group["top1_player"].iloc[0],
                "matches": int(len(group)),
                "matches_top1_played": int(played.shape[0]),
                "matches_top1_missed": int(missed.shape[0]),
                "points_when_played": float(played["points"].mean()) if len(played) else np.nan,
                "points_when_missed": float(missed["points"].mean()) if len(missed) else np.nan,
                "gd_when_played": float(played["goal_difference"].mean()) if len(played) else np.nan,
                "gd_when_missed": float(missed["goal_difference"].mean()) if len(missed) else np.nan,
                "passes_when_played": float(played["team_passes"].mean()) if len(played) else np.nan,
                "passes_when_missed": float(missed["team_passes"].mean()) if len(missed) else np.nan,
                "points_above_median": float(high["points"].mean()) if len(high) else np.nan,
                "points_below_median": float(low["points"].mean()) if len(low) else np.nan,
                "gd_above_median": float(high["goal_difference"].mean()) if len(high) else np.nan,
                "gd_below_median": float(low["goal_difference"].mean()) if len(low) else np.nan,
                "passes_above_median": float(high["team_passes"].mean()) if len(high) else np.nan,
                "passes_below_median": float(low["team_passes"].mean()) if len(low) else np.nan,
            }
        )
    return merged, pd.DataFrame(summary_rows)


def vif_table(frame: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    x = frame[cols].dropna().astype(float)
    x = sm.add_constant(x)
    rows = []
    for i, name in enumerate(x.columns):
        if name == "const":
            continue
        rows.append({"term": name, "vif": float(variance_inflation_factor(x.values, i))})
    return pd.DataFrame(rows)


def loo_rmse(frame: pd.DataFrame, formula: str) -> dict:
    preds = []
    actual = []
    teams = frame["team_name"].tolist()
    for team in teams:
        train = frame[frame["team_name"] != team]
        test = frame[frame["team_name"] == team]
        fit = smf.ols(formula, data=train).fit()
        pred = fit.predict(test)
        preds.append(float(pred.iloc[0]))
        actual.append(float(test["points"].iloc[0]))
    return {
        "n": len(teams),
        "loo_rmse": float(np.sqrt(mean_squared_error(actual, preds))),
        "predictions": [{"team_name": t, "actual": a, "pred": p} for t, a, p in zip(teams, actual, preds)],
    }


def ridge_fit(frame: pd.DataFrame, features: list[str]) -> dict:
    data = frame.dropna(subset=features + ["points"]).copy()
    scaler = StandardScaler()
    x = scaler.fit_transform(data[features])
    y = data["points"].to_numpy()
    model = RidgeCV(alphas=np.logspace(-3, 3, 25))
    model.fit(x, y)
    return {
        "alpha": float(model.alpha_),
        "r_squared": float(model.score(x, y)),
        "coefficients_standardised": {f: float(c) for f, c in zip(features, model.coef_)},
        "intercept": float(model.intercept_),
    }


def prior_points(season: str) -> pd.DataFrame:
    # Squad-strength control: previous complete season points from the same Opta fixtures file.
    fixtures = pd.read_parquet("/tmp/opta/opta_fixtures.parquet")
    prev = "2024-2025" if season == "2025-2026" else "2025-2026"
    team_map = TEAM_MAP_2025 if prev == "2025-2026" else {
        **TEAM_MAP_2025,
        "FC Arouca": "Arouca",
    }
    # 2024-25 promoted/relegated names still map through the 2025 dictionary where possible.
    fx = fixtures[(fixtures["competition"] == "Primeira_Liga") & (fixtures["season"] == prev)].copy()
    from liga_lib import build_league_table

    table = build_league_table(fx[fx["match_status"].eq("Played")])
    extra_map = {
        "Boavista FC": "Boavista",
        "FC Porto": "Porto",
        "SL Benfica": "Benfica",
        "Sporting Clube de Portugal": "Sporting CP",
        "Sporting Braga": "Sporting Braga",
        "Vitória SC Guimarães": "Vitória Guimarães",
        "FC Famalicão": "Famalicão",
        "Moreirense FC": "Moreirense",
        "Gil Vicente FC": "Gil Vicente",
        "FC Arouca": "Arouca",
        "GD Estoril Praia": "Estoril",
        "Rio Ave FC": "Rio Ave",
        "Casa Pia AC": "Casa Pia",
        "CD Nacional": "Nacional",
        "CD Santa Clara": "Santa Clara",
        "Farense": "Farense",
        "SC Farense": "Farense",
        "AVS Futebol": "AVS",
        "FC Alverca": "Alverca",
        "CD Tondela": "Tondela",
        "Club Foot Estrela": "Estrela",
        "Estoril Praia": "Estoril",
    }
    table["team_name"] = table["fixture_team_name"].map({**extra_map, **team_map})
    table = table.dropna(subset=["team_name"])
    return table[["team_name", "points"]].rename(columns={"points": "prior_points"})


def analyse_season(season: str) -> dict:
    data = load_season(season)
    player_match = data["player_match"]
    player_team = add_roles(player_match, data["player_team"])
    conc = team_concentration(player_team).merge(data["teams"], on="team_name", how="left")
    zscores = position_zscores(player_team)
    matches = match_table(player_match, data["fixtures"], data["team_map"])
    match_detail, impact = top_passer_impact(player_match, conc, matches)
    prior = prior_points(season)
    team = conc.merge(prior, on="team_name", how="left")
    team["prior_points"] = team["prior_points"].fillna(team["prior_points"].median())
    team["possession_proxy_season"] = team["team_passes_attempted"] / team["team_passes_attempted"].mean()

    prefix = "2025_26" if season == "2025-2026" else "2026_27"
    conc.to_csv(OUTPUTS_ADV / f"{prefix}_team_concentration.csv", index=False)
    zscores.to_csv(OUTPUTS_ADV / f"{prefix}_position_zscores.csv", index=False)
    match_detail.to_csv(OUTPUTS_ADV / f"{prefix}_match_level.csv", index=False)
    impact.to_csv(OUTPUTS_ADV / f"{prefix}_top_passer_impact.csv", index=False)

    season_formula = "points ~ top1_share + team_passes_attempted + team_pass_accuracy + prior_points"
    season_fit = smf.ols(season_formula, data=team).fit()
    match_formula = "points ~ top1_played + possession_proxy + home"
    match_fit = smf.ols(match_formula, data=match_detail.dropna(subset=["possession_proxy"])).fit()
    match_volume_formula = "team_passes ~ top1_played + possession_proxy + home"
    match_volume_fit = smf.ols(match_volume_formula, data=match_detail.dropna(subset=["possession_proxy", "team_passes"])).fit()

    vif = vif_table(team, ["top1_share", "team_passes_attempted", "team_pass_accuracy", "prior_points"])
    vif.to_csv(OUTPUTS_ADV / f"{prefix}_vif.csv", index=False)
    loo = loo_rmse(team, season_formula)
    ridge = ridge_fit(team, ["top1_share", "top3_share", "pass_hhi", "pass_gini", "team_passes_attempted", "team_pass_accuracy", "prior_points"])

    with open(OUTPUTS_ADV / f"{prefix}_season_ols.txt", "w") as handle:
        handle.write(season_fit.summary().as_text() + "\n")
    with open(OUTPUTS_ADV / f"{prefix}_match_ols.txt", "w") as handle:
        handle.write(match_fit.summary().as_text() + "\n")
        handle.write("\n")
        handle.write(match_volume_fit.summary().as_text() + "\n")

    conf = season_fit.conf_int()
    payload = {
        "season": season,
        "n_teams": int(team["team_name"].nunique()),
        "n_matches": int(match_detail["match_id"].nunique()),
        "mean_top1_share": float(conc["top1_share"].mean()),
        "mean_top3_share": float(conc["top3_share"].mean()),
        "mean_hhi": float(conc["pass_hhi"].mean()),
        "mean_gini": float(conc["pass_gini"].mean()),
        "share_sums_ok": bool(np.allclose(conc["share_sum"], 1.0)),
        "gini_bounds_ok": bool(((conc["pass_gini"] >= -1e-9) & (conc["pass_gini"] <= 1 + 1e-9)).all()),
        "hhi_bounds_ok": bool(((conc["pass_hhi"] > 0) & (conc["pass_hhi"] <= 1 + 1e-9)).all()),
        "season_ols": {
            "formula": season_formula,
            "n": int(season_fit.nobs),
            "r_squared": float(season_fit.rsquared),
            "adj_r_squared": float(season_fit.rsquared_adj),
            "params": {k: float(v) for k, v in season_fit.params.items()},
            "bse": {k: float(v) for k, v in season_fit.bse.items()},
            "pvalues": {k: float(v) for k, v in season_fit.pvalues.items()},
            "ci95": {k: [float(conf.loc[k, 0]), float(conf.loc[k, 1])] for k in season_fit.params.index},
        },
        "match_points_ols": {
            "formula": match_formula,
            "n": int(match_fit.nobs),
            "r_squared": float(match_fit.rsquared),
            "params": {k: float(v) for k, v in match_fit.params.items()},
            "pvalues": {k: float(v) for k, v in match_fit.pvalues.items()},
        },
        "match_passes_ols": {
            "formula": match_volume_formula,
            "n": int(match_volume_fit.nobs),
            "r_squared": float(match_volume_fit.rsquared),
            "params": {k: float(v) for k, v in match_volume_fit.params.items()},
            "pvalues": {k: float(v) for k, v in match_volume_fit.pvalues.items()},
        },
        "vif": vif.to_dict(orient="records"),
        "loo": {k: loo[k] for k in ("n", "loo_rmse")},
        "ridge": ridge,
        "top_volume_z": zscores.head(10)[
            ["player_name", "team_name", "role", "passes_attempted_p90", "passes_attempted_p90_z"]
        ].to_dict(orient="records"),
        "impact_means": {
            "mean_points_played_minus_missed": float((impact["points_when_played"] - impact["points_when_missed"]).mean()),
            "teams_with_missed_matches": int(impact["matches_top1_missed"].gt(0).sum()),
        },
    }
    (OUTPUTS_ADV / f"{prefix}_summary.json").write_text(json.dumps(payload, indent=2, default=str) + "\n")
    print(season, "teams", payload["n_teams"], "matches", payload["n_matches"], "mean gini", round(payload["mean_gini"], 3))
    return payload


def main() -> None:
    summaries = {
        "2025-2026": analyse_season("2025-2026"),
        "2026-2027": analyse_season("2026-2027"),
    }
    (OUTPUTS_ADV / "advanced_summary.json").write_text(json.dumps(summaries, indent=2, default=str) + "\n")
    print("Wrote advanced summaries")


if __name__ == "__main__":
    main()
