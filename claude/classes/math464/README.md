# MATH 464: rating teams with linear programming

A rating should explain the scores: if the Spurs are 5 points better than average and the Bulls are 3 worse, the Spurs should win by about 8. No set of ratings fits every game, so the question is which misses to make small. This project makes the **total miss** as small as possible. That is a linear program, solved here with a simplex method written by hand.

## What came out

1. **Blowouts do not fool it.** The Warriors beat the Pelicans by 51 on November 9. Had they won by 81, their rating here would not move at all. Least squares would raise it by 0.9.
2. **That changes the picture of the 76ers.** They are 21-11, but their average margin is -1.2 because they lose big. Linear programming rates them +4.1, least squares -0.9.
3. **On past seasons it predicts about as well as least squares** in the NBA: 63.7% against 63.8% of 5,990 later games.
4. **Shrinking only the single worst miss is a bad idea.** That program got 56.9%.

![Two ratings](figures/1_two_ratings.png)

## 1. From ratings to a linear program

An absolute value is not linear. The trick is to split each miss into two parts that cannot be negative: *over* (the home side did better than the ratings say) and *under*.

```math
\begin{aligned}
\min\ & \textstyle\sum_g (o_g + u_g) \\
& r_{home} - r_{away} + h + o_g - u_g = m_g \\
& o_g,\, u_g \ge 0
\end{aligned}
```

There is one equation for every game g. Here m is the home side's winning margin, r is a team's rating and h is home court. The NBA version has 477 constraints. Only differences between ratings matter, so one team is fixed at 0 and the ratings are shifted afterwards to average 0.

## 2. The simplex method

There is always a best answer at a **vertex**, a corner where many constraints are tight at once. The simplex method walks from vertex to vertex, and each step lowers the total miss or leaves it the same.

Rating every team 0 is already a vertex, so no phase one is needed.

![Simplex steps](figures/2_simplex.png)

- **Which way to step matters.** Choosing the largest coefficient takes 206 steps. Bland's rule takes 883, but it can never get stuck going around in circles.
- **Yesterday's answer is a head start.** After the 12 games of December 27, updating the old solution took 5 steps instead of 206.
- **The final vertex fits 32 games exactly.** It has to fit at least 30, one for each unknown: 29 teams and home court.

## 3. Duality: how to know it is the best

Every linear program has a partner, called its dual. Here the partner gives each game a price y between -1 and 1, and maximizes

```math
\textstyle\sum_g m_g\, y_g
```

with two rules. For every team, the prices of its home games and of its away games must add up to the same number. And because of home court, the prices of all games with a home side must add up to 0.

Any allowed prices give a total no larger than any ratings' total miss (**weak duality**). Here both come to exactly 4,971.75, so no ratings can do better (**strong duality**).

**What the prices mean.** A game's price is +1 if the home side beat its rating, -1 if it fell short, and in between only if the game was fit exactly. Balancing them means each team beats its rating about as often as it falls short. In this fit it is within one game for every team. So this rating works like a **median**, and least squares works like a **mean**. A median does not care how far away the extremes are.

**The link to [MATH 453](../math453/README.md).** The prices can be built from circles of games. Leave home court aside, and suppose the winning margins around a circle add up to 12. Then every possible rating misses those games by at least 12 in total.

## 4. Does it work?

Each method rated the teams on the first half of ten seasons, then picked winners in the second half.

![Methods compared](figures/3_methods.png)

| Compared with least squares | NBA (95% range) | Portugal (95% range) |
| --- | ---: | ---: |
| Win percentage | +0.2 (-1.2 to +1.5) | -1.0 (-2.3 to +0.2) |
| **Smallest total miss (LP)** | -0.1 (-1.3 to +1.2) | -2.1 (-4.0 to -0.2) |
| PageRank | -1.1 (-2.3 to +0.1) | -3.5 (-6.1 to -1.2) |
| Fewest upsets | -1.2 (-2.5 to +0.1) | -2.7 (-5.2 to -0.3) |
| **Smallest worst miss (LP)** | -6.9 (-8.5 to -5.5) | -2.7 (-5.3 to -0.6) |

*Percentage points of later games picked right.*

**Why the LP struggles with soccer.** Leave home court out, and the exactly fitted games link the teams like a tree. Start at the team fixed at 0 and walk along it: every rating is a neighbour's rating plus or minus a whole-number margin. So **every rating is a whole number apart.** That is fine for basketball. With soccer goals, 18 clubs end up sharing only 4 different ratings. Rating them on the value of their shots instead raises the LP from 68.1% to 68.9%.

## Practice

The 76ers' last three games through December 27: they lost to the Rockets by 27, beat the Lakers by 22 and beat the Clippers by 2. Pretend every opponent is average and ignore home court. Find the one rating r with the smallest total miss.

**1.** Write this as a linear program in standard form.

<details>
<summary>Answer</summary>

Write r = p - q so that every variable is at least 0:

- minimize o₁ + u₁ + o₂ + u₂ + o₃ + u₃
- p - q + o₁ - u₁ = -27
- p - q + o₂ - u₂ = 22
- p - q + o₃ - u₃ = 2

</details>

**2.** Start at r = 0 and do one step of the simplex method. Is the result the best?

<details>
<summary>Answer</summary>

At r = 0 the basic variables are u₁ = 27, o₂ = 22 and o₃ = 2, so the total is 51.

**Enter:** if p grows by 1, u₁ rises by 1 while o₂ and o₃ fall by 1. The total changes by 1 - 1 - 1 = -1, so p enters.

**Leave:** o₂ reaches 0 at p = 22 and o₃ reaches 0 at p = 2. The smaller one wins, so o₃ leaves.

Now **r = 2** and the total is 29 + 20 + 0 = **49**. From here, raising p by 1 costs +1 on the first game, -1 on the second and +1 on the third, and lowering it costs -1, +1 and +1. Both are worse, so this is the best. It is the median of -27, 2 and 22.

</details>

**3.** Write the dual and use it to prove that 49 cannot be beaten.

<details>
<summary>Answer</summary>

Maximize -27y₁ + 22y₂ + 2y₃ with y₁ + y₂ + y₃ = 0 and every y between -1 and 1.

Take y = (-1, 1, 0). It is allowed, and its value is 27 + 22 = **49**. Any allowed dual value is a floor under the total miss, so 49 is the best possible.

</details>

**4.** How bad would the Rockets loss have to be to change the rating? Compare with least squares and with the smallest worst miss.

<details>
<summary>Answer</summary>

It never changes. For any loss, however big, the median of the three games is still 2.

- Least squares gives the mean, (-27 + 22 + 2)/3 = **-1**, which moves with every extra point.
- The smallest worst miss gives the midpoint of the extremes, (-27 + 22)/2 = **-2.5**, which only looks at the two most unusual games.

</details>

**5.** The Knicks beat the Rockets by 6, the Rockets beat the Spurs by 4, and the Spurs beat the Knicks by 2. Ignore home court. Prove that no ratings can miss these three games by less than 12 in total, then find every vertex that reaches 12.

<details>
<summary>Answer</summary>

Going around the circle, the rating differences cancel: (K - R) + (R - S) + (S - K) = 0. The margins add to 6 + 4 + 2 = 12. So the three misses always add to 12, and their absolute values add to at least 12.

At a vertex two games are fit exactly and the third takes the whole miss. That gives three vertices, one for each game that is left out. In graph terms, the two fitted games are a **spanning tree** of the triangle.

Every mix of the three is just as good. Least squares picks the middle one and misses each game by 4. A linear program can have many best answers.

</details>

## This season, updated daily

<!-- daily: rewritten by live/update.py -->
Through December 31.

**NBA, points**

|  | Team | LP rating | Least squares |
| --- | --- | --- | --- |
| 1 | Celtics | +8.4 | +9.7 |
| 2 | Rockets | +8.4 | +7.5 |
| 3 | Spurs | +6.4 | +9.7 |
| 4 | Pistons | +6.4 | +3.9 |
| 5 | Grizzlies | +5.4 | +4.9 |

208 simplex steps for 505 games. The result that fits worst: Cavaliers at Heat on December 10.

**Portugal, chance value (about one goal each)**

|  | Team | LP rating | Least squares |
| --- | --- | --- | --- |
| 1 | Benfica | +1.45 | +1.42 |
| 2 | Porto | +0.97 | +0.89 |
| 3 | Braga | +0.62 | +0.73 |
| 4 | Vitória SC | +0.58 | +0.68 |
| 5 | Sporting | +0.37 | +0.46 |

111 simplex steps for 141 games. The result that fits worst: Académico de Viseu at Braga on December 22.
<!-- end daily -->

## Run it

```bash
python project.py      # about 30 seconds, from the saved data
```

The simplex method is written out in [simplex.py](simplex.py) and gives the same totals as the HiGHS solver. The season results use games through December 27, 2026. The ten-season comparison covers 2016-17 to 2025-26.

**Source:** NBA data: [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (sportsdataverse.org), CC BY 4.0, from ESPN box scores. Soccer: Opta events from [pannadata](https://github.com/peteowen1/pannadata). Written by Claude.
