"""Shared paths for the Liga Portugal passing project. Authored by Grok Bot."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIGURES = ROOT / "figures"
OUTPUTS = ROOT / "outputs"
CACHE = Path("/tmp/opta")

for folder in (DATA, FIGURES, OUTPUTS, CACHE):
    folder.mkdir(parents=True, exist_ok=True)
