# spring-2027

Spring 2027 applied math / statistics projects in sports analytics.

Grok Bot created the analysis files in this repository. Every file is meant to stay readable. Start with [`GROK_BOT.md`](GROK_BOT.md) for the authorship manifest, Spring 2027 quick-start, and collaboration rules. ChatGPT finalization notes are in [`HANDOFF_FOR_CHATGPT.md`](HANDOFF_FOR_CHATGPT.md). Citations are in [`REFERENCES.bib`](REFERENCES.bib). The slide outline is [`PRESENTATION_OUTLINE.md`](PRESENTATION_OUTLINE.md).

## Projects

### 1. F1 lap times and pit-window optimization

Folder: [`f1-pit-strategy/`](f1-pit-strategy/)

The original baseline still uses the dry 2025 Hungarian Grand Prix. The research upgrade adds a ten-race OpenF1 benchmark, including Bahrain 2025, degradation-model diagnostics, Monte Carlo strategy simulation, team pit-loss distributions, dirty-air interval models, and a 2027 circuit-prior table.

- Baseline findings: [`f1-pit-strategy/GROK_BOT_FINDINGS.md`](f1-pit-strategy/GROK_BOT_FINDINGS.md)
- Research report: [`f1-pit-strategy/GROK_BOT_REPORT.md`](f1-pit-strategy/GROK_BOT_REPORT.md)

### Course baselines: MATH 448, 453, and 464

Folders: [`math448-numerical-analysis/`](math448-numerical-analysis/), [`math453-graph-theory/`](math453-graph-theory/), [`math464-linear-optimization/`](math464-linear-optimization/)

These are the Spring 2027 math-course baselines: MATH 448 on NBA score progressions, MATH 453 on men's NCAA Division I basketball graphs, and MATH 464 on Liga Portugal linear ratings. Start with [`FUTURE_GAMES_PROTOCOL.md`](FUTURE_GAMES_PROTOCOL.md) before appending later games.

```bash
python3 scripts/run_math_baselines.py
```

### 2. Liga Portugal passing contribution

Folder: [`liga-portugal-passing/`](liga-portugal-passing/)

The original baseline is the complete 2025-26 Primeira Liga season. The upgrade adds live 2026-27 data, historical 2022-25 extracts, concentration and style models, empirical-Bayes promoted-club priors, and a matchweek power tracker.

- Baseline findings: [`liga-portugal-passing/GROK_BOT_FINDINGS.md`](liga-portugal-passing/GROK_BOT_FINDINGS.md)
- Research report: [`liga-portugal-passing/GROK_BOT_REPORT.md`](liga-portugal-passing/GROK_BOT_REPORT.md)
- Matchweek tracker: [`liga-portugal-passing/MATCHWEEK_TRACKER.md`](liga-portugal-passing/MATCHWEEK_TRACKER.md)

## Reproduce

```bash
python3 -m pip install -r requirements.txt
python3 run_all.py
```

Each project also has its own `scripts/run_all.py`. Verification tests live in `tests/test_invariants.py`.

## Spring 2027 quick-start

```bash
# After a 2027 Grand Prix finishes
python3 f1-pit-strategy/scripts/run_race_pipeline.py --year 2027 --gp bahrain

# After new Liga Portugal matchweeks
python3 liga-portugal-passing/scripts/refresh_season.py --force
python3 liga-portugal-passing/scripts/04_advanced_analysis.py
python3 liga-portugal-passing/scripts/06_multiseason_maxout.py
```

## Collaboration

Other people and other AIs may read every file. Claude's work lives only under `claude/` and is not analysis data. Please log new work in a separate notes file such as `GPT_NOTES.md`, or in a separate folder or branch, and leave Grok Bot findings and reports intact unless you are correcting a documented error.
