# MATH 448: who really controlled the game?

A final score is one point on a curve. This project draws the whole curve for every NBA game this season and studies it with two tools from numerical analysis: **interpolation**, to rebuild a game from a few known scores, and **integration**, to get the average lead.

## What came out

1. **In 90 of 477 games (19%), the winner trailed on average.** The final score hides that.
2. **Straight lines rebuild a game better than a cubic spline.** One big polynomial explodes.
3. **Simpson's rule, the better rule in class, is the worse one here.**
4. **The average lead does not predict better than the final score.** Ratings built on either pick 66% of later winners.

## 1. Score progression

Let m(t) be the home side's lead at time t. It only changes when someone scores, so the average lead

```math
\bar m = \frac{1}{T}\int_0^T m(t)\,dt
```

can be found exactly: multiply each lead by how long it lasted, add up, and divide by 48 minutes.

![One game](figures/1_one_game.png)

The 76ers won this game by 8, but their average lead was -9.3.

## 2. Interpolation

Suppose only a few scores are known, such as the score after each quarter. How well can the rest be rebuilt?

![Interpolation error](figures/2_interpolation.png)

| Known scores | Straight lines | Cubic spline | One polynomial | Same, Chebyshev spacing |
| ---: | ---: | ---: | ---: | ---: |
| 5 | **3.5** | 3.7 | 4.2 | 3.8 |
| 9 | **2.6** | 2.7 | 5.7 | 2.9 |
| 17 | **1.9** | 2.0 | 181 | 2.2 |
| 33 | **1.5** | 1.5 | 1,833,353 | 1.7 |

*Typical error in points.*

- **The explosion is Runge's phenomenon.** A high-degree polynomial through evenly spaced points swings wildly near the ends. Crowding the points toward the ends (Chebyshev spacing) stops it.
- **Why the spline loses:** a spline assumes the curve is smooth. A lead is closer to a random walk, and for a random walk the best guess between two known points is the straight line.

## 3. Numerical integration

The trapezoid rule and Simpson's rule estimate the same average lead from a few scores.

![Integration error](figures/3_integration.png)

| When the number of steps doubles, the error is divided by | Trapezoid | Simpson |
| --- | ---: | ---: |
| Textbook, smooth curve | 4 | 16 |
| Measured on a smooth curve | 4.0 | 16.2 |
| Measured on NBA leads | 1.8 | 1.8 |

The textbook errors, h² and h⁴, come from a Taylor expansion. That needs two or four continuous derivatives, and a lead that jumps has none.

**What theory says instead.** If the lead were a random walk with spread S by the end, the typical error with n steps would be

```math
\text{trapezoid: } \frac{S}{n\sqrt{12}} \qquad\qquad \text{Simpson: } \frac{S}{3n}
```

so Simpson should be 15% worse. With quarter scores (n = 4) and the real spread of 15.5 points, the formulas give 1.12 and 1.29. The real games gave 1.19 and 1.41.

## Practice

Try each one before opening the answer. All of them use real numbers from this season.

**1.** On December 27 the Warriors led the Timberwolves by 0, 17, 7, -4 and 1 at the start and after each quarter. Estimate their average lead with the trapezoid rule and with Simpson's rule.

<details>
<summary>Answer</summary>

There are 4 steps, each a quarter of the game, so h = 1/4.

- Trapezoid: (1/4)(0/2 + 17 + 7 - 4 + 1/2) = **5.13**
- Simpson: (1/12)(0 + 4·17 + 2·7 + 4·(-4) + 1) = 67/12 = **5.58**

The exact value is 5.66. Simpson was closer this time, but over 477 games it is not.

</details>

**2.** Use the same five scores with t in quarters. Build Newton's divided difference table, then find the polynomial's lead after 6 minutes (t = 0.5).

<details>
<summary>Answer</summary>

| t | lead | 1st | 2nd | 3rd | 4th |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | **0** | **17** | **-13.5** | **4.333** | **-0.375** |
| 1 | 17 | -10 | -0.5 | 2.833 | |
| 2 | 7 | -11 | 8 | | |
| 3 | -4 | 5 | | | |
| 4 | 1 | | | | |

P(t) = 17t - 13.5t(t-1) + 4.333t(t-1)(t-2) - 0.375t(t-1)(t-2)(t-3)

P(0.5) = 8.5 + 3.375 + 1.625 + 0.352 = **13.9**. A straight line gives 8.5. The real lead was 6.

</details>

**3.** Find the natural cubic spline through (0, 0), (1, 17) and (2, 7), and its value at t = 0.5.

<details>
<summary>Answer</summary>

A natural spline has no bend at the ends, so M₀ = M₂ = 0. The middle equation, with h = 1, is

2(1 + 1)M₁ = 6[(7 - 17) - (17 - 0)] = -162, so **M₁ = -40.5**.

On the first piece, S(t) = M₁t³/6 + (17 - M₁/6)t = -6.75t³ + 23.75t, so S(0.5) = **11.03**.

</details>

**4.** The NBA forecast turns an expected margin into a chance with the area under the bell curve. How many steps guarantee the area from 0 to 0.9 within 0.0001, with each rule? The largest |f″| there is 0.3989 and the largest |f⁗| is 1.197.

<details>
<summary>Answer</summary>

- Trapezoid: (b-a)h²/12 · 0.3989 ≤ 0.0001 with b-a = 0.9 and h = 0.9/n gives n ≥ 15.6, so **16 steps**.
- Simpson: (b-a)h⁴/180 · 1.197 ≤ 0.0001 gives n ≥ 2.5, and n must be even, so **4 steps**.

On a smooth curve Simpson is far better. That is the point of comparing it with the NBA leads.

</details>

**5. (Harder)** Show that for a random walk the trapezoid rule's typical error is S/(n√12).

<details>
<summary>Answer</summary>

Take a game of length 1, so the variance of the lead grows by S² per game and each step is h = 1/n.

1. Between two known points, the walk minus its straight line is a Brownian bridge. The area under a bridge of length h has mean 0 and variance S²h³/12.
2. The n pieces are independent, so the variances add: n · S²h³/12 = S²/(12n²).
3. The square root is S/(n√12).

</details>

## This season, updated daily

<!-- daily: rewritten by live/update.py -->
Through December 27, the winner was behind on average in 90 of 477 NBA games (19%). The biggest steal: the Nuggets beat the Pelicans on October 24 after trailing by 11.2 on average.

| Games on December 27 | Won by | Winner's average lead |
| --- | --- | --- |
| **Hornets** over Heat | 6 | -0.5 |
| **76ers** over Clippers | 2 | +1.7 |
| **Knicks** over Nets | 9 | +1.9 |
| **Lakers** over Grizzlies | 12 | +1.9 |
| **Thunder** over Rockets | 17 | +4.6 |
| **Warriors** over Timberwolves | 1 | +5.7 |
| **Cavaliers** over Wizards | 19 | +6.7 |
| **Jazz** over Kings | 5 | +7.3 |
| **Magic** over Bucks | 21 | +12.3 |
| **Nuggets** over Pacers | 23 | +14.5 |
| **Pistons** over Trail Blazers | 7 | +17.7 |
| **Spurs** over Hawks | 36 | +20.6 |

All games: [nba_average_leads.csv](../../live/nba_average_leads.csv)
<!-- end daily -->

## Run it

```bash
python project.py      # about 10 seconds, from the saved data
python get_data.py     # optional, downloads about 100 MB of play-by-play
```

The methods are written out in [curves.py](curves.py) and checked against SciPy. The study uses games through December 27, 2026. Forecast test: 3,690 games from 2023-24 to 2025-26.

**Source:** Data: [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (sportsdataverse.org), CC BY 4.0, from ESPN play-by-play. Written by Claude.
