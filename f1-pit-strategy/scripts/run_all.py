"""Run the full F1 pit-strategy pipeline. Authored by Grok Bot."""

from __future__ import annotations


import subprocess
import sys
from pathlib import Path

SCRIPTS = [
    "01_fetch_data.py",
    "02_clean_laps.py",
    "03_fit_lap_model.py",
    "04_optimize_strategy.py",
    "05_make_figures.py",
]


def main() -> None:
    here = Path(__file__).resolve().parent
    for name in SCRIPTS:
        print(f"\n===== {name} =====")
        subprocess.run([sys.executable, str(here / name)], check=True, cwd=str(here))


if __name__ == "__main__":
    main()
