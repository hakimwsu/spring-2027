# Repository Specification (`SPEC.md`)

Shared specification for the `spring-2027` sports analytics workspace. Defines the cross-AI folder layout, mathematical definitions, and data schemas for both projects:

1. **Formula 1 lap times & pit-stop optimization**
2. **Liga Portugal passing network & player contribution metrics**

> **Attribution & baseline policy:** Existing Grok Bot analyses live under `f1-pit-strategy/` and `liga-portugal-passing/` and must remain intact as the baseline (see [`GROK_BOT.md`](GROK_BOT.md) and [`HANDOFF_FOR_CHATGPT.md`](HANDOFF_FOR_CHATGPT.md)). Collaborators do not invent sports data; every reported figure must trace back to a committed CSV/JSON artifact.

---

## 1. Shared Folder Structure

Target shared layout for multi-agent collaboration:

```text
spring-2027/
├── SPEC.md                     # This shared specification
├── data/                       # Shared datasets and derived CSV extracts
│   ├── f1/                     # FastF1 race extracts (e.g., <year>_<gp>_<session>.csv)
│   │   └── cache/              # Local FastF1 cache (gitignored via **/cache/)
│   └── liga_portugal/          # Shared Liga Portugal extracts (optional mirror/derived)
├── shared/                     # Reusable, agent-agnostic utilities & schema validators
├── ai_workspaces/              # Isolated per-agent workspaces
│   └── gemini/                 # Gemini workspace (NOTES.md, fetch_f1.py, drafts)
└── final/                      # Reviewed, presentation-ready reports, figures, and tables
```

### Mapping to existing baseline directories

| Existing Path | Role |
| --- | --- |
| `f1-pit-strategy/` | Grok Bot baseline & multi-race OpenF1 research (`data/`, `scripts/`, `outputs/`, `figures/`) |
| `liga-portugal-passing/` | Grok Bot baseline & multi-season Opta research (`data/`, `scripts/`, `outputs/`, `figures/`) |
| `tests/test_invariants.py` | Automated invariant checks for baseline, benchmark, concentration, power, and prior tables |
| `GROK_BOT.md`, `HANDOFF_FOR_CHATGPT.md`, `REFERENCES.bib`, `PRESENTATION_OUTLINE.md` | Root manifests, citations, and slide outline |
| `claude/` | Browser games on separate branch (invented numbers; excluded from analysis) |

Keep `2025-26` (complete) and `2026-27` (live) Liga Portugal datasets strictly separated until `2026-27` completes.

---

## 2. Mathematical Definitions

### 2.1 Formula 1 — Tyre Degradation & Pit-Window Optimization

Let $t_{irl}$ be the lap time (seconds) of driver $i$ in race $r$ on lap $l$, with tyre compound $c = c(irl)$ and tyre age $a_{irl}$ (completed laps on the current set).

**Linear degradation model (driver fixed effects):**

$$
t_{irl} = \alpha_i + \beta_{c(irl)} + \delta_{c(irl)}\, a_{irl} + \gamma\, l + \varepsilon_{irl}
$$

- $\alpha_i$: driver fixed effect (or team/car fixed effect in the parallel specification)
- $\beta_c$: compound pace offset relative to the reference compound
- $\delta_c$: linear tyre degradation slope (s/lap)
- $-\gamma$: fuel-burn gain per lap (when $\gamma < 0$)

**Quadratic degradation model:**

$$
t_{irl} = \alpha_i + \beta_c + \delta_c\, a_{irl} + \theta_c\, a_{irl}^2 + \gamma\, l + \varepsilon_{irl}
$$

**Piecewise "tyre cliff" model:**

$$
t_{irl} = \alpha_i + \beta_c + \delta_c\, a_{irl} + \kappa_c\,(a_{irl} - \tau)_+ + \gamma\, l + \varepsilon_{irl}
$$

where $(x)_+ = \max(0, x)$ and knot $\tau$ is selected by AIC over $\{8, 9, \ldots, 25\}$.

**Strategy race-time objective:**

For a feasible dry strategy $S$ using at least two compounds, minimum stint length $L_{\min} = 8$ laps, and pit laps $p_1, \ldots, p_s$:

$$
T_S = \sum_{l=1}^{L} \hat{t}_{l}(S) + \sum_{k=1}^{s} \ell_{\text{pit}, k}
$$

**Monte Carlo strategy evaluation ($N = 2000$ draws):**

Pit loss $\ell_{\text{pit}}$ is sampled from empirical green-flag stops, and Safety Car / VSC windows are drawn from the 2025–2026 census rate:

$$
\hat{\mu}_S = \frac{1}{N} \sum_{n=1}^{N} T_S^{(n)},
\qquad
\hat{p}(S_2 \prec S_1) = \frac{1}{N} \sum_{n=1}^{N} \mathbf{1}\!\left\{T_{S_2}^{(n)} < T_{S_1}^{(n)}\right\}
$$

**Dirty-air penalty model:**

With OpenF1 interval gap controls alongside race, driver, compound, tyre-age, and lap-number fixed effects, $\hat{\delta}_{<1.0}$ and $\hat{\delta}_{<1.5}$ estimate the lap-time penalty (s) when following within 1.0 s or 1.5 s of the car ahead.

**Standard clean-lap filtering rules:**

Exclude laps that have missing lap times, lap 1, pit-in laps, pit-out laps, Safety Car / VSC laps, unknown compounds, or lap times exceeding $1.07 \times \text{median}(\text{driver clean laps})$. Exclude compounds with fewer than 20 clean laps from multi-race research fits.

---

### 2.2 Liga Portugal — Passing Network & Player Contribution

For team $j$ with $n_j$ players having pass counts $x_{1j}, \ldots, x_{n_j j}$, ordered counts $x_{(1)j} \le \cdots \le x_{(n_j)j}$, and team total $X_j = \sum_{i=1}^{n_j} x_{ij}$:

**Player share & concentration indices:**

$$
s_{ij} = \frac{x_{ij}}{X_j},
\qquad
\text{Top-1}_j = \max_i s_{ij},
\qquad
\text{Top-3}_j = \sum_{i \in \text{top } 3} s_{ij}
$$

$$
\text{HHI}_j = \sum_{i=1}^{n_j} s_{ij}^2 \in (0, 1],
\qquad
G_j = \frac{2 \sum_{k=1}^{n_j} k\, x_{(k)j}}{n_j X_j} - \frac{n_j + 1}{n_j} \in [0, 1]
$$

**Per-90 rates and position-adjusted z-scores** (within Defender, Midfielder, Forward groups for players with $\ge 450$ minutes):

$$
y_{ig}^{\text{p90}} = \frac{90 \times \text{stat}_{ig}}{\text{minutes}_{ig}},
\qquad
z_{ig} = \frac{y_{ig} - \bar{y}_g}{s_g}
$$

**Season-level OLS model:**

$$
\text{Points}_j = \beta_0 + \beta_1 \text{Top-1}_j + \beta_2 \text{Passes}_j + \beta_3 \text{Accuracy}_j + \beta_4 \text{PriorPoints}_j + \varepsilon_j
$$

**Match-level leading-passer model:**

$$
\text{Points}_{jm} = \gamma_0 + \gamma_1 \mathbf{1}\{\text{leader played}\}_{jm} + \gamma_2 \text{PossessionProxy}_{jm} + \gamma_3 \text{Home}_{jm} + u_{jm}
$$

where $\text{PossessionProxy}_{jm}$ is team $j$'s share of combined attempted passes in match $m$.

**Passing-network extensions (planned in `ai_workspaces/` / `shared/`):**

When event-level pass origin/recipient data are available, directed weighted graph $G = (V, E, w)$ tracks player nodes $V$, directed edges $(u \to v)$ weighted by completed pass count $w_{uv}$, supporting weighted degree centrality, betweenness centrality, and PageRank. With aggregate Opta player-match tables only, node-level contribution is restricted to volume, share, per-90, position z-score, accuracy, key-pass, and final-third metrics.

---

## 3. Data Schemas

### 3.1 Standardized F1 Session Extract (`data/f1/<slug>.csv`)

Produced by [`ai_workspaces/gemini/fetch_f1.py`](ai_workspaces/gemini/fetch_f1.py). Default source is `openf1-local` (reading existing committed OpenF1 datasets in `f1-pit-strategy/data/`); `fastf1` is supported as an optional backend when Formula 1 account credentials are configured. One row per driver-lap; all durations are in seconds (`float`).

| Column | Type | Description |
| --- | --- | --- |
| `year` | `int` | Championship season year |
| `grand_prix` | `str` | Event/meeting name |
| `circuit` | `str` | Circuit name or location |
| `session_type` | `str` | Session code (default `R` for Race) |
| `source` | `str` | Data source (`openf1` or `fastf1`) |
| `session_key` | `int` | OpenF1 session key (nullable for FastF1) |
| `driver` | `str` | 3-letter driver acronym (e.g., `VER`) |
| `driver_number` | `str` | Car racing number |
| `team` | `str` | Constructor/team name |
| `lap_number` | `int` | Lap number (1-indexed) |
| `stint` | `int` | Stint index on the car |
| `compound` | `str` | Tyre compound (`SOFT`, `MEDIUM`, `HARD`, `INTERMEDIATE`, `WET`) |
| `tyre_life` | `float` | Completed laps on the tyre set (OpenF1 `tyre_age` / FastF1 `TyreLife`) |
| `lap_time_s` | `float` | Lap duration in seconds |
| `sector_1_s` | `float` | Sector 1 time in seconds |
| `sector_2_s` | `float` | Sector 2 time in seconds |
| `sector_3_s` | `float` | Sector 3 time in seconds |
| `is_pit_in_lap` | `bool` | `True` on pit-in laps |
| `is_pit_out_lap` | `bool` | `True` on pit-out laps |
| `pit_stop_number` | `int` | Cumulative pit-stop count on that driver's pit-in lap (nullable) |
| `pit_lane_duration_s` | `float` | Pit-lane transit duration in seconds (OpenF1 `lane_duration` / FastF1 `next_pit_out - pit_in`) |
| `pit_stop_duration_s` | `float` | Stationary pit-stop duration in seconds (OpenF1 `stop_duration`, nullable) |
| `empirical_pit_loss_s` | `float` | Estimated total pit time loss relative to clean pace (OpenF1 `pit_loss_events.csv`, nullable) |
| `is_sc_vsc_lap` | `bool` | `True` under Safety Car or Virtual Safety Car |
| `is_lap_1` | `bool` | `True` on lap 1 |
| `is_outlier_107` | `bool` | `True` when lap exceeds $1.07 \times$ driver median clean lap |
| `keep_for_model` | `bool` | `True` for clean laps retained in degradation models |

### 3.2 Existing OpenF1 Baseline Schemas (`f1-pit-strategy/data/`)

| File | Primary Key | Key Columns |
| --- | --- | --- |
| `laps_clean.csv` | `(session_key, driver_number, lap_number)` | `lap_duration`, `duration_sector_1..3`, `stint_number`, `compound`, `tyre_age`, `stint_lap`, `name_acronym`, `team_name`, `is_pit_in_lap`, `is_pit_out_lap`, `is_sc_vsc_lap`, `is_outlier_107`, `keep_for_model` |
| `pits.csv` | `(session_key, driver_number, lap_number)` | `date`, `stop_duration`, `pit_duration`, `lane_duration` |
| `stints.csv` | `(session_key, driver_number, stint_number)` | `lap_start`, `lap_end`, `compound`, `tyre_age_at_start` |
| `pit_loss_events.csv` | `(driver_number, in_lap)` | `in_lap_time`, `out_lap_time`, `driver_median_clean_lap`, `lane_duration`, `empirical_pit_loss`, `sc_vsc_stop` |
| `priors/circuit_priors_2027.csv` | `round` | `date`, `circuit`, `country`, `session_key_2027`, `sc_vsc_rate_2025_2026`, `mean_medium_hard_deg`, `deg_r_squared`, `deg_clean_laps`, `deg_source`, `degradation_archetype` |

### 3.3 Existing Liga Portugal Opta Schemas (`liga-portugal-passing/`)

| File | Primary Key | Key Columns |
| --- | --- | --- |
| `data/player_match_passing.csv` | `(match_id, player_id)` | `match_date`, `player_name`, `position`, `team_id`, `team_name`, `season`, `minsPlayed`, `totalPass`, `accuratePass`, `totalAttAssist`, `totalFinalThirdPasses`, `successfulFinalThirdPasses`, `fwdPass`, `progressiveCarries`, `bigChanceCreated`, `goalAssist`, `pass_accuracy` |
| `data/fixtures_2025_2026.csv` | `match_id` | `match_date`, `match_status`, `home_team`, `away_team`, `home_score`, `away_score`, `match_week`, `season` |
| `data/team_season_passing_and_table.csv` | `team_name` | `players_used`, `team_passes_attempted`, `team_passes_completed`, `team_key_passes`, `team_final_third_completed`, `team_pass_accuracy`, `played`, `wins`, `draws`, `losses`, `goals_for`, `goals_against`, `goal_difference`, `points`, `position` |
| `outputs/advanced/*_team_concentration.csv` | `team_name` | `top1_player`, `top1_passes`, `top1_share`, `top3_share`, `pass_hhi`, `pass_gini`, `share_sum`, `points`, `position` |
| `outputs/advanced/*_position_zscores.csv` | `(player_id, team_name)` | `role`, `minutes`, `passes_attempted_p90`, `key_passes_p90`, `final_third_completed_p90`, `passes_attempted_p90_z`, `pass_accuracy_z`, `key_passes_p90_z`, `final_third_completed_p90_z` |

---

## 4. Verification Checklist

- Every number cited in reports or slides must come from a committed CSV/JSON file.
- `2025-26` and `2026-27` Liga Portugal samples remain separate until the live season finishes.
- Do not invent missing 2027 F1 laps, dry Miami degradation priors, or Algarve/Istanbul priors.
- Use non-causal wording for observational regressions.
- Exclude `claude/` browser game figures from all analyses.
