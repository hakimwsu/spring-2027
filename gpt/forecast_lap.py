"""GPT | Record a next-lap forecast using only three verified consecutive laps."""
import argparse
from datetime import datetime, timezone
import json
from math import isfinite
from pathlib import Path
from statistics import mean, median

WEIGHTS = Path(__file__).resolve().parent / "results/lap_weights.json"


def calculate(times, weights):
    if len(times) != 3 or not all(isfinite(v) and v > 0 for v in times):
        raise ValueError("Need three valid durations in seconds")
    a, b, c = times
    def clamp(value, limit):
        return max(-limit, min(value, limit))
    add = (weights["intercept"] + weights["old_minus_last"] * clamp(a-c, 2)
           + weights["middle_minus_last"] * clamp(b-c, 2))
    return dict(last=c, median3=median(times), mean3=mean(times),
                robust=c+clamp(add, 1))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--session", required=True, help="Year, circuit and session or OpenF1 session ID")
    p.add_argument("--driver", required=True)
    p.add_argument("--lap", type=int, required=True, help="Last completed lap, minimum 4")
    p.add_argument("--times", nargs=3, required=True, type=float, help="Oldest to newest in seconds")
    p.add_argument("--clear", action="store_true", required=True,
                   help="Confirm consecutive complete green laps without pit involvement")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.lap < 4:
        p.error("Lap one cannot supply pace history")
    weights = json.loads(WEIGHTS.read_text(encoding="utf-8"))
    preds = calculate(a.times, weights)
    row = dict(recorded_utc=datetime.now(timezone.utc).isoformat(), session=a.session,
               driver=a.driver, through_lap=a.lap, times_s=a.times, target=a.lap+1,
               condition="complete racing lap free of pits and SC/VSC",
               prediction_s=preds, model=weights)
    if a.lap == 4:
        row["fixed_5_to_7_s"] = {k: preds[k] for k in ("last", "mean3", "median3")}
    a.out.parent.mkdir(exist_ok=True, parents=True)
    with a.out.open("x", encoding="utf-8") as f:
        json.dump(row, f, indent=2)
        f.write("\n")
    print(json.dumps(row, indent=2))


if __name__ == "__main__":
    main()
