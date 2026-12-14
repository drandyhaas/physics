from style import *
import numpy as np

LV = "#2f6db5"   # low-voltage links
HVC = HV

# =============== 07: system block diagram (mirrors the physical stack) ===============
fig = plt.figure(figsize=(13.6, 8.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 136)
ax.set_ylim(14, 98)
ax.axis("off")
label(ax, 2, 95, "System overview: one unit", size=18, weight="semibold")
label(ax, 2, 91, "Drawn in stack order: readout board on top, the gas gap, the HV board underneath.",
      size=12.5, color=TEXT2)

# readout board (top)
box(ax, 3, 60, 88, 15, "Readout board (top, parts facing up)",
    "43 channels: pads → LM339 comparators → 74LV165As → RP2040\n"
    "ESP32-C3 Wi-Fi  ·  room pressure sensor  ·  USB-C in + out, 5.2 V and 12 V boosts  ·  462-LED hit grid",
    fc="#eef5e6", ec="#8fb06a", tsize=13.5, ssize=11.5)
# gas gap band (the service band, where the header passes, is outside it)
rect(ax, 3, 50, 70, 6, GAS, GAS_D, lw=1, z=7)
label(ax, 38, 53, "one sealed gas gap between bakelite sheets A and B  (R134a, +1.5 psi)", size=12,
      ha="center", z=8)
rect(ax, 75, 50, 16, 6, "#f1f1f1", "#b9b9b9", lw=1, z=7)
label(ax, 80.8, 53, "service\nband", size=10, ha="center", color=TEXT2, z=8)
# HV board (bottom)
box(ax, 3, 31, 88, 15, "HV board (bottom, grounded face down)",
    "in a potted pocket: buck, oscillator, 1:100 transformer, 14-stage ladder → HV plane\n"
    "over-voltage comparator  ·  LPS22HH gap pressure sensor (in the gas)",
    fc="#fdecec", ec="#d98c8c", tsize=13.5, ssize=11.5)
# the header between the boards, through the service band
for x in (87, 89):
    ax.plot([x, x], [46, 60], color=LV, lw=2.4, zorder=8)
label(ax, 95, 53, "2 × 5 pin header, 2.54 mm\n12 V, 3.3 V, GND, GATE, HV_EN,\nV_MON, I_MON, SDA, SCL",
      size=11.5, color=LV)
ax.annotate("", xy=(89.6, 53), xytext=(94.4, 53), arrowprops=dict(arrowstyle="-", color=LV, lw=1),
            zorder=8)
# outside world
box(ax, 98, 79, 34, 10, "USB-C in, 5 V", "charger, power bank, computer,\nor the unit before in a chain",
    tsize=12.5, ssize=11)
arrow(ax, 98, 84, 91.4, 72.5, color=LV, lw=2.2, ms=14)
box(ax, 98, 64, 34, 10, "Phone or computer", "dashboard, merged hits, data stream", tsize=12.5, ssize=11)
ax.annotate("", xy=(97.6, 68), xytext=(91.4, 66.5), arrowprops=dict(arrowstyle="-|>", color=VIOLET, lw=1.6,
            ls=(0, (4, 3)), mutation_scale=14), zorder=6)
label(ax, 93, 62.5, "Wi-Fi", size=11, color=VIOLET, weight="semibold")
box(ax, 24, 80, 46, 8, "Other units", "ESP-NOW hit lists + shared Wi-Fi clock → coincidences",
    tsize=12, ssize=10.5)
# the chain: USB-C out to the next unit, round the header's label
box(ax, 98, 32, 34, 12, "Next unit in a chain", "USB-C out: 5.2 V, and on D+/D-\nan RS-485 link: clock + hits",
    tsize=12.5, ssize=11)
ax.plot([91.4, 134.2, 134.2], [59, 59, 38], color=LV, lw=2.2, zorder=6, solid_joinstyle="miter")
arrow(ax, 134.2, 38, 132.5, 38, color=LV, lw=2.2, ms=14)
ax.annotate("", xy=(47, 75.4), xytext=(47, 79.8), arrowprops=dict(arrowstyle="<|-|>", color=VIOLET, lw=1.6,
            ls=(0, (4, 3)), mutation_scale=12), zorder=6)
# legend
ax.plot([4, 12], [24, 24], color=LV, lw=2.2)
label(ax, 13.5, 24, "low-voltage power and data", size=11.5)
ax.plot([4, 12], [19.5, 19.5], color=VIOLET, lw=1.6, ls=(0, (4, 3)))
label(ax, 13.5, 19.5, "wireless", size=11.5)
label(ax, 50, 22, "High voltage exists only inside the HV board's potted pocket\nand on its plane, "
      "under the gas gap. Nothing outside the stack is above 12 V.", size=11.5, color=HVC)

save(fig, "07-system-overview")

# =============== 10: signal chain ===============
fig = plt.figure(figsize=(13, 5.7))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 130)
ax.set_ylim(1, 58)
ax.axis("off")
label(ax, 2, 55, "From discharge to dot on the screen", size=18, weight="semibold")
row1 = [("Pad", "induced pulse,\n~0.1–1 V"), ("Clamp", "100 kΩ bleed,\n1 kΩ + BAV99"),
        ("Comparator", "¼ LM339 vs\nshared threshold"), ("Shift registers", "6 × 74LV165A,\nsnapshot every 6 µs")]
row2 = [("RP2040", "which X and Y fired;\nlights the LED grid"), ("ESP32-C3", "same board: dashboard,\nself-test, health"),
        ("Wi-Fi", "dashboard served\nby the unit"), ("Phone or laptop", "live hit map,\nrates, logs")]
bw, bh = 26, 14
xs1 = [3 + i * 32 for i in range(4)]
for i, ((t, s_), x) in enumerate(zip(row1, xs1)):
    fc, ec = ("#eef5e6", "#8fb06a") if i < 3 else ("#eaf2fc", "#7aa7d9")
    box(ax, x, 32, bw, bh, t, s_, fc=fc, ec=ec)
for i in range(3):
    arrow(ax, xs1[i] + bw + 0.4, 39, xs1[i + 1] - 0.4, 39, color=TEXT2, lw=1.8)
xs2 = [99 - i * 32 for i in range(4)]
for (t, s_), x in zip(row2, xs2):
    box(ax, x, 6, bw, bh, t, s_, fc="#eaf2fc", ec="#7aa7d9")
ax.add_patch(FancyArrowPatch((xs1[3] + bw / 2, 31.6), (xs2[0] + bw / 2, 20.4), arrowstyle="-|>",
             mutation_scale=14, color=TEXT2, lw=1.8, zorder=8))
for i in range(3):
    arrow(ax, xs2[i] - 0.4, 13, xs2[i + 1] + bw + 0.4, 13, color=TEXT2, lw=1.8)
label(ax, 3, 49.5, "Analog front end: one per channel (43 per unit)", size=12, color=FR4_D, weight="semibold")
label(ax, 3, 24.5, "Digital: one of each per unit", size=12, color="#2f6db5", weight="semibold")
save(fig, "04-signal-chain")

# =============== 11: gas fill path ===============
fig = plt.figure(figsize=(13, 7.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 130)
ax.set_ylim(-10, 64)
ax.axis("off")
label(ax, 2, 61, "Filling: like pumping up a basketball", size=18, weight="semibold")
label(ax, 2, 57, "Vent open while the gas sweeps the air out; then vent closed, and taps set the pressure.", size=12.5, color=TEXT2)

# can
rect(ax, 5, 10, 13, 26, "#e8eef5", "#5d6670", lw=1.4, z=3)
ax.add_patch(Ellipse((11.5, 36), 13, 3, facecolor="#d5dde6", edgecolor="#5d6670", lw=1.4, zorder=4))
rect(ax, 9.5, 37, 4, 3, "#9aa3ad", "#5d6670", z=4)
label(ax, 11.5, 23, "R134a\n12 oz\ncan", size=12.5, ha="center", weight="semibold", z=6)
label(ax, 11.5, 6, "~5–7 bar inside\n(adult holds it)", size=11.5, ha="center", color=TEXT2)
# hose with trigger
xs = np.linspace(11.5, 31, 50)
ys = 41 + 5 * np.sin((xs - 11.5) / 19.5 * np.pi)
ax.plot(xs, ys, color="#333", lw=4, zorder=3, solid_capstyle="round")
rect(ax, 29, 38, 6, 6, "#444", "#222", z=4)
label(ax, 21, 51, "hose with trigger\nand click-on coupler", size=11.5, ha="center", color=TEXT2)
# module (gap) schematic
rect(ax, 40, 18, 62, 22, GAS, GAS_D, lw=1.2, z=1)
for i in range(7):
    x = 46 + i * 8
    if i % 2 == 0:
        rect(ax, x, 21, 1.2, 19, FR4, FR4_D, lw=0.6, z=2)
    else:
        rect(ax, x, 18, 1.2, 19, FR4, FR4_D, lw=0.6, z=2)
pts = [(42.5, 37)]
for i in range(7):
    x = 46 + i * 8
    yy = 19.5 if i % 2 == 0 else 38.5
    pts += [(x - 3.4, pts[-1][1]), (x - 3.4, yy), (x + 4.6, yy)]
pts += [(99.5, pts[-1][1]), (99.5, 37)]
px, py = zip(*pts)
ax.plot(px, py, color=BLUE, lw=1.8, zorder=4)
label(ax, 71, 14.5, "gas gap: serpentine path (~0.34 L per unit)", size=12, ha="center", color=TEXT2)
# fill port + limiter
rect(ax, 40.8, 40, 3.4, 6, "#d4b13c", "#8a6d0f", z=5)
ax.plot([35, 40.8], [41, 43], color="#333", lw=3, zorder=3)
label(ax, 42.5, 49, "fill port\n(self-sealing)", size=11.5, ha="center")
ax.add_patch(Polygon([(41.3, 37.6), (43.7, 37.6), (42.9, 36.5), (43.7, 35.4), (41.3, 35.4), (42.1, 36.5)],
             facecolor="#555", edgecolor="#222", zorder=6))
label(ax, 36.5, 30.5, "flow\nlimiter", size=11.5, ha="right")
leader(ax, 41, 36.5, 37, 31.5)
# vent port + vent coupler (open only while filling)
rect(ax, 98.1, 40, 2.8, 5, "#e46a6a", "#a32627", z=5)
rect(ax, 97.4, 45, 4.2, 4, "#c9ccd1", "#5d6670", z=5)
for j in range(3):
    arrow(ax, 99.5, 49.5 + j * 2.0, 99.5 + (j - 1) * 1.2, 51.3 + j * 2.0, color=BLUE, lw=1.2, ms=8)
label(ax, 104.5, 43, "vent port + vent coupler\n(open only while filling)", size=11.5)
label(ax, 104.5, 51.5, "air, then gas,\nhisses out", size=11.5, color=BLUE)
label(ax, 71, 43.8, "then sealed at ~1.5 psi above room pressure", size=12, ha="center", color=TEXT)
# steps
steps = ["1  USB-C in; vent coupler on, knob down.", "2  Hose on the fill port; hold ~½ min.",
         "3  Vent coupler off. Tap to green.", "4  Unclick; wait for the scan."]
for i, t in enumerate(steps):
    label(ax, 40 + (i % 2) * 44, 4 - (i // 2) * 6.2, t, size=12.5)
save(fig, "05-gas-fill")

# =============== 13: exploded assembly ===============
POT, POT_D = "#e6def5", "#8f7fb8"
fig = plt.figure(figsize=(12.5, 14.6))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-8, 128)
ax.set_ylim(-10, 147)
ax.axis("off")
label(ax, -6, 144, "Assembly order (bottom to top)", size=18, weight="semibold")
label(ax, -6, 139.5, "Exploded view of one unit. Every layer drops over the same four screws. "
      "Service band at the front (drawn wider than it is).", size=12.5, color=TEXT2)

def slab(y, fc, ec, w=62, d=32, x=4, h=1.6, alpha=1.0, z=2):
    dx, dy = d * 0.55, d * 0.32
    top = [(x, y + h), (x + w, y + h), (x + w + dx, y + h + dy), (x + dx, y + h + dy)]
    front = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    side = [(x + w, y), (x + w + dx, y + dy), (x + w + dx, y + h + dy), (x + w, y + h)]
    ax.add_patch(Polygon(front, facecolor=ec, edgecolor=ec, lw=0.8, zorder=z, alpha=alpha))
    ax.add_patch(Polygon(side, facecolor=ec, edgecolor=ec, lw=0.8, zorder=z, alpha=alpha))
    ax.add_patch(Polygon(top, facecolor=fc, edgecolor=ec, lw=1, zorder=z + 0.1, alpha=alpha))
    return (x, y + h, w, dx, dy)

# real mm -> slab coordinates; the 60 mm front strip (band + frame) is stretched so it shows
def U(xmm):
    return xmm / 450
def V(ymm):
    return ymm * 0.005 if ymm <= 60 else 0.30 + (ymm - 60) * 0.70 / 420

def P(b, xmm, ymm):
    x, yt, w, dx, dy = b
    u, v = U(xmm), V(ymm)
    return (x + u * w + v * dx, yt + v * dy)

def quad(b, x0, x1, y0, y1, fc, ec, z, lw=0.7, **kw):
    pts = [P(b, x0, y0), P(b, x1, y0), P(b, x1, y1), P(b, x0, y1)]
    ax.add_patch(Polygon(pts, facecolor=fc, edgecolor=ec, lw=lw, zorder=z, **kw))

def hole(b, xmm, ymm, r=1.3, fc="white", ec=BAKE_D, z=4):
    px_, py_ = P(b, xmm, ymm)
    ax.add_patch(Ellipse((px_, py_), 2 * r, 0.9 * r, facecolor=fc, edgecolor=ec, lw=0.8, zorder=z))
    return px_, py_

HVP = (115, 415, 7, 41)       # HV pocket, x0 x1 y0 y1 (mm): kicad/gen/geometry.py
HDP = (88, 110, 8, 36)        # header pocket
FILLP, SENSP = (40, 28), (40, 38)
VENTP = (425, 28)

def screw(b, xmm, ymm, h, z=3.8, nut=False):
    """A nylon M3 screw standing up from slab b's top face, optionally with its nut."""
    px_, py_ = P(b, xmm, ymm)
    ax.plot([px_, px_], [py_, py_ + h], color="#8a8578", lw=4.2, zorder=z, solid_capstyle="butt")
    ax.plot([px_, px_], [py_, py_ + h], color="#f3f1ea", lw=2.6, zorder=z + 0.01, solid_capstyle="butt")
    if nut:
        rect(ax, px_ - 1.1, py_, 2.2, 1.1, "#f3f1ea", "#8a8578", lw=0.8, z=z + 0.02)
    return px_, py_

SCREWS = [(7, 30), (443, 7), (7, 473), (443, 473)]   # kicad/gen/geometry.py HOLES: M3 in every corner

def pockets(b, pot=False, z=4):
    quad(b, *HVP, POT if pot else "white", POT_D if pot else "#888888", z, lw=0.9)
    quad(b, *HDP, "white", "#888888", z, lw=0.9)

steps = []
# 1-2: the HV board (parts up) on the table, standing on the screws pushed up through it; the sensor's ring
y = 4
b = slab(y, "#e7f0dc", FR4_D, h=0.9)
quad(b, 4, 446, 4, 476, "#e7f0dc", FR4_D, 3, lw=0.9)
quad(b, 20, 430, 62, 462, HV_L, HV, 3.2, lw=0.8)                  # HV plane
quad(b, *HVP, POT, POT_D, 3.3, lw=0.8)                             # where the HV parts sit
for i in range(9):
    xm = 128 + i * 28
    quad(b, xm, xm + 12, 16 if i % 2 else 26, (16 if i % 2 else 26) + 8, PART, PART, 3.5, lw=0.4)
quad(b, 92, 106, 14, 30, PART, PART, 3.5, lw=0.4)                  # header socket
sx, sy = P(b, *SENSP)
rect(ax, sx - 0.7, sy - 0.25, 1.4, 0.6, PART, PART, z=3.6)          # pressure sensor
ax.add_patch(Ellipse((sx, sy), 4.6, 1.9, facecolor="none", edgecolor=GLUE, lw=2.6, zorder=3.7))
for xs_, ys_ in SCREWS:
    screw(b, xs_, ys_, 4.5)
label(ax, 12, y - 4.5, "the 4 nylon screws come up through the HV board, which stands on their heads", size=11, color=TEXT2)
steps.append((7, "1", "Screws up through the HV board; lay it on the table, parts up"))
gl = [P(b, 113, 43), P(b, 113, 5), P(b, 417, 5), P(b, 417, 43)]     # bead in front of the HV pocket
ax.plot([q[0] for q in gl], [q[1] for q in gl], color=GLUE, lw=2.2, zorder=3.7, solid_capstyle="round")
steps.append((16, "2", "Epoxy ring round the sensor; a bead along the HV pocket's front"))

# 3: sheet B, sensor hole + pocket cut-outs
y = 22
b = slab(y, BAKE, BAKE_D, h=1.4)
hole(b, *SENSP)
pockets(b)
steps.append((28, "3", "Bakelite sheet B"))

# 4: spacer with glue
y = 39
b = slab(y, "#f3e6d8", FR4_D, h=1.2)
quad(b, 0, 450, 0, 60, FR4, FR4_D, 3, lw=0.6)          # solid front strip
quad(b, 0, 450, 465, 480, FR4, FR4_D, 3, lw=0.6)       # back frame
quad(b, 0, 15, 0, 480, FR4, FR4_D, 3, lw=0.6)
quad(b, 435, 450, 0, 480, FR4, FR4_D, 3, lw=0.6)
quad(b, 34, 46, 22, 62, "#f3e6d8", FR4_D, 3.2, lw=0.5)  # side channel to fill hole + sensor
quad(b, 419, 431, 22, 62, "#f3e6d8", FR4_D, 3.2, lw=0.5)  # side channel to the vent hole
pockets(b)
for k in range(7):
    xr = 60 + 55 * k
    y0, y1 = (60, 450) if k % 2 == 0 else (75, 465)
    quad(b, xr - 2.5, xr + 2.5, y0, y1, FR4, FR4_D, 3.4, lw=0.5)
    p0, p1 = P(b, xr, y0 + 6), P(b, xr, y1 - 6)
    ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=GLUE, lw=1.5, zorder=4)
for (x0, y0_, x1, y1_) in [(8, 472, 442, 472), (8, 66, 442, 66), (8, 8, 8, 472), (442, 8, 442, 472)]:
    p0, p1 = P(b, x0, y0_), P(b, x1, y1_)
    ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=GLUE, lw=1.5, zorder=4)
steps.append((45, "4", "Serpentine spacer, printed side up, epoxy rolled on both faces"))

# 5: sheet A with fill and vent holes, pocket cut-outs; 6: epoxy rings round both
y = 56
bA = slab(y, BAKE, BAKE_D, h=1.4)
hole(bA, *FILLP)
hole(bA, *VENTP)
pockets(bA, pot=True)
for hp in (FILLP, VENTP):
    fx, fy = P(bA, *hp)
    ax.add_patch(Ellipse((fx, fy), 4.6, 1.9, facecolor="none", edgecolor=GLUE, lw=2.6, zorder=5))
steps.append((61, "5", "Bakelite sheet A"))

# 6: the pocket already shown potted (lavender)
cx, cy = P(bA, 250, 24)
label(ax, cx + 6, 73.5, "potting fills the HV pocket;\nthe header pocket stays unpotted",
      size=11, color=POT_D, ha="center")
leader(ax, cx, cy + 0.3, cx + 1, 71.4)
steps.append((70, "6", "Fill the HV pocket with potting epoxy; let it stand, pop the bubbles"))
steps.append((79, "7", "Epoxy rings round the fill hole and the vent hole"))

# 8: readout board, parts and LEDs up; header pins hang down into the header pocket
y = 84
b = slab(y, "#e7f0dc", FR4_D, h=1.4)
for i in range(22):
    for j in range(21):
        px_, py_ = P(b, 25.5 + i * 19, 71.5 + j * 19)
        lit = (i, j) in {(5, 12), (6, 12), (14, 4), (15, 16), (15, 17), (3, 7)}
        ax.add_patch(Circle((px_, py_), 0.42 if lit else 0.2, facecolor="#ff3b30" if lit else "#8a1c1c",
                            edgecolor="none", zorder=4))
for (x0, x1, y0, y1) in [(140, 175, 14, 34), (200, 230, 16, 32), (250, 300, 12, 36), (320, 360, 16, 30)]:
    quad(b, x0, x1, y0, y1, PART, PART, 4, lw=0.4)
for i in range(6):
    quad(b, 30 + 60 * i, 44 + 60 * i, 46, 54, PART, PART, 4, lw=0.3)   # 74HC595 row (stylised)
quad(b, 92, 106, 14, 30, PART, PART, 4, lw=0.4)                        # header body on top
hx, hy = P(b, 99, 22)
for dxp in (-0.7, 0.0, 0.7):
    ax.plot([hx + dxp, hx + dxp], [y - 0.2, y - 3.2], color="#b8962a", lw=1.3, zorder=1.9)
label(ax, hx + 2, y - 4.6, "header pins", size=10.5, color=TEXT2)
steps.append((89, "8", "Readout board, parts up; the header plugs itself in"))

# 9: fill port over its via and vent port over the vent hole, glued on the readout board
for pp, fc, ec, cap in ((FILLP, "#d4b13c", "#8a6d0f", "#2f6db5"), (VENTP, "#d4b13c", "#8a6d0f", "#c0392b")):
    px_, py_ = P(b, *pp)
    ax.add_patch(Circle((px_, py_), 0.35, facecolor="white", edgecolor=COPPER_D, lw=0.8, zorder=5))
    rect(ax, px_ - 1, py_ + 0.2, 2, 5, fc, ec, z=6)
    rect(ax, px_ - 1.3, py_ + 5.2, 2.6, 1.2, cap, ec, z=6)
steps.append((98, "9", "Glue on the fill port (blue cap) and the vent port (red cap)"))

# 10: a nut on each screw, then a towel, a flat board and books on the LED area, behind the ports
for xs_, ys_ in SCREWS:
    screw(b, xs_, ys_, 3.2, z=5, nut=True)
label(ax, 24, 103, "a nylon nut on each screw", size=11, color=TEXT2)
y = 102
slab(y + 8.2, "#e8d9b5", "#9b8456", w=48, d=22, x=11.5, h=0.9, z=3)
for k, (bx, bwid, col) in enumerate([(27, 20, "#6a8caf"), (28, 18, "#b05a5a"), (30, 15, "#7a9a6a")]):
    slab(y + 17 + k * 3.2, col, "#333333", w=bwid, d=12, x=bx, h=2.6, z=5 + k)
label(ax, 57, y + 25, "flat board + books on the LED\narea, clear of the ports", size=11, color=TEXT2)
steps.append((114, "10", "Nuts on, finger-tight; a board and books on the LED area while it cures"))

for (yy, n, t) in steps:
    ax.add_patch(Circle((88, yy), 3.2, facecolor=TEXT, edgecolor=TEXT, zorder=8))
    label(ax, 88, yy, n, size=11 if len(n) > 1 else 13, ha="center", color="white", weight="semibold", z=9)
    label(ax, 93, yy, t, size=12, va="center", z=9, wrap=True)

label(ax, -6, -6, "Then: cure for two days → plug in USB-C → fill with R134a (§7) → wait for green.",
      size=12.5, weight="semibold")
save(fig, "13-assembly-exploded")
print("ok")
