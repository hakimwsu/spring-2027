# Liga Portugal passing findings

Authored by Grok Bot. These results come from the scripts in `liga-portugal-passing/scripts/` and the Opta extract described in `data/SOURCE.md`.

## Season and definitions

- League: Liga Portugal (Primeira Liga)
- Season: 2025-2026, 306 matches, 18 teams, 574 players
- Passes attempted: Opta `totalPass`
- Passes completed: Opta `accuratePass`
- Pass accuracy: completed / attempted
- Key passes: Opta `totalAttAssist`
- Progressive / chance creation available here: completed final-third passes and key passes
- Accuracy ranking minimum: 900 minutes
- Team top-1 share: leading player's attempted passes / team attempted passes
- Team top-3 share: top three players' attempted passes / team attempted passes
- Pass HHI: sum of squared player shares of team attempted passes

League table reconstructed from fixture scores: Porto 88, Sporting CP 82, Benfica 80, Sporting Braga 59.

## Player rankings

**Most passes attempted and completed:** Gonçalo Inácio (Sporting CP), 2,482 attempted, 2,237 completed, 90.1% accuracy.

Next by attempted passes: J. Bednarek (Porto) 2,400; J. Holsgrove (Estoril) 2,355; João Moutinho (Sporting Braga) 2,168.

**Highest accuracy, minimum 900 minutes:** Eduardo Quaresma (Sporting CP), 94.9% on 1,090 attempts in 1,186 minutes.

**Most key passes:** Trincão (Sporting CP), 86.

**Most completed final-third passes:** Trincão (Sporting CP), 542.

Full top-20 tables are in `outputs/top_*.csv`.

## Team concentration

League averages:

- Mean top-1 share: **11.93%**
- Mean top-3 share: **29.44%**

Highest top-1 shares: Porto / J. Bednarek 15.70%; Estoril / J. Holsgrove 15.57%; Famalicão / J. de Haas 14.59%.

Lowest top-1 shares: AVS / C. Devenish 8.62%; Casa Pia / David Sousa 8.84%; Rio Ave / J. Brabec 8.85%.

Sporting CP's top passer, Gonçalo Inácio, accounted for 13.41% of the team's 18,503 attempted passes. Sporting Braga attempted the most passes (20,534) but finished 4th.

## Correlation with team performance

Pearson correlations with final points (n = 18):

| Metric | r | p-value |
| --- | ---: | ---: |
| Team passes attempted | 0.743 | 0.00041 |
| Team passes completed | 0.755 | 0.00029 |
| Team pass accuracy | 0.775 | 0.00016 |
| Team key passes | 0.817 | 0.000035 |
| Team completed final-third passes | 0.816 | 0.000036 |
| Top-1 share | 0.509 | 0.031 |
| Top-3 share | 0.530 | 0.024 |
| Pass HHI | 0.564 | 0.015 |

Spearman correlation of attempted-pass volume with points is 0.885.

## Regression results

Univariate OLS, n = 18:

```
points = -27.371 + 0.005358 * team_passes_attempted
R² = 0.552, volume p = 0.0004
```

Each extra 1,000 team passes is associated with about 5.4 extra points.

```
points = -265.812 + 384.244 * team_pass_accuracy
R² = 0.601, accuracy p = 0.0002
```

A 1 percentage-point increase in team accuracy is associated with about 3.84 extra points.

```
points = -24.555 + 0.2450 * team_key_passes
R² = 0.667, key-passes p < 0.001
```

```
points = 2.622 + 0.01773 * completed_final_third_passes
R² = 0.667, p < 0.001
```

```
position = 31.435 - 0.001593 * team_passes_attempted
R² = 0.649, volume p = 0.0001
```

Joint model:

```
points = -211.662 + 0.001446 * team_passes_attempted + 293.100 * team_pass_accuracy
R² = 0.607
```

In the joint model neither coefficient is significant (volume p = 0.629, accuracy p = 0.166) because volume and accuracy are highly collinear. The univariate models are the interpretable estimates.

Top-1 and top-3 shares correlate positively with points, but they lose significance after team pass volume is included (`points ~ top1_share + top3_share + team_passes_attempted`, R² = 0.633). Volume remains significant (p = 0.0027). Concentration looks like a marker of stronger, more stable sides rather than an independent points engine.

These are associations, not causal effects. Better teams both pass more and win more.

## Figures

- `figures/01_top_passers_volume.png`
- `figures/02_top_pass_accuracy.png`
- `figures/03_team_passes_vs_points.png`
- `figures/04_passing_concentration.png`
- `figures/05_accuracy_vs_points.png`
- `figures/06_points_correlations.png`

## Next steps

1. Add FBref progressive-pass counts if a complete public export becomes available, and compare them with Opta final-third passes.
2. Repeat the same pipeline for 2024-25 and the in-progress 2026-27 season.
3. Move from season totals to match-level models with opponent strength and home advantage.
4. Separate centre-backs from midfielders before ranking accuracy, because role drives both volume and completion rate.
5. Test whether top-passer share still predicts points after controlling for possession or field tilt.
