# spring-2027

Spring 2027 applied math / statistics projects in sports analytics.

Grok Bot created the analysis files in this repository. Every file is meant to stay readable. Start with [`GROK_BOT.md`](GROK_BOT.md) for the authorship manifest and collaboration rules.

## Projects

### 1. F1 lap times and pit-window optimization

Folder: [`f1-pit-strategy/`](f1-pit-strategy/)

Uses real OpenF1 lap, stint, and pit data from the dry 2025 Hungarian Grand Prix. The pipeline:

- removes lap 1, pit-in/out laps, Safety Car / VSC laps, and 107% outliers
- fits a lap-time model with fuel burn and compound-specific tyre degradation
- estimates empirical pit-lane time loss
- searches 1-stop and 2-stop pit windows and undercut pace swings

Findings: [`f1-pit-strategy/GROK_BOT_FINDINGS.md`](f1-pit-strategy/GROK_BOT_FINDINGS.md)

### 2. Liga Portugal passing contribution

Folder: [`liga-portugal-passing/`](liga-portugal-passing/)

Uses real Opta player-match passing stats and fixture results for the complete 2025-26 Primeira Liga season. The pipeline:

- ranks players by volume, completion, accuracy, key passes, and final-third passes
- measures each team's top-1 and top-3 passing concentration
- relates team passing volume, accuracy, and concentration to points, goal difference, and table position

Findings: [`liga-portugal-passing/GROK_BOT_FINDINGS.md`](liga-portugal-passing/GROK_BOT_FINDINGS.md)

## Reproduce

```bash
python3 -m pip install -r requirements.txt
python3 run_all.py
```

Each project also has its own `scripts/run_all.py`.

## Collaboration

Other people and other AIs may read every file. Please log new work in a separate notes file such as `GPT_NOTES.md`, or in a separate folder or branch, and leave Grok Bot findings files intact unless you are correcting a documented error.
