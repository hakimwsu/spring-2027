"""GPT | Apply the stored lap model and the pit audit to one finished dry GP."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

import pandas as pd
if __package__:
    from . import inputs, laps, pit
else:
    import inputs, laps, pit


def check(source, circuit, distance, out, year=None):
    # Accept either a benchmark race or a single run_race_pipeline.py output.
    data = source / "data" if (source / "data/session_meta.json").exists() else source
    meta = json.loads((data / "session_meta.json").read_text(encoding="utf-8"))
    if meta["session_name"] != "Race" or meta["circuit"].casefold() != circuit.casefold():
        raise ValueError("Check circuit identity and Grand Prix session. Sprints are separate.")
    if year is not None and int(meta["season"]) != year:
        raise ValueError("Unexpected season. Check that the race data are current.")
    df = laps.prepare(data)
    rc = pd.read_csv(data / "race_control.csv")
    if (not df.session_key.eq(meta["session_key"]).all() or len(df) != meta["n_laps_raw"]
            or not rc.session_key.eq(meta["session_key"]).all()
            or df.lap_number.max() != distance or not rc.flag.eq("CHEQUERED").any()):
        raise ValueError("Incomplete session, distance mismatch or missing chequered flag")
    if (df.compound.isin(["INTERMEDIATE", "WET"]).any() or rc.flag.eq("RED").any()):
        raise ValueError("Hold wet or red-flag sessions for separate analysis")
    weather = data / "weather.csv"
    if weather.exists():
        samples = pd.read_csv(weather)
        if (samples.empty or not samples.rainfall.eq(0).all()
                or not samples.session_key.eq(meta["session_key"]).all()):
            raise ValueError("Weather observations are missing, for another session or show rain")
    tag = f"{int(meta['season'])}_session_{int(meta['session_key'])}"
    w = laps.windows(df)
    weights = json.loads((inputs.HERE / "results/lap_weights.json").read_text(encoding="utf-8"))
    w["robust"] = laps.predict(w, weights)
    results = pd.DataFrame(laps.score(w, tag))
    out.mkdir(parents=True, exist_ok=False)
    results.to_csv(out / "lap_scores.csv", index=False)
    pd.DataFrame(laps.piastri(df, tag)).to_csv(out / "car81_5_7.csv", index=False)
    # Reuse the pit model's folder convention without changing the upstream run.
    with tempfile.TemporaryDirectory() as work:
        base = Path(work) / "f1-pit-strategy/data/benchmark" / tag
        base.mkdir(parents=True)
        for file in ("laps_flagged.csv", "pits.csv", "race_control.csv", "pit_loss_events.csv"):
            path = data / file
            if file == "pit_loss_events.csv" and not path.exists():
                path = source / file
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f"Lap scores saved. Pit analysis held for missing {file}")
            shutil.copyfile(path, base / file)
        if not pd.read_csv(base / "pits.csv").session_key.eq(meta["session_key"]).all():
            raise ValueError("Pit session mismatch")
        pit.run(Path(work), out)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--circuit", required=True, help="Expected OpenF1 circuit_short_name")
    p.add_argument("--distance", type=int, required=True, help="Confirmed race distance")
    p.add_argument("--year", type=int, help="Require this season, even on a repeat circuit")
    p.add_argument("--dry", required=True, action="store_true", help="Confirm dry conditions")
    p.add_argument("--out", required=True, type=Path, help="New output directory")
    a = p.parse_args()
    print(check(a.folder, a.circuit, a.distance, a.out, year=a.year).to_string(index=False))
    print(pd.read_csv(a.out / "pit_audit.csv").to_string(index=False))
