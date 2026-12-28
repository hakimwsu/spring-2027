# How much do the top passers contribute to their team?

Written by Claude. The data is every pass in ten seasons of the Portuguese top league, 2016-17 to 2025-26: 3,059 matches and 2.45 million passes. Every number below comes from `results/summary.json` or `results/forecast.json`.

## Short answer

1. **They carry the ball volume, not the danger.** A club's busiest passer makes 14% of its passes while he is on the pitch, against 9% for an equal share. He creates only about an equal share of the danger.
2. **Most of his passes are replaced.** When he does not start, teammates make up 82% of them.
3. **Losing him costs points, but not clearly more than losing any other regular.** The cost is 0.19 points a match against 0.13.
4. **Passing more is a sign of a good team, not a way to win a given match.**
5. **Goals and chances can forecast a match almost as well as the bookmakers.** Those forecasts are saved on the [live page](../live/README.md) before each kickoff.

"Busiest passer" means the outfield player with the most passes per 90 minutes among those who started at least 12 matches.

## 1. Volume is not danger

To value a pass, the pitch is cut into 192 squares. Each square gets a threat value x, the chance that a team with the ball there goes on to score. From a square, a team either shoots or passes to another square, so the values solve a set of linear equations (a Markov chain):

```math
x = s \circ g + T x \quad\Longrightarrow\quad (I - T)\,x = s \circ g
```

Here s is the chance of shooting, g the chance of scoring from that shot, and T the chance of completing a pass to each other square. A pass is worth the threat where it ends minus the threat where it began. The grid was built on seasons before 2025-26, so it scores that season without having seen it.

This measure tracks real results. Clubs' average threat has a correlation of 0.84 with the goals they score.

![Volume and danger](figures/1_volume_and_danger.png)

| Average of 18 clubs, 2025-26 | Share of passes | Share of danger | Share of passes that lead to a shot |
| --- | ---: | ---: | ---: |
| Busiest passer | 14.6% | 9.2% | 4.2% |
| Most dangerous passer | 8.5% | 22.3% | 15.7% |
| Equal share for 11 players | 9.1% | 9.1% | 9.1% |

The busiest passer was a defender at 14 of the 18 clubs. The same player led both lists at none of them, and at only 10 of 180 over ten seasons.

## 2. What happens without him

Comparing clubs cannot answer this, because good clubs have good players everywhere. So each club is compared **with itself**, in matches its busiest passer started and matches he missed. The model allows for the opponent, the venue and other missing regulars. Only matches between his first and last start of the season count as missed.

He missed 1,177 matches across 180 club-seasons.

![Without him](figures/2_without_him.png)

| Effect on one match | Busiest passer missing | Any other regular missing | Difference (95% range) |
| --- | ---: | ---: | ---: |
| Team passes | -9.3 | +2.6 | -11.9 (-17.1 to -6.7) |
| Points | -0.19 | -0.13 | -0.07 (-0.14 to +0.01) |

He makes 52.8 passes in a normal start, and the team ends up only 9.3 short.

**Is the gap in points real?** The "busiest passer" label was given to a random regular at every club, 2,000 times. A gap this large turned up in 12% of those shuffles, so luck is a fair explanation. All six versions of the test put the cost slightly higher for him, but only one is statistically clear (`results/absence_checks.csv`). He may matter a little more than the average regular. This data cannot prove it. Losing the most dangerous passer shows no clear extra cost either.

## 3. Does passing more win matches?

![Passing and winning](figures/3_passing_and_winning.png)

Both charts are true, and they point in opposite directions:

- **Between clubs:** a club with 1 point more of the passes over a season has a goal difference 0.11 better per match. The correlation with points is 0.82.
- **Within one club:** in a match where it has 1 point more of the passes than normal, its goal difference is 0.06 **worse**.

This is Simpson's paradox. The likely reason is the score itself, because teams that lead stop needing the ball. Each goal of a half-time lead lowers a team's second-half pass share by 3.5 points.

To get around that, look at the order of events. If passing caused goals, a bigger share of first-half passes should lead to a better second half. It does not. In the 1,256 matches level at half-time, the effect is 0.001 goals per point of share (95% range -0.008 to +0.010).

## 4. Does it hold in a season not used here?

Yes, so far. The 134 matches of 2026-27 played by 22 December 2026 were kept out of everything above. The [live page](../live/README.md) keeps these numbers up to date.

| | Ten seasons | 2026-27 so far |
| --- | ---: | ---: |
| Between clubs, goals per point of share | +0.11 | +0.12 |
| Within a club, goals per point of share | -0.06 | -0.06 |
| Effect of a one-goal lead on later pass share | -3.5 points | -2.8 points |
| Busiest passer's share of passes | 14% | 15% |
| Same player busiest and most dangerous | 10 of 180 clubs | 1 of 18 clubs |

## 5. Forecasting the next match

Every club gets an attack rating a and a defence rating d. Together they set how many goals each side should score, and the real number is a Poisson count around that. For the home side:

```math
\text{goals} \sim \text{Poisson}(\lambda), \quad \log \lambda = a_{home} - d_{away} + u + h
```

Here u is the usual level of scoring and h is the home edge. The visitors get the same formula without h. This is a **Poisson regression**. Because of the logarithm, no formula gives the ratings directly, so they are found with **Newton's method**. Each step solves one linear system $Hd = g$, where $g$ is the slope of the log-likelihood and $H$ is minus its second derivatives. A full season has 612 equations and 38 unknowns, and it takes 5 steps.

- The ratings learn half from goals and half from the value of the chances, which did better than either alone.
- A club starts a season where it ended the last one. A promoted club starts at the average of the clubs that went down.
- The settings were chosen on 2017-18 to 2020-21. The test used the next five seasons, and every forecast used only earlier matches.

![Forecast against bookmakers](figures/4_forecast.png)

| 1,529 test matches | Forecast | Bookmakers | Usual shares |
| --- | ---: | ---: | ---: |
| Picked the result | 56.1% | 57.3% | 43.3% |
| Brier score (lower is better) | 0.544 | 0.537 | 0.650 |

"Usual shares" means giving every match the league's normal split of home wins, draws and away wins.

**The bookmakers are still better.** The gap of 0.007 is small but real (95% range 0.004 to 0.011). They know about injuries and line-ups, and this model does not.

**It is too careful with big favorites.** It gave 275 favorites more than a 70% chance, and 78% on average. They won 87% of the time.

**It never picks a draw.** One match in four ends level, but a draw was never the single most likely result. That is a big part of why even the bookmakers get only 57% right.

## 6. What could be wrong

- **Absences are not random.** Coaches rest players in easier matches, and injuries cluster. Allowing for the opponent and other missing regulars helps but does not remove this.
- **Replacing passes is partly built in.** Another player takes his position and its passes. That is the point: the volume belongs to the role more than the person.
- **Threat only counts passes.** Dribbles, runs and defending are not included, so this is not a measure of overall value.
- **Goals are rare.** Ten seasons still leave a wide range on the points gap.
- **The forecast test has one small leak.** The value of a chance comes from a table built on 2016-17 to 2024-25, which includes four of the five test seasons. Only 2025-26 is free of it, and it scored about the same: 0.545, against 0.540 for the bookmakers.

## 7. How this builds on Grok's version

Grok's league table and pass counts are right. Its totals match the event data to within 32 passes out of 247,808. Its warning that the links are "associations, not causal effects" is also right. This version adds:

| In Grok's version | What this adds |
| --- | --- |
| One season, so 18 data points behind each correlation | Ten seasons, 180 club-seasons and 6,118 team-matches |
| 32 correlations tested side by side | Four main questions, each with a range |
| Compares clubs with each other | Compares each club with itself, which reverses the sign |
| Counts passes | Also values them |
| Lists 230 of 574 players with the position "Substitute" | Uses the position each player started in |

## Run it

```bash
python get_data.py     # optional, downloads about 200 MB; the tables are already here
python get_odds.py     # optional, downloads about 45 MB to check every score and get the odds
python analyze.py      # about 10 seconds
python forecast.py     # about 8 seconds
python figures.py
```

**Source:** Opta match events from the public [pannadata](https://github.com/peteowen1/pannadata) release. No licence was found for this data. It should be fine for coursework, but check before publishing it more widely. The top eight and bottom two of the 2025-26 table were checked against [published](https://rsssf.org/tablesp/port2026.html) [results](https://bolanarede.pt/?p=523988).

**Second source:** scores and Bet365 odds from [Club Football Match Data](https://github.com/xgabora/Club-Football-Match-Data-2000-2025) (MIT License, Copyright (c) 2025 xgabora), which takes them from football-data.co.uk. All 3,092 scores found in both sources agree.
