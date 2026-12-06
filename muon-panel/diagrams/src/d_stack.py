from style import *

fig = plt.figure(figsize=(13.4, 7.9))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 190)
ax.set_ylim(-9, 74)
ax.axis("off")

label(ax, 2, 70.5, "Cross-section of a unit", size=18, weight="semibold")
label(ax, 2, 66.2, "Through the service band and into the gas region (a stepped section). "
      "Thicknesses exaggerated ~10x; widths not to scale.", size=12, color=TEXT2)

X0, X1 = 4, 116
POT = "#e6def5"      # potting compound
POT_D = "#8f7fb8"

# table
ax.plot([0, 120], [0, 0], color=TEXT2, lw=1)
label(ax, 104, -3, "table", size=11, color=TEXT2)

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

# rail (U-channel) with alignment pin
rect(ax, 1, 0, 3, 40, RAIL, RAIL_D, lw=1, z=5)            # wall
rect(ax, 1, 0, 9, 1.0, RAIL, RAIL_D, lw=1, z=5)           # thin bottom flange
rect(ax, 1, Y_R1, 9, 6.8, RAIL, RAIL_D, lw=1, z=5)        # top flange, stands proud
rect(ax, 6.2, 0.4, 1.6, Y_R1 + 5.5, "#e9ecef", "#6c757d", lw=1, z=6)

# muon and discharge
ax.plot([95, 95], [62, -6], color=VIOLET, lw=2, ls=(0, (6, 4)), zorder=8)
arrow(ax, 95, -2, 95, -7, color=VIOLET, lw=2, ms=16, z=8)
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
    (1.4, -3.4, "Ground plane: the unit's underside, 0 V"),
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
label(ax, 38, -5.8, "HV pocket filled with potting epoxy; the ladder\nstands on the HV board's inner face",
      size=11.5, ha="center", color=POT_D)
leader(ax, 38, 12, 38, -2.6)
label(ax, 56, 59.5, "trace from the ladder's top runs\nunder the frame to the HV plane", size=11.5,
      ha="center", color="#a32627")
leader(ax, 56, Y_HV1 + 0.2, 56, 56.4)
label(ax, 98, 42.5, "the LED above\nthe hit lights", size=11.5, color="#b3261e")
leader(ax, 96, Y_R1 + 1.2, 97.6, 41)
label(ax, 74.5, 17.1, "glued FR4 rib", size=11.5, color=TEXT2)
label(ax, 98, 17.1, "streamer", size=11.5, color=ORANGE, weight="semibold")
label(ax, 8, 46, "alignment\npin", size=11.5, ha="center", color=TEXT2)
leader(ax, 7, Y_R1 + 5.5, 7.6, 43.4)
label(ax, 1, -5.8, "edge rail", size=11.5, color=TEXT2)

# legend
ax.plot([126, 131], [-7.0, -7.0], color=GLUE, lw=4, solid_capstyle="butt")
label(ax, 132.5, -7.0, "epoxy glue line", size=11.5, color=TEXT2)

save(fig, "08-stack-cross-section")
print("ok")
