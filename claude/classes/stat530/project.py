"""STAT 530 project: why F1 tires look like they never wear out. Written by Claude.

    python project.py      about 10 seconds, from the data in claude/f1

Writes results/ and figures/. The daily update calls daily() to refresh the last part of README.md.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CLAUDE = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(CLAUDE)]
from games import put_daily, table

OUT, FIG = HERE / "results", HERE / "figures"


def save(d, name):
    d.to_csv(OUT / f"{name}.csv", index=False, float_format="%.5f", lineterminator="\n")


def ols(X, y, groups):
    """Coefficients, usual standard errors, and standard errors that allow one driver's laps to be related."""
    n, p = X.shape
    inverse = np.linalg.pinv(X.T @ X)
    b = inverse @ (X.T @ y)
    e = y - X @ b
    sse, g = e @ e, groups.max() + 1
    pull = np.zeros((g, p))
    np.add.at(pull, groups, X * e[:, None])
    robust = inverse @ (pull.T @ pull) @ inverse * g / (g - 1) * (n - 1) / (n - p)
    return {"b": b, "e": e, "sse": sse, "df": n - p, "usual_se": np.sqrt(sse / (n - p) * np.diag(inverse)), "robust_se": np.sqrt(np.diag(robust))}


def vif(X, j):
    """Variance inflation factor: 1 / (1 - R^2) when column j is predicted from all the others."""
    others = np.delete(X, j, axis=1)
    e = X[:, j] - others @ np.linalg.lstsq(others, X[:, j], rcond=None)[0]
    r2 = 1 - (e @ e) / ((X[:, j] - X[:, j].mean()) ** 2).sum()
    return 1 / (1 - r2), r2


def study():
    sys.path.insert(0, str(CLAUDE / "f1"))
    from model import LapModel, add_traffic, clean_laps, load_laps  # f1/model.py

    for d in (OUT, FIG):
        d.mkdir(exist_ok=True)
    laps = load_laps([2025])
    laps = clean_laps(add_traffic(laps[laps.race.eq("Hungarian")]))
    m = LapModel(laps)
    X, y, names, who = m.X, m.y, list(m.names), m.groups
    wear, fuel = names.index("wear"), names.index("fuel")
    full = ols(X, y, who)

    # 1. The wear estimate as the other variables come in
    driver = [i for i, n in enumerate(names) if n.startswith("driver")]
    tire = [i for i, n in enumerate(names) if n.startswith("offset")]
    rows = []
    for label, X1 in (("Tire age alone", np.column_stack([X[:, wear], np.ones(len(y))])),
                      ("Add drivers", X[:, [wear] + driver]),
                      ("Add compound and traffic", X[:, [wear] + driver + tire + list(range(fuel + 1, len(names)))]),
                      ("Add fuel", X[:, [wear] + driver + tire + list(range(fuel + 1, len(names))) + [fuel]])):
        f = ols(X1, y, who)
        rows.append({"model": label, "wear": f["b"][0], "robust_se": f["robust_se"][0], "r2": 1 - f["sse"] / ((y - y.mean()) ** 2).sum()})
    steps = pd.DataFrame(rows)
    save(steps, "wear_by_model")
    no_fuel = np.delete(X, fuel, axis=1)
    link = np.linalg.lstsq(no_fuel, X[:, fuel], rcond=None)[0][wear]

    # 2. What the usual assumptions miss
    e = pd.Series(full["e"], laps.index)
    before = e.groupby(laps.driver).shift().where(laps.lap.groupby(laps.driver).diff().eq(1))
    pairs = pd.DataFrame({"previous": before, "now": e}).dropna()
    sd = e.groupby(laps.driver).std()
    weight = 1 / laps.driver.map(sd**2).to_numpy()
    weighted = np.linalg.solve((X * weight[:, None]).T @ X, (X * weight[:, None]).T @ y)

    # 3. Do the five traffic terms belong?
    small = ols(np.delete(X, list(range(fuel + 1, len(names))), axis=1), y, who)
    F = (small["sse"] - full["sse"]) / 5 / (full["sse"] / full["df"])

    # 4. Logistic regression: how likely is a two-stop race?
    from season_2027 import backtest, chance_curve  # f1/season_2027.py

    history = backtest(pd.read_csv(CLAUDE / "f1/results/all_races.csv"))
    curve = chance_curve(history)
    (v1, r1), (v2, r2) = vif(X, wear), vif(X, fuel)
    out = {
        "laps": len(y), "drivers": len(driver), "columns": X.shape[1], "r2": m.r2, "residual_sd": (full["sse"] / full["df"]) ** 0.5,
        "wear": {"estimate": full["b"][wear], "usual_se": full["usual_se"][wear], "robust_se": full["robust_se"][wear], "vif": v1, "r2_on_others": r1},
        "fuel": {"estimate": full["b"][fuel], "usual_se": full["usual_se"][fuel], "robust_se": full["robust_se"][fuel], "vif": v2, "r2_on_others": r2},
        "left_out": {"wear_without_fuel": steps.wear[2], "link": link, "formula": full["b"][wear] + full["b"][fuel] * link},
        "neighbouring_laps_correlation": pairs.previous.corr(pairs.now),
        "residual_sd_by_driver": [sd.min(), sd.max()], "weighted_wear": weighted[wear],
        "traffic_test": {"F": F, "df": [5, full["df"]], "sse_without": small["sse"], "sse_with": full["sse"]},
        "logistic": {"races": len(history), "intercept": curve.params.iloc[0], "slope": curve.params.iloc[1], "slope_se": curve.bse.iloc[1],
                     "odds_ratio": np.exp(curve.params.iloc[1])},
    }
    (OUT / "summary.json").write_text(json.dumps(out, indent=2, default=lambda v: v.item()) + "\n")
    draw(steps, pairs, history, curve, out)
    return out


# ---------------------------------------------------------------- charts


def draw(steps, pairs, history, curve, out):
    from style import BLUE, GRAY, INK, ORANGE, SOFT, chart, dots, finish

    s = steps[::-1].reset_index(drop=True)
    fig, ax = chart("Tire wear only shows up once fuel is in the model", "Estimated seconds lost per lap of tire age, with 95% range", (8.4, 3.9), "x")
    ax.axvline(0, color=SOFT, lw=1)
    for i, r in s.iterrows():
        color = ORANGE if r.model == "Add fuel" else GRAY
        ax.hlines(i, r.wear - 1.96 * r.robust_se, r.wear + 1.96 * r.robust_se, color=color, lw=2)
        dots(ax, [r.wear], [i], color, 100)
        ax.text(r.wear, i + 0.2, f"{r.wear:+.3f}", ha="center")
    ax.set(yticks=range(4), ylim=(-0.4, 3.6), xlabel="Seconds per lap of tire age")
    ax.set_yticklabels(s.model, color=INK)
    finish(fig, FIG / "1_wear_by_model.png")

    fig, ax = chart("One slow lap tends to follow another", "Error of each lap against the lap before it, Hungary 2025", (6.6, 6.2), "both")
    dots(ax, pairs.previous, pairs.now, BLUE, 26, alpha=0.55)
    ax.axhline(0, color=SOFT, lw=1)
    ax.axvline(0, color=SOFT, lw=1)
    ax.text(-1.4, 1.95, f"correlation {out['neighbouring_laps_correlation']:.2f}", fontsize=11, color=INK)
    ax.set(xlabel="Error on the previous lap (seconds)", ylabel="Error on this lap (seconds)", xlim=(-1.5, 2.3), ylim=(-1.5, 2.3))
    finish(fig, FIG / "2_errors.png")

    b, x = out["logistic"], np.linspace(-0.6, 12.6, 200)
    fig, ax = chart("A higher stop index makes two stops more likely", "57 dry races, 2023 to 2026, and the forecast for Bahrain 2027")
    ax.plot(x, 100 / (1 + np.exp(-b["intercept"] - b["slope"] * x)), color=BLUE, lw=2)
    rng = np.random.default_rng(530)
    dots(ax, history.index_forecast, 100 * history.two_stop + rng.uniform(-3, 3, len(history)), GRAY, 34)
    s27 = pd.read_csv(CLAUDE / "f1/results/forecast_2027.csv").set_index("race").loc["Bahrain"]
    dots(ax, [s27.index_2027], [100 * s27.chance_two_stop], ORANGE, 110)
    ax.annotate(f"Bahrain 2027: {s27.chance_two_stop:.0%}", (s27.index_2027, 100 * s27.chance_two_stop), (10, -18), textcoords="offset points", fontsize=11, color=INK)
    ax.text(12.5, 91, "two stops", ha="right", color=SOFT, fontsize=10)
    ax.text(12.5, 5, "one stop", ha="right", color=SOFT, fontsize=10)
    ax.set(xlabel="Stop index, from earlier races at the same track", ylabel="Chance of a mostly two-stop race (%)", xlim=(-0.6, 12.6), ylim=(-6, 106))
    finish(fig, FIG / "3_logistic.png")


# ---------------------------------------------------------------- daily


def daily():
    """Refresh the last part of the page. Nothing changes until the 2027 season starts."""
    plan = pd.read_csv(CLAUDE / "f1/results/forecast_2027.csv", parse_dates=["date"])
    path = CLAUDE / "f1/results/season_2027.csv"
    if not path.exists():
        first = plan.iloc[0]
        put_daily(HERE / "README.md", [f"The 2027 season opens in {first.race} on {first.date:%B} {first.date.day}. After each race this part will show the measured wear and how the logistic forecast did."])
        return f"the logistic model gives {first.race} a {first.chance_two_stop:.0%} chance of being a two-stop race"
    s = pd.read_csv(path)
    scored = s[s.two_stop.notna()] if "two_stop" in s else s[:0]
    rows = [(r.race, f"{r.wear_s_per_lap:.3f}", "" if pd.isna(r.chance_two_stop) else f"{r.chance_two_stop:.0%}", f"{r.mean_stops:.1f}") for r in scored.itertuples()]
    put_daily(HERE / "README.md", table(["Race", "Tire wear, seconds per lap", "Forecast chance of two stops", "Average stops"], rows))
    right = int(((scored.chance_two_stop > 0.5) == (scored.two_stop == 1))[scored.chance_two_stop.notna()].sum())
    return f"the logistic forecast is right on {right} of {int(scored.chance_two_stop.notna().sum())} races so far"


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, default=lambda v: v.item()))
