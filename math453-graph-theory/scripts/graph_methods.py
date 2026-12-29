"""Directed win graphs, circular wins, rankings, and passing networks.

Authored by Grok Bot.
"""

from __future__ import annotations

from collections import defaultdict, deque
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.stats import kendalltau, spearmanr


def teams_from_games(games: pd.DataFrame, home_col: str, away_col: str) -> list[str]:
    return sorted(set(games[home_col]).union(set(games[away_col])))


def win_edges(games: pd.DataFrame, home_col: str, away_col: str, home_score: str, away_score: str, allow_draw: bool):
    wins = []
    draws = []
    margins = []
    for row in games.itertuples(index=False):
        home = getattr(row, home_col)
        away = getattr(row, away_col)
        hs = float(getattr(row, home_score))
        aws = float(getattr(row, away_score))
        margins.append((home, away, hs - aws))
        if hs > aws:
            wins.append((away, home, 1.0, hs - aws))  # loser -> winner
        elif aws > hs:
            wins.append((home, away, 1.0, aws - hs))
        elif allow_draw:
            draws.append((home, away))
        else:
            raise RuntimeError(f"Unexpected draw: {home} vs {away}")
    return wins, draws, margins


def adjacency(teams: list[str], edges: list[tuple[str, str, float]]) -> dict[str, dict[str, float]]:
    graph = {t: {} for t in teams}
    for src, dst, weight in edges:
        graph[src][dst] = graph[src].get(dst, 0.0) + float(weight)
    return graph


def reverse_graph(graph: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    rev = {t: {} for t in graph}
    for src, dests in graph.items():
        for dst, weight in dests.items():
            rev[dst][src] = rev[dst].get(src, 0.0) + weight
    return rev


def tarjan_scc(graph: dict[str, dict[str, float]]) -> list[list[str]]:
    index = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    components: list[list[str]] = []

    def strongconnect(node: str) -> None:
        nonlocal index
        indices[node] = index
        lowlink[node] = index
        index += 1
        stack.append(node)
        on_stack.add(node)
        for nbr in graph[node]:
            if nbr not in indices:
                strongconnect(nbr)
                lowlink[node] = min(lowlink[node], lowlink[nbr])
            elif nbr in on_stack:
                lowlink[node] = min(lowlink[node], indices[nbr])
        if lowlink[node] == indices[node]:
            component = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                component.append(w)
                if w == node:
                    break
            components.append(sorted(component))

    for node in sorted(graph):
        if node not in indices:
            strongconnect(node)
    return components


def kosaraju_scc(graph: dict[str, dict[str, float]]) -> list[list[str]]:
    seen: set[str] = set()
    order: list[str] = []

    def dfs(node: str) -> None:
        seen.add(node)
        for nbr in graph[node]:
            if nbr not in seen:
                dfs(nbr)
        order.append(node)

    for node in sorted(graph):
        if node not in seen:
            dfs(node)
    rev = reverse_graph(graph)
    seen.clear()
    components = []

    def dfs_rev(node: str, component: list[str]) -> None:
        seen.add(node)
        component.append(node)
        for nbr in rev[node]:
            if nbr not in seen:
                dfs_rev(nbr, component)

    for node in reversed(order):
        if node not in seen:
            component: list[str] = []
            dfs_rev(node, component)
            components.append(sorted(component))
    return components


def condensation_edges(graph: dict[str, dict[str, float]], components: list[list[str]]) -> list[tuple[int, int]]:
    owner = {}
    for i, comp in enumerate(components):
        for team in comp:
            owner[team] = i
    edges = set()
    for src, dests in graph.items():
        for dst in dests:
            if owner[src] != owner[dst]:
                edges.add((owner[src], owner[dst]))
    return sorted(edges)


def directed_triangles(graph: dict[str, dict[str, float]]) -> list[tuple[str, str, str]]:
    """Enumerate directed 3-cycles A -> B -> C -> A, canonicalized by rotation."""
    cycles = []
    seen = set()
    nodes = sorted(graph)
    index = {node: i for i, node in enumerate(nodes)}
    for a in nodes:
        ia = index[a]
        for b in graph[a]:
            if index[b] <= ia:
                continue
            for c in graph[b]:
                if index[c] <= ia or c == a:
                    continue
                if a in graph[c]:
                    rotated = min([(a, b, c), (b, c, a), (c, a, b)])
                    if rotated not in seen:
                        seen.add(rotated)
                        cycles.append(rotated)
        # The opposite orientation a -> c -> b -> a is captured when the start node is the smallest label.
    # Also catch cycles whose middle labels are ordered the other way by scanning reverse edges.
    rev = reverse_graph(graph)
    for a in nodes:
        ia = index[a]
        for b in rev[a]:
            if index[b] <= ia:
                continue
            for c in rev[b]:
                if index[c] <= ia or c == a:
                    continue
                if a in rev[c]:
                    rotated = min([(a, c, b), (c, b, a), (b, a, c)])
                    if rotated not in seen:
                        seen.add(rotated)
                        cycles.append(rotated)
    return sorted(cycles)


def cycle_participation(teams: list[str], cycles: list[tuple[str, str, str]]) -> pd.DataFrame:
    counts = {t: 0 for t in teams}
    for a, b, c in cycles:
        counts[a] += 1
        counts[b] += 1
        counts[c] += 1
    return pd.DataFrame({"team": teams, "directed_3_cycles": [counts[t] for t in teams]}).sort_values(
        ["directed_3_cycles", "team"], ascending=[False, True]
    )


def pagerank(graph: dict[str, dict[str, float]], alpha: float = 0.85, tol: float = 1e-12, max_iter: int = 1000) -> dict[str, float]:
    teams = sorted(graph)
    n = len(teams)
    index = {t: i for i, t in enumerate(teams)}
    out_weight = np.array([sum(graph[t].values()) for t in teams], dtype=float)
    rank = np.full(n, 1.0 / n)
    teleport = np.full(n, 1.0 / n)
    for _ in range(max_iter):
        nxt = (1.0 - alpha) * teleport
        dangling = rank[out_weight == 0].sum()
        nxt += alpha * dangling * teleport
        for src in teams:
            i = index[src]
            if out_weight[i] == 0:
                continue
            share = alpha * rank[i] / out_weight[i]
            for dst, weight in graph[src].items():
                nxt[index[dst]] += share * weight
        if np.linalg.norm(nxt - rank, 1) < tol:
            rank = nxt
            break
        rank = nxt
    rank = rank / rank.sum()
    return {t: float(rank[index[t]]) for t in teams}


def markov_stationary(graph: dict[str, dict[str, float]], tol: float = 1e-12) -> dict[str, float]:
    """Stationary distribution of the win-graph walk with uniform teleport 0.15."""
    return pagerank(graph, alpha=0.85, tol=tol)


def hits(graph: dict[str, dict[str, float]], tol: float = 1e-12, max_iter: int = 1000) -> tuple[dict[str, float], dict[str, float]]:
    teams = sorted(graph)
    n = len(teams)
    index = {t: i for i, t in enumerate(teams)}
    hub = np.full(n, 1.0 / np.sqrt(n))
    auth = np.full(n, 1.0 / np.sqrt(n))
    for _ in range(max_iter):
        new_auth = np.zeros(n)
        for src in teams:
            for dst, weight in graph[src].items():
                new_auth[index[dst]] += hub[index[src]] * weight
        new_hub = np.zeros(n)
        for src in teams:
            for dst, weight in graph[src].items():
                new_hub[index[src]] += new_auth[index[dst]] * weight
        if np.linalg.norm(new_auth) == 0 or np.linalg.norm(new_hub) == 0:
            break
        new_auth /= np.linalg.norm(new_auth)
        new_hub /= np.linalg.norm(new_hub)
        if np.linalg.norm(new_auth - auth) < tol and np.linalg.norm(new_hub - hub) < tol:
            auth, hub = new_auth, new_hub
            break
        auth, hub = new_auth, new_hub
    return (
        {t: float(hub[index[t]]) for t in teams},
        {t: float(auth[index[t]]) for t in teams},
    )


def eigenvector_centrality(graph: dict[str, dict[str, float]], tol: float = 1e-12, max_iter: int = 1000) -> dict[str, float]:
    teams = sorted(graph)
    n = len(teams)
    index = {t: i for i, t in enumerate(teams)}
    vec = np.full(n, 1.0 / np.sqrt(n))
    for _ in range(max_iter):
        nxt = np.zeros(n)
        for src in teams:
            for dst, weight in graph[src].items():
                nxt[index[dst]] += vec[index[src]] * weight
        norm = np.linalg.norm(nxt)
        if norm == 0:
            break
        nxt /= norm
        if np.linalg.norm(nxt - vec) < tol:
            vec = nxt
            break
        vec = nxt
    return {t: float(vec[index[t]]) for t in teams}


def ranking_from_scores(scores: dict[str, float], higher_is_better: bool = True) -> list[str]:
    return sorted(scores, key=lambda t: ((-scores[t]) if higher_is_better else scores[t], t))


def rank_correlations(order: list[str], official_rank: dict[str, int]) -> dict:
    teams = [t for t in order if t in official_rank]
    model_rank = {t: i + 1 for i, t in enumerate(order)}
    x = [model_rank[t] for t in teams]
    y = [official_rank[t] for t in teams]
    tau = kendalltau(x, y)
    rho = spearmanr(x, y)
    return {
        "n": len(teams),
        "kendall_tau": float(tau.statistic) if tau.statistic is not None else float("nan"),
        "kendall_pvalue": float(tau.pvalue) if tau.pvalue is not None else float("nan"),
        "spearman_rho": float(rho.statistic) if rho.statistic is not None else float("nan"),
        "spearman_pvalue": float(rho.pvalue) if rho.pvalue is not None else float("nan"),
    }


def minimum_feedback_arc_set(teams: list[str], win_pairs: list[tuple[str, str]]) -> dict:
    """Exact unweighted minimum feedback arc set via binary MILP.

    win_pairs are (loser, winner) meaning winner beat loser. A ranking order
    is encoded by binary beat variables; a backward win is an upset.
    """
    n = len(teams)
    index = {t: i for i, t in enumerate(teams)}
    # Variables: for i<j, x_ij = 1 if i ranked above j. Plus one slack per unique directed win.
    pair_index = {}
    cols = 0
    for i, j in combinations(range(n), 2):
        pair_index[(i, j)] = cols
        cols += 1
    unique_wins = sorted(set(win_pairs))
    slack_start = cols
    cols += len(unique_wins)

    # Objective: minimize number of upset wins.
    c = np.zeros(cols)
    c[slack_start:] = 1.0

    constraints = []
    lb = []
    ub = []

    # Transitivity: x_ij + x_jk - x_ik is in {0,1} for i<j<k after orientation.
    # Use the tournament linear-order constraints:
    # For i<j<k:
    #   x_ij + x_jk - x_ik <= 1
    #  -x_ij - x_jk + x_ik <= 0
    for i, j, k in combinations(range(n), 3):
        row = np.zeros(cols)
        row[pair_index[(i, j)]] = 1
        row[pair_index[(j, k)]] = 1
        row[pair_index[(i, k)]] = -1
        constraints.append(row)
        lb.append(-np.inf)
        ub.append(1.0)
        constraints.append(-row)
        lb.append(-np.inf)
        ub.append(0.0)

    def ranked_above_terms(a: int, b: int) -> tuple[dict[int, float], float]:
        """Return coefficients and constant so coeff·x + constant = 1 iff a ranked above b."""
        if a < b:
            return {pair_index[(a, b)]: 1.0}, 0.0
        return {pair_index[(b, a)]: -1.0}, 1.0

    for s, (loser, winner) in enumerate(unique_wins):
        # Upset if loser ranked above winner: above(loser, winner) - slack <= 0.
        row = np.zeros(cols)
        coeffs, constant = ranked_above_terms(index[loser], index[winner])
        for col, value in coeffs.items():
            row[col] += value
        row[slack_start + s] = -1.0
        constraints.append(row)
        lb.append(-np.inf)
        ub.append(-constant)

    A = np.vstack(constraints)
    result = milp(
        c=c,
        constraints=LinearConstraint(A, lb, ub),
        bounds=Bounds(0, 1),
        integrality=np.ones(cols),
    )
    if not result.success:
        raise RuntimeError(f"FAS MILP failed: {result.message}")
    x = result.x
    order_score = {t: 0 for t in teams}
    for i, j in combinations(range(n), 2):
        if x[pair_index[(i, j)]] >= 0.5:
            order_score[teams[i]] += 1
        else:
            order_score[teams[j]] += 1
    order = ranking_from_scores(order_score, higher_is_better=True)
    upsets = []
    for s, (loser, winner) in enumerate(unique_wins):
        if x[slack_start + s] >= 0.5:
            upsets.append({"loser": loser, "winner": winner})
    return {
        "n_unique_wins": len(unique_wins),
        "min_upsets": int(round(result.fun)),
        "order": order,
        "upsets": upsets,
        "success": True,
    }


def passing_network_metrics(player_match: pd.DataFrame, matches: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    for (match_id, team), group in player_match.groupby(["match_id", "team_name"]):
        attempts = group["totalPass"].fillna(0).to_numpy(dtype=float)
        total = float(attempts.sum())
        if total <= 0:
            continue
        shares = attempts / total
        ordered = np.sort(attempts)
        n = len(ordered)
        gini = float((2.0 * np.sum((np.arange(1, n + 1) * ordered)) / (n * total)) - (n + 1) / n)
        top = group.sort_values("totalPass", ascending=False).iloc[0]
        rows.append(
            {
                "match_id": match_id,
                "team_name": team,
                "passes": total,
                "hhi": float(np.sum(shares**2)),
                "gini": gini,
                "top1_player": top["player_name"],
                "top1_share": float(top["totalPass"] / total),
            }
        )
    team_match = pd.DataFrame(rows)
    season = (
        team_match.groupby("team_name")
        .agg(matches=("match_id", "nunique"), mean_hhi=("hhi", "mean"), mean_gini=("gini", "mean"), mean_top1_share=("top1_share", "mean"), total_passes=("passes", "sum"))
        .reset_index()
    )

    match_rows = []
    for match in matches.itertuples(index=False):
        home = team_match[(team_match.match_id == match.match_id) & (team_match.team_name == match.home_team_short)]
        away = team_match[(team_match.match_id == match.match_id) & (team_match.team_name == match.away_team_short)]
        if home.empty or away.empty:
            continue
        hp = float(home.iloc[0]["passes"])
        ap = float(away.iloc[0]["passes"])
        match_rows.append(
            {
                "match_id": match.match_id,
                "home": match.home_team_short,
                "away": match.away_team_short,
                "home_passes": hp,
                "away_passes": ap,
                "home_pass_share": hp / (hp + ap),
                "home_hhi": float(home.iloc[0]["hhi"]),
                "away_hhi": float(away.iloc[0]["hhi"]),
            }
        )
    return season, pd.DataFrame(match_rows)


def build_league_bundle(games: pd.DataFrame, home_col: str, away_col: str, hs: str, aws: str, allow_draw: bool) -> dict:
    teams = teams_from_games(games, home_col, away_col)
    wins, draws, margins = win_edges(games, home_col, away_col, hs, aws, allow_draw)
    win_graph = adjacency(teams, [(a, b, w) for a, b, w, _ in wins])
    beats_graph = adjacency(teams, [(b, a, w) for a, b, w, _ in wins])
    margin_graph = adjacency(teams, [(away if mh > 0 else home, home if mh > 0 else away, abs(mh)) for home, away, mh in margins if mh != 0])
    scc_t = tarjan_scc(win_graph)
    scc_k = kosaraju_scc(win_graph)
    cycles = directed_triangles(beats_graph)
    return {
        "teams": teams,
        "wins": wins,
        "draws": draws,
        "win_graph": win_graph,
        "beats_graph": beats_graph,
        "margin_graph": margin_graph,
        "scc_tarjan": scc_t,
        "scc_kosaraju": scc_k,
        "condensation": condensation_edges(win_graph, scc_t),
        "cycles": cycles,
        "participation": cycle_participation(teams, cycles),
    }
