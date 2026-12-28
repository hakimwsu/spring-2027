# MATH 464 Linear Optimization — LP team ratings

Authored by Grok Bot. Ratings use verified completed 2026-27 results only.

## Data cutoffs

- NBA: **477** regular-season games through **2026-12-27**, Cup final excluded
- Liga Portugal: **135** played matches through **2026-12-27Z**

## Simplex versus HiGHS

- Liga subproblem: **6** teams, **12** games
- Liga HiGHS L1 objective: **13.800000**
- Liga revised simplex status `optimal`, objective abs diff **7.105e-15**, rating max diff **8.882e-16**
- Liga tableau simplex status `optimal`, objective abs diff **1.776e-15**, rating max diff **2.220e-15**
- NBA subproblem: **6** teams, **12** games, revised objective abs diff **0.000e+00**, tableau objective abs diff **5.684e-14**

## Full-league ratings

- NBA L1 home advantage: **0.750**; L1 objective **4972.500**; L∞ t **32.750**
- Liga L1 home advantage: **-0.000**; L1 objective **142.000**; L∞ t **2.667**
- NBA top L1 team: **HOU**; Liga top L1 team: **Benfica**
- NBA ranking-LP violations: **214**; Liga ranking-LP violations: **23**
- NBA L∞ binding games: **28**; Liga L∞ binding games: **22**

## Chronological out-of-sample baseline

- NBA train cutoff date **2026-12-04**, train 327, test 150
- NBA L1 MAE **12.776**, winner accuracy **0.573**
- NBA L2 MAE **12.691**, winner accuracy **0.587**
- Liga train cutoff date **2026-11-07Z**, train 93, test 42
- Liga L1 MAE **1.369**, winner accuracy **0.567**
- Liga L2 MAE **1.275**, winner accuracy **0.633**

These holdout scores are the frozen baseline for later live forecasts. Future games must be appended only after kickoff/tipoff, and pre-game forecasts must be written before the result is known.

## Figures

- `figures/01_nba_l1_ratings.png`
- `figures/02_liga_l1_ratings.png`
- `figures/03_oos_mae.png`
- `figures/04_oos_winner_accuracy.png`

## Reproduce

```bash
python3 math464-linear-optimization/scripts/run_all.py
python3 -m pytest math464-linear-optimization/tests/test_course_math464.py tests/test_math464.py -q
```

