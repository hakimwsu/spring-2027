"""A reproducible figure for the NBA report. Uses only the evaluation tables."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

INK = "#13263E"
MUTED = "#4D6378"
GRID = "#DCE4EA"
TEAL = "#00766A"
RUST = "#B64B29"
PAPER = "#FAFBFC"


def draw(tables, path):
    comparisons = tables["comparisons"].copy()
    comparisons.index = comparisons.season.astype(str)
    summary = tables["summary"].query("sample == 'complete'").set_index("model")
    schedule = tables["schedule"].query("sample == 'complete'").set_index(["home_b2b", "away_b2b"])
    gain = int(summary.loc["rest", "correct"] - summary.loc["elo", "correct"])
    n = int(summary.loc["rest", "n"])
    fig = plt.figure(figsize=(12, 7.3), facecolor=PAPER)

    def text(x, y, label, size=11, color=INK, weight="normal", **kw):
        fig.text(x, y, label, color=color, weight=weight, fontsize=size, **kw)

    def panel(left, width, ticks, limits):
        ax = fig.add_axes([left, .26, width, .44], facecolor=PAPER)
        ax.set_xticks(ticks)
        ax.set_xlim(*limits)
        ax.set_yticks([])
        ax.tick_params(length=0, labelcolor=MUTED, labelsize=10, pad=7)
        ax.grid(axis="x", color=GRID, lw=.9, zorder=0)
        ax.spines[:].set_visible(False)
        return ax

    text(.045, .935, "NBA    /    GAME FORECASTS                                      GEMINI     •     SPRING 2027",
         10, TEAL, "bold")
    text(.045, .855, "Does rest improve NBA forecasts?", 26, INK, "bold")
    text(.045, .798, f"Across {n:,} games in three completed test seasons, the model with rest picked "
         f"{abs(gain)} {'more' if gain >= 0 else 'fewer'} winners than Elo alone.", 13, MUTED)

    text(.045, .711, "Change in log loss", 14, INK, "bold")
    text(.553, .711, "Home win rate on back-to-backs", 14, INK, "bold")
    left = panel(.178, .308, [-.012, -.006, 0, .006, .012], (-.014, .014))
    left.set_ylim(-.55, 4.55)
    left.axvline(0, color=INK, lw=1.3)
    rows = [("2024", "2023–24"), ("2025", "2024–25"), ("2026", "2025–26"),
            ("complete", "Combined"), ("2027", "2026–27*")]
    for i, (key, label) in enumerate(rows):
        y = 4 - i
        row = comparisons.loc[key]
        color = TEAL if row.delta_log_loss < 0 else RUST
        left.text(-.027, y, label, transform=left.get_yaxis_transform(), va="center",
                  ha="right", fontsize=11, color=INK, weight="bold" if key == "complete" else "normal")
        left.plot([row.ci_low, row.ci_high], [y, y], lw=2.6, color=color, solid_capstyle="round")
        left.scatter(row.delta_log_loss, y, s=90 if key == "complete" else 58, c=color,
                     marker="D" if key == "complete" else "o", edgecolor=PAPER, zorder=5)
    left.axhline(.48, lw=.8, color=GRID)
    text(.145, .158, "← Elo + rest better", 11, TEAL, "bold")
    text(.424, .158, "Elo alone better →", 11, RUST, "bold", ha="center")

    right = panel(.703, .246, [.4, .5, .6, .7], (.393, .705))
    right.set_ylim(-.53, 3.53)
    right.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    for i, (key, label) in enumerate([((1, 0), "Home only"), ((0, 1), "Away only"),
                                      ((1, 1), "Both teams"), ((0, 0), "Neither")]):
        row = schedule.loc[key]
        y = 3 - i
        right.text(-.045, y+.09, label, transform=right.get_yaxis_transform(),
                   va="center", ha="right", fontsize=11, color=INK)
        right.text(-.045, y-.14, f"{int(row.n):,} games", transform=right.get_yaxis_transform(),
                   va="center", ha="right", fontsize=9, color=MUTED)
        for dy, v, col, marker in [(0.17, row.mean_elo, MUTED, "s"),
                                   (0, row.mean_rest, TEAL, "o"), (-.17, row.home_rate, INK, "D")]:
            right.scatter(v, y+dy, s=44, c=col, marker=marker, zorder=3)
        right.text(.70, y-.17, f"{row.home_rate:.1%}", color=INK, va="center", ha="right",
                   weight="bold", fontsize=10)
    text(.588, .158, "■  Elo", 11, MUTED, "bold")
    text(.677, .158, "●  Elo + rest", 11, TEAL, "bold")
    text(.816, .158, "◆  Actual", 11, INK, "bold")
    text(.045, .087, "Left shows rest minus Elo with 95% intervals from resampling game dates. "
         "Right uses the three complete test seasons.", 10, MUTED)
    text(.045, .043, "* 2026–27 through 26 Dec 2026 is separate. "
         "Source  /  ESPN team box scores via SportsDataverse.", 10, MUTED)
    fig.savefig(path, dpi=160, facecolor=PAPER)
    plt.close(fig)
