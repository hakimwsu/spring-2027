"""GPT | Historical replay of next-lap pace, plus an independent Piastri laps 5–7 check."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor

MODELS = ["last", "mean3", "median3", "robust"]
FEATURES = ["old_minus_last", "middle_minus_last"]


def intervals(control):
    """Pair track-wide deployments with actual track clear, including silent laps."""
    start = None
    windows = []
    for r in control.sort_values("date").itertuples():
        if r.message in ("SAFETY CAR DEPLOYED", "VSC DEPLOYED") and start is None:
            start = pd.Timestamp(r.date)
        if r.message == "TRACK CLEAR" and start is not None:
            windows.append((start, pd.Timestamp(r.date)))
            start = None
    if start is not None:
        raise ValueError("No TRACK CLEAR after deployment")
    return windows


def prepare(folder):
    df = pd.read_csv(folder / "laps_flagged.csv").sort_values(
        ["driver_number", "lap_number"]).reset_index(drop=True)
    if df.duplicated(["driver_number", "lap_number"]).any() or df.session_key.nunique() != 1:
        raise ValueError("Expected one session and one row per driver-lap")
    stamp = pd.to_datetime(df.date_start, utc=True, format="mixed")
    end = stamp + pd.to_timedelta(df.lap_duration, unit="s")
    timed = pd.Series(False, index=df.index)
    for start, clear in intervals(pd.read_csv(folder / "race_control.csv")):
        timed |= (stamp < clear) & (end > start)
    df["added_caution"] = timed & ~df.is_sc_vsc_lap
    df["blocked"] = timed | df.is_sc_vsc_lap
    g = df.groupby("driver_number")
    previous_in = g.is_pit_in_lap.shift(1, fill_value=False) & g.lap_number.diff().eq(1)
    next_out = g.is_pit_out_lap.shift(-1, fill_value=False) & g.lap_number.diff(-1).eq(-1)
    # Next out-lap is used only for retrospective target classification.
    df["pit_known"] = df.is_pit_in_lap | df.is_pit_out_lap | previous_in
    df["pit"] = df.pit_known | next_out
    # A flag based on leader lap number could first arrive after another
    # driver's finish. Use actual overlap for history and both masks for scoring.
    df["observed_ok"] = (df.lap_number.ge(2) & stamp.notna() & df.lap_duration.gt(0)
                         & np.isfinite(df.lap_duration) & ~timed & ~df.pit_known)
    df["eligible"] = df.observed_ok & ~df.pit & ~df.blocked
    return df


def windows(df):
    """Forecast each recorded lap from the three immediately preceding observations."""
    g = df.groupby("driver_number")
    valid = pd.Series(True, index=df.index)
    for lag in (1, 2, 3):
        valid &= (g.observed_ok.shift(lag, fill_value=False) &
                  (df.lap_number - g.lap_number.shift(lag)).eq(lag))
    prior = pd.concat([g.lap_duration.shift(k) for k in (3, 2, 1)], axis=1)
    out = df[["driver_number", "lap_number", "lap_duration", "eligible"]].copy()
    out["issued"] = valid
    out["last"] = prior.iloc[:, -1]
    out["median3"] = prior.median(axis=1)
    out["mean3"] = prior.mean(axis=1)
    for i, col in enumerate(FEATURES):
        out[col] = (prior.iloc[:, i] - out["last"]).clip(-2, 2)
    return out


def model_fit(train):
    """Learn a bounded correction to persistence using only development races."""
    fit = HuberRegressor(epsilon=1.35, alpha=1.0).fit(
        train[FEATURES], train.lap_duration - train["last"])
    return {"intercept": float(fit.intercept_), **dict(zip(FEATURES, fit.coef_.tolist()))}


def predict(data, weights):
    correction = weights["intercept"] + sum(weights[k]*data[k] for k in FEATURES)
    return data["last"] + correction.clip(-1, 1)


def score(df, race):
    keep = df[df.issued & df.eligible]
    rows = []
    for model in MODELS:
        err = keep[model] - keep.lap_duration
        rows.append(dict(race=race, model=model, recorded_laps=len(df),
                         eligible=int(df.eligible.sum()), issued=int(df.issued.sum()),
                         scored=len(keep), mae=err.abs().mean(), rmse=np.sqrt((err**2).mean()),
                         median_abs=err.abs().median(), p90_abs=err.abs().quantile(.9),
                         bias=err.mean()))
    return rows


def piastri(df, race):
    """No updating forecasts after lap 4. Results can be missing or inapplicable."""
    car = df[df.driver_number == 81].set_index("lap_number")
    hist = car.reindex([2, 3, 4])
    ready = hist.observed_ok.eq(True).all()
    rows = []
    for lap in (5, 6, 7):
        state = ("no_history" if not ready else "missing_target" if lap not in car.index
                 else "excluded" if not car.at[lap, "eligible"] else "scored")
        row = dict(race=race, driver=81, target_lap=lap, status=state)
        if ready:
            row.update(compound_at_4=hist.at[4, "compound"], last=hist.at[4, "lap_duration"],
                       median3=hist.lap_duration.median(), mean3=hist.lap_duration.mean())
        if state == "scored":
            row["actual"] = car.at[lap, "lap_duration"]
        rows.append(row)
    return rows


def run(root: Path, out: Path):
    races, checks, fixed = {}, [], []
    for folder in sorted((root / "f1-pit-strategy/data/benchmark").glob("20*_*")):
        if not (folder / "laps_flagged.csv").exists():
            continue
        df = prepare(folder)
        name = folder.name
        w = windows(df)
        races[name] = w
        fixed.extend(piastri(df, name))
        checks.append(dict(race=name, session=int(df.session_key.iloc[0]), records=len(df),
                           control_overlap_added=int(df.added_caution.sum()),
                           pit_inferred_only=int((df.pit & ~df.pit_known).sum()),
                           acceptable=int(df.eligible.sum())))
    train = pd.concat([w for name, w in races.items() if name.startswith("2025_")])
    weights = model_fit(train[train.eligible & train.issued])
    (out / "lap_weights.json").write_text(json.dumps(weights, indent=2) + "\n", encoding="utf-8")
    metrics, drivers = [], []
    for name, w in races.items():
        w["robust"] = predict(w, weights)
        metrics.extend(score(w, name))
        for car, rows in w.groupby("driver_number"):
            if (rows.eligible & rows.issued).any():
                record = {"race": name, "driver": car}
                for s in score(rows, name):
                    record["scored"] = s["scored"]
                    record[s["model"] + "_mae"] = s["mae"]
                drivers.append(record)
    for year in ("2025", "2026"):
        pooled = pd.concat([w for name, w in races.items() if name.startswith(year)])
        metrics.extend(score(pooled, year + "_pooled"))
    aligned = pd.concat([v for k,v in races.items() if k in ("2026_hungary", "2026_spain")])
    metrics.extend(score(aligned, "2026_without_australia"))
    for key, rows in [("lap_scores", metrics), ("lap_drivers", drivers),
                      ("lap_audit", checks), ("piastri_5_7", fixed)]:
        pd.DataFrame(rows).to_csv(out / f"{key}.csv", index=False, float_format="%.5f")
