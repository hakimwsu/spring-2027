# Presentation outline

Authored by Grok Bot on 27 December 2026.

Every number below is taken from committed outputs. Do not add Claude game numbers. Figure paths are relative to the repository root.

## Shared opening

1. **Title.** Spring 2027 applied math projects: F1 pit strategy and Liga Portugal passing.
2. **Rules of evidence.** Real OpenF1 and Opta/pannadata data only. Baseline files stay intact. `claude/` games are invented and unused.
3. **Reproduce.** `python3 run_all.py` and `pytest tests/test_invariants.py`.

## Project 1: F1 lap times and pit strategy

4. **Question.** How do tyre degradation, pit loss, traffic, and Safety Cars change 1-stop versus 2-stop choices?
5. **Baseline race.** 2025 Hungarian GP, `session_key=9928`. 1,289 clean laps, \(R^2 = 0.699\), median pit loss 20.936 s. Figures: `f1-pit-strategy/figures/01_clean_lap_times.png`, `02_tyre_degradation.png`, `03_pit_window_1stop.png`.
6. **Ten-race benchmark.** Session keys 9928, 9971, 9912, 11307, 11342, 11234, 10014, 10006, 11428, 11436. Figure: `f1-pit-strategy/figures/07_benchmark_degradation.png`.
7. **Model comparison.** Piecewise models win mean 5-fold CV RMSE (0.624 s) and MAE (0.432 s). Figure: `f1-pit-strategy/figures/08_model_comparison.png`. Residuals: `f1-pit-strategy/figures/09_hungary_residuals.png`.
8. **Out-of-sample warning.** Temporal holdout on the last 30% of laps prefers the linear model on mean RMSE (0.775 s) over piecewise (1.165 s). Table: `f1-pit-strategy/outputs/research/oos_validation.csv`.
9. **Strategy Monte Carlo.** 2,000 draws. Bahrain 2025 \(P(2\text{-stop faster}) = 0.989\). Hungary 2025 remains near a tie. Figures: `f1-pit-strategy/figures/11_monte_carlo_strategy.png`, `12_undercut_overcut.png`.
10. **Team pits and dirty air.** Aston Martin median pit loss 23.265 s; Cadillac 26.880 s. Gap `< 1.0 s` costs 0.331 s per lap. Figures: `f1-pit-strategy/figures/13_team_pit_loss.png`, `14_dirty_air_penalty.png`.
11. **2027 priors.** 24 rounds; 21 circuits have a degradation prior. Figure: `f1-pit-strategy/figures/15_2027_circuit_priors.png`. Table: `f1-pit-strategy/data/priors/circuit_priors_2027.csv`.
12. **F1 limitations.** Free-air simulator, small team pit samples, unavailable Miami/Algarve/Istanbul priors.

## Project 2: Liga Portugal passing

13. **Question.** Does passing concentration or the leading passer predict points after squad strength?
14. **2025-26 baseline.** 306 matches, 574 players, 18 teams. Gonçalo Inácio 2,482 attempts. Figures: `liga-portugal-passing/figures/01_top_passers_volume.png`, `03_team_passes_vs_points.png`.
15. **Concentration.** Mean top-1 share 0.119, mean Gini 0.513. Figures: `liga-portugal-passing/figures/04_passing_concentration.png`, `07_gini_hhi_2025_26.png`.
16. **Match effect.** Leading-passer appearance +0.430 points, \(p = 0.006\), after possession-proxy and home controls. Figure: `liga-portugal-passing/figures/09_top_passer_match_points_2025_26.png`.
17. **Live 2026-27.** 134 matches through 22 December 2026. Leader effect +0.435 points, \(p = 0.132\). Figures: `liga-portugal-passing/figures/10_gini_hhi_2026_27.png`, `12_top_passer_match_points_2026_27.png`.
18. **Longitudinal panel.** Player per-90 stability \(r = 0.887\) from 2024-25 to 2025-26. Figure: `liga-portugal-passing/figures/13_longitudinal_concentration.png`.
19. **Out-of-sample 2025-26 points.** Combined OLS RMSE 8.286 and MAE 7.135 beats the prior-points baseline RMSE 10.231. Passing-only RMSE 11.703. Table: `liga-portugal-passing/outputs/advanced/oos_points_validation.csv`.
20. **Power.** 923 team-matches needed for 80% power; 172 fixtures remain. Tracker: `liga-portugal-passing/MATCHWEEK_TRACKER.md`.
21. **Close.** Next steps: grade 2027 circuit priors after each Grand Prix; refresh Opta after each Liga matchweek. Citations: `REFERENCES.bib`.
