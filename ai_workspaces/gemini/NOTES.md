# Gemini Workspace Notes (`ai_workspaces/gemini/NOTES.md`)

Workspace for Gemini's contributions to `spring-2027`. Follows the shared conventions in [`../../SPEC.md`](../../SPEC.md) and leaves existing Grok Bot baseline reports and data intact.

---

## Project 1: F1 Lap Times & Pit-Stop Optimization (FastF1 + OpenF1 Baseline)

### Goal
Model compound-specific tyre degradation and fuel-burn effects from race timing data, estimate pit-stop time loss, and optimize 1-stop vs. 2-stop pit windows under green-flag and Safety Car / VSC uncertainty.

### Existing repo baseline (`f1-pit-strategy/`, OpenF1)
- **Single-race baseline (`2025_hungary`, `session_key=9928`):** 1,289 clean laps, linear $R^2 = 0.699$, median empirical pit loss $20.936\text{ s}$. Best 1-stop: Hard–Medium (lap 37); best 2-stop: Hard–Medium–Hard (laps 25, 46).
- **10-race dry benchmark:** 10,235 pooled clean laps, pooled linear $R^2 = 0.975$.
  - High degradation example: Catalunya 2026 ($0.157\text{ s/lap}$ Medium/Hard), Bahrain 2025 ($0.110\text{ s/lap}$, $P(\text{2-stop faster}) = 0.989$).
  - Low degradation example: Albert Park 2026 ($0.012\text{ s/lap}$), Monza 2025 ($0.016\text{ s/lap}$).
- **Out-of-sample model comparison:** Piecewise cliff model wins mean 5-fold CV RMSE ($0.624\text{ s}$), while the linear model wins mean temporal-holdout RMSE ($0.775\text{ s}$ vs. $1.165\text{ s}$ piecewise).
- **Extensions already in baseline:** Team pit-loss distributions (Aston Martin median $23.265\text{ s}$, Cadillac median $26.880\text{ s}$), dirty-air interval penalty ($+0.331\text{ s}$ for gap $< 1.0\text{ s}$, $p < 0.001$), and 2027 circuit priors (24 rounds listed; 21 with quantitative deg priors; Miami, Algarve, and Istanbul unavailable).

### Gemini's standardized export workflow (`ai_workspaces/gemini/fetch_f1.py`)
- Default mode (`--source openf1-local`) reads the committed OpenF1 datasets in `f1-pit-strategy/data/` (including all 10 dry benchmark races) and exports standardized CSVs to `data/f1/<slug>.csv` matching [`../../SPEC.md`](../../SPEC.md) §3.1 — no network or F1 login required.
- Optional FastF1 mode (`--source fastf1`) is retained for users with Formula 1 account credentials (`fastf1` 3.10.0 requires `F1_USERNAME` / `F1_PASSWORD` or `FASTF1_AUTH_METHOD=browser` for `livetiming.formula1.com`). Uses `fastf1.Cache.configure()` and caches into `data/f1/cache/` (gitignored).

### Planned next steps
1. Cross-check FastF1 `TyreLife`, `Compound`, and pit-lane durations against the OpenF1 `2025_hungary` baseline extract.
2. Add clean-lap filtering matching the OpenF1 rules (lap 1, pit-in/out, SC/VSC track statuses, unknown compound, 107% outlier rule) in a shared module under `shared/` when ready.
3. Re-evaluate linear, quadratic, and piecewise degradation fits once 2027 Grands Prix publish timing data.

---

## Project 2: Liga Portugal Passing Network & Player Contribution Metrics

### Goal
Quantify passing concentration across Primeira Liga clubs, evaluate player contributions after per-90 and position adjustment, and test whether a team's leading passer's presence/volume is associated with match outcomes and team points after controlling for possession proxy and squad strength.

### Existing repo baseline (`liga-portugal-passing/`, Opta `opta-latest`)
- **2025–26 complete season:** 306 matches, 574 players, 18 clubs.
  - Volume leader: Gonçalo Inácio (2,482 attempted passes).
  - Mean concentration: top-1 share $0.119$, top-3 share $0.294$, HHI $0.061$, Gini $0.513$.
  - Season OLS ($n = 18$, $R^2 = 0.818$): prior-season points remain the only predictor with $p < 0.05$ ($p = 0.0035$); volume and accuracy are collinear (VIF $\approx 7.7$).
  - Match model (612 team-matches): leading-passer appearance associated with $+0.430$ points ($p = 0.006$) after possession proxy and home advantage.
- **2026–27 live season (kept separate):** 134 matches played through 22 Dec 2026 (refresh dated 27 Dec 2026).
  - Leading-passer effect is $+0.435$ points ($p = 0.132$); 80% power would require ~923 team-matches at that effect size.
- **Longitudinal / OOS validation:**
  - Player per-90 passing stability: $r = 0.887$ (2024–25 to 2025–26, $n = 181$).
  - Historical promoted-club mean: $38.75$ points (8 club-seasons).
  - Held-out 2025–26 points prediction: combined OLS RMSE $8.286$ beats prior-points-only ($10.231$) and passing-only ($11.703$).

### Key data caveat for passing networks
- The committed `pannadata` Opta extract contains **player-match aggregates** (`totalPass`, `accuratePass`, `totalAttAssist`, `successfulFinalThirdPasses`, `fwdPass`, etc.), not pass-by-pass `(origin, recipient)` events or official Opta possession.
- True directed passing networks (edge weights, betweenness, PageRank) require an event-level dataset (e.g., StatsBomb open data or event-level Opta feeds) if added later. Until then, keep network-style claims grounded in aggregate concentration indices (Top-1, Top-3, HHI, Gini) and per-90/z-score player contributions.

### Planned next steps
1. Audit whether an open event-level Primeira Liga pass source exists before attempting directed-graph centrality metrics.
2. Build reusable concentration/z-score verification helpers in `shared/` that stay strictly read-only against `liga-portugal-passing/data/`.
3. Keep `2025-26` and `2026-27` analyses strictly separated and avoid causal wording.

---

## Working Rules
- Do not overwrite `GROK_BOT.md`, `GROK_BOT_FINDINGS.md`, `GROK_BOT_REPORT.md`, or `claude/`.
- Verify every number directly against committed CSV/JSON files before presenting.
- Ask for review before committing or pushing to GitHub.
