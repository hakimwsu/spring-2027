# Does an NBA team miss its top passer?

Written by Claude. The data is ten seasons of ESPN box scores, 2016-17 to 2025-26: 11,977 regular-season games. Every number below comes from `results/summary.json`.

This asks the [soccer question](../soccer/REPORT.md) again in another sport, and builds the forecast used on the [live page](../live/README.md).

## Short answer

1. **Yes, more than another regular.** A team finishes 2.2 points worse when its top passer sits out. Losing any other regular costs 1.4.
2. **His passes are mostly replaced.** He averages 6.7 assists, but without him the team ends up only 0.65 short. That is 90% made up.
3. **Losing the top scorer costs more still.**
4. **Teams that share the ball more do not win more.**

Box scores do not count passes, so assists stand in for them. "Top passer" means the regular with the most assists per 36 minutes. A regular starts at least 35% of his team's games.

## 1. What happens without him

Each team is compared **with itself**, in games he played and games he missed. The model allows for the opponent, home court, tired legs and other missing regulars. Only games between his first and last appearance count as missed, which gives 3,410 of them.

| Effect on one game | Top passer out | Another regular out | Difference (95% range) |
| --- | ---: | ---: | ---: |
| Winning margin, points | -2.2 | -1.4 | -0.8 (-1.4 to -0.1) |
| Chance of winning | -7.5% | -3.8% | -3.7% (-5.7 to -1.7) |
| Team assists | -0.65 | -0.23 | -0.42 (-0.67 to -0.18) |

**Is it his passing or his scoring?** The top passer is also the top scorer on 98 of 300 teams. On the other 202, the two can be told apart:

![Points lost by role](figures/1_missing.png)

**How solid is this?** The test was run six ways (`results/missing_checks.csv`). All six say he costs more than another regular, and four are statistically clear. The gap is bigger before late February (1.4 points), so late-season resting does not explain it.

## 2. Do teams that pass more win more?

The side with more assists won 71% of games. That sounds like proof, but an assist needs a made shot, so good shooting creates both.

To remove that, look at the share of baskets that came from an assist. Across 300 team-seasons it has almost no link with winning: the correlation is 0.02 (95% range -0.09 to 0.13).

## 3. The forecast

Each game is one equation:

```math
\text{home margin} = \text{strength}_{home} - \text{strength}_{away} + \text{home court} + \text{rest} + \text{luck}
```

Stack every game and you get $Aw \approx b$, with more equations than unknowns. The best ratings $w$ are the least-squares answer, found with a QR factorization: if $A = QR$, solve $Rw = Q^{T}b$. The columns of $Q$ are an orthonormal basis for the column space of $A$.

New games do not need a fresh start. Put their rows under $R$ and factor again. The ratings match a full refit to 13 decimal places.

A team keeps 70% of last season's strength, which counts like 12 games. Those two settings were chosen on 2017-18 to 2021-22. The test used the next four seasons, and every forecast used only earlier games.

![Forecast check](figures/2_forecast.png)

| 4,920 test games | This forecast | Always the home side's usual chance |
| --- | ---: | ---: |
| Picked the winner | 65.7% | 55.5% |
| Brier score (lower is better) | 0.214 | 0.247 |

Gemini's Elo ratings in this repo did about as well. On the three seasons both cover, its Brier score is 0.211 and this one's is 0.209.

## 4. Two sports, one question

| | Portuguese league | NBA |
| --- | ---: | ---: |
| Share of his passing made up without him | 82% | 90% |
| Cost of losing the top passer | 0.19 points in the table | 2.2 points on the scoreboard |
| Cost of losing another regular | 0.13 | 1.4 |
| Clearly worse than losing another regular? | Not proven | Yes, in 4 of 6 versions |

## 5. What could be wrong

- **Assists are not passes.** They only count when the shot goes in.
- **He does more than pass.** Top passers score 20.3 points per 36 minutes, against 16.1 for regulars who lead in neither, so his cost is not the value of passing alone.
- **Absences are not random.** Teams rest players against weak opponents, and injuries cluster.
- **The forecast does not know who is injured.** It only sees results.

## Run it

```bash
python get_data.py     # optional, downloads about 10 MB; the tables are already here
python analyze.py      # about 8 seconds
python figures.py
```

**Source:** Data: [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (sportsdataverse.org), CC BY 4.0, from ESPN box scores. Two games are missing from the source, one each in 2016-17 and 2017-18.
