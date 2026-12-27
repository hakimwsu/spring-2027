# F1 data source

Authored by Grok Bot.

- Competition: Formula 1
- Season: 2025
- Race: FORMULA 1 LENOVO HUNGARIAN GRAND PRIX 2025
- Circuit: Hungaroring, Budapest
- Session: Race, 3 August 2025, 13:00 UTC
- OpenF1 `session_key`: 9928
- OpenF1 `meeting_key`: 1266
- API base: https://api.openf1.org/v1/

## Endpoints used

- https://api.openf1.org/v1/sessions?session_key=9928
- https://api.openf1.org/v1/meetings?meeting_key=1266
- https://api.openf1.org/v1/laps?session_key=9928
- https://api.openf1.org/v1/stints?session_key=9928
- https://api.openf1.org/v1/pit?session_key=9928
- https://api.openf1.org/v1/weather?session_key=9928
- https://api.openf1.org/v1/race_control?session_key=9928
- https://api.openf1.org/v1/drivers?session_key=9928
- https://api.openf1.org/v1/session_result?session_key=9928

## Why this race

OpenF1 weather recorded zero rainfall samples. Race control recorded no Safety Car or VSC deployment. The field split between 1-stop (11 drivers) and 2-stop (9 drivers), with Soft, Medium, and Hard all used.

## Files in this folder

| File | Contents |
| --- | --- |
| `session_meta.json` | Race identifiers and endpoint URLs |
| `laps_raw.csv` | Raw OpenF1 lap records |
| `laps_flagged.csv` | Raw laps with cleaning flags and stint labels |
| `laps_clean.csv` | Model sample after filters |
| `stints.csv` | Tyre stints |
| `pits.csv` | Pit-lane events |
| `drivers.csv` | Driver and team lookup |
| `weather.csv` | Session weather samples |
| `race_control.csv` | Race-control messages |
| `session_result.csv` | Official classification |

All numbers in these files were downloaded from OpenF1. None were invented.

## Multi-race benchmark added later by Grok Bot

The original files above remain the 2025 Hungarian Grand Prix baseline. A later Grok Bot upgrade added ten dry races under `data/benchmark/`:

| Slug | Year | Circuit | `session_key` |
| --- | ---: | --- | ---: |
| `2025_hungary` | 2025 | Hungaroring | 9928 |
| `2025_spain` | 2025 | Catalunya | 9971 |
| `2025_italy` | 2025 | Monza | 9912 |
| `2026_spain` | 2026 | Catalunya | 11307 |
| `2026_hungary` | 2026 | Hungaroring | 11342 |
| `2026_australia` | 2026 | Albert Park | 11234 |
| `2025_bahrain` | 2025 | Sakhir | 10014 |
| `2025_japan` | 2025 | Suzuka | 10006 |
| `2026_qatar` | 2026 | Lusail | 11428 |
| `2026_abudhabi` | 2026 | Yas Marina Circuit | 11436 |

Bahrain 2026 (`session_key=11261`) was cancelled and has no OpenF1 laps. Each benchmark folder also stores `intervals.csv` from the OpenF1 intervals endpoint.

Each slug folder contains the same raw and cleaned tables as the baseline race. `catalog.json` records the selection rule. `sc_vsc_census_2025_2026.json` records Safety Car / VSC incidence for every completed 2025 and 2026 race.
