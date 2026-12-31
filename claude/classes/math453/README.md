# MATH 453: circles of wins

A beat B, B beat C, and C beat A. So who is best? This project turns two leagues into graphs and uses graph theory to answer that.

Each team is a vertex. Each win is an arrow from the winner to the loser. Draws have no arrow.

## What came out

1. **On November 4, after only 121 games, all 30 NBA teams already formed one circle.** Each team had beaten the next, all the way around.
2. **No circle can include every Portuguese club**, because nobody has beaten Porto.
3. **No NBA ranking is safe from upsets.** However you order the 30 teams, at least 115 of the 477 results go against you.
4. **Graph rankings predict a little worse than plain win percentage.** They ignore the score.

## 1. The circle of 30

![NBA circle](figures/1_nba_circle.png)

A circle through every vertex is a **Hamiltonian cycle**. The search is backtracking: extend the chain to the team with the fewest ways onward, and step back at a dead end.

**Being connected is not enough.** By November 2 every team could reach every other through a chain of wins, so the graph was **strongly connected**. Still there was no full circle. The Bucks and the Nets had each beaten only one team, and it was the same one: the Pacers. In a circle every team needs its own team to beat. That is **Hall's theorem**, and it proves the circle was impossible that day.

By December 27 every NBA team was at most 3 wins away from every other. The Kings, 4-26 at the time, do not even need a chain: they beat the Celtics on November 21.

## 2. Three levels in Portugal

![Portuguese levels](figures/2_liga_levels.png)

These levels are the **strong components** of the graph. Inside a component every team can reach every other. Between components the arrows only point down.

Porto have no arrow coming in, so they cannot be part of a circle while they stay unbeaten. One win over Porto by any of the bottom 16 would join all three levels into one.

## 3. Upsets that no ranking can avoid

Every circle of wins forces at least one upset, however the teams are ranked. The NBA has 501 circles of three.

| Through December 27 | NBA | Portugal |
| --- | ---: | ---: |
| Games with a winner | 477 | 103 |
| Circles of three, out of all trios | 501 of 4,060 | 29 of 816 |
| Upsets if ranked by win percentage | 140 | 20 |
| **Fewest upsets possible** | **115** | **11** |

The last row is the **minimum feedback arc set**: the fewest arrows that must point the wrong way. It is an integer program with one yes-or-no variable per pair of teams. Without the whole-number rule the NBA answer is 114.5, so 115 is proven to be the best. [MATH 464](../math464/README.md) uses the same tools.

## 4. Ranking with the graph

**PageRank** treats every loss as a vote for the winner, and votes from strong teams count more. The scores are the leading eigenvector of a matrix whose columns add to 1.

| | NBA | Portugal |
| ---: | --- | --- |
| 1 | Rockets | Porto |
| 2 | Spurs | Benfica |
| 3 | Pistons | Académico de Viseu |
| 4 | Celtics | Sporting |
| 5 | Lakers | Gil Vicente |

Académico de Viseu are third because they beat Sporting, and one big win is worth a lot here. Without that one result they would be seventh.

**Does it work?** Each method ranked the teams halfway through ten seasons, then picked winners in the second half. In the NBA, PageRank got 62.7% and the fewest-upsets ranking 62.6%. Plain win percentage got 63.9%. In Portugal it was 66.6%, 67.4% and 69.1%. The [full comparison](../math464/README.md#4-does-it-work) is in MATH 464.

## Practice

These five teams had each played each other exactly once by December 27, which makes a **tournament** in graph theory:

> Celtics beat the Heat and the Jazz. Heat beat the Jazz and the Rockets. Jazz beat the Warriors. Rockets beat the Celtics, the Jazz and the Warriors. Warriors beat the Celtics and the Heat.

**1.** Write the win matrix W. Use the trace of W³ to count the circles of three, then list them.

<details>
<summary>Answer</summary>

In the order Celtics, Heat, Jazz, Rockets, Warriors:

```math
W = \begin{pmatrix} 0&1&1&0&0\\ 0&0&1&1&0\\ 0&0&0&0&1\\ 1&0&1&0&1\\ 1&1&0&0&0 \end{pmatrix}
```

The diagonal of W³ counts closed walks of length 3. Its sum is 12, and each circle is counted from each of its 3 teams, so there are 12/3 = **4 circles**:

- Celtics, Heat, Rockets
- Celtics, Jazz, Warriors
- Heat, Jazz, Warriors
- Heat, Rockets, Warriors

</details>

**2.** Get the same number from the win totals alone. Why does it work?

<details>
<summary>Answer</summary>

There are C(5,3) = 10 trios. A trio that is *not* a circle has exactly one team that beat the other two. A team with s wins is that team in C(s,2) trios.

The win totals are 2, 2, 1, 3, 2, so the trios that are not circles number 1 + 1 + 0 + 3 + 1 = 6, and 10 - 6 = **4**.

In general a tournament has C(n,3) - Σ C(sᵢ,2) circles of three.

</details>

**3.** Is this graph strongly connected? Find a circle through all five.

<details>
<summary>Answer</summary>

**Celtics → Heat → Rockets → Jazz → Warriors → Celtics.** A circle through every team shows at once that the graph is strongly connected.

The reverse also holds in a tournament (Camion's theorem): strongly connected always means a full circle exists. The NBA on November 2 was not a tournament, because most pairs had not played, so the theorem did not apply.

</details>

**4.** Prove that an unbeaten team can never be in a circle. Then explain why a win over Porto *by Benfica* would not join all three levels.

<details>
<summary>Answer</summary>

A circle enters and leaves each of its vertices once, so every team in it has been beaten by the team before it. An unbeaten team has no arrow coming in.

If Benfica beat Porto, those two could reach each other and would become one level. The other 16 still could not reach either of them, so two levels would remain.

</details>

**5.** Do one step of PageRank for the Rockets by hand. Start every team at 1/5 and use damping 0.85.

<details>
<summary>Answer</summary>

Each team splits its score evenly over its losses. The Rockets beat the Celtics (2 losses), the Jazz (3 losses) and the Warriors (2 losses):

0.15/5 + 0.85 · (1/5)(1/2 + 1/3 + 1/2) = 0.03 + 0.2267 = **0.2567**

The Rockets already stand out from the 0.2 they started with.

</details>

## This season, updated daily

<!-- daily: rewritten by live/update.py -->
Through December 30.

|  | NBA | Portugal |
| --- | --- | --- |
| Games with a winner | 496 | 106 |
| Circles of three | 535 of 4,060 trios | 29 of 816 trios |
| Groups where everyone can reach everyone | 1 | 3 |
| Most wins needed to link two teams | 3 | some pairs have no link |
| Upsets no ranking can avoid | 119 | 11 |
| Top five by PageRank | Rockets, Spurs, Lakers, Celtics, Pistons | Porto, Benfica, Sporting, Académico de Viseu, Gil Vicente |

Levels in Portugal, best first: Porto; then Benfica; then a group of 16. One win by any team in the bottom group over Porto would join every level into one.
<!-- end daily -->

## Run it

```bash
python project.py      # about 10 seconds, from the saved data
```

The methods are written out in [graphs.py](graphs.py) and checked against NetworkX. The integer program is solved by HiGHS through SciPy. The study uses games through December 27, 2026.

**Source:** NBA data: [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (sportsdataverse.org), CC BY 4.0, from ESPN box scores. Soccer: Opta results from [pannadata](https://github.com/peteowen1/pannadata). Written by Claude.
