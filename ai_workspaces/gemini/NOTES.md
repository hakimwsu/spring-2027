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
1. Cross-check FastF1 `TyreLife`, `Compound`, and pit-lane durations against the OpenF1 `2025_hungary` baseline extract if F1TV credentials are added later.
2. Extend `ai_workspaces/gemini/f1_pit_opt.py` across the remaining 9 benchmark races in `data/f1/` and add Monte Carlo pit-loss / SC-VSC simulation draws.
3. Re-evaluate linear, quadratic, and piecewise degradation fits once 2027 Grands Prix publish timing data.

### Completed analysis: 2025 Hungarian GP pit-stop optimization (`f1_pit_opt.py`)
- Input: `data/f1/2025_hungary.csv` (`keep_for_model == True`, 1,289 clean laps, 70-lap race).
- Linear OLS with driver fixed effects: $R^2 = 0.699$ (Adj. $R^2 = 0.693$), RMSE = `0.679 s`, fuel-burn gain = `0.0486 s/lap` ($\gamma = -0.0486$).
  - `SOFT` ($n=43$): $+0.0357 \pm 0.0262\text{ s/lap}$ ($p = 0.173$)
  - `MEDIUM` ($n=522$): $+0.0491 \pm 0.0035\text{ s/lap}$ ($p = 3.86 \times 10^{-41}$)
  - `HARD` ($n=724$): $+0.0471 \pm 0.0028\text{ s/lap}$ ($p = 4.02 \times 10^{-56}$)
- Pit-window optimization (median empirical pit loss `20.936 s`, min stint 8 laps, `MEDIUM`/`HARD`):
  - Best 1-stop: `MEDIUM-HARD` lap `33` (`5,788.85 s`; window $\le +0.5\text{ s}$: laps `30–36`; symmetric exact tie with `HARD-MEDIUM` lap `37`).
  - Best 2-stop: `HARD-MEDIUM-HARD` laps `25/46` (`5,788.57 s`; $\le +0.5\text{ s}$: p1 `21–28`, p2 `42–49`; beats 1-stop by `-0.279 s`).
- Actual vs. optimal (field-mean pace, `20.936 s` median pit loss):
  - `NOR` actual (`MEDIUM-HARD`, lap `31`, empirical loss `23.710 s`): `5,789.06 s` (`+0.49 s` vs. best overall).
  - `VER` actual (`MEDIUM-HARD-HARD`, laps `17/48`, empirical losses `20.936 / 18.583 s`): `5,790.13 s` (`+1.56 s` vs. best overall).
- Outputs: `ai_workspaces/gemini/outputs/` (`hungary_2025_degradation_params.csv`, `hungary_2025_strategy_grid.csv`, `hungary_2025_comparison.csv`, `01_degradation_curves.png`, `02_pit_window_optimization.png`, `03_strategy_comparison.png`).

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

### Completed analysis: passing concentration & leader-absence (`liga_network.py`)
Exact aggregate metrics (no invented directed pass edges); `2025-26` and `2026-27` kept strictly separate. Outputs live in `ai_workspaces/gemini/outputs/liga_portugal/` (6 CSVs + 3 PNGs per season).

- **`2025-26` (Complete baseline — 306 matches, 612 team-matches, 356 players ≥ 450 min):**
  - League mean concentration: Top-1 `0.119`, Top-3 `0.294`, HHI `0.0614`, eff. passers (`1/HHI`) `16.65`, Gini `0.513`, Shannon entropy `3.000 nats`.
  - Extremes: highest HHI Famalicão (`0.0773`, eff. `12.94`, J. de Haas `14.6%`); lowest HHI AVS (`0.0420`, eff. `23.79`).
  - Top composite position-adjusted z-scores: R. Guitane (`2.63`), João Moutinho (`2.01`), Pau Víctor (`1.94`), Daniel Bragança (`1.85`), Pepê (`1.84`).
  - Largest team shares & LOO impact: J. Bednarek (Porto `15.7%`, $\Delta\text{HHI} = -0.0050$), J. Holsgrove (Estoril `15.6%`, $\Delta\text{HHI} = -0.0046$), José Fontán (Arouca `13.5%`, $\Delta\text{Top-1} = -0.0317$).
  - Leader-absence contrast (observational, non-causal): Played `1.413` ($n=537$) vs. Missed `1.013` ($n=75$), unadj. `+0.400 pts` (Welch $p = 0.0060$); OLS adj. effect `+0.430 ± 0.155 pts` ($p = 0.0056$, $R^2 = 0.076$); `team_passes` `+6.0` ($p = 0.3832$).
- **`2026-27` (Live / incomplete — 134 matches, 268 team-matches, 227 players ≥ 450 min):**
  - League mean concentration: Top-1 `0.131`, Top-3 `0.329`, HHI `0.0711`, eff. passers `14.30`, Gini `0.486`, Shannon entropy `2.850 nats`.
  - Extremes: highest HHI Arouca (`0.0945`, José Fontán `17.8%`) and Porto (`0.0924`, J. Kiwior `18.2%`, 43 pts); lowest HHI Estoril (`0.0586`).
  - Top composite z-scores: M. Dorgeles (`2.83`), E. Tıknaz (`2.44`), João Moutinho (`2.17`), A. Schjelderup (`1.98`), C. Lenglet (`1.92`).
  - Notable LOO finding: removing J. Kiwior lowers Porto's HHI (`-0.0038`) but raises Top-1 share (`+0.0168`) because J. Bednarek (`16.3%`) takes over a larger share of remaining passes.
  - Leader-absence contrast (observational, non-causal): Played `1.420` ($n=245$) vs. Missed `0.957` ($n=23$), unadj. `+0.464 pts` (Welch $p = 0.0873$); OLS adj. effect `+0.435 ± 0.288 pts` ($p = 0.1321$, $R^2 = 0.029$).

### Planned next steps
1. Audit whether an open event-level Primeira Liga pass source exists before attempting directed-graph centrality metrics.
2. Refresh `2026-27` as additional matchweeks complete and re-run `liga_network.py` (without pooling with `2025-26`).
3. Keep non-causal wording for all observational regressions.

---

## Project 3 · NBA game forecasts

Start with the [findings and figure](nba/FINDINGS.md) or [reproduce the analysis](nba/README.md). The [snapshot](nba/data/games.csv) contains 5,385 regular-season games. The first season supplies training data. Three complete seasons and a separate partial season test the forecasts.

Across the 3,690 completed test games, adding rest to Elo gave 2,461 correct picks versus 2,438. The [paired 95% interval](nba/results/comparisons.csv) for the change in log loss includes zero. The advantage reversed in 2025–26. The 465 games through December 26, 2026 have their own [partial-season results](nba/results/summary.csv).

---

## Working Rules
- Do not overwrite `GROK_BOT.md`, `GROK_BOT_FINDINGS.md`, `GROK_BOT_REPORT.md`, or `claude/`.
- Verify every number directly against committed CSV/JSON files before presenting.
- Ask for review before committing or pushing to GitHub.
