from style import *
import numpy as np

XC = "#e8873a"; XC_D = "#a3541a"
YC = "#4a90d9"; YC_D = "#1f5fa6"

fig = plt.figure(figsize=(12, 10.6))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-22, 62)
ax.set_ylim(-18, 53.5)
ax.set_aspect("equal")
ax.axis("off")
label(ax, -21, 51.6, "Diamond pads: X and Y from one layer", size=19, weight="semibold")
label(ax, -21, 48.6, "Close-up of the readout board's underside (38 x 38 mm shown). Diamonds 4.75 mm across.",
      size=12.5, color=TEXT2)

h, g = 2.375, 0.32
hd = h - g / np.sqrt(2)
N = 8  # 8 x 8 cells of 4.75 mm = 38 mm
E = 2 * N * h  # 38

def diamond(cx, cy, fc, ec):
    pts = [(cx + hd, cy), (cx, cy + hd), (cx - hd, cy), (cx, cy - hd)]
    ax.add_patch(Polygon(pts, closed=True, facecolor=fc, edgecolor=ec, lw=0.7, zorder=3))

# clip region 0..E
ax.add_patch(Rectangle((0, 0), E, E, facecolor=FR4, edgecolor=FR4_D, lw=1.2, zorder=1))
for i in range(-1, 2 * N + 2):
    for j in range(-1, 2 * N + 2):
        if (i + j) % 2:
            continue
        cx, cy = h * i, h * j
        if not (-0.1 <= cx <= E + 0.1 and -0.1 <= cy <= E + 0.1):
            continue
        if j % 2 == 0:
            diamond(cx, cy, XC, XC_D)
        else:
            diamond(cx, cy, YC, YC_D)
# X necks (pad layer) between X diamonds down each column: an X strip runs top to bottom and measures x
for i in range(0, 2 * N + 1, 2):
    for j in range(1, 2 * N, 2):
        cx, cy = h * i, h * j
        ax.add_patch(Rectangle((cx - 0.32, cy - 0.55), 0.64, 1.1, facecolor=XC, edgecolor=XC_D, lw=0.5, zorder=4))
# Y bridges (other layer) across each X neck, with vias: a Y strip runs left to right
for i in range(0, 2 * N + 1, 2):
    for j in range(1, 2 * N, 2):
        cx, cy = h * i, h * j
        if cx <= 0.1 or cx >= E - 0.1:
            continue
        ax.plot([cx - h / 2, cx + h / 2], [cy, cy], color=YC_D, lw=1.6, ls=(0, (2, 1.4)), zorder=5)
        for vx in (cx - h / 2, cx + h / 2):
            ax.add_patch(Circle((vx, cy), 0.33, facecolor="white", edgecolor=YC_D, lw=1, zorder=6))

# mask outside 0..E (clean edges)
for (x, y, w, hh) in [(-30, -30, 30, 100), (E, -30, 30, 100), (-30, -30, 100, 30), (-30, E, 100, 30)]:
    ax.add_patch(Rectangle((x, y), w, hh, facecolor="white", edgecolor="none", zorder=7))
ax.add_patch(Rectangle((0, 0), E, E, facecolor="none", edgecolor=FR4_D, lw=1.2, zorder=8))

# hit footprint
ax.add_patch(Circle((21.5, 22.2), 4.2, facecolor="#ffd166", edgecolor=ORANGE, lw=2, alpha=0.55, zorder=9))
ax.add_patch(Circle((21.5, 22.2), 0.6, facecolor=ORANGE, edgecolor="none", zorder=10))
label(ax, E + 2.5, 22.2, "one discharge's\ncharge footprint\n(~5–10 mm) covers\nX and Y diamonds", size=12.5, z=11)
leader(ax, 25.7, 22.2, E + 2, 22.2)

# channel brackets: Y rows (left), X columns (top)
def bracket_v(x, y0, y1, text):
    ax.plot([x, x - 1, x - 1, x], [y0, y0, y1, y1], color=YC_D, lw=1.6, zorder=9)
    label(ax, x - 2, (y0 + y1) / 2, text, size=12, ha="right", color=TEXT)

def bracket_h(y, x0, x1, text):
    ax.plot([x0, x0, x1, x1], [y, y + 1, y + 1, y], color=XC_D, lw=1.6, zorder=9)
    label(ax, (x0 + x1) / 2, y + 2, text, size=12, ha="center", va="bottom", color=TEXT)

bracket_v(-0.8, h - 1.2, 7 * h + 1.2, "Y channel m\n4 rows tied\ntogether\n= 19 mm")
bracket_v(-0.8, 9 * h - 1.2, 15 * h + 1.2, "Y channel m+1")
bracket_h(E + 0.8, 0 - 1.2, 6 * h + 1.2, "X channel n (4 columns = 19 mm)")
bracket_h(E + 0.8, 8 * h - 1.2, 14 * h + 1.2, "X channel n+1")

# legend
def key(x, y, kind, text):
    if kind == "X":
        ax.add_patch(Polygon([(x + 1.6, y), (x, y + 1.6), (x - 1.6, y), (x, y - 1.6)], facecolor=XC, edgecolor=XC_D, zorder=12))
    elif kind == "Y":
        ax.add_patch(Polygon([(x + 1.6, y), (x, y + 1.6), (x - 1.6, y), (x, y - 1.6)], facecolor=YC, edgecolor=YC_D, zorder=12))
    elif kind == "B":
        ax.plot([x - 1.6, x + 1.6], [y, y], color=YC_D, lw=1.8, ls=(0, (2, 1.4)), zorder=12)
        ax.add_patch(Circle((x - 1.6, y), 0.35, facecolor="white", edgecolor=YC_D, zorder=13))
        ax.add_patch(Circle((x + 1.6, y), 0.35, facecolor="white", edgecolor=YC_D, zorder=13))
    label(ax, x + 3, y, text, size=12.5)

key(-18, -4.5, "X", "X diamonds, joined top to bottom by copper necks (pad layer, facing the bakelite)")
key(-18, -8.8, "Y", "Y diamonds (same layer; both are bare copper, coloured here by role)")
key(-18, -13.1, "B", "Y bridges: vias up to short traces on the other layer, passing over each X neck")
label(ax, -21, -17, "The whole pad face is bare (no solder mask) and presses directly against bakelite sheet A.",
      size=12, color=TEXT2)

save(fig, "03-diamond-pads")
print("ok")
