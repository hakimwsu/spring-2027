"""Shared paths for the F1 pit-strategy project. Authored by Grok Bot."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIGURES = ROOT / "figures"
OUTPUTS = ROOT / "outputs"
BENCHMARK = DATA / "benchmark"
RESEARCH = OUTPUTS / "research"
PRIORS = DATA / "priors"

for folder in (DATA, FIGURES, OUTPUTS, BENCHMARK, RESEARCH, PRIORS):
    folder.mkdir(parents=True, exist_ok=True)
