"""Rank passers, measure team concentration, and regress passing on results.

Authored by Grok Bot.
"""

from __future__ import annotations


import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


import json

import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from paths import DATA, OUTPUTS

MIN_MINUTES_ACCURACY = 900


def rank_players(players: pd.DataFrame) -> dict[str, pd.DataFrame]:
    volume = players.sort_values("passes_attempted", ascending=False).head(20)
    completed = players.sort_values("passes_completed", ascending=False).head(20)
    accuracy = players[players["minutes"] >= MIN_MINUTES_ACCURACY].sort_values(
        ["pass_accuracy", "passes_attempted"], ascending=False
    ).head(20)
    key = players.sort_values("key_passes", ascending=False).head(20)
    final_third = players.sort_values("final_third_passes_completed", ascending=False).head(20)
    return {
        "top_passes_attempted": volume,
        "top_passes_completed": completed,
        "top_pass_accuracy_min900": accuracy,
        "top_key_passes": key,
        "top_final_third_completed": final_third,
    }


def team_concentration(player_team: pd.DataFrame, teams: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for team, group in player_team.groupby("team_name"):
        group = group.sort_values("passes_attempted", ascending=False)
        total = float(group["passes_attempted"].sum())
        top1 = group.iloc[0]
        top3_share = float(group.head(3)["passes_attempted"].sum() / total) if total else None
        # Herfindahl-Hirschman index on attempted-pass shares.
        shares = group["passes_attempted"] / total if total else group["passes_attempted"] * 0
        hhi = float((shares ** 2).sum())
        rows.append(
            {
                "team_name": team,
                "top1_player": top1["player_name"],
                "top1_passes": int(top1["passes_attempted"]),
                "top1_share": float(top1["passes_attempted"] / total) if total else None,
                "top3_players": " | ".join(group.head(3)["player_name"].tolist()),
                "top3_share": top3_share,
                "pass_hhi": hhi,
                "n_players_with_passes": int(group.loc[group["passes_attempted"] > 0, "player_id"].nunique()),
            }
        )
    conc = pd.DataFrame(rows)
    return conc.merge(teams, on="team_name", how="left")


def correlations(team: pd.DataFrame) -> pd.DataFrame:
    metrics = [
        "team_passes_attempted",
        "team_passes_completed",
        "team_pass_accuracy",
        "team_key_passes",
        "team_final_third_completed",
        "top1_share",
        "top3_share",
        "pass_hhi",
    ]
    outcomes = ["points", "goals_for", "goal_difference", "position"]
    rows = []
    for metric in metrics:
        for outcome in outcomes:
            pair = team[[metric, outcome]].dropna()
            if len(pair) < 5:
                continue
            pearson_r, pearson_p = stats.pearsonr(pair[metric], pair[outcome])
            spearman_r, spearman_p = stats.spearmanr(pair[metric], pair[outcome])
            rows.append(
                {
                    "metric": metric,
                    "outcome": outcome,
                    "n": int(len(pair)),
                    "pearson_r": float(pearson_r),
                    "pearson_p": float(pearson_p),
                    "spearman_r": float(spearman_r),
                    "spearman_p": float(spearman_p),
                }
            )
    return pd.DataFrame(rows)


def regressions(team: pd.DataFrame) -> dict:
    models = {
        "points_on_volume": "points ~ team_passes_attempted",
        "points_on_accuracy": "points ~ team_pass_accuracy",
        "points_on_key_passes": "points ~ team_key_passes",
        "points_on_final_third": "points ~ team_final_third_completed",
        "points_on_volume_accuracy": "points ~ team_passes_attempted + team_pass_accuracy",
        "points_on_top_passers": "points ~ top1_share + top3_share + team_passes_attempted",
        "gd_on_volume_accuracy": "goal_difference ~ team_passes_attempted + team_pass_accuracy",
        "points_on_key_and_final_third": "points ~ team_key_passes + team_final_third_completed",
        "position_on_volume": "position ~ team_passes_attempted",
    }
    out = {}
    for name, formula in models.items():
        fit = smf.ols(formula, data=team).fit()
        out[name] = {
            "formula": formula,
            "n": int(fit.nobs),
            "r_squared": float(fit.rsquared),
            "adj_r_squared": float(fit.rsquared_adj),
            "params": {k: float(v) for k, v in fit.params.items()},
            "bse": {k: float(v) for k, v in fit.bse.items()},
            "pvalues": {k: float(v) for k, v in fit.pvalues.items()},
        }
        with open(OUTPUTS / f"regression_{name}.txt", "w") as handle:
            handle.write(fit.summary().as_text())
            handle.write("\n")
    return out


def main() -> None:
    players = pd.read_csv(DATA / "player_season_passing.csv")
    player_team = pd.read_csv(DATA / "player_team_season_passing.csv")
    teams = pd.read_csv(DATA / "team_season_passing_and_table.csv")

    ranks = rank_players(players)
    for name, frame in ranks.items():
        frame.to_csv(OUTPUTS / f"{name}.csv", index=False)

    conc = team_concentration(player_team, teams)
    conc.to_csv(OUTPUTS / "team_passing_concentration.csv", index=False)

    corr = correlations(conc)
    corr.to_csv(OUTPUTS / "correlations.csv", index=False)
    regs = regressions(conc)

    summary = {
        "n_players": int(len(players)),
        "n_teams": int(len(conc)),
        "accuracy_minutes_threshold": MIN_MINUTES_ACCURACY,
        "top_passer_attempted": ranks["top_passes_attempted"].iloc[0][
            ["player_name", "teams", "passes_attempted", "passes_completed", "pass_accuracy"]
        ].to_dict(),
        "top_passer_completed": ranks["top_passes_completed"].iloc[0][
            ["player_name", "teams", "passes_completed", "passes_attempted", "pass_accuracy"]
        ].to_dict(),
        "top_accuracy": ranks["top_pass_accuracy_min900"].iloc[0][
            ["player_name", "teams", "pass_accuracy", "passes_attempted", "minutes"]
        ].to_dict(),
        "top_key_passer": ranks["top_key_passes"].iloc[0][
            ["player_name", "teams", "key_passes", "passes_attempted"]
        ].to_dict(),
        "top_final_third": ranks["top_final_third_completed"].iloc[0][
            ["player_name", "teams", "final_third_passes_completed"]
        ].to_dict(),
        "mean_top1_share": float(conc["top1_share"].mean()),
        "mean_top3_share": float(conc["top3_share"].mean()),
        "regressions": regs,
        "points_correlations": corr[corr["outcome"] == "points"][
            ["metric", "pearson_r", "pearson_p", "spearman_r", "spearman_p"]
        ].to_dict(orient="records"),
    }
    (OUTPUTS / "analysis_summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print(json.dumps({k: summary[k] for k in summary if k != "regressions"}, indent=2, default=str))
    print("regressions written")


if __name__ == "__main__":
    main()
