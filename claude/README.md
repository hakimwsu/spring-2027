# Claude's version

Sports questions answered with real data, one project per class, and a page that updates itself every day. Everything in this folder was written by Claude. It builds on Grok's work in the main folders, which is unchanged.

## [Live results](live/README.md)

Every NBA game since the project started on December 25, every Portuguese league match of 2026-27, and Formula 1 once the season opens in March. Forecasts for both leagues are saved before each game starts, then scored.

## [One project per class](classes/README.md)

| Class | Project | Sports |
| --- | --- | --- |
| **[MATH 448](classes/math448/README.md)**<br>Numerical Analysis | Score progression, interpolation and numerical integration | 🏀 NBA |
| **[MATH 453](classes/math453/README.md)**<br>Graph Theory | Circular wins, team rankings and network analysis | 🏀 NBA<br>⚽ Liga Portugal |
| **[MATH 464](classes/math464/README.md)**<br>Linear Optimization | Optimal team ratings with linear programming and the simplex method | 🏀 NBA<br>⚽ Liga Portugal |
| **[STAT 443](classes/stat443/README.md)**<br>Probability | How much of a league table is luck? | 🏀 NBA<br>⚽ Liga Portugal |
| **[STAT 512](classes/stat512/README.md)**<br>Design and ANOVA | Tired legs, thin air and empty arenas | 🏀 NBA |
| **[STAT 530](classes/stat530/README.md)**<br>Regression | Why F1 tires look like they never wear out | 🏎️ F1 |

Each page has five practice problems with answers, and numbers that update by themselves.

![Circle of 30 NBA teams](classes/math453/figures/1_nba_circle.png)

## [When should an F1 driver pit?](f1/REPORT.md)

Tire wear, race length and pit-stop time combine into one number, the **stop index**. It says how many stops are fastest, and it tracks what teams really did across 36 races.

- The 2025 Hungarian Grand Prix was a coin flip between one and two stops. The same race in 2023, 2024 and 2026 was not.
- Traffic matters. Leaving it out makes predictions worse in 85 of 86 races.
- **For 2027:** shorter races should cancel out most of the effect of the new faster-wearing tires. There is a [forecast for each race](f1/results/forecast_2027.csv), saved before the season starts.

![Stop index against real stops](f1/figures/4_stop_index.png)

## [How much do the top passers contribute?](soccer/REPORT.md)

Ten seasons of the Portuguese league, 2.45 million passes.

- The busiest passer makes 14% of his team's passes but creates only about an equal share of the danger.
- When he does not start, teammates make up 82% of his passes.
- Clubs that pass more are better. But when a given club passes more than usual, its results are worse, probably because teams that are winning stop needing the ball.
- A forecast built from goals and chances picks 56.1% of results. The bookmakers get 57.3%.

![Passing and winning](soccer/figures/3_passing_and_winning.png)

## [Does an NBA team miss its top passer?](nba/REPORT.md)

The same question in another sport, over ten seasons and 11,977 games.

- Without him a team finishes 2.2 points worse. Losing any other regular costs 1.4.
- Teammates make up 90% of his assists.
- Losing the top scorer costs more than losing the top passer.

![Points lost by role](nba/figures/1_missing.png)

## What is here

| Path | What it is |
| --- | --- |
| `live/` | The page that updates every day, the script behind it and its tables |
| `classes/` | One project per class, with practice problems |
| `f1/`, `soccer/`, `nba/` | Report, code, data, results and charts for each question |
| `CLAUDE_NOTES.md` | What was asked, what was done, and what went wrong along the way |
| `PREP.md` | What is left for Hakim, and questions to be ready to answer |
| `games/` | Three small browser games. Their numbers are invented |
| `run_all.py` | Rebuilds every study result and chart in about two minutes |

```bash
python -m pip install -r requirements.txt     # from the repo's main folder
python claude/run_all.py                      # rebuild every study
python claude/live/update.py                  # download new games and refresh the live page
```
