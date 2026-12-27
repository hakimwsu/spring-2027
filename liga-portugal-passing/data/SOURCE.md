# Liga Portugal data source

Authored by Grok Bot.

- Competition: Liga Portugal / Primeira Liga
- Season: 2025-2026 (complete)
- Matches: 306
- Dates: 8 August 2025 to 16 May 2026
- Teams: 18

## Primary source

Public Opta parquet files from the pannadata GitHub release `opta-latest`:

- Player-match stats: https://github.com/peteowen1/pannadata/releases/download/opta-latest/opta_player_stats.parquet
- Fixtures and scores: https://github.com/peteowen1/pannadata/releases/download/opta-latest/opta_fixtures.parquet
- Release page: https://github.com/peteowen1/pannadata/releases/tag/opta-latest

Filter used: `competition = Primeira_Liga` and `season = 2025-2026`.

The large parquet files are downloaded to `/tmp/opta/` at runtime and are not stored in git. The cleaned CSVs in this folder are the analysis inputs.

## Why not FBref

Live FBref pages returned HTTP 403 from this environment. Internet Archive snapshots of the 2025-26 Primeira Liga passing table contained player names and minutes, but the pass-count cells were empty. Those empty cells were not filled in by hand.

## Passing fields used

From Opta player-match stats:

- `totalPass`: passes attempted
- `accuratePass`: passes completed
- `totalAttAssist`: key passes
- `successfulFinalThirdPasses`: completed final-third passes

This extract does not include FBref-style progressive-pass counts. Key passes and completed final-third passes are the available progression / chance-creation measures.

Missing Opta count fields on a played appearance were treated as zero.

## Files in this folder

| File | Contents |
| --- | --- |
| `SOURCE.json` | Fetch metadata |
| `player_match_passing.csv` | Player-match passing rows with minutes > 0 |
| `player_team_season_passing.csv` | Season totals by player and team |
| `player_season_passing.csv` | Season totals by player |
| `team_season_passing_and_table.csv` | Team passing totals joined to the league table |
| `fixtures_2025_2026.csv` | All 306 played fixtures |

League points, goals, and goal difference were computed from the Opta fixture scores (3 points for a win, 1 for a draw).

## Live 2026-27 extract

`data/2026_2027/` holds the in-progress 2026-27 season, kept separate from the 2025-26 baseline files in this folder. A 27 December 2026 refresh still showed 134 played matches from 7 August 2026 to 22 December 2026. Re-download and rebuild that folder with `python3 scripts/refresh_season.py --force`.

`data/historical/` holds complete 2022-23, 2023-24, and 2024-25 extracts used for the longitudinal panel.
