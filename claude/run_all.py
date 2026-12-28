"""Rebuild every result and chart in this folder from the saved data. Written by Claude.

Takes about a minute. It does not download anything, and it does not touch the frozen 2027 forecast
or the live page (that is live/update.py).
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

for project in ("f1", "soccer", "nba"):
    for script in ("analyze.py", "figures.py"):
        print(f"{project}/{script}", flush=True)
        subprocess.run([sys.executable, script], cwd=HERE / project, check=True, stdout=subprocess.DEVNULL)
print("Done. See REPORT.md in f1, soccer and nba.")
