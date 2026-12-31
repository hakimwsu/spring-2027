# STAT 443: how much of a league table is luck?

A better team does not always win, so a table is part skill and part luck. This project splits the two with tools from probability: the binomial, the Poisson, the beta, covariance and the law of total variance.

## What came out

1. **After a full season, luck is a small part of the table:** 13% in the NBA (82 games) and 15% in Portugal (34 matches).
2. **Early on it is most of it.** The table is half luck after 12 NBA games, or after 6 Portuguese matches.
3. **So early records should be pulled toward average.** After 10 NBA games, doing that cuts the miss on the rest of the season by 25%.
4. **Goals per match follow a Poisson count**, and a goalless match is never "due" a goal.

## 1. Splitting the table

Say a team has true strength p, and X̄ is its average result over n games. The **law of total variance** splits the spread between teams in two:

```math
\text{Var}(\bar X) = \underbrace{\text{Var}(p)}_{\text{skill}} + \underbrace{E[\sigma^2/n]}_{\text{luck}}
```

The left side is the spread in the table. The luck part comes from how much one team's own results vary. Skill is what remains.

| Ten seasons | NBA, share of games won | Portugal, points per match |
| --- | ---: | ---: |
| Spread between teams (SD) | 0.149 | 0.548 |
| Part that is luck (SD) | 0.054 | 0.211 |
| Part that is skill (SD) | 0.139 | 0.505 |
| **Luck, share of the variance** | **13%** | **15%** |

A luck SD of 0.054 is about 4 wins over 82 games.

![Luck by games played](figures/1_luck.png)

Both leagues follow the same curve, k/(k + n), where k is the variance of one game divided by the variance of skill. It is 12 games for the NBA and 6 matches for Portugal. Portugal gets there faster because its best and worst clubs are further apart.

**Does the split hold up?** Cut each season into odd and even games. Skill is in both halves and luck is not, so the correlation between the halves should be n/(n + k).

| Correlation between halves | Theory | Odd and even games | First and second half |
| --- | ---: | ---: | ---: |
| NBA | 0.77 | 0.77 | 0.70 |
| Portugal | 0.74 | 0.70 | 0.77 |

## 2. Pulling early records toward average

If the table is half luck after k games, the best guess of a team's strength counts k extra games at the league average:

```math
\text{best guess} = \frac{\text{wins} + 0.5\,k}{\text{games} + k}
```

| Typical miss on the rest of the season | Record as it stands | Pulled toward average |
| --- | ---: | ---: |
| NBA, after 10 games | 0.161 | **0.120** |
| NBA, after 20 games | 0.130 | **0.110** |
| Portugal, after 5 matches | 0.566 | **0.411** |
| Portugal, after 10 matches | 0.404 | **0.337** |

This is also what Bayes' rule gives if true strengths follow a **Beta(6, 6)** distribution. Its SD is 0.139, exactly the skill spread found above.

## 3. Goals are a Poisson count

![Goals per match](figures/2_goals.png)

The fit passes a chi-square test easily (5.9 on 6 degrees of freedom, p = 0.43).

**There is a twist.** The home side's goals alone do *not* fit, and neither do the away side's (p < 0.001 for both). Strong and weak teams have different averages, which spreads the counts out. But when one side scores a lot, the other usually scores less. That **negative covariance** cancels the extra spread:

```math
\begin{aligned}
\text{Var}(H + A) &= 1.613 + 1.292 - 2(0.168) \\
&= 2.569
\end{aligned}
```

A Poisson count has a variance equal to its mean, and the mean here is 2.593.

## 4. Nothing is "due"

![Goalless matches](figures/3_not_due.png)

Goals come a little faster as matches go on. But at every stage, a match that is still goalless has the same chance of a goal as any other match. The past does not matter, which is the **memoryless** idea behind the exponential distribution.

## Practice

**1.** An NBA team is truly average, so it wins each of 82 games with probability 1/2. Find the SD of its wins, then the chance that it wins 50 or more.

<details>
<summary>Answer</summary>

Wins are Binomial(82, 1/2). The mean is 41 and the SD is √(82 · 1/4) = **4.53**.

With the normal approximation and a continuity correction, z = (49.5 - 41)/4.53 = 1.88, so the chance is **0.030**. The exact binomial answer is 0.0299.

In a league of 30 average teams, about one would reach 50 wins by luck alone.

</details>

**2.** Portuguese matches average 2.59 goals. Use a Poisson count to find the chance of 0-0 and the chance of 3 or more goals.

<details>
<summary>Answer</summary>

- P(0) = e^(-2.59) = **0.075**. In 3,060 real matches it was 0.072.
- P(3 or more) = 1 - e^(-2.59)(1 + 2.59 + 2.59²/2) = **0.479**. In real matches it was 0.487.

</details>

**3.** Home goals have mean 1.442 and variance 1.613. Away goals have variance 1.292, and total goals have variance 2.569. (a) If each match's home goals are Poisson with their own mean Λ, what is the SD of Λ? (b) Find the covariance and correlation of home and away goals.

<details>
<summary>Answer</summary>

(a) Total variance: Var(H) = E[Λ] + Var(Λ), because a Poisson count's variance is its mean. So Var(Λ) = 1.613 - 1.442 = 0.171 and the SD is **0.41** goals.

(b) Var(H + A) = Var(H) + Var(A) + 2 Cov, so Cov = (2.569 - 1.613 - 1.292)/2 = **-0.168**. The correlation is -0.168/√(1.613 · 1.292) = **-0.116**.

</details>

**4.** Suppose true NBA win probabilities follow a Beta(6, 6) distribution. A team starts 9-3. What is the best guess of its true win probability?

<details>
<summary>Answer</summary>

After 9 wins and 3 losses, Beta(6, 6) becomes Beta(6 + 9, 6 + 3) = Beta(15, 9). Its mean is 15/24 = **0.625**, not the 0.750 in the table.

The formula from section 2 gives the same thing: (9 + 0.5 · 12)/(12 + 12) = 0.625.

</details>

**5.** How many games would it take for a team's record to be within 0.05 of its true strength, with 95% probability? Answer with Chebyshev's inequality and with the central limit theorem, using p = 1/2.

<details>
<summary>Answer</summary>

One game has variance 1/4.

- Chebyshev: (1/4)/(n · 0.05²) ≤ 0.05 gives n ≥ **2,000**.
- Central limit theorem: 1.96 · 0.5/√n ≤ 0.05 gives n ≥ **385**, almost five NBA seasons.

Chebyshev works for any distribution, so it has to be more careful.

</details>

## This season, updated daily

<!-- daily: rewritten by live/update.py -->
Through December 30, about 27% in the NBA and 27% in Portugal of the spread between teams is still luck. The best guess pulls each record toward average by that much. Top three and bottom two:

| NBA | Record | Wins now | Best guess of true strength |
| --- | --- | --- | --- |
| Spurs | 29–⁠6 | 83% | **74%** |
| Celtics | 25–⁠8 | 76% | **69%** |
| Lakers | 25–⁠8 | 76% | **69%** |
| Bucks | 5–⁠29 | 15% | **24%** |
| Kings | 4–⁠27 | 13% | **23%** |

| Portugal | Won, drew, lost | Points per match now | Best guess of true strength |
| --- | --- | --- | --- |
| Porto | 15–⁠1–⁠0 | 2.88 | **2.47** |
| Benfica | 14–⁠1–⁠1 | 2.69 | **2.33** |
| Sporting | 10–⁠3–⁠3 | 2.06 | **1.88** |
| Marítimo | 2–⁠3–⁠10 | 0.60 | **0.82** |
| Estoril | 1–⁠4–⁠10 | 0.47 | **0.72** |
<!-- end daily -->

## Run it

```bash
python project.py      # a few seconds, from the saved data
python get_data.py     # optional, about 200 MB of soccer events
```

The study covers 2016-17 to 2025-26: 300 NBA team-seasons, 180 Portuguese club-seasons and 7,936 goals. Minutes include stoppage time.

**Source:** NBA data: [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (sportsdataverse.org), CC BY 4.0, from ESPN box scores. Soccer: Opta events from [pannadata](https://github.com/peteowen1/pannadata). Written by Claude.
