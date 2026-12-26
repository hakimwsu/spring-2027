"""Refresh Liga Portugal Opta extracts for 2025-26 and live 2026-27.

Authored by Grok Bot.

    python3 liga-portugal-passing/scripts/refresh_season.py
    python3 liga-portugal-passing/scripts/refresh_season.py --force
    python3 liga-portugal-passing/scripts/refresh_season.py --rebuild-2025
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from liga_lib import TEAM_MAP_2025, TEAM_MAP_2026, write_season_extract
from paths import DATA, DATA_2026, OUTPUTS_ADV


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh Primeira Liga Opta extracts.")
    parser.add_argument("--force", action="store_true", help="Re-download pannadata parquet files.")
    parser.add_argument(
        "--rebuild-2025",
        action="store_true",
        help="Also rewrite the original 2025-26 CSVs. Default leaves those baseline files unchanged.",
    )
    args = parser.parse_args()

    payload = {}
    if args.rebuild_2025:
        payload["2025-2026"] = write_season_extract("2025-2026", DATA, TEAM_MAP_2025, force=args.force)
    meta_2026 = write_season_extract("2026-2027", DATA_2026, TEAM_MAP_2026, force=args.force)
    payload["2026-2027"] = meta_2026
    (OUTPUTS_ADV / "refresh_status.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
