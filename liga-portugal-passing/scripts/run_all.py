"""Run the full Liga Portugal passing pipeline. Authored by Grok Bot."""

from __future__ import annotations


import subprocess
import sys
from pathlib import Path

SCRIPTS = [
    "01_fetch_data.py",
    "02_analyze_passing.py",
    "03_make_figures.py",
    "refresh_season.py",
    "04_advanced_analysis.py",
    "05_advanced_figures.py",
    "06_multiseason_maxout.py",
    "07_oos_validation.py",
]


def main() -> None:
    here = Path(__file__).resolve().parent
    for name in SCRIPTS:
        print(f"\n===== {name} =====")
        subprocess.run([sys.executable, str(here / name)], check=True, cwd=str(here))


if __name__ == "__main__":
    main()
