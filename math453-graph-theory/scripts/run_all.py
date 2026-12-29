"""Run MATH 453 graph rankings for men's NCAA Division I basketball.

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
    eigenvector_centrality,
    hits,
    markov_stationary,
    minimum_feedback_arc_set,
    pagerank,
    rank_correlations,
    ranking_from_scores,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"
FIGURES = ROOT / "figures"


def greedy_fas_upsets(order: list[str], win_pairs: list[tuple[str, str]]) -> int:
    rank = {team: i for i, team in enumerate(order)}
    return int(sum(1 for loser, winner in set(win_pairs) if rank[loser] < rank[winner]))


def conference_structure(games: pd.DataFrame, teams: pd.DataFrame) -> dict:
    n = len(games)
    intra = int(games["same_conference"].sum())
    bridges = (
        games.loc[~games["same_conference"], ["away_conference", "home_conference"]]
        .value_counts()
        .reset_index(name="n_games")
        .sort_values("n_games", ascending=False)
    )
    conf_rows = []
    for conf, group in teams.groupby("conference"):
        members = set(group["display_name"])
        sub = games[games.home.isin(members) & games.away.isin(members)]
        conf_rows.append(
            {
                "conference": conf,
                "n_teams": int(len(group)),
                "n_intra_games": int(len(sub)),
                "mean_win_percent": float(group["win_percent"].mean()),
            }
        )
    return {
        "n_games": n,
        "n_intra_conference": intra,
        "n_nonconference": n - intra,
        "intra_share": intra / n if n else float("nan"),
        "n_conference_bridges": int(len(bridges)),
        "bridges": bridges,
        "conference_table": pd.DataFrame(conf_rows).sort_values("conference"),
    }


def conference_fas(games: pd.DataFrame, teams: pd.DataFrame) -> pd.DataFrame:
    rows = []
    name_by_id = dict(zip(teams.team_id.astype(str), teams.display_name))
    games = games.copy()
    games["home_id"] = games["home_id"].astype(str)
    games["away_id"] = games["away_id"].astype(str)
    for conf, group in teams.groupby("conference"):
        ids = set(group.team_id.astype(str))
        sub = games[games.home_id.isin(ids) & games.away_id.isin(ids)]
        if len(group) < 3 or sub.empty:
            rows.append({"conference": conf, "n_teams": int(len(group)), "n_games": int(len(sub)), "min_upsets": 0, "n_unique_wins": 0})
            continue
        names = [name_by_id[i] for i in sorted(ids)]
        win_pairs = []
        for rec in sub.itertuples(index=False):
            if rec.home_score > rec.away_score:
                win_pairs.append((rec.away, rec.home))
            else:
                win_pairs.append((rec.home, rec.away))
        fas = minimum_feedback_arc_set(names, win_pairs)
        rows.append(
            {
                "conference": conf,
                "n_teams": int(len(group)),
                "n_games": int(len(sub)),
                "min_upsets": fas["min_upsets"],
                "n_unique_wins": fas["n_unique_wins"],
            }
        )
    return pd.DataFrame(rows).sort_values(["min_upsets", "conference"], ascending=[False, True])


def coaches_poll_table(rankings: pd.DataFrame, teams: pd.DataFrame) -> pd.DataFrame:
    poll = rankings[rankings["poll"] == "Coaches Poll"].copy()
    poll["team_id"] = poll["team_id"].astype(str)
    merged = poll.merge(
        teams[["team_id", "display_name", "win_percent"]],
        on="team_id",
        how="left",
        suffixes=("_poll", ""),
    )
    if merged["display_name"].isna().any():
        missing = merged.loc[merged["display_name"].isna(), "team_id"].tolist()
        raise RuntimeError(f"Coaches Poll team IDs missing from D-I standings: {missing}")
    return merged.sort_values("rank")


def make_figures(summary: dict, participation: pd.DataFrame, teams: pd.DataFrame, pagerank_scores: dict, poll: pd.DataFrame) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    top = participation.head(15)
    ax.barh(top["team"][::-1], top["directed_3_cycles"][::-1], color="#9b2226")
    ax.set_xlabel("Directed 3-cycles containing the team")
    ax.set_title("NCAA D-I circular-win participation")
    fig.tight_layout()
    fig.savefig(FIGURES / "01_cycle_participation.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(teams["win_percent"], [pagerank_scores[name] for name in teams["display_name"]], s=12, alpha=0.7)
    ax.set_xlabel("Win percentage")
    ax.set_ylabel("PageRank α=0.85")
    ax.set_title("PageRank versus win percentage")
    fig.tight_layout()
    fig.savefig(FIGURES / "02_pagerank_vs_winpct.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    pr_order = ranking_from_scores(pagerank_scores)
    pr_rank = {team: i + 1 for i, team in enumerate(pr_order)}
    ax.scatter(poll["rank"], [pr_rank[name] for name in poll["display_name"]])
    for row in poll.itertuples(index=False):
        ax.annotate(str(row.location), (row.rank, pr_rank[row.display_name]), fontsize=7)
    ax.set_xlabel("Coaches Poll rank")
    ax.set_ylabel("PageRank rank")
    ax.set_title("PageRank versus Coaches Poll Top 25")
    fig.tight_layout()
    fig.savefig(FIGURES / "03_pagerank_vs_coaches_poll.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    conf = pd.DataFrame(summary["conference_table"]).sort_values("conference")
    ax.barh(conf["conference"][::-1], conf["n_intra_games"][::-1], color="#005f73")
    ax.set_xlabel("Intra-conference D-I games")
    ax.set_title("Conference-heavy residual schedule through 28 December")
    fig.tight_layout()
    fig.savefig(FIGURES / "04_conference_games.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    fas = pd.read_csv(OUTPUTS / "conference_fas.csv").head(12)
    ax.barh(fas["conference"][::-1], fas["min_upsets"][::-1], color="#bb3e03")
    ax.set_xlabel("Exact minimum feedback-arc upsets")
    ax.set_title("Conference minimum-upset counts")
    fig.tight_layout()
    fig.savefig(FIGURES / "05_conference_fas.png", dpi=140)
    plt.close(fig)


def write_report(summary: dict) -> None:
    lines = [
        "# MATH 453 Graph Theory — men's NCAA Division I basketball",
        "",
        "Authored by Grok Bot. Results use verified 2026-27 ESPN men's D-I results only.",
        "",
        "## Data cutoff and opponent policy",
        "",
        f"- Completed D-I vs D-I games: **{summary['n_games']}** from **{summary['first_date']}** through **{summary['cutoff']}**",
        f"- D-I teams in the ESPN standings list: **{summary['n_teams']}** across **{summary['n_conferences']}** conferences",
        f"- Dropped non-D-I opponent games: **{summary['n_dropped_non_d1']}**. Games with a non-D-I opponent were dropped rather than grouped.",
        f"- Source: `{summary['source_note']}`",
        "- AP Top 25 and NET were not present in the public ESPN rankings payload at retrieval. Rank comparisons use the verified Coaches Poll Week 9 and win percentage. Those missing ranks were not invented.",
        "",
        "## Circular wins and connectivity",
        "",
        f"- Directed 3-cycles: **{summary['n_directed_3_cycles']}**",
        f"- Strongly connected components: **{summary['n_scc']}**; largest SCC size **{summary['largest_scc']}**",
        f"- Greedy feedback-arc upsets under win-percentage order: **{summary['greedy_fas_upsets']}** of {summary['n_unique_wins']} unique directed wins",
        "- Exact full-graph minimum feedback arc set was not computed: 365 teams make the linear-order MILP impractical. Exact FAS was computed inside each conference.",
        "",
        "Sample Condorcet cycles, written as A ≻ B when A beat B:",
        "",
    ]
    for cyc in summary["sample_cycles"]:
        lines.append(f"- {' ≻ '.join(cyc)} ≻ {cyc[0]}")
    lines += [
        "",
        "## Rankings",
        "",
        f"- PageRank α=0.85 vs win percentage: Kendall τ = **{summary['corr_winpct']['kendall_tau']:.3f}**, Spearman ρ = **{summary['corr_winpct']['spearman_rho']:.3f}**",
        f"- PageRank α=0.75 vs win percentage: Kendall τ = **{summary['corr_winpct_075']['kendall_tau']:.3f}**",
        f"- PageRank α=0.95 vs win percentage: Kendall τ = **{summary['corr_winpct_095']['kendall_tau']:.3f}**",
        f"- PageRank α=0.85 vs Coaches Poll Top 25, using each team's global PageRank rank: Kendall τ = **{summary['corr_poll']['kendall_tau']:.3f}**, Spearman ρ = **{summary['corr_poll']['spearman_rho']:.3f}**",
        f"- PageRank α=0.85 vs Coaches Poll Top 25, re-ranked inside the poll: Kendall τ = **{summary['corr_poll_within_top25']['kendall_tau']:.3f}**, Spearman ρ = **{summary['corr_poll_within_top25']['spearman_rho']:.3f}**",
        f"- HITS authority vs win percentage: Kendall τ = **{summary['corr_hits']['kendall_tau']:.3f}**",
        f"- PageRank top 5: {', '.join(summary['pagerank_top5'])}",
        "- The Coaches Poll comparison is weak at this cutoff because conference play has barely started and PageRank follows the sparse win graph rather than résumé narratives. Win percentage remains the broader ranking check.",
        "",
        "## Conference structure",
        "",
        f"- Intra-conference games: **{summary['n_intra_conference']}** ({summary['intra_share']:.3f} of kept games)",
        f"- Non-conference D-I games / bridges: **{summary['n_nonconference']}**",
        f"- Distinct conference-pair bridges: **{summary['n_conference_bridges']}**",
        "",
        "## Figures",
        "",
        "- `figures/01_cycle_participation.png`",
        "- `figures/02_pagerank_vs_winpct.png`",
        "- `figures/03_pagerank_vs_coaches_poll.png`",
        "- `figures/04_conference_games.png`",
        "- `figures/05_conference_fas.png`",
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
    games = pd.read_csv(DATA / "ncaa_games.csv")
    teams = pd.read_csv(DATA / "ncaa_teams.csv")
    rankings = pd.read_csv(DATA / "ncaa_rankings.csv")
    dropped = pd.read_csv(DATA / "ncaa_dropped_games.csv")
    source = json.loads((DATA / "NCAA_SOURCE.json").read_text())
    games["home_id"] = games["home_id"].astype(str)
    games["away_id"] = games["away_id"].astype(str)
    teams["team_id"] = teams["team_id"].astype(str)

    bundle = build_league_bundle(games, "home", "away", "home_score", "away_score", False)
    if sorted(map(tuple, bundle["scc_tarjan"])) != sorted(map(tuple, bundle["scc_kosaraju"])):
        raise RuntimeError("Tarjan and Kosaraju SCC partitions differ")
    pr = {alpha: pagerank(bundle["win_graph"], alpha=alpha) for alpha in (0.75, 0.85, 0.95)}
    markov = markov_stationary(bundle["win_graph"])
    hubs, auths = hits(bundle["win_graph"])
    eig = eigenvector_centrality(bundle["margin_graph"])
    win_pct_rank = {row.display_name: int(row.win_pct_rank) for row in teams.itertuples(index=False)}
    poll = coaches_poll_table(rankings, teams)
    poll_rank = {row.display_name: int(row.rank) for row in poll.itertuples(index=False)}
    win_pairs = [(loser, winner) for loser, winner, _, _ in bundle["wins"]]
    winpct_order = teams.sort_values(["win_percent", "wins", "display_name"], ascending=[False, False, True])["display_name"].tolist()
    structure = conference_structure(games, teams)
    fas_table = conference_fas(games, teams)
    fas_table.to_csv(OUTPUTS / "conference_fas.csv", index=False)
    structure["bridges"].to_csv(OUTPUTS / "conference_bridges.csv", index=False)
    structure["conference_table"].to_csv(OUTPUTS / "conference_summary.csv", index=False)
    bundle["participation"].to_csv(OUTPUTS / "cycle_participation.csv", index=False)
    pd.DataFrame(bundle["cycles"], columns=["a", "b", "c"]).to_csv(OUTPUTS / "directed_3_cycles.csv", index=False)

    ranking_rows = []
    for alpha, scores in pr.items():
        order = ranking_from_scores(scores)
        ranking_rows.append(pd.DataFrame({"team": order, "score": [scores[t] for t in order], "rank": np.arange(1, len(order) + 1), "method": f"pagerank_{alpha:.2f}"}))
    for name, scores in (("markov_stationary", markov), ("hits_authority", auths), ("hits_hub", hubs), ("margin_eigenvector", eig)):
        order = ranking_from_scores(scores)
        ranking_rows.append(pd.DataFrame({"team": order, "score": [scores[t] for t in order], "rank": np.arange(1, len(order) + 1), "method": name}))
    pd.concat(ranking_rows, ignore_index=True).to_csv(OUTPUTS / "rankings.csv", index=False)
    poll.to_csv(OUTPUTS / "coaches_poll_matched.csv", index=False)

    summary = {
        "cutoff": source["cutoff_date"],
        "first_date": source["first_game_date"],
        "n_games": int(len(games)),
        "n_teams": int(len(teams)),
        "n_conferences": int(teams["conference"].nunique()),
        "n_dropped_non_d1": int((dropped["drop_reason"] == "non_d1_opponent").sum()) if len(dropped) else 0,
        "source_note": source["scoreboard_url_template"],
        "n_directed_3_cycles": len(bundle["cycles"]),
        "n_scc": len(bundle["scc_tarjan"]),
        "largest_scc": max(len(c) for c in bundle["scc_tarjan"]),
        "n_unique_wins": len(set(win_pairs)),
        "greedy_fas_upsets": greedy_fas_upsets(winpct_order, win_pairs),
        "sample_cycles": [list(c) for c in bundle["cycles"][:12]],
        "corr_winpct": rank_correlations(ranking_from_scores(pr[0.85]), win_pct_rank),
        "corr_winpct_075": rank_correlations(ranking_from_scores(pr[0.75]), win_pct_rank),
        "corr_winpct_095": rank_correlations(ranking_from_scores(pr[0.95]), win_pct_rank),
        "corr_poll": rank_correlations(ranking_from_scores(pr[0.85]), poll_rank),
        "corr_poll_within_top25": rank_correlations(
            [team for team in ranking_from_scores(pr[0.85]) if team in poll_rank],
            poll_rank,
        ),
        "corr_hits": rank_correlations(ranking_from_scores(auths), win_pct_rank),
        "pagerank_top5": ranking_from_scores(pr[0.85])[:5],
        "n_intra_conference": structure["n_intra_conference"],
        "n_nonconference": structure["n_nonconference"],
        "intra_share": structure["intra_share"],
        "n_conference_bridges": structure["n_conference_bridges"],
        "conference_table": structure["conference_table"].to_dict(orient="records"),
        "scc": bundle["scc_tarjan"],
    }
    (OUTPUTS / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    make_figures(summary, bundle["participation"], teams, pr[0.85], poll)
    write_report(summary)
    print(json.dumps({k: summary[k] for k in ("n_games", "n_directed_3_cycles", "largest_scc", "greedy_fas_upsets", "pagerank_top5")}, indent=2))


if __name__ == "__main__":
    main()
