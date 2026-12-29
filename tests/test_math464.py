"""MATH 464 Liga Portugal linear-optimization invariants.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "math464-linear-optimization"
sys.path.insert(0, str(PROJ / "scripts"))

from ratings import games_to_design, lad_l1_highs, linf_highs, massey_l2, ranking_lp_highs  # noqa: E402
from simplex import solve_lp  # noqa: E402


def test_simplex_toy_problems() -> None:
    revised = solve_lp([1.0, 2.0], [[1.0, 1.0], [1.0, -1.0]], [2.0, 0.0], method="revised")
    tableau = solve_lp([1.0, 2.0], [[1.0, 1.0], [1.0, -1.0]], [2.0, 0.0], method="tableau")
    assert revised.status == "optimal" and tableau.status == "optimal"
    assert abs(revised.fun - 3.0) < 1e-9
    assert abs(tableau.fun - 3.0) < 1e-9
    infeas = solve_lp([1.0, 1.0], [[1.0, 1.0], [1.0, 1.0]], [1.0, 2.0], method="revised")
    assert infeas.status == "infeasible"


def test_liga_rating_models_and_simplex_verification() -> None:
    liga = pd.read_csv(PROJ / "data" / "liga_matches_played.csv")
    assert len(liga) == 138
    santa = liga[(liga.home_team_short == "Santa Clara") & (liga.away_team_short == "Estrela")]
    assert int(santa.iloc[0]["home_score"]) == 4 and int(santa.iloc[0]["away_score"]) == 0
    porto = liga[(liga.home_team_short == "Porto") & (liga.away_team_short == "Nacional") & (liga.match_date.astype(str).str.startswith("2026-12-28"))]
    assert int(porto.iloc[0]["home_score"]) == 3 and int(porto.iloc[0]["away_score"]) == 1
    teams = sorted(set(liga.home_team_short).union(liga.away_team_short))
    A, y, _ = games_to_design(liga, teams, "home_team_short", "away_team_short", "margin_home")
    l1 = lad_l1_highs(A, y)
    linf = linf_highs(A, y)
    l2 = massey_l2(A, y)
    rank = ranking_lp_highs(liga, teams, "home_team_short", "away_team_short", "home_score", "away_score")
    assert abs(l1["ratings"].sum()) < 1e-8
    assert abs(l2["ratings"].sum()) < 1e-8
    assert linf["objective"] >= 0
    assert rank["n_draws"] >= 1
    verification = json.loads((PROJ / "outputs" / "simplex_verification.json").read_text())
    assert verification["revised_status"] == "optimal"
    assert verification["tableau_status"] == "optimal"
    assert verification["revised_obj_abs_diff"] < 1e-6
    assert verification["tableau_obj_abs_diff"] < 1e-6
    assert verification["revised_rating_max_abs_diff"] < 1e-5
    ratings = pd.read_csv(PROJ / "outputs" / "liga_l1_ratings.csv")
    assert len(ratings) == 18
    oos = json.loads((PROJ / "outputs" / "liga_oos.json").read_text())
    assert oos["n_test"] > 10
    assert oos["L1"]["mae"] > 0
    for name in [
        "01_liga_l1_ratings.png",
        "02_oos_mae.png",
        "03_oos_winner_accuracy.png",
    ]:
        assert (PROJ / "figures" / name).exists()
    report = (PROJ / "GROK_BOT_REPORT.md").read_text()
    assert "Simplex versus HiGHS" in report
    assert "Draws in the ranking LP" in report
    assert "NBA" not in report
    assert not (PROJ / "outputs" / "nba_l1_ratings.csv").exists()
