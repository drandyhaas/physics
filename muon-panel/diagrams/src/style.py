import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, FancyBboxPatch, Circle, FancyArrowPatch, Ellipse
import os

# Figures are written to the diagrams/ folder, one level above this script.
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Physical / role colours
TEXT = "#191919"
TEXT2 = "#555555"
GRID = "#d9d9d9"
COPPER = "#d9822b"
COPPER_D = "#9a5512"
FR4 = "#b9d39a"
FR4_D = "#5f7f3d"
BAKE = "#c39066"
BAKE_D = "#7a5230"
GAS = "#dcefff"
GAS_D = "#7fb3e0"
HV = "#e03b3c"
HV_L = "#fbd5d5"
GND = "#4a4a4a"
BLUE = "#257de0"
ORANGE = "#f47230"
VIOLET = "#6a4ce2"
GREEN = "#008a17"
AMBER = "#f2a600"
RAIL = "#9aa3ad"
RAIL_D = "#5d6670"
GLUE = "#f2c94c"
PART = "#2f2f2f"
WHITE = "#ffffff"

plt.rcParams.update({
    "font.family": "Inter",
    "font.size": 13,
    "text.color": TEXT,
    "axes.edgecolor": TEXT2,
    "axes.labelcolor": TEXT,
    "xtick.color": TEXT2,
    "ytick.color": TEXT2,
    "svg.fonttype": "none",
    "svg.hashsalt": "muon-panel",
})


def canvas(w, h, xlim, ylim):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".svg"), facecolor="white", metadata={"Date": None})
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=170, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def rect(ax, x, y, w, h, fc, ec=None, lw=1.2, z=1, **kw):
    r = Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec or fc, linewidth=lw, zorder=z, **kw)
    ax.add_patch(r)
    return r


def label(ax, x, y, s, size=13, color=TEXT, ha="left", va="center", weight="normal", z=10, **kw):
    return ax.text(x, y, s, fontsize=size, color=color, ha=ha, va=va, fontweight=weight, zorder=z, **kw)


def leader(ax, x0, y0, x1, y1, color=TEXT2, lw=0.9):
    ax.plot([x0, x1], [y0, y1], color=color, lw=lw, zorder=9)
    ax.plot([x0], [y0], marker="o", ms=3.5, color=color, zorder=9)


def arrow(ax, x0, y0, x1, y1, color=TEXT, lw=1.6, style="-|>", ms=14, z=8, **kw):
    a = FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=ms,
                        color=color, lw=lw, zorder=z, shrinkA=0, shrinkB=0, **kw)
    ax.add_patch(a)
    return a


def box(ax, x, y, w, h, title, sub=None, fc="#f4f6f8", ec="#8a96a3", tsize=13, ssize=11, z=3, r=0.6):
    p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                       facecolor=fc, edgecolor=ec, linewidth=1.3, zorder=z)
    ax.add_patch(p)
    if sub:
        label(ax, x + w / 2, y + h * 0.63, title, size=tsize, ha="center", weight="semibold", z=z + 1)
        label(ax, x + w / 2, y + h * 0.3, sub, size=ssize, ha="center", color=TEXT2, z=z + 1)
    else:
        label(ax, x + w / 2, y + h / 2, title, size=tsize, ha="center", weight="semibold", z=z + 1)
    return p


def dim_h(ax, x0, x1, y, text, size=11, color=TEXT2, above=True, off=0.9):
    ax.annotate("", xy=(x0, y), xytext=(x1, y),
                arrowprops=dict(arrowstyle="<|-|>", color=color, lw=0.9, mutation_scale=10), zorder=9)
    label(ax, (x0 + x1) / 2, y + (off if above else -off), text, size=size, ha="center",
          va="bottom" if above else "top", color=color)


def dim_v(ax, x, y0, y1, text, size=11, color=TEXT2, right=True, off=0.8):
    ax.annotate("", xy=(x, y0), xytext=(x, y1),
                arrowprops=dict(arrowstyle="<|-|>", color=color, lw=0.9, mutation_scale=10), zorder=9)
    label(ax, x + (off if right else -off), (y0 + y1) / 2, text, size=size,
          ha="left" if right else "right", color=color)
