"""Run MATH 464 LP ratings for NBA and Liga Portugal.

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
    date_col = "date" if "date" in games.columns else "match_date"
    ordered = games.sort_values([date_col]).reset_index(drop=True)
    # Grow a connected team set so L1 ratings are identified up to the sum-to-zero constraint.
    component: set[str] = set()
    changed = True
    seed = ordered.iloc[0]
    component.update([seed[home], seed[away]])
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
    keep = sorted(component)[:n_teams]
    # If the truncated set is disconnected, rebuild from the seed using only kept teams.
    sub = ordered[ordered[home].isin(keep) & ordered[away].isin(keep)].copy()
    if len(sub) < n_games:
        # Add more connected teams until enough internal games exist.
        keep_set = set(keep)
        for row in ordered.itertuples(index=False):
            h = getattr(row, home)
            a = getattr(row, away)
            if h in keep_set or a in keep_set:
                keep_set.update([h, a])
            sub = ordered[ordered[home].isin(keep_set) & ordered[away].isin(keep_set)]
            if len(keep_set) >= n_teams and len(sub) >= n_games:
                break
        keep = sorted(keep_set)
        sub = ordered[ordered[home].isin(keep) & ordered[away].isin(keep)].copy()
    sub = sub.head(max(n_games, n_teams)).reset_index(drop=True)
    teams = set(sub[home]).union(sub[away])
    if len(sub) < 4 or len(teams) < 3:
        raise RuntimeError("connected subproblem is too small")
    return sub


def fit_all(games, teams, home, away, margin, home_score, away_score):
    A, y, index = games_to_design(games, teams, home, away, margin)
    l1 = lad_l1_highs(A, y)
    linf = linf_highs(A, y)
    l2 = massey_l2(A, y)
    rank = ranking_lp_highs(games, teams, home, away, home_score, away_score)
    return {"A": A, "y": y, "index": index, "l1": l1, "linf": linf, "l2": l2, "rank": rank}


def oos_eval(games, teams, home, away, margin, date_col):
    train, test, cutoff = chronological_split(games, date_col, 0.7)
    # Keep only teams that appear in training.
    train_teams = sorted(set(train[home]).union(train[away]))
    test = test[test[home].isin(train_teams) & test[away].isin(train_teams)].copy()
    A_train, y_train, _ = games_to_design(train, train_teams, home, away, margin)
    A_test, y_test, _ = games_to_design(test, train_teams, home, away, margin)
    models = {
        "L1": lad_l1_highs(A_train, y_train),
        "Linf": linf_highs(A_train, y_train),
        "L2": massey_l2(A_train, y_train),
    }
    metrics = {"cutoff": cutoff, "n_train": int(len(train)), "n_test": int(len(test))}
    for name, fit in models.items():
        metrics[name] = evaluate_margin_model(A_test, y_test, fit["ratings"], fit["home_advantage"])
    return metrics, models, train_teams


def make_figures(nba_table: pd.DataFrame, liga_table: pd.DataFrame, nba_oos: dict, liga_oos: dict) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 6))
    top = nba_table.head(15)
    ax.barh(top["team"][::-1], top["rating"][::-1], color="#1d3557")
    ax.set_xlabel("L1 rating")
    ax.set_title("NBA L1 ratings, top 15")
    fig.tight_layout()
    fig.savefig(FIGURES / "01_nba_l1_ratings.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(liga_table["team"][::-1], liga_table["rating"][::-1], color="#2a9d8f")
    ax.set_xlabel("L1 rating")
    ax.set_title("Liga Portugal L1 ratings")
    fig.tight_layout()
    fig.savefig(FIGURES / "02_liga_l1_ratings.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    labels = ["NBA L1", "NBA Linf", "NBA L2", "Liga L1", "Liga Linf", "Liga L2"]
    maes = [
        nba_oos["L1"]["mae"],
        nba_oos["Linf"]["mae"],
        nba_oos["L2"]["mae"],
        liga_oos["L1"]["mae"],
        liga_oos["Linf"]["mae"],
        liga_oos["L2"]["mae"],
    ]
    ax.bar(labels, maes, color="#e76f51")
    ax.set_ylabel("Out-of-sample MAE")
    ax.set_title("Chronological holdout margin error")
    fig.tight_layout()
    fig.savefig(FIGURES / "03_oos_mae.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    labels = ["NBA L1", "NBA Linf", "NBA L2", "Liga L1", "Liga Linf", "Liga L2"]
    acc = [
        nba_oos["L1"]["winner_accuracy"],
        nba_oos["Linf"]["winner_accuracy"],
        nba_oos["L2"]["winner_accuracy"],
        liga_oos["L1"]["winner_accuracy"],
        liga_oos["Linf"]["winner_accuracy"],
        liga_oos["L2"]["winner_accuracy"],
    ]
    ax.bar(labels, acc, color="#264653")
    ax.set_ylim(0, 1)
    ax.set_ylabel("Winner accuracy")
    ax.set_title("Chronological holdout winner accuracy")
    fig.tight_layout()
    fig.savefig(FIGURES / "04_oos_winner_accuracy.png", dpi=140)
    plt.close(fig)


def write_report(summary: dict) -> None:
    nba = summary["nba"]
    liga = summary["liga"]
    simp = summary["simplex_verification"]
    lines = [
        "# MATH 464 Linear Optimization — LP team ratings",
        "",
        "Authored by Grok Bot. Ratings use verified completed 2026-27 results only.",
        "",
        "## Data cutoffs",
        "",
        f"- NBA: **{summary['n_nba_games']}** regular-season games through **{summary['nba_cutoff']}**, Cup final excluded",
        f"- Liga Portugal: **{summary['n_liga_matches']}** played matches through **{summary['liga_cutoff']}**",
        "",
        "## Simplex versus HiGHS",
        "",
        f"- Liga subproblem: **{simp['n_teams']}** teams, **{simp['n_games']}** games",
        f"- Liga HiGHS L1 objective: **{simp['highs_objective']:.6f}**",
        f"- Liga revised simplex status `{simp['revised_status']}`, objective abs diff **{simp['revised_obj_abs_diff']:.3e}**, rating max diff **{simp['revised_rating_max_abs_diff']:.3e}**",
        f"- Liga tableau simplex status `{simp['tableau_status']}`, objective abs diff **{simp['tableau_obj_abs_diff']:.3e}**, rating max diff **{simp['tableau_rating_max_abs_diff']:.3e}**",
        f"- NBA subproblem: **{summary['simplex_verification_nba']['n_teams']}** teams, **{summary['simplex_verification_nba']['n_games']}** games, revised objective abs diff **{summary['simplex_verification_nba']['revised_obj_abs_diff']:.3e}**, tableau objective abs diff **{summary['simplex_verification_nba']['tableau_obj_abs_diff']:.3e}**",
        "",
        "## Full-league ratings",
        "",
        f"- NBA L1 home advantage: **{nba['l1_home']:.3f}**; L1 objective **{nba['l1_obj']:.3f}**; L∞ t **{nba['linf_obj']:.3f}**",
        f"- Liga L1 home advantage: **{liga['l1_home']:.3f}**; L1 objective **{liga['l1_obj']:.3f}**; L∞ t **{liga['linf_obj']:.3f}**",
        f"- NBA top L1 team: **{nba['l1_top']}**; Liga top L1 team: **{liga['l1_top']}**",
        f"- NBA ranking-LP violations: **{nba['rank_violations']}**; Liga ranking-LP violations: **{liga['rank_violations']}**",
        f"- NBA L∞ binding games: **{nba['n_binding']}**; Liga L∞ binding games: **{liga['n_binding']}**",
        "",
        "## Chronological out-of-sample baseline",
        "",
        f"- NBA train cutoff date **{summary['nba_oos']['cutoff']}**, train {summary['nba_oos']['n_train']}, test {summary['nba_oos']['n_test']}",
        f"- NBA L1 MAE **{summary['nba_oos']['L1']['mae']:.3f}**, winner accuracy **{summary['nba_oos']['L1']['winner_accuracy']:.3f}**",
        f"- NBA L2 MAE **{summary['nba_oos']['L2']['mae']:.3f}**, winner accuracy **{summary['nba_oos']['L2']['winner_accuracy']:.3f}**",
        f"- Liga train cutoff date **{summary['liga_oos']['cutoff']}**, train {summary['liga_oos']['n_train']}, test {summary['liga_oos']['n_test']}",
        f"- Liga L1 MAE **{summary['liga_oos']['L1']['mae']:.3f}**, winner accuracy **{summary['liga_oos']['L1']['winner_accuracy']:.3f}**",
        f"- Liga L2 MAE **{summary['liga_oos']['L2']['mae']:.3f}**, winner accuracy **{summary['liga_oos']['L2']['winner_accuracy']:.3f}**",
        "",
        "These holdout scores are the frozen baseline for later live forecasts. Future games must be appended only after kickoff/tipoff, and pre-game forecasts must be written before the result is known.",
        "",
        "## Figures",
        "",
        "- `figures/01_nba_l1_ratings.png`",
        "- `figures/02_liga_l1_ratings.png`",
        "- `figures/03_oos_mae.png`",
        "- `figures/04_oos_winner_accuracy.png`",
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
    nba_games = pd.read_csv(DATA / "nba_games_regular_season.csv")
    liga_games = pd.read_csv(DATA / "liga_matches_played.csv")
    source_nba = json.loads((DATA / "NBA_SOURCE.json").read_text())
    source_liga = json.loads((DATA / "LIGA_SOURCE.json").read_text())
    nba_teams = sorted(set(nba_games["home"]).union(nba_games["away"]))
    liga_teams = sorted(set(liga_games["home_team_short"]).union(liga_games["away_team_short"]))

    nba_fit = fit_all(nba_games, nba_teams, "home", "away", "margin_home", "home_pts", "away_pts")
    liga_fit = fit_all(liga_games, liga_teams, "home_team_short", "away_team_short", "margin_home", "home_score", "away_score")

    nba_l1 = ratings_table(nba_teams, nba_fit["l1"]["ratings"])
    liga_l1 = ratings_table(liga_teams, liga_fit["l1"]["ratings"])
    nba_l1.to_csv(OUTPUTS / "nba_l1_ratings.csv", index=False)
    ratings_table(nba_teams, nba_fit["linf"]["ratings"]).to_csv(OUTPUTS / "nba_linf_ratings.csv", index=False)
    ratings_table(nba_teams, nba_fit["l2"]["ratings"]).to_csv(OUTPUTS / "nba_l2_ratings.csv", index=False)
    ratings_table(nba_teams, nba_fit["rank"]["ratings"]).to_csv(OUTPUTS / "nba_ranking_lp.csv", index=False)
    liga_l1.to_csv(OUTPUTS / "liga_l1_ratings.csv", index=False)
    ratings_table(liga_teams, liga_fit["linf"]["ratings"]).to_csv(OUTPUTS / "liga_linf_ratings.csv", index=False)
    ratings_table(liga_teams, liga_fit["l2"]["ratings"]).to_csv(OUTPUTS / "liga_l2_ratings.csv", index=False)
    ratings_table(liga_teams, liga_fit["rank"]["ratings"]).to_csv(OUTPUTS / "liga_ranking_lp.csv", index=False)

    # Real Liga subproblem for from-scratch simplex verification.
    sub = connected_subproblem(liga_games, "home_team_short", "away_team_short", n_teams=6, n_games=12)
    sub_teams = sorted(set(sub["home_team_short"]).union(sub["away_team_short"]))
    A_sub, y_sub, _ = games_to_design(sub, sub_teams, "home_team_short", "away_team_short", "margin_home")
    verification = verify_simplex_against_highs(A_sub, y_sub)
    nba_sub = connected_subproblem(nba_games, "home", "away", n_teams=6, n_games=12)
    nba_sub_teams = sorted(set(nba_sub["home"]).union(nba_sub["away"]))
    A_nba, y_nba, _ = games_to_design(nba_sub, nba_sub_teams, "home", "away", "margin_home")
    nba_verification = verify_simplex_against_highs(A_nba, y_nba)
    sub.to_csv(OUTPUTS / "simplex_subproblem_games.csv", index=False)
    nba_sub.to_csv(OUTPUTS / "simplex_nba_subproblem_games.csv", index=False)
    (OUTPUTS / "simplex_verification.json").write_text(
        json.dumps({"liga": verification, "nba": nba_verification}, indent=2) + "\n"
    )

    nba_oos, _, _ = oos_eval(nba_games, nba_teams, "home", "away", "margin_home", "date")
    liga_oos, _, _ = oos_eval(liga_games, liga_teams, "home_team_short", "away_team_short", "margin_home", "match_date")
    (OUTPUTS / "nba_oos.json").write_text(json.dumps(nba_oos, indent=2) + "\n")
    (OUTPUTS / "liga_oos.json").write_text(json.dumps(liga_oos, indent=2) + "\n")

    binding = pd.DataFrame(
        {
            "game_index": nba_fit["linf"]["binding_games"],
            "residual": nba_fit["linf"]["residuals"][nba_fit["linf"]["binding_games"]],
        }
    )
    binding.to_csv(OUTPUTS / "nba_linf_binding_games.csv", index=False)
    if nba_fit["linf"]["dual_marginals"] is not None:
        pd.DataFrame({"dual_marginal": nba_fit["linf"]["dual_marginals"]}).to_csv(
            OUTPUTS / "nba_linf_dual_marginals.csv", index=False
        )

    summary = {
        "nba_cutoff": source_nba["nba_cutoff_date"],
        "liga_cutoff": source_liga["liga_cutoff_date"],
        "n_nba_games": int(len(nba_games)),
        "n_liga_matches": int(len(liga_games)),
        "simplex_verification": verification,
        "simplex_verification_nba": nba_verification,
        "nba": {
            "l1_home": nba_fit["l1"]["home_advantage"],
            "l1_obj": nba_fit["l1"]["objective"],
            "linf_obj": nba_fit["linf"]["objective"],
            "l1_top": nba_l1.iloc[0]["team"],
            "rank_violations": nba_fit["rank"]["n_violations"],
            "n_binding": len(nba_fit["linf"]["binding_games"]),
        },
        "liga": {
            "l1_home": liga_fit["l1"]["home_advantage"],
            "l1_obj": liga_fit["l1"]["objective"],
            "linf_obj": liga_fit["linf"]["objective"],
            "l1_top": liga_l1.iloc[0]["team"],
            "rank_violations": liga_fit["rank"]["n_violations"],
            "n_binding": len(liga_fit["linf"]["binding_games"]),
        },
        "nba_oos": nba_oos,
        "liga_oos": liga_oos,
    }
    (OUTPUTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    make_figures(nba_l1, liga_l1, nba_oos, liga_oos)
    write_report(summary)
    print(json.dumps({"simplex_liga": verification, "simplex_nba": nba_verification, "nba_top": summary["nba"]["l1_top"], "liga_top": summary["liga"]["l1_top"], "nba_oos_l1": nba_oos["L1"], "liga_oos_l1": liga_oos["L1"]}, indent=2))


if __name__ == "__main__":
    main()
