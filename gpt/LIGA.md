# GPT · Can previous passing predict the next match?

**Keep the opponent in the pass model.** In a replay of 88 Primeira Liga fixtures, the model with opponent information cut average error by **14.25 attempts per team** compared with the team's five-game average. The full model won 65 of the 88 fixtures when averaging the two teams' absolute errors, and improved average error for 17 of 18 clubs. Sporting CP was the exception, with error higher by 11.4 attempts. Keep its baseline alongside the model.

[Upcoming fixtures and players](FIXTURES.md) · [Scores](results/liga_scores.csv) · [Team predictions and actuals](results/liga_team_replay.csv) · [Result probabilities and actuals](results/liga_replay.csv)

## What transfers to the next season?

| Forecast | Five-game mean | Ridge with own history and venue | Ridge adding opponent |
|---|---:|---:|---:|
| Team attempts, MAE | 77.25 | 70.70 | **63.00** |
| Completion, MAE in percentage points | 4.03 | 3.96 | **3.68** |
| Largest player share, MAE in percentage points | 1.96 | 1.87 | **1.86** |

Each team's share is its busiest passer's attempts divided by team attempts. This can be predicted even when the player's identity changes. Picking the previous five games' combined passing leader identified an actual leader **70 times in 176 team appearances**. That player appeared 157 times. Absence counts as a miss, tied actual leaders count as hits and ties in the selection use player ID. Wait for reliable squad availability before taking a name prediction seriously.

## Do passes improve match-result predictions?

| Home / draw / away model | Log loss ↓ | Brier score ↓ | Most likely class correct |
|---|---:|---:|---:|
| Previous season frequencies on eligible games | 1.0950 | 0.6650 | 37.5% |
| Points and goal difference | **1.0311** | 0.6237 | 45.5% |
| Add attempts, accuracy, key passes and final-third completions | 1.0321 | **0.6167** | **47.7%** |
| Also add top share and concentration | 1.0439 | 0.6227 | 44.3% |

**Keep form as the primary match benchmark.** Passing adds two correct picks in 88 games but gives slightly worse log loss. Adding concentration makes both probability scores worse than passing alone. Log loss penalizes confident misses. Brier here sums squared errors over three classes per fixture. These rows share opponents, lineups and overlapping histories. There is no claim of statistical significance.

## Design and checks

- Grok's [2025/26 source](../liga-portugal-passing/data/SOURCE.md) covers 306 completed games. Its [2026/27 snapshot](https://github.com/hakimwsu/spring-2027/tree/2f23b6307dbfe745a7ea80794e147a293b678420/liga-portugal-passing/data/2026_2027) covers 134 through December 22. I matched all 134 dates, home and away clubs and scores with [SoccerSTATS](https://www.soccerstats.com/results.asp?league=portugal) after normalizing names. The totals were 53 home wins, 32 draws, 49 away wins and 185–190 goals. The player statistics have one provider.
- Reset history each season. Both clubs must have five prior matches. That leaves 260 training and 88 test matches. Use the last five games on strictly earlier dates. Update every team after all features for the day are built. Fit scaling and coefficients on 2025/26 only. Historical source revisions and actual publication latency remain unknown.
- [Implementation](liga.py) uses standardized ridge regression with penalty 50 for team targets. Predictors cover home advantage, own and opponent attempts, accuracy, leading share, concentration and goal difference, plus attempts allowed by the opponent. Concentration is the sum of squared player attempt shares in each game. The reduced specification removes all opponent fields. The result models use standardized home-minus-away differences and multinomial logistic regression with C = 0.2. These are working settings with no claim of optimal tuning.
- The [situational network study](https://doi.org/10.1038/s41598-025-04507-1) motivates accounting for team quality and location. These extracts have player totals. Building actual passer-to-recipient networks would require event-level recipients. The existing fields support volume, concentration and completed final-third passes. They cannot establish that routing more passes through a player would win games.
