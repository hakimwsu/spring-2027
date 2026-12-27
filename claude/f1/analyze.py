"""Run the whole F1 analysis and write everything to results/. Written by Claude.

Sections
  1. held_out_stints   does the model predict tire stints it has not seen?
  2. hungary           one stop or two, with uncertainty, 2023 to 2026
  3. robustness        does the 2025 answer survive other modelling choices?
  4. breakdown         where Norris and Piastri gained and lost time in 2025
  5. all_races         the stop index against what teams really did
  6. undercuts         real pairs of stops against the model's prediction
  7. check_grok        rechecks of the earlier Grok Bot analysis
"""

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from model import (LapModel, SLICKS, TRAFFIC, add_traffic, best_stops, clean_laps, green_stops,
                   load_laps, pit_losses, search, stop_index)

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
GROK = HERE.parents[1] / "f1-pit-strategy"
SEED, DRAWS = 2027, 2000
# Races where a rule set the number of stops (tire-life caps in Qatar, two compulsory stops in Monaco).
RULED = {(2023, "Qatar"), (2025, "Qatar"), (2026, "Qatar"), (2025, "Monaco")}
warnings.filterwarnings("ignore", category=FutureWarning)


def save(table, name):
    table.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def interval(x):
    return [round(float(v), 4) for v in np.percentile(x, [2.5, 97.5])]


# ---------------------------------------------------------------- 1


def held_out_stints(races):
    """Hide one stint, fit on everything else in the race, predict the hidden stint."""
    rows = []
    for (year, race), d in races.items():
        c = clean_laps(d)
        sizes = c.groupby(["driver", "stint"]).size()
        sizes = sizes[sizes >= 6]
        stints = sizes[sizes.groupby("driver").transform("size") >= 2].index
        full = LapModel(c)
        designs = {
            "no traffic (Grok's form)": LapModel(c, by_compound=True, traffic=False).X,
            "traffic, one wear rate": full.X,
            "traffic, wear by compound": LapModel(c, by_compound=True).X,
            "traffic, curved wear": np.c_[full.X, c.age.to_numpy() ** 2 / 100],
        }
        y, who, which = c.time.to_numpy(), c.driver.to_numpy(object), c.stint.to_numpy()
        for name, X in designs.items():
            for driver, stint in stints:
                hide = (who == driver) & (which == stint)
                beta = np.linalg.lstsq(X[~hide], y[~hide], rcond=None)[0]
                miss = y[hide] - X[hide] @ beta
                rows.append((year, race, name, driver, stint, hide.sum(), (miss**2).mean(), miss.sum()))
    t = pd.DataFrame(rows, columns=["year", "race", "model", "driver", "stint", "laps", "mse", "total_error"])
    typical = t.groupby("model").apply(
        lambda g: pd.Series({
            "stints": len(g),
            "typical_lap_error_s": np.sqrt(g.mse).median(),
            "typical_stint_error_s": g.total_error.abs().median(),
        }), include_groups=False).reset_index()
    by_race = t.groupby(["year", "race", "model"]).mse.median().unstack()
    base = by_race["no traffic (Grok's form)"]
    typical["races_better_than_no_traffic"] = [(by_race[m] < base).sum() for m in typical.model]
    typical["races"] = len(by_race)
    save(typical, "held_out_stints")
    return typical.set_index("model").round(3).to_dict("index")


# ---------------------------------------------------------------- 2


def strategy(model, n_laps, pit_loss):
    one, two = search(model.tire_cost(n_laps), n_laps, pit_loss)
    return one, two, two["time"] - one["time"]


def bootstrap(d, model, n_laps, rng):
    """Resample whole drivers, refit, and redo the strategy search each time."""
    k = len(model.drivers)
    xtx = np.array([model.X[model.groups == g].T @ model.X[model.groups == g] for g in range(k)])
    xty = np.array([model.X[model.groups == g].T @ model.y[model.groups == g] for g in range(k)])
    code = {x: i for i, x in enumerate(pd.unique(clean_laps(d).driver))}
    table, rows = green_stops(d, model)
    owner, times = table.driver.map(code).to_numpy(), table.time.to_numpy()
    out = []
    draw = LapModel.__new__(LapModel)
    draw.__dict__.update(model.__dict__)
    for _ in range(DRAWS):
        weight = np.bincount(rng.integers(0, k, k), minlength=k)
        beta = np.linalg.pinv(np.tensordot(weight, xtx, 1)) @ (weight @ xty)
        draw.b = pd.Series(beta, model.names)
        pit = np.median(np.repeat(times - rows @ beta, weight[owner]))
        one, _, gap = strategy(draw, n_laps, pit)
        wear = draw.b["wear"]
        out.append((gap, wear, pit, stop_index(wear, n_laps, pit), one["MEDIUM"]))
    return pd.DataFrame(out, columns=["two_minus_one", "wear", "pit_loss", "stop_index", "medium_stint"])


def hungary(races):
    rng = np.random.default_rng(SEED)
    rows, curve = [], None
    for year in (2023, 2024, 2025, 2026):
        d = races[(year, "Hungarian")]
        n = int(d.lap.max())
        m = LapModel(clean_laps(d))
        loss = pit_losses(d, m).loss
        pit = loss.median()
        one, two, gap = strategy(m, n, pit)
        boot = bootstrap(d, m, n, rng)
        se = m.standard_errors()
        stops = finisher_stops(d)
        rows.append({
            "year": year, "clean_laps": len(m.y), "track_temp_c": d.track_temp.median(), "r2": m.r2,
            "wear_s_per_lap": m.b["wear"], "wear_se": se["wear"], "fuel_s_per_lap": m.b["fuel"], "fuel_se": se["fuel"],
            "gap_under_1s_cost": m.b["gap<1"], "gap_under_1s_se": se["gap<1"], "gap_1_2s_cost": m.b["gap1-2"],
            "gap_2_3s_cost": m.b["gap2-3"], "pit_loss_s": pit, "stops_timed": len(loss),
            "stop_index": stop_index(m.b["wear"], n, pit),
            "stop_index_low": interval(boot.stop_index)[0], "stop_index_high": interval(boot.stop_index)[1],
            "two_minus_one_s": gap, "low": interval(boot.two_minus_one)[0], "high": interval(boot.two_minus_one)[1],
            "chance_two_stop_faster": (boot.two_minus_one < 0).mean(),
            "best_one_stop": f"{one['MEDIUM']} Medium + {one['HARD']} Hard",
            "best_two_stop_stints": "-".join(map(str, two["stints"])),
            "finishers": len(stops), "one_stoppers": int((stops == 1).sum()), "two_or_more": int((stops >= 2).sum()),
        })
        if year == 2025:
            cost = m.tire_cost(n)
            lap = np.arange(8, n - 7)
            curve = pd.DataFrame({"pit_lap": lap, "one_stop": cost["MEDIUM"][lap] + cost["HARD"][n - lap] + pit})
            curve["seconds_off_best"] = curve.one_stop - one["time"]
            curve["best_two_stop"] = two["time"] - one["time"]
            save(curve, "hungary_2025_pit_lap_curve")
            save(partial_wear(m, clean_laps(d)), "hungary_2025_wear_points")
    t = pd.DataFrame(rows)
    save(t, "hungary")
    near = curve[curve.seconds_off_best <= 1].pit_lap
    return t.round(4).to_dict("records"), [int(near.min()), int(near.max())]


def partial_wear(m, c):
    """Lap time by tire age after removing every other effect, for the plot."""
    wear = m.names.index("wear")
    other = m.X @ m.beta - m.X[:, wear] * m.beta[wear]
    raw = c.time - c.groupby("driver").time.transform("mean")
    t = pd.DataFrame({"age": c.age, "adjusted": m.y - other, "raw": raw})
    t = t.groupby("age").agg(laps=("raw", "size"), adjusted=("adjusted", "mean"), raw=("raw", "mean")).reset_index()
    return t.assign(fitted=m.beta[wear] * t.age)


# ---------------------------------------------------------------- 3


def robustness(d):
    c, n = clean_laps(d), int(d.lap.max())
    pit = pit_losses(d, LapModel(c)).loss.median()
    top10 = d[d.lap == n].sort_values("end").driver.head(10)
    versions = {
        "Main model": (c, {}),
        "Separate wear for each compound": (c, {"by_compound": True}),
        "Traffic ignored": (c, {"traffic": False}),
        "Clear-air laps only (gap over 2 s)": (c[c.gap > 2], {}),
        "First five laps dropped": (c[c.lap > 5], {}),
        "Laps with a blue flag dropped": (c[c.lapped == 0], {}),
        "Top ten finishers only": (c[c.driver.isin(top10)], {}),
    }
    rows = []

    def add(name, wear, cost):
        one, two = search(cost, n, pit)
        rows.append((name, wear, stop_index(wear, n, pit), two["time"] - one["time"]))

    for name, (laps, options) in versions.items():
        m = LapModel(laps, **options)
        wear = m.b[["wear_HARD", "wear_MEDIUM"]].mean() if options.get("by_compound") else m.b["wear"]
        add(name, wear, m.tire_cost(n))

    # Two versions that treat fuel differently, because fuel and tire age are hard to separate.
    m = LapModel(c)
    keep = [i for i, x in enumerate(m.names) if x != "fuel"]
    names = [m.names[i] for i in keep]
    physics = 0.03 * 110 / 70  # 0.03 s per kg, 110 kg burned over 70 laps
    by_lap = pd.get_dummies(c.lap, drop_first=True).to_numpy(float)
    for name, X, y in [
        ("Fuel fixed from physics (0.047 s per lap)", m.X[:, keep], m.y + physics * c.lap.to_numpy()),
        ("A separate effect for every lap number", np.c_[m.X[:, keep], by_lap], m.y),
    ]:
        b = dict(zip(names, np.linalg.lstsq(X, y, rcond=None)[0]))
        k = np.arange(n + 1)
        cost = {x: b.get(f"offset_{x}", 0.0) * k + b["wear"] * k * (k - 1) / 2 for x in ("HARD", "MEDIUM")}
        add(name, b["wear"], cost)
    t = pd.DataFrame(rows, columns=["version", "wear_s_per_lap", "stop_index", "two_minus_one_s"])
    save(t, "robustness")
    return t.round(4).to_dict("records")


# ---------------------------------------------------------------- 4


def breakdown(d, a="NOR", b="PIA"):
    """Split each driver's race time into parts that add up exactly."""
    m = LapModel(clean_laps(d))
    out = {}
    for driver in (a, b):
        g = d[d.driver == driver]
        parts = pd.DataFrame(m.design(g) * m.beta, columns=m.names, index=g.index)
        tires = parts[["wear"] + [x for x in m.names if x.startswith("offset")]].sum(axis=1)
        pace = parts[[f"driver_{driver}", "fuel"]].sum(axis=1)
        rest = g.time - pace - tires
        pit, first = g.in_lap | g.out_lap, g.lap.eq(1)
        normal = ~pit & ~first
        out[driver] = {
            "Basic pace": pace.sum(), "Tire wear": tires.sum(), "Pit stops": rest[pit].sum(),
            "Traffic": parts.loc[normal, ["gap<1", "gap1-2", "gap2-3"]].sum().sum(),
            "Letting cars past": parts.loc[normal, ["lapped", "passed"]].sum().sum(),
            "First lap": rest[first].sum(),
            "Unexplained": (rest - parts[TRAFFIC].sum(axis=1))[normal].sum(),
            "Total": g.time.sum(),
        }
    t = pd.DataFrame(out).rename_axis("part").reset_index()
    t["difference"] = t[a] - t[b]
    save(t, "norris_vs_piastri")
    return t.set_index("part").difference.round(2).to_dict()


# ---------------------------------------------------------------- 5


def finisher_stops(d):
    n = d.lap.max()
    distance = d.groupby("driver").lap.max()
    finishers = distance[distance >= 0.9 * n].index
    return d[d.in_lap & d.lap.gt(1) & d.lap.lt(n)].groupby("driver").size().reindex(finishers, fill_value=0)


def race_row(d):
    """Wear, pit loss, stop index and actual stops for one race. None if too few green stops to time."""
    m, n = LapModel(clean_laps(d)), int(d.lap.max())
    loss = pit_losses(d, m).loss
    if len(loss) < 5:
        return None
    stops, s = finisher_stops(d), stop_index(m.b["wear"], n, loss.median())
    return {
        "laps": n, "track_temp_c": d.track_temp.median(), "safety_car_share": d.status.str.contains("[467]").mean(),
        "wear_s_per_lap": m.b["wear"], "wear_se": m.standard_errors()["wear"], "pit_loss_s": loss.median(),
        "stop_index": s, "predicted_stops": best_stops(s), "mean_stops": stops.mean(), "median_stops": stops.median(),
    }


def all_races(races):
    circuit = pd.read_csv(HERE / "data/races.csv").set_index(["year", "race"]).circuit
    rows = [{"year": k[0], "race": k[1], "circuit": circuit[k], **row}
            for k, d in races.items() if (row := race_row(d))]
    t = pd.DataFrame(rows)
    save(t, "all_races")
    calm = t[t.safety_car_share < 0.05]

    def score(x):
        actual = x.median_stops.round().clip(1, 3)
        return {
            "races": len(x), "rank_correlation": x.stop_index.corr(x.mean_stops, method="spearman"),
            "correlation": x.stop_index.corr(x.mean_stops), "exactly_right": int((x.predicted_stops == actual).sum()),
            "best_constant_guess_right": int(actual.value_counts().max()),
        }

    bands = calm.assign(band=pd.cut(calm.stop_index, [-9, 3, 6, 99], labels=["under 3", "3 to 6", "over 6"]))
    bands = bands.groupby("band", observed=True).agg(
        races=("race", "size"), mean_stops=("mean_stops", "mean"),
        mostly_two_or_more=("mean_stops", lambda x: int((x >= 1.5).sum()))).reset_index()
    save(bands, "stop_index_bands")

    # Forecast: use last year's index at the same track, before the race happens.
    last = t.assign(year=t.year + 1)[["year", "circuit", "stop_index", "mean_stops", "wear_s_per_lap", "track_temp_c"]]
    pairs = t.merge(last, on=["year", "circuit"], suffixes=("", "_last"))
    actual = pairs.mean_stops >= 1.5
    x, y = pairs.track_temp_c - pairs.track_temp_c_last, pairs.wear_s_per_lap - pairs.wear_s_per_lap_last
    x0 = x - x.mean()
    slope = (x0 * y).sum() / (x0**2).sum()
    res = y - y.mean() - slope * x0
    slope_se = np.sqrt((x0**2 * res**2).sum()) / (x0**2).sum() * np.sqrt(len(x) / (len(x) - 2))
    return {
        "little_safety_car": score(calm), "all_dry": score(t), "only_2026": score(t[t.year == 2026]),
        "bands": bands.round(3).to_dict("records"),
        "forecast": {
            "pairs": len(pairs), "index_over_6_right": int(((pairs.stop_index_last > 6) == actual).sum()),
            "same_as_last_year_right": int(((pairs.mean_stops_last >= 1.5) == actual).sum()),
            "rank_correlation_index": pairs.stop_index_last.corr(pairs.mean_stops, method="spearman"),
            "rank_correlation_last_year": pairs.mean_stops_last.corr(pairs.mean_stops, method="spearman"),
        },
        "wear_change_per_degree": {"pairs": len(x), "slope": slope, "se": slope_se},
    }


# ---------------------------------------------------------------- 6


def undercuts(races):
    """Car A runs within 3 s behind car B and stops 1 to 6 laps earlier.

    gain = gap before A's stop minus gap after B's stop. The prediction uses a model
    refitted without either car's laps in that window.
    """
    rows = []
    for (year, race), d in races.items():
        c = clean_laps(d)
        full = LapModel(c)
        y, who, lapno = c.time.to_numpy(), c.driver.to_numpy(object), c.lap.to_numpy()
        car = {k: g.set_index("lap") for k, g in d.groupby("driver")}
        end = d.pivot(index="lap", columns="driver", values="end")
        green = d.groupby("lap").status.agg(lambda s: s.eq("1").all())
        for a, A in car.items():
            for lap in A.index[A.in_lap]:
                if lap < 4 or lap + 1 not in A.index or lap - 1 not in end.index or a not in full.drivers:
                    continue
                before = end.loc[lap - 1]
                for b in before.index[(before < before[a]) & (before > before[a] - 3)]:
                    B = car[b]
                    later = [x for x in B.index[B.in_lap] if x > lap]
                    if not later or later[0] - lap > 6 or b not in full.drivers or B.in_lap.get(lap, False):
                        continue
                    wait, last = later[0] - lap, later[0] + 1
                    if last not in end.index or end.loc[last, [a, b]].isna().any():
                        continue
                    if not green.loc[lap - 1:last].all() or A.in_lap.loc[lap + 1:last].any():
                        continue
                    span = list(range(lap, last + 1))
                    la, lb = A.loc[span].reset_index(), B.loc[span].reset_index()
                    if not (la.compound.isin(full.compounds).all() and lb.compound.isin(full.compounds).all()):
                        continue
                    keep = ~(np.isin(who, [a, b]) & (lapno >= lap - 1) & (lapno <= last))
                    beta = np.linalg.lstsq(full.X[keep], y[keep], rcond=None)[0]
                    tire = np.array([x.startswith(("wear", "offset")) for x in full.names])
                    xa = full.design(la.assign(driver=a), clear_air=True).sum(axis=0)
                    xb = full.design(lb.assign(driver=b), clear_air=True).sum(axis=0)
                    before_gap = before[a] - before[b]
                    after_gap = end.at[last, a] - end.at[last, b]
                    rows.append((year, race, a, b, lap, wait, before_gap, after_gap, before_gap - after_gap,
                                 ((xb - xa) * beta)[tire].sum(), ((xb - xa) * beta)[~tire].sum()))
    t = pd.DataFrame(rows, columns=["year", "race", "early_car", "late_car", "lap", "laps_earlier", "gap_before",
                                    "gap_after", "gain", "predicted_gain", "pace_difference"])
    save(t, "undercut_pairs")
    used = t[t.gain.abs() < 12]  # drops botched stops

    X = np.c_[np.ones(len(used)), used.predicted_gain, used.pace_difference]
    beta = np.linalg.lstsq(X, used.gain, rcond=None)[0]
    e = used.gain.to_numpy() - X @ beta
    g = pd.factorize(used.year.astype(str) + used.race)[0]
    scores = np.zeros((g.max() + 1, 3))
    np.add.at(scores, g, X * e[:, None])
    bread = np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(bread @ scores.T @ scores @ bread))

    size = pd.cut(used.laps_earlier, [0, 1, 2, 6], labels=["1 lap", "2 laps", "3 to 6 laps"])
    by_wait = used.groupby(size, observed=True).agg(
        pairs=("gain", "size"), typical_gain=("gain", "median"), predicted=("predicted_gain", "mean"),
        got_ahead=("gap_after", lambda x: (x < 0).mean())).reset_index()
    save(by_wait, "undercut_by_laps_earlier")
    fifths = used.groupby(pd.qcut(used.predicted_gain, 5, labels=False)).agg(
        pairs=("gain", "size"), predicted=("predicted_gain", "mean"), gain=("gain", "mean"), se=("gain", "sem"))
    save(fifths.reset_index(drop=True), "undercut_calibration")
    return {"pairs_found": len(t), "pairs_used": len(used), "slope": beta[1], "slope_se": se[1], "constant": beta[0],
            "constant_se": se[0], "by_laps_earlier": by_wait.round(3).to_dict("records")}


# ---------------------------------------------------------------- 7


def check_grok(d):
    """Recheck Grok Bot's F1 analysis from its own files."""
    if not GROK.exists():
        return None
    raw = pd.read_csv(GROK / "data/laps_flagged.csv")
    both = raw.merge(d, left_on=["name_acronym", "lap_number"], right_on=["driver", "lap"], suffixes=("_grok", ""))
    removed = raw.missing_time | raw.is_lap_1 | raw.is_pit_out_lap | raw.is_pit_in_lap
    m = LapModel(clean_laps(d), by_compound=True, traffic=False)
    residual = pd.Series(m.y - m.X @ m.beta)
    c = clean_laps(d).reset_index(drop=True)
    plain = np.sqrt((residual**2).sum() / (len(m.y) - m.X.shape[1]) * np.diag(np.linalg.pinv(m.X.T @ m.X)))
    plain = pd.Series(plain, m.names)
    one, two = (pd.read_csv(GROK / f"outputs/strategy_{k}stop.csv").predicted_race_time_s for k in (1, 2))
    under = pd.read_csv(GROK / "outputs/undercut_windows.csv")
    return {
        "laps_in_grok_data": len(raw), "laps_also_in_mine": len(both),
        "lap_times_agree_within_0.01s": int(((both.lap_duration - both.time).abs() < 0.01).sum()),
        "compounds_disagree": int((both.compound_grok != both.compound).sum()),
        "slow_lap_rule_flagged": int(raw.is_outlier_107.sum()),
        "slow_lap_rule_removed_nothing_else_did": int((raw.is_outlier_107 & ~removed).sum()),
        "correlation_between_neighbouring_laps_errors": float(
            residual.groupby([c.driver, c.stint]).apply(lambda r: r.autocorr(1)).mean()),
        "true_se_over_reported_se": (m.standard_errors() / plain)[["wear_HARD", "wear_MEDIUM", "fuel"]].round(2).to_dict(),
        "one_stop_plans_tied_for_best": int((one < one.min() + 1e-6).sum()),
        "two_stop_plans_tied_for_best": int((two < two.min() + 1e-6).sum()),
        "share_of_undercuts_called_a_success": float(under.undercut_works.mean()),
    }


# ----------------------------------------------------------------


def usable(key, laps):
    """Dry, no red flag, and no rule that set the number of stops."""
    dry = laps.compound.isin(SLICKS + ["None"]).all()
    return dry and not laps.status.str.contains("5").any() and key not in RULED


def main():
    OUT.mkdir(exist_ok=True)
    laps = load_laps()
    races = {key: add_traffic(g) for key, g in laps.groupby(["year", "race"]) if usable(key, g)}
    print(f"{laps.groupby(['year', 'race']).ngroups} races, {len(races)} dry with no red flag or stop rule")
    hun = races[(2025, "Hungarian")]
    summary = {"races_total": laps.groupby(["year", "race"]).ngroups, "races_dry": len(races), "laps_total": len(laps)}
    summary["held_out_stints"] = held_out_stints(races)
    summary["hungary"], summary["pit_window_within_1s"] = hungary(races)
    summary["robustness"] = robustness(hun)
    summary["norris_minus_piastri"] = breakdown(hun)
    summary["all_races"] = all_races(races)
    summary["undercuts"] = undercuts(races)
    summary["grok_check"] = check_grok(hun)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=lambda x: round(float(x), 4)) + "\n")
    print(json.dumps(summary, indent=1, default=lambda x: round(float(x), 4)))


if __name__ == "__main__":
    main()
