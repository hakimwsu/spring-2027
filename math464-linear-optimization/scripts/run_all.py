"""Run MATH 464 LP ratings for Liga Portugal.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ratings import (
    chronological_split,
    evaluate_margin_model,
    games_to_design,
    lad_l1_highs,
    linf_highs,
    massey_l2,
    ranking_lp_highs,
    ratings_table,
    verify_simplex_against_highs,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"
FIGURES = ROOT / "figures"


def connected_subproblem(games: pd.DataFrame, home: str, away: str, n_teams: int, n_games: int) -> pd.DataFrame:
    ordered = games.sort_values(["match_date"]).reset_index(drop=True)
    component: set[str] = set()
    seed = ordered.iloc[0]
    component.update([seed[home], seed[away]])
    changed = True
    while changed and len(component) < n_teams:
        changed = False
        for row in ordered.itertuples(index=False):
            h = getattr(row, home)
            a = getattr(row, away)
            if (h in component) ^ (a in component):
                component.update([h, a])
                changed = True
                if len(component) >= n_teams:
                    break
    keep = set(sorted(component)[:n_teams])
    sub = ordered[ordered[home].isin(keep) & ordered[away].isin(keep)].copy()
    if len(sub) < n_games:
        keep = set(component)
        sub = ordered[ordered[home].isin(keep) & ordered[away].isin(keep)].copy()
    sub = sub.head(max(n_games, n_teams)).reset_index(drop=True)
    if len(sub) < 4:
        raise RuntimeError("connected subproblem is too small")
    return sub


def passing_context(players: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for team, group in players.groupby("team_name"):
        attempts = group.groupby("match_id")["totalPass"].sum()
        rows.append(
            {
                "team_name": team,
                "matches_with_passing": int(group["match_id"].nunique()),
                "total_passes": float(group["totalPass"].sum()),
                "mean_team_match_passes": float(attempts.mean()),
            }
        )
    return pd.DataFrame(rows).sort_values("team_name")


def make_figures(liga_table: pd.DataFrame, liga_oos: dict) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(liga_table["team"][::-1], liga_table["rating"][::-1], color="#2a9d8f")
    ax.set_xlabel("L1 rating")
    ax.set_title("Liga Portugal L1 ratings")
    fig.tight_layout()
    fig.savefig(FIGURES / "01_liga_l1_ratings.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    labels = ["L1", "Linf", "L2"]
    ax.bar(labels, [liga_oos[name]["mae"] for name in labels], color="#e76f51")
    ax.set_ylabel("Out-of-sample MAE")
    ax.set_title("Liga chronological holdout margin error")
    fig.tight_layout()
    fig.savefig(FIGURES / "02_oos_mae.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(labels, [liga_oos[name]["winner_accuracy"] for name in labels], color="#264653")
    ax.set_ylim(0, 1)
    ax.set_ylabel("Decisive-match winner accuracy")
    ax.set_title("Liga chronological holdout winner accuracy")
    fig.tight_layout()
    fig.savefig(FIGURES / "03_oos_winner_accuracy.png", dpi=140)
    plt.close(fig)


def write_report(summary: dict) -> None:
    liga = summary["liga"]
    simp = summary["simplex_verification"]
    lines = [
        "# MATH 464 Linear Optimization — Liga Portugal LP ratings",
        "",
        "Authored by Grok Bot. Ratings use verified completed 2026-27 Liga Portugal results only.",
        "",
        "## Data cutoff",
        "",
        f"- Played matches: **{summary['n_liga_matches']}** through **{summary['liga_cutoff']}**",
        "- 27 December: Santa Clara 4-0 Estrela, verified by Opta and ESPN",
        "- 28 December ESPN full-time results added after Opta still listed them as fixtures: Marítimo 0-2 Sporting Braga, Gil Vicente 1-1 Arouca, Porto 3-1 Nacional",
        "- 29 December scheduled matches were excluded",
        "",
        "## Draws in the ranking LP",
        "",
        "Decisive matches use the soft-margin constraint r_winner - r_loser + s >= 1. Draws use |r_home - r_away| <= 0.5 + s. The objective minimizes the sum of win and draw slacks, so a draw pulls the two ratings together instead of inventing a winner.",
        "",
        "## Simplex versus HiGHS",
        "",
        f"- Liga subproblem: **{simp['n_teams']}** teams, **{simp['n_games']}** games",
        f"- HiGHS L1 objective: **{simp['highs_objective']:.6f}**",
        f"- Revised simplex status `{simp['revised_status']}`, objective abs diff **{simp['revised_obj_abs_diff']:.3e}**, rating max diff **{simp['revised_rating_max_abs_diff']:.3e}**",
        f"- Tableau simplex status `{simp['tableau_status']}`, objective abs diff **{simp['tableau_obj_abs_diff']:.3e}**, rating max diff **{simp['tableau_rating_max_abs_diff']:.3e}**",
        "",
        "## Full-league ratings",
        "",
        f"- L1 home advantage: **{liga['l1_home']:.3f}**; L1 objective **{liga['l1_obj']:.3f}**; L∞ t **{liga['linf_obj']:.3f}**",
        f"- Top L1 team: **{liga['l1_top']}**",
        f"- Ranking-LP win violations: **{liga['rank_violations']}**; draw-band violations: **{liga['draw_violations']}**; draws in sample: **{liga['n_draws']}**",
        f"- L∞ binding games: **{liga['n_binding']}**",
        "",
        "## Chronological out-of-sample baseline",
        "",
        f"- Train cutoff date **{summary['liga_oos']['cutoff']}**, train {summary['liga_oos']['n_train']}, test {summary['liga_oos']['n_test']}",
        f"- L1 MAE **{summary['liga_oos']['L1']['mae']:.3f}**, decisive winner accuracy **{summary['liga_oos']['L1']['winner_accuracy']:.3f}**",
        f"- L∞ MAE **{summary['liga_oos']['Linf']['mae']:.3f}**, decisive winner accuracy **{summary['liga_oos']['Linf']['winner_accuracy']:.3f}**",
        f"- L2 MAE **{summary['liga_oos']['L2']['mae']:.3f}**, decisive winner accuracy **{summary['liga_oos']['L2']['winner_accuracy']:.3f}**",
        "",
        "## Passing context",
        "",
        f"- Opta player-match passing remains available for **{summary['n_passing_matches']}** matches through 27 December 2026. The three 28 December matches do not yet have Opta passing rows.",
        "",
        "These holdout scores are the frozen baseline for later live forecasts. Future matches must be appended only after kickoff, and pre-match forecasts must be written before the result is known.",
        "",
        "## Figures",
        "",
        "- `figures/01_liga_l1_ratings.png`",
        "- `figures/02_oos_mae.png`",
        "- `figures/03_oos_winner_accuracy.png`",
        "",
        "## Reproduce",
        "",
        "```bash",
        "python3 math464-linear-optimization/scripts/run_all.py",
        "python3 -m pytest math464-linear-optimization/tests/test_course_math464.py tests/test_math464.py -q",
        "```",
        "",
    ]
    (ROOT / "GROK_BOT_REPORT.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    liga_games = pd.read_csv(DATA / "liga_matches_played.csv")
    source_liga = json.loads((DATA / "LIGA_SOURCE.json").read_text())
    teams = sorted(set(liga_games["home_team_short"]).union(liga_games["away_team_short"]))
    fit = {
        "l1": None,
        "linf": None,
        "l2": None,
        "rank": None,
    }
    A, y, _ = games_to_design(liga_games, teams, "home_team_short", "away_team_short", "margin_home")
    fit["l1"] = lad_l1_highs(A, y)
    fit["linf"] = linf_highs(A, y)
    fit["l2"] = massey_l2(A, y)
    fit["rank"] = ranking_lp_highs(liga_games, teams, "home_team_short", "away_team_short", "home_score", "away_score")

    liga_l1 = ratings_table(teams, fit["l1"]["ratings"])
    liga_l1.to_csv(OUTPUTS / "liga_l1_ratings.csv", index=False)
    ratings_table(teams, fit["linf"]["ratings"]).to_csv(OUTPUTS / "liga_linf_ratings.csv", index=False)
    ratings_table(teams, fit["l2"]["ratings"]).to_csv(OUTPUTS / "liga_l2_ratings.csv", index=False)
    ratings_table(teams, fit["rank"]["ratings"]).to_csv(OUTPUTS / "liga_ranking_lp.csv", index=False)

    sub = connected_subproblem(liga_games, "home_team_short", "away_team_short", n_teams=6, n_games=12)
    sub_teams = sorted(set(sub["home_team_short"]).union(sub["away_team_short"]))
    A_sub, y_sub, _ = games_to_design(sub, sub_teams, "home_team_short", "away_team_short", "margin_home")
    verification = verify_simplex_against_highs(A_sub, y_sub)
    sub.to_csv(OUTPUTS / "simplex_subproblem_games.csv", index=False)
    (OUTPUTS / "simplex_verification.json").write_text(json.dumps(verification, indent=2) + "\n")

    train, test, cutoff = chronological_split(liga_games, "match_date", 0.7)
    train_teams = sorted(set(train["home_team_short"]).union(train["away_team_short"]))
    test = test[test["home_team_short"].isin(train_teams) & test["away_team_short"].isin(train_teams)].copy()
    A_train, y_train, _ = games_to_design(train, train_teams, "home_team_short", "away_team_short", "margin_home")
    A_test, y_test, _ = games_to_design(test, train_teams, "home_team_short", "away_team_short", "margin_home")
    models = {
        "L1": lad_l1_highs(A_train, y_train),
        "Linf": linf_highs(A_train, y_train),
        "L2": massey_l2(A_train, y_train),
    }
    liga_oos = {"cutoff": cutoff, "n_train": int(len(train)), "n_test": int(len(test))}
    for name, model in models.items():
        liga_oos[name] = evaluate_margin_model(A_test, y_test, model["ratings"], model["home_advantage"])
    (OUTPUTS / "liga_oos.json").write_text(json.dumps(liga_oos, indent=2) + "\n")

    binding = pd.DataFrame(
        {
            "game_index": fit["linf"]["binding_games"],
            "residual": fit["linf"]["residuals"][fit["linf"]["binding_games"]],
        }
    )
    binding.to_csv(OUTPUTS / "liga_linf_binding_games.csv", index=False)
    if fit["linf"]["dual_marginals"] is not None:
        pd.DataFrame({"dual_marginal": fit["linf"]["dual_marginals"]}).to_csv(
            OUTPUTS / "liga_linf_dual_marginals.csv", index=False
        )

    players_path = DATA / "liga_player_match_passing.csv"
    n_passing = 0
    if players_path.exists():
        players = pd.read_csv(players_path)
        n_passing = int(players["match_id"].nunique())
        passing_context(players).to_csv(OUTPUTS / "liga_passing_context.csv", index=False)

    summary = {
        "liga_cutoff": source_liga.get("liga_cutoff_date"),
        "n_liga_matches": int(len(liga_games)),
        "n_passing_matches": n_passing,
        "simplex_verification": verification,
        "liga": {
            "l1_home": fit["l1"]["home_advantage"],
            "l1_obj": fit["l1"]["objective"],
            "linf_obj": fit["linf"]["objective"],
            "l1_top": liga_l1.iloc[0]["team"],
            "rank_violations": fit["rank"]["n_violations"],
            "draw_violations": fit["rank"]["n_draw_violations"],
            "n_draws": fit["rank"]["n_draws"],
            "n_binding": len(fit["linf"]["binding_games"]),
        },
        "liga_oos": liga_oos,
    }
    (OUTPUTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    make_figures(liga_l1, liga_oos)
    write_report(summary)
    print(json.dumps({"simplex": verification, "liga_top": summary["liga"]["l1_top"], "oos_l1": liga_oos["L1"], "n_draws": summary["liga"]["n_draws"]}, indent=2))


if __name__ == "__main__":
    main()
