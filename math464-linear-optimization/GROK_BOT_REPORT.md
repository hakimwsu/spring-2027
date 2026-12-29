# MATH 464 Linear Optimization — Liga Portugal LP ratings

Authored by Grok Bot. Ratings use verified completed 2026-27 Liga Portugal results only.

## Data cutoff

- Played matches: **138** through **2026-12-28**
- 27 December: Santa Clara 4-0 Estrela, verified by Opta and ESPN
- 28 December ESPN full-time results added after Opta still listed them as fixtures: Marítimo 0-2 Sporting Braga, Gil Vicente 1-1 Arouca, Porto 3-1 Nacional
- 29 December scheduled matches were excluded

## Draws in the ranking LP

Decisive matches use the soft-margin constraint r_winner - r_loser + s >= 1. Draws use |r_home - r_away| <= 0.5 + s. The objective minimizes the sum of win and draw slacks, so a draw pulls the two ratings together instead of inventing a winner.

## Simplex versus HiGHS

- Liga subproblem: **6** teams, **12** games
- HiGHS L1 objective: **13.800000**
- Revised simplex status `optimal`, objective abs diff **7.105e-15**, rating max diff **8.882e-16**
- Tableau simplex status `optimal`, objective abs diff **1.776e-15**, rating max diff **2.220e-15**

## Full-league ratings

- L1 home advantage: **-0.000**; L1 objective **143.000**; L∞ t **2.667**
- Top L1 team: **Benfica**
- Ranking-LP win violations: **55**; draw-band violations: **11**; draws in sample: **33**
- L∞ binding games: **23**

## Chronological out-of-sample baseline

- Train cutoff date **2026-11-08Z**, train 98, test 40
- L1 MAE **1.320**, decisive winner accuracy **0.593**
- L∞ MAE **1.227**, decisive winner accuracy **0.815**
- L2 MAE **1.182**, decisive winner accuracy **0.704**

## Passing context

- Opta player-match passing remains available for **135** matches through 27 December 2026. The three 28 December matches do not yet have Opta passing rows.

These holdout scores are the frozen baseline for later live forecasts. Future matches must be appended only after kickoff, and pre-match forecasts must be written before the result is known.

## Figures

- `figures/01_liga_l1_ratings.png`
- `figures/02_oos_mae.png`
- `figures/03_oos_winner_accuracy.png`

## Reproduce

```bash
python3 math464-linear-optimization/scripts/run_all.py
python3 -m pytest math464-linear-optimization/tests/test_course_math464.py tests/test_math464.py -q
```

