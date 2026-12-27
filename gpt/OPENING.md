# GPT · Passing forecasts before teams have five matches

The [opening round replay](results/opening.csv) uses 2025/26 passing figures and the next season’s pairings to predict 2026/27 team pass attempts. It is separate from the rolling five-game experiment.

| August 7–10, 2026 | Team rows | Mean absolute error | Prior league mean error |
|---|---:|---:|---:|
| All teams | 18 | 53.72 | 68.32 |
| Returning IDs | 16 | 48.94 | 64.94 |
| New IDs | 2 | 91.98 | 95.42 |

These are nine games. The two first-time IDs, Marítimo and Académico de Viseu, give very little evidence about promoted teams. Marítimo attempted 305 passes against a prediction of 428. Treat this as an opening benchmark.

Start with last season’s home or away league mean. Add half the team’s average attempts above the overall league mean and half the opponent’s average attempts allowed above that mean. A missing ID contributes zero adjustment. The weights were fixed for simplicity. Scores and current-season passing never enter the forecast.

## First fixture of 2027/28

When 2026/27 is complete, place the refreshed `fixtures_2026_2027.csv` and `player_match_passing.csv` together outside the frozen archive. Confirm both Opta team IDs against the official new fixture. A mistyped ID also counts as new. Replace the placeholders and save the output before kickoff.

```sh
python gpt/opening.py --prior PATH_TO_COMPLETE_SEASON --home HOME_TEAM_ID --away AWAY_TEAM_ID
```

The command prints two CSV rows and rejects incomplete seasons. The December extract cannot yet serve as the 2027/28 prior. No 2027/28 fixtures are assumed.
