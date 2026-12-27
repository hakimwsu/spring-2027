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
    "06_fetch_benchmark.py",
    "07_fit_research_models.py",
    "08_monte_carlo.py",
    "09_research_figures.py",
    "10_preseason_maxout.py",
    "11_oos_validation.py",
]


def main() -> None:
    here = Path(__file__).resolve().parent
    for name in SCRIPTS:
        print(f"\n===== {name} =====")
        subprocess.run([sys.executable, str(here / name)], check=True, cwd=str(here))
    print("\n===== run_race_pipeline.py 2027 readiness check =====")
    subprocess.run(
        [sys.executable, str(here / "run_race_pipeline.py"), "--year", "2027", "--gp", "bahrain"],
        check=True,
        cwd=str(here),
    )


if __name__ == "__main__":
    main()
