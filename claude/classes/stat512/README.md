# STAT 512: tired legs, thin air and empty arenas

Nobody can run an experiment on the NBA. But its schedule comes close: teams play on tired legs or fresh ones, in 30 arenas, and in one season with almost no crowds. This project analyzes ten seasons as if they were a designed experiment.

## What came out

1. **Playing two days in a row costs a team about 2 points**, at home or away.
2. **You cannot show that any one arena is special.** The Nuggets have the best home edge, but with 30 arenas somebody always looks special.
3. **Thin air does seem to help.** The two high-altitude teams, asked about as a single question, gain 2 points more at home than everyone else (p = 0.003).
4. **Without crowds, home edge fell from 2.0 points to 0.8.**

## The design, in class words

| Class word | Here |
| --- | --- |
| Experimental unit | One game (11,864 of them) |
| Response | The home team's winning margin |
| Factors | Home team tired or rested, visitors tired or rested, arena, season |
| Blocks | Each team in each season, 300 in all |
| What is missing | Randomization. The league made the schedule, not a coin |

"Tired" means the team also played the day before.

## 1. Two factors: who is tired?

![Tired legs](figures/1_tired_legs.png)

| Effect on the home margin | Points | Standard error | p |
| --- | ---: | ---: | ---: |
| Home team tired | -2.1 | 0.35 | < 0.001 |
| Visitors tired | +2.4 | 0.31 | < 0.001 |
| Interaction | +1.2 | 0.76 | 0.12 |

**The lines are nearly parallel, so there is no clear interaction.** Being tired costs about the same whoever the opponent is.

**Why use blocks?** Good teams win by more, tired or not. Taking out each team's strength lowers the unexplained SD from 14.8 to 13.2 points. That is worth **25% more games** for free.

## 2. Thirty arenas

![Home edge by arena](figures/2_arenas.png)

**One overall question: are all 30 home edges equal?** The F test says they could be: F = 0.98 on 29 and 11,542 degrees of freedom, p = 0.49. The spread in the chart is just what luck would give.

**What about the Nuggets alone?** Against the other 29 their p-value is 0.031. But when 30 arenas are checked, there is a 61% chance that at least one looks that special by luck. The **Bonferroni** line for 30 tests is 0.0017, and nobody gets near it.

**One planned question: does altitude help?** Denver and Salt Lake City are the only arenas far above sea level. As a single **contrast**, the average of those two minus the average of the other 28 is 2.1 points (SE 0.7, p = 0.003).

The two answers do not conflict. The F test spreads its power over every possible difference between 30 arenas. The contrast puts all of it on one.

## 3. A season with empty arenas

Most of 2020-21 was played in empty or nearly empty arenas. Home edge was 0.8 points that season and 2.0 on average in the other nine. The contrast is -1.2 (SE 0.4, p = 0.005).

## 4. How many games would it take?

One game has an SD of 13.2 points, so arena differences are hard to see. With about 395 home games per arena, only a difference of 2.7 points or more would show up reliably (80% of the time).

## What could be wrong

- **The altitude question only counts as planned because people suspected thin air long before this data.** Picking the top two arenas from the chart and then testing them would be cheating.
- **2020-21 was odd in other ways:** a shorter season, a packed schedule and many absences.
- **Tired teams are also traveling teams**, so some of the 2 points may be travel.

## Practice

**1.** The four cell averages are below. Find the interaction and its standard error, using an SD of 14.8 points per game. Is it significant?

| Home margin (games) | Visitors rested | Visitors tired |
| --- | ---: | ---: |
| Home team rested | 1.98 (8,222) | 4.17 (1,869) |
| Home team tired | -0.49 (1,203) | 2.60 (570) |

<details>
<summary>Answer</summary>

Tired visitors add 4.17 - 1.98 = 2.19 when the home team is rested, and 2.60 - (-0.49) = 3.09 when it is tired. The interaction is 3.09 - 2.19 = **0.90**.

Its standard error is 14.8 · √(1/8222 + 1/1869 + 1/1203 + 1/570) = **0.84**, so t = 1.07. That is not significant.

The table in section 1 says 1.2 because it also takes out team strength.

</details>

**2.** Blocking lowered the error SD from 14.81 to 13.24. What is the relative efficiency, and what does it mean?

<details>
<summary>Answer</summary>

(14.81/13.24)² = 219.3/175.3 = **1.25**. Without blocks, the same precision would need about 25% more games.

</details>

**3.** The Nuggets' p-value is 0.031. Out of 30 arenas that are all truly equal, what is the chance that at least one gets a p-value that small? What does Bonferroni say?

<details>
<summary>Answer</summary>

If the tests were independent, the chance would be 1 - (1 - 0.031)³⁰ = **0.61**.

Bonferroni compares each p-value with 0.05/30 = **0.0017**. Since 0.031 is larger, there is no evidence that Denver alone is special.

</details>

**4.** Each arena's home edge has a standard error of 0.955. The two high arenas average 3.84 and the other 28 average 1.79. Write the contrast, then find its standard error and t.

<details>
<summary>Answer</summary>

The weights are 1/2 for each high arena and -1/28 for each of the others. They add to 0, which makes it a contrast.

- Estimate: 3.84 - 1.79 = **2.05**
- Standard error: 0.955 · √(2 · (1/2)² + 28 · (1/28)²) = 0.955 · √(1/2 + 1/28) = **0.70**
- t = 2.05/0.70 = **2.9**

</details>

**5.** How many home games does it take to detect that one arena's home edge is 2 points above average, with 80% power at the 5% level? Use an SD of 13.24. How many seasons is that, at 41 home games each?

<details>
<summary>Answer</summary>

n = ((1.96 + 0.84) · 13.24/2)² = **344 games**, or about 8 seasons.

For a 1-point difference the number is four times larger: about 1,375 games, or 34 seasons. Halving the effect always needs four times the data.

</details>

## This season, updated daily

<!-- daily: rewritten by live/update.py -->
Through December 27, home teams have won by +1.1 points on average this season, over 476 games.

| Average home margin | Ten seasons | This season | Games |
| --- | --- | --- | --- |
| Rested home team, rested visitors | +2.0 | +0.1 | 344 |
| Rested home team, tired visitors | +4.2 | +7.1 | 60 |
| Tired home team, rested visitors | -0.5 | +2.0 | 48 |
| Tired home team, tired visitors | +2.6 | +0.0 | 24 |

Small groups swing a lot: with 50 games, an average can be off by 4 points through luck alone.
<!-- end daily -->

## Run it

```bash
python project.py      # about 5 seconds, from the saved data
```

The study covers 2016-17 to 2025-26 and leaves out games on neutral courts, including the Orlando bubble. Home edges are for a rested home team against rested visitors.

**Source:** Data: [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (sportsdataverse.org), CC BY 4.0, from ESPN box scores. Written by Claude.
