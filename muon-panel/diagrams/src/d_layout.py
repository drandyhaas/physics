from style import *

W, H = 945, 1000
PADC = "#f6d3ad"

# ---------------- Module layout (looking down through the stack) ----------------
fig = plt.figure(figsize=(11.8, 12.6))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-190, 1290)
ax.set_ylim(-300, 1280)
ax.set_aspect("equal")
ax.axis("off")

label(ax, -175, 1245, "Module layout, looking down through the stack", size=19, weight="semibold")
label(ax, -175, 1195, "One gas gap; four readout tiles below it; four HV boards (not shown) above it",
      size=13, color=TEXT2)

R = 22
rect(ax, -R, -R, W + 2 * R, H + 2 * R, RAIL, RAIL_D, lw=1.2, z=1)

tiles = [(0, 500, "Tile 1 (master)", "top"), (475, 500, "Tile 2", "top"),
         (0, 0, "Tile 3", "bottom"), (475, 0, "Tile 4", "bottom")]
for (tx, ty, name, band) in tiles:
    rect(ax, tx, ty, 470, 500, FR4, FR4_D, lw=1.2, z=2)
    by = ty + 455 if band == "top" else ty
    rect(ax, tx, by, 470, 45, "#3f6b35", "#2c4d25", lw=1, z=3)
    for k in range(9):
        rect(ax, tx + 30 + k * 48, by + 14, 22, 17, PART, PART, lw=0, z=4)
    py = ty + 10 if band == "top" else ty + 55
    rect(ax, tx + 15, py, 440, 435, PADC, COPPER_D, lw=1, z=3)
    cy = py + 217
    bb = dict(boxstyle="round,pad=0.35", fc=PADC, ec="none")
    label(ax, tx + 235, cy + 40, name, size=16, ha="center", weight="semibold", z=12, bbox=bb)
    label(ax, tx + 235, cy - 25, "pad area 440 × 435 mm\n22 X + 22 Y channels", size=12.5,
          ha="center", color=TEXT2, z=12, bbox=bb)

# serpentine ribs inside the gap (dashed, schematic)
for half_y0 in (0, 500):
    for i in range(12):
        x = 20 + 70 * (i + 1)
        ax.plot([x, x], [half_y0 + 25, half_y0 + 475], color="#2a7bd4", lw=1.1,
                ls=(0, (5, 4)), alpha=0.55, zorder=5)

def port(x, y):
    ax.add_patch(Circle((x, y), 14, facecolor="#d4b13c", edgecolor="#8a6d0f", lw=1.5, zorder=8))
    ax.add_patch(Circle((x, y), 6, facecolor="white", edgecolor="#8a6d0f", lw=1, zorder=9))

port(40, 930)
port(40, 70)
port(80, 70)
label(ax, -175, 1075, "Fill port (IN)", size=13, weight="semibold")
leader(ax, 40, 945, -60, 1062)
label(ax, -175, -110, "2 relief valves (OUT)", size=13, weight="semibold")
leader(ax, 60, 55, -40, -95)

rect(ax, -R - 10, 820, 32, 44, PART, PART, z=8)
label(ax, -45, 842, "USB-C", size=12.5, ha="right", weight="semibold")

dim_h(ax, 0, W, 1050, "~945 mm module", size=13, color=TEXT, off=12)
dim_v(ax, 990, 0, H, "~1000 mm\nmodule", size=13, color=TEXT, off=14)
dim_h(ax, 475, W, -55, "470 mm tile", size=12, above=False, off=12)
dim_v(ax, 1150, 500, H, "500 mm\ntile", size=12, off=12)

def key(x, y, fc, ec, txt, line=False):
    if line:
        ax.plot([x, x + 40], [y, y], color="#2a7bd4", lw=1.6, ls=(0, (5, 4)), alpha=0.7)
    else:
        rect(ax, x, y - 12, 40, 24, fc, ec, lw=1, z=5)
    label(ax, x + 52, y, txt, size=12.5)

key(-150, -190, "#3f6b35", "#2c4d25", "electronics band (on the underside, faces outward)")
key(-150, -240, PADC, COPPER_D, "diamond pad area (readout)")
key(480, -240, None, None, "spacer ribs inside the gas gap", line=True)
key(480, -190, RAIL, RAIL_D, "edge rails")

save(fig, "09-module-layout")

# ---------------- Serpentine spacer ----------------
F, RIB, P, END = 20, 5, 70, 15
fig = plt.figure(figsize=(11.5, 13.6))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-70, 1060)
ax.set_ylim(-260, 1130)
ax.set_aspect("equal")
ax.axis("off")
label(ax, -55, 1100, "Serpentine spacer (two halves, 2 mm FR4)", size=19, weight="semibold")
label(ax, -55, 1055, "Sets the 2 mm gap, carries the glue, and forces the gas along one winding path",
      size=13, color=TEXT2)

def half(y0, flip):
    rect(ax, 0, y0, W, 500, FR4, FR4_D, lw=1.2, z=1)
    rect(ax, F, y0 + F, W - 2 * F, 500 - 2 * F, GAS, GAS_D, lw=0.8, z=2)
    ribs = []
    for i in range(12):
        xc = F + P * (i + 1)
        top = (i % 2 == 0) ^ flip
        if top:   # attached to top frame, free end at bottom
            rect(ax, xc - RIB / 2, y0 + F + END, RIB, 500 - 2 * F - END, FR4, FR4_D, lw=0.8, z=3)
            free_y = y0 + F + END / 2
        else:     # attached to bottom frame, free end at top
            rect(ax, xc - RIB / 2, y0 + F, RIB, 500 - 2 * F - END, FR4, FR4_D, lw=0.8, z=3)
            free_y = y0 + 500 - F - END / 2
        ribs.append((xc, free_y))
    return ribs

rt = half(500, False)
rb = half(0, True)
# doorway notch through both frames at the right end of the seam
rect(ax, W - F - 45, 478, 45, 44, GAS, GAS_D, lw=0.8, z=4)

def centers(ribs):
    xs = [F] + [x for x, _ in ribs] + [W - F]
    return [(xs[k] + xs[k + 1]) / 2 for k in range(len(xs) - 1)]

ct, cb = centers(rt), centers(rb)
pts = [(ct[0], 945)]
for k, (xr, fy) in enumerate(rt):
    pts.append((ct[k], fy)); pts.append((ct[k + 1], fy))
pts.append((ct[-1], 500))              # down the last channel, through the doorway
for k in range(len(rb) - 1, -1, -1):
    xr, fy = rb[k]
    pts.append((cb[k + 1], fy)); pts.append((cb[k], fy))
pts.append((cb[0], 55))
xs, ys = zip(*pts)
ax.plot(xs, ys, color=BLUE, lw=2.2, zorder=6, solid_joinstyle="round")
for k in range(len(pts) - 1):
    (xa, ya), (xb, yb) = pts[k], pts[k + 1]
    if abs(yb - ya) > 200:
        arrow(ax, xa, ya, xa, ya + (yb - ya) * 0.55, color=BLUE, lw=0.01, ms=20, z=7)

ax.add_patch(Circle((ct[0], 955), 13, facecolor="#d4b13c", edgecolor="#8a6d0f", lw=1.5, zorder=8))
ax.add_patch(Circle((cb[0], 45), 13, facecolor="#d4b13c", edgecolor="#8a6d0f", lw=1.5, zorder=8))
label(ax, 70, 1015, "IN: fill port", size=13.5, weight="semibold")
leader(ax, ct[0] + 6, 966, 66, 1008)
label(ax, 70, -30, "OUT: relief valves", size=13.5, weight="semibold")
leader(ax, cb[0] + 6, 34, 66, -22)
label(ax, W + 8, 500, "doorway\nnotch", size=12, color=TEXT2)

# zoomed dimensions box
dim_h(ax, rb[0][0], rb[1][0], -75, "70 mm rib pitch", size=12, above=False, off=10)
label(ax, 0, -150, "Frame 20 mm wide.  Ribs 5 mm wide.  Each rib is joined to the frame at one end",
      size=12.5)
label(ax, 0, -185, "and stops 15 mm short of the other side, alternating, so the gas has only one way through.",
      size=12.5)
label(ax, 0, -230, "Each half is ~945 x 500 mm, inside JLCPCB's 1020 x 600 mm limit for 2-layer boards.",
      size=12.5, color=TEXT2)

save(fig, "10-serpentine-spacer")
print("ok")
