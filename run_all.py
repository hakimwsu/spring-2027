"""Run both Spring 2027 project pipelines and verification tests. Authored by Grok Bot."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    for project in ("f1-pit-strategy", "liga-portugal-passing"):
        print(f"\n########## {project} ##########")
        script = ROOT / project / "scripts" / "run_all.py"
        subprocess.run([sys.executable, str(script)], check=True)
    print("\n########## verification tests ##########")
    subprocess.run([sys.executable, "-m", "pytest", str(ROOT / "tests" / "test_invariants.py"), "-q"], check=True)


if __name__ == "__main__":
    main()
