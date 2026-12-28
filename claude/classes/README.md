# One project per class

| Class | Project | Sports |
| --- | --- | --- |
| **[MATH 448](math448/README.md)**<br>Numerical Analysis | Score progression, interpolation and numerical integration | 🏀 NBA |
| **[MATH 453](math453/README.md)**<br>Graph Theory | Circular wins, team rankings and network analysis | 🏀 NBA<br>⚽ Liga Portugal |
| **[MATH 464](math464/README.md)**<br>Linear Optimization | Optimal team ratings with linear programming and the simplex method | 🏀 NBA<br>⚽ Liga Portugal |

## A head start on the MS in statistics

| Class | Project | Sports |
| --- | --- | --- |
| **[STAT 443](stat443/README.md)**<br>Probability | How much of a league table is luck? | 🏀 NBA<br>⚽ Liga Portugal |
| **[STAT 512](stat512/README.md)**<br>Design and ANOVA | Tired legs, thin air and empty arenas | 🏀 NBA |
| **[STAT 530](stat530/README.md)**<br>Regression | Why F1 tires look like they never wear out | 🏎️ F1 |

Each page has the question, the answer, the math behind it, five practice problems with answers, and numbers that update by themselves.

For **MATH 420**, linear algebra, the [NBA ratings](../nba/REPORT.md#3-the-forecast) are found with a QR factorization, where the columns of Q are an orthonormal basis.

Two more tools are at work in the [soccer forecast](../soccer/REPORT.md#5-forecasting-the-next-match): **Newton's method** (MATH 448) and **Poisson regression** (STAT 443 and 530).

## How to use them for studying

1. Read "What came out" first. It is the reason the math is there.
2. Do the practice problems on paper before opening the answers.
3. Open the code (`curves.py`, `graphs.py`, `simplex.py` or `project.py`). The class methods are written out, not hidden in a library.
4. Change one thing and see if you can predict what happens. For example, start the simplex method from a different vertex, or use 9 known scores instead of 5.

Written by Claude. The projects use saved games through December 27, 2026, so their reports stay the same when rebuilt. Only the last part of each page changes daily.
