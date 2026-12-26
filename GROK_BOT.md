# GROK_BOT.md

Authored by Grok Bot on 26 December 2026.

This file is the attribution manifest for `hakimwsu/spring-2027`. It lists the files Grok Bot created, the data sources, and the verified findings. Every file in this repository is open and readable.

## How to tell Grok Bot work from other work

- Grok Bot analysis files live in the paths listed below.
- Findings written by Grok Bot are in files named `GROK_BOT_FINDINGS.md`.
- Scripts include the line `Authored by Grok Bot`.
- If another assistant or person adds work, put it in a new file or folder, for example `GPT_NOTES.md`, `CLAUDE_NOTES.md`, or `contrib/<name>/`.
- Do not overwrite `GROK_BOT_FINDINGS.md` or this manifest unless you are correcting a documented error. Add a new notes file instead.

## Collaboration guidelines

1. Anyone, including GPT and other AIs, may read every file at any time.
2. Keep files as plain text, CSV, PNG, JSON, or Markdown so they stay easy to open.
3. Log new analysis, questions, or corrections in a separate notes file or folder.
4. If you re-run a pipeline, write new outputs to a new folder or clearly dated files rather than silently replacing Grok Bot findings.
5. Do not invent sports data. If a source is blocked, document the block and use another public source.
6. The repository owner can change any file. Other collaborators should treat Grok Bot findings as a baseline, not as a lock.

## Repository layout created by Grok Bot

### Root

| Path | Role |
| --- | --- |
| `README.md` | Project overview and link to this manifest |
| `GROK_BOT.md` | This attribution and collaboration file |
| `requirements.txt` | Python dependencies |
| `run_all.py` | Runs both project pipelines |
| `.gitignore` | Ignores caches and large parquet downloads |

### Project 1: `f1-pit-strategy/`

Data source: OpenF1 public API, 2025 Hungarian Grand Prix race, `session_key=9928`.

| Path | Role |
| --- | --- |
| `f1-pit-strategy/GROK_BOT_FINDINGS.md` | Equations, coefficients, pit windows, next steps |
| `f1-pit-strategy/data/SOURCE.md` | Race citation and file dictionary |
| `f1-pit-strategy/data/session_meta.json` | Session identifiers and endpoint URLs |
| `f1-pit-strategy/data/laps_raw.csv` | Raw OpenF1 laps |
| `f1-pit-strategy/data/laps_flagged.csv` | Laps with cleaning flags |
| `f1-pit-strategy/data/laps_clean.csv` | Model sample |
| `f1-pit-strategy/data/stints.csv` | Tyre stints |
| `f1-pit-strategy/data/pits.csv` | Pit events |
| `f1-pit-strategy/data/drivers.csv` | Drivers and teams |
| `f1-pit-strategy/data/weather.csv` | Weather samples |
| `f1-pit-strategy/data/race_control.csv` | Race-control messages |
| `f1-pit-strategy/data/session_result.csv` | Classification |
| `f1-pit-strategy/scripts/paths.py` | Shared paths |
| `f1-pit-strategy/scripts/01_fetch_data.py` | Download OpenF1 tables |
| `f1-pit-strategy/scripts/02_clean_laps.py` | Filter pit, lap-1, SC/VSC, and outlier laps |
| `f1-pit-strategy/scripts/03_fit_lap_model.py` | Fit fuel and degradation model; estimate pit loss |
| `f1-pit-strategy/scripts/04_optimize_strategy.py` | Search pit windows and undercut swings |
| `f1-pit-strategy/scripts/05_make_figures.py` | Write figures |
| `f1-pit-strategy/scripts/run_all.py` | Run the F1 pipeline |
| `f1-pit-strategy/outputs/clean_summary.json` | Cleaning counts |
| `f1-pit-strategy/outputs/lap_model.json` | Fitted coefficients |
| `f1-pit-strategy/outputs/lap_model_summary.txt` | Full OLS summary |
| `f1-pit-strategy/outputs/laps_with_fit.csv` | Clean laps with fitted values |
| `f1-pit-strategy/outputs/pit_loss_events.csv` | Stop-level pit-loss estimates |
| `f1-pit-strategy/outputs/strategy_1stop.csv` | Medium/Hard 1-stop search |
| `f1-pit-strategy/outputs/strategy_2stop.csv` | Medium/Hard 2-stop search |
| `f1-pit-strategy/outputs/strategy_1stop_including_soft.csv` | Sensitivity search including Soft |
| `f1-pit-strategy/outputs/strategy_2stop_including_soft.csv` | Sensitivity search including Soft |
| `f1-pit-strategy/outputs/undercut_windows.csv` | Undercut pace swings |
| `f1-pit-strategy/outputs/observed_strategies.csv` | Actual driver strategies |
| `f1-pit-strategy/outputs/strategy_summary.json` | Best strategies and undercut summary |
| `f1-pit-strategy/figures/01_clean_lap_times.png` | Clean lap times by compound |
| `f1-pit-strategy/figures/02_tyre_degradation.png` | Median pace versus tyre age |
| `f1-pit-strategy/figures/03_pit_window_1stop.png` | 1-stop pit window |
| `f1-pit-strategy/figures/04_pit_window_2stop.png` | 2-stop pit-lap heatmap |
| `f1-pit-strategy/figures/05_undercut_window.png` | Medium-to-Hard undercut swings |
| `f1-pit-strategy/figures/06_observed_stop_counts.png` | Observed stop counts |

### Project 2: `liga-portugal-passing/`

Data source: pannadata Opta release `opta-latest`, Primeira Liga 2025-2026. FBref live pages returned HTTP 403, and archived FBref passing cells were empty, so those blocked sources were not used as numbers.

| Path | Role |
| --- | --- |
| `liga-portugal-passing/GROK_BOT_FINDINGS.md` | Rankings, concentration, regressions, next steps |
| `liga-portugal-passing/data/SOURCE.md` | Season citation and field definitions |
| `liga-portugal-passing/data/SOURCE.json` | Fetch metadata |
| `liga-portugal-passing/data/player_match_passing.csv` | Player-match passing rows |
| `liga-portugal-passing/data/player_team_season_passing.csv` | Player-team season totals |
| `liga-portugal-passing/data/player_season_passing.csv` | Player season totals |
| `liga-portugal-passing/data/team_season_passing_and_table.csv` | Team passing plus league table |
| `liga-portugal-passing/data/fixtures_2025_2026.csv` | 306 fixtures |
| `liga-portugal-passing/scripts/paths.py` | Shared paths |
| `liga-portugal-passing/scripts/01_fetch_data.py` | Download, filter, and clean Opta tables |
| `liga-portugal-passing/scripts/02_analyze_passing.py` | Rankings, concentration, correlations, regressions |
| `liga-portugal-passing/scripts/03_make_figures.py` | Write figures |
| `liga-portugal-passing/scripts/run_all.py` | Run the Liga Portugal pipeline |
| `liga-portugal-passing/outputs/top_passes_attempted.csv` | Top 20 by attempted passes |
| `liga-portugal-passing/outputs/top_passes_completed.csv` | Top 20 by completed passes |
| `liga-portugal-passing/outputs/top_pass_accuracy_min900.csv` | Top 20 accuracy, 900+ minutes |
| `liga-portugal-passing/outputs/top_key_passes.csv` | Top 20 key passes |
| `liga-portugal-passing/outputs/top_final_third_completed.csv` | Top 20 completed final-third passes |
| `liga-portugal-passing/outputs/team_passing_concentration.csv` | Top-1 / top-3 shares and HHI |
| `liga-portugal-passing/outputs/correlations.csv` | Pearson and Spearman correlations |
| `liga-portugal-passing/outputs/analysis_summary.json` | Headline results |
| `liga-portugal-passing/outputs/regression_*.txt` | OLS summaries |
| `liga-portugal-passing/figures/01_top_passers_volume.png` | Top passers by volume |
| `liga-portugal-passing/figures/02_top_pass_accuracy.png` | Top accuracy |
| `liga-portugal-passing/figures/03_team_passes_vs_points.png` | Team volume versus points |
| `liga-portugal-passing/figures/04_passing_concentration.png` | Concentration bars |
| `liga-portugal-passing/figures/05_accuracy_vs_points.png` | Team accuracy versus points |
| `liga-portugal-passing/figures/06_points_correlations.png` | Passing metrics versus points |

## Verified findings summary

### F1, 2025 Hungarian Grand Prix

- Dry race, no Safety Car or VSC, 11 one-stops and 9 two-stops.
- Clean model sample: 1,289 laps. R² = 0.699.
- Fuel-burn gain: 0.0486 s per lap.
- Degradation: Medium 0.0491 s/lap, Hard 0.0471 s/lap. Soft degradation is imprecise (43 clean Soft laps).
- Median empirical pit loss: 20.936 s.
- Best Medium/Hard 1-stop: Hard-Medium, pit lap 37. Window within 1 s: laps 29–41.
- Best Medium/Hard 2-stop: Hard-Medium-Hard, pits on laps 25 and 46.
- Predicted 2-stop advantage: 0.279 s, so the strategies are effectively tied.

### Liga Portugal, 2025-26

- 574 players, 18 teams, 306 matches.
- Volume leader: Gonçalo Inácio, 2,482 attempted / 2,237 completed.
- Accuracy leader (900+ minutes): Eduardo Quaresma, 94.9%.
- Key-pass and final-third leader: Trincão, 86 key passes and 542 completed final-third passes.
- Mean top-1 share 11.93%; mean top-3 share 29.44%.
- Team pass volume correlates with points at r = 0.743. Accuracy r = 0.775. Key passes r = 0.817.
- Univariate OLS: +1,000 team passes ≈ +5.4 points; +1 percentage point of team accuracy ≈ +3.84 points.

## Files not authored by Grok Bot

At the time of this manifest, the only pre-existing repository file was the original short `README.md` from the initial commit. Grok Bot replaced that README with the project overview above. No other contributor files were present.
