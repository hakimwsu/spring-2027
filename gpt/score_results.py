"""Score the 28 archived Liga forecasts with confirmed final scores only.

python gpt/score_results.py --template finals.csv
python gpt/score_results.py finals.csv --out gpt/work/dec27

Use a cumulative file. Omitted matches and two blank goal cells stay pending.
This offline scorer cannot verify whether a supplied score is final.
"""
import argparse
import csv
import math
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parent / "results" / "liga_fixtures.csv"
NAMES = ["official_id", "home", "away"]
GOALS = ["home_goals", "away_goals"]
MODELS = ["prior", "form", "passing", "concentration"]
ORDER = "HDA"
PROBS = [f"{model}_{c}" for model in MODELS for c in ORDER]
STATUS = NAMES + ["match_id", "kickoff_utc", "status"] + GOALS + ["actual"]
SCORES = ["target", "model", "n", "log_loss", "brier", "accuracy"]


def read_csv(path, required, exact=False):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if (len(fields) != len(set(fields)) or not set(required) <= set(fields)
                or (exact and len(fields) != len(required))):
            raise ValueError(f"Expected columns in {path}: {', '.join(required)}")
        rows = {}
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Wrong column count at {path} line {reader.line_num}")
            row = {k: v.strip() for k, v in row.items()}
            key = row["official_id"]
            if not all(row[k] for k in NAMES) or key in rows:
                raise ValueError(f"Missing identity or duplicate fixture at {path} line {reader.line_num}")
            rows[key] = row
        return rows


def archive(path=ARCHIVE):
    board = read_csv(path, NAMES + ["match_id", "kickoff_utc"] + PROBS)
    ids = {r["match_id"] for r in board.values()}
    if len(board) != 28 or len(ids) != 28 or "" in ids:
        raise ValueError("Expected 28 distinct archived fixtures")
    for key, row in board.items():
        for model in MODELS:
            p = [float(row[f"{model}_{c}"]) for c in ORDER]
            if not all(0 <= v <= 1 for v in p) or abs(sum(p) - 1) > 1e-7:
                raise ValueError(f"Invalid archived probabilities for {key}, {model}")
    return board


def metrics(matches):
    # Match liga.metrics, including its three-class sum and H/D/A tie ordering.
    for model in MODELS:
        loss = brier = hits = 0
        for row in matches:
            p = [float(row[f"{model}_{c}"]) for c in ORDER]
            y = ORDER.index(row["actual"])
            loss -= math.log(max(p[y], 1e-15))
            brier += sum((v - (i == y))**2 for i, v in enumerate(p))
            hits += p.index(max(p)) == y
        n = len(matches)
        if n:
            yield dict(target="home_draw_away", model=model, n=n, log_loss=loss/n,
                       brier=brier/n, accuracy=hits/n)


def evaluate(board, path):
    finals = read_csv(path, NAMES + GOALS, exact=True)
    unknown = finals.keys() - board.keys()
    if unknown:
        raise ValueError(f"Unknown fixture IDs: {sorted(unknown)}")
    status, matches = [], []
    for key, forecast in board.items():
        row = dict(forecast, status="pending", home_goals="", away_goals="", actual="")
        status.append(row)
        if key not in finals:
            continue
        final = finals[key]
        if any(final[k] != forecast[k] for k in NAMES):
            raise ValueError(f"Home or away team mismatch for {key}")
        pair = [final[k] for k in GOALS]
        if not any(pair):
            continue
        if not all(g.isascii() and g.isdigit() for g in pair):
            raise ValueError(f"Enter two nonnegative integer goals or leave both blank for {key}")
        h, a = map(int, pair)
        row.update(status="scored", home_goals=h, away_goals=a,
                   actual="H" if h > a else "A" if h < a else "D")
        matches.append(row)
    return status, matches, list(metrics(matches))


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("finals", nargs="?", type=Path, help="CSV of confirmed results")
    parser.add_argument("--out", type=Path, help="New directory for this check")
    parser.add_argument("--template", type=Path, help="Create a blank result sheet and exit")
    args = parser.parse_args(argv)
    if args.template and (args.finals or args.out):
        parser.error("Use --template alone")
    if not args.template and not (args.finals and args.out):
        parser.error("Provide a result CSV and --out, or use --template")
    try:
        board = archive()
        if args.template:
            write_csv(args.template, NAMES + GOALS, board.values())
            return
        status, matches, scores = evaluate(board, args.finals)
        args.out.mkdir(parents=True, exist_ok=False)
        write_csv(args.out / "status.csv", STATUS, status)
        write_csv(args.out / "matches.csv", STATUS + PROBS, matches)
        write_csv(args.out / "scores.csv", SCORES, scores)
        print(f"{len(matches)} scored, {len(board)-len(matches)} pending. See {args.out}")
    except (OSError, csv.Error, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
