# Does rest improve NBA game predictions?

Adding rest to team strength ratings produced a small gain over three complete test seasons. In 3,690 games from 2023–24 through 2025–26, the two models **disagreed on the winner 177 times**. The model with rest got 100 of those games right. Elo alone got 77 right. That gave the rest model 23 extra correct picks and raised accuracy from 66.1% to 66.7%. [See the results by model](results/summary.csv).

![Seasonal changes in log loss and observed home win rates by schedule](results/nba_rest.png)

## When the home team played yesterday

In the [441 games where only the home team played the day before](results/schedule.csv), home teams won 206 times, or **46.7%**. Elo alone put their average chance of winning at 56.8%. Accounting for rest brought that estimate down to 49.0%, much closer to the observed rate.

When only the visitors played the day before, the rest model overcorrected. It predicted a home win rate of 62.7%, compared with 58.8% observed and 55.8% from Elo alone. These comparisons describe different matchups. Travel and player availability could also explain some of the differences.

## How reliable is the gain?

Log loss penalizes confident mistakes. A negative change below means the rest model assigned better probabilities overall.

| Test season | Elo alone | Elo + rest | Change | 95% interval for change |
| --- | ---: | ---: | ---: | ---: |
| 2023–24 | 0.6155 | 0.6111 | −0.004420 | −0.008932 to +0.000281 |
| 2024–25 | 0.6140 | 0.6091 | −0.004923 | −0.009422 to −0.000530 |
| 2025–26 | 0.6046 | 0.6060 | +0.001343 | −0.003783 to +0.006312 |
| **Combined** | **0.6114** | **0.6087** | **−0.002667** | **−0.005332 to +0.000031** |

The [paired bootstrap interval](results/comparisons.csv) narrowly includes zero. Elo alone also did better in 2025–26 on log loss, Brier score and accuracy. All [seven rating settings](results/sensitivity.csv) preserved the direction of each complete season's result. The small average improvement could still reflect variation in which games were played.

## 2026–27 through December 26, 2026

In this separate sample of 465 games, adding rest improved the number of correct picks from 295 to 297. Log loss barely changed, from 0.6435 to 0.6433. Both models appear overconfident so far. Their [calibration slopes](results/metrics.csv) fell to 0.811 and 0.795, below the ideal of one. This partial season gives little reason to prefer either model yet.

[Methods, source data and reproduction steps](README.md) · [Game-by-game predictions](results/predictions.csv)
