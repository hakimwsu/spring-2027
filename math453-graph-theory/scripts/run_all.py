"""Run MATH 453 graph rankings for NBA and Liga Portugal.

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

from graph_methods import (
    build_league_bundle,
    hits,
    eigenvector_centrality,
    markov_stationary,
    minimum_feedback_arc_set,
    pagerank,
    passing_network_metrics,
    rank_correlations,
    ranking_from_scores,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"
FIGURES = ROOT / "figures"

LIGA_ESPN_MAP = {
    "FC Porto": "Porto",
    "Benfica": "Benfica",
    "Sporting CP": "Sporting CP",
    "Santa Clara": "Santa Clara",
    "Gil Vicente": "Gil Vicente",
    "Braga": "Sporting Braga",
    "Arouca": "Arouca",
    "Académico de Viseu": "Académico de Viseu",
    "Alverca": "Alverca",
    "FC Famalicao": "Famalicão",
    "C.D. Nacional": "Nacional",
    "Moreirense": "Moreirense",
    "Vitória de Guimaraes": "Vitória Guimarães",
    "Estrela": "Estrela",
    "Rio Ave": "Rio Ave",
    "Casa Pia": "Casa Pia",
    "Maritimo": "Marítimo",
    "Estoril": "Estoril",
}


def official_nba_ranks(games: pd.DataFrame, espn: pd.DataFrame) -> dict[str, int]:
    ranks = {row.abbreviation: int(row.rank) for row in espn.itertuples(index=False)}
    missing = set(games["home"]).union(games["away"]) - set(ranks)
    if missing:
        raise RuntimeError(f"NBA standings missing {missing}")
    return ranks


def official_liga_ranks(espn: pd.DataFrame) -> dict[str, int]:
    ranks = {}
    for row in espn.itertuples(index=False):
        short = LIGA_ESPN_MAP.get(row.espn_name)
        if short is None:
            raise RuntimeError(f"Unmapped ESPN Liga name {row.espn_name}")
        ranks[short] = int(row.rank)
    return ranks


def ranking_table(teams, scores, name) -> pd.DataFrame:
    order = ranking_from_scores(scores)
    return pd.DataFrame(
        {
            "team": order,
            "score": [scores[t] for t in order],
            "rank": np.arange(1, len(order) + 1),
            "method": name,
        }
    )


def analyze_league(name: str, games: pd.DataFrame, home: str, away: str, hs: str, aws: str, allow_draw: bool, official: dict[str, int]) -> dict:
    bundle = build_league_bundle(games, home, away, hs, aws, allow_draw)
    teams = bundle["teams"]
    win_graph = bundle["win_graph"]
    pr = {alpha: pagerank(win_graph, alpha=alpha) for alpha in (0.75, 0.85, 0.95)}
    markov = markov_stationary(win_graph)
    hubs, auths = hits(win_graph)
    eig = eigenvector_centrality(bundle["margin_graph"])
    win_pairs = [(loser, winner) for loser, winner, _, _ in bundle["wins"]]
    fas = minimum_feedback_arc_set(teams, win_pairs)
    tables = []
    correlations = {}
    for alpha, scores in pr.items():
        method = f"pagerank_{alpha:.2f}"
        tables.append(ranking_table(teams, scores, method))
        correlations[method] = rank_correlations(ranking_from_scores(scores), official)
    tables.append(ranking_table(teams, markov, "markov_stationary"))
    tables.append(ranking_table(teams, auths, "hits_authority"))
    tables.append(ranking_table(teams, hubs, "hits_hub"))
    tables.append(ranking_table(teams, eig, "margin_eigenvector"))
    correlations["markov_stationary"] = rank_correlations(ranking_from_scores(markov), official)
    correlations["hits_authority"] = rank_correlations(ranking_from_scores(auths), official)
    correlations["margin_eigenvector"] = rank_correlations(ranking_from_scores(eig), official)
    correlations["fas_order"] = rank_correlations(fas["order"], official)
    scc_t = [sorted(c) for c in bundle["scc_tarjan"]]
    scc_k = [sorted(c) for c in bundle["scc_kosaraju"]]
    if sorted(map(tuple, scc_t)) != sorted(map(tuple, scc_k)):
        raise RuntimeError(f"{name}: Tarjan and Kosaraju SCC partitions differ")
    return {
        "league": name,
        "n_teams": len(teams),
        "n_games": int(len(games)),
        "n_decisive_wins": len(bundle["wins"]),
        "n_draws": len(bundle["draws"]),
        "n_directed_3_cycles": len(bundle["cycles"]),
        "cycles": [list(c) for c in bundle["cycles"]],
        "scc": scc_t,
        "n_scc": len(scc_t),
        "largest_scc": max(len(c) for c in scc_t),
        "condensation_edges": bundle["condensation"],
        "participation": bundle["participation"],
        "pagerank": pr,
        "correlations": correlations,
        "fas": fas,
        "ranking_tables": pd.concat(tables, ignore_index=True),
        "official": official,
    }


def make_figures(nba: dict, liga: dict, passing_season: pd.DataFrame) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    part = nba["participation"].head(12)
    ax.barh(part["team"][::-1], part["directed_3_cycles"][::-1], color="#9b2226")
    ax.set_xlabel("Directed 3-cycles containing the team")
    ax.set_title("NBA circular-win participation")
    fig.tight_layout()
    fig.savefig(FIGURES / "01_nba_cycle_participation.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    part = liga["participation"]
    ax.barh(part["team"][::-1], part["directed_3_cycles"][::-1], color="#005f73")
    ax.set_xlabel("Directed 3-cycles containing the team")
    ax.set_title("Liga Portugal circular-win participation")
    fig.tight_layout()
    fig.savefig(FIGURES / "02_liga_cycle_participation.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    pr = nba["pagerank"][0.85]
    official = nba["official"]
    teams = sorted(pr)
    ax.scatter([official[t] for t in teams], [ranking_from_scores(pr).index(t) + 1 for t in teams])
    for t in teams:
        ax.annotate(t, (official[t], ranking_from_scores(pr).index(t) + 1), fontsize=7)
    ax.set_xlabel("ESPN official rank")
    ax.set_ylabel("PageRank rank (α=0.85)")
    ax.set_title("NBA PageRank versus official standings")
    fig.tight_layout()
    fig.savefig(FIGURES / "03_nba_pagerank_vs_standings.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    pr = liga["pagerank"][0.85]
    official = liga["official"]
    teams = sorted(pr)
    ax.scatter([official[t] for t in teams], [ranking_from_scores(pr).index(t) + 1 for t in teams])
    for t in teams:
        ax.annotate(t, (official[t], ranking_from_scores(pr).index(t) + 1), fontsize=7)
    ax.set_xlabel("Official rank")
    ax.set_ylabel("PageRank rank (α=0.85)")
    ax.set_title("Liga Portugal PageRank versus official table")
    fig.tight_layout()
    fig.savefig(FIGURES / "04_liga_pagerank_vs_standings.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    merged = passing_season.copy()
    ax.scatter(merged["mean_hhi"], merged["mean_gini"])
    for row in merged.itertuples(index=False):
        ax.annotate(row.team_name, (row.mean_hhi, row.mean_gini), fontsize=7)
    ax.set_xlabel("Mean match HHI of pass attempts")
    ax.set_ylabel("Mean match Gini of pass attempts")
    ax.set_title("Liga Portugal passing concentration")
    fig.tight_layout()
    fig.savefig(FIGURES / "05_liga_passing_concentration.png", dpi=140)
    plt.close(fig)


def write_report(nba: dict, liga: dict, passing_season: pd.DataFrame, source_nba: dict, source_liga: dict) -> None:
    def corr_line(bundle, method):
        c = bundle["correlations"][method]
        return f"Kendall τ = {c['kendall_tau']:.3f}, Spearman ρ = {c['spearman_rho']:.3f}"

    nba_cycles = nba["cycles"][:12]
    liga_cycles = liga["cycles"][:12]
    lines = [
        "# MATH 453 Graph Theory — circular wins and rankings",
        "",
        "Authored by Grok Bot. Results use verified 2026-27 match snapshots only.",
        "",
        "## Data cutoffs",
        "",
        f"- NBA regular season: **{source_nba['n_regular_season_games_excluding_cup_final']}** games through **{source_nba['nba_cutoff_date']}**, Cup final excluded",
        f"- Liga Portugal: **{source_liga['n_played']}** played matches through **{source_liga['liga_cutoff_date']}**, including Santa Clara 4-0 Estrela on 27 December 2026",
        "- Matches still in progress on 28 December 2026 were excluded",
        "",
        "## Circular wins",
        "",
        f"- NBA directed 3-cycles: **{nba['n_directed_3_cycles']}**. Largest SCC size: **{nba['largest_scc']}** of {nba['n_teams']} teams. SCC count: **{nba['n_scc']}**.",
        f"- Liga Portugal directed 3-cycles: **{liga['n_directed_3_cycles']}**. Largest SCC size: **{liga['largest_scc']}** of {liga['n_teams']} teams. SCC count: **{liga['n_scc']}**.",
        f"- NBA minimum unweighted feedback-arc upsets: **{nba['fas']['min_upsets']}** of {nba['fas']['n_unique_wins']} unique directed wins.",
        f"- Liga Portugal minimum unweighted feedback-arc upsets: **{liga['fas']['min_upsets']}** of {liga['fas']['n_unique_wins']} unique directed wins.",
        "",
        "Sample NBA Condorcet cycles, written as A ≻ B when A beat B:",
        "",
    ]
    for cyc in nba_cycles:
        lines.append(f"- {' ≻ '.join(cyc)} ≻ {cyc[0]}")
    lines += ["", "Sample Liga Portugal Condorcet cycles:", ""]
    for cyc in liga_cycles:
        lines.append(f"- {' ≻ '.join(cyc)} ≻ {cyc[0]}")
    lines += [
        "",
        "## Rankings versus official tables",
        "",
        f"- NBA PageRank α=0.85: {corr_line(nba, 'pagerank_0.85')}",
        f"- NBA PageRank α=0.75: {corr_line(nba, 'pagerank_0.75')}",
        f"- NBA PageRank α=0.95: {corr_line(nba, 'pagerank_0.95')}",
        f"- NBA Markov stationary: {corr_line(nba, 'markov_stationary')}",
        f"- NBA HITS authority: {corr_line(nba, 'hits_authority')}",
        f"- Liga PageRank α=0.85: {corr_line(liga, 'pagerank_0.85')}",
        f"- Liga Markov stationary: {corr_line(liga, 'markov_stationary')}",
        f"- Liga HITS authority: {corr_line(liga, 'hits_authority')}",
        "",
        "## Passing network",
        "",
        f"- Team-season mean HHI range: **{passing_season['mean_hhi'].min():.3f}** to **{passing_season['mean_hhi'].max():.3f}**",
        f"- Santa Clara vs Estrela Opta passes remain **384 vs 340** in the snapshot used for match-level pass share.",
        "",
        "## Figures",
        "",
        "- `figures/01_nba_cycle_participation.png`",
        "- `figures/02_liga_cycle_participation.png`",
        "- `figures/03_nba_pagerank_vs_standings.png`",
        "- `figures/04_liga_pagerank_vs_standings.png`",
        "- `figures/05_liga_passing_concentration.png`",
        "",
        "## Reproduce",
        "",
        "```bash",
        "python3 math453-graph-theory/scripts/run_all.py",
        "python3 -m pytest math453-graph-theory/tests/test_course_math453.py tests/test_math453.py -q",
        "```",
        "",
    ]
    (ROOT / "GROK_BOT_REPORT.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    nba_games = pd.read_csv(DATA / "nba_games_regular_season.csv")
    liga_games = pd.read_csv(DATA / "liga_matches_played.csv")
    nba_espn = pd.read_csv(DATA / "nba_espn_standings.csv")
    liga_espn = pd.read_csv(DATA / "liga_espn_standings.csv")
    players = pd.read_csv(DATA / "liga_player_match_passing.csv")
    source_nba = json.loads((DATA / "NBA_SOURCE.json").read_text())
    source_liga = json.loads((DATA / "LIGA_SOURCE.json").read_text())

    nba = analyze_league(
        "NBA",
        nba_games,
        "home",
        "away",
        "home_pts",
        "away_pts",
        False,
        official_nba_ranks(nba_games, nba_espn),
    )
    liga = analyze_league(
        "Liga Portugal",
        liga_games,
        "home_team_short",
        "away_team_short",
        "home_score",
        "away_score",
        True,
        official_liga_ranks(liga_espn),
    )
    passing_season, passing_matches = passing_network_metrics(players, liga_games)
    nba["ranking_tables"].to_csv(OUTPUTS / "nba_rankings.csv", index=False)
    liga["ranking_tables"].to_csv(OUTPUTS / "liga_rankings.csv", index=False)
    nba["participation"].to_csv(OUTPUTS / "nba_cycle_participation.csv", index=False)
    liga["participation"].to_csv(OUTPUTS / "liga_cycle_participation.csv", index=False)
    pd.DataFrame(nba["cycles"], columns=["a", "b", "c"]).to_csv(OUTPUTS / "nba_directed_3_cycles.csv", index=False)
    pd.DataFrame(liga["cycles"], columns=["a", "b", "c"]).to_csv(OUTPUTS / "liga_directed_3_cycles.csv", index=False)
    passing_season.to_csv(OUTPUTS / "liga_passing_concentration.csv", index=False)
    passing_matches.to_csv(OUTPUTS / "liga_match_pass_shares.csv", index=False)
    pd.DataFrame(nba["fas"]["upsets"]).to_csv(OUTPUTS / "nba_fas_upsets.csv", index=False)
    pd.DataFrame(liga["fas"]["upsets"]).to_csv(OUTPUTS / "liga_fas_upsets.csv", index=False)

    serial = {
        "nba": {k: v for k, v in nba.items() if k not in {"participation", "ranking_tables", "pagerank"}},
        "liga": {k: v for k, v in liga.items() if k not in {"participation", "ranking_tables", "pagerank"}},
        "nba_pagerank_085_top5": ranking_from_scores(nba["pagerank"][0.85])[:5],
        "liga_pagerank_085_top5": ranking_from_scores(liga["pagerank"][0.85])[:5],
    }
    serial["nba"]["pagerank"] = {str(k): v for k, v in nba["pagerank"].items()}
    serial["liga"]["pagerank"] = {str(k): v for k, v in liga["pagerank"].items()}
    (OUTPUTS / "summary.json").write_text(json.dumps(serial, indent=2, default=str) + "\n")
    make_figures(nba, liga, passing_season)
    write_report(nba, liga, passing_season, source_nba, source_liga)
    print(
        json.dumps(
            {
                "nba_cycles": nba["n_directed_3_cycles"],
                "liga_cycles": liga["n_directed_3_cycles"],
                "nba_fas": nba["fas"]["min_upsets"],
                "liga_fas": liga["fas"]["min_upsets"],
                "nba_pr_tau": nba["correlations"]["pagerank_0.85"]["kendall_tau"],
                "liga_pr_tau": liga["correlations"]["pagerank_0.85"]["kendall_tau"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
