"""Team pit-loss, dirty-air gaps, traffic undercuts, and 2027 circuit priors.

Authored by Grok Bot.

Every input is an OpenF1 download already stored under data/benchmark/ or
fetched here for dry 2025-2026 races that map onto the 2027 calendar.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from f1_lib import (
    BENCHMARK_RACES,
    clean_session_laps,
    extract_linear_params,
    fetch_session_tables,
    fit_ols,
    formula_for,
    get_json,
    prepare_model_frame,
)
from paths import BENCHMARK, FIGURES, PRIORS, RESEARCH

N_SIMS = 2000
SEED = 2027


def load_race(slug: str) -> dict[str, pd.DataFrame]:
    dest = BENCHMARK / slug
    out = {
        "clean": pd.read_csv(dest / "laps_clean.csv"),
        "flagged": pd.read_csv(dest / "laps_flagged.csv"),
        "pits": pd.read_csv(dest / "pit_loss_events.csv") if (dest / "pit_loss_events.csv").exists() else pd.DataFrame(),
        "drivers": pd.read_csv(dest / "drivers.csv"),
        "laps": pd.read_csv(dest / "laps_raw.csv"),
    }
    out["intervals"] = pd.read_csv(dest / "intervals.csv") if (dest / "intervals.csv").exists() else pd.DataFrame()
    return out


def team_pit_table() -> pd.DataFrame:
    rows = []
    for spec in BENCHMARK_RACES:
        race = load_race(spec["slug"])
        pits = race["pits"].copy()
        if pits.empty:
            continue
        drivers = race["drivers"][["driver_number", "team_name"]].copy()
        drivers["driver_number"] = drivers["driver_number"].astype(int)
        pits["driver_number"] = pits["driver_number"].astype(int)
        pits = pits.merge(drivers, on="driver_number", how="left")
        pits["empirical_pit_loss"] = pd.to_numeric(pits["empirical_pit_loss"], errors="coerce")
        green = pits[(~pits["sc_vsc_stop"].astype(bool)) & pits["empirical_pit_loss"].between(12, 32)]
        green["race"] = spec["slug"]
        rows.append(green)
    all_pits = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    summary = []
    for team, group in all_pits.groupby("team_name"):
        vals = group["empirical_pit_loss"].dropna()
        if vals.empty:
            continue
        q1, q3 = np.percentile(vals, [25, 75])
        summary.append(
            {
                "team_name": team,
                "n_stops": int(len(vals)),
                "median_s": float(vals.median()),
                "q1_s": float(q1),
                "q3_s": float(q3),
                "iqr_s": float(q3 - q1),
                "p90_s": float(np.percentile(vals, 90)),
                "slow_stop_tail_s": float(np.percentile(vals, 90) - vals.median()),
            }
        )
    detail = all_pits
    table = pd.DataFrame(summary).sort_values("median_s")
    detail.to_csv(RESEARCH / "team_pit_loss_events.csv", index=False)
    table.to_csv(RESEARCH / "team_pit_loss_distributions.csv", index=False)
    return table


def attach_interval(clean: pd.DataFrame, laps: pd.DataFrame, intervals: pd.DataFrame) -> pd.DataFrame:
    if intervals.empty or "date_start" not in laps.columns:
        clean = clean.copy()
        clean["interval_s"] = np.nan
        return clean
    laps = laps.copy()
    intervals = intervals.copy()
    clean = clean.copy()
    laps["driver_number"] = laps["driver_number"].astype(int)
    clean["driver_number"] = clean["driver_number"].astype(int)
    intervals["driver_number"] = intervals["driver_number"].astype(int)
    date_col = "date_start" if "date_start" in laps.columns else None
    if date_col is None:
        clean["interval_s"] = np.nan
        return clean
    laps[date_col] = pd.to_datetime(laps[date_col], utc=True, errors="coerce")
    intervals["date"] = pd.to_datetime(intervals["date"], utc=True, errors="coerce")
    intervals["interval"] = pd.to_numeric(intervals["interval"], errors="coerce")
    pieces = []
    for driver, group in clean.groupby("driver_number"):
        lap_times = laps.loc[laps["driver_number"] == int(driver), ["lap_number", date_col]].dropna()
        iv = intervals.loc[intervals["driver_number"] == int(driver), ["date", "interval"]].dropna().sort_values("date")
        merged = group.drop(columns=[c for c in ["date_start", "interval", "date"] if c in group.columns]).merge(
            lap_times, on="lap_number", how="left"
        )
        merged[date_col] = pd.to_datetime(merged[date_col], utc=True, errors="coerce")
        if iv.empty or merged[date_col].isna().all():
            merged["interval_s"] = np.nan
            pieces.append(merged)
            continue
        dated = merged[merged[date_col].notna()].sort_values(date_col)
        undated = merged[merged[date_col].isna()].copy()
        dated = pd.merge_asof(
            dated,
            iv,
            left_on=date_col,
            right_on="date",
            direction="nearest",
            tolerance=pd.Timedelta("8s"),
        )
        dated["interval_s"] = dated["interval"]
        if len(undated):
            undated["interval_s"] = np.nan
            pieces.append(undated)
        pieces.append(dated)
    return pd.concat(pieces, ignore_index=True)


def dirty_air_models() -> dict:
    frames = []
    coverage = []
    for spec in BENCHMARK_RACES:
        race = load_race(spec["slug"])
        attached = attach_interval(race["clean"], race["laps"], race["intervals"])
        attached["race_slug"] = spec["slug"]
        n_gap = int(attached["interval_s"].notna().sum())
        coverage.append(
            {
                "race": spec["slug"],
                "n_clean": int(len(attached)),
                "n_with_interval": n_gap,
                "share_with_interval": float(n_gap / len(attached)) if len(attached) else 0.0,
            }
        )
        frames.append(attached)
        attached.to_csv(RESEARCH / f"{spec['slug']}_laps_with_interval.csv", index=False)
    pooled = pd.concat(frames, ignore_index=True)
    usable = pooled[pooled["interval_s"].notna() & (pooled["interval_s"] > 0)].copy()
    usable["dirty_1_0"] = usable["interval_s"] < 1.0
    usable["dirty_1_5"] = usable["interval_s"] < 1.5
    usable["compound"] = usable["compound"].astype(str)
    fit_10 = smf.ols(
        "lap_duration ~ dirty_1_0 + C(race_slug) + C(driver_number) + C(compound) + tyre_age + lap_number",
        data=usable,
    ).fit()
    fit_15 = smf.ols(
        "lap_duration ~ dirty_1_5 + C(race_slug) + C(driver_number) + C(compound) + tyre_age + lap_number",
        data=usable,
    ).fit()
    payload = {
        "coverage": coverage,
        "n_usable": int(len(usable)),
        "share_under_1_0": float(usable["dirty_1_0"].mean()) if len(usable) else None,
        "share_under_1_5": float(usable["dirty_1_5"].mean()) if len(usable) else None,
        "penalty_under_1_0_s": float(fit_10.params.get("dirty_1_0[T.True]", np.nan)),
        "penalty_under_1_0_se": float(fit_10.bse.get("dirty_1_0[T.True]", np.nan)),
        "penalty_under_1_0_p": float(fit_10.pvalues.get("dirty_1_0[T.True]", np.nan)),
        "penalty_under_1_5_s": float(fit_15.params.get("dirty_1_5[T.True]", np.nan)),
        "penalty_under_1_5_se": float(fit_15.bse.get("dirty_1_5[T.True]", np.nan)),
        "penalty_under_1_5_p": float(fit_15.pvalues.get("dirty_1_5[T.True]", np.nan)),
        "r_squared_1_0": float(fit_10.rsquared),
        "r_squared_1_5": float(fit_15.rsquared),
    }
    pd.DataFrame(coverage).to_csv(RESEARCH / "interval_coverage.csv", index=False)
    (RESEARCH / "dirty_air_model.json").write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def traffic_undercut(dirty: dict) -> pd.DataFrame:
    mc = json.loads((RESEARCH / "monte_carlo_summary.json").read_text())
    diagnostics = json.loads((RESEARCH / "model_diagnostics.json").read_text())
    penalty = dirty.get("penalty_under_1_5_s") or 0.0
    rows = []
    for spec in BENCHMARK_RACES:
        attached = pd.read_csv(RESEARCH / f"{spec['slug']}_laps_with_interval.csv")
        rec = mc["races"][spec["slug"]]
        params = diagnostics["per_race"][spec["slug"]]["linear_params"]
        pit_lap = int(rec["strategies"]["one_stop"]["pit_laps"][0])
        window = attached[attached["lap_number"].between(pit_lap - 1, pit_lap + 2)]
        gaps = pd.to_numeric(window["interval_s"], errors="coerce")
        gaps = gaps[(gaps > 0) & (gaps < 5)]
        median_gap = float(gaps.median()) if len(gaps) else np.nan
        # Fresh-tyre pace gain over a 2-lap response, using Medium/Hard if available.
        deg = params.get("deg_medium_s_per_lap")
        if deg is None or not np.isfinite(deg):
            deg = params.get("deg_soft_s_per_lap")
        pace_gain = float(2.0 * max(deg or 0.0, 0.0) * 8.0)  # 8-lap age delta proxy
        traffic_cost = float(penalty) * 2.0 if np.isfinite(median_gap) and median_gap < 1.5 else 0.0
        net = pace_gain - traffic_cost
        rows.append(
            {
                "race": spec["slug"],
                "baseline_pit_lap": pit_lap,
                "median_gap_ahead_s": median_gap,
                "n_gap_samples": int(len(gaps)),
                "free_air_undercut_gain_s": pace_gain,
                "dirty_air_penalty_s": traffic_cost,
                "traffic_adjusted_undercut_gain_s": net,
                "undercut_clears_median_gap": bool(np.isfinite(median_gap) and net > median_gap),
            }
        )
    table = pd.DataFrame(rows)
    table.to_csv(RESEARCH / "traffic_undercut_windows.csv", index=False)
    return table


def team_specific_monte_carlo(team_table: pd.DataFrame) -> dict:
    diagnostics = json.loads((RESEARCH / "model_diagnostics.json").read_text())
    mc = json.loads((RESEARCH / "monte_carlo_summary.json").read_text())
    events = pd.read_csv(RESEARCH / "team_pit_loss_events.csv")
    rng = np.random.default_rng(SEED)
    # Compare race-wide pit draws with the fastest and slowest median teams that have >= 8 stops.
    eligible = team_table[team_table["n_stops"] >= 8].sort_values("median_s")
    if eligible.empty:
        payload = {"available": False, "reason": "No team had 8 plausible green-flag stops"}
        (RESEARCH / "team_pit_monte_carlo.json").write_text(json.dumps(payload, indent=2) + "\n")
        return payload
    fast_team = eligible.iloc[0]["team_name"]
    slow_team = eligible.iloc[-1]["team_name"]
    results = {}
    for slug in ("2025_hungary", "2026_spain", "2025_bahrain"):
        if slug not in mc["races"]:
            continue
        rec = mc["races"][slug]
        race_events = events[events["race"] == slug]["empirical_pit_loss"].dropna()
        if race_events.empty:
            race_events = events["empirical_pit_loss"].dropna()
        draws = {}
        for label, sample in (
            ("race_wide", race_events.to_numpy()),
            ("fast_team", events.loc[events["team_name"] == fast_team, "empirical_pit_loss"].to_numpy()),
            ("slow_team", events.loc[events["team_name"] == slow_team, "empirical_pit_loss"].to_numpy()),
        ):
            if len(sample) == 0:
                continue
            pit_median = float(rec["pit_loss_median_s"])
            # green_time already includes the race-median pit loss; replace that with team draws.
            one = rec["strategies"]["one_stop"]["green_time"] - pit_median + rng.choice(sample, size=N_SIMS, replace=True)
            two = (
                rec["strategies"]["two_stop"]["green_time"]
                - 2.0 * pit_median
                + rng.choice(sample, size=N_SIMS, replace=True)
                + rng.choice(sample, size=N_SIMS, replace=True)
            )
            draws[label] = {
                "p_2stop_beats_1stop": float(np.mean(two < one)),
                "mean_gap_s": float(np.mean(two - one)),
            }
        results[slug] = draws
    payload = {
        "available": True,
        "n_sims": N_SIMS,
        "fast_team": fast_team,
        "slow_team": slow_team,
        "fast_team_median_s": float(eligible.iloc[0]["median_s"]),
        "slow_team_median_s": float(eligible.iloc[-1]["median_s"]),
        "races": results,
    }
    (RESEARCH / "team_pit_monte_carlo.json").write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def fit_prior_race(session_key: int) -> dict | None:
    try:
        tables = fetch_session_tables(session_key)
    except Exception as exc:
        return {"session_key": session_key, "error": str(exc)}
    weather = tables["weather"]
    rain = 0
    if not weather.empty and "rainfall" in weather.columns:
        rain = int(pd.to_numeric(weather["rainfall"], errors="coerce").fillna(0).gt(0).sum())
    if rain > 0 or tables["laps"].empty:
        return {
            "session_key": session_key,
            "rainfall_samples": rain,
            "usable": False,
            "reason": "wet or no laps",
        }
    _, clean, summary = clean_session_laps(
        tables["laps"], tables["stints"], tables["pits"], tables["drivers"], tables["race_control"], tables["weather"]
    )
    if len(clean) < 200:
        return {"session_key": session_key, "usable": False, "reason": "too few clean laps", "clean_laps": int(len(clean))}
    counts = clean["compound"].value_counts()
    clean = clean[clean["compound"].isin(counts[counts >= 20].index)].copy()
    frame = prepare_model_frame(clean)
    model = fit_ols(frame, formula_for("linear", fe="driver"))
    params = extract_linear_params(model, frame)
    deg_vals = [params.get("deg_medium_s_per_lap"), params.get("deg_hard_s_per_lap")]
    deg_vals = [v for v in deg_vals if v is not None and np.isfinite(v)]
    return {
        "session_key": session_key,
        "usable": True,
        "rainfall_samples": rain,
        "clean_laps": int(summary["clean_laps"]),
        "r_squared": params["r_squared"],
        "mean_medium_hard_deg": float(np.mean(deg_vals)) if deg_vals else None,
        "fuel_gain_s_per_lap": params["fuel_gain_s_per_lap"],
        "sc_vsc_laps": summary["sc_vsc_laps"],
    }


def build_2027_priors() -> pd.DataFrame:
    calendar = get_json("sessions", {"year": 2027, "session_name": "Race"})
    census = json.loads((BENCHMARK / "sc_vsc_census_2025_2026.json").read_text())
    diagnostics = json.loads((RESEARCH / "model_diagnostics.json").read_text())
    fitted = {rec["spec"]["circuit"]: rec for rec in diagnostics["per_race"].values()}
    census_by_circuit: dict[str, list] = {}
    for row in census["races"]:
        census_by_circuit.setdefault(row["circuit"], []).append(row)

    # Extra dry-race fits for 2027 circuits not already in the benchmark.
    extra_fits = {}
    needed = []
    for session in calendar:
        circuit = session["circuit_short_name"]
        if circuit in fitted:
            continue
        for row in census_by_circuit.get(circuit, []):
            if row["dry"]:
                needed.append(row["session_key"])
    for sk in sorted(set(needed)):
        print("Fitting prior race", sk)
        extra_fits[sk] = fit_prior_race(int(sk))

    rows = []
    deg_values = [
        rec["mean_medium_hard_deg"]
        for rec in diagnostics["per_race"].values()
        if rec.get("mean_medium_hard_deg") is not None
    ]
    for extra in extra_fits.values():
        if extra and extra.get("usable") and extra.get("mean_medium_hard_deg") is not None:
            deg_values.append(extra["mean_medium_hard_deg"])
    q1, q2 = np.percentile(deg_values, [33, 67]) if deg_values else (0.03, 0.06)

    for i, session in enumerate(calendar, start=1):
        circuit = session["circuit_short_name"]
        hist = census_by_circuit.get(circuit, [])
        dry_hist = [r for r in hist if r["dry"]]
        sc_rate = float(np.mean([r["sc_or_vsc"] for r in hist])) if hist else None
        deg = None
        source = None
        r2 = None
        n_clean = None
        session_keys = [r["session_key"] for r in hist]
        if circuit in fitted:
            deg = fitted[circuit]["mean_medium_hard_deg"]
            r2 = fitted[circuit]["linear_params"]["r_squared"]
            n_clean = fitted[circuit]["n_clean"]
            source = "benchmark_fit"
        else:
            usable = [extra_fits[r["session_key"]] for r in dry_hist if extra_fits.get(r["session_key"], {}).get("usable")]
            if usable:
                deg = float(np.mean([u["mean_medium_hard_deg"] for u in usable if u.get("mean_medium_hard_deg") is not None]))
                r2 = float(np.mean([u["r_squared"] for u in usable]))
                n_clean = int(np.sum([u["clean_laps"] for u in usable]))
                source = "prior_fit"
        if deg is None:
            archetype = "unavailable"
        elif deg >= q2:
            archetype = "high"
        elif deg <= q1:
            archetype = "low"
        else:
            archetype = "medium"
        rows.append(
            {
                "round": i,
                "date": str(session["date_start"])[:10],
                "circuit": circuit,
                "country": session.get("country_name"),
                "session_key_2027": session["session_key"],
                "historical_session_keys": ",".join(str(k) for k in session_keys),
                "n_historical_races": len(hist),
                "n_historical_dry": len(dry_hist),
                "sc_vsc_rate_2025_2026": sc_rate,
                "mean_medium_hard_deg": deg,
                "deg_r_squared": r2,
                "deg_clean_laps": n_clean,
                "deg_source": source,
                "degradation_archetype": archetype,
                "note": (
                    "No 2025-2026 OpenF1 race on this circuit"
                    if not hist
                    else ("No dry historical race" if not dry_hist else "")
                ),
            }
        )
    table = pd.DataFrame(rows)
    table.to_csv(PRIORS / "circuit_priors_2027.csv", index=False)
    table.to_csv(RESEARCH / "circuit_priors_2027.csv", index=False)
    (PRIORS / "extra_prior_fits.json").write_text(json.dumps(extra_fits, indent=2, default=str) + "\n")
    return table


def make_figures(team_table: pd.DataFrame, dirty: dict, priors: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ordered = team_table.sort_values("median_s")
    ax.barh(ordered["team_name"], ordered["median_s"], color="#1f4e79")
    ax.errorbar(
        ordered["median_s"],
        ordered["team_name"],
        xerr=[ordered["median_s"] - ordered["q1_s"], ordered["q3_s"] - ordered["median_s"]],
        fmt="none",
        ecolor="black",
        capsize=3,
    )
    ax.set_xlabel("Green-flag pit-loss median and IQR (s)")
    ax.set_title("Team pit-stop loss distributions across the dry-race benchmark")
    fig.tight_layout()
    fig.savefig(FIGURES / "13_team_pit_loss.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8))
    labels = ["Gap < 1.0 s", "Gap < 1.5 s"]
    vals = [dirty.get("penalty_under_1_0_s") or 0, dirty.get("penalty_under_1_5_s") or 0]
    ax.bar(labels, vals, color=["#c0392b", "#d4a017"])
    ax.axhline(0, color="black", linewidth=1)
    ax.set_ylabel("Estimated lap-time penalty (s)")
    ax.set_title("Empirical dirty-air penalty from OpenF1 intervals")
    fig.tight_layout()
    fig.savefig(FIGURES / "14_dirty_air_penalty.png", dpi=160)
    plt.close(fig)

    plot = priors.dropna(subset=["mean_medium_hard_deg"]).sort_values("mean_medium_hard_deg")
    fig, ax = plt.subplots(figsize=(9, 6.5))
    colors = {"high": "#c0392b", "medium": "#d4a017", "low": "#1f4e79"}
    ax.barh(plot["circuit"] + " (" + plot["date"] + ")", plot["mean_medium_hard_deg"], color=[colors.get(a, "gray") for a in plot["degradation_archetype"]])
    ax.set_xlabel("Mean Medium/Hard degradation prior (s/lap)")
    ax.set_title("2027 circuit degradation priors from 2025-2026 OpenF1 fits")
    fig.tight_layout()
    fig.savefig(FIGURES / "15_2027_circuit_priors.png", dpi=160)
    plt.close(fig)


def main() -> None:
    team_table = team_pit_table()
    dirty = dirty_air_models()
    traffic = traffic_undercut(dirty)
    team_mc = team_specific_monte_carlo(team_table)
    priors = build_2027_priors()
    make_figures(team_table, dirty, priors)
    summary = {
        "n_teams": int(len(team_table)),
        "dirty_air": dirty,
        "n_traffic_rows": int(len(traffic)),
        "team_monte_carlo": {k: team_mc[k] for k in team_mc if k != "races"},
        "n_2027_rounds": int(len(priors)),
        "n_2027_with_deg_prior": int(priors["mean_medium_hard_deg"].notna().sum()),
    }
    (RESEARCH / "preseason_maxout_summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
