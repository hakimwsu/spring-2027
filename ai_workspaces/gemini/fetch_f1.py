"""Export F1 race laps, tyres, and pit stops into ``data/f1/`` matching ``SPEC.md``.

Default mode (``--source openf1-local``) reads the existing committed OpenF1
datasets in ``f1-pit-strategy/data/`` (including ``benchmark/2025_hungary``)
without requiring network access or Formula 1 account credentials.

An optional ``--source fastf1`` mode is also provided for users who have
configured FastF1's Formula 1 account authentication (``F1_USERNAME`` and
``F1_PASSWORD``, or ``FASTF1_AUTH_METHOD=browser``).

Examples:
    # Export the 2025 Hungarian GP baseline from local OpenF1 data
    python ai_workspaces/gemini/fetch_f1.py --race 2025_hungary

    # Export all 10 dry benchmark races from local OpenF1 data
    python ai_workspaces/gemini/fetch_f1.py --all

    # Optional FastF1 download (requires F1 account credentials)
    python ai_workspaces/gemini/fetch_f1.py --source fastf1 --year 2025 --gp Hungary --session R
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OPENF1_ROOT = REPO_ROOT / "f1-pit-strategy" / "data"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "data" / "f1"
DEFAULT_CACHE_DIR = DEFAULT_OUTPUT_DIR / "cache"

SPEC_COLUMNS = [
    "year",
    "grand_prix",
    "circuit",
    "session_type",
    "source",
    "session_key",
    "driver",
    "driver_number",
    "team",
    "lap_number",
    "stint",
    "compound",
    "tyre_life",
    "lap_time_s",
    "sector_1_s",
    "sector_2_s",
    "sector_3_s",
    "is_pit_in_lap",
    "is_pit_out_lap",
    "pit_stop_number",
    "pit_lane_duration_s",
    "pit_stop_duration_s",
    "empirical_pit_loss_s",
    "is_sc_vsc_lap",
    "is_lap_1",
    "is_outlier_107",
    "keep_for_model",
]


def _slugify(value: str | int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")
    return slug or "session"


def _to_bool_series(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series.astype("boolean")
    mapped = (
        series.astype("string")
        .str.strip()
        .str.lower()
        .map({"true": True, "false": False, "1": True, "0": False})
    )
    return mapped.astype("boolean")


def _list_openf1_races(openf1_root: Path) -> list[str]:
    benchmark_dir = openf1_root / "benchmark"
    catalog_path = benchmark_dir / "catalog.json"
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        return [race["slug"] for race in catalog.get("races", [])]
    if benchmark_dir.exists():
        return sorted(
            p.name
            for p in benchmark_dir.iterdir()
            if p.is_dir() and (p / "laps_flagged.csv").exists()
        )
    return []


def _resolve_openf1_dir(openf1_root: Path, race_slug: str) -> Path:
    benchmark_candidate = openf1_root / "benchmark" / race_slug
    if (benchmark_candidate / "laps_flagged.csv").exists():
        return benchmark_candidate
    if race_slug == "2025_hungary" and (openf1_root / "laps_flagged.csv").exists():
        return openf1_root
    raise FileNotFoundError(
        f"OpenF1 dataset not found for '{race_slug}' under {openf1_root}."
    )


def _build_openf1_table(race_dir: Path, clean_only: bool = False) -> pd.DataFrame:
    meta_path = race_dir / "session_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    laps = pd.read_csv(race_dir / "laps_flagged.csv")
    laps["driver_number_key"] = pd.to_numeric(laps["driver_number"], errors="coerce")
    laps["lap_number_key"] = pd.to_numeric(laps["lap_number"], errors="coerce")
    laps = laps.sort_values(
        by=["driver_number_key", "lap_number_key"], kind="mergesort"
    ).reset_index(drop=True)

    # Join pit-lane / stationary stop durations when available.
    pits_path = race_dir / "pits.csv"
    if pits_path.exists():
        pits = pd.read_csv(pits_path)
        pits["driver_number_key"] = pd.to_numeric(pits["driver_number"], errors="coerce")
        pits["lap_number_key"] = pd.to_numeric(pits["lap_number"], errors="coerce")
        pits = (
            pits.sort_values(by=["driver_number_key", "lap_number_key"], kind="mergesort")
            .drop_duplicates(subset=["driver_number_key", "lap_number_key"], keep="last")
        )
        pits_cols = pits[
            [
                "driver_number_key",
                "lap_number_key",
                "lane_duration",
                "stop_duration",
            ]
        ].rename(
            columns={
                "lane_duration": "pit_lane_duration_s",
                "stop_duration": "pit_stop_duration_s",
            }
        )
        laps = laps.merge(
            pits_cols, on=["driver_number_key", "lap_number_key"], how="left"
        )
    else:
        laps["pit_lane_duration_s"] = pd.NA
        laps["pit_stop_duration_s"] = pd.NA

    # Join empirical pit-loss events when available (benchmark races).
    pit_loss_path = race_dir / "pit_loss_events.csv"
    if pit_loss_path.exists():
        pit_loss = pd.read_csv(pit_loss_path)
        pit_loss["driver_number_key"] = pd.to_numeric(
            pit_loss["driver_number"], errors="coerce"
        )
        pit_loss["lap_number_key"] = pd.to_numeric(pit_loss["in_lap"], errors="coerce")
        pit_loss = (
            pit_loss.sort_values(
                by=["driver_number_key", "lap_number_key"], kind="mergesort"
            )
            .drop_duplicates(subset=["driver_number_key", "lap_number_key"], keep="last")
        )
        laps = laps.merge(
            pit_loss[
                ["driver_number_key", "lap_number_key", "empirical_pit_loss"]
            ].rename(columns={"empirical_pit_loss": "empirical_pit_loss_s"}),
            on=["driver_number_key", "lap_number_key"],
            how="left",
        )
    else:
        laps["empirical_pit_loss_s"] = pd.NA

    is_pit_in = _to_bool_series(laps["is_pit_in_lap"])
    is_pit_out = _to_bool_series(laps["is_pit_out_lap"])
    pit_stop_number = (
        is_pit_in.fillna(False)
        .groupby(laps["driver_number_key"], sort=False)
        .cumsum()
        .where(is_pit_in.fillna(False), pd.NA)
        .astype("Int64")
    )

    year = int(meta.get("season") or meta.get("year") or 0)
    grand_prix = str(meta.get("meeting_name") or meta.get("gp") or race_dir.name)
    circuit = str(meta.get("circuit") or "")
    session_name = str(meta.get("session_name") or "Race")
    session_type = "R" if session_name.lower() == "race" else session_name.upper()
    session_key = meta.get("session_key", pd.NA)

    out = pd.DataFrame(
        {
            "year": year,
            "grand_prix": grand_prix,
            "circuit": circuit,
            "session_type": session_type,
            "source": "openf1",
            "session_key": pd.Series([session_key] * len(laps), dtype="Int64"),
            "driver": laps["name_acronym"].astype("string"),
            "driver_number": laps["driver_number"].astype("string"),
            "team": laps["team_name"].astype("string"),
            "lap_number": pd.to_numeric(laps["lap_number"], errors="coerce").astype("Int64"),
            "stint": pd.to_numeric(laps["stint_number"], errors="coerce").astype("Int64"),
            "compound": laps["compound"].astype("string"),
            "tyre_life": pd.to_numeric(laps["tyre_age"], errors="coerce").astype("Float64"),
            "lap_time_s": pd.to_numeric(laps["lap_duration"], errors="coerce").astype("Float64"),
            "sector_1_s": pd.to_numeric(laps["duration_sector_1"], errors="coerce").astype("Float64"),
            "sector_2_s": pd.to_numeric(laps["duration_sector_2"], errors="coerce").astype("Float64"),
            "sector_3_s": pd.to_numeric(laps["duration_sector_3"], errors="coerce").astype("Float64"),
            "is_pit_in_lap": is_pit_in,
            "is_pit_out_lap": is_pit_out,
            "pit_stop_number": pit_stop_number,
            "pit_lane_duration_s": pd.to_numeric(laps["pit_lane_duration_s"], errors="coerce").astype("Float64"),
            "pit_stop_duration_s": pd.to_numeric(laps["pit_stop_duration_s"], errors="coerce").astype("Float64"),
            "empirical_pit_loss_s": pd.to_numeric(laps["empirical_pit_loss_s"], errors="coerce").astype("Float64"),
            "is_sc_vsc_lap": _to_bool_series(laps["is_sc_vsc_lap"]),
            "is_lap_1": _to_bool_series(laps["is_lap_1"]),
            "is_outlier_107": _to_bool_series(laps["is_outlier_107"]),
            "keep_for_model": _to_bool_series(laps["keep_for_model"]),
        }
    )[SPEC_COLUMNS]

    if clean_only:
        out = out.loc[out["keep_for_model"].fillna(False)].reset_index(drop=True)

    return out


def export_openf1_race(
    race_slug: str,
    openf1_root: Path = DEFAULT_OPENF1_ROOT,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    clean_only: bool = False,
    output_name: str | None = None,
) -> Path:
    """Export one committed OpenF1 race dataset into ``data/f1/<slug>.csv``."""
    output_dir.mkdir(parents=True, exist_ok=True)
    race_dir = _resolve_openf1_dir(openf1_root, race_slug)
    df = _build_openf1_table(race_dir, clean_only=clean_only)

    if output_name:
        filename = output_name if output_name.endswith(".csv") else f"{output_name}.csv"
    else:
        suffix = "_clean" if clean_only else ""
        filename = f"{_slugify(race_slug)}{suffix}.csv"

    output_path = output_dir / filename
    df.to_csv(output_path, index=False)

    n_drivers = int(df["driver_number"].nunique())
    n_pits = int(df["is_pit_in_lap"].fillna(False).sum())
    n_clean = int(df["keep_for_model"].fillna(False).sum())
    print(
        f"Exported {len(df)} laps ({n_clean} clean, {n_drivers} drivers, "
        f"{n_pits} pit-in laps) from {race_dir} -> {output_path}"
    )
    return output_path


def _timedelta_to_seconds(series: pd.Series) -> pd.Series:
    return pd.to_timedelta(series, errors="coerce").dt.total_seconds()


def fetch_fastf1_session(
    year: int,
    gp: str | int,
    session_type: str = "R",
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    output_name: str | None = None,
) -> Path:
    """Optional FastF1 backend (requires F1 account credentials in FastF1 >= 3.10)."""
    try:
        import fastf1
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise SystemExit(
            "fastf1 is not installed. Install it with: python -m pip install fastf1"
        ) from exc

    cache_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    # FastF1 >= 3.10 prefers Cache.configure() over deprecated enable_cache().
    if hasattr(fastf1.Cache, "configure"):
        fastf1.Cache.configure(cache_dir=str(cache_dir))
    else:
        fastf1.Cache.enable_cache(str(cache_dir))

    gp_arg: str | int = int(gp) if isinstance(gp, str) and gp.isdigit() else gp
    session = fastf1.get_session(year, gp_arg, session_type)
    session.load(laps=True, telemetry=False, weather=False, messages=False)

    laps = session.laps.copy()
    event_name = str(session.event["EventName"])
    if laps.empty:
        raise ValueError(f"No laps returned for {year} {event_name} ({session_type}).")

    laps["_driver_num_sort"] = pd.to_numeric(laps["DriverNumber"], errors="coerce")
    laps = laps.sort_values(
        by=["_driver_num_sort", "DriverNumber", "LapNumber"], kind="mergesort"
    ).reset_index(drop=True)

    pit_in_s = _timedelta_to_seconds(laps["PitInTime"])
    pit_out_s = _timedelta_to_seconds(laps["PitOutTime"])
    is_pit_in = pit_in_s.notna()
    is_pit_out = pit_out_s.notna()

    next_lap_num = laps.groupby("DriverNumber", sort=False)["LapNumber"].shift(-1)
    next_pit_out_s = pit_out_s.groupby(laps["DriverNumber"], sort=False).shift(-1)
    has_next_lap = (next_lap_num == (laps["LapNumber"] + 1)).fillna(False)

    pit_lane_duration_s = pd.Series(pd.NA, index=laps.index, dtype="Float64")
    valid_stop_mask = (
        is_pit_in
        & has_next_lap
        & next_pit_out_s.notna()
        & (next_pit_out_s >= pit_in_s)
    ).fillna(False)
    pit_lane_duration_s.loc[valid_stop_mask] = (
        next_pit_out_s.loc[valid_stop_mask] - pit_in_s.loc[valid_stop_mask]
    )

    pit_stop_number = (
        is_pit_in.groupby(laps["DriverNumber"], sort=False)
        .cumsum()
        .where(is_pit_in, pd.NA)
        .astype("Int64")
    )

    lap_number = pd.to_numeric(laps["LapNumber"], errors="coerce").astype("Int64")
    lap_time_s = _timedelta_to_seconds(laps["LapTime"]).astype("Float64")
    track_status = laps["TrackStatus"].astype("string").fillna("")
    is_sc_vsc = track_status.str.contains(r"[467]", regex=True).astype("boolean")
    is_lap_1 = (lap_number == 1).fillna(False).astype("boolean")
    unknown_compound = (
        laps["Compound"].isna()
        | laps["Compound"].astype("string").str.strip().eq("")
        | laps["Compound"].astype("string").str.upper().eq("UNKNOWN")
    ).fillna(True)

    provisional_clean = (
        lap_time_s.notna()
        & ~is_lap_1
        & ~is_pit_in
        & ~is_pit_out
        & ~is_sc_vsc
        & ~unknown_compound
    )
    driver_medians = lap_time_s.where(provisional_clean).groupby(
        laps["DriverNumber"], sort=False
    ).transform("median")
    is_outlier_107 = (lap_time_s > 1.07 * driver_medians).fillna(False).astype("boolean")
    keep_for_model = (provisional_clean & ~is_outlier_107).fillna(False).astype("boolean")

    out = pd.DataFrame(
        {
            "year": int(year),
            "grand_prix": event_name,
            "circuit": str(session.event.get("Location", "")),
            "session_type": str(session_type).upper(),
            "source": "fastf1",
            "session_key": pd.Series([pd.NA] * len(laps), dtype="Int64"),
            "driver": laps["Driver"].astype("string"),
            "driver_number": laps["DriverNumber"].astype("string"),
            "team": laps["Team"].astype("string"),
            "lap_number": lap_number,
            "stint": pd.to_numeric(laps["Stint"], errors="coerce").astype("Int64"),
            "compound": laps["Compound"].astype("string"),
            "tyre_life": pd.to_numeric(laps["TyreLife"], errors="coerce").astype("Float64"),
            "lap_time_s": lap_time_s,
            "sector_1_s": _timedelta_to_seconds(laps["Sector1Time"]).astype("Float64"),
            "sector_2_s": _timedelta_to_seconds(laps["Sector2Time"]).astype("Float64"),
            "sector_3_s": _timedelta_to_seconds(laps["Sector3Time"]).astype("Float64"),
            "is_pit_in_lap": is_pit_in.astype("boolean"),
            "is_pit_out_lap": is_pit_out.astype("boolean"),
            "pit_stop_number": pit_stop_number,
            "pit_lane_duration_s": pit_lane_duration_s,
            "pit_stop_duration_s": pd.Series([pd.NA] * len(laps), dtype="Float64"),
            "empirical_pit_loss_s": pd.Series([pd.NA] * len(laps), dtype="Float64"),
            "is_sc_vsc_lap": is_sc_vsc,
            "is_lap_1": is_lap_1,
            "is_outlier_107": is_outlier_107,
            "keep_for_model": keep_for_model,
        }
    )[SPEC_COLUMNS]

    if output_name:
        filename = output_name if output_name.endswith(".csv") else f"{output_name}.csv"
    else:
        filename = f"{year}_{_slugify(event_name)}_{_slugify(session_type)}.csv"

    output_path = output_dir / filename
    out.to_csv(output_path, index=False)

    n_pits = int(out["is_pit_in_lap"].fillna(False).sum())
    n_drivers = int(out["driver_number"].nunique())
    n_clean = int(out["keep_for_model"].fillna(False).sum())
    print(
        f"Saved {len(out)} laps ({n_clean} clean, {n_drivers} drivers, "
        f"{n_pits} pit-in laps) via FastF1 -> {output_path}"
    )
    return output_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export F1 lap times, tyre data, and pit stops into data/f1/."
    )
    parser.add_argument(
        "--source",
        choices=("openf1-local", "fastf1"),
        default="openf1-local",
        help="Data source (default: openf1-local using f1-pit-strategy/data/).",
    )
    parser.add_argument(
        "--race",
        default="2025_hungary",
        help="OpenF1 benchmark race slug (default: 2025_hungary). Ignored with --all.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Export all OpenF1 benchmark races found under f1-pit-strategy/data/benchmark/.",
    )
    parser.add_argument(
        "--clean-only",
        action="store_true",
        help="Only write rows where keep_for_model is True (omits pit-in/out laps).",
    )
    parser.add_argument(
        "--openf1-root",
        type=Path,
        default=DEFAULT_OPENF1_ROOT,
        help=f"Path to committed OpenF1 data (default: {DEFAULT_OPENF1_ROOT}).",
    )
    parser.add_argument("--year", type=int, default=2025, help="Season year (FastF1 mode).")
    parser.add_argument(
        "--gp",
        default="Hungary",
        help="Grand Prix name or round number (FastF1 mode).",
    )
    parser.add_argument(
        "--session",
        default="R",
        help="Session identifier (FastF1 mode, default: R).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory for exported CSVs (default: {DEFAULT_OUTPUT_DIR}).",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE_DIR,
        help=f"FastF1 local cache directory (default: {DEFAULT_CACHE_DIR}).",
    )
    parser.add_argument(
        "--output-name",
        default=None,
        help="Optional custom CSV filename for single-race export.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.source == "openf1-local":
        if args.all:
            slugs = _list_openf1_races(args.openf1_root)
            if not slugs:
                raise SystemExit(f"No OpenF1 benchmark races found under {args.openf1_root}.")
            for slug in slugs:
                export_openf1_race(
                    race_slug=slug,
                    openf1_root=args.openf1_root,
                    output_dir=args.output_dir,
                    clean_only=args.clean_only,
                )
        else:
            export_openf1_race(
                race_slug=args.race,
                openf1_root=args.openf1_root,
                output_dir=args.output_dir,
                clean_only=args.clean_only,
                output_name=args.output_name,
            )
    else:
        fetch_fastf1_session(
            year=args.year,
            gp=args.gp,
            session_type=args.session,
            output_dir=args.output_dir,
            cache_dir=args.cache_dir,
            output_name=args.output_name,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
