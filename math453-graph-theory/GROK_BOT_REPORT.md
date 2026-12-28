# MATH 453 Graph Theory — circular wins and rankings

Authored by Grok Bot. Results use verified 2026-27 match snapshots only.

## Data cutoffs

- NBA regular season: **477** games through **2026-12-27**, Cup final excluded
- Liga Portugal: **135** played matches through **2026-12-27Z**, including Santa Clara 4-0 Estrela on 27 December 2026
- Matches still in progress on 28 December 2026 were excluded

## Circular wins

- NBA directed 3-cycles: **515**. Largest SCC size: **30** of 30 teams. SCC count: **1**.
- Liga Portugal directed 3-cycles: **29**. Largest SCC size: **16** of 18 teams. SCC count: **3**.
- NBA minimum unweighted feedback-arc upsets: **103** of 367 unique directed wins.
- Liga Portugal minimum unweighted feedback-arc upsets: **11** of 103 unique directed wins.

Sample NBA Condorcet cycles, written as A ≻ B when A beat B:

- ATL ≻ BKN ≻ CHA ≻ ATL
- ATL ≻ BKN ≻ CHI ≻ ATL
- ATL ≻ BKN ≻ IND ≻ ATL
- ATL ≻ BKN ≻ NO ≻ ATL
- ATL ≻ BKN ≻ OKC ≻ ATL
- ATL ≻ BOS ≻ CHA ≻ ATL
- ATL ≻ BOS ≻ CHI ≻ ATL
- ATL ≻ DEN ≻ BOS ≻ ATL
- ATL ≻ DET ≻ BOS ≻ ATL
- ATL ≻ BOS ≻ MIA ≻ ATL
- ATL ≻ ORL ≻ BOS ≻ ATL
- ATL ≻ DET ≻ CHA ≻ ATL

Sample Liga Portugal Condorcet cycles:

- Académico de Viseu ≻ Gil Vicente ≻ Alverca ≻ Académico de Viseu
- Académico de Viseu ≻ Sporting CP ≻ Alverca ≻ Académico de Viseu
- Académico de Viseu ≻ Vitória Guimarães ≻ Alverca ≻ Académico de Viseu
- Académico de Viseu ≻ Estoril ≻ Santa Clara ≻ Académico de Viseu
- Académico de Viseu ≻ Estrela ≻ Nacional ≻ Académico de Viseu
- Académico de Viseu ≻ Estrela ≻ Sporting Braga ≻ Académico de Viseu
- Académico de Viseu ≻ Gil Vicente ≻ Santa Clara ≻ Académico de Viseu
- Académico de Viseu ≻ Gil Vicente ≻ Sporting Braga ≻ Académico de Viseu
- Académico de Viseu ≻ Rio Ave ≻ Nacional ≻ Académico de Viseu
- Académico de Viseu ≻ Sporting CP ≻ Nacional ≻ Académico de Viseu
- Académico de Viseu ≻ Vitória Guimarães ≻ Nacional ≻ Académico de Viseu
- Académico de Viseu ≻ Sporting CP ≻ Sporting Braga ≻ Académico de Viseu

## Rankings versus official tables

- NBA PageRank α=0.85: Kendall τ = 0.770, Spearman ρ = 0.907
- NBA PageRank α=0.75: Kendall τ = 0.770, Spearman ρ = 0.907
- NBA PageRank α=0.95: Kendall τ = 0.752, Spearman ρ = 0.893
- NBA Markov stationary: Kendall τ = 0.770, Spearman ρ = 0.907
- NBA HITS authority: Kendall τ = 0.867, Spearman ρ = 0.966
- Liga PageRank α=0.85: Kendall τ = 0.752, Spearman ρ = 0.899
- Liga Markov stationary: Kendall τ = 0.752, Spearman ρ = 0.899
- Liga HITS authority: Kendall τ = 0.922, Spearman ρ = 0.981

## Passing network

- Team-season mean HHI range: **0.091** to **0.107**
- Santa Clara vs Estrela Opta passes remain **384 vs 340** in the snapshot used for match-level pass share.

## Figures

- `figures/01_nba_cycle_participation.png`
- `figures/02_liga_cycle_participation.png`
- `figures/03_nba_pagerank_vs_standings.png`
- `figures/04_liga_pagerank_vs_standings.png`
- `figures/05_liga_passing_concentration.png`

## Reproduce

```bash
python3 math453-graph-theory/scripts/run_all.py
python3 -m pytest math453-graph-theory/tests/test_course_math453.py tests/test_math453.py -q
```

