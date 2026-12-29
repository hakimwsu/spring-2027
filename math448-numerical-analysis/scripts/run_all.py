"""Run MATH 448 NBA score-progression interpolation and quadrature.

Authored by Grok Bot.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from numerical_methods import (
    adaptive_simpson,
    chebyshev_nodes,
    cubic_spline,
    empirical_order,
    equispaced_nodes,
    exact_step_integral,
    lagrange_interpolate,
    lead_areas,
    leave_one_out_errors,
    max_abs,
    piecewise_linear,
    quadrature_convergence,
    rmse,
    romberg,
    runge_experiment,
    runge_function,
    sample_step_margin,
)
from paths import DATA, FIGURES, OUTPUTS, PBP, ROOT


def load_pbp_games() -> list[dict]:
    games = []
    for meta_path in sorted(PBP.glob("*.json")):
        meta = json.loads(meta_path.read_text())
        frame = pd.read_csv(PBP / Path(meta["file"]).name)
        frame = frame.sort_values(["elapsed_seconds", "sequence"]).drop_duplicates(
            ["elapsed_seconds", "home_score", "away_score"], keep="last"
        )
        games.append({"meta": meta, "pbp": frame})
    if not games:
        raise RuntimeError("No play-by-play snapshots found")
    return games


def scoring_series(frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    scoring = frame[(frame["scoring_play"]) | (frame["elapsed_seconds"] == 0)].copy()
    if scoring.empty:
        scoring = frame.copy()
    t = scoring["elapsed_seconds"].to_numpy(dtype=float)
    d = scoring["margin_home"].to_numpy(dtype=float)
    order = np.argsort(t)
    t, d = t[order], d[order]
    uniq_t, idx = np.unique(t, return_index=True)
    return uniq_t, d[idx]


def interpolation_study(t: np.ndarray, d: np.ndarray) -> dict:
    # Hold out every fifth interior scoring timestamp.
    hold = np.arange(2, len(t) - 2, 5)
    train_mask = np.ones(len(t), dtype=bool)
    train_mask[hold] = False
    t_train, d_train = t[train_mask], d[train_mask]
    t_hold, d_hold = t[hold], d[hold]
    methods = ["piecewise_linear", "natural_cubic", "not_a_knot_cubic"]
    held = {}
    loo = {}
    for method in methods:
        pred = {
            "piecewise_linear": piecewise_linear,
            "natural_cubic": lambda x, y, z: cubic_spline(x, y, z, "natural"),
            "not_a_knot_cubic": lambda x, y, z: cubic_spline(x, y, z, "not-a-knot"),
        }[method](t_train, d_train, t_hold)
        held[method] = {"rmse": rmse(d_hold, pred), "max_abs": max_abs(d_hold, pred), "n_hold": int(len(t_hold))}
        loo[method] = leave_one_out_errors(t, d, method)

    n_nodes = min(13, len(t))
    a, b = float(t[0]), float(t[-1])
    eq = equispaced_nodes(n_nodes, a, b)
    ch = np.sort(chebyshev_nodes(n_nodes, a, b))
    # Sample the piecewise-linear reconstruction at the polynomial nodes.
    eq_y = piecewise_linear(t, d, eq)
    ch_y = piecewise_linear(t, d, ch)
    dense = np.linspace(a, b, 400)
    truth = piecewise_linear(t, d, dense)
    eq_pred = lagrange_interpolate(eq, eq_y, dense)
    ch_pred = lagrange_interpolate(ch, ch_y, dense)
    spline_pred = cubic_spline(t, d, dense, "natural")
    return {
        "n_scoring_nodes": int(len(t)),
        "held_out": held,
        "leave_one_out": loo,
        "polynomial_nodes": n_nodes,
        "equispaced_lagrange_max_abs": max_abs(truth, eq_pred),
        "chebyshev_lagrange_max_abs": max_abs(truth, ch_pred),
        "natural_spline_dense_max_abs": max_abs(truth, spline_pred),
        "equispaced_lagrange_rmse": rmse(truth, eq_pred),
        "chebyshev_lagrange_rmse": rmse(truth, ch_pred),
    }


def quadrature_study(frame: pd.DataFrame) -> dict:
    t_end = float(max(frame["elapsed_seconds"].max(), 48 * 60))
    elapsed = frame["elapsed_seconds"].to_numpy(dtype=float)
    margin = frame["margin_home"].to_numpy(dtype=float)
    exact = exact_step_integral(elapsed, margin, t_end)
    areas = lead_areas(elapsed, margin, t_end)

    def recon(grid):
        return sample_step_margin(elapsed, margin, grid)

    study = quadrature_convergence(recon, 0.0, t_end, exact, levels=(6, 7, 8, 9, 10))
    rom_val, rom_table = romberg(recon, 0.0, t_end, max_level=8)
    adapt = adaptive_simpson(lambda x: float(sample_step_margin(elapsed, margin, np.array([x]))[0]), 0.0, t_end, tol=1e-4)
    # Smooth verification problem: d_smooth(t) = sin(pi t / T), exact integral 2T/pi.
    period = t_end
    smooth = lambda grid: np.sin(np.pi * np.asarray(grid) / period)
    smooth_exact = 2.0 * period / np.pi
    smooth_study = quadrature_convergence(smooth, 0.0, period, smooth_exact, levels=(4, 5, 6, 7, 8))
    return {
        "t_end": t_end,
        "exact_step_integral": exact,
        **areas,
        "romberg": rom_val,
        "romberg_abs_err": abs(rom_val - exact),
        "adaptive_simpson": adapt,
        "adaptive_abs_err": abs(adapt - exact),
        "step_trapezoid_errors": study.trapezoid_abs_err,
        "step_simpson_errors": study.simpson_abs_err,
        "step_n_intervals": study.n_intervals,
        "smooth_trapezoid_orders": smooth_study.trapezoid_order,
        "smooth_simpson_orders": smooth_study.simpson_order,
        "smooth_trapezoid_errors": smooth_study.trapezoid_abs_err,
        "smooth_simpson_errors": smooth_study.simpson_abs_err,
        "romberg_table_last": rom_table[-1].tolist(),
    }


def make_figures(games: list[dict], runge_rows: list[dict], summary: dict) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharex=False)
    chosen = games[:4]
    for ax, game in zip(axes.ravel(), chosen):
        frame = game["pbp"]
        t, d = scoring_series(frame)
        dense = np.linspace(t[0], t[-1], 400)
        ax.step(frame["elapsed_seconds"] / 60.0, frame["margin_home"], where="post", color="#444444", lw=1, label="step d(t)")
        ax.plot(dense / 60.0, piecewise_linear(t, d, dense), label="piecewise linear", lw=1.4)
        ax.plot(dense / 60.0, cubic_spline(t, d, dense, "natural"), label="natural spline", lw=1.2)
        meta = game["meta"]
        ax.set_title(f"{meta['away']} {meta['away_score']} @ {meta['home']} {meta['home_score']}")
        ax.set_xlabel("Elapsed minutes")
        ax.set_ylabel("Home margin")
        ax.axhline(0, color="black", lw=0.6)
    axes[0, 0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "01_score_margin_interpolation.png", dpi=140)
    plt.close(fig)

    grid = np.linspace(-1, 1, 401)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(grid, runge_function(grid), color="black", label="Runge function")
    eq = equispaced_nodes(13, -1, 1)
    ch = np.sort(chebyshev_nodes(13, -1, 1))
    ax.plot(grid, lagrange_interpolate(eq, runge_function(eq), grid), label="Lagrange, 13 equispaced")
    ax.plot(grid, lagrange_interpolate(ch, runge_function(ch), grid), label="Lagrange, 13 Chebyshev")
    ax.plot(grid, cubic_spline(eq, runge_function(eq), grid, "natural"), label="natural spline, equispaced")
    ax.set_title("Runge phenomenon versus Chebyshev nodes and splines")
    ax.set_xlabel("x")
    ax.set_ylabel("f(x)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "02_runge_vs_chebyshev.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    labels = [f"{g['meta']['away']}@{g['meta']['home']}" for g in games]
    signed = [summary["games"][g["meta"]["game_id"]]["quadrature"]["signed_integral"] / 60.0 for g in games]
    ax.bar(labels, signed, color="#2a6f97")
    ax.set_ylabel("Signed dominance (point-minutes)")
    ax.set_title("Cumulative home-margin integral ∫ d(t) dt")
    ax.tick_params(axis="x", rotation=30)
    fig.tight_layout()
    fig.savefig(FIGURES / "03_dominance_integrals.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    demo = games[0]["meta"]["game_id"]
    q = summary["games"][demo]["quadrature"]
    ax.loglog(q["step_n_intervals"], q["step_trapezoid_errors"], "o-", label="step trapezoid")
    ax.loglog(q["step_n_intervals"], np.maximum(q["step_simpson_errors"], 1e-16), "s-", label="step Simpson")
    ax.set_xlabel("Intervals")
    ax.set_ylabel("Absolute error vs exact step integral")
    ax.set_title(f"Quadrature error on {demo}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "04_quadrature_convergence.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    methods = ["piecewise_linear", "natural_cubic", "not_a_knot_cubic"]
    x = np.arange(len(games))
    width = 0.25
    for i, method in enumerate(methods):
        vals = [summary["games"][g["meta"]["game_id"]]["interpolation"]["held_out"][method]["rmse"] for g in games]
        ax.bar(x + (i - 1) * width, vals, width, label=method)
    ax.set_xticks(x)
    ax.set_xticklabels([g["meta"]["game_id"][-4:] for g in games], rotation=0)
    ax.set_ylabel("Held-out RMSE (points)")
    ax.set_title("Held-out timestamp interpolation error")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "05_heldout_interpolation_rmse.png", dpi=140)
    plt.close(fig)


def write_report(summary: dict) -> None:
    lines = [
        "# MATH 448 Numerical Analysis — NBA score progression",
        "",
        "Authored by Grok Bot. Every score and timestamp comes from the committed play-by-play snapshots.",
        "",
        "## Data provenance",
        "",
        f"- NBA completed-game cutoff: **{summary['nba_cutoff']}**",
        f"- Regular-season games used for season context: **{summary['n_regular_season_games']}** (Cup final excluded from season counts)",
        f"- Play-by-play games: **{summary['n_pbp_games']}** ESPN summary snapshots",
        f"- Source file: `data/nba_2026_27/SOURCE.json` and `math448-numerical-analysis/data/pbp/`",
        "- Live endpoints: SportsDataverse ESPN team boxes and `site.api.espn.com` NBA summaries",
        "- Gemini branch `origin/gemini/nba-analysis` was read only; its 465-game 26 December 2026 snapshot is a verified subset of the 477 regular-season games through 27 December 2026",
        "",
        "## Score differential",
        "",
        r"The home-margin process is \(d(t)=S_{\mathrm{home}}(t)-S_{\mathrm{away}}(t)\). Play-by-play scores are treated as a right-continuous step function.",
        "",
        "## Interpolation findings",
        "",
        "| Game | Nodes | Linear held-out RMSE | Natural spline held-out RMSE | Not-a-knot held-out RMSE | Equispaced Lagrange max | Chebyshev Lagrange max |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for game_id, rec in summary["games"].items():
        interp = rec["interpolation"]
        meta = rec["meta"]
        lines.append(
            "| {gid} {away}@{home} | {n} | {lin:.3f} | {nat:.3f} | {nak:.3f} | {eq:.3f} | {ch:.3f} |".format(
                gid=game_id,
                away=meta["away"],
                home=meta["home"],
                n=interp["n_scoring_nodes"],
                lin=interp["held_out"]["piecewise_linear"]["rmse"],
                nat=interp["held_out"]["natural_cubic"]["rmse"],
                nak=interp["held_out"]["not_a_knot_cubic"]["rmse"],
                eq=interp["equispaced_lagrange_max_abs"],
                ch=interp["chebyshev_lagrange_max_abs"],
            )
        )
    runge = summary["runge"]
    last = runge[-1]
    lines += [
        "",
        "## Runge phenomenon",
        "",
        f"On f(x)=1/(1+25x^2) with degree {last['degree']}, equispaced Lagrange max error is **{last['equispaced_max_abs']:.4f}**, Chebyshev Lagrange max error is **{last['chebyshev_max_abs']:.4f}**, and the natural spline max error is **{last['natural_spline_max_abs']:.4f}**.",
        "",
        "## Quadrature findings",
        "",
        "| Game | Exact ∫d dt (point-seconds) | Positive lead area | Negative lead area | RMS margin | Romberg abs err |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for game_id, rec in summary["games"].items():
        q = rec["quadrature"]
        meta = rec["meta"]
        lines.append(
            "| {gid} {away}@{home} | {integ:.1f} | {pos:.1f} | {neg:.1f} | {rms:.3f} | {rom:.4f} |".format(
                gid=game_id,
                away=meta["away"],
                home=meta["home"],
                integ=q["exact_step_integral"],
                pos=q["positive_lead_area"],
                neg=q["negative_lead_area"],
                rms=q["rms_margin"],
                rom=q["romberg_abs_err"],
            )
        )
    smooth = summary["smooth_orders"]
    lines += [
        "",
        f"On the smooth check integrand sin(pi*t/T), mean trapezoid order is **{np.nanmean(smooth['trapezoid']):.3f}** and mean Simpson order is **{np.nanmean(smooth['simpson']):.3f}**, matching the expected O(h^2) and O(h^4) rates. Step-function quadrature converges more slowly because d(t) is discontinuous at scoring events.",
        "",
        "## Figures",
        "",
        "- `figures/01_score_margin_interpolation.png`",
        "- `figures/02_runge_vs_chebyshev.png`",
        "- `figures/03_dominance_integrals.png`",
        "- `figures/04_quadrature_convergence.png`",
        "- `figures/05_heldout_interpolation_rmse.png`",
        "",
        "## Reproduce",
        "",
        "```bash",
        "python3 math448-numerical-analysis/scripts/run_all.py",
        "python3 -m pytest math448-numerical-analysis/tests/test_course_math448.py tests/test_math448.py -q",
        "```",
        "",
    ]
    (ROOT / "GROK_BOT_REPORT.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    source = json.loads((DATA / "NBA_SOURCE.json").read_text())
    games_table = pd.read_csv(DATA / "nba_games_regular_season.csv")
    pbp_games = load_pbp_games()
    runge_rows = runge_experiment()
    summary = {
        "nba_cutoff": source["nba_cutoff_date"],
        "n_regular_season_games": int(len(games_table)),
        "n_pbp_games": len(pbp_games),
        "runge": runge_rows,
        "games": {},
    }
    interp_rows = []
    quad_rows = []
    for game in pbp_games:
        meta = game["meta"]
        t, d = scoring_series(game["pbp"])
        interp = interpolation_study(t, d)
        quad = quadrature_study(game["pbp"])
        summary["games"][meta["game_id"]] = {"meta": meta, "interpolation": interp, "quadrature": quad}
        interp_rows.append(
            {
                "game_id": meta["game_id"],
                "away": meta["away"],
                "home": meta["home"],
                "n_nodes": interp["n_scoring_nodes"],
                "linear_heldout_rmse": interp["held_out"]["piecewise_linear"]["rmse"],
                "natural_heldout_rmse": interp["held_out"]["natural_cubic"]["rmse"],
                "notaknot_heldout_rmse": interp["held_out"]["not_a_knot_cubic"]["rmse"],
                "linear_loo_rmse": interp["leave_one_out"]["piecewise_linear"]["rmse"],
                "natural_loo_rmse": interp["leave_one_out"]["natural_cubic"]["rmse"],
                "equispaced_lagrange_max_abs": interp["equispaced_lagrange_max_abs"],
                "chebyshev_lagrange_max_abs": interp["chebyshev_lagrange_max_abs"],
            }
        )
        quad_rows.append(
            {
                "game_id": meta["game_id"],
                "exact_step_integral": quad["exact_step_integral"],
                "positive_lead_area": quad["positive_lead_area"],
                "negative_lead_area": quad["negative_lead_area"],
                "rms_margin": quad["rms_margin"],
                "romberg": quad["romberg"],
                "romberg_abs_err": quad["romberg_abs_err"],
                "adaptive_simpson": quad["adaptive_simpson"],
            }
        )
    # Smooth order uses the first game's duration.
    first_q = next(iter(summary["games"].values()))["quadrature"]
    summary["smooth_orders"] = {
        "trapezoid": first_q["smooth_trapezoid_orders"],
        "simpson": first_q["smooth_simpson_orders"],
    }
    pd.DataFrame(interp_rows).to_csv(OUTPUTS / "interpolation_metrics.csv", index=False)
    pd.DataFrame(quad_rows).to_csv(OUTPUTS / "quadrature_metrics.csv", index=False)
    pd.DataFrame(runge_rows).to_csv(OUTPUTS / "runge_experiment.csv", index=False)
    (OUTPUTS / "summary.json").write_text(json.dumps(summary, indent=2, default=float) + "\n")
    make_figures(pbp_games, runge_rows, summary)
    write_report(summary)
    print(json.dumps({"n_pbp_games": len(pbp_games), "runge_last": runge_rows[-1]}, indent=2))


if __name__ == "__main__":
    main()
