"""Lightweight verification checks for both Spring 2027 projects.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
F1 = ROOT / "f1-pit-strategy"
LIGA = ROOT / "liga-portugal-passing"


def test_f1_original_outputs_have_no_nans() -> None:
    model = json.loads((F1 / "outputs" / "lap_model.json").read_text())
    assert model["n_obs"] == 1289
    assert abs(model["r_squared"] - 0.6989323949888328) < 1e-9
    assert abs(model["pit_loss"]["median_empirical_pit_loss_s"] - 20.936) < 1e-6
    clean = pd.read_csv(F1 / "data" / "laps_clean.csv")
    assert clean["lap_duration"].notna().all()
    assert (F1 / "figures" / "01_clean_lap_times.png").exists()


def test_f1_benchmark_and_research() -> None:
    catalog = json.loads((F1 / "data" / "benchmark" / "catalog.json").read_text())
    assert len(catalog["races"]) >= 8
    slugs = {spec["slug"] for spec in catalog["races"]}
    assert "2025_bahrain" in slugs
    for spec in catalog["races"]:
        clean = pd.read_csv(F1 / "data" / "benchmark" / spec["slug"] / "laps_clean.csv")
        assert len(clean) > 200
        assert clean["lap_duration"].notna().all()
        summary = json.loads((F1 / "data" / "benchmark" / spec["slug"] / "clean_summary.json").read_text())
        assert summary["rainfall_samples"] == 0
        assert (F1 / "data" / "benchmark" / spec["slug"] / "intervals.csv").exists()
    comparison = pd.read_csv(F1 / "outputs" / "research" / "model_comparison.csv")
    assert set(comparison["model"]) >= {"linear", "quadratic", "piecewise"}
    assert comparison[["r_squared", "rmse", "aic", "bic"]].notna().all().all()
    mc = json.loads((F1 / "outputs" / "research" / "monte_carlo_summary.json").read_text())
    assert mc["n_sims"] >= 2000
    for rec in mc["races"].values():
        one = rec["strategies"]["one_stop"]
        two = rec["strategies"]["two_stop"]
        assert len(set(one["compounds"])) >= 2
        assert len(set(two["compounds"])) >= 2
        assert rec["n_sims"] >= 2000
        dist = one["distribution"]
        assert np.isfinite(dist["mean"])
        assert dist["p05"] <= dist["p50"] <= dist["p95"]
    for name in [
        "07_benchmark_degradation.png",
        "08_model_comparison.png",
        "09_hungary_residuals.png",
        "10_stint_curves.png",
        "11_monte_carlo_strategy.png",
        "12_undercut_overcut.png",
        "13_team_pit_loss.png",
        "14_dirty_air_penalty.png",
        "15_2027_circuit_priors.png",
    ]:
        assert (F1 / "figures" / name).exists()


def test_f1_preseason_maxout() -> None:
    teams = pd.read_csv(F1 / "outputs" / "research" / "team_pit_loss_distributions.csv")
    assert len(teams) >= 8
    assert teams["median_s"].notna().all()
    assert (teams["iqr_s"] >= 0).all()
    dirty = json.loads((F1 / "outputs" / "research" / "dirty_air_model.json").read_text())
    assert dirty["n_usable"] > 1000
    assert np.isfinite(dirty["penalty_under_1_0_s"])
    priors = pd.read_csv(F1 / "data" / "priors" / "circuit_priors_2027.csv")
    assert len(priors) == 24
    assert priors["session_key_2027"].notna().all()
    team_mc = json.loads((F1 / "outputs" / "research" / "team_pit_monte_carlo.json").read_text())
    assert team_mc["available"]
    assert team_mc["n_sims"] >= 2000
    oos = pd.read_csv(F1 / "outputs" / "research" / "oos_validation.csv")
    assert set(oos["model"]) >= {"linear", "quadratic", "piecewise"}
    assert oos["race"].nunique() == 10
    assert oos[["cv_rmse", "cv_mae", "holdout_rmse", "holdout_mae"]].notna().all().all()
    assert (oos[["cv_rmse", "cv_mae", "holdout_rmse", "holdout_mae"]] > 0).all().all()


def test_liga_original_and_advanced() -> None:
    players = pd.read_csv(LIGA / "data" / "player_season_passing.csv")
    assert players["passes_attempted"].notna().all()
    conc = pd.read_csv(LIGA / "outputs" / "team_passing_concentration.csv")
    assert len(conc) == 18
    for prefix, n_teams in (("2025_26", 18), ("2026_27", 18)):
        adv = pd.read_csv(LIGA / "outputs" / "advanced" / f"{prefix}_team_concentration.csv")
        assert len(adv) == n_teams
        assert np.allclose(adv["share_sum"], 1.0)
        assert ((adv["pass_gini"] >= -1e-9) & (adv["pass_gini"] <= 1 + 1e-9)).all()
        assert ((adv["pass_hhi"] > 0) & (adv["pass_hhi"] <= 1 + 1e-9)).all()
        assert adv["top1_share"].between(0, 1).all()
        assert (adv["top3_share"] + 1e-12 >= adv["top1_share"]).all()
        z = pd.read_csv(LIGA / "outputs" / "advanced" / f"{prefix}_position_zscores.csv")
        assert z["passes_attempted_p90_z"].notna().all()
        summary = json.loads((LIGA / "outputs" / "advanced" / f"{prefix}_summary.json").read_text())
        assert summary["share_sums_ok"]
        assert summary["gini_bounds_ok"]
        assert summary["hhi_bounds_ok"]
    for name in [
        "01_top_passers_volume.png",
        "07_gini_hhi_2025_26.png",
        "08_position_volume_accuracy_2025_26.png",
        "09_top_passer_match_points_2025_26.png",
        "10_gini_hhi_2026_27.png",
        "11_position_volume_accuracy_2026_27.png",
        "12_top_passer_match_points_2026_27.png",
        "13_longitudinal_concentration.png",
    ]:
        assert (LIGA / "figures" / name).exists()


def test_liga_multiseason_and_power() -> None:
    panel = pd.read_csv(LIGA / "outputs" / "advanced" / "longitudinal_concentration_panel.csv")
    assert panel["season"].nunique() >= 4
    assert np.allclose(panel["share_sum"], 1.0)
    power = json.loads((LIGA / "outputs" / "advanced" / "power_analysis_2026_27.json").read_text())
    assert power["n_team_matches"] >= 200
    assert power["n_team_matches_needed"] > power["n_team_matches"]
    assert (LIGA / "MATCHWEEK_TRACKER.md").exists()
    assert (LIGA / "outputs" / "advanced" / "MATCHWEEK_TRACKER.md").exists()
    hist = json.loads((LIGA / "data" / "historical" / "SOURCE.json").read_text())
    assert hist["2024-2025"]["n_played_fixtures"] == 306
    style = json.loads((LIGA / "outputs" / "advanced" / "passing_style_summary.json").read_text())
    assert "totalLongBalls" in style["available_columns"]
    oos = pd.read_csv(LIGA / "outputs" / "advanced" / "oos_points_validation.csv")
    assert set(oos["model"]) >= {
        "prior_points_baseline",
        "passing_volume_concentration",
        "combined_ols",
        "combined_ridge",
    }
    assert oos[["rmse", "mae"]].notna().all().all()
    assert (oos["n"] >= 10).all()
    preds = pd.read_csv(LIGA / "outputs" / "advanced" / "oos_points_predictions.csv")
    assert preds["predicted_points_2025_26"].notna().all()
    assert (ROOT / "HANDOFF_FOR_CHATGPT.md").exists()
    assert (ROOT / "REFERENCES.bib").exists()
    assert (ROOT / "PRESENTATION_OUTLINE.md").exists()
    assert "f1-pit-strategy/figures/15_2027_circuit_priors.png" in (ROOT / "PRESENTATION_OUTLINE.md").read_text()
    assert not (ROOT / "claude").exists()


def test_refresh_status_documents_live_season() -> None:
    status = json.loads((LIGA / "outputs" / "advanced" / "refresh_status.json").read_text())
    live = status["2026-2027"]
    assert live["n_played_fixtures"] >= 1
    assert live["n_matches_with_player_stats"] >= 1
    source = json.loads((LIGA / "data" / "2026_2027" / "SOURCE.json").read_text())
    assert source["season"] == "2026-2027"
