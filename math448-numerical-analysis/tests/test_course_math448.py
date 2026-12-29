"""Project-local MATH 448 tests. Authored by Grok Bot."""

from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]


def test_root_math448_module_loads() -> None:
    ns = runpy.run_path(str(ROOT / "tests" / "test_math448.py"))
    ns["test_verified_nba_snapshot"]()
    ns["test_interpolation_and_runge"]()
    ns["test_quadrature_orders_and_outputs"]()
