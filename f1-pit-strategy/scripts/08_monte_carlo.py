"""Monte Carlo race-strategy simulator with pit-loss and Safety Car uncertainty.

Authored by Grok Bot.

Each strategy is simulated at least 2,000 times. Pit-stop loss is drawn from the
empirical green-flag pit-loss sample. Safety Car / VSC incidence is taken from
the 2025-2026 OpenF1 census, not from assumed rates.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json
from itertools import product

import numpy as np
import pandas as pd

from f1_lib import BENCHMARK_RACES
from paths import BENCHMARK, RESEARCH

N_SIMS = 2000
MIN_STINT = 8
SEED = 2027


def available_compounds(params: dict) -> tuple[str, ...]:
    mapping = {
        "SOFT": params.get("deg_soft_s_per_lap"),
        "MEDIUM": params.get("deg_medium_s_per_lap"),
        "HARD": params.get("deg_hard_s_per_lap"),
    }
    usable = []
    for name, deg in mapping.items():
        offset_ok = True
        if name == "MEDIUM" and not np.isfinite(params.get("compound_offset_medium_vs_soft", np.nan)):
            offset_ok = False
        if name == "HARD" and not np.isfinite(params.get("compound_offset_hard_vs_soft", np.nan)):
            offset_ok = False
        if deg is not None and np.isfinite(deg) and offset_ok:
            usable.append(name)
    if len(usable) < 2:
        raise RuntimeError(f"Need two identified compounds, found {usable}")
    # Prefer Medium/Hard when both are identified; otherwise use the identified dry pair.
    if "MEDIUM" in usable and "HARD" in usable:
        return ("MEDIUM", "HARD")
    return tuple(usable)


def lap_time(params: dict, lap: int, compound: str, tyre_age: float) -> float:
    intercept = params["field_average_intercept"]
    offset = {
        "SOFT": 0.0,
        "MEDIUM": params.get("compound_offset_medium_vs_soft", np.nan),
        "HARD": params.get("compound_offset_hard_vs_soft", np.nan),
    }[compound]
    if compound != "SOFT" and not np.isfinite(offset):
        # Soft may be the omitted reference; if Soft is absent, treat the first identified compound as baseline.
        offset = 0.0 if compound == "MEDIUM" else params.get("compound_offset_hard_vs_soft", 0.0)
    deg = {
        "SOFT": params["deg_soft_s_per_lap"],
        "MEDIUM": params["deg_medium_s_per_lap"],
        "HARD": params["deg_hard_s_per_lap"],
    }[compound]
    return intercept + offset + deg * tyre_age + params["lap_number_coef"] * lap


def simulate_race(
    params: dict,
    n_laps: int,
    pit_laps: list[int],
    compounds: tuple[str, ...],
    pit_losses: np.ndarray,
    sc_window: tuple[int, int] | None,
    sc_pace_mult: float,
    sc_pit_mult: float,
) -> float:
    bounds = [1] + [p + 1 for p in pit_laps]
    ends = pit_laps + [n_laps]
    total = 0.0
    pit_iter = iter(pit_losses)
    stop_on = set(pit_laps)
    for start, end, compound in zip(bounds, ends, compounds):
        age = 0
        for lap in range(start, end + 1):
            pace = lap_time(params, lap, compound, age)
            if sc_window and sc_window[0] <= lap <= sc_window[1]:
                pace *= sc_pace_mult
            total += pace
            age += 1
        if end in stop_on:
            loss = float(next(pit_iter))
            if sc_window and sc_window[0] <= end <= sc_window[1]:
                loss *= sc_pit_mult
            total += loss
    return total


def search_best(params: dict, n_laps: int, pit_loss: float) -> dict:
    compounds = available_compounds(params)
    best_1 = None
    for pit in range(MIN_STINT, n_laps - MIN_STINT + 1):
        for c1, c2 in product(compounds, compounds):
            if c1 == c2:
                continue
            total = simulate_race(params, n_laps, [pit], (c1, c2), np.array([pit_loss]), None, 1.0, 1.0)
            rec = {"stops": 1, "pit_laps": [pit], "compounds": [c1, c2], "green_time": total}
            if best_1 is None or total < best_1["green_time"]:
                best_1 = rec
    best_2 = None
    for p1 in range(MIN_STINT, n_laps - 2 * MIN_STINT + 1):
        for p2 in range(p1 + MIN_STINT, n_laps - MIN_STINT + 1):
            for seq in product(compounds, compounds, compounds):
                if len(set(seq)) < 2:
                    continue
                total = simulate_race(params, n_laps, [p1, p2], seq, np.array([pit_loss, pit_loss]), None, 1.0, 1.0)
                rec = {"stops": 2, "pit_laps": [p1, p2], "compounds": list(seq), "green_time": total}
                if best_2 is None or total < best_2["green_time"]:
                    best_2 = rec
    return {"one_stop": best_1, "two_stop": best_2}


def draw_sc_window(rng: np.random.Generator, n_laps: int, p_sc: float, mean_len: float) -> tuple[int, int] | None:
    if rng.random() >= p_sc:
        return None
    length = int(max(2, rng.poisson(max(mean_len, 2.0))))
    length = min(length, max(2, n_laps // 4))
    start = int(rng.integers(3, max(4, n_laps - length)))
    return start, min(n_laps, start + length - 1)


def empirical_sc_multipliers(slug: str) -> dict:
    flagged = pd.read_csv(BENCHMARK / slug / "laps_flagged.csv")
    flagged["lap_duration"] = pd.to_numeric(flagged["lap_duration"], errors="coerce")
    green = flagged[flagged["keep_for_model"] == True]["lap_duration"].median()
    sc = flagged[(flagged["is_sc_vsc_lap"] == True) & flagged["lap_duration"].notna()]["lap_duration"].median()
    pits = BENCHMARK / slug / "pit_loss_events.csv"
    sc_pit_mult = pooled_sc_pit_mult()
    if pits.exists():
        detail = pd.read_csv(pits)
        if "sc_vsc_stop" in detail.columns and detail["sc_vsc_stop"].any() and (~detail["sc_vsc_stop"]).any():
            sc_lane = detail.loc[detail["sc_vsc_stop"], "lane_duration"].median()
            green_lane = detail.loc[~detail["sc_vsc_stop"], "lane_duration"].median()
            if pd.notna(sc_lane) and pd.notna(green_lane) and green_lane > 0:
                sc_pit_mult = float(np.clip(sc_lane / green_lane, 0.25, 1.15))
    if pd.notna(sc) and pd.notna(green) and green > 0:
        pace_mult = float(sc / green)
    else:
        pace_mult = pooled_sc_pace_mult()
    return {"sc_pace_mult": max(pace_mult, 1.05), "sc_pit_mult": sc_pit_mult, "green_median": None if pd.isna(green) else float(green)}


def pooled_sc_pace_mult() -> float:
    ratios = []
    pit_ratios = []
    for spec in BENCHMARK_RACES:
        flagged = pd.read_csv(BENCHMARK / spec["slug"] / "laps_flagged.csv")
        flagged["lap_duration"] = pd.to_numeric(flagged["lap_duration"], errors="coerce")
        green = flagged[flagged["keep_for_model"] == True]["lap_duration"].median()
        sc = flagged[(flagged["is_sc_vsc_lap"] == True) & flagged["lap_duration"].notna()]["lap_duration"].median()
        if pd.notna(sc) and pd.notna(green) and green > 0:
            ratios.append(float(sc / green))
        pits = BENCHMARK / spec["slug"] / "pit_loss_events.csv"
        if pits.exists():
            detail = pd.read_csv(pits)
            if "sc_vsc_stop" in detail.columns and detail["sc_vsc_stop"].any() and (~detail["sc_vsc_stop"]).any():
                sc_lane = detail.loc[detail["sc_vsc_stop"], "lane_duration"].median()
                green_lane = detail.loc[~detail["sc_vsc_stop"], "lane_duration"].median()
                if pd.notna(sc_lane) and pd.notna(green_lane) and green_lane > 0:
                    pit_ratios.append(float(sc_lane / green_lane))
    return float(np.median(ratios)) if ratios else 1.35


def pooled_sc_pit_mult() -> float:
    pit_ratios = []
    for spec in BENCHMARK_RACES:
        pits = BENCHMARK / spec["slug"] / "pit_loss_events.csv"
        if not pits.exists():
            continue
        detail = pd.read_csv(pits)
        if "sc_vsc_stop" in detail.columns and detail["sc_vsc_stop"].any() and (~detail["sc_vsc_stop"]).any():
            sc_lane = detail.loc[detail["sc_vsc_stop"], "lane_duration"].median()
            green_lane = detail.loc[~detail["sc_vsc_stop"], "lane_duration"].median()
            if pd.notna(sc_lane) and pd.notna(green_lane) and green_lane > 0:
                pit_ratios.append(float(np.clip(sc_lane / green_lane, 0.25, 1.15)))
    return float(np.median(pit_ratios)) if pit_ratios else 1.0


def summarize(times: np.ndarray) -> dict:
    return {
        "n": int(len(times)),
        "mean": float(np.mean(times)),
        "std": float(np.std(times, ddof=1)),
        "p05": float(np.percentile(times, 5)),
        "p50": float(np.percentile(times, 50)),
        "p95": float(np.percentile(times, 95)),
    }


def run_race(slug: str, diagnostics: dict, census: dict, rng: np.random.Generator) -> dict:
    rec = diagnostics["per_race"][slug]
    params = rec["linear_params"]
    n_laps = int(json.loads((BENCHMARK / slug / "clean_summary.json").read_text())["max_lap"])
    pit_events = pd.read_csv(BENCHMARK / slug / "pit_loss_events.csv")
    green_losses = pit_events.loc[~pit_events["sc_vsc_stop"], "empirical_pit_loss"]
    tight = green_losses[(green_losses > 12) & (green_losses < 32)]
    green_losses = tight if len(tight) >= 5 else green_losses[(green_losses > 10) & (green_losses < 40)]
    if green_losses.empty:
        green_losses = pit_events["empirical_pit_loss"]
    pit_median = float(green_losses.median())
    for key in ("deg_soft_s_per_lap", "deg_medium_s_per_lap", "deg_hard_s_per_lap"):
        if params.get(key) is not None and params[key] < 0:
            params[key] = 0.0
    best = search_best(params, n_laps, pit_median)
    sc_mult = empirical_sc_multipliers(slug)
    p_sc = float(census["p_dry_sc_or_vsc"])
    mean_len = float(census["mean_sc_vsc_laps_when_deployed"] or 4.0)

    strategies = {
        "one_stop": best["one_stop"],
        "two_stop": best["two_stop"],
    }
    # Undercut / overcut: same compounds as best 1-stop, shifted first stop.
    base_pit = best["one_stop"]["pit_laps"][0]
    compounds = tuple(best["one_stop"]["compounds"])
    strategies["undercut"] = {
        "stops": 1,
        "pit_laps": [max(MIN_STINT, base_pit - 2)],
        "compounds": list(compounds),
        "green_time": None,
    }
    strategies["overcut"] = {
        "stops": 1,
        "pit_laps": [min(n_laps - MIN_STINT, base_pit + 2)],
        "compounds": list(compounds),
        "green_time": None,
    }

    draws = {name: np.zeros(N_SIMS) for name in strategies}
    sc_flags = np.zeros(N_SIMS, dtype=bool)
    for i in range(N_SIMS):
        sc_window = draw_sc_window(rng, n_laps, p_sc, mean_len)
        sc_flags[i] = sc_window is not None
        for name, spec in strategies.items():
            losses = rng.choice(green_losses.to_numpy(), size=spec["stops"], replace=True)
            draws[name][i] = simulate_race(
                params,
                n_laps,
                spec["pit_laps"],
                tuple(spec["compounds"]),
                losses,
                sc_window,
                sc_mult["sc_pace_mult"],
                sc_mult["sc_pit_mult"],
            )

    out = {
        "slug": slug,
        "n_laps": n_laps,
        "n_sims": N_SIMS,
        "pit_loss_median_s": pit_median,
        "pit_loss_std_s": float(green_losses.std(ddof=1)) if len(green_losses) > 1 else None,
        "p_sc_or_vsc_dry": p_sc,
        "sc_share_in_sims": float(sc_flags.mean()),
        "sc_pace_mult": sc_mult["sc_pace_mult"],
        "sc_pit_mult": sc_mult["sc_pit_mult"],
        "strategies": {},
        "comparisons": {},
    }
    for name, spec in strategies.items():
        out["strategies"][name] = {
            **spec,
            "distribution": summarize(draws[name]),
        }
    out["comparisons"]["p_2stop_beats_1stop"] = float(np.mean(draws["two_stop"] < draws["one_stop"]))
    out["comparisons"]["p_undercut_beats_baseline"] = float(np.mean(draws["undercut"] < draws["one_stop"]))
    out["comparisons"]["p_overcut_beats_baseline"] = float(np.mean(draws["overcut"] < draws["one_stop"]))
    out["comparisons"]["p_undercut_beats_overcut"] = float(np.mean(draws["undercut"] < draws["overcut"]))
    out["comparisons"]["mean_2stop_minus_1stop_s"] = float(np.mean(draws["two_stop"] - draws["one_stop"]))
    dist_rows = []
    for name, times in draws.items():
        for i, value in enumerate(times):
            dist_rows.append({"strategy": name, "sim": i, "race_time_s": float(value), "sc": bool(sc_flags[i])})
    pd.DataFrame(dist_rows).to_csv(RESEARCH / f"{slug}_monte_carlo_draws.csv", index=False)
    return out


def main() -> None:
    diagnostics = json.loads((RESEARCH / "model_diagnostics.json").read_text())
    census = json.loads((BENCHMARK / "sc_vsc_census_2025_2026.json").read_text())
    rng = np.random.default_rng(SEED)
    results = {}
    for spec in BENCHMARK_RACES:
        print("Monte Carlo", spec["slug"])
        results[spec["slug"]] = run_race(spec["slug"], diagnostics, census, rng)
        cmp_ = results[spec["slug"]]["comparisons"]
        print(
            spec["slug"],
            "P(2-stop beats 1-stop)=",
            round(cmp_["p_2stop_beats_1stop"], 3),
            "mean gap",
            round(cmp_["mean_2stop_minus_1stop_s"], 3),
        )
    payload = {"n_sims": N_SIMS, "seed": SEED, "races": results}
    (RESEARCH / "monte_carlo_summary.json").write_text(json.dumps(payload, indent=2) + "\n")
    print("Wrote", RESEARCH / "monte_carlo_summary.json")


if __name__ == "__main__":
    main()
