"""MATH 453 graph-theory invariants.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "math453-graph-theory"
sys.path.insert(0, str(PROJ / "scripts"))

from graph_methods import (  # noqa: E402
    directed_triangles,
    kosaraju_scc,
    minimum_feedback_arc_set,
    pagerank,
    tarjan_scc,
)


def test_scc_and_cycles_on_toy_graph() -> None:
    graph = {"A": {"B": 1.0}, "B": {"C": 1.0}, "C": {"A": 1.0}, "D": {}}
    tarjan = {tuple(c) for c in tarjan_scc(graph)}
    kosaraju = {tuple(c) for c in kosaraju_scc(graph)}
    assert tarjan == kosaraju
    assert ("A", "B", "C") in tarjan or ("A", "C", "B") in {tuple(sorted(c)) for c in tarjan}
    cycles = directed_triangles(graph)
    assert len(cycles) == 1
    ranks = pagerank(graph, alpha=0.85)
    assert abs(sum(ranks.values()) - 1.0) < 1e-9
    fas = minimum_feedback_arc_set(["A", "B", "C"], [("B", "A"), ("C", "B"), ("A", "C")])
    assert fas["min_upsets"] == 1


def test_live_league_outputs() -> None:
    nba = pd.read_csv(PROJ / "data" / "nba_games_regular_season.csv")
    liga = pd.read_csv(PROJ / "data" / "liga_matches_played.csv")
    assert len(nba) == 477
    assert len(liga) == 135
    santa = liga[(liga.home_team_short == "Santa Clara") & (liga.away_team_short == "Estrela")]
    assert len(santa) == 1
    assert int(santa.iloc[0]["home_score"]) == 4
    assert int(santa.iloc[0]["away_score"]) == 0
    players = pd.read_csv(PROJ / "data" / "liga_player_match_passing.csv")
    match_id = santa.iloc[0]["match_id"]
    totals = players[players.match_id == match_id].groupby("team_name")["totalPass"].sum()
    assert totals["Santa Clara"] == 384
    assert totals["Estrela"] == 340
    summary = json.loads((PROJ / "outputs" / "summary.json").read_text())
    assert summary["nba"]["n_directed_3_cycles"] > 0
    assert summary["liga"]["n_directed_3_cycles"] > 0
    assert summary["nba"]["fas"]["min_upsets"] > 0
    assert summary["liga"]["fas"]["min_upsets"] > 0
    assert summary["nba"]["largest_scc"] == 30
    nba_cycles = pd.read_csv(PROJ / "outputs" / "nba_directed_3_cycles.csv")
    liga_cycles = pd.read_csv(PROJ / "outputs" / "liga_directed_3_cycles.csv")
    assert len(nba_cycles) == summary["nba"]["n_directed_3_cycles"]
    assert len(liga_cycles) == summary["liga"]["n_directed_3_cycles"]
    rankings = pd.read_csv(PROJ / "outputs" / "nba_rankings.csv")
    assert set(rankings["method"]) >= {"pagerank_0.75", "pagerank_0.85", "pagerank_0.95", "markov_stationary", "hits_authority"}
    passing = pd.read_csv(PROJ / "outputs" / "liga_passing_concentration.csv")
    assert len(passing) == 18
    for name in [
        "01_nba_cycle_participation.png",
        "02_liga_cycle_participation.png",
        "03_nba_pagerank_vs_standings.png",
        "04_liga_pagerank_vs_standings.png",
        "05_liga_passing_concentration.png",
    ]:
        assert (PROJ / "figures" / name).exists()
    report = (PROJ / "GROK_BOT_REPORT.md").read_text()
    assert "Santa Clara 4-0 Estrela" in report
    assert "401909456" not in report or "Cup final excluded" in report
