# MATH 448 Numerical Analysis — NBA score progression

Authored by Grok Bot. Every score and timestamp comes from the committed play-by-play snapshots.

## Data provenance

- NBA completed-game cutoff: **2026-12-27**
- Regular-season games used for season context: **477** (Cup final excluded from season counts)
- Play-by-play games: **8** ESPN summary snapshots
- Source file: `data/nba_2026_27/SOURCE.json` and `math448-numerical-analysis/data/pbp/`
- Live endpoints: SportsDataverse ESPN team boxes and `site.api.espn.com` NBA summaries
- Gemini branch `origin/gemini/nba-analysis` was read only; its 465-game 26 December 2026 snapshot is a verified subset of the 477 regular-season games through 27 December 2026

## Score differential

The home-margin process is \(d(t)=S_{\mathrm{home}}(t)-S_{\mathrm{away}}(t)\). Play-by-play scores are treated as a right-continuous step function.

## Interpolation findings

| Game | Nodes | Linear held-out RMSE | Natural spline held-out RMSE | Not-a-knot held-out RMSE | Equispaced Lagrange max | Chebyshev Lagrange max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 401909088 BOS@DET | 89 | 1.877 | 2.491 | 2.488 | 177.713 | 6.361 |
| 401909312 HOU@DEN | 109 | 1.812 | 2.974 | 2.972 | 101.177 | 6.621 |
| 401909456 SA@BOS | 69 | 2.409 | 3.195 | 3.195 | 33.516 | 7.416 |
| 401909959 NO@GS | 96 | 1.651 | 2.204 | 2.195 | 33.403 | 4.552 |
| 401910024 POR@NY | 73 | 2.322 | 2.710 | 2.692 | 131.680 | 6.340 |
| 401910194 MEM@LAC | 98 | 1.817 | 2.274 | 2.298 | 132.142 | 6.068 |
| 401910204 MIN@GS | 86 | 1.777 | 3.010 | 3.008 | 63.444 | 6.775 |
| 401937111 CLE@MIA | 94 | 2.033 | 2.492 | 2.500 | 231.619 | 6.456 |

## Runge phenomenon

On f(x)=1/(1+25x^2) with degree 16, equispaced Lagrange max error is **14.3631**, Chebyshev Lagrange max error is **0.0326**, and the natural spline max error is **0.0037**.

## Quadrature findings

| Game | Exact ∫d dt (point-seconds) | Positive lead area | Negative lead area | RMS margin | Romberg abs err |
| --- | ---: | ---: | ---: | ---: | ---: |
| 401909088 BOS@DET | -10623.7 | 3936.4 | -14560.1 | 8.514 | 276.3489 |
| 401909312 HOU@DEN | 1114.6 | 3453.4 | -2338.8 | 2.680 | 188.1072 |
| 401909456 SA@BOS | 22696.5 | 23591.5 | -895.0 | 9.351 | 10.5475 |
| 401909959 NO@GS | 82536.7 | 82549.7 | -13.0 | 32.383 | 62.9062 |
| 401910024 POR@NY | 34873.0 | 34879.4 | -6.4 | 13.197 | 215.6081 |
| 401910194 MEM@LAC | -49756.1 | 52.0 | -49808.1 | 18.390 | 25.6414 |
| 401910204 MIN@GS | 16301.3 | 17854.1 | -1552.8 | 9.057 | 176.2299 |
| 401937111 CLE@MIA | 80354.7 | 80354.7 | 0.0 | 30.577 | 42.1116 |

On the smooth check integrand sin(pi*t/T), mean trapezoid order is **2.000** and mean Simpson order is **4.002**, matching the expected O(h^2) and O(h^4) rates. Step-function quadrature converges more slowly because d(t) is discontinuous at scoring events.

## Figures

- `figures/01_score_margin_interpolation.png`
- `figures/02_runge_vs_chebyshev.png`
- `figures/03_dominance_integrals.png`
- `figures/04_quadrature_convergence.png`
- `figures/05_heldout_interpolation_rmse.png`

## Reproduce

```bash
python3 math448-numerical-analysis/scripts/run_all.py
python3 -m pytest math448-numerical-analysis/tests/test_course_math448.py tests/test_math448.py -q
```

