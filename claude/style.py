"""One look for every chart in this folder. Written by Claude."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, RED, GRAY = "#257de0", "#f47230", "#ec4647", "#b4b4b4"
INK, SOFT, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": SOFT, "axes.labelsize": 11, "axes.linewidth": 1,
    "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
    "xtick.color": SOFT, "ytick.color": SOFT, "xtick.major.size": 0, "ytick.major.size": 0,
    "grid.color": GRID, "grid.linewidth": 1, "legend.frameon": False, "savefig.dpi": 180,
})


def chart(title, subtitle, size=(8.4, 5.0), grid="y"):
    """A figure with a left-aligned takeaway title and a quieter line saying what is plotted."""
    fig, ax = plt.subplots(figsize=size)
    if grid:
        ax.grid(axis=grid)
    ax.set_title(title, loc="left", fontsize=14, fontweight="bold", pad=34)
    ax.text(0, 1.035, subtitle, transform=ax.transAxes, fontsize=10.5, color=SOFT, va="bottom")
    return fig, ax


def dots(ax, x, y, color, size=60, **more):
    """Dots with a thin white ring so overlapping ones stay readable."""
    ax.scatter(x, y, s=size, color=color, edgecolor="white", linewidth=1.3, zorder=3, **more)


def finish(fig, path):
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
