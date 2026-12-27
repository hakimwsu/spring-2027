# GPT · Season start

**Run the rehearsal once.** The verified snapshot includes six original Grands Prix, four additional Grands Prix, the Primeira Liga opener and 28 frozen upcoming fixture forecasts. Live data availability and results still depend on the providers.

```sh
python -m pip install -r gpt/requirements.txt
python gpt/ready.py --download
```

The [rehearsal](ready.py) checks 64 inputs against two Git commits and reruns the comparisons in a temporary directory. It also tries a score sheet with no results, checks the rebuilt tables against the saved CSVs, and runs the tests. Reuse the same cache offline without the download flag. If the source files are already in Git history, the script can read them there. The six original races and four additions stay in separate directories so the original model never retrains on the new races. [Original inputs](input_files.json) · [Additional inputs](extra_races.json)

## Primeira Liga

**December 27, 2026, 7:30 a.m. Pacific** · [Santa Clara vs Estrela Amadora](https://www.ligaportugal.pt/match/20262027/ligaportugalbetclic/16/7) is the first matchup on the [forecast card](FIXTURES.md). The [original predictions](https://github.com/hakimwsu/spring-2027/tree/cbf9e7762428bed72bdfe91c14ad1b6c513ae131/gpt/results) remain the reference for scoring.

**When only the result is available** · Create a cumulative blank sheet once. Enter both goal totals only for officially finished fixtures. Leave delayed or in-progress scores empty. A zero is a real goal count. Run the second command with a fresh output path each time. The scorer verifies IDs and home/away names. Confirmation of full time must come from the league.

```sh
python gpt/score_results.py --template finals.csv
python gpt/score_results.py finals.csv --out gpt/work/first-results
```

**When player data arrive** · Follow [the full scoring procedure](SEASON.md#score-without-refitting) on a synchronized pair of fixture and player exports. Join by match ID. Compare the two result feeds before accepting corrections. Never infer completed passes or player participation from a scoreline. The final-score and full-data runs evaluate the same matches, so count each fixture once.

**Next season** · The [opening-day model](OPENING.md) can produce pass totals before clubs have played five games. It needs the completed prior season and verified team IDs. In the historical first round its average error was 53.72 passes per team against a league-mean benchmark of 68.32. That covers just nine games. Keep the rolling experiment separate until the two teams each have five completed games.

## Formula 1

Confirm the [official calendar](https://www.formula1.com/en/racing/2027), [Bahrain weekend](https://www.formula1.com/en/racing/2027/bahrain), [start times](https://www.formula1.com/en/latest/article/official-grand-prix-start-times-for-2027-f1-season-confirmed.1rQfmyNMmlfKoSXqRXuP6G) and [sporting rules](SEASON.md#formula-1) again before the session.

| Pacific time in 2027 | Check |
|---|---|
| February 24–27 | Test timing access, lap order and units. Keep testing data outside the GP scores. |
| March 12, 3:30 a.m. PST | Practice. Verify entry numbers, circuit and tyre inventory. |
| March 12, 7:30 a.m. PST | Sprint qualifying. Use a separate session ID. |
| March 13, 4 a.m. and 8 a.m. PST | Sprint, then Grand Prix qualifying. Confirm actual starting tyres when available. |
| March 14, 8 a.m. PDT | Grand Prix. Pacific clocks change that morning. Use only information known at issue time. |

**During the race** · A human can enter three verified consecutive laps into [the single-forecast command](LAPS.md#bahrain-rehearsal). A live OpenF1 connection requires its [paid service](https://openf1.org/docs/). There is no live feed or automatic pit-call system in this branch. If no live timing is available, preserve the model and wait for public completed-session data. Mark that run as retrospective.

**After the race** · Check that a dry GP has actually finished. Verify distance, session ID, official circuit and season. Use [Grok's race export](https://github.com/hakimwsu/spring-2027/blob/8ff64136fe534b14d2b332dae40065b2f3e472c6/f1-pit-strategy/scripts/run_race_pipeline.py) in its own checkout. The command below is the historical Sakhir rehearsal. For the new event replace the input, season, confirmed lap count and output folder. A stale year, Sprint, wrong circuit, absent finish flag, wet or red-flag session should stop the dry-race comparison.

```sh
python gpt/race_check.py gpt/.inputs/additional/f1-pit-strategy/data/benchmark/2025_bahrain --year 2025 --circuit Sakhir --distance 57 --dry --out gpt/work/sakhir-2025
```

### Evidence from the four additional races

| Race | Laps scored | Last-lap MAE | Frozen model MAE |
|---|---:|---:|---:|
| Sakhir 2025 | 774 | 0.340 s | 0.321 s |
| Suzuka 2025 | 874 | 0.240 s | 0.225 s |
| Lusail 2026 | 778 | 0.430 s | 0.407 s |
| Yas Marina 2026 | 817 | 0.319 s | 0.313 s |
| Pooled | 3,243 | 0.329 s | 0.314 s |

The 2025 checks include races that predate some training events. These historical replays test compatibility and transfer. The first genuinely prospective GP evaluation still lies ahead. [Lap errors](results/extra_lap_scores.csv) · [Pit checks](results/extra_pit_audit.csv) · [Inventory scenarios](results/extra_pit_decisions.csv)

At Sakhir in 2025 the Medium-start model with a spare Medium and one fresh Hard favored stops on laps 20 and 40. The first-stop range was 17–23 under the [stress test](PIT.md). Re-estimate before using those numbers elsewhere. Weather, event-specific tyre restrictions, wear, traffic and cautions can invalidate the comparison. The archived 2026 Bahrain event took place at [Sepang](https://www.fia.com/news/f1-verstappen-wins-dramatic-bahrain-grand-prix-malaysia-ahead-antonelli-and-hamilton), so it cannot provide Sakhir lap history.
