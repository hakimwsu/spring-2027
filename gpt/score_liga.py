"""GPT | Score the saved 28-fixture batch without refitting or modifying a forecast."""
from pathlib import Path
import argparse
import pandas as pd
if __package__:
    from .liga import HERE, load, metrics
else:
    from liga import HERE, load, metrics


def evaluate(saved, current):
    board = pd.read_csv(saved / "liga_fixtures.csv")
    sides = pd.read_csv(saved / "liga_passing.csv")
    fixtures, stats = current
    if (board.match_id.duplicated().any() or sides.duplicated(["match_id", "team_id"]).any()
            or set(sides.match_id) != set(board.match_id) or len(board) != 28):
        raise ValueError("Incomplete or duplicate forecast IDs")
    outcome, passing, status = [], [], []
    for r in board.to_dict("records"):
        match = r["match_id"]
        result = fixtures[fixtures.match_id == match]
        clubs = sides[sides.match_id == match].sort_values("team_id")
        if len(clubs) != 2 or set(clubs.team) != {r["home"], r["away"]}:
            raise ValueError(f"Check forecast team IDs for {match}")
        row = dict(official_id=r["official_id"], match_id=match, home=r["home"], away=r["away"])
        status.append(row)
        if result.empty:
            row["status"] = "missing_id"
            continue
        f = result.iloc[0]
        if (f.home_team_id != clubs.loc[clubs.team == r["home"], "team_id"].item() or
                f.away_team_id != clubs.loc[clubs.team == r["away"], "team_id"].item()):
            raise ValueError(f"Home/away team mismatch in {match}")
        if f.match_status != "Played":
            row["status"] = "pending"
            continue
        if f.date <= pd.Timestamp("2026-12-26"):
            raise ValueError("Match date precedes the forward experiment")
        row.update(status="scored", actual_date=f.date.strftime("%Y-%m-%d"))
        delta = f.home_score - f.away_score
        r["actual"] = "H" if delta > 0 else "A" if delta < 0 else "D"
        outcome.append(r)
        for team in clubs.to_dict("records"):
            s = stats[match, team["team_id"]]
            p = team["leader_id"]
            team.update(attempts=s["attempts"], accuracy=s["accuracy"], top_share=s["top_share"],
                        appeared=p in s["counts"], hit=s["counts"].get(p, 0)==max(s["counts"].values()))
            passing.append(team)
    out = {"status": pd.DataFrame(status)}
    if outcome:
        m, t = pd.DataFrame(outcome), pd.DataFrame(passing)
        out.update(matches=m, teams=t, scores=metrics(m, t))
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("season", type=Path, help="Folder with updated 2026_2027 fixtures and player CSVs")
    p.add_argument("--out", type=Path, required=True, help="New directory for this check")
    args = p.parse_args()
    results = evaluate(HERE / "results", load(args.season, "2026_2027"))
    args.out.mkdir(parents=True, exist_ok=False)
    for name, frame in results.items():
        frame.to_csv(args.out / f"{name}.csv", index=False)
    print(results["status"].status.value_counts())
    if "scores" in results:
        print(results["scores"].to_string(index=False))
