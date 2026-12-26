"""Fetch 2025 Hungarian Grand Prix race data from the public OpenF1 API.

Authored by Grok Bot.
Source: https://api.openf1.org/v1/
Race: FORMULA 1 LENOVO HUNGARIAN GRAND PRIX 2025, session_key=9928.
"""

from __future__ import annotations


import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


import json
import time
from typing import Any

import pandas as pd
import requests

from paths import DATA

SESSION_KEY = 9928
BASE = "https://api.openf1.org/v1"
HEADERS = {"User-Agent": "spring-2027-grok-bot/1.0 (academic sports analytics)"}


def get_json(endpoint: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    url = f"{BASE}/{endpoint}"
    for attempt in range(5):
        response = requests.get(url, params=params, headers=HEADERS, timeout=90)
        if response.status_code == 429:
            time.sleep(2 ** attempt)
            continue
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            raise RuntimeError(f"Unexpected payload from {url}: {type(payload)}")
        return payload
    raise RuntimeError(f"Rate-limited too many times for {url}")


def main() -> None:
    session = get_json("sessions", {"session_key": SESSION_KEY})[0]
    meeting = get_json("meetings", {"meeting_key": session["meeting_key"]})[0]
    drivers = pd.DataFrame(get_json("drivers", {"session_key": SESSION_KEY}))
    laps = pd.DataFrame(get_json("laps", {"session_key": SESSION_KEY}))
    stints = pd.DataFrame(get_json("stints", {"session_key": SESSION_KEY}))
    pits = pd.DataFrame(get_json("pit", {"session_key": SESSION_KEY}))
    weather = pd.DataFrame(get_json("weather", {"session_key": SESSION_KEY}))
    race_control = pd.DataFrame(get_json("race_control", {"session_key": SESSION_KEY}))
    results = pd.DataFrame(get_json("session_result", {"session_key": SESSION_KEY}))

    meta = {
        "source": "OpenF1 public API",
        "source_base_url": BASE,
        "session_key": SESSION_KEY,
        "meeting_key": session["meeting_key"],
        "season": session["year"],
        "session_name": session["session_name"],
        "meeting_name": meeting["meeting_name"],
        "meeting_official_name": meeting["meeting_official_name"],
        "circuit": session["circuit_short_name"],
        "location": session["location"],
        "country": session["country_name"],
        "date_start_utc": session["date_start"],
        "n_drivers": int(drivers["driver_number"].nunique()),
        "n_laps_raw": int(len(laps)),
        "n_stints": int(len(stints)),
        "n_pits": int(len(pits)),
        "endpoints": {
            "sessions": f"{BASE}/sessions?session_key={SESSION_KEY}",
            "laps": f"{BASE}/laps?session_key={SESSION_KEY}",
            "stints": f"{BASE}/stints?session_key={SESSION_KEY}",
            "pit": f"{BASE}/pit?session_key={SESSION_KEY}",
            "weather": f"{BASE}/weather?session_key={SESSION_KEY}",
            "race_control": f"{BASE}/race_control?session_key={SESSION_KEY}",
            "drivers": f"{BASE}/drivers?session_key={SESSION_KEY}",
            "session_result": f"{BASE}/session_result?session_key={SESSION_KEY}",
        },
    }

    drivers.to_csv(DATA / "drivers.csv", index=False)
    laps.to_csv(DATA / "laps_raw.csv", index=False)
    stints.to_csv(DATA / "stints.csv", index=False)
    pits.to_csv(DATA / "pits.csv", index=False)
    weather.to_csv(DATA / "weather.csv", index=False)
    race_control.to_csv(DATA / "race_control.csv", index=False)
    results.to_csv(DATA / "session_result.csv", index=False)
    (DATA / "session_meta.json").write_text(json.dumps(meta, indent=2) + "\n")

    print(f"Fetched {meta['meeting_official_name']}")
    print(f"laps={len(laps)} stints={len(stints)} pits={len(pits)} drivers={len(drivers)}")
    print(f"Wrote raw tables to {DATA}")


if __name__ == "__main__":
    main()
