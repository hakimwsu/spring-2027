"""GPT | Forecast opening-day team pass attempts using only the previous season."""
import argparse
from itertools import permutations
from pathlib import Path

import pandas as pd

if __package__:
    from . import liga
else:
    import liga


def prior(folder, season):
    games, stats = liga.load(folder, season)
    pairs = set(zip(games.home_team_id, games.away_team_id))
    teams = set(games.home_team_id) | set(games.away_team_id)
    if (len(teams) != 18 or len(games) != 306 or not games.match_status.eq("Played").all()
            or not games.season.eq(season.replace("_", "-")).all()
            or not games.competition.eq("Primeira_Liga").all()
            or pairs != set(permutations(teams, 2))):
        raise ValueError("Need a complete Primeira Liga season with all 306 played pairings")
    rows = []
    for r in games.itertuples():
        for side, team, opp in (("home", r.home_team_id, r.away_team_id),
                                ("away", r.away_team_id, r.home_team_id)):
            rows.append((side, team, opp, stats[r.match_id, team]["attempts"]))
    frame = pd.DataFrame(rows, columns=["side", "team", "opponent", "attempts"])
    return (frame.attempts.mean(), *(frame.groupby(k).attempts.mean().to_dict()
                                    for k in ["side", "team", "opponent"]))


def forecast(model, home, away):
    if not home or not away or home == away:
        raise ValueError("Supply two distinct team IDs")
    mean, venue, own, allowed = model
    for side, team, opp in (("home", home, away), ("away", away, home)):
        expected = venue[side] + .5*(own.get(team, mean)-mean) + .5*(allowed.get(opp, mean)-mean)
        yield dict(side=side, team_id=team, opponent_id=opp, returning=team in own,
                   opponent_returning=opp in own, league_mean=mean, prediction=expected)


def run(root: Path, out: Path):
    base = root / "liga-portugal-passing/data"
    model = prior(base, "2025_2026")
    games, stats = liga.load(base / "2026_2027", "2026_2027")
    opening = games[games.match_week.eq(1)]
    ids = set(opening.home_team_id) | set(opening.away_team_id)
    if len(opening) != 9 or len(ids) != 18 or not opening.match_status.eq("Played").all():
        raise ValueError("Opening round incomplete")
    rows = []
    for r in opening.itertuples():
        for pred in forecast(model, r.home_team_id, r.away_team_id):
            actual = stats[r.match_id, pred["team_id"]]["attempts"]
            rows.append(dict(date=r.date.date(), match_id=r.match_id, team=getattr(r, pred["side"]),
                             **pred, actual=actual, error_abs=abs(actual-pred["prediction"]),
                             baseline_abs=abs(actual-pred["league_mean"])))
    pd.DataFrame(rows).to_csv(out / "opening.csv", index=False, float_format="%.3f")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="2027/28 opener after the full 2026/27 season")
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--home", required=True, help="Verified Opta home team ID")
    parser.add_argument("--away", required=True, help="Verified Opta away team ID")
    args = parser.parse_args()
    model = prior(args.prior, "2026_2027")
    print(pd.DataFrame(forecast(model, args.home, args.away)).to_csv(
          index=False, float_format="%.3f"), end="")
