"""One-command OpenF1 race pipeline for 2027 readiness.

Authored by Grok Bot.

Examples:
    python3 f1-pit-strategy/scripts/run_race_pipeline.py --year 2027 --gp hungary
    python3 f1-pit-strategy/scripts/run_race_pipeline.py --session-key 9928
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from f1_lib import (
    clean_session_laps,
    estimate_pit_loss,
    extract_linear_params,
    fetch_session_tables,
    fit_ols,
    formula_for,
    get_json,
    model_bundle,
    prepare_model_frame,
    write_session_tables,
)
from paths import FIGURES, OUTPUTS, ROOT

GP_ALIASES = {
    "hungary": ["hungaroring", "hungary", "budapest"],
    "hungaroring": ["hungaroring", "hungary", "budapest"],
    "spain": ["catalunya", "spain", "barcelona"],
    "barcelona": ["catalunya", "spain", "barcelona"],
    "italy": ["monza", "italy"],
    "monza": ["monza", "italy"],
    "australia": ["melbourne", "australia"],
    "melbourne": ["melbourne", "australia"],
    "bahrain": ["sakhir", "bahrain"],
    "qatar": ["lusail", "qatar"],
    "japan": ["suzuka", "japan"],
    "monaco": ["monte carlo", "monaco"],
}


def resolve_session(year: int | None, gp: str | None, session_key: int | None) -> dict:
    if session_key is not None:
        sessions = get_json("sessions", {"session_key": session_key})
        if not sessions:
            raise SystemExit(f"No OpenF1 session for session_key={session_key}")
        return sessions[0]
    if year is None or not gp:
        raise SystemExit("Provide --session-key or both --year and --gp")
    sessions = get_json("sessions", {"year": year, "session_name": "Race"})
    aliases = GP_ALIASES.get(gp.strip().lower(), [gp.strip().lower()])
    matches = []
    for session in sessions:
        blob = " ".join(
            str(session.get(k) or "")
            for k in ("circuit_short_name", "country_name", "location")
        ).lower()
        if any(alias in blob for alias in aliases):
            matches.append(session)
    if not matches:
        raise SystemExit(f"No {year} race session matched gp={gp!r}")
    return matches[0]


def search_strategies(params: dict, n_laps: int, pit_loss: float) -> dict:
    from itertools import product

    def lap_time(lap, compound, age):
        offset = {"SOFT": 0.0, "MEDIUM": params["compound_offset_medium_vs_soft"], "HARD": params["compound_offset_hard_vs_soft"]}[compound]
        deg = {"SOFT": params["deg_soft_s_per_lap"], "MEDIUM": params["deg_medium_s_per_lap"], "HARD": params["deg_hard_s_per_lap"]}[compound]
        return params["field_average_intercept"] + offset + deg * age + params["lap_number_coef"] * lap

    def total(pit_laps, compounds):
        bounds = [1] + [p + 1 for p in pit_laps]
        ends = pit_laps + [n_laps]
        race = 0.0
        for start, end, compound in zip(bounds, ends, compounds):
            age = 0
            for lap in range(start, end + 1):
                race += lap_time(lap, compound, age)
                age += 1
        return race + pit_loss * len(pit_laps)

    best_1 = None
    rows_1 = []
    for pit in range(8, n_laps - 8 + 1):
        for seq in product(("MEDIUM", "HARD"), repeat=2):
            if seq[0] == seq[1]:
                continue
            t = total([pit], seq)
            rec = {"pit_laps": str(pit), "compounds": "-".join(seq), "predicted_race_time_s": t}
            rows_1.append(rec)
            if best_1 is None or t < best_1["predicted_race_time_s"]:
                best_1 = rec
    best_2 = None
    rows_2 = []
    for p1 in range(8, n_laps - 16 + 1):
        for p2 in range(p1 + 8, n_laps - 8 + 1):
            for seq in product(("MEDIUM", "HARD"), repeat=3):
                if len(set(seq)) < 2:
                    continue
                t = total([p1, p2], seq)
                rec = {"pit_laps": f"{p1},{p2}", "compounds": "-".join(seq), "predicted_race_time_s": t}
                rows_2.append(rec)
                if best_2 is None or t < best_2["predicted_race_time_s"]:
                    best_2 = rec
    return {
        "best_1stop": best_1,
        "best_2stop": best_2,
        "table_1stop": pd.DataFrame(rows_1).sort_values("predicted_race_time_s"),
        "table_2stop": pd.DataFrame(rows_2).sort_values("predicted_race_time_s"),
    }


def write_figures(clean: pd.DataFrame, dest: Path, title: str) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    colors = {"SOFT": "#c0392b", "MEDIUM": "#d4a017", "HARD": "#4d4d4d"}
    for compound, group in clean.groupby("compound"):
        ax.scatter(group["lap_number"], group["lap_duration"], s=10, alpha=0.35, c=colors.get(compound, "gray"), label=compound)
    ax.set_xlabel("Race lap")
    ax.set_ylabel("Lap time (s)")
    ax.set_title(title)
    ax.legend()
    fig.tight_layout()
    fig.savefig(dest / "clean_lap_times.png", dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch, model, and optimise one Grand Prix from OpenF1.")
    parser.add_argument("--year", type=int, default=None)
    parser.add_argument("--gp", type=str, default=None)
    parser.add_argument("--session-key", type=int, default=None)
    parser.add_argument("--out", type=str, default=None)
    args = parser.parse_args()

    session = resolve_session(args.year, args.gp, args.session_key)
    session_key = int(session["session_key"])
    try:
        laps = get_json("laps", {"session_key": session_key})
    except Exception as exc:
        laps = []
        fetch_error = str(exc)
    else:
        fetch_error = None
    timed = [row for row in laps if row.get("lap_duration") is not None]
    out = Path(args.out) if args.out else OUTPUTS / "pipeline" / f"session_{session_key}"
    out.mkdir(parents=True, exist_ok=True)

    status = {
        "session_key": session_key,
        "year": session.get("year"),
        "circuit": session.get("circuit_short_name"),
        "date_start": session.get("date_start"),
        "n_lap_rows": len(laps),
        "n_timed_laps": len(timed),
        "ready": len(timed) > 100,
        "fetch_error": fetch_error,
    }
    (out / "pipeline_status.json").write_text(json.dumps(status, indent=2) + "\n")
    if not status["ready"]:
        print(
            f"Session {session_key} ({session.get('year')} {session.get('circuit_short_name')}) "
            f"has {len(timed)} timed laps. The race is not finished or OpenF1 has not published laps yet."
        )
        print("Wrote", out / "pipeline_status.json")
        return

    tables = fetch_session_tables(session_key)
    data_dir = out / "data"
    write_session_tables(data_dir, tables)
    flagged, clean, summary = clean_session_laps(
        tables["laps"], tables["stints"], tables["pits"], tables["drivers"], tables["race_control"], tables["weather"]
    )
    flagged.to_csv(data_dir / "laps_flagged.csv", index=False)
    clean.to_csv(data_dir / "laps_clean.csv", index=False)
    pit_detail, pit_summary = estimate_pit_loss(flagged, tables["pits"], clean)
    if not pit_detail.empty:
        pit_detail.to_csv(out / "pit_loss_events.csv", index=False)

    frame = prepare_model_frame(clean)
    bundle = model_bundle(frame, fe="driver")
    linear = fit_ols(frame, formula_for("linear", fe="driver"))
    params = extract_linear_params(linear, frame)
    params["pit_loss"] = pit_summary
    n_laps = int(summary["max_lap"])
    pit_loss = pit_summary["median_empirical_pit_loss_s"]
    if pit_loss is None:
        raise SystemExit("Could not estimate pit loss from OpenF1 pit events")
    search = search_strategies(params, n_laps, float(pit_loss))
    search["table_1stop"].to_csv(out / "strategy_1stop.csv", index=False)
    search["table_2stop"].to_csv(out / "strategy_2stop.csv", index=False)
    write_figures(clean, out / "figures", f"{session.get('year')} {session.get('circuit_short_name')} clean laps")

    report = {
        "status": status,
        "clean_summary": summary,
        "linear_params": params,
        "model_comparison": {
            name: {k: model[k] for k in ("r_squared", "adj_r_squared", "rmse", "aic", "bic", "cv")}
            for name, model in bundle["models"].items()
        },
        "preferred_by_aic": bundle["preferred_by_aic"],
        "best_1stop": search["best_1stop"],
        "best_2stop": search["best_2stop"],
        "pit_loss": pit_summary,
    }
    (out / "pipeline_report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    print(json.dumps({k: report[k] for k in ("status", "preferred_by_aic", "best_1stop", "best_2stop", "pit_loss")}, indent=2, default=str))
    print("Wrote pipeline outputs to", out)


if __name__ == "__main__":
    main()
