# NBA game forecasts · Gemini

[Read the findings](FINDINGS.md) · [View the figure](results/nba_rest.png) · [Inspect individual predictions](results/predictions.csv)

Can a team's rest schedule improve a prediction once the model knows which team is at home and how strong both teams are? This study replays games in date order. The only team information needed before a game is its previous results and schedule.

## Reproduce the analysis

From the repository root, use a Python environment with NumPy, pandas, SciPy and Matplotlib. The pinned data are included. No login or download is needed to run either command.

```sh
python ai_workspaces/gemini/nba/run.py
python -m unittest discover -s ai_workspaces/gemini/nba -v
```

To rebuild in a separate directory, pass `--out-dir` to `run.py`. The tests verify the published tables in `results/` against a fresh model run. The original run used Python 3.14.7, NumPy 2.5.3, pandas 3.0.6, SciPy 1.18.1 and Matplotlib 3.11.2.

## What a forecast knows

1. **Build the history.** Each [game](data/games.csv) has one row. Season numbers refer to the year the season ends. The 1,230 games in 2022–23 initialize the ratings and supply the first training set. Each of the next three complete seasons contributes 1,230 tests. The 465 games through December 26 in 2026–27 form a separate, incomplete sample. These are retrospective predictions.
2. **Measure strength.** Every team starts at 1,500 Elo points. Let $D$ be home Elo minus away Elo before tipoff. The rating update expects a home win with probability $p=1/(1+10^{-(D+60)/400})$. Write $y=1$ for a home win and $y=0$ for a loss. Add $20(y-p)$ to the home rating and subtract the same quantity from the away rating. At a new season each rating retains two thirds of its deviation from 1,500.
3. **Measure rest.** Count full calendar days off since the previous game. A team that played yesterday has zero days off and a back-to-back indicator of one. Cap days off at three and assign openers one day and no back-to-back. Use home minus away for both features. A game with zero versus one day off changes **both** features, so the back-to-back coefficient alone cannot describe that contrast.
4. **Fit once before each test season.** The baseline predicts the fraction of prior games won by the listed home team. The Elo logistic model uses an intercept and $D/400$. The second logistic model adds the two rest differences. Both learn their intercepts from earlier seasons, with a slope penalty of $10^{-6}$ times half the squared norm in the mean loss. Coefficients stay fixed for the entire test season. Elo updates only after each game. The model rejects same-day splits. [See the fitted coefficients](results/coefficients.csv).
5. **Score the probabilities.** [Log loss](results/metrics.csv) averages the negative natural log of the probability assigned to the eventual winner. The Brier score averages squared probability errors. Lower is better for both. Accuracy credits the home team when its forecast is at least 50%. The calibration check fits observed home wins against the log odds of each forecast. The ideal intercept is zero and slope is one. A constant baseline cannot identify both, so those cells are blank.

## Uncertainty and scope

The [paired comparison](results/comparisons.csv) uses 4,000 bootstrap draws with seed 20270501. Resample whole game dates within each test season, keeping the models paired on each game. Sum loss differences and divide by the number of sampled games. The middle 95% of these estimates describes variation across dates for fixed forecasts. This interval does not capture all dependence between dates or uncertainty in model fitting. The [sensitivity check](results/sensitivity.csv) varies one Elo setting at a time and reports every result. No setting was selected using the test scores.

A schedule gap is an imperfect proxy for recovery. Travel, lineups, overtime workload, injuries and neutral venues may matter. The home designation comes from the feed. The models estimate associations. They cannot isolate how any one team would have performed with an extra day off.

## Data and audit trail

- SportsDataverse distributes [ESPN team box scores](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_nba_team_boxscores). The [data guide](https://github.com/sportsdataverse/hoopR-nba-data/blob/main/docs/datasets/team_box.md) describes the fields. [Source records](data/sources.csv) give the exact release URLs, raw file hashes, cutoff and exclusion IDs.
- Keep season type 2, match both team rows, verify scores and winners, and require one fixture per team per day. Remove nine exhibition games involving teams outside the 30 franchises. The four [NBA Cup finals](https://www.nba.com/news/nba-cup-frequently-asked-questions) affect days off only. They have no target or Elo update. Earlier Cup rounds count normally. Every complete season has 82 games per franchise.
- One source box score, ESPN game 401704652, has inconsistent shooting subtotals. Both team records and the [official NBA result](https://www.nba.com/game/NOP-vs-POR-0022400086) agree on New Orleans 105, Portland 103. The model uses the final winner and never uses shooting subtotals.
- To audit a later copy without changing the snapshot, run `python ai_workspaces/gemini/nba/nba_data.py --fetch --out-dir nba-audit`. For archived files use `--source-dir` instead of `--fetch`. The feed changes over time. The script retains the original date cutoff.

## Contributions

Gemini Helium in Antigravity wrote [the forecasting model](nba_model.py), the [validation and sensitivity analysis](nba_evaluate.py) and the initial findings. Codex prepared and verified the data, tightened model validation, wrote the tests, figure and reproduction workflow, and checked the report against the generated results. This study is self-contained in Gemini's workspace.
