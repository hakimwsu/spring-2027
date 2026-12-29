"""MATH 448 numerical-analysis invariants.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "math448-numerical-analysis"
sys.path.insert(0, str(PROJ / "scripts"))

from numerical_methods import (  # noqa: E402
    chebyshev_nodes,
    composite_simpson,
    composite_trapezoid,
    lagrange_interpolate,
    monomial_integral_check,
    runge_experiment,
    runge_function,
)


def test_verified_nba_snapshot() -> None:
    games = pd.read_csv(PROJ / "data" / "nba_games_regular_season.csv")
    source = json.loads((PROJ / "data" / "NBA_SOURCE.json").read_text())
    assert source["nba_cutoff_date"] == "2026-12-27"
    assert len(games) == 477
    assert games["game_id"].nunique() == 477
    assert set(games["home"]).union(games["away"]).__len__() == 30
    assert (games["home_pts"] != games["away_pts"]).all()
    pbp = list((PROJ / "data" / "pbp").glob("*.csv"))
    assert len(pbp) == 8
    sample = pd.read_csv(PROJ / "data" / "pbp" / "401910194_MEM_at_LAC_2026_12_26.csv")
    assert int(sample.iloc[-1]["home_score"]) == 100
    assert int(sample.iloc[-1]["away_score"]) == 122


def test_interpolation_and_runge() -> None:
    nodes = np.array([0.0, 1.0, 2.0])
    values = np.array([1.0, 3.0, 2.0])
    pred = lagrange_interpolate(nodes, values, nodes)
    assert np.allclose(pred, values)
    cheb = chebyshev_nodes(8, -1.0, 1.0)
    assert np.all(cheb <= 1.0 + 1e-12) and np.all(cheb >= -1.0 - 1e-12)
    rows = runge_experiment((16,))
    assert rows[0]["equispaced_max_abs"] > 10 * rows[0]["chebyshev_max_abs"]
    assert rows[0]["natural_spline_max_abs"] < rows[0]["chebyshev_max_abs"]
    grid = np.linspace(-1, 1, 21)
    assert np.allclose(runge_function(grid), 1.0 / (1.0 + 25.0 * grid * grid))


def test_quadrature_orders_and_outputs() -> None:
    check = monomial_integral_check()
    assert abs(check["simp_x2"] - 1.0 / 3.0) < 1e-12
    assert abs(check["romberg_sin"] - 2.0) < 1e-10
    xs = np.linspace(0.0, 1.0, 9)
    assert abs(composite_trapezoid(xs**2, 0.125) - 1.0 / 3.0) < 0.01
    assert abs(composite_simpson(xs**2, 0.125) - 1.0 / 3.0) < 1e-12
    metrics = pd.read_csv(PROJ / "outputs" / "interpolation_metrics.csv")
    assert len(metrics) == 8
    assert (metrics["linear_heldout_rmse"] > 0).all()
    assert (metrics["chebyshev_lagrange_max_abs"] < metrics["equispaced_lagrange_max_abs"]).all()
    quad = pd.read_csv(PROJ / "outputs" / "quadrature_metrics.csv")
    assert quad["rms_margin"].gt(0).all()
    summary = json.loads((PROJ / "outputs" / "summary.json").read_text())
    orders = summary["games"]["401909088"]["quadrature"]["smooth_trapezoid_orders"]
    simp = summary["games"]["401909088"]["quadrature"]["smooth_simpson_orders"]
    assert np.mean(orders) > 1.8
    assert np.mean(simp) > 3.5
    for name in [
        "01_score_margin_interpolation.png",
        "02_runge_vs_chebyshev.png",
        "03_dominance_integrals.png",
        "04_quadrature_convergence.png",
        "05_heldout_interpolation_rmse.png",
    ]:
        assert (PROJ / "figures" / name).exists()
    assert (PROJ / "GROK_BOT_REPORT.md").exists()
