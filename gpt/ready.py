"""GPT | Rehearse both projects against pinned source files without changing predictions."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pandas as pd

import inputs
import race_check

HERE = inputs.HERE
ADDITIONAL = json.loads((HERE / "extra_races.json").read_text(encoding="utf-8"))
RACES = {
    "2025_bahrain": ("Sakhir", 57),
    "2025_japan": ("Suzuka", 53),
    "2026_qatar": ("Lusail", 58),
    "2026_abudhabi": ("Yas Marina Circuit", 58),
}


def run_checks(extra, destination):
    tables = {"lap_scores": [], "pit_audit": [], "pit_decisions": []}
    for name, (circuit, distance) in RACES.items():
        src = extra / "f1-pit-strategy/data/benchmark" / name
        dest = destination / name
        race_check.check(src, circuit, distance, dest, year=int(name[:4]))
        for key, frames in tables.items():
            frame = pd.read_csv(dest / f"{key}.csv")
            frame.insert(0, "event", name)
            frames.append(frame)
    for key, frames in tables.items():
        rows = pd.concat(frames, ignore_index=True)
        rows.to_csv(destination / f"extra_{key}.csv", index=False, float_format="%.6f")
    scores = pd.concat(tables["lap_scores"])
    for name, rows in scores.groupby("model"):
        total = rows.scored.sum()
        if total != 3243 or rows.mae.isna().any():
            raise ValueError("The four pinned race coverage counts changed")
        print(f"{name:10} {total} driver-laps     MAE {(rows.mae*rows.scored).sum()/total:.4f} s")


def verify_archive(regenerated):
    for file in sorted((HERE / "results").glob("*.csv")):
        pd.testing.assert_frame_equal(pd.read_csv(file), pd.read_csv(regenerated / file.name),
                                      check_exact=False, rtol=1e-6, atol=1e-6)
    print("Saved CSVs and reconstructed values agree within rounding tolerance.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download", action="store_true", help="Fetch missing pinned inputs")
    p.add_argument("--cache", type=Path, default=HERE / ".inputs")
    p.add_argument("--extra", type=Path, help="Cache of the four additional races")
    args = p.parse_args()
    cache = inputs.resolve(args.cache, args.download)
    extra = inputs.resolve(args.extra or cache / "additional", args.download, manifest=ADDITIONAL)
    py = sys.executable
    with TemporaryDirectory() as tmp:
        check = Path(tmp)
        subprocess.run([py, str(HERE / "run.py"), "--cache", str(cache),
                        "--out", str(check)], check=True)
        run_checks(extra, check)
        verify_archive(check)
        subprocess.run([py, str(HERE / "score_results.py"), "--template",
                        str(check / "scores_in.csv")], check=True)
        subprocess.run([py, str(HERE / "score_results.py"), str(check / "scores_in.csv"),
                        "--out", str(check / "check_scores")], check=True)
        subprocess.run([py, "-m", "unittest", "discover", "-s", str(HERE)],
                       env={**os.environ, "GPT_CACHE": str(cache), "GPT_EXTRA": str(extra)}, check=True)
    print("Offline checks passed. Verify live access, event notices and final results separately.")


if __name__ == "__main__":
    main()
