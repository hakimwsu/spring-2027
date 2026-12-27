"""Shared OpenF1 fetch, cleaning, and modelling helpers.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests
import statsmodels.formula.api as smf
from sklearn.model_selection import KFold
from statsmodels.stats.stattools import jarque_bera

BASE = "https://api.openf1.org/v1"
HEADERS = {"User-Agent": "spring-2027-grok-bot/1.0 (academic sports analytics)"}
DRY_COMPOUNDS = {"SOFT", "MEDIUM", "HARD"}

BENCHMARK_RACES = [
    {
        "slug": "2025_hungary",
        "year": 2025,
        "gp": "Hungary",
        "session_key": 9928,
        "circuit": "Hungaroring",
        "prior_deg_class": "high",
    },
    {
        "slug": "2025_spain",
        "year": 2025,
        "gp": "Spain",
        "session_key": 9971,
        "circuit": "Catalunya",
        "prior_deg_class": "high",
    },
    {
        "slug": "2025_italy",
        "year": 2025,
        "gp": "Italy",
        "session_key": 9912,
        "circuit": "Monza",
        "prior_deg_class": "low",
    },
    {
        "slug": "2026_spain",
        "year": 2026,
        "gp": "Spain",
        "session_key": 11307,
        "circuit": "Catalunya",
        "prior_deg_class": "high",
    },
    {
        "slug": "2026_hungary",
        "year": 2026,
        "gp": "Hungary",
        "session_key": 11342,
        "circuit": "Hungaroring",
        "prior_deg_class": "high",
    },
    {
        "slug": "2026_australia",
        "year": 2026,
        "gp": "Australia",
        "session_key": 11234,
        "circuit": "Melbourne",
        "prior_deg_class": "low",
    },
    {
        "slug": "2025_bahrain",
        "year": 2025,
        "gp": "Bahrain",
        "session_key": 10014,
        "circuit": "Sakhir",
        "prior_deg_class": "high",
    },
    {
        "slug": "2025_japan",
        "year": 2025,
        "gp": "Japan",
        "session_key": 10006,
        "circuit": "Suzuka",
        "prior_deg_class": "medium",
    },
    {
        "slug": "2026_qatar",
        "year": 2026,
        "gp": "Qatar",
        "session_key": 11428,
        "circuit": "Lusail",
        "prior_deg_class": "high",
    },
    {
        "slug": "2026_abudhabi",
        "year": 2026,
        "gp": "Abu Dhabi",
        "session_key": 11436,
        "circuit": "Yas Marina Circuit",
        "prior_deg_class": "low",
    },
]


def get_json(endpoint: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    url = f"{BASE}/{endpoint}"
    for attempt in range(6):
        response = requests.get(url, params=params, headers=HEADERS, timeout=90)
        if response.status_code == 429:
            time.sleep(2 ** attempt)
            continue
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            raise RuntimeError(f"Unexpected payload from {url}: {type(payload)}")
        return payload
    raise RuntimeError(f"Rate-limited too many times for {url}")


def sc_vsc_laps(race_control: pd.DataFrame) -> set[int]:
    if race_control.empty:
        return set()
    rc = race_control.copy()
    rc["lap_number"] = pd.to_numeric(rc.get("lap_number"), errors="coerce")
    active = False
    flagged: set[int] = set()
    current_lap = None
    sort_cols = [c for c in ["lap_number", "date"] if c in rc.columns]
    for _, row in rc.sort_values(sort_cols, na_position="last").iterrows():
        message = str(row.get("message") or "").upper()
        lap = row.get("lap_number")
        if pd.notna(lap):
            current_lap = int(lap)
        starts = (
            ("SAFETY CAR DEPLOYED" in message)
            or ("VIRTUAL SAFETY CAR DEPLOYED" in message)
            or ("VSC DEPLOYED" in message)
        )
        ends = (
            "SAFETY CAR IN THIS LAP" in message
            or "VIRTUAL SAFETY CAR ENDING" in message
            or "VSC ENDING" in message
            or message.strip() == "SAFETY CAR ENDING"
        )
        if starts:
            active = True
        if active and current_lap is not None:
            flagged.add(current_lap)
        if ends:
            if current_lap is not None:
                flagged.add(current_lap)
            active = False
    return flagged


def attach_stints(laps: pd.DataFrame, stints: pd.DataFrame) -> pd.DataFrame:
    laps = laps.copy()
    stints = stints.copy()
    laps["driver_number"] = laps["driver_number"].astype(int)
    stints["driver_number"] = stints["driver_number"].astype(int)
    stints["lap_start"] = pd.to_numeric(stints["lap_start"], errors="coerce")
    stints["lap_end"] = pd.to_numeric(stints["lap_end"], errors="coerce")
    stints["tyre_age_at_start"] = pd.to_numeric(stints["tyre_age_at_start"], errors="coerce").fillna(0)

    pieces = []
    for driver, driver_laps in laps.groupby("driver_number"):
        driver_stints = stints[stints["driver_number"] == driver].sort_values("stint_number")
        assigned = driver_laps.copy()
        assigned["stint_number"] = np.nan
        assigned["compound"] = pd.NA
        assigned["tyre_age"] = np.nan
        assigned["stint_lap"] = np.nan
        for _, stint in driver_stints.iterrows():
            if pd.isna(stint["lap_start"]) or pd.isna(stint["lap_end"]):
                continue
            mask = assigned["lap_number"].between(int(stint["lap_start"]), int(stint["lap_end"]))
            assigned.loc[mask, "stint_number"] = stint["stint_number"]
            assigned.loc[mask, "compound"] = stint["compound"]
            assigned.loc[mask, "stint_lap"] = assigned.loc[mask, "lap_number"] - int(stint["lap_start"]) + 1
            assigned.loc[mask, "tyre_age"] = (
                assigned.loc[mask, "stint_lap"] - 1 + float(stint["tyre_age_at_start"])
            )
        pieces.append(assigned)
    return pd.concat(pieces, ignore_index=True) if pieces else laps


def clean_session_laps(
    laps: pd.DataFrame,
    stints: pd.DataFrame,
    pits: pd.DataFrame,
    drivers: pd.DataFrame,
    race_control: pd.DataFrame,
    weather: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    laps = laps.copy()
    pits = pits.copy()
    laps["lap_number"] = pd.to_numeric(laps["lap_number"], errors="coerce")
    laps["lap_duration"] = pd.to_numeric(laps["lap_duration"], errors="coerce")
    laps["is_pit_out_lap"] = laps["is_pit_out_lap"].astype(str).str.lower().isin(["true", "1"])
    if not pits.empty:
        pits["lap_number"] = pd.to_numeric(pits["lap_number"], errors="coerce")
        pits["driver_number"] = pits["driver_number"].astype(int)
    else:
        pits = pd.DataFrame(columns=["driver_number", "lap_number"])

    merged = attach_stints(laps, stints)
    keep_driver_cols = [c for c in ["driver_number", "name_acronym", "full_name", "team_name"] if c in drivers.columns]
    if keep_driver_cols:
        drivers = drivers.copy()
        drivers["driver_number"] = drivers["driver_number"].astype(int)
        merged = merged.merge(drivers[keep_driver_cols], on="driver_number", how="left")

    pit_in = set(zip(pits["driver_number"], pits["lap_number"].astype("Int64"))) if len(pits) else set()
    merged["is_pit_in_lap"] = [
        (int(d), int(l)) in pit_in if pd.notna(l) else False
        for d, l in zip(merged["driver_number"], merged["lap_number"])
    ]
    sc_laps = sc_vsc_laps(race_control)
    merged["is_sc_vsc_lap"] = merged["lap_number"].isin(sc_laps)
    merged["is_lap_1"] = merged["lap_number"].eq(1)
    merged["missing_time"] = merged["lap_duration"].isna()
    merged["unknown_compound"] = ~merged["compound"].isin(DRY_COMPOUNDS)

    candidate = merged[
        ~merged["missing_time"]
        & ~merged["is_lap_1"]
        & ~merged["is_pit_out_lap"]
        & ~merged["is_pit_in_lap"]
        & ~merged["is_sc_vsc_lap"]
    ]
    medians = candidate.groupby("driver_number")["lap_duration"].median()
    merged["driver_median_lap"] = merged["driver_number"].map(medians)
    merged["is_outlier_107"] = merged["lap_duration"] > (1.07 * merged["driver_median_lap"])
    merged["keep_for_model"] = (
        ~merged["missing_time"]
        & ~merged["is_lap_1"]
        & ~merged["is_pit_out_lap"]
        & ~merged["is_pit_in_lap"]
        & ~merged["is_sc_vsc_lap"]
        & ~merged["unknown_compound"]
        & ~merged["is_outlier_107"]
        & merged["tyre_age"].notna()
    )
    clean = merged[merged["keep_for_model"]].copy().sort_values(["driver_number", "lap_number"])
    rain_samples = 0
    if weather is not None and not weather.empty and "rainfall" in weather.columns:
        rain_samples = int(pd.to_numeric(weather["rainfall"], errors="coerce").fillna(0).gt(0).sum())
    summary = {
        "raw_laps": int(len(merged)),
        "clean_laps": int(len(clean)),
        "removed_missing_time": int(merged["missing_time"].sum()),
        "removed_lap_1": int(merged["is_lap_1"].sum()),
        "removed_pit_out": int(merged["is_pit_out_lap"].sum()),
        "removed_pit_in": int(merged["is_pit_in_lap"].sum()),
        "sc_vsc_laps": sorted(sc_laps),
        "removed_sc_vsc": int(merged["is_sc_vsc_lap"].sum()),
        "removed_outlier_107": int((merged["is_outlier_107"] & ~merged["missing_time"]).sum()),
        "rainfall_samples": rain_samples,
        "compounds_clean": {str(k): int(v) for k, v in clean["compound"].value_counts().to_dict().items()},
        "max_lap": int(merged["lap_number"].max()) if merged["lap_number"].notna().any() else 0,
        "n_drivers": int(merged["driver_number"].nunique()),
    }
    return merged, clean, summary


def estimate_pit_loss(flagged: pd.DataFrame, pits: pd.DataFrame, clean: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    if pits.empty:
        empty = pd.DataFrame()
        return empty, {
            "n_pit_events_matched": 0,
            "n_plausible": 0,
            "median_empirical_pit_loss_s": None,
            "mean_empirical_pit_loss_s": None,
            "std_empirical_pit_loss_s": None,
        }
    pits = pits.copy()
    pits["driver_number"] = pits["driver_number"].astype(int)
    pits["lap_number"] = pd.to_numeric(pits["lap_number"], errors="coerce")
    pits["lane_duration"] = pd.to_numeric(pits.get("lane_duration"), errors="coerce")
    driver_pace = clean.groupby("driver_number")["lap_duration"].median()
    rows = []
    for _, pit in pits.iterrows():
        driver = int(pit["driver_number"])
        in_lap = pit["lap_number"]
        if pd.isna(in_lap):
            continue
        in_lap = int(in_lap)
        out_lap = in_lap + 1
        dlap = flagged[flagged["driver_number"] == driver]
        in_time = dlap.loc[dlap["lap_number"] == in_lap, "lap_duration"]
        out_time = dlap.loc[dlap["lap_number"] == out_lap, "lap_duration"]
        pace = driver_pace.get(driver, np.nan)
        if in_time.empty or out_time.empty or pd.isna(pace):
            continue
        in_time = float(in_time.iloc[0])
        out_time = float(out_time.iloc[0])
        if pd.isna(in_time) or pd.isna(out_time):
            continue
        loss = (in_time + out_time) - 2.0 * float(pace)
        sc_stop = bool(dlap.loc[dlap["lap_number"] == in_lap, "is_sc_vsc_lap"].fillna(False).any()) if "is_sc_vsc_lap" in dlap.columns else False
        rows.append(
            {
                "driver_number": driver,
                "in_lap": in_lap,
                "out_lap": out_lap,
                "in_lap_time": in_time,
                "out_lap_time": out_time,
                "driver_median_clean_lap": float(pace),
                "lane_duration": None if pd.isna(pit["lane_duration"]) else float(pit["lane_duration"]),
                "empirical_pit_loss": loss,
                "sc_vsc_stop": sc_stop,
            }
        )
    detail = pd.DataFrame(rows)
    if detail.empty:
        return detail, {
            "n_pit_events_matched": 0,
            "n_plausible": 0,
            "median_empirical_pit_loss_s": None,
            "mean_empirical_pit_loss_s": None,
            "std_empirical_pit_loss_s": None,
        }
    # Keep green-flag stops whose in-lap/out-lap loss is in a physically typical window.
    # Wider windows retain incident-contaminated stops, which inflate the median.
    plausible = detail[(detail["empirical_pit_loss"] > 12) & (detail["empirical_pit_loss"] < 32)]
    green = plausible[~plausible["sc_vsc_stop"]] if "sc_vsc_stop" in plausible.columns else plausible
    if len(green) < 5:
        fallback = detail[(detail["empirical_pit_loss"] > 10) & (detail["empirical_pit_loss"] < 40)]
        green = fallback[~fallback["sc_vsc_stop"]] if "sc_vsc_stop" in fallback.columns else fallback
    use = green if len(green) else plausible
    summary = {
        "n_pit_events_matched": int(len(detail)),
        "n_plausible": int(len(use)),
        "median_empirical_pit_loss_s": float(use["empirical_pit_loss"].median()) if len(use) else None,
        "mean_empirical_pit_loss_s": float(use["empirical_pit_loss"].mean()) if len(use) else None,
        "std_empirical_pit_loss_s": float(use["empirical_pit_loss"].std(ddof=1)) if len(use) > 1 else None,
        "median_lane_duration_s": float(detail["lane_duration"].median()) if detail["lane_duration"].notna().any() else None,
        "n_sc_vsc_stops": int(detail["sc_vsc_stop"].sum()) if "sc_vsc_stop" in detail.columns else 0,
    }
    return detail, summary


def fetch_session_tables(session_key: int) -> dict[str, Any]:
    sessions = get_json("sessions", {"session_key": session_key})
    if not sessions:
        raise RuntimeError(f"No OpenF1 session for session_key={session_key}")
    session = sessions[0]
    meetings = get_json("meetings", {"meeting_key": session["meeting_key"]})
    meeting = meetings[0] if meetings else {}
    tables = {
        "session": session,
        "meeting": meeting,
        "drivers": pd.DataFrame(get_json("drivers", {"session_key": session_key})),
        "laps": pd.DataFrame(get_json("laps", {"session_key": session_key})),
        "stints": pd.DataFrame(get_json("stints", {"session_key": session_key})),
        "pits": pd.DataFrame(get_json("pit", {"session_key": session_key})),
        "weather": pd.DataFrame(get_json("weather", {"session_key": session_key})),
        "race_control": pd.DataFrame(get_json("race_control", {"session_key": session_key})),
        "results": pd.DataFrame(get_json("session_result", {"session_key": session_key})),
        "intervals": pd.DataFrame(get_json("intervals", {"session_key": session_key})),
    }
    return tables


def write_session_tables(dest: Path, tables: dict[str, Any], extra_meta: dict | None = None) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    session = tables["session"]
    meeting = tables["meeting"]
    session_key = int(session["session_key"])
    meta = {
        "source": "OpenF1 public API",
        "source_base_url": BASE,
        "session_key": session_key,
        "meeting_key": session.get("meeting_key"),
        "season": session.get("year"),
        "session_name": session.get("session_name"),
        "meeting_name": meeting.get("meeting_name"),
        "meeting_official_name": meeting.get("meeting_official_name"),
        "circuit": session.get("circuit_short_name"),
        "location": session.get("location"),
        "country": session.get("country_name"),
        "date_start_utc": session.get("date_start"),
        "n_drivers": int(tables["drivers"]["driver_number"].nunique()) if not tables["drivers"].empty else 0,
        "n_laps_raw": int(len(tables["laps"])),
        "n_stints": int(len(tables["stints"])),
        "n_pits": int(len(tables["pits"])),
        "n_intervals": int(len(tables["intervals"])) if "intervals" in tables else 0,
        "endpoints": {
            "sessions": f"{BASE}/sessions?session_key={session_key}",
            "laps": f"{BASE}/laps?session_key={session_key}",
            "stints": f"{BASE}/stints?session_key={session_key}",
            "pit": f"{BASE}/pit?session_key={session_key}",
            "weather": f"{BASE}/weather?session_key={session_key}",
            "race_control": f"{BASE}/race_control?session_key={session_key}",
            "drivers": f"{BASE}/drivers?session_key={session_key}",
            "session_result": f"{BASE}/session_result?session_key={session_key}",
            "intervals": f"{BASE}/intervals?session_key={session_key}",
        },
    }
    if extra_meta:
        meta.update(extra_meta)
    tables["drivers"].to_csv(dest / "drivers.csv", index=False)
    tables["laps"].to_csv(dest / "laps_raw.csv", index=False)
    tables["stints"].to_csv(dest / "stints.csv", index=False)
    tables["pits"].to_csv(dest / "pits.csv", index=False)
    tables["weather"].to_csv(dest / "weather.csv", index=False)
    tables["race_control"].to_csv(dest / "race_control.csv", index=False)
    tables["results"].to_csv(dest / "session_result.csv", index=False)
    if "intervals" in tables:
        tables["intervals"].to_csv(dest / "intervals.csv", index=False)
    (dest / "session_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta


def prepare_model_frame(clean: pd.DataFrame) -> pd.DataFrame:
    frame = clean.copy()
    present = [c for c in ["SOFT", "MEDIUM", "HARD"] if c in set(frame["compound"].dropna().astype(str))]
    frame["compound"] = pd.Categorical(frame["compound"], categories=present)
    frame["driver_number"] = frame["driver_number"].astype(int)
    frame["tyre_age"] = pd.to_numeric(frame["tyre_age"], errors="coerce")
    frame["lap_number"] = pd.to_numeric(frame["lap_number"], errors="coerce")
    frame["lap_duration"] = pd.to_numeric(frame["lap_duration"], errors="coerce")
    frame["tyre_age2"] = frame["tyre_age"] ** 2
    if "team_name" not in frame.columns:
        frame["team_name"] = "unknown"
    frame["team_name"] = frame["team_name"].fillna("unknown")
    return frame.dropna(subset=["lap_duration", "tyre_age", "lap_number", "compound"])


def add_cliff(frame: pd.DataFrame, knot: float) -> pd.DataFrame:
    out = frame.copy()
    out["cliff"] = np.maximum(out["tyre_age"] - float(knot), 0.0)
    return out


def formula_for(kind: str, fe: str = "driver") -> str:
    fe_term = "C(driver_number)" if fe == "driver" else "C(team_name)"
    base = f"lap_duration ~ {fe_term} + C(compound) + lap_number"
    if kind == "linear":
        return base + " + tyre_age:C(compound)"
    if kind == "quadratic":
        return base + " + tyre_age:C(compound) + tyre_age2:C(compound)"
    if kind == "piecewise":
        return base + " + tyre_age:C(compound) + cliff:C(compound)"
    raise ValueError(kind)


def fit_ols(frame: pd.DataFrame, formula: str):
    return smf.ols(formula, data=frame).fit()


def rmse(y_true, y_pred) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def kfold_rmse(frame: pd.DataFrame, formula: str, n_splits: int = 5, seed: int = 2027) -> dict:
    kf = KFold(n_splits=n_splits, shuffle=True, random_state=seed)
    scores = []
    for train_idx, test_idx in kf.split(frame):
        train = frame.iloc[train_idx]
        test = frame.iloc[test_idx]
        try:
            model = smf.ols(formula, data=train).fit()
            pred = model.predict(test)
            mask = pred.notna()
            if mask.sum() == 0:
                continue
            scores.append(rmse(test.loc[mask, "lap_duration"], pred[mask]))
        except Exception:
            continue
    return {
        "n_splits": n_splits,
        "fold_rmse": scores,
        "mean_rmse": float(np.mean(scores)) if scores else None,
        "std_rmse": float(np.std(scores, ddof=1)) if len(scores) > 1 else None,
    }


def coefficient_table(model) -> list[dict]:
    conf = model.conf_int()
    rows = []
    for name in model.params.index:
        if str(name).startswith("C(driver_number)") or str(name).startswith("C(team_name)"):
            continue
        rows.append(
            {
                "term": str(name),
                "estimate": float(model.params[name]),
                "std_error": float(model.bse[name]),
                "p_value": float(model.pvalues[name]),
                "ci95_low": float(conf.loc[name, 0]),
                "ci95_high": float(conf.loc[name, 1]),
            }
        )
    return rows


def residual_diagnostics(model) -> dict:
    resid = np.asarray(model.resid, dtype=float)
    fitted = np.asarray(model.fittedvalues, dtype=float)
    return {
        "resid_mean": float(np.mean(resid)),
        "resid_std": float(np.std(resid, ddof=1)),
        "resid_skew": float(pd.Series(resid).skew()),
        "resid_kurtosis": float(pd.Series(resid).kurtosis()),
        "corr_abs_resid_fitted": float(pd.Series(np.abs(resid)).corr(pd.Series(fitted))),
        "jarque_bera_p": float(jarque_bera(resid)[1]),
    }


def select_cliff_knot(frame: pd.DataFrame, fe: str = "driver") -> tuple[int, Any]:
    best_knot = 15
    best_model = None
    best_aic = np.inf
    for knot in range(8, 26):
        trial = add_cliff(frame, knot)
        model = fit_ols(trial, formula_for("piecewise", fe=fe))
        if model.aic < best_aic:
            best_aic = float(model.aic)
            best_knot = knot
            best_model = model
    return best_knot, best_model


def model_bundle(frame: pd.DataFrame, fe: str = "driver") -> dict:
    linear = fit_ols(frame, formula_for("linear", fe=fe))
    quadratic = fit_ols(frame, formula_for("quadratic", fe=fe))
    knot, piecewise = select_cliff_knot(frame, fe=fe)
    piecewise_frame = add_cliff(frame, knot)
    bundles = {}
    for name, model, data, formula in (
        ("linear", linear, frame, formula_for("linear", fe=fe)),
        ("quadratic", quadratic, frame, formula_for("quadratic", fe=fe)),
        ("piecewise", piecewise, piecewise_frame, formula_for("piecewise", fe=fe)),
    ):
        bundles[name] = {
            "formula": formula,
            "n_obs": int(model.nobs),
            "r_squared": float(model.rsquared),
            "adj_r_squared": float(model.rsquared_adj),
            "rmse": rmse(model.model.endog, model.fittedvalues),
            "aic": float(model.aic),
            "bic": float(model.bic),
            "coefficients": coefficient_table(model),
            "cv": kfold_rmse(data, formula),
            "residuals": residual_diagnostics(model),
            "cliff_knot": knot if name == "piecewise" else None,
        }
    ranked = sorted(bundles.items(), key=lambda kv: kv[1]["aic"])
    return {
        "fixed_effects": fe,
        "models": bundles,
        "preferred_by_aic": ranked[0][0],
        "preferred_by_cv": min(bundles.items(), key=lambda kv: kv[1]["cv"]["mean_rmse"] or 1e9)[0],
        "cliff_knot": knot,
    }


def extract_linear_params(model, clean: pd.DataFrame) -> dict:
    coef = model.params.to_dict()
    driver_intercepts = {
        k.replace("C(driver_number)[T.", "").rstrip("]"): float(v)
        for k, v in coef.items()
        if str(k).startswith("C(driver_number)")
    }
    base_intercept = float(coef["Intercept"])
    mean_driver_effect = float(np.mean([0.0] + list(driver_intercepts.values()))) if driver_intercepts else 0.0
    field_intercept = base_intercept + mean_driver_effect
    return {
        "field_average_intercept": field_intercept,
        "compound_offset_medium_vs_soft": float(coef.get("C(compound)[T.MEDIUM]", np.nan)),
        "compound_offset_hard_vs_soft": float(coef.get("C(compound)[T.HARD]", np.nan)),
        "deg_soft_s_per_lap": float(coef.get("tyre_age:C(compound)[SOFT]", np.nan)),
        "deg_medium_s_per_lap": float(coef.get("tyre_age:C(compound)[MEDIUM]", np.nan)),
        "deg_hard_s_per_lap": float(coef.get("tyre_age:C(compound)[HARD]", np.nan)),
        "lap_number_coef": float(coef.get("lap_number", np.nan)),
        "fuel_gain_s_per_lap": float(-coef.get("lap_number", np.nan)),
        "n_obs": int(model.nobs),
        "r_squared": float(model.rsquared),
    }


def census_sc_vsc(years: tuple[int, ...] = (2025, 2026)) -> dict:
    rows = []
    for year in years:
        sessions = get_json("sessions", {"year": year, "session_name": "Race"})
        for session in sessions:
            if session.get("is_cancelled"):
                continue
            sk = int(session["session_key"])
            rc = pd.DataFrame(get_json("race_control", {"session_key": sk}))
            weather = pd.DataFrame(get_json("weather", {"session_key": sk}))
            rain = 0
            if not weather.empty and "rainfall" in weather.columns:
                rain = int(pd.to_numeric(weather["rainfall"], errors="coerce").fillna(0).gt(0).sum())
            messages = " | ".join(rc.get("message", pd.Series(dtype=str)).astype(str)).upper() if not rc.empty else ""
            sc = "SAFETY CAR DEPLOYED" in messages
            vsc = ("VIRTUAL SAFETY CAR DEPLOYED" in messages) or ("VSC DEPLOYED" in messages)
            sc_laps = sorted(sc_vsc_laps(rc)) if not rc.empty else []
            rows.append(
                {
                    "year": year,
                    "session_key": sk,
                    "circuit": session.get("circuit_short_name"),
                    "rainfall_samples": rain,
                    "dry": rain == 0,
                    "safety_car": sc,
                    "vsc": vsc,
                    "sc_or_vsc": sc or vsc,
                    "n_sc_vsc_laps": len(sc_laps),
                    "sc_vsc_laps": sc_laps,
                }
            )
            time.sleep(0.15)
    dry = [r for r in rows if r["dry"]]
    return {
        "n_races": len(rows),
        "n_sc_or_vsc": int(sum(r["sc_or_vsc"] for r in rows)),
        "p_sc_or_vsc": float(np.mean([r["sc_or_vsc"] for r in rows])) if rows else None,
        "n_dry": len(dry),
        "n_dry_sc_or_vsc": int(sum(r["sc_or_vsc"] for r in dry)),
        "p_dry_sc_or_vsc": float(np.mean([r["sc_or_vsc"] for r in dry])) if dry else None,
        "mean_sc_vsc_laps_when_deployed": float(np.mean([r["n_sc_vsc_laps"] for r in rows if r["sc_or_vsc"]])) if any(r["sc_or_vsc"] for r in rows) else None,
        "races": rows,
    }
