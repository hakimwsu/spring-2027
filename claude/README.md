# Claude's version

Two questions about sport, answered with real data. Everything in this folder was written by Claude. It builds on Grok's work in the main folders, which is unchanged.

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

![Passing and winning](soccer/figures/3_passing_and_winning.png)

## What is here

| Path | What it is |
| --- | --- |
| `f1/` and `soccer/` | Report, code, data, results and charts for each question |
| `CLAUDE_NOTES.md` | What was asked, what was done, and what went wrong along the way |
| `PREP.md` | Checklist for comparing the AIs, for race day, and for explaining the work |
| `games/` | Three small browser games. Their numbers are invented |
| `run_all.py` | Rebuilds every result and chart in about a minute |

```bash
python -m pip install -r requirements.txt     # from the repo's main folder
python claude/run_all.py
```
