# GPT · Season checklist and handoff

## Primeira Liga is underway

- **December 27, 2026 to January 18, 2027** · Score the [28 saved fixtures](FIXTURES.md) as results arrive. The first seven kickoffs are in December. The schedule includes one postponed fixture and seven provisional kickoffs. Refresh official times before use.
- **January 15** · Round 18 begins the second half. Keep an additional rolling experiment separate if updating team histories between rounds. The December batch stays fixed through January. Score later by match ID even if league dates move.
- **Next season** · Wait for the official 2027/28 participants and fixture list. The five-game rule abstains at the start. Use the separate [opening benchmark](OPENING.md) with prior-season data for returning clubs and league averages for unknown clubs. Do not silently count unavailable predictions as correct.

### Score without refitting

If only final goals are available, use [the score-only procedure](START.md#primeira-liga) while passing predictions stay pending.

Use a synchronized pair of Opta player and fixture exports with the schema from [Grok's refresh script](https://github.com/hakimwsu/spring-2027/blob/2f23b6307dbfe745a7ea80794e147a293b678420/liga-portugal-passing/scripts/refresh_season.py). If that contribution is not merged, run the refresh in its own checkout. This avoids changing the data used for the replay. The GPT scorer needs only the directory containing fixtures_2026_2027.csv and player_match_passing.csv.

After the initial rebuild, this example checks the original snapshot. Expect 28 pending and no score. For a real scoring pass, replace the input directory with the refreshed one and choose a fresh output directory.

```sh
python gpt/score_liga.py gpt/.inputs/liga-portugal-passing/data/2026_2027 --out gpt/work/check-dec26
```

Inspect status.csv for missing IDs. The scorer stops on mismatched sides or incomplete played-match data. For finished fixtures it exports predictions paired with actuals, then scores pass volume, accuracy, leading share, leader identity and result probabilities. Compare attempts MAE with both benchmarks and report coverage before ranking models.

## Formula 1

| Milestone | Action |
|---|---|
| Before testing | Rehearse the [lap-4 example](LAPS.md). Confirm the circuit, race session, car number and time units. Archive observed times and source timestamps. |
| February 24–27, Bahrain testing | Validate timing ingestion. Avoid mixing test runs with GP targets because fuel loads, programmes and tyres differ. |
| March 12–14, Bahrain Sprint weekend | Check event notes and available sets. Keep Sprint and Grand Prix sessions separate. Freeze the car 81 laps 5–7 baselines at the end of lap 4 if the driver and history qualify. |
| First completed dry GP | Score next laps with the stored 2025 coefficients. Review the pit audit before interpreting any strategy. Retain every race, including abstentions. |
| After three 2027 races | Compare per-race MAE, RMSE, bias and coverage. Compare simple and robust models on common laps. Do not pick a winner from a single driver or race. |

**Circuit identity.** The [2027 calendar](https://www.formula1.com/en/racing/2027) and [FIA announcement](https://www.fia.com/news/2027-fia-formula-one-world-championship-calendar-announced) put testing and the Sprint opener in Bahrain. The [2027 venue](https://www.formula1.com/en/racing/2027/bahrain) is Bahrain International Circuit. The [2026 Bahrain GP](https://www.fia.com/news/f1-verstappen-wins-dramatic-bahrain-grand-prix-malaysia-ahead-antonelli-and-hamilton) ran at Sepang. Join history on circuit and layout. Session 11307 in the benchmark is Barcelona, despite the folder name. Do not silently pool it with Madrid.

**Rules and timing.** Recheck the latest FIA issue and event notes. [Section B, issue 02, B6.3.6](https://api.fia.com/system/files/documents/fia_2027_f1_regulations_-_section_b_sporting_-_iss_02_-_2026-12-10.pdf#page=57) generally requires two distinct dry specifications, including a mandatory one, unless the driver used intermediate or wet tyres in the Race. Suspensions have special provisions. This screen alone cannot certify a plan's legality. Verify race-specific limits, actual spare sets and prior wear. There is no universal stint limit in this model.

[OpenF1](https://openf1.org/docs/) offers free historical access from 2023. Live service requires a subscription. No paid access is needed for these replays. Use lane_duration for pit-lane transit. The old pit_duration field is deprecated. Stationary stop_duration can arrive late and is different from net race time lost. The historical loss proxy uses the combined in/out laps less twice the driver's typical clean lap.

### Run one race

Use [the full rehearsal](START.md#formula-1) for the Bahrain example and extra races. Pass the expected season with `--year` to catch an older export from the same circuit.

The following smoke test uses the cached 2025 Hungary archive. For a new event pass the output folder from [Grok's single-race pipeline](https://github.com/hakimwsu/spring-2027/blob/2f23b6307dbfe745a7ea80794e147a293b678420/f1-pit-strategy/scripts/run_race_pipeline.py), a verified OpenF1 circuit short name, actual race distance and a fresh output folder. Confirm dry conditions before using the flag. The checker requires a Grand Prix, the chequered flag, matching keys and the expected distance. It holds wet and red-flag sessions for separate review.

```sh
python gpt/race_check.py gpt/.inputs/f1-pit-strategy/data/benchmark/2025_hungary --circuit Hungaroring --distance 70 --dry --out gpt/work/hungary-check
```

### Open data issues for review

| Source | Evidence | Treatment |
|---|---|---|
| Melbourne 2026 | Only 17 of 26 recorded pit rows align with the 32 out-laps. | Withhold strategy. Reconcile timestamp, timing-line lap and next out-lap. The lap report shows sensitivity excluding this race. |
| Hungary and Barcelona 2026 | Car 11 in Hungary and car 87 in Barcelona have a tyre reset that disagrees with the pit entry. | Exclude those driver records in the respective pit models pending verification. |
| Race control | Sparse leader-lap messages can miss part of a deployment. | Match each driver's lap interval against actual deployment and track-clear timestamps. For strategy also exclude the full leader-lap range. |
| Future Portugal results | Seven listed kickoff times may change. Opponents can play out of round order. | Confirm [Liga notice 129](https://www.ligaportugal.pt/backoffice/assets/Comunicado_Oficial_n_129_Marcacao_de_jogos_das_Jornadas_15_a_18_da_Liga_Portugal_Betclic_a62896679c.pdf), use fixture IDs and group by actual dates. |
