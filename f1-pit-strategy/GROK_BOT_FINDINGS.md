# F1 pit-strategy findings

Authored by Grok Bot. These results come from the scripts in `f1-pit-strategy/scripts/` and the OpenF1 extract described in `data/SOURCE.md`.

## Race

- Race: 2025 Hungarian Grand Prix, Hungaroring
- Distance: 70 laps
- Conditions: dry (0 rainfall samples); air 21.6–22.5 °C; track 30.6–36.5 °C
- Safety Car / VSC: none
- Observed strategies: 11 one-stops, 9 two-stops
- Winner: Lando Norris, 1-stop Medium-Hard, 5721.231 s

## Cleaning

Raw laps: 1,369. Model sample: 1,289.

Removed:

- 1 lap with missing time
- 20 opening laps
- 29 pit-in laps
- 29 pit-out laps
- 0 Safety Car / VSC laps
- 50 laps slower than 107% of the driver's median remaining lap

Clean-lap compound counts: Hard 724, Medium 522, Soft 43.

## Lap-time model

OLS with driver fixed effects, Soft as the reference compound:

```
lap_time = alpha_driver
         + beta_M * Medium + beta_H * Hard
         + delta_S * age * Soft
         + delta_M * age * Medium
         + delta_H * age * Hard
         + gamma * lap_number
         + error
```

Tyre age is laps already completed on the current set. Fuel-burn gain per lap is `-gamma`.

Fitted coefficients (n = 1,289, R² = 0.699, adjusted R² = 0.693):

| Term | Estimate | Std. error | p-value |
| --- | ---: | ---: | ---: |
| Field-average intercept | 83.403 s | — | — |
| Medium vs Soft | -0.039 s | 0.218 | 0.859 |
| Hard vs Soft | -0.152 s | 0.222 | 0.494 |
| Soft degradation | 0.0357 s/lap | 0.0262 | 0.173 |
| Medium degradation | 0.0491 s/lap | 0.0035 | < 0.001 |
| Hard degradation | 0.0471 s/lap | 0.0028 | < 0.001 |
| Lap-number coefficient | -0.0486 s/lap | 0.0014 | < 0.001 |
| Fuel-burn gain | 0.0486 s/lap | 0.0014 | < 0.001 |

Medium and Hard degradation and the fuel effect are precisely estimated. Soft coefficients are not, because only 43 clean Soft laps were available. Compound offsets versus Soft are also imprecise.

Full regression output: `outputs/lap_model_summary.txt`.

## Pit-lane time loss

For each of the 29 stops, empirical loss was

```
(in-lap time + out-lap time) - 2 * driver median clean lap
```

- Median empirical pit loss: **20.936 s**
- Mean empirical pit loss: 21.848 s
- Median pit-lane duration from OpenF1: 21.500 s

The strategy search uses the median empirical loss of 20.936 s.

## Optimal pit windows

Primary search uses Medium and Hard only, with a minimum stint of 8 laps and the dry-race rule that two different compounds must be used.

**Best 1-stop:** Hard-Medium, pit on lap 37 (stints 37-33), predicted time 5788.848 s.  
The reverse Medium-Hard with a lap-33 stop has the same predicted time.

**1-stop window within 1.0 s of the optimum:** pit laps 29 through 41.

**Best 2-stop:** Hard-Medium-Hard, pits on laps 25 and 46 (stints 25-21-24), predicted time 5788.569 s.

The 2-stop is faster by **0.279 s** on this field-average model. That gap is smaller than a typical lap-time residual, so the two strategies are effectively tied. That matches the observed split: the winner one-stopped, while several podium cars two-stopped.

If Soft is allowed back into the search, the model prefers long Soft stints because Soft degradation is weakly identified. Those Soft-inclusive optima are stored in `outputs/strategy_*_including_soft.csv` and are not the primary recommendation.

## Undercut window

The undercut calculation compares two cars that both eventually stop. Pit loss therefore cancels, and the reported swing is the pace gain from fresh tyres during the response laps.

For Medium-to-Hard, a 1-lap undercut has a positive pace swing from the first searchable pit lap (lap 8) onward. The largest 1-lap Medium-to-Hard swing is 2.962 s if the attacker pits on lap 58 and the rival responds one lap later.

This is a pace undercut, not a track-position model. Traffic, dirty air, and the actual gap to the car ahead are not included.

## Figures

- `figures/01_clean_lap_times.png`
- `figures/02_tyre_degradation.png`
- `figures/03_pit_window_1stop.png`
- `figures/04_pit_window_2stop.png`
- `figures/05_undercut_window.png`
- `figures/06_observed_stop_counts.png`

## Next steps

1. Add a track-position / traffic term so the undercut is evaluated against the actual gap, not only free-air pace.
2. Fit a separate Soft model on a race with more Soft laps, or pool several dry 2025 races.
3. Replace the linear tyre-age term with a piecewise or quadratic degradation curve.
4. Re-estimate pit loss by team, because crew and pit-lane geometry vary.
5. Compare the predicted 0.279 s strategy gap with the observed Norris vs Piastri finish (0.698 s) after accounting for driver pace offsets.
