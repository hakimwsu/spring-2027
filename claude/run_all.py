"""Rebuild every result and chart in this folder from the saved data. Written by Claude.

Takes about two minutes. It does not download anything, and it does not touch the frozen 2027 forecast
or the live page (that is live/update.py).
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

STUDIES = [("f1", "analyze.py"), ("f1", "figures.py"), ("soccer", "analyze.py"), ("soccer", "forecast.py"), ("soccer", "figures.py"),
           ("nba", "analyze.py"), ("nba", "figures.py")]
CLASSES = [(f"classes/{c}", "project.py") for c in ("math448", "math453", "math464", "stat443", "stat512", "stat530")]

for folder, script in STUDIES + CLASSES:
    print(f"{folder}/{script}", flush=True)
    subprocess.run([sys.executable, script], cwd=HERE / folder, check=True, stdout=subprocess.DEVNULL)
print("Done. See README.md for the list of reports.")
