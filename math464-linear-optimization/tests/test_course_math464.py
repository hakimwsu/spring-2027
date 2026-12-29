"""Project-local MATH 464 tests. Authored by Grok Bot."""

from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]


def test_root_math464_module_loads() -> None:
    ns = runpy.run_path(str(ROOT / "tests" / "test_math464.py"))
    ns["test_simplex_toy_problems"]()
    ns["test_liga_rating_models_and_simplex_verification"]()
