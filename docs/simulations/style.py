"""One look for all plots of docs/simulations: import this, then figure(), limit(), label(), save().

Colours hold for colour-blind readers in this order; use at most three of them for lines in one plot, always in the
same order, and write the name beside the line. BAD is for limits and what breaks them, never for a series.
"""
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
SERIES = [BLUE, ORANGE, AQUA]
BAD = "#b3261e"
INK, SOFT, FAINT, GRID = "#191919", "#5c5c5c", "#b9b9b9", "#e8e8e8"

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "font.family": "DejaVu Sans", "font.size": 12.5, "text.color": INK,
    "axes.labelsize": 12.5, "axes.labelcolor": SOFT, "axes.titlesize": 12.5, "axes.titlelocation": "left",
    "axes.titleweight": "bold", "axes.titlepad": 10,
    "axes.edgecolor": FAINT, "axes.linewidth": 1, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 1,
    "xtick.color": FAINT, "ytick.color": FAINT, "xtick.labelcolor": SOFT, "ytick.labelcolor": SOFT,
    "xtick.labelsize": 11.5, "ytick.labelsize": 11.5, "lines.linewidth": 2.2, "lines.solid_capstyle": "round",
})
WIDTH = 10.0      # inches; saved at 180 dots an inch, so twice the pixels a page shows


def figure(title, sub="", height=5.4, rows=1, cols=1, key=(), **more):
    """A figure with its finding as the title, one quiet line under it, and a colour key [(colour, text)] if one is needed.
    Returns figure and axes."""
    fig, ax = plt.subplots(rows, cols, figsize=(WIDTH, height), layout="constrained", **more)
    title = "\n".join(textwrap.wrap(title, 66))
    sub = "\n".join(textwrap.wrap(sub, 106))
    n, m = title.count("\n") + 1, (sub.count("\n") + 1 if sub else 0)
    head = (0.30 * n + 0.21 * m + 0.22 + 0.34 * bool(key)) / height
    fig.get_layout_engine().set(rect=(0.008, 0.012, 0.984, 1 - head - 0.012), w_pad=0.06, h_pad=0.08)
    fig.text(0.016, 1 - 0.12 / height, title, fontsize=16.5, weight="bold", va="top", linespacing=1.15)
    if sub:
        fig.text(0.016, 1 - (0.17 + 0.30 * n) / height, sub, fontsize=12, color=SOFT, va="top")
    x, y = 0.016, 1 - (0.30 * n + 0.21 * m + 0.36) / height
    for colour, text in key:
        fig.patches.append(plt.Rectangle((x, y - 0.075 / height), 0.15 / WIDTH, 0.15 / height, transform=fig.transFigure, color=colour))
        t = fig.text(x + 0.022, y, text, fontsize=12, va="center_baseline")
        x += 0.022 + t.get_window_extent(fig.canvas.get_renderer()).width / fig.bbox.width + 0.03
    return fig, ax


def limit(ax, at, text, axis="y", side="right", above=True, colour=BAD, **more):
    """A limit as a dashed line with its name on it."""
    if axis == "y":
        ax.axhline(at, color=colour, lw=1.6, ls=(0, (5, 3)), zorder=2.5)
        x, ha = {"right": (0.995, "right"), "left": (0.005, "left"), "mid": (0.5, "center")}[side]
        ax.annotate(text, (x, at), xycoords=("axes fraction", "data"), xytext=(0, 4 if above else -4),
                    textcoords="offset points", ha=ha, va="bottom" if above else "top", color=colour, fontsize=11.5, **more)
    else:
        ax.axvline(at, color=colour, lw=1.6, ls=(0, (5, 3)), zorder=2.5)
        ax.annotate(text, (at, 0.985 if above else 0.015), xycoords=("data", "axes fraction"),
                    xytext=(5 if side == "right" else -5, 0), textcoords="offset points",
                    ha="left" if side == "right" else "right", va="top" if above else "bottom", color=colour,
                    fontsize=11.5, **more)


def label(ax, x, y, text, colour=INK, dx=6, dy=0, ha="left", va="center", **more):
    """The name of a line beside it, with a white edge so that nothing runs through the letters."""
    import matplotlib.patheffects as pe
    more.setdefault("fontsize", 12)
    ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va, color=colour, zorder=6,
                path_effects=[pe.withStroke(linewidth=3.5, foreground="white")], **more)


def save(fig, path):
    fig.savefig(path, dpi=180)
    plt.close(fig)
    print("wrote", path.name if hasattr(path, "name") else path)
