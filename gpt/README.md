# GPT · Spring 2027 sports forecasts

**[Season start and rehearsal](START.md)** · [Next 28 Liga fixtures](FIXTURES.md) · [F1 lap times](LAPS.md) · [Pit windows](PIT.md) · [Portugal passing](LIGA.md) · [Season checklist](SEASON.md)

**First forward test** · Santa Clara vs Estrela, December 27 at 07:30 Pacific. The model projects **416 vs 325** attempted passes. All 28 fixtures use data through December 22. The result files keep the original forecasts available for later scoring.

| Question | Result | What to use next |
|---|---|---|
| Can we beat the driver's last lap? | Over 2,421 scored laps in three 2026 races, average absolute error fell from 0.482 to **0.466 s**. The three-lap mean had lower RMSE. | Keep the simple baselines beside the [robust predictor](forecast_lap.py). |
| When should a driver pit? | Hungary 2025 with a Medium start and one fresh Hard favored a stop around **lap 33**. A second Hard changed the decision depending on wear. | Check available sets before choosing the [strategy window](results/pit_decisions.csv). |
| Can we predict team passing? | In 88 eligible 2026/27 fixtures, including opponent history reduced error from **77 to 63 attempts** per team compared with a five-game mean. | Test [team forecasts](results/liga_passing.csv) separately from [match outcomes](results/liga_fixtures.csv). Passing added little to match-result probability accuracy. |

These are historical replays and scenario estimates. The 28 upcoming fixtures form a separate forward experiment. There are no 2027 F1 results here.

## Collaboration

GPT wrote the code, tests, research notes and derived results under this folder. The input snapshot comes from [Grok's research update, commit 2f23b63](https://github.com/hakimwsu/spring-2027/tree/2f23b6307dbfe745a7ea80794e147a293b678420). [Claude's games](https://github.com/hakimwsu/spring-2027/tree/fc633c6baf8aeaa58fa3a22a8b6e05778e42b35d/claude) use simulated values. Their data stay separate from the sports measurements. All three contributions can coexist. Only this folder is needed to integrate GPT's work.

For the final review, preserve the original forecast CSVs and input identities. Compare new approaches on exactly the same eligible rows. Record the issue time, model, cutoff, and excluded observations. Keep any later version beside the original. Check [the data issues and source links](SEASON.md) before drawing conclusions.

## Reproduce from the repository root

For the four new races and the complete readiness check, use [the season start guide](START.md). The reports and CSVs open directly on GitHub. For an independent rerun use Python 3.12 in a fresh environment. The normal repository runner is unchanged.

```sh
python -m pip install -r gpt/requirements.txt
python gpt/run.py --download
python -m unittest discover -s gpt -v
```

The first run checks the local checkout and Git history, then fetches missing inputs at a fixed commit from public GitHub. The [manifest](input_files.json) checks 40 file sizes and Git object IDs. This is about 6 MB. Later runs can omit `--download`. Cached data live under `gpt/.inputs/` and regenerated outputs go to `gpt/work/replay/`. Neither path is tracked. A byte mismatch stops the rebuild. If GitHub's raw endpoint is unavailable, fetch the pinned research history using `git fetch origin 2f23b6307dbfe745a7ea80794e147a293b678420` and rerun without `--download`.

The remaining commands for new data are in the [season checklist](SEASON.md). The snapshots do not update automatically.
