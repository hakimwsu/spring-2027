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
