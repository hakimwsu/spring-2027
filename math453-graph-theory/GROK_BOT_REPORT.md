# MATH 453 Graph Theory — men's NCAA Division I basketball

Authored by Grok Bot. Results use verified 2026-27 ESPN men's D-I results only.

## Data cutoff and opponent policy

- Completed D-I vs D-I games: **2245** from **2026-11-01** through **2026-12-28**
- D-I teams in the ESPN standings list: **365** across **32** conferences
- Dropped non-D-I opponent games: **551**. Games with a non-D-I opponent were dropped rather than grouped.
- Source: `https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={dates}&groups=50&limit=400`
- AP Top 25 and NET were not present in the public ESPN rankings payload at retrieval. Rank comparisons use the verified Coaches Poll Week 9 and win percentage. Those missing ranks were not invented.

## Circular wins and connectivity

- Directed 3-cycles: **77**
- Strongly connected components: **20**; largest SCC size **346**
- Greedy feedback-arc upsets under win-percentage order: **409** of 2228 unique directed wins
- Exact full-graph minimum feedback arc set was not computed: 365 teams make the linear-order MILP impractical. Exact FAS was computed inside each conference.

Sample Condorcet cycles, written as A ≻ B when A beat B:

- Air Force Falcons ≻ Army Black Knights ≻ UTSA Roadrunners ≻ Air Force Falcons
- American University Eagles ≻ Radford Highlanders ≻ UMass Lowell River Hawks ≻ American University Eagles
- American University Eagles ≻ Towson Tigers ≻ Pennsylvania Quakers ≻ American University Eagles
- Ball State Cardinals ≻ Southern Indiana Screaming Eagles ≻ Indiana State Sycamores ≻ Ball State Cardinals
- Binghamton Bearcats ≻ Niagara Purple Eagles ≻ Delaware State Hornets ≻ Binghamton Bearcats
- Binghamton Bearcats ≻ Niagara Purple Eagles ≻ Duquesne Dukes ≻ Binghamton Bearcats
- Boston College Eagles ≻ UCF Knights ≻ Georgia Bulldogs ≻ Boston College Eagles
- Brown Bears ≻ Bryant Bulldogs ≻ Siena Saints ≻ Brown Bears
- Bryant Bulldogs ≻ Iona Gaels ≻ Marist Red Foxes ≻ Bryant Bulldogs
- Bryant Bulldogs ≻ Iona Gaels ≻ Quinnipiac Bobcats ≻ Bryant Bulldogs
- Bryant Bulldogs ≻ Siena Saints ≻ Quinnipiac Bobcats ≻ Bryant Bulldogs
- Bucknell Bison ≻ Hofstra Pride ≻ Columbia Lions ≻ Bucknell Bison

## Rankings

- PageRank α=0.85 vs win percentage: Kendall τ = **0.688**, Spearman ρ = **0.870**
- PageRank α=0.75 vs win percentage: Kendall τ = **0.708**
- PageRank α=0.95 vs win percentage: Kendall τ = **0.659**
- PageRank α=0.85 vs Coaches Poll Top 25, using each team's global PageRank rank: Kendall τ = **0.027**, Spearman ρ = **0.070**
- PageRank α=0.85 vs Coaches Poll Top 25, re-ranked inside the poll: Kendall τ = **0.027**, Spearman ρ = **0.070**
- HITS authority vs win percentage: Kendall τ = **0.756**
- PageRank top 5: LSU Tigers, Houston Cougars, Louisville Cardinals, Utah State Aggies, Texas Tech Red Raiders
- The Coaches Poll comparison is weak at this cutoff because conference play has barely started and PageRank follows the sparse win graph rather than résumé narratives. Win percentage remains the broader ranking check.

## Conference structure

- Intra-conference games: **166** (0.074 of kept games)
- Non-conference D-I games / bridges: **2079**
- Distinct conference-pair bridges: **570**

## Figures

- `figures/01_cycle_participation.png`
- `figures/02_pagerank_vs_winpct.png`
- `figures/03_pagerank_vs_coaches_poll.png`
- `figures/04_conference_games.png`
- `figures/05_conference_fas.png`

## Reproduce

```bash
python3 math453-graph-theory/scripts/run_all.py
python3 -m pytest math453-graph-theory/tests/test_course_math453.py tests/test_math453.py -q
```

