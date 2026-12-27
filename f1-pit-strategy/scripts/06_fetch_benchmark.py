"""Fetch and clean the multi-race OpenF1 benchmark.

Authored by Grok Bot.

Races are dry Grands Prix from 2025 and 2026 spanning high- and low-degradation
circuits. Every number is downloaded from OpenF1. Nothing is imputed by hand.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json

from f1_lib import (
    BENCHMARK_RACES,
    census_sc_vsc,
    clean_session_laps,
    estimate_pit_loss,
    fetch_session_tables,
    write_session_tables,
)
from paths import BENCHMARK, RESEARCH


def process_race(spec: dict, refresh: bool = False) -> dict:
    dest = BENCHMARK / spec["slug"]
    dest.mkdir(parents=True, exist_ok=True)
    raw_ready = (dest / "laps_raw.csv").exists() and (dest / "session_meta.json").exists()
    if refresh or not raw_ready:
        tables = fetch_session_tables(int(spec["session_key"]))
        meta = write_session_tables(dest, tables, extra_meta=spec)
    else:
        import pandas as pd
        from f1_lib import get_json

        tables = {
            "laps": pd.read_csv(dest / "laps_raw.csv"),
            "stints": pd.read_csv(dest / "stints.csv"),
            "pits": pd.read_csv(dest / "pits.csv"),
            "drivers": pd.read_csv(dest / "drivers.csv"),
            "race_control": pd.read_csv(dest / "race_control.csv"),
            "weather": pd.read_csv(dest / "weather.csv"),
        }
        meta = json.loads((dest / "session_meta.json").read_text())
        if (dest / "intervals.csv").exists():
            tables["intervals"] = pd.read_csv(dest / "intervals.csv")
        else:
            tables["intervals"] = pd.DataFrame(get_json("intervals", {"session_key": int(spec["session_key"])}))
            tables["intervals"].to_csv(dest / "intervals.csv", index=False)

    flagged, clean, summary = clean_session_laps(
        tables["laps"],
        tables["stints"],
        tables["pits"],
        tables["drivers"],
        tables["race_control"],
        tables["weather"],
    )
    flagged.to_csv(dest / "laps_flagged.csv", index=False)
    clean.to_csv(dest / "laps_clean.csv", index=False)
    pit_detail, pit_summary = estimate_pit_loss(flagged, tables["pits"], clean)
    if not pit_detail.empty:
        pit_detail.to_csv(dest / "pit_loss_events.csv", index=False)
    summary["pit_loss"] = pit_summary
    summary["meta"] = meta
    summary["slug"] = spec["slug"]
    summary["prior_deg_class"] = spec["prior_deg_class"]
    (dest / "clean_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{spec['slug']}: clean={summary['clean_laps']} rain={summary['rainfall_samples']} pits={pit_summary['n_plausible']}")
    return summary


def main() -> None:
    refresh = "--refresh" in sys.argv
    summaries = [process_race(spec, refresh=refresh) for spec in BENCHMARK_RACES]
    census_path = BENCHMARK / "sc_vsc_census_2025_2026.json"
    if refresh or not census_path.exists():
        census = census_sc_vsc((2025, 2026))
        census_path.write_text(json.dumps(census, indent=2) + "\n")
    else:
        census = json.loads(census_path.read_text())
    catalog = {
        "source": "OpenF1 public API",
        "selection_rule": (
            "Dry Grands Prix with zero OpenF1 rainfall samples. The set includes "
            "Bahrain 2025 because Sakhir is on the 2027 calendar; Bahrain 2026 was "
            "cancelled and has no OpenF1 laps. High/medium/low labels are priors only."
        ),
        "races": BENCHMARK_RACES,
        "summaries": summaries,
        "sc_vsc_census": {
            k: census[k]
            for k in census
            if k != "races"
        },
    }
    (BENCHMARK / "catalog.json").write_text(json.dumps(catalog, indent=2, default=str) + "\n")
    (RESEARCH / "benchmark_catalog.json").write_text(json.dumps(catalog, indent=2, default=str) + "\n")
    print(f"Wrote benchmark catalog for {len(summaries)} races")
    print(
        "SC/VSC census:",
        census["n_sc_or_vsc"],
        "/",
        census["n_races"],
        "races; dry",
        census["n_dry_sc_or_vsc"],
        "/",
        census["n_dry"],
    )


if __name__ == "__main__":
    main()
