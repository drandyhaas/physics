from style import *

# One unit, in mm, origin at the front-left corner; the service band runs
# along the front (bottom of the drawing).
W, L = 470, 500
BAND = 45
GX0, GX1, GY0, GY1 = 15, 455, 60, 485          # gas region inside the walls
PX0, PY0 = 15, 62                               # pad area 440 x 420
NX, NY = 22, 21
PADC = "#f6d3ad"
CH_X = [GX0 + 25 + 55 * i for i in range(8)]    # channel centres (8 channels)
RIB_X = [GX0 + 50 + 2.5 + 55 * k for k in range(7)]
HVP = (115, 8, 270, 32)                         # HV pocket x, y, w, h
HDP = (88, 8, 22, 28)                           # header pocket
FILL = (CH_X[0], 28)
SENS = (CH_X[0], 50)
VALVES = [(415, 28), (445, 28)]
GOLD, GOLD_D = "#d4b13c", "#8a6d0f"


def dashed_rect(ax, x, y, w, h, color, lw=1.4, z=7):
    rect(ax, x, y, w, h, "none", color, lw=lw, z=z, ls=(0, (5, 3)))


# ---------------- 09: one unit seen from above ----------------
fig = plt.figure(figsize=(12.4, 11.2))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-275, 680)
ax.set_ylim(-175, 670)
ax.set_aspect("equal")
ax.axis("off")
label(ax, -260, 645, "A unit, seen from above", size=19, weight="semibold")
label(ax, -260, 612, "Readout board on top, parts and LEDs facing up. Dashed: what lies underneath.",
      size=13, color=TEXT2)

R = 12
rect(ax, -R, -R, W + 2 * R, L + 2 * R, RAIL, RAIL_D, lw=1.2, z=1)
rect(ax, 0, 0, W, L, FR4, FR4_D, lw=1.2, z=2)
rect(ax, 0, 0, W, BAND, "#cfe3b8", FR4_D, lw=0.8, z=2.5)
rect(ax, PX0, PY0, 20 * NX, 20 * NY, PADC, COPPER_D, lw=1, z=3)

# spacer ribs inside the gap
for k, xr in enumerate(RIB_X):
    y0, y1 = (GY0, GY1 - 15) if k % 2 == 0 else (GY0 + 15, GY1)
    ax.plot([xr, xr], [y0, y1], color="#2a7bd4", lw=1.1, ls=(0, (5, 4)), alpha=0.55, zorder=4)

# LED grid, a few lit by hits
lit = {(5, 14), (6, 14), (15, 6), (11, 17), (11, 16), (18, 9), (3, 4)}
for i in range(NX):
    for j in range(NY):
        cx, cy = PX0 + 10 + 20 * i, PY0 + 10 + 20 * j
        if (i, j) in lit:
            ax.add_patch(Circle((cx, cy), 8, facecolor="#ff5a4f", edgecolor="none", alpha=0.28, zorder=5))
            ax.add_patch(Circle((cx, cy), 3.0, facecolor="#ff3b30", edgecolor="#b3261e", lw=0.6, zorder=6))
        else:
            ax.add_patch(Circle((cx, cy), 2.2, facecolor="#7a1f1f", edgecolor="none", zorder=5))
bb = dict(boxstyle="round,pad=0.35", fc=PADC, ec="none", alpha=0.92)
label(ax, 235, 300, "pad area 440 × 420 mm\n22 X + 21 Y channels", size=13, ha="center", z=12, bbox=bb)

# hidden things underneath
dashed_rect(ax, *HVP, HV)
dashed_rect(ax, *HDP, "#555b63")
ax.plot([36, 36, 44, 44], [GY0, 22, 22, GY0], color="#2a7bd4", lw=1.1, ls=(0, (4, 3)), zorder=7)
ax.add_patch(Rectangle((SENS[0] - 3, SENS[1] - 3), 6, 6, facecolor="none", edgecolor="#2b2d42", lw=1.3,
                       ls=(0, (3, 2)), zorder=8))

# parts on top in the service band
for k in range(11):
    rect(ax, 122 + 24 * k, 27, 10, 6, PART, PART, lw=0, z=6)
for k in range(12):
    rect(ax, 124 + 22 * k, 13, 9, 5, "#3d3d3d", "#3d3d3d", lw=0, z=6)
rect(ax, 92, 15, 13, 6, "#3a3f45", "#202428", lw=0.8, z=8)      # header body
rect(ax, 180, 2, 18, 20, "#56606b", "#2f353b", lw=0.8, z=6)      # ESP32-C3 module
label(ax, 189, 12, "ESP32", size=7, ha="center", color="white", z=7, rotation=90)
rect(ax, 145, -4, 10, 8, PART, PART, lw=0, z=8)                  # USB-C
rect(ax, 300, 4, 8, 4, "#9aa3ad", "#5d6670", lw=0.6, z=6)        # reed switch
ax.add_patch(Circle(FILL, 8, facecolor=GOLD, edgecolor=GOLD_D, lw=1.5, zorder=9))
ax.add_patch(Circle(FILL, 3, facecolor="white", edgecolor=GOLD_D, lw=1, zorder=10))
for v in VALVES:
    ax.add_patch(Circle(v, 11, facecolor="#9aa0a6", edgecolor="#5f6368", lw=1.5, zorder=9))
    ax.add_patch(Circle(v, 4.5, facecolor="white", edgecolor="#5f6368", lw=1, zorder=10))

# labels
label(ax, -260, 175, "Pressure sensor, in the gas,\non the HV board underneath", size=12.5)
leader(ax, SENS[0] - 3, SENS[1] + 2, -40, 170)
label(ax, -260, 95, "Fill port (IN), glued over\nthe 0.7 mm flow-limiter via", size=12.5, weight="semibold")
leader(ax, FILL[0] - 7, FILL[1] + 4, -40, 90)
label(ax, -260, -45, "2 × 5 header; its pocket\nbelow (dashed grey)", size=12.5)
leader(ax, 92, 18, -60, -40)
label(ax, 150, -40, "USB-C", size=12.5, ha="center", weight="semibold")
leader(ax, 150, -4, 150, -30)
label(ax, 250, -78, "HV supply, potted in a pocket underneath (dashed red);\n"
      "the band's readout parts sit above it", size=12.5, ha="center", color="#a32627")
leader(ax, 250, HVP[1], 250, -60)
label(ax, 330, -30, "reed switch", size=11, color=TEXT2)
leader(ax, 305, 4, 328, -26)
label(ax, 490, 75, "2 relief valves (OUT)", size=12.5, weight="semibold")
leader(ax, 452, 36, 486, 72)
label(ax, 490, 395, "462 LEDs, one per\n2 × 2 cm cell; the\nbright ones are hits", size=12.5)
leader(ax, PX0 + 10 + 20 * 11, PY0 + 10 + 20 * 17, 486, 390)
label(ax, 490, 250, "spacer ribs inside\nthe gap (dashed blue)", size=12.5, color="#2a7bd4")
leader(ax, RIB_X[6], 250, 486, 250)

dim_h(ax, 0, W, 540, "470 mm", size=13, color=TEXT, off=10)
dim_v(ax, 640, 0, L, "500\nmm", size=13, color=TEXT, off=10)
label(ax, -260, -140, "Service band: 45 mm along the front. Everything else above the gas is pad area.",
      size=12.5, color=TEXT2)

save(fig, "09-module-layout")

# ---------------- 10: serpentine spacer ----------------
fig = plt.figure(figsize=(11.2, 12.2))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-170, 660)
ax.set_ylim(-175, 690)
ax.set_aspect("equal")
ax.axis("off")
label(ax, -155, 665, "Serpentine spacer (one piece, 2 mm FR4)", size=19, weight="semibold")
label(ax, -155, 632, "Sets the 2 mm gap, carries the glue, and forces the gas along one winding path",
      size=13, color=TEXT2)

rect(ax, 0, 0, W, L, FR4, FR4_D, lw=1.2, z=1)
rect(ax, GX0, GY0, GX1 - GX0, GY1 - GY0, GAS, GAS_D, lw=0.8, z=2)
for k, xr in enumerate(RIB_X):
    if k % 2 == 0:   # joined to the front wall, gap at the back
        rect(ax, xr - 2.5, GY0, 5, GY1 - GY0 - 15, FR4, FR4_D, lw=0.8, z=3)
    else:            # joined to the back wall, gap at the front
        rect(ax, xr - 2.5, GY0 + 15, 5, GY1 - GY0 - 15, FR4, FR4_D, lw=0.8, z=3)
# side channels (gas) into the service band
rect(ax, 36, 22, 8, GY0 - 22, GAS, GAS_D, lw=0.8, z=2)
rect(ax, CH_X[7] - 4, 35, 8, GY0 - 35, GAS, GAS_D, lw=0.8, z=2)
rect(ax, 404, 20, 52, 15, GAS, GAS_D, lw=0.8, z=2)
for xx, yy, ww, hh in [(36.8, GY0 - 1, 6.4, 2), (CH_X[7] - 3.2, GY0 - 1, 6.4, 2), (CH_X[7] - 3.2, 34, 6.4, 2)]:
    rect(ax, xx, yy, ww, hh, GAS, GAS, lw=0, z=2.5)
# pocket cut-outs
for (x, y, w, h), name in [(HVP, "HV pocket (cut through)"), (HDP, "")]:
    rect(ax, x, y, w, h, "white", FR4_D, lw=1.1, z=3)
label(ax, HVP[0] + HVP[2] / 2, HVP[1] + HVP[3] / 2, "HV pocket (cut through all three middle layers)",
      size=11.5, ha="center", color=TEXT2, z=6)
# holes in the sheets above and below, shown for reference
ax.add_patch(Circle(FILL, 3, facecolor=GOLD, edgecolor=GOLD_D, lw=1, zorder=8))
ax.add_patch(Rectangle((SENS[0] - 2.5, SENS[1] - 2.5), 5, 5, facecolor="#2b2d42", edgecolor="none", zorder=8))
for v in VALVES:
    ax.add_patch(Circle(v, 5, facecolor="#9aa0a6", edgecolor="#5f6368", lw=1, zorder=8))
# alignment-pin holes in the border
for (px, py) in [(7, 7), (W - 7, 7), (7, L - 7), (W - 7, L - 7), (W / 2, L - 7), (7, L / 2), (W - 7, L / 2)]:
    ax.add_patch(Circle((px, py), 3, facecolor="white", edgecolor=FR4_D, lw=0.8, zorder=4))

# gas path
TOP_Y, BOT_Y = GY1 - 7.5, GY0 + 7.5
pts = [FILL, (CH_X[0], GY0), (CH_X[0], TOP_Y)]
for i in range(1, 8):
    y_turn = TOP_Y if i % 2 == 1 else BOT_Y
    pts.append((CH_X[i], y_turn))
    pts.append((CH_X[i], BOT_Y if i % 2 == 1 else TOP_Y))
pts[-1] = (CH_X[7], GY0)
pts.append((CH_X[7], 28))
xs, ys = zip(*pts)
ax.plot(xs, ys, color=BLUE, lw=2.2, zorder=6, solid_joinstyle="round")
for k in range(1, len(pts) - 1):
    (xa, ya), (xb, yb) = pts[k], pts[k + 1]
    if abs(yb - ya) > 200:
        arrow(ax, xa, ya, xa, ya + (yb - ya) * 0.55, color=BLUE, lw=0.01, ms=18, z=7)
for v in VALVES:
    arrow(ax, CH_X[7], 28, v[0] + (5 if v[0] < CH_X[7] else -5), 28, color=BLUE, lw=1.6, ms=12, z=7)

label(ax, -155, 120, "IN: fill hole (in sheet A\nabove) and pressure\nsensor (on the HV board\nbelow)", size=12.5,
      weight="semibold")
leader(ax, SENS[0] - 4, SENS[1], -20, 105)
label(ax, 485, 110, "OUT: two relief\nvalves (in sheet A)", size=12.5, weight="semibold")
leader(ax, 452, 30, 481, 105)
label(ax, -155, 0, "header pocket", size=12.5, color=TEXT2)
leader(ax, HDP[0], HDP[1] + 10, -40, 2)
label(ax, 485, 300, "8 channels\n~50 mm wide", size=12.5, color=TEXT2)

dim_h(ax, RIB_X[0], RIB_X[1], 520, "55 mm rib pitch", size=12, off=8)
dim_h(ax, 0, W, 580, "470 mm", size=13, color=TEXT, off=8)
dim_v(ax, 600, 0, L, "500\nmm", size=13, color=TEXT, off=10)
label(ax, -155, -105, "Frame 15 mm wide. Ribs 5 mm wide. Each rib is joined to the frame at one end and stops\n"
      "15 mm short of the other side, alternating, so the gas has only one way through. With 8\n"
      "channels the path starts and ends on the service edge, where the side channels lead\n"
      "to the fill hole, the pressure sensor and the relief valves.", size=12.5, linespacing=1.5)

save(fig, "10-serpentine-spacer")
print("ok")
