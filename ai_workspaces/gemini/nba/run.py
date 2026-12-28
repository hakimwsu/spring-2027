"""Rebuild all NBA outputs from the pinned games. No network or credentials."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from nba_evaluate import evaluate
from nba_figure import draw

HERE = Path(__file__).resolve().parent
LIVE = 2027


def summarize(predictions):
    """Describe the forecasts that changed, keeping the partial season separate."""
    groups, totals = [], []
    for label, df in (("complete", predictions[predictions.season < LIVE]),
                      ("partial", predictions[predictions.season == LIVE])):
        for (h, a), part in df.groupby(["home_b2b", "away_b2b"]):
            groups.append(dict(
                sample=label, home_b2b=h, away_b2b=a, n=len(part),
                home_wins=part.home_win.sum(), home_rate=part.home_win.mean(),
                mean_elo=part.p_elo.mean(), mean_rest=part.p_rest.mean(),
            ))
        y = df.home_win.to_numpy()
        flips = (df.p_elo >= 0.5) != (df.p_rest >= 0.5)
        for model in ("home", "elo", "rest"):
            p = df[f"p_{model}"].to_numpy()
            right = (p >= 0.5) == y
            totals.append(dict(
                sample=label, model=model, n=len(y), correct=right.sum(),
                accuracy=right.mean(), brier=np.mean((y - p) ** 2),
                log_loss=-np.where(y, np.log(p), np.log1p(-p)).mean(),
                elo_rest_disagreements=flips.sum(), correct_on_disagreements=right[flips].sum(),
            ))
    return {"schedule": pd.DataFrame(groups), "summary": pd.DataFrame(totals)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=HERE / "results")
    args = parser.parse_args()
    games = pd.read_csv(HERE / "data/games.csv", dtype={"game_id": str})
    tables = evaluate(games)
    tables.update(summarize(tables["predictions"]))
    args.out_dir.mkdir(exist_ok=True, parents=True)
    for name, frame in tables.items():
        frame.to_csv(args.out_dir / f"{name}.csv", index=False, float_format="%.10g",
                     lineterminator="\n")
    draw(tables, args.out_dir / "nba_rest.png")
    print(tables["summary"].to_string(index=False))
    print(tables["comparisons"].to_string(index=False))


if __name__ == "__main__":
    main()
