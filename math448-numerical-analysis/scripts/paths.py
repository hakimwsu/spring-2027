"""Path helpers for MATH 448. Authored by Grok Bot."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PBP = DATA / "pbp"
OUTPUTS = ROOT / "outputs"
FIGURES = ROOT / "figures"
REPO = ROOT.parent
