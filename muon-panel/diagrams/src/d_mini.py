"""Figures for the Muon Panel Mini (muon-panel-mini.md): the unit from above, its spacer, and its size
against the full unit. The geometry comes from kicad/gen/mini/geometry.py, the boards' own source."""
import importlib.util
import math
import os

from style import *
from matplotlib.patches import RegularPolygon, Polygon

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "mini_geometry", os.path.join(_here, "..", "..", "kicad", "gen", "mini", "geometry.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)

W, L, P, NX, NY = G.W, G.L, G.PITCH, G.NX, G.NY
PADC = "#f6d3ad"
GOLD, GOLD_D = "#d4b13c", "#8a6d0f"
HDP = G.HDR_POCKET


def gas_outline():
    return G.rounded_rect(G.GX0, G.GY0, G.GX1, G.GY1, G.CORNER_R, n=12)


def dashed_poly(ax, pts, color, lw=1.4, z=7):
    ax.add_patch(Polygon(pts, closed=True, facecolor="none", edgecolor=color, lw=lw, ls=(0, (5, 3)), zorder=z))


def nuts(ax):
    for _, sx_, sy_, d in G.HOLES:
        ax.add_patch(RegularPolygon((sx_, sy_), 6, radius=3.6, facecolor="#f3f1ea", edgecolor="#6c6a62", lw=1.0,
                                    zorder=11))
        ax.add_patch(Circle((sx_, sy_), d / 2 - 0.1, facecolor="#dcd8cc", edgecolor="#6c6a62", lw=0.6, zorder=12))


# ---------------- mini 1: the unit seen from above ----------------
fig = plt.figure(figsize=(11.0, 7.8))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-205, 400)
ax.set_ylim(-95, 333)
ax.set_aspect("equal")
ax.axis("off")
label(ax, -195, 318, "The Mini, seen from above", size=19, weight="semibold")
label(ax, -195, 297, "Readout board on top, parts and LEDs facing up. Dashed: what lies underneath.",
      size=13, color=TEXT2)

rect(ax, 0, 0, W, L, FR4, FR4_D, lw=1.2, z=2)
rect(ax, 0, 0, W, G.BAND, "#cfe3b8", FR4_D, lw=0.8, z=2.5)
rect(ax, G.PX0, G.PY0, P * NX, P * NY, PADC, COPPER_D, lw=1, z=3)
for k, xr in enumerate(G.RIB_X):
    y0, y1 = (G.GY0, G.GY1 - G.RIB_STOP) if k % 2 == 0 else (G.GY0 + G.RIB_STOP, G.GY1)
    ax.plot([xr, xr], [y0, y1], color="#2a7bd4", lw=1.1, ls=(0, (5, 4)), alpha=0.55, zorder=4)
lit = {(2, 5), (5, 1), (6, 6), (6, 5)}
for i in range(NX):
    for j in range(NY):
        cx, cy = G.PX0 + P / 2 + P * i, G.PY0 + P / 2 + P * j
        if (i, j) in lit:
            ax.add_patch(Circle((cx, cy), 8, facecolor="#ff5a4f", edgecolor="none", alpha=0.28, zorder=5))
            ax.add_patch(Circle((cx, cy), 3.0, facecolor="#ff3b30", edgecolor="#b3261e", lw=0.6, zorder=6))
        else:
            ax.add_patch(Circle((cx, cy), 2.2, facecolor="#7a1f1f", edgecolor="none", zorder=5))
bb = dict(boxstyle="round,pad=0.35", fc=PADC, ec="none", alpha=0.92)
label(ax, G.PX0 + P * NX / 2, 147, "pad area 152 × 152 mm\n8 X + 8 Y channels", size=12.5, ha="center", z=12, bbox=bb)

# underneath: the L-shaped HV pocket, the header pocket, the fill channel and the sensor
dashed_poly(ax, G.HV_POCKET_PTS, HV)
rect(ax, HDP[0], HDP[1], HDP[2] - HDP[0], HDP[3] - HDP[1], "none", "#555b63", lw=1.4, z=7, ls=(0, (5, 3)))
fx = G.FILL[0]
ax.plot([fx - 4, fx - 4, fx + 4, fx + 4], [G.GY0, G.SIDE_CH_Y0, G.SIDE_CH_Y0, G.GY0], color="#2a7bd4", lw=1.1,
        ls=(0, (4, 3)), zorder=7)
vx = G.VENT[0]
ax.plot([vx - 4, vx - 4, vx + 4, vx + 4], [G.GY1, G.VENT[1] + 6, G.VENT[1] + 6, G.GY1], color="#2a7bd4", lw=1.1,
        ls=(0, (4, 3)), zorder=7)
ax.add_patch(Rectangle((G.SENSOR[0] - 3, G.SENSOR[1] - 3), 6, 6, facecolor="none", edgecolor="#2b2d42", lw=1.3,
                       ls=(0, (3, 2)), zorder=8))
# parts on top in the band: 4 comparators, the logic, the ESP32, USB-Cs, header
for x in (22.0, 77.0, 111.0, 149.0):
    rect(ax, x - 5, 27, 10, 6, PART, PART, lw=0, z=6)
for x in (100, 120, 140, 160, 182, 200):
    rect(ax, x, 12, 9, 5, "#3d3d3d", "#3d3d3d", lw=0, z=6)
rect(ax, G.HEADER[0] - 2.5, G.HEADER[1] - 6.5, 5, 13, "#3a3f45", "#202428", lw=0.8, z=8)
rect(ax, 8, 2, 18, 20, "#56606b", "#2f353b", lw=0.8, z=6)
label(ax, 17, 12, "ESP32", size=7, ha="center", color="white", z=7, rotation=90)
for ux in (66.0, 77.5):
    rect(ax, ux - 4.5, -4, 9, 8, PART, PART, lw=0, z=8)
ax.add_patch(Circle(G.FILL, 8, facecolor=GOLD, edgecolor=GOLD_D, lw=1.5, zorder=9))
ax.add_patch(Circle(G.FILL, 3, facecolor="white", edgecolor=GOLD_D, lw=1, zorder=10))
ax.add_patch(Circle(G.VENT, 10, facecolor="#e46a6a", edgecolor="#a32627", lw=1.5, zorder=9))
ax.add_patch(Circle(G.VENT, 3.5, facecolor="white", edgecolor="#a32627", lw=1, zorder=10))
nuts(ax)

label(ax, -195, 120, "Pressure sensor, in the gas,\non the HV board underneath", size=12)
leader(ax, G.SENSOR[0] - 3, G.SENSOR[1] + 2, -40, 115)
label(ax, -195, 62, "Fill port (IN), glued over\nthe 0.4 mm flow-limiter hole", size=12, weight="semibold")
leader(ax, G.FILL[0] - 7, G.FILL[1] + 3, -40, 58)
label(ax, -195, 5, "2 × 5 header; its pocket\nbelow (dashed grey)", size=12)
leader(ax, HDP[0], HDP[1] + 8, -60, 5)
label(ax, 72, -30, "USB-C IN, OUT", size=12, ha="center", weight="semibold")
leader(ax, 72, -4, 72, -22)
label(ax, 245, 60, "HV supply: the full\nunit's, in an L-shaped\npocket underneath\n(dashed red): the drive\nand 3 stages along\nthe front, 11 stages\nand the filter up\nthe right side",
      size=12, color="#a32627")
leader(ax, 222, 80, 241, 72)
label(ax, 245, 245, "Vent port (OUT),\nin the back frame", size=12, weight="semibold")
leader(ax, G.VENT[0] + 10, G.VENT[1] + 3, 241, 245)
label(ax, 245, 290, "One of 4 nylon M3 screws,\nas on the full unit (keyed)", size=12)
leader(ax, 224, 252, 241, 284)
label(ax, -195, 200, "64 LEDs, one per\n19 × 19 mm cell; the\nbright ones are hits", size=12)
leader(ax, G.PX0 + P * 0.5, G.PY0 + P * 6.5, -75, 198)
dim_h(ax, 0, W, 266, "229 mm", size=13, color=TEXT, off=8)
ax.annotate("", xy=(-10, 0), xytext=(-10, L), arrowprops=dict(arrowstyle="<|-|>", color=TEXT, lw=0.9, mutation_scale=10), zorder=9)
label(ax, -17, 238, "257 mm", size=13, ha="center", rotation=90)
label(ax, -195, -70, "Service band: 45 mm along the front, as on the full unit, and a second 45 mm band down\n"
      "the right side for the HV pocket's second leg.", size=12, color=TEXT2)
save(fig, "mini-01-top-view")

# ---------------- mini 2: its spacer ----------------
fig = plt.figure(figsize=(10.0, 7.6))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-175, 380)
ax.set_ylim(-80, 340)
ax.set_aspect("equal")
ax.axis("off")
label(ax, -165, 325, "The Mini's spacer (one piece, 2 mm FR4)", size=19, weight="semibold")
label(ax, -165, 303, "The full unit's serpentine with 3 channels; the gas goes in at the front, out at the back",
      size=13, color=TEXT2)
rect(ax, 0, 0, W, L, FR4, FR4_D, lw=1.2, z=1)
ax.add_patch(Polygon(gas_outline(), closed=True, facecolor=GAS, edgecolor=GAS_D, lw=0.8, zorder=2))
for k, xr in enumerate(G.RIB_X):
    if k % 2 == 0:
        rect(ax, xr - 2.5, G.GY0, 5, G.GY1 - G.GY0 - G.RIB_STOP, FR4, FR4_D, lw=0.8, z=3)
    else:
        rect(ax, xr - 2.5, G.GY0 + G.RIB_STOP, 5, G.GY1 - G.GY0 - G.RIB_STOP, FR4, FR4_D, lw=0.8, z=3)
rect(ax, fx - 4, G.SIDE_CH_Y0, 8, G.GY0 - G.SIDE_CH_Y0 + 1, GAS, GAS_D, lw=0.8, z=2)
rect(ax, vx - 4, G.GY1 - 1, 8, G.VENT[1] + 6 - G.GY1 + 1, GAS, GAS_D, lw=0.8, z=2)
ax.add_patch(Polygon(G.HV_POCKET_PTS, closed=True, facecolor="white", edgecolor=FR4_D, lw=1.1, zorder=3))
rect(ax, HDP[0], HDP[1], HDP[2] - HDP[0], HDP[3] - HDP[1], "white", FR4_D, lw=1.1, z=3)
label(ax, 205, 135, "HV pocket, cut through all three middle layers", size=10.5, ha="center", color=TEXT2, z=6,
      rotation=90)
ax.add_patch(Circle(G.FILL, 3, facecolor=GOLD, edgecolor=GOLD_D, lw=1, zorder=8))
ax.add_patch(Rectangle((G.SENSOR[0] - 2.5, G.SENSOR[1] - 2.5), 5, 5, facecolor="#2b2d42", edgecolor="none", zorder=8))
ax.add_patch(Circle(G.VENT, 3, facecolor="#e46a6a", edgecolor="#a32627", lw=1, zorder=8))
for _, x, y, d in G.HOLES:
    ax.add_patch(Circle((x, y), 3, facecolor="white", edgecolor=FR4_D, lw=0.8, zorder=4))
TOP_Y, BOT_Y = G.GY1 - 7.5, G.GY0 + 7.5
pts = [G.FILL, (G.CH_X[0], G.GY0), (G.CH_X[0], TOP_Y), (G.CH_X[1], TOP_Y), (G.CH_X[1], BOT_Y), (G.CH_X[2], BOT_Y),
       (G.CH_X[2], TOP_Y), (vx, TOP_Y), G.VENT]
xs, ys = zip(*pts)
ax.plot(xs, ys, color=BLUE, lw=2.2, zorder=6, solid_joinstyle="round")
for (xa, ya), (xb, yb) in zip(pts[1:], pts[2:]):
    if abs(yb - ya) > 100:
        arrow(ax, xa, ya, xa, ya + (yb - ya) * 0.55, color=BLUE, lw=0.01, ms=18, z=7)
label(ax, -165, 95, "IN: fill hole (sheet A above)\nand pressure sensor (HV\nboard below)", size=12, weight="semibold")
leader(ax, G.SENSOR[0] - 4, G.SENSOR[1], -30, 90)
label(ax, 240, 265, "OUT: vent hole\n(sheet A above),\nin the back frame", size=12, weight="semibold")
leader(ax, vx + 4, G.VENT[1], 236, 262)
label(ax, -165, 10, "header pocket", size=12, color=TEXT2)
leader(ax, HDP[0], HDP[1] + 10, -60, 10)
label(ax, 240, 150, "3 channels,\n~48 mm wide\n(the full unit's\nare 42.5-50)", size=12, color=TEXT2)
dim_h(ax, 0, W, 266, "229 mm", size=13, color=TEXT, off=8)
ax.annotate("", xy=(-10, 0), xytext=(-10, L), arrowprops=dict(arrowstyle="<|-|>", color=TEXT, lw=0.9, mutation_scale=10), zorder=9)
label(ax, -17, 200, "257 mm", size=13, ha="center", rotation=90)
label(ax, -165, -55, "Frame 15 mm wide, ribs 5 mm, each stopping 15 mm short of one side, as on the full unit.",
      size=12, color=TEXT2)
save(fig, "mini-02-spacer")

# ---------------- mini 3: the Mini against the full unit ----------------
fig = plt.figure(figsize=(11.6, 8.6))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-30, 720)
ax.set_ylim(-60, 545)
ax.set_aspect("equal")
ax.axis("off")
label(ax, -20, 530, "The Mini beside the full unit, to scale", size=19, weight="semibold")
rect(ax, 0, 0, 450, 480, FR4, FR4_D, lw=1.2, z=1)
rect(ax, 16, 62, 418, 399, PADC, COPPER_D, lw=0.8, z=2)
rect(ax, 115, 7, 300, 34, "none", HV, lw=1.3, z=3, ls=(0, (5, 3)))
label(ax, 225, 270, "Full unit\n450 × 480 mm\n22 + 21 channels, 462 LEDs\n~28 muons/s", size=13, ha="center", z=5)
ox = 470
rect(ax, ox, 0, W, L, FR4, FR4_D, lw=1.2, z=1)
rect(ax, ox + G.PX0, G.PY0, P * NX, P * NY, PADC, COPPER_D, lw=0.8, z=2)
ax.add_patch(Polygon([(ox + x, y) for x, y in G.HV_POCKET_PTS], closed=True, facecolor="none", edgecolor=HV, lw=1.3,
                     ls=(0, (5, 3)), zorder=3))
label(ax, ox + W / 2, 330, "Mini\n229 × 257 mm\n8 + 8 channels, 64 LEDs\n~4 muons/s", size=13, ha="center", z=5)
label(ax, -20, -35, "Dashed red: the HV supply's pocket, the same circuit and parts in both. Pads in tan.",
      size=12, color=TEXT2)
save(fig, "mini-03-size")
print("ok")
