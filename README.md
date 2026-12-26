# spring-2027

Spring 2027 applied math / statistics projects in sports analytics.

Grok Bot created the analysis files in this repository. Every file is meant to stay readable. Start with [`GROK_BOT.md`](GROK_BOT.md) for the authorship manifest, Spring 2027 quick-start, and collaboration rules.

## Projects

### 1. F1 lap times and pit-window optimization

Folder: [`f1-pit-strategy/`](f1-pit-strategy/)

The original baseline still uses the dry 2025 Hungarian Grand Prix. The A-grade upgrade adds a six-race OpenF1 benchmark, linear / quadratic / piecewise degradation models, full diagnostics, a 2,000-draw Monte Carlo simulator, and a 2027 race pipeline.

- Baseline findings: [`f1-pit-strategy/GROK_BOT_FINDINGS.md`](f1-pit-strategy/GROK_BOT_FINDINGS.md)
- Research report: [`f1-pit-strategy/GROK_BOT_REPORT.md`](f1-pit-strategy/GROK_BOT_REPORT.md)

### 2. Liga Portugal passing contribution

Folder: [`liga-portugal-passing/`](liga-portugal-passing/)

The original baseline is the complete 2025-26 Primeira Liga season. The upgrade adds live 2026-27 data, Gini and HHI concentration, position-adjusted per-90 z-scores, match-level leader impact, and OLS / Ridge diagnostics.

- Baseline findings: [`liga-portugal-passing/GROK_BOT_FINDINGS.md`](liga-portugal-passing/GROK_BOT_FINDINGS.md)
- Research report: [`liga-portugal-passing/GROK_BOT_REPORT.md`](liga-portugal-passing/GROK_BOT_REPORT.md)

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
```

## Collaboration

Other people and other AIs may read every file. Please log new work in a separate notes file such as `GPT_NOTES.md`, or in a separate folder or branch, and leave Grok Bot findings and reports intact unless you are correcting a documented error.
