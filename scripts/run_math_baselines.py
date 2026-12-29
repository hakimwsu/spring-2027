"""Run the MATH 448/453/464 baselines and verification tests.

Authored by Grok Bot.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    for project in (
        "math448-numerical-analysis",
        "math453-graph-theory",
        "math464-linear-optimization",
    ):
        print(f"\n########## {project} ##########")
        script = ROOT / project / "scripts" / "run_all.py"
        subprocess.run([sys.executable, str(script)], check=True)
    print("\n########## verification tests ##########")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            str(ROOT / "tests" / "test_invariants.py"),
            str(ROOT / "tests" / "test_math448.py"),
            str(ROOT / "tests" / "test_math453.py"),
            str(ROOT / "tests" / "test_math464.py"),
            str(ROOT / "math448-numerical-analysis" / "tests" / "test_course_math448.py"),
            str(ROOT / "math453-graph-theory" / "tests" / "test_course_math453.py"),
            str(ROOT / "math464-linear-optimization" / "tests" / "test_course_math464.py"),
            "-q",
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
