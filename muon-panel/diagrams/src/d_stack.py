from style import *

fig = plt.figure(figsize=(13.4, 8.2))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 190)
ax.set_ylim(-12, 74)
ax.axis("off")

label(ax, 2, 70.5, "Cross-section of a unit", size=18, weight="semibold")
label(ax, 2, 66.2, "Through the service band and into the gas region (a stepped section). "
      "Thicknesses exaggerated ~10x; widths not to scale.", size=12, color=TEXT2)

X0, X1 = 4, 116
POT = "#e6def5"      # potting compound
POT_D = "#8f7fb8"

# table
T = -3.0                         # the unit stands on its screw heads
ax.plot([0, 120], [T, T], color=TEXT2, lw=1)
label(ax, 104, T - 3, "table", size=11, color=TEXT2)

# vertical scale: 1 mm = 3.5 units
Y_HV0, Y_HV1 = 1.0, 6.6          # HV board (1.6 mm)
Y_B1 = 13.6                      # sheet B top (2 mm)
Y_G1 = 20.6                      # gap / spacer top (2 mm)
Y_A1 = 27.6                      # sheet A top (2 mm)
Y_R1 = 33.2                      # readout board top (1.6 mm)

# pockets (x ranges): header pocket, then the potted HV pocket; then the frame
HP = (12, 22)
VP = (26, 50)
FRAME = (50, 62)


def span(y0, y1, fc, ec, cuts=(), z=2):
    """Draw a layer from X0 to X1, leaving the pocket cut-outs open."""
    xs = [X0]
    for a, b in cuts:
        xs += [a, b]
    xs.append(X1)
    for k in range(0, len(xs), 2):
        rect(ax, xs[k], y0, xs[k + 1] - xs[k], y1 - y0, fc, ec, lw=1, z=z)


# HV board, with the ground plane on its underside
rect(ax, X0, Y_HV0, X1 - X0, Y_HV1 - Y_HV0, FR4, FR4_D, lw=1, z=2)
rect(ax, 10, Y_HV0, X1 - 10, 0.8, GND, GND, lw=0.5, z=3)
# sheet B, spacer, sheet A: cut through at both pockets
span(Y_HV1, Y_B1, BAKE, BAKE_D, cuts=(HP, VP))
rect(ax, FRAME[1], Y_B1, X1 - FRAME[1], Y_G1 - Y_B1, GAS, GAS, lw=0, z=1)
span(Y_B1, Y_G1, FR4, FR4_D, cuts=(HP, VP, (FRAME[1], X1)))
for xa in (70, 110):                                              # ribs
    rect(ax, xa, Y_B1, 3, Y_G1 - Y_B1, FR4, FR4_D, lw=1, z=3)
for xa, xb in [(X0, HP[0]), (HP[1], VP[0]), (VP[1], FRAME[1]), (70, 73), (110, 113)]:
    for yy in (Y_B1 + 0.15, Y_G1 - 0.15):
        ax.plot([xa, xb], [yy, yy], color=GLUE, lw=3, zorder=4, solid_capstyle="butt")
span(Y_G1, Y_A1, BAKE, BAKE_D, cuts=(HP, VP))
# HV plane on the HV board's inner face, under the gas only, fed by a trace
# from the ladder's top that runs under the frame
rect(ax, FRAME[1] + 1, Y_HV1, X1 - FRAME[1] - 1, 0.9, HV, "#a32627", lw=0.6, z=4)
rect(ax, VP[1] - 3, Y_HV1, FRAME[1] + 1 - (VP[1] - 3), 0.45, HV, "#a32627", lw=0.4, z=4)
# readout board: pads (facing down) over the gas, ground pour under the band
rect(ax, X0, Y_A1, X1 - X0, Y_R1 - Y_A1, FR4, FR4_D, lw=1, z=2)
rect(ax, X0 + 2, Y_A1, FRAME[1] - X0 - 2, 0.8, GND, GND, lw=0.5, z=3)
x = FRAME[1] + 1.5
while x < X1 - 1:
    rect(ax, x, Y_A1, 3.2, 0.9, COPPER, COPPER_D, lw=0.6, z=3)
    x += 4

# the potted HV pocket, with the ladder's parts standing up from the HV board
rect(ax, VP[0], Y_HV1, VP[1] - VP[0], Y_A1 - Y_HV1, POT, POT_D, lw=1, z=2.5)
for k, (h, w) in enumerate([(5.5, 2.4), (3.0, 2.0), (6.5, 2.6), (2.6, 1.8), (2.6, 1.8), (2.6, 1.8), (2.6, 1.8)]):
    rect(ax, VP[0] + 1.5 + k * 3.3, Y_HV1, w, h, PART, PART, lw=0.4, z=3)

# the header pocket: female header on the HV board, long pins from the readout board
rect(ax, HP[0] + 1.5, Y_HV1, 7, 17.5, "#555b63", "#30353b", lw=0.8, z=3)             # 5 mm socket
for xp in (HP[0] + 3.5, HP[0] + 6.5):
    rect(ax, xp - 0.3, Y_A1 - 15.75, 0.6, (Y_R1 + 9.5) - (Y_A1 - 15.75), "#d4b13c", "#8a6d0f", lw=0.4, z=4)
rect(ax, HP[0] + 1.5, Y_R1, 7, 8.75, "#3a3f45", "#202428", lw=0.8, z=5)               # header body on top

# readout parts in the service band, and LEDs over the pads
for (xa, w, h) in [(25, 6, 2.6), (33, 4, 2.0), (39, 7, 3.0), (48, 4, 2.0)]:
    rect(ax, xa, Y_R1, w, h, PART, PART, lw=0.5, z=3)
for xl in (66, 80, 108):
    rect(ax, xl, Y_R1, 2, 1.0, "#7a1f1f", "#4a1010", lw=0.4, z=3)
ax.add_patch(Circle((95, Y_R1 + 0.6), 3.0, facecolor="#ff5a4f", edgecolor="none", alpha=0.25, zorder=3))
rect(ax, 94, Y_R1, 2, 1.0, "#ff3b30", "#b3261e", lw=0.4, z=4)

# break line on the right
xs = [X1, X1 + 1.5, X1 - 1.5, X1 + 1.5, X1 - 1.5, X1 + 1.5, X1]
ys = [Y_HV0 + (Y_R1 - Y_HV0) * t for t in [0, .17, .34, .5, .67, .84, 1]]
ax.fill_betweenx(ys, xs, [X1 + 4] * len(xs), color="white", zorder=6)
ax.plot(xs, ys, color=TEXT2, lw=1, zorder=7)

# nylon screw through every layer: head under the HV board, nut on the readout board
# (heights above and below the stack drawn at the parts' scale, like the header)
NYL, NYL_D = "#f3f1ea", "#6c6a62"
rect(ax, 6.2, Y_HV0, 1.6, Y_R1 + 11.2 - Y_HV0, NYL, NYL_D, lw=1, z=6)   # shank, end ~6.5 mm up
rect(ax, 4.4, T, 5.2, Y_HV0 - T, NYL, NYL_D, lw=1, z=6)                 # pan head, 2.4 mm
rect(ax, 4.4, Y_R1, 5.2, 3.8, NYL, NYL_D, lw=1, z=6.5)                   # nut, 2.2 mm

# muon and discharge
ax.plot([95, 95], [62, -9], color=VIOLET, lw=2, ls=(0, (6, 4)), zorder=8)
arrow(ax, 95, -5, 95, -10, color=VIOLET, lw=2, ms=16, z=8)
label(ax, 96.5, 60, "muon", size=13, color=VIOLET, weight="semibold")
ax.add_patch(Ellipse((95, (Y_B1 + Y_G1) / 2), 3.2, 6.6, facecolor="#ffd166", edgecolor=ORANGE, lw=1.4, zorder=8))

# labels on the right with leaders
LX = 124
labels = [
    (31.0, 38.0, "Readout board, 1.6 mm FR4; parts and LEDs on top"),
    (28.0, 33.4, "Diamond pads facing down, 0 V (signal pickup)"),
    (24.1, 27.4, "Bakelite sheet A, ~2 mm"),
    (17.1, 21.0, "Gas gap, 2 mm, R134a at +1.5 psi"),
    (10.1, 14.6, "Bakelite sheet B, ~2 mm"),
    (7.0, 8.6, "HV plane facing up, about +10.5 kV"),
    (3.8, 2.6, "HV board, 1.6 mm FR4"),
    (1.4, -6.4, "Ground plane: the unit's underside, 0 V"),
]
for yy, ty, txt in labels:
    ax.plot([X1 - 4, X1 + 5, LX - 1.5], [yy, ty, ty], color=TEXT2, lw=0.9, zorder=9)
    ax.plot([X1 - 4], [yy], marker="o", ms=3.5, color=TEXT2, zorder=9)
    label(ax, LX, ty, txt, size=12.5)

# callouts
label(ax, 17, 52.5, "2 × 5 header, 2.54 mm:\nplugs in as the board goes on", size=11.5, ha="center", color=TEXT2)
leader(ax, 17, Y_R1 + 9.6, 17, 49.4)
label(ax, 40, 46, "readout parts in\nthe service band", size=11.5, ha="center", color=TEXT2)
leader(ax, 42, Y_R1 + 3.0, 41, 43.2)
label(ax, 40, -8.6, "HV pocket filled with potting epoxy; the ladder\nstands on the HV board's inner face",
      size=11.5, ha="center", color=POT_D)
leader(ax, 38, 12, 38, -5.4)
label(ax, 56, 59.5, "trace from the ladder's top runs\nunder the frame to the HV plane", size=11.5,
      ha="center", color="#a32627")
leader(ax, 56, Y_HV1 + 0.2, 56, 56.4)
label(ax, 98, 42.5, "the LED above\nthe hit lights", size=11.5, color="#b3261e")
leader(ax, 96, Y_R1 + 1.2, 97.6, 41)
label(ax, 74.5, 17.1, "glued FR4 rib", size=11.5, color=TEXT2)
label(ax, 98, 17.1, "streamer", size=11.5, color=ORANGE, weight="semibold")
label(ax, 7, 47.4, "nylon M3\nscrew + nut", size=11.5, ha="center", color=TEXT2)
label(ax, 1, -8.6, "screw\nhead", size=11.5, color=TEXT2)

# legend
ax.plot([126, 131], [-10.0, -10.0], color=GLUE, lw=4, solid_capstyle="butt")
label(ax, 132.5, -10.0, "epoxy glue line", size=11.5, color=TEXT2)

save(fig, "08-stack-cross-section")

# ---------------- 14: two units stacked on posts ----------------
from matplotlib.patches import PathPatch, Polygon
from matplotlib.path import Path

ALU, ALU_D = "#c9ced4", "#6d757e"
NYL, NYL_D = "#f3f1ea", "#6c6a62"
fig = plt.figure(figsize=(14.0, 8.6))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 200)
ax.set_ylim(-17, 86)
ax.axis("off")
label(ax, 2, 82, "Stacking units", size=18, weight="semibold")
label(ax, 2, 77.5, "Two units on posts, seen from the right-hand side, front on the left. Heights not to scale.",
      size=12, color=TEXT2)


def X(ymm):                      # main view: distance from the front edge -> x
    return 12 + ymm * 0.19


U, FOOT, GAP = 3.0, 1.2, 30.0      # FOOT: the bottom unit stands on its screw heads
Z_LO = FOOT                      # lower unit's underside
Z_UP = Z_LO + U + GAP            # upper unit's underside
ax.plot([4, 108], [0, 0], color=TEXT2, lw=1)
label(ax, 103, -2.6, "table", size=11, color=TEXT2)


def unit(z):
    rect(ax, X(0), z, X(480) - X(0), U * 0.35, FR4, FR4_D, lw=0.8, z=3)                 # HV board
    rect(ax, X(0), z + U * 0.35, X(480) - X(0), U * 0.3, BAKE, BAKE_D, lw=0.6, z=3)      # sheets and spacer
    rect(ax, X(0), z + U * 0.65, X(480) - X(0), U * 0.35, FR4, FR4_D, lw=0.8, z=3)      # readout board
    for y in (28, 425):                                                                # gas ports, ~30 mm
        rect(ax, X(y) - 1.4, z + U, 2.8, 4.6, "#d4b13c", "#8a6d0f", lw=0.7, z=4)
        rect(ax, X(y) - 1.7, z + U + 4.6, 3.4, 1.4, "#2f6db5" if y < 100 else "#c0392b", "#333333", lw=0.6, z=4)
    rect(ax, X(0) - 0.4, z + U - 0.2, 1.4, 0.9, PART, PART, lw=0, z=4)                  # USB-C sockets


def post(y, z0, z1, wide):
    w = 2.6 if wide else 1.1
    rect(ax, X(y) - w / 2, z0, w, z1 - z0, ALU, ALU_D, lw=0.8, z=2)
    for k in range(1, 4 if z1 - z0 > 10 else 1):                                       # hex flats
        pass


def stud(y, z0, z1, wide):
    w = 1.3 if wide else 0.55
    rect(ax, X(y) - w / 2, z0, w, z1 - z0, NYL, NYL_D, lw=0.7, z=5)


for y, wide in ((7, False), (473, True)):
    w = 2.8 if wide else 1.4
    rect(ax, X(y) - w / 2, 0, w, Z_LO, NYL, NYL_D, lw=0.7, z=5)                       # the bottom unit's screw head
    post(y, Z_LO + U, Z_UP, wide)                           # between the units, on the screw's end
    stud(y, Z_LO, Z_LO + U + 1.5, wide)                     # the bottom unit's screw, up into the post
    stud(y, Z_UP - 2.2, Z_UP + U + 1.6, wide)               # the upper unit's stud, into its post and a nut
    w = 3.0 if wide else 1.5
    rect(ax, X(y) - w / 2, Z_UP + U, w, 1.1, NYL, NYL_D, lw=0.7, z=6)                   # nylon nut
unit(Z_LO)
unit(Z_UP)
# USB-C cable from the lower unit's OUT to the upper unit's IN
verts = [(X(0) - 0.4, Z_LO + U + 0.25), (2.0, Z_LO + U + 2), (2.0, Z_UP + U - 2), (X(0) - 0.4, Z_UP + U + 0.25)]
ax.add_patch(PathPatch(Path(verts, [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4]), fc="none", ec=PART,
                       lw=1.6, zorder=4))

dim_v(ax, 58, Z_LO + U, Z_UP, "posts ~35 to\n~490 mm long", size=12, color=TEXT, off=1.2)
label(ax, 18, 27, "M3 posts at the\ntwo front corners", size=12)
leader(ax, X(7) + 0.6, 26, 17.2, 27)
label(ax, 76, 31, "M8 posts at the\ntwo back corners", size=12)
leader(ax, X(473) - 1.3, 30, 96.5, 31)
label(ax, 20, 15.5, "gas ports, ~30 mm tall:\nthey set the shortest posts", size=12)
leader(ax, X(28) + 1.0, Z_LO + U + 5.2, 19.3, 15)
label(ax, 72, 51, "a nylon nut on each\nof the top unit's studs", size=12)
leader(ax, X(473) + 1.4, Z_UP + U + 0.6, 98, 49)
label(ax, 1, 56, "USB-C cable\nbetween them", size=12)
leader(ax, 4.7, 30, 4.4, 52.6)
label(ax, 22, -8.5, "the bottom unit keeps its four screws and stands on their heads;\n"
      "the posts screw onto the screw ends in place of the nuts", size=12)
leader(ax, X(7) + 0.7, 0.6, 21, -7.4)
leader(ax, X(473), 0.6, 92, -5.4)
label(ax, 20, 54, "the units above: the screws\nswapped for nylon studs", size=12)
leader(ax, X(7) + 0.3, Z_UP + U + 1.2, 19.3, 53)
label(ax, 2, -15.2, "Gas gap to gas gap: the post length + 9 mm, so ~4.5 to 50 cm.", size=12, color=TEXT2)

# ---- inset: a back corner, cut along its diagonal, to scale (x 2.2 per mm)
def XD(d):                       # distance from the corner along the diagonal -> x
    return 198 - d * 2.2


label(ax, 126, 72, "A back corner, cut along its diagonal (to scale)", size=12.5, weight="semibold")
LAY = [("HV board", 1.6, FR4, FR4_D), ("sheet B", 2.0, BAKE, BAKE_D), ("spacer", 2.0, FR4, FR4_D),
       ("sheet A", 2.0, BAKE, BAKE_D), ("readout board", 1.6, FR4, FR4_D)]
Z0 = 24.0
HOLE = (9.9 - 4.2, 9.9 + 4.2)                  # the M8 hole: centre 9.9 mm from the corner, 8.4 mm across
WALL = 9.9 + 4.2 + 13.3                        # where the HV plane and the gas begin
z = Z0
for name, t, fc, ec in LAY:
    h = t * 2.2
    for d0, d1 in ((0, HOLE[0]), (HOLE[1], 32)):
        rect(ax, XD(d1), z, XD(d0) - XD(d1), h, fc, ec, lw=0.6, z=3)
    if name == "spacer":
        rect(ax, XD(32), z, XD(WALL) - XD(32), h, GAS, GAS_D, lw=0.6, z=3.1)
    label(ax, XD(21.5), z + h / 2, name, size=9.5, color=TEXT, ha="center", z=4)
    if name == "HV board":
        ax.plot([XD(32), XD(WALL)], [z + h, z + h], color=HV, lw=2.4, solid_capstyle="butt", zorder=4)
    z += h
Z1 = z
PH = (9.9 - 7.0, 9.9 + 7.0)                    # the post's 13 mm hex, corner to corner on the diagonal
for z0, z1 in ((8.0, Z0), (Z1, Z1 + 15.0)):
    rect(ax, XD(PH[1]), z0, XD(PH[0]) - XD(PH[1]), z1 - z0, ALU, ALU_D, lw=0.9, z=2)
for zb in (8.0, Z1 + 15.0):                    # break lines
    xs = [XD(PH[1]) + k * (XD(PH[0]) - XD(PH[1])) / 6 for k in range(7)]
    ax.plot(xs, [zb + (0.8 if k % 2 else -0.8) for k in range(7)], color="white", lw=4, zorder=2.5)
    ax.plot(xs, [zb + (0.8 if k % 2 else -0.8) for k in range(7)], color=ALU_D, lw=0.9, zorder=2.6)
rect(ax, XD(9.9 + 4.0), 9.0, 8.0 * 2.2, Z1 + 13.0 - 9.0, NYL, NYL_D, lw=0.9, z=5)          # M8 stud
for k in range(17):                            # its thread
    zz = 10.0 + k * (Z1 + 11.0 - 10.0) / 16
    ax.plot([XD(9.9 + 4.0), XD(9.9 - 4.0)], [zz, zz + 0.9], color=NYL_D, lw=0.5, zorder=5.1)
label(ax, 126, 63, "aluminium M8 posts above and below\n(the bottom unit has its screw instead)", size=11.5)
leader(ax, XD(PH[1]) + 1.0, Z1 + 9, 150, 60.8)
label(ax, 126, -6.5, "HV plane (red) and gas stop 13 mm\nfrom the hole: rounded corners", size=11.5, color="#a32627")
leader(ax, XD(29.5), Z0 + 3.6, XD(29.5), -3.6)
label(ax, 183, -6.5, "nylon\nM8 stud", size=11.5, ha="center")
leader(ax, XD(9.9), 12, 183, -3.6)

save(fig, "14-stacking")
print("ok")
