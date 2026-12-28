"""Results for the class projects, and the part of each page that updates daily. Written by Claude."""

import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
LIVE = HERE.parent / "live"
LEAGUES = ("NBA", "Liga Portugal")


def load(league, live=False):
    """One row per game of 2026-27: date, home, away, margin (home minus away) and home_court.

    The studies use the copies in data/, which stop on 27 December 2026 so the reports never change.
    The daily update passes live=True to use everything so far. For soccer, chances is the same margin
    measured in the value of the shots taken instead of goals.
    """
    if league == "NBA":
        g = pd.read_csv(LIVE / "nba_season.csv" if live else HERE / "data/nba.csv", parse_dates=["date"])
        g["margin"], g["home_court"] = g.home_points - g.away_points, 1 - g.neutral
    else:
        g = pd.read_csv(LIVE / "soccer_matches.csv" if live else HERE / "data/liga.csv", parse_dates=["date"])
        g["margin"], g["home_court"] = g.home_goals - g.away_goals, 1
        g["chances"] = g.home_chance_value - g.away_chance_value
    return g


def teams(g):
    return sorted(set(g.home) | set(g.away))


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]


def record(*parts):
    """A record such as 28–6, with invisible joiners so a phone never splits it over two lines."""
    return "–\u2060".join(map(str, parts))


def put_daily(page, lines):
    """Replace the part of a page between the two daily markers."""
    text = page.read_text()
    new = "<!-- daily: rewritten by live/update.py -->\n" + "\n".join(lines) + "\n<!-- end daily -->"
    out, n = re.subn(r"<!-- daily.*?<!-- end daily -->", lambda _: new, text, flags=re.S)
    assert n == 1, f"{page} needs exactly one daily block"
    if out != text:
        page.write_text(out)
