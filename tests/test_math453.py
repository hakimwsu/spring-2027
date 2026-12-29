"""MATH 453 NCAA D-I graph-theory invariants.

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
    cycles = directed_triangles(graph)
    assert cycles == [("A", "B", "C")]
    ranks = pagerank(graph, alpha=0.85)
    assert abs(sum(ranks.values()) - 1.0) < 1e-9
    fas = minimum_feedback_arc_set(["A", "B", "C"], [("B", "A"), ("C", "B"), ("A", "C")])
    assert fas["min_upsets"] == 1


def test_ncaa_outputs() -> None:
    games = pd.read_csv(PROJ / "data" / "ncaa_games.csv")
    teams = pd.read_csv(PROJ / "data" / "ncaa_teams.csv")
    dropped = pd.read_csv(PROJ / "data" / "ncaa_dropped_games.csv")
    source = json.loads((PROJ / "data" / "NCAA_SOURCE.json").read_text())
    assert source["cutoff_date"] == "2026-12-28"
    assert len(teams) == 365
    assert len(games) >= 2000
    assert games["date"].max() <= "2026-12-28"
    assert (games["home_score"] != games["away_score"]).all()
    assert (dropped["drop_reason"] == "non_d1_opponent").sum() >= 1
    poll = pd.read_csv(PROJ / "data" / "ncaa_rankings.csv")
    assert set(poll["poll"]) == {"Coaches Poll"}
    assert len(poll) == 25
    summary = json.loads((PROJ / "outputs" / "summary.json").read_text())
    assert summary["n_directed_3_cycles"] > 0
    assert summary["largest_scc"] > 100
    cycles = pd.read_csv(PROJ / "outputs" / "directed_3_cycles.csv")
    assert len(cycles) == summary["n_directed_3_cycles"]
    rankings = pd.read_csv(PROJ / "outputs" / "rankings.csv")
    assert set(rankings["method"]) >= {"pagerank_0.75", "pagerank_0.85", "pagerank_0.95", "markov_stationary", "hits_authority"}
    fas = pd.read_csv(PROJ / "outputs" / "conference_fas.csv")
    assert len(fas) == 32
    for name in [
        "01_cycle_participation.png",
        "02_pagerank_vs_winpct.png",
        "03_pagerank_vs_coaches_poll.png",
        "04_conference_games.png",
        "05_conference_fas.png",
    ]:
        assert (PROJ / "figures" / name).exists()
    report = (PROJ / "GROK_BOT_REPORT.md").read_text()
    assert "non-D-I" in report
    assert "Coaches Poll" in report
    assert "AP Top 25 and NET were not present" in report
    assert "NBA" not in report
    assert "Liga Portugal" not in report
