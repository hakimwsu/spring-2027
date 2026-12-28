"""MATH 464 linear-optimization invariants.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "math464-linear-optimization"
sys.path.insert(0, str(PROJ / "scripts"))

from ratings import games_to_design, lad_l1_highs, linf_highs, massey_l2  # noqa: E402
from simplex import solve_lp  # noqa: E402


def test_simplex_toy_problems() -> None:
    revised = solve_lp([1.0, 2.0], [[1.0, 1.0], [1.0, -1.0]], [2.0, 0.0], method="revised")
    tableau = solve_lp([1.0, 2.0], [[1.0, 1.0], [1.0, -1.0]], [2.0, 0.0], method="tableau")
    assert revised.status == "optimal" and tableau.status == "optimal"
    assert abs(revised.fun - 3.0) < 1e-9
    assert abs(tableau.fun - 3.0) < 1e-9
    infeas = solve_lp([1.0, 1.0], [[1.0, 1.0], [1.0, 1.0]], [1.0, 2.0], method="revised")
    assert infeas.status == "infeasible"


def test_rating_models_and_simplex_verification() -> None:
    nba = pd.read_csv(PROJ / "data" / "nba_games_regular_season.csv")
    liga = pd.read_csv(PROJ / "data" / "liga_matches_played.csv")
    assert len(nba) == 477
    assert len(liga) == 135
    teams = sorted(set(liga.home_team_short).union(liga.away_team_short))
    A, y, _ = games_to_design(liga, teams, "home_team_short", "away_team_short", "margin_home")
    l1 = lad_l1_highs(A, y)
    linf = linf_highs(A, y)
    l2 = massey_l2(A, y)
    assert abs(l1["ratings"].sum()) < 1e-8
    assert abs(l2["ratings"].sum()) < 1e-8
    assert linf["objective"] >= 0
    verification = json.loads((PROJ / "outputs" / "simplex_verification.json").read_text())
    for league in ("liga", "nba"):
        rec = verification[league]
        assert rec["revised_status"] == "optimal"
        assert rec["tableau_status"] == "optimal"
        assert rec["revised_obj_abs_diff"] < 1e-6
        assert rec["tableau_obj_abs_diff"] < 1e-6
        assert rec["revised_rating_max_abs_diff"] < 1e-5
        assert rec["tableau_rating_max_abs_diff"] < 1e-5
    nba_ratings = pd.read_csv(PROJ / "outputs" / "nba_l1_ratings.csv")
    liga_ratings = pd.read_csv(PROJ / "outputs" / "liga_l1_ratings.csv")
    assert len(nba_ratings) == 30
    assert len(liga_ratings) == 18
    assert abs(nba_ratings["rating"].sum()) < 1e-6
    oos = json.loads((PROJ / "outputs" / "nba_oos.json").read_text())
    assert oos["n_test"] > 50
    assert oos["L1"]["mae"] > 0
    liga_oos = json.loads((PROJ / "outputs" / "liga_oos.json").read_text())
    assert liga_oos["n_test"] > 10
    for name in [
        "01_nba_l1_ratings.png",
        "02_liga_l1_ratings.png",
        "03_oos_mae.png",
        "04_oos_winner_accuracy.png",
    ]:
        assert (PROJ / "figures" / name).exists()
    report = (PROJ / "GROK_BOT_REPORT.md").read_text()
    assert "Simplex versus HiGHS" in report
    assert "Chronological out-of-sample baseline" in report
