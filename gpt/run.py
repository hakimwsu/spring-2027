"""GPT | Rebuild the December snapshot in a separate directory."""
import argparse
from pathlib import Path

import inputs
import laps
import liga
import opening
import pit
import score_liga


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=inputs.HERE / ".inputs")
    p.add_argument("--download", action="store_true", help="Allow retrieval of missing pinned data")
    p.add_argument("--out", type=Path, default=inputs.HERE / "work/replay")
    args = p.parse_args()
    if args.out.resolve() == (inputs.HERE / "results").resolve():
        p.error("Choose a different folder to preserve the original predictions")
    root = inputs.resolve(args.cache, args.download)
    print(f"Verified {len(inputs.MANIFEST['files'])} source files")
    args.out.mkdir(parents=True, exist_ok=True)
    laps.run(root, args.out)
    pit.run(root, args.out)
    liga.run(root, args.out)
    opening.run(root, args.out)
    state = score_liga.evaluate(args.out, liga.load(root / "liga-portugal-passing/data/2026_2027",
                                                   "2026_2027"))
    if not state["status"].status.eq("pending").all():
        raise ValueError("Expected only unplayed fixtures in the frozen batch")
    print("Rebuilt both sports. All 28 future fixtures pending at snapshot.")
    print(f"Results in {args.out}")


if __name__ == "__main__":
    main()
