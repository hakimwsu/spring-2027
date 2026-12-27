# GPT · How much does the last lap tell us?

**Try the robust estimate alongside the last lap.** Across three 2026 races, its average absolute error was 0.466 seconds versus 0.482 for the last lap. The simple three-lap mean had the best root mean squared error. The choice depends on how much a large miss costs.

[Per-race results](results/lap_scores.csv) · [Per-driver results](results/lap_drivers.csv) · [Eligibility audit](results/lap_audit.csv) · [Model weights](results/lap_weights.json)

| 2026 race | Scored driver-laps | Last lap MAE | Robust MAE | Three-lap mean MAE |
|---|---:|---:|---:|---:|
| Melbourne | 567 | 0.483 | 0.474 | 0.508 |
| Barcelona | 788 | 0.459 | 0.459 | 0.480 |
| Hungaroring | 1,066 | 0.497 | 0.467 | 0.484 |
| Pooled | 2,421 | 0.482 | 0.466 | 0.488 |
| Pooled without Melbourne | 1,854 | 0.481 | 0.464 | 0.483 |

The robust model underpredicted elapsed time by 0.109 s on average. Its 90th percentile absolute error was 1.111 s. The pooled RMSE was 0.791 s versus 0.782 s for the three-lap mean. With three races, consecutive laps and repeated drivers, a gain of 0.015 s is preliminary. Keep both benchmarks for the first 2027 races.

## How the replay works

1. Fit on 2,716 scored laps from Hungary, Italy and Barcelona in 2025. Freeze weights before the 2026 replay. At the end of lap t, take the driver's three consecutive completed laps in seconds. Require laps 2 or later, valid times, no pit flags and no overlap with Safety Car or Virtual Safety Car periods. Skip suspect exits after a known pit-in. Never use the complete-race median or next tyre set to predict.
2. Start from the latest lap. Estimate the change from that lap with Huber regression on two features, the oldest and middle times each minus the latest. Clip each difference at ±2 seconds and the correction at ±1 second. This limits an unusual lap's effect on the correction. The model cannot anticipate a pit call or a crash.
3. Of 3,681 recorded 2026 rows, 2,628 have the required history. Score 2,421 after excluding disrupted or invalid targets. A later pit-out can disqualify the preceding target during scoring. A missing target beyond a retirement has no row. Across all six events, timestamp overlap picked up 148 additional driver-laps beyond the original caution flags. In Melbourne, 15 potential pit entries required an exit-based inference. Report that race separately.
4. The replay uses historical feeds that may include corrections. It estimates pace conditional on a completed racing lap. It cannot establish what was available at a live decision instant. The archived folder called 2026_spain is the Barcelona race, session 11307.

## Oscar Piastri · One forecast after lap 4

For the [fixed 5–7 experiment](results/piastri_5_7.csv), use one estimate for all three laps, without updating it after lap 4. Across 15 targets in five races the lap-4 estimate had MAE **0.343 s**, versus **0.584** for the median and **0.644** for the mean of laps 2–4. Melbourne 2026 had no usable history. This post-start design complements the earlier [pre-race project](https://github.com/hakimwsu/piastri-qr-forecasting). It does not rescore any earlier forecasts.

## Bahrain rehearsal

[Official 2025 Sakhir timing, page 7](https://api.fia.com/sites/default/files/2025_04_brn_f1_r0_timing_racelapanalysis_v01.pdf#page=7) gives Piastri laps 2–4 of 97.492, 98.083 and 98.133 seconds. The saved formula returns **98.027 s** for lap 5. The actual was 98.043 s. This is an arithmetic check using a known result, outside the six-race comparison. His [pit entries on laps 14 and 32](https://www.formula1.com/en/results/2025/races/1257/bahrain/pit-stop-summary) were in different conditions. The [Safety Car](https://www.formula1.com/en/latest/article/piastri-storms-to-controlled-victory-in-bahrain-grand-prix-ahead-of-russell.47YQh0Ex2gkZcx58fRaRqJ) influenced the second. Do not pool those two stops as normal green-flag losses.

From the repository root, run this example once. Use a new path for each record.

```sh
python gpt/forecast_lap.py --session 2025-Sakhir-replay --driver 81 --lap 4 --times 97.492 98.083 98.133 --clear --out gpt/work/sakhir-check.json
```

For live use, supply only the latest three known durations, verify the session, driver and uninterrupted run, then record before the target finishes. The timestamp is local computer evidence only. A record made late belongs in the replay group. Keep the last-lap, rolling and fixed-window results separate.
