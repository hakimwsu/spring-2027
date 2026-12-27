# Tyre degradation, pit windows, and stochastic race strategy

**A multi-race applied statistics study of dry Formula 1 Grands Prix, 2025–2026**

Authored by Grok Bot, 26 December 2026.

This report uses only OpenF1 public API records. No lap time, pit event, or weather observation was invented.

## Abstract

Pit strategy is a sequential decision problem: tyre degradation raises lap time, fuel burn lowers it, and a stop buys a fresh tyre at a circuit-specific time cost. Using ten dry Grands Prix from 2025 and 2026, including Bahrain 2025, this paper estimates compound-specific degradation with driver fixed effects, compares linear, quadratic, and piecewise “tyre cliff” specifications, and evaluates 1-stop versus 2-stop plans with a 2,000-draw Monte Carlo simulator. Team pit-loss distributions, OpenF1 interval gaps, and a 2027 circuit-prior table extend the pre-season analysis.

Across 10,235 clean laps, a pooled linear model with race and driver fixed effects has \(R^2 = 0.975\). Empirical Medium/Hard degradation ranges from 0.012 s/lap at Albert Park 2026 to 0.157 s/lap at Catalunya 2026. Bahrain 2025 is a high-degradation race: mean Medium/Hard slope 0.110 s/lap, and \(P(2\text{-stop faster}) = 0.989\). Dirty air is measurable: laps within 1.0 s of the car ahead are 0.331 s slower after driver, race, compound, tyre-age, and fuel controls. The 2027 season has not started; `scripts/run_race_pipeline.py` and `data/priors/circuit_priors_2027.csv` are ready to grade once 2027 laps publish.

## 1. Problem formulation

Let \(t_{irl}\) be the lap time of driver \(i\) on race \(r\) and lap \(l\). Tyre age \(a_{irl}\) is the number of laps already completed on the current set. The linear working model is

\[
t_{irl}
=
\alpha_i
+
\beta_{c(irl)}
+
\delta_{c(irl)}\, a_{irl}
+
\gamma\, l
+
\varepsilon_{irl},
\]

where \(c(irl)\) is the compound, \(\alpha_i\) is a driver fixed effect, \(\delta_c\) is the linear degradation slope, and \(-\gamma\) is the fuel-burn gain per lap when \(\gamma < 0\).

The quadratic alternative adds a curvature term:

\[
t_{irl}
=
\alpha_i
+
\beta_{c}
+
\delta_{c}\, a_{irl}
+
\theta_{c}\, a_{irl}^{2}
+
\gamma\, l
+
\varepsilon_{irl}.
\]

The piecewise cliff model adds a hinge after a knot \(\tau\):

\[
t_{irl}
=
\alpha_i
+
\beta_{c}
+
\delta_{c}\, a_{irl}
+
\kappa_{c}\,(a_{irl}-\tau)_{+}
+
\gamma\, l
+
\varepsilon_{irl},
\]

with \(\tau\) chosen by AIC on the grid \(\{8,9,\ldots,25\}\). A parallel specification replaces driver effects with team/car effects.

A feasible dry strategy uses at least two compounds and a minimum stint of 8 laps. Predicted race time for pit laps \(p_1,\ldots,p_s\) is the sum of modelled lap times plus \(s\) pit losses.

The Monte Carlo layer draws pit loss from the empirical green-flag sample and draws a Safety Car / VSC window with probability equal to the 2025–2026 dry-race census rate. For each strategy \(S\),

\[
\hat\mu_S = \frac{1}{N}\sum_{n=1}^{N} T_S^{(n)},
\qquad
N = 2000,
\]

and the beat probability is

\[
\hat p(S_2 \prec S_1)
=
\frac{1}{N}\sum_{n=1}^{N} \mathbf{1}\{T_{S_2}^{(n)} < T_{S_1}^{(n)}\}.
\]

## 2. Data and cleaning methodology

Source: OpenF1, `https://api.openf1.org/v1/`. Session keys:

| Slug | Year | Grand Prix | Circuit | `session_key` | Prior class | Clean laps |
| --- | ---: | --- | --- | ---: | --- | ---: |
| `2025_hungary` | 2025 | Hungary | Hungaroring | 9928 | high | 1,289 |
| `2025_spain` | 2025 | Spain | Catalunya | 9971 | high | 997 |
| `2025_italy` | 2025 | Italy | Monza | 9912 | low | 914 |
| `2026_spain` | 2026 | Spain | Catalunya | 11307 | high | 1,004 |
| `2026_hungary` | 2026 | Hungary | Hungaroring | 11342 | high | 1,276 |
| `2026_australia` | 2026 | Australia | Albert Park | 11234 | low | 805 |
| `2025_bahrain` | 2025 | Bahrain | Sakhir | 10014 | high | 972 |
| `2025_japan` | 2025 | Japan | Suzuka | 10006 | medium | 997 |
| `2026_qatar` | 2026 | Qatar | Lusail | 11428 | high | 996 |
| `2026_abudhabi` | 2026 | Abu Dhabi | Yas Marina | 11436 | low | 1,009 |

A race entered the benchmark only if OpenF1 weather recorded zero rainfall samples. Cleaning removes missing times, lap 1, pit-in and pit-out laps, Safety Car / VSC laps, unknown compounds, and laps slower than 107% of the driver’s median remaining lap. OpenF1 2026 messages use both `VIRTUAL SAFETY CAR DEPLOYED` and `VSC DEPLOYED`; both strings are treated as VSC starts.

The 2025–2026 census covers 47 completed, non-cancelled races. After recognising both VSC message styles, 39 of 47 races had a Safety Car or VSC, and 32 of 37 dry races did. Mean SC/VSC duration when deployed was 6.31 laps. Those census rates, not assumed textbook values, drive the simulator.

2025 Spain used Hard for only 6 clean laps, so Hard coefficients were not identified and the strategy search used Soft and Medium. Bahrain 2026 was cancelled on OpenF1 and has no laps. Compounds with fewer than 20 clean laps are excluded from the research models. OpenF1 `intervals` were available for every benchmark race.

Cleaned tables live in `data/benchmark/<slug>/`. The original single-race Hungarian extract remains in `data/` so the first pipeline still runs unchanged.

## 3. Model comparison and diagnostics

Linear driver-fixed-effect diagnostics:

| Race | \(n\) | \(R^2\) | Adj. \(R^2\) | RMSE | AIC | BIC | 5-fold CV RMSE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 Hungary | 1,289 | 0.699 | 0.693 | 0.679 | 2711.9 | 2846.1 | 0.693 |
| 2025 Spain | 991 | 0.779 | 0.774 | 0.649 | 2001.5 | 2114.2 | 0.664 |
| 2025 Italy | 914 | 0.860 | 0.856 | 0.390 | 920.9 | 1041.4 | 0.399 |
| 2026 Spain | 1,004 | 0.851 | 0.847 | 0.685 | 2144.7 | 2282.2 | 0.709 |
| 2026 Hungary | 1,276 | 0.809 | 0.805 | 0.727 | 2863.1 | 3007.3 | 0.743 |
| 2026 Australia | 805 | 0.771 | 0.764 | 0.808 | 1993.0 | 2115.0 | 0.838 |

Piecewise AIC is lowest on five of the original six races. Australia is the exception: quadratic AIC 1972.4 beats piecewise 1973.4.

Out-of-sample validation across all ten benchmark races is in `outputs/research/oos_validation.csv`. Mean errors:

| Model | 5-fold CV RMSE | 5-fold CV MAE | Temporal holdout RMSE | Temporal holdout MAE |
| --- | ---: | ---: | ---: | ---: |
| Linear | 0.634 | 0.442 | 0.775 | 0.561 |
| Quadratic | 0.628 | 0.434 | 0.975 | 0.651 |
| Piecewise | 0.624 | 0.432 | 1.165 | 0.703 |

The temporal holdout trains on the first 70% of race laps and tests on the last 30%. Piecewise wins shuffled cross-validation, but the linear model wins the late-race holdout. Hungary 2026 is the clearest failure: piecewise holdout RMSE is 4.162 s. Model selection for late-race strategy should therefore not rest on AIC alone.

2025 Hungary linear coefficients, Soft as reference:

| Term | Estimate | Std. error | 95% CI | \(p\) |
| --- | ---: | ---: | --- | ---: |
| Medium degradation | 0.0491 s/lap | 0.0035 | (0.0422, 0.0560) | \(<0.001\) |
| Hard degradation | 0.0471 s/lap | 0.0028 | (0.0415, 0.0526) | \(<0.001\) |
| Soft degradation | 0.0357 s/lap | 0.0262 | (-0.0157, 0.0871) | 0.173 |
| Fuel-burn gain | 0.0486 s/lap | 0.0014 | (0.0458, 0.0513) | \(<0.001\) |

2026 Catalunya is the high-degradation extreme: Medium 0.186 s/lap (95% CI 0.167 to 0.204) and Hard 0.128 s/lap (0.118 to 0.138). 2025 Monza is the low-degradation extreme: Medium 0.018 s/lap and Hard 0.014 s/lap.

Residual means are numerically zero. Residual skew is positive on every race, and Jarque-Bera rejects normality. The linear model is useful for strategy ranking, but the tails are heavier than a Gaussian likelihood assumes. Full coefficient tables, team-effect fits, and residual summaries are in `outputs/research/model_diagnostics.json`.

Empirical Medium/Hard degradation ranking:

1. 2026 Spain, 0.157 s/lap
2. 2026 Hungary, 0.067 s/lap
3. 2025 Spain, 0.064 s/lap (Medium only; Hard unidentified)
4. 2025 Hungary, 0.048 s/lap
5. 2025 Italy, 0.016 s/lap
6. 2026 Australia, 0.012 s/lap

The prior high/low labels match the empirical ranking except that 2025 Hungary sits below the six-race median and is classed empirically as lower degradation than Catalunya.

## 4. Optimal pit windows and Monte Carlo results

Green-flag median pit loss ranges from 20.936 s at Hungary 2025 to 26.751 s at Australia 2026. Australia’s in-lap/out-lap losses are noisier because a VSC on laps 12–14 bunched several stops.

Deterministic search and 2,000-draw Monte Carlo results:

| Race | Best 1-stop | Best 2-stop | Mean 2-stop minus 1-stop | \(P(2\text{-stop faster})\) |
| --- | --- | --- | ---: | ---: |
| 2025 Hungary | Hard-Medium, lap 37 | Hard-Medium-Hard, 25/46 | +0.467 s | 0.506 |
| 2025 Spain | Soft-Medium, lap 30 | Soft-Soft-Medium, 21/42 | −7.141 s | 0.930 |
| 2025 Italy | Hard-Medium, lap 26 | Medium-Hard-Medium, 18/34 | +20.753 s | 0.000 |
| 2026 Spain | Medium-Hard, lap 28 | Medium-Hard-Hard, 18/42 | −33.455 s | 1.000 |
| 2026 Hungary | Hard-Medium, lap 28 | Medium-Hard-Medium, 26/44 | −4.922 s | 0.864 |
| 2026 Australia | Hard-Medium, lap 17 | Hard-Medium-Hard, 17/41 | +20.776 s | 0.053 |

Hungary 2025 5th–95th percentile race times are 5787–6242 s for the 1-stop and 5786–6238 s for the 2-stop. The Safety Car probability inflates the mean relative to the green-flag optimum, but it does not break the tie.

Undercut and overcut windows are defined as pitting two laps earlier or later than the modal 1-stop. Beat probabilities against that baseline sit near 0.44–0.51 on most races. With identical cars and no traffic model, a two-lap shift rarely dominates the already optimised window. On 2026 Spain the undercut beats the overcut in 57% of draws.

Figures:

- `figures/07_benchmark_degradation.png`
- `figures/08_model_comparison.png`
- `figures/09_hungary_residuals.png`
- `figures/10_stint_curves.png`
- `figures/11_monte_carlo_strategy.png`
- `figures/12_undercut_overcut.png`

## 5. Team pit-loss, dirty air, and 2027 circuit priors

### Team pit-stop loss

Green-flag stops with empirical loss between 12 s and 32 s were pooled across the ten benchmark races. Twelve teams had usable stops. Median loss ranges from 23.265 s (Aston Martin, 17 stops) to 26.880 s (Cadillac, 10 stops). Mercedes has the tightest IQR among high-volume teams (1.997 s). Alpine has the longest slow-stop tail: p90 minus median = 6.501 s.

Team-specific 2,000-draw comparisons replace the race-median pit loss with draws from one team:

| Race | Race-wide \(P(2\text{-stop faster})\) | Aston Martin | Cadillac |
| --- | ---: | ---: | ---: |
| 2025 Hungary | 0.479 | 0.276 | 0.095 |
| 2026 Spain | 1.000 | 1.000 | 1.000 |
| 2025 Bahrain | 0.987 | 0.898 | 0.834 |

A slower pit crew moves a near-tied Hungary race toward the 1-stop. Catalunya 2026 still prefers the 2-stop for both teams.

### Dirty-air penalty and traffic undercuts

OpenF1 intervals were matched to 9,708 usable clean laps. 23.8% of those laps had a gap under 1.0 s, and 35.6% had a gap under 1.5 s. After race, driver, compound, tyre-age, and lap-number controls:

\[
\hat\delta_{<1.0} = 0.331 \text{ s}, \quad SE = 0.021, \quad p < 0.001
\]

\[
\hat\delta_{<1.5} = 0.242 \text{ s}, \quad SE = 0.019, \quad p < 0.001
\]

Traffic-adjusted undercuts use the median gap to the car ahead around the modal 1-stop. Only Catalunya 2026 clears that median gap on the proxy pace-gain calculation. Full table: `outputs/research/traffic_undercut_windows.csv`.

### 2027 pre-season circuit priors

OpenF1 lists 24 rounds for 2027, from Sakhir on 14 March 2027 (`session_key=92713105`) to Yas Marina on 12 December 2027 (`session_key=92713335`). Each circuit is mapped to a 2025–2026 SC/VSC rate and, where a dry historical race exists, a fitted Medium/Hard degradation prior.

- High archetype examples: Sakhir 0.110 s/lap, Shanghai 0.067, Hungaroring 0.067, Lusail 0.066
- Low archetype examples: Melbourne 0.012, Monza 0.016, Baku 0.004
- Unavailable: Miami (no dry 2025–2026 race), Algarve and Istanbul (no 2025–2026 OpenF1 race)

The full table is `data/priors/circuit_priors_2027.csv`. These are pre-season priors, not 2027 results.

Figures added:

- `figures/13_team_pit_loss.png`
- `figures/14_dirty_air_penalty.png`
- `figures/15_2027_circuit_priors.png`

## 6. Limitations and 2027 season plan

The free-air simulator still ignores dirty air; the interval model estimates the penalty separately. Team pit-loss samples are small for Cadillac and Audi. Soft and Hard identification fails when a compound is barely used. Residual non-normality means percentile intervals are simulation intervals, not Gaussian prediction intervals. The dry-race SC/VSC rate is high once `VSC DEPLOYED` is counted; that rate should be recomputed after the 2027 opener. Negative fitted slopes at Montreal and Las Vegas are reported as estimated, not clipped.

2027 readiness:

```bash
python3 f1-pit-strategy/scripts/run_race_pipeline.py --year 2027 --gp bahrain
python3 f1-pit-strategy/scripts/run_race_pipeline.py --year 2027 --gp hungary
python3 f1-pit-strategy/scripts/run_race_pipeline.py --session-key <openf1_session_key>
```

As of 26 December 2026, OpenF1 lists the 2027 Bahrain race as `session_key=92713105` with no published laps. The script writes `pipeline_status.json` and exits cleanly until timed laps appear. After a 2027 race finishes, the same command fetches laps, stints, and pits, fits the three degradation models, searches pit windows, and writes tables and a figure under `outputs/pipeline/session_<key>/`.

## 7. References

1. OpenF1 public API. https://api.openf1.org/
2. Heilmeier, A., Graf, M., and Lienkamp, M. A race simulation for strategy decisions in circuit motorsports. *IEEE ITSC*, 2018.
3. Sulsters, C. Simulating Formula One race strategies. 2018.
4. statsmodels OLS documentation. https://www.statsmodels.org/
5. Original single-race baseline: `f1-pit-strategy/GROK_BOT_FINDINGS.md`.
