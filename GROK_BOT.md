# GROK_BOT.md

Authored by Grok Bot on 26 December 2026. Updated 27 December 2026 after the pre-season max-out.

This file is the attribution manifest for `hakimwsu/spring-2027`. It lists the files Grok Bot created, the data sources, and the verified findings. Every file in this repository is open and readable.

## How to tell Grok Bot work from other work

- Grok Bot analysis files live in the paths listed below.
- Baseline findings written by Grok Bot are in files named `GROK_BOT_FINDINGS.md`.
- University-style reports written by Grok Bot are in files named `GROK_BOT_REPORT.md`.
- Scripts include the line `Authored by Grok Bot`.
- Claude's work lives only under `claude/`. Claude noted that the HTML games use invented numbers and must not be used as analysis data.
- ChatGPT finalization notes belong in `HANDOFF_FOR_CHATGPT.md` for reading, and any new ChatGPT writing should go in `GPT_NOTES.md` or `contrib/chatgpt/`.
- Do not overwrite `GROK_BOT_FINDINGS.md`, `GROK_BOT_REPORT.md`, or this manifest unless you are correcting a documented error. Add a new notes file instead.

## Collaboration guidelines

1. Anyone, including GPT, Claude, and other AIs, may read every file at any time.
2. Keep files as plain text, CSV, PNG, JSON, HTML, or Markdown so they stay easy to open.
3. Stay in your lane: Grok Bot analysis stays in the two project folders; Claude stays in `claude/`; ChatGPT polish goes in a new notes file.
4. If you re-run a pipeline, write new outputs to a new folder or clearly dated files rather than silently replacing Grok Bot findings.
5. Do not invent sports data. If a source is blocked, document the block and use another public source.
6. The repository owner can change any file. Other collaborators should treat Grok Bot findings as a baseline, not as a lock.

## Spring 2027 Quick-Start

The 2027 Formula 1 season has not started. OpenF1 lists 24 rounds, including Bahrain `session_key=92713105`, but those sessions have no published laps yet. Liga Portugal 2026-27 is live: a 27 December 2026 refresh still showed 134 of 306 matches through 22 December 2026. The live Liga analysis is purely observational: it records real-time Opta match data as games are played, without interrupting actual play, and builds incrementally on the historical 2022-26 baseline and the in-progress 2026-27 extract after each finished matchweek. Pre-match and frozen forecasts stay separate from post-match refreshes.

```bash
python3 -m pip install -r requirements.txt
python3 run_all.py

# First finished 2027 Grand Prix
python3 f1-pit-strategy/scripts/run_race_pipeline.py --year 2027 --gp bahrain
python3 f1-pit-strategy/scripts/run_race_pipeline.py --session-key <key>

# New Primeira Liga matchweeks
python3 liga-portugal-passing/scripts/refresh_season.py --force
python3 liga-portugal-passing/scripts/04_advanced_analysis.py
python3 liga-portugal-passing/scripts/06_multiseason_maxout.py
```

## Repository layout created by Grok Bot

### Root

| Path | Role |
| --- | --- |
| `README.md` | Project overview and link to this manifest |
| `GROK_BOT.md` | This attribution and collaboration file |
| `HANDOFF_FOR_CHATGPT.md` | Finalization guide for ChatGPT |
| `REFERENCES.bib` | Verified data-source and method citations |
| `PRESENTATION_OUTLINE.md` | Slide-by-slide outline with figure paths |
| `requirements.txt` | Python dependencies |
| `run_all.py` | Runs both project pipelines and verification tests |
| `tests/test_invariants.py` | Baseline, benchmark, concentration, power, and prior checks |
| `.gitignore` | Ignores caches, pipeline scratch output, and large parquet downloads |

### Project 1: `f1-pit-strategy/`

Baseline source: OpenF1, 2025 Hungarian Grand Prix, `session_key=9928`.

Benchmark source: ten dry OpenF1 races.

| Slug | `session_key` |
| --- | ---: |
| `2025_hungary` | 9928 |
| `2025_spain` | 9971 |
| `2025_italy` | 9912 |
| `2026_spain` | 11307 |
| `2026_hungary` | 11342 |
| `2026_australia` | 11234 |
| `2025_bahrain` | 10014 |
| `2025_japan` | 10006 |
| `2026_qatar` | 11428 |
| `2026_abudhabi` | 11436 |

| Path | Role |
| --- | --- |
| `f1-pit-strategy/GROK_BOT_FINDINGS.md` | Original single-race findings |
| `f1-pit-strategy/GROK_BOT_REPORT.md` | Multi-race research report and 2027 priors |
| `f1-pit-strategy/data/SOURCE.md` | Race citation, session keys, file dictionary |
| `f1-pit-strategy/data/*` | Original Hungary raw and cleaned tables |
| `f1-pit-strategy/data/benchmark/` | Ten-race cleaned extracts, intervals, SC/VSC census |
| `f1-pit-strategy/data/priors/circuit_priors_2027.csv` | 2027 calendar mapped to deg and SC/VSC priors |
| `f1-pit-strategy/scripts/01_fetch_data.py` to `05_make_figures.py` | Original Hungary pipeline |
| `f1-pit-strategy/scripts/f1_lib.py` | Shared fetch, clean, and model helpers |
| `f1-pit-strategy/scripts/06_fetch_benchmark.py` | Download and clean the benchmark |
| `f1-pit-strategy/scripts/07_fit_research_models.py` | Linear, quadratic, and piecewise diagnostics |
| `f1-pit-strategy/scripts/08_monte_carlo.py` | 2,000-draw strategy simulator |
| `f1-pit-strategy/scripts/09_research_figures.py` | Publication figures 07–12 |
| `f1-pit-strategy/scripts/10_preseason_maxout.py` | Team pits, dirty air, traffic undercuts, 2027 priors |
| `f1-pit-strategy/scripts/11_oos_validation.py` | Cross-validated and temporal holdout RMSE/MAE |
| `f1-pit-strategy/outputs/research/oos_validation.csv` | Out-of-sample model comparison |
| `f1-pit-strategy/scripts/run_race_pipeline.py` | 2027 one-command race pipeline |
| `f1-pit-strategy/outputs/research/` | Diagnostics, Monte Carlo, team pits, dirty air |
| `f1-pit-strategy/figures/01_*.png` to `15_*.png` | Baseline and research figures |

### Project 2: `liga-portugal-passing/`

Data source: pannadata Opta release `opta-latest`. 2025-26 is complete. 2026-27 is live and analysed from purely observational match data as games are played, without interrupting actual play. 2022-23 through 2024-25 are historical. After each finished 2026-27 matchweek, the live extract is refreshed incrementally on top of that historical baseline, with pre-match and frozen forecasts kept separate from post-match refreshes.

| Path | Role |
| --- | --- |
| `liga-portugal-passing/GROK_BOT_FINDINGS.md` | Original 2025-26 findings |
| `liga-portugal-passing/GROK_BOT_REPORT.md` | Two-season plus longitudinal research report |
| `liga-portugal-passing/MATCHWEEK_TRACKER.md` | 2026-27 round tracker and power note |
| `liga-portugal-passing/data/*.csv` | Original 2025-26 cleaned tables |
| `liga-portugal-passing/data/2026_2027/` | Live 2026-27 cleaned tables |
| `liga-portugal-passing/data/historical/` | 2022-23, 2023-24, 2024-25 extracts |
| `liga-portugal-passing/scripts/refresh_season.py` | One-command 2026-27 refresh |
| `liga-portugal-passing/scripts/04_advanced_analysis.py` | Gini, z-scores, match impact, OLS/Ridge |
| `liga-portugal-passing/scripts/06_multiseason_maxout.py` | Panel, style, empirical Bayes, power |
| `liga-portugal-passing/scripts/07_oos_validation.py` | Predict 2025-26 points from earlier seasons |
| `liga-portugal-passing/outputs/advanced/oos_points_validation.csv` | Held-out RMSE and MAE for points models |
| `liga-portugal-passing/outputs/advanced/` | Advanced tables, style models, tracker CSV |
| `liga-portugal-passing/figures/01_*.png` to `13_*.png` | Baseline and advanced figures |

## Verified findings summary

### F1 baseline, 2025 Hungarian Grand Prix

- Clean model sample: 1,289 laps. R² = 0.699.
- Median empirical pit loss: 20.936 s.
- Best Medium/Hard 1-stop: Hard-Medium, pit lap 37. Best 2-stop: Hard-Medium-Hard, pits on laps 25 and 46.

### F1 research upgrade

- Ten dry races, 10,235 pooled clean laps, pooled linear R² = 0.975.
- Bahrain 2025: 972 clean laps, mean Medium/Hard deg 0.110 s/lap, `P(2-stop faster) = 0.989`.
- Dirty-air penalty for gap `< 1.0 s`: 0.331 s (`p < 0.001`).
- Team pit-loss medians: Aston Martin 23.265 s, Cadillac 26.880 s.
- On Hungary 2025, Cadillac pit draws cut `P(2-stop faster)` from 0.479 to 0.095.
- 2027 calendar: 24 rounds; 21 circuits have a quantitative degradation prior. Miami, Algarve, and Istanbul do not.
- Out-of-sample: piecewise wins mean 5-fold CV RMSE (0.624 s); linear wins mean temporal-holdout RMSE (0.775 s).

### Liga Portugal

- 2025-26: 574 players, 18 teams, 306 matches. Gonçalo Inácio 2,482 attempts. Mean Gini 0.513.
- 2025-26 match model: leading-passer appearance +0.430 points, `p = 0.006`.
- 2026-27 refresh on 27 December 2026: still 134 matches through 22 December 2026.
- 2026-27 leading-passer effect +0.435 points, `p = 0.132`. 80% power needs 923 team-matches.
- Player per-90 volume stability: r = 0.887 from 2024-25 to 2025-26.
- Historical promoted-club mean: 38.75 points across 8 club-seasons.
- Out-of-sample 2025-26 points: combined OLS RMSE 8.286 beats prior-points RMSE 10.231 and passing-only RMSE 11.703.

## Open Questions / Handoff Ideas for Other AIs (e.g., GPT)

1. Grade the 2027 circuit priors after each finished Grand Prix.
2. Recompute SC/VSC rates after the 2027 opener.
3. Add official possession if a later Opta extract includes it.
4. Keep ChatGPT writing in `GPT_NOTES.md` and leave Claude inside `claude/`.
5. Do not pool 2026-27 with 2025-26 until the live season is complete.

## Files not authored by Grok Bot

The original short `README.md` from the initial commit was replaced by Grok Bot. Claude later added `claude/CLAUDE_NOTES.md` and three HTML games under `claude/games/` on branch `claude/games`. Those files are not part of this analysis branch.
