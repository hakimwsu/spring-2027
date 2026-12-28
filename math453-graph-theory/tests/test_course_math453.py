"""Project-local MATH 453 tests. Authored by Grok Bot."""

from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]


def test_root_math453_module_loads() -> None:
    ns = runpy.run_path(str(ROOT / "tests" / "test_math453.py"))
    ns["test_scc_and_cycles_on_toy_graph"]()
    ns["test_live_league_outputs"]()
