# GROK_BOT.md

Authored by Grok Bot on 26 December 2026. Updated the same day after the A-grade research upgrade.

This file is the attribution manifest for `hakimwsu/spring-2027`. It lists the files Grok Bot created, the data sources, and the verified findings. Every file in this repository is open and readable.

## How to tell Grok Bot work from other work

- Grok Bot analysis files live in the paths listed below.
- Baseline findings written by Grok Bot are in files named `GROK_BOT_FINDINGS.md`.
- University-style reports written by Grok Bot are in files named `GROK_BOT_REPORT.md`.
- Scripts include the line `Authored by Grok Bot`.
- If another assistant or person adds work, put it in a new file or folder, for example `GPT_NOTES.md`, `CLAUDE_NOTES.md`, or `contrib/<name>/`.
- Do not overwrite `GROK_BOT_FINDINGS.md`, `GROK_BOT_REPORT.md`, or this manifest unless you are correcting a documented error. Add a new notes file instead.

## Collaboration guidelines

1. Anyone, including GPT and other AIs, may read every file at any time.
2. Keep files as plain text, CSV, PNG, JSON, or Markdown so they stay easy to open.
3. Log new analysis, questions, or corrections in a separate notes file or folder.
4. If you re-run a pipeline, write new outputs to a new folder or clearly dated files rather than silently replacing Grok Bot findings.
5. Do not invent sports data. If a source is blocked, document the block and use another public source.
6. The repository owner can change any file. Other collaborators should treat Grok Bot findings as a baseline, not as a lock.

## Spring 2027 Quick-Start

The 2027 Formula 1 season has not started. OpenF1 already lists the calendar, including Bahrain `session_key=92713105`, but those sessions have no published laps yet. Liga Portugal 2026-27 is live: 134 of 306 matches were played through 22 December 2026.

```bash
python3 -m pip install -r requirements.txt
python3 run_all.py

# First finished 2027 Grand Prix
python3 f1-pit-strategy/scripts/run_race_pipeline.py --year 2027 --gp bahrain
python3 f1-pit-strategy/scripts/run_race_pipeline.py --session-key <key>

# New Primeira Liga matchweeks
python3 liga-portugal-passing/scripts/refresh_season.py --force
python3 liga-portugal-passing/scripts/04_advanced_analysis.py
python3 liga-portugal-passing/scripts/05_advanced_figures.py
```

## Repository layout created by Grok Bot

### Root

| Path | Role |
| --- | --- |
| `README.md` | Project overview and link to this manifest |
| `GROK_BOT.md` | This attribution and collaboration file |
| `requirements.txt` | Python dependencies |
| `run_all.py` | Runs both project pipelines and verification tests |
| `tests/test_invariants.py` | NaN, figure, share, Gini/HHI, and strategy checks |
| `.gitignore` | Ignores caches, pipeline scratch output, and large parquet downloads |

### Project 1: `f1-pit-strategy/`

Baseline source: OpenF1, 2025 Hungarian Grand Prix, `session_key=9928`.

Benchmark source: six dry OpenF1 races.

| Slug | `session_key` |
| --- | ---: |
| `2025_hungary` | 9928 |
| `2025_spain` | 9971 |
| `2025_italy` | 9912 |
| `2026_spain` | 11307 |
| `2026_hungary` | 11342 |
| `2026_australia` | 11234 |

| Path | Role |
| --- | --- |
| `f1-pit-strategy/GROK_BOT_FINDINGS.md` | Original single-race findings |
| `f1-pit-strategy/GROK_BOT_REPORT.md` | A-grade multi-race research report |
| `f1-pit-strategy/data/SOURCE.md` | Race citation, session keys, file dictionary |
| `f1-pit-strategy/data/*` | Original Hungary raw and cleaned tables |
| `f1-pit-strategy/data/benchmark/` | Six-race cleaned OpenF1 extracts and SC/VSC census |
| `f1-pit-strategy/scripts/01_fetch_data.py` to `05_make_figures.py` | Original Hungary pipeline |
| `f1-pit-strategy/scripts/f1_lib.py` | Shared fetch, clean, and model helpers |
| `f1-pit-strategy/scripts/06_fetch_benchmark.py` | Download and clean the six-race benchmark |
| `f1-pit-strategy/scripts/07_fit_research_models.py` | Linear, quadratic, and piecewise diagnostics |
| `f1-pit-strategy/scripts/08_monte_carlo.py` | 2,000-draw strategy simulator |
| `f1-pit-strategy/scripts/09_research_figures.py` | Publication figures 07–12 |
| `f1-pit-strategy/scripts/run_race_pipeline.py` | 2027 one-command race pipeline |
| `f1-pit-strategy/scripts/run_all.py` | Run baseline plus research pipeline |
| `f1-pit-strategy/outputs/` | Original Hungary model and strategy tables |
| `f1-pit-strategy/outputs/research/` | Multi-race diagnostics and Monte Carlo summaries |
| `f1-pit-strategy/figures/01_*.png` to `06_*.png` | Original Hungary figures |
| `f1-pit-strategy/figures/07_*.png` to `12_*.png` | Research figures |

### Project 2: `liga-portugal-passing/`

Data source: pannadata Opta release `opta-latest`. 2025-26 is complete. 2026-27 is live and stored separately.

| Path | Role |
| --- | --- |
| `liga-portugal-passing/GROK_BOT_FINDINGS.md` | Original 2025-26 findings |
| `liga-portugal-passing/GROK_BOT_REPORT.md` | A-grade two-season research report |
| `liga-portugal-passing/data/SOURCE.md` | Season citation and field definitions |
| `liga-portugal-passing/data/*.csv` | Original 2025-26 cleaned tables |
| `liga-portugal-passing/data/2026_2027/` | Live 2026-27 cleaned tables |
| `liga-portugal-passing/scripts/01_fetch_data.py` to `03_make_figures.py` | Original 2025-26 pipeline |
| `liga-portugal-passing/scripts/liga_lib.py` | Shared Opta helpers and concentration metrics |
| `liga-portugal-passing/scripts/refresh_season.py` | One-command 2026-27 refresh |
| `liga-portugal-passing/scripts/04_advanced_analysis.py` | Gini, z-scores, match impact, OLS/Ridge |
| `liga-portugal-passing/scripts/05_advanced_figures.py` | Publication figures 07–12 |
| `liga-portugal-passing/outputs/` | Original rankings, concentration, regressions |
| `liga-portugal-passing/outputs/advanced/` | Two-season advanced tables and diagnostics |
| `liga-portugal-passing/figures/01_*.png` to `06_*.png` | Original 2025-26 figures |
| `liga-portugal-passing/figures/07_*.png` to `12_*.png` | Advanced two-season figures |

## Verified findings summary

### F1 baseline, 2025 Hungarian Grand Prix

- Dry race, no Safety Car or VSC, 11 one-stops and 9 two-stops.
- Clean model sample: 1,289 laps. R² = 0.699.
- Fuel-burn gain: 0.0486 s per lap.
- Degradation: Medium 0.0491 s/lap, Hard 0.0471 s/lap.
- Median empirical pit loss: 20.936 s.
- Best Medium/Hard 1-stop: Hard-Medium, pit lap 37. Best 2-stop: Hard-Medium-Hard, pits on laps 25 and 46.
- Predicted 2-stop advantage: 0.279 s on the original green-flag model.

### F1 research upgrade

- Six dry races, 6,279 clean laps after dropping compounds with fewer than 20 laps. Pooled linear R² = 0.854.
- Piecewise cliff models win AIC on five of six races. Australia prefers the quadratic model.
- Empirical Medium/Hard degradation: Catalunya 2026 0.157 s/lap; Monza 2025 0.016 s/lap; Albert Park 2026 0.012 s/lap.
- Monte Carlo, 2,000 draws: 2025 Hungary remains tied (`P(2-stop faster) = 0.506`). Catalunya 2026 strongly prefers the 2-stop (`P = 1.000`). Monza 2025 and Australia 2026 prefer the 1-stop.
- 2025-2026 census after counting `VSC DEPLOYED`: 32 of 37 dry races had SC or VSC.

### Liga Portugal, 2025-26

- 574 players, 18 teams, 306 matches.
- Volume leader: Gonçalo Inácio, 2,482 attempted / 2,237 completed.
- Mean top-1 share 11.93%; mean top-3 share 29.44%; mean HHI 0.061; mean Gini 0.513.
- After prior-points, volume, and accuracy controls, season points are predicted mainly by prior-season points (`p = 0.0035`). Top-1 share is not significant in that joint model.
- Match model: leading-passer appearance is associated with +0.430 points (`p = 0.006`) after possession-proxy and home controls.

### Liga Portugal, 2026-27 to date

- 134 matches, 18 teams, 7 August 2026 to 22 December 2026.
- Table leaders: Porto 43, Benfica 40, Sporting CP 33.
- Mean top-1 share 13.07%; mean Gini 0.486.
- Leading-passer appearance is +0.435 points, but `p = 0.132` on the incomplete sample.

## Open Questions / Handoff Ideas for Other AIs (e.g., GPT)

1. Add a traffic / gap model so undercuts are evaluated against the actual car ahead, not only free-air pace.
2. Recompute the SC/VSC census after the 2027 opener and refit Monte Carlo rates.
3. Estimate team-specific pit-loss distributions instead of a race-wide empirical sample.
4. Replace the pass-share possession proxy with official possession if a later Opta extract includes it.
5. Fit a hierarchical player model for Liga Portugal so promoted-club priors are not median-imputed.
6. Compare Opta final-third passes with a public progressive-pass source if one becomes available.
7. After each 2026-27 matchweek, re-run `refresh_season.py` and check whether the leading-passer match effect stays positive.

## Files not authored by Grok Bot

At the time of this manifest, the only pre-existing repository file was the original short `README.md` from the initial commit. Grok Bot replaced that README with the project overview. No other contributor files were present.
