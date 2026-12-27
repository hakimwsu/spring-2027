"""GPT | Retrospective pit windows under pit-cost and driver sensitivity.

The starting compound is fixed. Candidates use both compounds on fresh sets
unless marked used, have at least eight laps per stint and stay within
the largest pre-lap tyre age in the clean sample. That age cap is an evidence
screen, never a regulatory limit. Compare a spare of each type with a second
spare of the alternate compound. Team inventories must be confirmed separately.

The full fit and one fit per omitted driver are crossed with the 25th, 50th
and 75th percentiles of screened pit losses. Each scenario applies the same
pit cost to all stops. Regret is seconds behind the best feasible plan in the
same scenario. Choose the fixed plan with the smallest maximum regret. These
stress cases have no probability weights or confidence-interval interpretation.
"""
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
if __package__:
    from .laps import prepare
else:
    from laps import prepare


def caution_laps(control):
    """Expand the entire deployment, including laps without any messages."""
    start = None
    paused = set()
    for row in control.sort_values("date").itertuples():
        msg = str(row.message).upper().strip()
        if "SAFETY CAR DEPLOYED" in msg or "VSC DEPLOYED" in msg:
            if start is None:
                start = int(row.lap_number)
        if start is not None and ("SAFETY CAR IN THIS LAP" in msg or
                                  "SAFETY CAR ENDING" in msg or "VSC ENDING" in msg):
            paused.update(range(start, int(row.lap_number) + 1))
            start = None
    if start is not None:
        raise ValueError("Unresolved caution window")
    return paused


def screen(folder):
    laps = prepare(folder)
    pits = pd.read_csv(folder / "pits.csv")
    if laps.duplicated(["driver_number", "lap_number"]).any():
        raise ValueError(f"Duplicate lap in {folder.name}")
    stop = set(zip(pits.driver_number, pits.lap_number))
    out = laps[laps.is_pit_out_lap]
    implied = set(zip(out.driver_number, out.lap_number - 1))
    paused = caution_laps(pd.read_csv(folder / "race_control.csv"))
    paused.update(laps.loc[laps.is_sc_vsc_lap, "lap_number"])
    starts = laps[laps.stint_lap.eq(1) & laps.lap_number.gt(1)]
    changes = set(zip(starts.driver_number, starts.lap_number - 1))
    exclude = {d for d, n in (changes ^ stop)}
    unsafe = laps.blocked | laps.lap_number.isin(paused) | laps.driver_number.isin(exclude)
    blocked = set(zip(laps.driver_number[unsafe], laps.lap_number[unsafe]))
    clean = laps[laps.keep_for_model & ~unsafe]
    losses = pd.read_csv(folder / "pit_loss_events.csv")
    good = losses[
        ~losses.in_lap.isin(paused) & ~losses.out_lap.isin(paused)
        & losses.empirical_pit_loss.between(5, 60)
        & pd.Series([(d, n) in implied and (d, n) not in blocked and (d, n+1) not in blocked
                     for d, n in zip(losses.driver_number, losses.in_lap)],
                    index=losses.index)
    ].empirical_pit_loss
    status = "ok"
    if stop != implied or len(stop) != len(pits):
        status = "hold_pit_alignment"
    elif len(good) < 8:
        status = "hold_sparse_losses"
    audit = dict(race=folder.name, status=status, pit_rows=len(pits), pit_outs=len(out),
                 paired=len(stop & implied), caution_laps=window(paused),
                 inconsistent_drivers=" ".join(map(str, sorted(exclude))),
                 retained_losses=len(good), distance=int(laps.lap_number.max()))
    return audit, clean, good


def fit_grid(clean, compounds):
    """OLS with driver effects removed by within-driver centering.

    Driver effects and common lap trends cancel between equal-distance plans.
    Return the alternate tyre offset and both age slopes in seconds.
    """
    alt = clean.compound.eq(compounds[1]).astype(float)
    arr = pd.DataFrame(dict(alt=alt, age0=(1-alt)*clean.tyre_age, age1=alt*clean.tyre_age,
                            lap=clean.lap_number, y=clean.lap_duration))
    centered = arr - arr.groupby(clean.driver_number).transform("mean")
    fits = []
    for omit in [None, *sorted(clean.driver_number.unique())]:
        values = centered.loc[clean.driver_number != omit].to_numpy()
        coef, _, rank, _ = np.linalg.lstsq(values[:, :-1], values[:, -1], rcond=None)
        if rank != 4:
            raise ValueError(f"Unidentified effects with driver {omit} omitted")
        fits.append(coef[:3])
    return np.array(fits)


def enumerate_plans(distance, caps, start, spare_alt, extra_age=0):
    """Yield stop count, pit-in lap(s), compound indices and pace exposures."""
    for stops in (1, 2):
        for after in product((0, 1), repeat=stops):
            if not 1 <= after.count(1-start) <= spare_alt:
                continue
            seq = (start,) + after
            for p in range(8, distance - 8 * stops + 1):
                for q in ([distance] if stops == 1 else range(p + 8, distance - 7)):
                    lengths = (p, q-p) if stops == 1 else (p, q-p, distance-q)
                    if any(n > caps[c] for n, c in zip(lengths, seq)):
                        continue
                    laps_alt = sum(n for n, c in zip(lengths, seq) if c == 1)
                    ages = [0, 0]
                    for n, c in zip(lengths, seq):
                        ages[c] += n * (n - 1) // 2
                    # If the extra alternate set is used, try both orders.
                    # The sole alternate set on any one-stop is always fresh.
                    orders = [(0,) * len(seq)]
                    if extra_age and after.count(1-start) == 2:
                        orders = [(0, extra_age, 0), (0, 0, extra_age)]
                    for order in orders:
                        if any(n + age > caps[c] for n, c, age in zip(lengths, seq, order)):
                            continue
                        total = ages.copy()
                        total[1-start] += sum(n * a for n, a in zip(lengths, order))
                        yield stops, p, q, seq, (laps_alt, *total), order


def window(values):
    """Render a union of discrete intervals without covering missing laps."""
    spans = []
    for lap in sorted(set(values)):
        if spans and lap == spans[-1][1] + 1:
            spans[-1][1] = lap
        else:
            spans.append([lap, lap])
    return " | ".join(str(a) if a == b else f"{a}-{b}" for a, b in spans)


def decide(plans, fits, costs, compounds):
    stops = np.array([p[0] for p in plans])
    pace = np.array([p[4] for p in plans]) @ fits.T
    times = pace[:, :, None] + stops[:, None, None] * costs
    regret = (times - times.min(axis=0)).max(axis=(1, 2))
    # Resolve numerical ties with the first enumerated plan, then report all
    # first stops within 1 s of this minimax result for that same tyre order.
    i = np.flatnonzero(regret <= regret.min() + 1e-9)[0]
    k, p, q, seq, _, ages = plans[i]
    eligible = [plan[1] for j, plan in enumerate(plans)
                if plan[3] == seq and plan[5] == ages and regret[j] <= regret.min() + 1 + 1e-9]
    result = dict(tyres="-".join(compounds[c][0] for c in seq),
                  pit1=p, pit2=q if k == 2 else "", set_ages="/".join(map(str, ages)),
                  first_window=window(eligible),
                  max_regret_s=regret[i], one_plans=int((stops == 1).sum()),
                  two_plans=int((stops == 2).sum()))
    if len(set(stops)) == 1:
        return dict(result, comparison="one_stop_outside_support" if k == 2
                    else "two_stop_outside_support")
    # For one versus two stops, equality occurs when extra stop cost exactly
    # equals the best possible tyre-pace saving.
    crossover = pace[stops == 1].min(axis=0) - pace[stops == 2].min(axis=0)
    gaps = costs - crossover[:, None]  # positive means the one-stop is faster
    choice = "one" if gaps.min() > 0 else "two" if gaps.max() < 0 else "sensitive"
    return dict(result, comparison=choice, crossover_s=crossover[0],
                crossover_min_s=crossover.min(), crossover_max_s=crossover.max(),
                two_minus_one_s=costs[1]-crossover[0], gap_min_s=gaps.min(),
                gap_max_s=gaps.max())


def run(root: Path, out: Path):
    audits, decisions = [], []
    base = root / "f1-pit-strategy/data/benchmark"
    for folder in sorted(d for d in base.iterdir() if d.is_dir() and (d / "laps_flagged.csv").is_file()):
        audit, clean, losses = screen(folder)
        audits.append(audit)
        if audit["status"] != "ok":
            continue
        counts = clean.groupby("compound").driver_number.agg(["size", "nunique"])
        ready = set(counts[(counts["size"] >= 20) & (counts["nunique"] >= 3)].index)
        if {"MEDIUM", "HARD"} <= ready:
            pair = ("MEDIUM", "HARD")
        elif {"SOFT", "MEDIUM"} <= ready:
            pair = ("SOFT", "MEDIUM")
        else:
            audit["status"] = "hold_sparse_compounds"
            continue
        clean = clean[clean.compound.isin(pair)]
        caps = [int(clean.loc[clean.compound == c, "tyre_age"].max()) + 1 for c in pair]
        fits = fit_grid(clean, pair)
        costs = np.quantile(losses, [.25, .5, .75])
        audit.update(pair="-".join(pair), cap_1=caps[0], cap_2=caps[1], n_fit=len(clean),
                     scenarios=len(fits)*3, pit_q25_s=costs[0], pit_median_s=costs[1],
                     pit_q75_s=costs[2])
        scenarios = [(start, spare, 0) for start, spare in product((0, 1), (1, 2))]
        if folder.name == "2025_hungary":
            stints = pd.read_csv(folder / "stints.csv")
            pia = stints[stints.driver_number == 81].sort_values("stint_number")
            if (pia.compound.tolist() == ["MEDIUM", "HARD", "HARD"]
                    and pia.tyre_age_at_start.tolist() == [0, 1, 0]):
                scenarios.append((0, 2, 1))
        for start, spare, age in scenarios:
            plans = list(enumerate_plans(audit["distance"], caps, start, spare, age))
            row = dict(race=folder.name, start=pair[start], alternate_spares=spare,
                       extra_set_age=age if spare == 2 else "")
            row.update(decide(plans, fits, costs, pair) if plans
                       else dict(comparison="no_supported_plan"))
            decisions.append(row)
    if not audits:
        raise FileNotFoundError("No benchmark folders with laps_flagged.csv")
    for name, rows in (("pit_audit", audits), ("pit_decisions", decisions)):
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False, float_format="%.3f")
