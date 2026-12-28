# STAT 530: why F1 tires look like they never wear out

Plot lap time against tire age for the 2025 Hungarian Grand Prix and the line is flat. It looks as if old tires cost nothing. They cost a lot, and regression shows where the cost is hiding.

## What came out

1. **On its own, tire age has a slope of -0.001 seconds per lap. With fuel in the model it is +0.053.** That is 23 seconds over a 30-lap stint.
2. **The usual standard error is too small.** One slow lap tends to follow another, so the honest one is 1.7 times larger.
3. **Traffic matters a great deal:** F = 220 for its five terms.
4. **The same tools forecast 2027:** a logistic regression gives Bahrain an 83% chance of being a two-stop race.

## 1. A variable left out

![Wear by model](figures/1_wear_by_model.png)

Cars burn fuel and get lighter, which makes them about 0.050 seconds faster every lap. Tires get older at the same time and make them slower. Leave fuel out and the two effects cancel.

The size of the mistake is exact. If z is left out, the slope on x becomes

```math
b_{\text{short}} = b_x + b_z\,\delta
```

where δ is the slope from regressing z on x and the other variables. Here δ is 0.898, so 0.053 + (-0.050)(0.898) = **0.008**, which is the third dot in the chart.

## 2. Telling fuel and tires apart

Inside one stint, tire age and lap number both go up by 1 every lap. With a separate intercept for each driver, one stint alone would make them **perfectly collinear**, and no method could split them. Pit stops save the day, because they reset tire age but not lap number.

| | Estimate | R² on the other variables | VIF |
| --- | ---: | ---: | ---: |
| Tire age | +0.053 | 0.42 | 1.7 |
| Lap number (fuel) | -0.050 | 0.54 | 2.2 |

A VIF of 1.7 means the variance is 1.7 times what it would be with no overlap. Common rules of thumb worry at 5 or 10, so this is fine.

## 3. Checking the assumptions

![Errors on neighbouring laps](figures/2_errors.png)

Least squares assumes independent errors. These have a correlation of **0.52** from one lap to the next.

| Standard error of tire wear | |
| --- | ---: |
| Usual formula | 0.0018 |
| Allowing one driver's laps to be related | **0.0031** |

The estimate itself is still fair. Only the certainty was wrong.

**Unequal spread:** some drivers are steadier than others, with error SDs from 0.29 to 0.64 seconds. **Weighted least squares** gives each driver a weight of 1 over his variance. The answer barely moves, from 0.053 to 0.052.

**A curved wear line** was tested on 3,885 hidden stints in 86 races. It cut the typical lap error only from 0.487 to 0.484 seconds, so the straight line stays.

## 4. Logistic regression

A race is either mostly two-stop or not, so a straight line does not fit. Logistic regression models the log-odds:

```math
\log\frac{p}{1-p} = -1.45 + 0.357\,S
```

S is the [stop index](../../f1/REPORT.md) from earlier races at the same track. Each extra point multiplies the odds of two stops by e^0.357 = 1.43.

![Logistic regression](figures/3_logistic.png)

## Practice

**1.** Tire wear is 0.0531 seconds per lap with an honest standard error of 0.0031. Give a 95% range. Then find the total time lost over a 30-lap stint, if the first lap is on new tires.

<details>
<summary>Answer</summary>

- Range: 0.0531 ± 1.96 · 0.0031 = **0.047 to 0.059**
- The ages are 0, 1, ..., 29, which add to 435. So 435 · 0.0531 = **23.1 seconds**.

</details>

**2.** Leave fuel out of the model. Fuel's coefficient is -0.0503, and regressing lap number on the other variables gives a slope of 0.898 on tire age. What does the wear estimate become?

<details>
<summary>Answer</summary>

0.0531 + (-0.0503)(0.898) = **0.0079**. Six sevenths of the wear disappears.

</details>

**3.** Regressing tire age on all the other variables gives R² = 0.418. Find the VIF. By what factor is the standard error larger than it would be without overlap?

<details>
<summary>Answer</summary>

VIF = 1/(1 - 0.418) = **1.72**. The standard error grows by its square root, **1.31**.

If R² were 1, the VIF would be infinite. That is what would happen with one stint per driver.

</details>

**4.** The model has 1,289 laps and 29 coefficients, and SSE = 317.65. Without its five traffic terms, SSE = 594.46. Test whether traffic belongs in the model.

<details>
<summary>Answer</summary>

F = [(594.46 - 317.65)/5] / [317.65/(1289 - 29)] = 55.36/0.2521 = **219.6** on 5 and 1,260 degrees of freedom.

The 5% cut-off is 2.22, so traffic clearly belongs. Neighbouring laps are related, so the real evidence is weaker than this F suggests, but not by enough to change the answer.

</details>

**5.** Bahrain's stop index for 2027 is 8.58. Use the logistic model to find the chance of a two-stop race, and the odds. Where does the chance pass 50%?

<details>
<summary>Answer</summary>

- Log-odds: -1.454 + 0.357 · 8.58 = 1.61
- Chance: 1/(1 + e^(-1.61)) = **0.83**, which is odds of 5 to 1
- The chance is 50% when the log-odds are 0: S = 1.454/0.357 = **4.1**

</details>

## This season, updated after every race

<!-- daily: rewritten by live/update.py -->
The 2027 season opens in Bahrain on March 14. After each race this part will show the measured wear and how the logistic forecast did.
<!-- end daily -->

## Run it

```bash
python project.py      # about 10 seconds, from the data in claude/f1
```

The lap model uses 1,289 normal laps by 20 drivers. The full analysis, with strategy and all 115 races, is in the [F1 report](../../f1/REPORT.md).

**Source:** Timing data from [TracingInsights](https://github.com/TracingInsights) (Apache 2.0). Written by Claude.
