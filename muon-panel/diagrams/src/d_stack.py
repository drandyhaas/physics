from style import *

fig = plt.figure(figsize=(12, 7.2))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 170)
ax.set_ylim(-6, 80)
ax.axis("off")

label(ax, 2, 76, "Cross-section of the detector stack", size=18, weight="semibold")
label(ax, 2, 71.5, "Edge region of one tile. Thicknesses exaggerated ~10x; widths not to scale.",
      size=12, color=TEXT2)

X0, X1 = 4, 116

# table
ax.plot([0, 120], [0, 0], color=TEXT2, lw=1)
label(ax, 104, -3, "table", size=11, color=TEXT2)

# layers (bottom -> top)
L = {}
def layer(name, y0, h, fc, ec, x0=X0, x1=X1):
    rect(ax, x0, y0, x1 - x0, h, fc, ec, lw=1, z=2)
    L[name] = (y0, y0 + h)

layer("ro", 10, 7.1, FR4, FR4_D)                                  # readout board
# diamond pads (segmented copper)
x = 20
while x < X1 - 1:
    rect(ax, x, 16, 3.2, 1.1, COPPER, COPPER_D, lw=0.6, z=3)
    x += 4
layer("ba", 17.1, 7, BAKE, BAKE_D)                              # bakelite A
# gas gap
rect(ax, X0, 24.1, X1 - X0, 7, GAS, GAS, lw=0, z=1)
L["gap"] = (24.1, 31.1)
# frame + ribs (FR4 spacer) with glue lines
for (xa, w) in [(X0, 14), (46, 3), (78, 3), (108, 3)]:
    rect(ax, xa, 24.1, w, 7, FR4, FR4_D, lw=1, z=3)
    ax.plot([xa, xa + w], [24.25, 24.25], color=GLUE, lw=3, zorder=4, solid_capstyle="butt")
    ax.plot([xa, xa + w], [30.95, 30.95], color=GLUE, lw=3, zorder=4, solid_capstyle="butt")
layer("bb", 31.1, 7, BAKE, BAKE_D)                              # bakelite B
# HV plane (pulled back from edge and around port)
rect(ax, 36, 38.1, X1 - 36, 1.1, HV, "#a32627", lw=0.6, z=3)
layer("hv", 38.1, 7.1, FR4, FR4_D)                                # HV board
# ground plane on outer face (pulled back further)
rect(ax, 42, 45.2, X1 - 42, 0.9, GND, GND, lw=0.5, z=3)

# break line on the right
for yy0, yy1 in [(10, 46.1)]:
    xs = [X1, X1 + 1.5, X1 - 1.5, X1 + 1.5, X1 - 1.5, X1 + 1.5, X1]
    ys = [yy0 + (yy1 - yy0) * t for t in [0, .17, .34, .5, .67, .84, 1]]
    ax.fill_betweenx(ys, xs, [X1 + 4] * len(xs), color="white", zorder=6)
    ax.plot(xs, ys, color=TEXT2, lw=1, zorder=7)

# components under the readout board (electronics band)
for (xa, w, h) in [(24, 5, 2.6), (32, 3, 2.0), (38, 6, 3.0), (47, 3, 2.0)]:
    rect(ax, xa, 10 - h, w, h, PART, PART, lw=0.5, z=3)

# rail (U-channel) with alignment pin
rail_fc, rail_ec = RAIL, RAIL_D
rect(ax, 1, 3, 3, 46, rail_fc, rail_ec, lw=1, z=5)          # wall
rect(ax, 1, 3, 17, 7, rail_fc, rail_ec, lw=1, z=5)          # bottom flange (foot)
rect(ax, 1, 46.1, 17, 4, rail_fc, rail_ec, lw=1, z=5)       # top flange
rect(ax, 15, 0, 3, 3, rail_fc, rail_ec, lw=1, z=5)          # foot
rect(ax, 1, 0, 3, 3, rail_fc, rail_ec, lw=1, z=5)
rect(ax, 8.6, 6, 1.8, 42, "#e9ecef", "#6c757d", lw=1, z=6)  # pin

# fill port glued on the HV board; a 0.7 mm via through the board is the flow
# limiter; an epoxy ring seals the board to sheet B around the hole below it
rect(ax, 25.5, 31.1, 3, 7.0, "white", "#888", lw=0.8, z=4)       # hole in sheet B
for xa, xb in ((21.5, 25.5), (28.5, 32.5)):                       # epoxy seal ring
    ax.plot([xa, xb], [38.25, 38.25], color=GLUE, lw=3, zorder=5, solid_capstyle="butt")
rect(ax, 26.2, 38.1, 1.6, 7.1, "white", "none", lw=0, z=4)        # via bore
for xv in (25.9, 27.8):                                            # via plating
    rect(ax, xv, 38.1, 0.3, 7.1, COPPER, COPPER_D, lw=0.4, z=5)
rect(ax, 25.6, 44.85, 2.8, 0.35, COPPER, COPPER_D, lw=0.3, z=5)    # top pad
rect(ax, 25.6, 38.1, 2.8, 0.35, COPPER, COPPER_D, lw=0.3, z=5)     # bottom pad (isolated)
# the port's base is hollow: glue on the rim only; the via and the pressure
# sensor sit inside it
for xa, xb in ((23.0, 25.0), (30.6, 32.6)):
    ax.plot([xa, xb], [45.35, 45.35], color=GLUE, lw=3, zorder=5, solid_capstyle="butt")
rect(ax, 23.0, 45.5, 2.0, 2.2, "#c9a227", "#8a6d0f", lw=1, z=6)   # flange, left
rect(ax, 30.6, 45.5, 2.0, 2.2, "#c9a227", "#8a6d0f", lw=1, z=6)   # flange, right
rect(ax, 24.2, 47.7, 0.8, 9, "#d4b13c", "#8a6d0f", lw=1, z=6)     # wall, left
rect(ax, 30.6, 47.7, 0.8, 9, "#d4b13c", "#8a6d0f", lw=1, z=6)     # wall, right
rect(ax, 23.6, 56.7, 8.4, 2.6, "#b8962a", "#8a6d0f", lw=1, z=6)   # top with valve core
rect(ax, 28.7, 45.2, 1.5, 0.9, "#2b2d42", "#11121c", lw=0.6, z=6) # pressure sensor
arrow(ax, 27, 52, 27, 30.2, color=BLUE, lw=1.3, ms=11, z=4.5)

# muon and discharge
ax.plot([94, 94], [68, -2], color=VIOLET, lw=2, ls=(0, (6, 4)), zorder=8)
arrow(ax, 94, 8, 94, -3, color=VIOLET, lw=2, ms=16, z=8)
label(ax, 95.5, 65.5, "muon", size=13, color=VIOLET, weight="semibold")
sp = Ellipse((94, 27.6), 3.2, 6.6, facecolor="#ffd166", edgecolor=ORANGE, lw=1.4, zorder=8)
ax.add_patch(sp)

# labels on the right with leaders
LX = 124
labels = [
    (45.6, 48.5, "Ground plane, 0 V (safe to touch)"),
    (41.8, 44.2, "HV board, 1.6 mm FR4"),
    (38.6, 39.9, "HV plane, about +10.5 kV"),
    (34.6, 34.6, "Bakelite sheet B, ~2 mm"),
    (27.6, 27.6, "Gas gap, 2 mm, R134a at +1.5 psi"),
    (20.6, 20.6, "Bakelite sheet A, ~2 mm"),
    (16.55, 15.9, "Diamond pads, 0 V (signal pickup)"),
    (12.5, 11.4, "Readout board, 1.6 mm FR4"),
]
for yy, ty, txt in labels:
    ax.plot([X1 - 4, X1 + 5, LX - 1.5], [yy, ty, ty], color=TEXT2, lw=0.9, zorder=9)
    ax.plot([X1 - 4], [yy], marker="o", ms=3.5, color=TEXT2, zorder=9)
    label(ax, LX, ty, txt, size=12.5)

# callouts on the left part
label(ax, 27.8, 62.2, "fill port, glued on the HV board by its rim", size=12, ha="center")
leader(ax, 27.8, 59.3, 27.8, 61)
label(ax, 34.5, 57.0, "pressure sensor inside\nthe port's hollow base", size=11.5, color=TEXT2)
leader(ax, 29.6, 46.2, 34.0, 56.4)
label(ax, 34.5, 49.8, "0.7 mm via = flow limiter;\nepoxy ring seals it to sheet B", size=11.5, color=TEXT2)
leader(ax, 27.9, 42.5, 34.0, 49.2)
label(ax, 9.5, 54, "alignment\npin", size=11.5, ha="center", color=TEXT2)
label(ax, 20, -3.6, "edge rail (keyed, holds the stack)", size=11.5, color=TEXT2)
leader(ax, 17, 1.5, 19.6, -3.0)
label(ax, 40, 3.2, "electronics on the underside", size=11.5, color=TEXT2)
leader(ax, 41, 6.5, 41, 4.6)
label(ax, 55.6, 27.6, "glued FR4 rib", size=11.5, color=TEXT2)
leader(ax, 48.4, 27.6, 54.8, 27.6)
label(ax, 96.6, 27.6, "streamer", size=11.5, color=ORANGE, weight="semibold")
label(ax, 53, 62.0, "HV plane and ground plane\nstop well short of edges and ports", size=11.5, color=TEXT2)

# legend: glue swatch
ax.plot([126, 131], [2.5, 2.5], color=GLUE, lw=4, solid_capstyle="butt")
label(ax, 132.5, 2.5, "epoxy glue line", size=11.5, color=TEXT2)

save(fig, "08-stack-cross-section")
print("ok")
