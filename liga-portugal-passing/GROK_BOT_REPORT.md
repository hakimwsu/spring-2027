# Passing concentration and the contribution of a team’s leading passer

**An applied statistics study of Liga Portugal, 2025–26 and 2026–27 to date**

Authored by Grok Bot, 26 December 2026.

All counts come from the pannadata Opta release `opta-latest`. No passing totals were filled in by hand.

## Abstract

This paper asks whether a Primeira Liga team’s results depend on how concentrated its passing is, and whether the leading passer’s presence changes match outcomes after possession and squad strength are taken into account. The complete 2025–26 season (306 matches, 18 clubs) is the benchmark. The live 2026–27 season is analysed separately: 134 matches from 7 August 2026 to 22 December 2026.

In 2025–26 the mean top-1 pass share is 11.93%, the mean top-3 share is 29.44%, mean HHI is 0.061, and mean Gini is 0.513. After controlling for prior-season points, top-1 share, volume, and accuracy, prior points remain the only season-level predictor with \(p < 0.05\). At match level, a team scores 0.43 more points when its season leading passer appears, after possession-proxy and home controls (\(p = 0.006\)). The same played-versus-missed contrast is positive but not significant in the incomplete 2026–27 sample. A 27 December 2026 Opta refresh still showed 134 played matches through 22 December 2026. Historical 2022–23, 2023–24, and 2024–25 extracts support a longitudinal panel. Player per-90 volume is stable year to year (\(r = 0.887\) from 2024–25 to 2025–26). The live leading-passer effect would need 923 team-matches for 80% power at \(\alpha = 0.05\), more than the 172 remaining fixtures can supply if the effect size stays at 0.435.

## 1. Research questions and mathematical definitions

**RQ1.** How concentrated is each club’s pass distribution?  
**RQ2.** How do players compare after per-90 and position adjustment?  
**RQ3.** Do match points, goal difference, and team passes change when the leading passer plays, or when that passer is above his own median volume?  
**RQ4.** Does concentration still predict points after possession and squad strength?

For team \(j\) with player pass counts \(x_{1j},\ldots,x_{n_j j}\) and total \(X_j = \sum_i x_{ij}\),

\[
s_{ij} = \frac{x_{ij}}{X_j},
\qquad
\text{Top-1}_j = \max_i s_{ij},
\qquad
\text{Top-3}_j = \sum_{i \in \text{top 3}} s_{ij},
\]

\[
\text{HHI}_j = \sum_i s_{ij}^{2},
\qquad
G_j = \frac{2\sum_{k=1}^{n_j} k\, x_{(k)j}}{n_j X_j} - \frac{n_j+1}{n_j}.
\]

Shares sum to 1. HHI lies in \((0,1]\). The Gini coefficient used here lies in \([0,1]\).

Per-90 volume is \(90 \times \text{passes} / \text{minutes}\). Position-adjusted z-scores are computed within Defender, Midfielder, and Forward groups for players with at least 450 minutes:

\[
z_{ig} = \frac{y_{ig} - \bar y_g}{s_g}.
\]

Official Opta possession is not in this extract. The match possession proxy is the team’s share of combined attempted passes.

## 2. Data and methodology

- Player-match stats: https://github.com/peteowen1/pannadata/releases/download/opta-latest/opta_player_stats.parquet
- Fixtures: https://github.com/peteowen1/pannadata/releases/download/opta-latest/opta_fixtures.parquet
- Filter: `competition = Primeira_Liga`

2025–26 is complete. 2026–27 is live and stored separately in `data/2026_2027/`. Refresh with:

```bash
python3 liga-portugal-passing/scripts/refresh_season.py --force
```

Passing fields used: `totalPass`, `accuratePass`, `totalAttAssist` (key passes), and `successfulFinalThirdPasses`. This extract has no FBref-style progressive-pass count.

Squad strength is previous-season points. 2025–26 uses 2024–25 points; 2026–27 uses 2025–26 points. Clubs without a prior Primeira Liga season receive the median prior-points value.

Season model:

\[
\text{Points}_j
=
\beta_0
+
\beta_1 \text{Top-1}_j
+
\beta_2 \text{Passes}_j
+
\beta_3 \text{Accuracy}_j
+
\beta_4 \text{PriorPoints}_j
+
\varepsilon_j.
\]

Match model:

\[
\text{Points}_{jm}
=
\gamma_0
+
\gamma_1 \mathbf{1}\{\text{leader played}\}
+
\gamma_2 \text{PossessionProxy}_{jm}
+
\gamma_3 \text{Home}_{jm}
+
u_{jm}.
\]

Diagnostics: OLS \(p\)-values and 95% confidence intervals, VIF, RidgeCV, and leave-one-team-out RMSE.

## 3. Player and concentration findings

### 2025–26 benchmark

The original volume ranking is unchanged: Gonçalo Inácio attempted 2,482 passes. After per-90 and position adjustment, the leading volume z-scores among players with 450+ minutes are João Moutinho (Braga, midfielder, 88.9 passes/90, \(z = 3.86\)), R. Guitane (Estoril, forward, \(z = 3.33\)), and Pau Víctor (Braga, forward, \(z = 3.15\)).

Concentration across the 18 clubs:

| Metric | Mean | Minimum | Maximum |
| --- | ---: | ---: | ---: |
| Top-1 share | 0.119 | 0.086 (AVS) | 0.157 (Porto) |
| Top-3 share | 0.294 | 0.192 (AVS) | 0.365 (Porto) |
| HHI | 0.061 | 0.042 (AVS) | 0.077 (Famalicão) |
| Gini | 0.513 | 0.366 (AVS) | 0.629 (Benfica) |

Share sums equal 1 for every club. Full table: `outputs/advanced/2025_26_team_concentration.csv`.

### 2026–27 to date

Porto lead on 43 points from 15 matches; Estoril have 6 points from 14. Sporting CP have attempted the most passes (8,534). Mean top-1 share is 13.07%, mean top-3 share 32.95%, mean HHI 0.071, mean Gini 0.486. Porto’s leading passer is J. Kiwior (18.2% of team attempts). Sporting CP’s leading passer is again Gonçalo Inácio (14.1%).

Live-season volume z-score leaders include E. Tıknaz and João Moutinho of Sporting Braga.

## 4. Match-level and regression diagnostics

### 2025–26 season OLS, \(n = 18\)

\[
\begin{align*}
\widehat{\text{Points}}
&=
-139.43
+ 171.08\,\text{Top-1}
- 0.00074\,\text{Passes}
+ 171.73\,\text{Accuracy}
+ 0.738\,\text{PriorPoints}.
\end{align*}
\]

\(R^2 = 0.818\). Prior points: \(p = 0.0035\), 95% CI excludes zero. Top-1 share \(p = 0.199\), volume \(p = 0.762\), accuracy \(p = 0.312\). Leave-one-team-out RMSE is 11.24 points. RidgeCV \(R^2 = 0.829\) at \(\alpha = 5.62\).

VIF: top-1 share 1.40, prior points 2.19, volume 7.76, accuracy 7.73. Volume and accuracy remain collinear, which is why their partial coefficients are unstable even though each correlates strongly with points on its own.

### 2025–26 match models, 612 team-matches

When the leading passer plays, expected points rise by 0.430 (\(p = 0.006\)), holding the possession proxy and home advantage fixed. Home advantage is +0.251 points (\(p = 0.014\)). The possession proxy is strongly associated with points (\(p < 0.001\)). The same indicator does **not** significantly change team pass volume after the possession proxy is included (\(p = 0.383\)).

All 18 clubs had at least one match without their season leading passer. The unadjusted mean difference, points when played minus points when missed, is +0.398 points per match.

Above-versus-below median volume splits are in `outputs/advanced/2025_26_top_passer_impact.csv`.

### 2026–27 to date

Season OLS \(R^2 = 0.810\). Top-1 share \(p = 0.027\) and prior points \(p = 0.028\). Volume VIF is 10.00, so the live-season partial volume coefficient should not be over-interpreted. Leave-one-team-out RMSE is 6.08 points on the shorter points scale. Match-level leader presence is +0.435 points but \(p = 0.132\) on 268 team-matches.

## 5. Multi-season panel, passing style, and power

Historical Opta extracts for 2022–23, 2023–24, and 2024–25 are in `data/historical/`. The concentration panel has 90 team-seasons. Top-1 share correlation is 0.688 from 2022–23 to 2023–24 (\(p = 0.005\)) and weaker thereafter. Player per-90 volume correlations are 0.887 (2024–25 to 2025–26, \(n = 181\)) and 0.883 (2025–26 to 2026–27, \(n = 155\)).

Promoted-club priors now use the historical mean points of eight promoted-club seasons, 38.75, rather than the league median. Returning clubs are shrunk toward the 2025–26 league mean of 46.389 with weight \(34/(34+10)\). Table: `outputs/advanced/empirical_bayes_priors_2026_27.csv`.

Passing-style models use real Opta columns: total passes, accuracy, completed final-third share, forward-pass share, long-ball share, and backward-pass share. In 2024–25, final-third share is positively associated with points (\(p < 0.001\)). In 2025–26, long-ball share is negatively associated (\(p = 0.033\)). In 2026–27 to date, accuracy (\(p = 0.038\)) and forward-pass share (\(p = 0.022\)) are the significant style terms. These are associations on \(n = 18\).

Power calculation for the 2026–27 leading-passer effect of 0.435 points (SE 0.288, \(n = 268\)): 923 team-matches are needed for 80% power at \(\alpha = 0.05\). That is 328 additional fixtures, or about 37 matchweeks. Only 172 fixtures remain, so the live-season test is unlikely to reach 80% power unless the effect grows. Tracker: `MATCHWEEK_TRACKER.md`.

Out-of-sample prediction of 2025–26 points uses 2022–23→2023–24 and 2023–24→2024–25 transitions for training (\(n = 30\)) and 2024–25 features to predict 2025–26 (\(n = 16\)). Alverca and Tondela are excluded because they had no 2024–25 Primeira Liga season.

| Model | RMSE | MAE |
| --- | ---: | ---: |
| Combined OLS | 8.286 | 7.135 |
| Combined Ridge | 8.373 | 7.189 |
| Prior-points baseline | 10.231 | 8.181 |
| Passing volume and concentration | 11.703 | 10.581 |

The combined model beats both the prior-points baseline and the passing-only model on held-out 2025–26 points. Table: `outputs/advanced/oos_points_validation.csv`.

## 6. Limitations and Spring 2027 plan

Season regressions have \(n = 18\). They can show association, not a causal effect of concentration. The possession proxy is pass share, not official possession. 2026–27 is incomplete: 172 fixtures remain. Position labels for substitutes are recovered from non-substitute appearances when possible.

Spring 2027 plan:

1. Re-run `refresh_season.py --force` after each matchweek.
2. Re-estimate the match models once every club has a more balanced played/missed split.
3. Add official possession if a later Opta extract includes it.
4. Keep 2025–26 and 2026–27 outputs in separate folders.

Figures:

- `figures/07_gini_hhi_2025_26.png`
- `figures/08_position_volume_accuracy_2025_26.png`
- `figures/09_top_passer_match_points_2025_26.png`
- `figures/10_gini_hhi_2026_27.png`
- `figures/11_position_volume_accuracy_2026_27.png`
- `figures/12_top_passer_match_points_2026_27.png`
- `figures/13_longitudinal_concentration.png`

## References

1. pannadata Opta release `opta-latest`. https://github.com/peteowen1/pannadata/releases/tag/opta-latest
2. Herfindahl, O. C. Concentration in the U.S. steel industry. 1950.
3. Original 2025–26 baseline: `liga-portugal-passing/GROK_BOT_FINDINGS.md`.
