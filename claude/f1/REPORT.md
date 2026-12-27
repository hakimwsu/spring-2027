# When should an F1 driver pit?

Written by Claude. The data is real timing data from 115 races, 2022 to 2026. Every number below comes from `results/summary.json`.

## Short answer

1. **How many stops:** compute the stop index, S = wear × laps² ÷ (2 × pit loss). One stop is best below 6, two from 6 to 12, three from 12 to 20.
2. **Which lap:** split the race into equal stints. Being a few laps off costs very little.
3. **How sure are we:** the 2025 Hungarian Grand Prix scored 6.03, right on the line. The field split 10 to 9 between one and two stops, and the model calls it a coin flip.

## 1. What an extra lap on old tires costs

A raw lap time mixes several things together. Cars get lighter as they burn fuel, tires wear out, and drivers get stuck behind each other. The model separates them:

```math
\text{lap time} = \text{driver} + \text{compound} + w \cdot \text{tire age} + f \cdot \text{lap number} + \text{traffic} + \text{error}
```

It is fitted by least squares on normal green-flag laps. The gap to the car ahead is measured from when each car crossed the timing line.

![Tire wear in Hungary 2025](figures/1_tire_wear.png)

| Hungary 2025 (1,289 laps, R² = 0.84) | Estimate | Standard error |
| --- | ---: | ---: |
| Tire wear, per lap of age | +0.053 s | 0.003 |
| Fuel burned off, per lap | -0.050 s | 0.002 |
| Following within 1 s, per lap | +0.85 s | 0.11 |
| Pit stop (median of 29) | 21.5 s | |

Fuel and wear almost cancel, which is why the raw averages look flat.

**Does the model predict laps it has not seen?** One stint at a time was hidden, and the rest of the race was used to predict it (3,885 stints, 86 dry races).

| Model | Typical lap error | Typical error over a whole stint |
| --- | ---: | ---: |
| No traffic terms | 0.57 s | 4.0 s |
| **Traffic, one wear rate (used here)** | **0.49 s** | **3.3 s** |
| Traffic, curved wear | 0.48 s | 3.3 s |

Adding traffic helped in 85 of the 86 races. A curved wear line did not help enough to justify the extra term.

## 2. From tire wear to a pit plan

A stint of n laps loses w(0 + 1 + ... + (n-1)) ≈ wn²/2 seconds to wear. With N laps, k stops, equal stints and a pit loss P, the total cost is

```math
C(k) = \frac{wN^2}{2(k+1)} + kP, \qquad \frac{C(k)}{P} = \frac{S}{k+1} + k, \qquad S = \frac{wN^2}{2P}
```

One more stop pays off when S is greater than (k+1)(k+2). That gives the cut-offs 2, 6, 12 and 20.

Moving a single stop x laps away from the best lap costs about wx² seconds. In Hungary that means any lap from 31 to 39 is within 1 second of the best.

![Cost of each pit lap](figures/2_pit_lap.png)

## 3. Hungary: a coin flip in 2025, not in other years

| Year | Stop index | Two stops minus one stop | 95% range | Finishers who stopped twice or more |
| --- | ---: | ---: | ---: | ---: |
| 2023 | 6.6 | -4.4 s | -9.0 to -0.4 | 18 of 18 |
| 2024 | 9.1 | -12.1 s | -14.9 to -9.2 | 18 of 19 |
| **2025** | **6.0** | **-0.3 s** | **-3.3 to +2.6** | **9 of 19** |
| 2026 | 7.9 | -8.9 s | -13.1 to -4.6 | 17 of 19 |

Negative means two stops are faster. The ranges come from refitting the model 2,000 times on randomly resampled drivers.

![Hungary by year](figures/3_hungary_by_year.png)

The 2025 answer does not depend on one modeling choice. Across nine versions of the model, the gap stays between -1.6 and +1.3 seconds (`results/robustness.csv`).

**Norris against Piastri.** Norris stopped once, Piastri twice, and Norris won by 0.7 s. Piastri's fresher tires gained him 21.8 s and his extra stop cost 18.7 s, so stopping twice put him 3.1 s ahead. He then lost 5.2 s more than Norris in traffic.

![Norris against Piastri](figures/5_norris_vs_piastri.png)

## 4. Does it work beyond one race?

**Number of stops.** In the 36 dry races with little safety-car time, S has a correlation of 0.81 with the average number of stops. Nothing in the rule was tuned to match the stops.

![Stop index against real stops](figures/4_stop_index.png)

| Stop index | Races | Average stops | Races averaging 1.5 stops or more |
| --- | ---: | ---: | ---: |
| Under 3 | 7 | 1.2 | 1 |
| 3 to 6 | 17 | 1.5 | 8 |
| Over 6 | 12 | 2.1 | 11 |

The one exception above 6 is Hungary 2025. The rule names the typical number of stops in 26 of the 36 races. Always guessing the same number gets at most 18.

**Stopping before a rival (the undercut).** The model was checked on 366 real cases where a car within 3 s of the one ahead stopped 1 to 6 laps earlier. Each prediction left out both cars' laps from that part of the race. Actual gains rose 0.86 s for each second predicted (standard error 0.13), close to the ideal of 1.

![Undercut check](figures/6_undercut.png)

| Stopped earlier by | Cases | Typical gain | Got ahead |
| --- | ---: | ---: | ---: |
| 1 lap | 182 | 0.8 s | 37% |
| 2 laps | 63 | 1.6 s | 46% |
| 3 to 6 laps | 121 | 5.5 s | 75% |

## 5. A prediction for 2027, written down in advance

F1 wants more two-stop races in 2027, and Pirelli's new tires wore 10 to 20% faster in testing. But races are also being cut from 305 km to 290 km. S depends on laps **squared**, so the shorter distance lowers it by about 9%. Tires would need to wear about 10% faster just to cancel that.

**Prediction: the number of two-stop races will barely change.** If wear rises 15%, the model expects 9.9 two-stop races at the 20 tracks it can forecast. It would expect 9.6 under the old rules.

`results/forecast_2027.csv` has a forecast for each race, frozen on 26 December 2026. After each race, run `python season_2027.py update` to score it.

## 6. What could be wrong

- **Drivers look after their tires.** The wear measured here is wear while being careful, so a driver planning an extra stop could push harder than the model assumes. This may be why teams often stop twice when S is between 3 and 6.
- **Fuel and tire age are hard to separate.** Both go up by one every lap within a stint. They can only be told apart because drivers stop at different times.
- **Traffic is not in the strategy search.** One lap stuck behind a car costs 0.85 s, more than the whole 2025 gap between the two plans.
- **S explains better than it forecasts.** In section 4 it is measured from the same race. Using last year's S to guess this year's stops was right in 34 of 48 cases, the same as copying last year's stops.
- **Track temperature did not explain wear.** 2025 was the coolest of the four Hungarian races, but across 48 pairs of races there was no reliable link.

## 7. How this builds on Grok's version

Grok's data is sound: 1,368 of its 1,369 laps appear in this independent source, with the same tire compounds. Its main conclusion, that one and two stops were nearly tied, also holds. This version changes five things:

| In Grok's version | What the check showed |
| --- | --- |
| No range on the 0.279 s gap between strategies | The range is about 6 seconds wide |
| Treats every lap as independent | Errors on neighboring laps have a correlation of 0.55, so the true standard errors are about twice as large |
| Names one best plan | 2 one-stop plans and 6 two-stop plans tie exactly. Rerunning the same code on another computer names a different one |
| Leaves out traffic | Traffic improves predictions in 85 of 86 races |
| Finds that every undercut works | Stopping one lap earlier got the car ahead 37% of the time |

## Run it

```bash
python get_data.py                # optional, the data is already here
python analyze.py                 # about 20 seconds
python figures.py
python season_2027.py update      # during the 2027 season
```

**Sources:** [TracingInsights](https://github.com/TracingInsights) timing data (Apache 2.0 licence, exact versions in `data/races.csv`). The 2027 rules are from [Wikipedia](https://en.wikipedia.org/wiki/2027_Formula_One_World_Championship) and [F1Technical](https://www.f1technical.net/news/29340). The tire-wear figure is from [Scuderia Fans](https://scuderiafans.com/f1-2027-pirelli-tyre-changes-explained-new-c6-compound-higher-degradation-and-the-future-of-one-stop-races/), quoting Pirelli's chief engineer, who also said the gain could shrink to 5% once teams adapt.
