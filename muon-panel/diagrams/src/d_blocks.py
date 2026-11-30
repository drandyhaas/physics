from style import *
import numpy as np

LV = "#2f6db5"   # low-voltage links
HVC = HV

# =============== 09: system block diagram (mirrors the physical stack) ===============
fig = plt.figure(figsize=(13.6, 9.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 136)
ax.set_ylim(-14, 86)
ax.axis("off")
label(ax, 2, 83, "System overview: what connects to what", size=18, weight="semibold")
label(ax, 2, 79, "Drawn in stack order: HV boards on top, the shared gas gap, readout tiles underneath.",
      size=12.5, color=TEXT2)

cols = [16, 44, 72, 100]
bw = 24
for k, cx in enumerate(cols):
    sub = "CH32V003, boost, ladder\n+ gap pressure sensor" if k == 0 else "CH32V003, boost,\nladder → HV plane"
    box(ax, cx - bw / 2, 60, bw, 13, f"HV board {k + 1}", sub,
        fc="#fdecec", ec="#d98c8c", tsize=13, ssize=11)
# gas gap band
rect(ax, 3, 50, 122, 6, GAS, GAS_D, lw=1, z=7)
label(ax, 64, 53, "one shared gas gap between bakelite sheets A and B  (R134a, +1.5 psi)", size=12.5,
      ha="center", z=8)
for k, cx in enumerate(cols):
    name = "Tile 1 (master)" if k == 0 else f"Tile {k + 1}"
    sub = "RP2040, 44 channels\n+ ESP32-C3, BME280,\nreed switch" if k == 0 else "RP2040, 44 channels"
    box(ax, cx - bw / 2, 22 if k == 0 else 27, bw, 24 if k == 0 else 19, name, sub,
        fc="#eef5e6", ec="#8fb06a", tsize=13, ssize=11)
# LV cables tile -> HV board (run past the gas gap on the right side of each column)
for k, cx in enumerate(cols):
    x = cx + bw / 2 - 2.5
    ax.plot([x, x], [46, 60], color=LV, lw=2.2, zorder=6)
    arrow(ax, x, 57, x, 59.6, color=LV, lw=0, ms=14, z=9)
label(ax, cols[3] + bw / 2 - 1, 75.5, "4-pin cable per tile:\n12 V, GND, HV_EN, UART", size=11.5,
      color=LV, ha="right")
# board-to-board links
for k in range(3):
    x0 = cols[k] + bw / 2
    x1 = cols[k + 1] - bw / 2
    ax.plot([x0, x1], [37, 37], color=LV, lw=2.2, zorder=5)
    ax.plot([x0, x1], [34, 34], color=LV, lw=2.2, zorder=5)
label(ax, (cols[1] + cols[2]) / 2, 25.5, "board-to-board links: 12 V, UART, SYNC, HV_EN", size=11.5, color=LV,
      ha="center", va="top")
# USB-C and phone
box(ax, -1 + 3, -1, 22, 11, "USB-C charger", "12 V via USB-PD", fc="#f4f6f8", tsize=12.5, ssize=11)
arrow(ax, 13, 10, 13, 21.6, color=LV, lw=2.2, ms=14)
box(ax, 44 - 12, -1, 30, 11, "Phone or laptop", "live hit map, rates, logs", fc="#f4f6f8", tsize=12.5, ssize=11)
ax.annotate("", xy=(36, 10.3), xytext=(22, 21.6), arrowprops=dict(arrowstyle="-|>", color=VIOLET, lw=1.6,
            ls=(0, (4, 3)), mutation_scale=14), zorder=6)
label(ax, 30, 17.5, "Wi-Fi", size=11.5, color=VIOLET, weight="semibold")
# reed switch / magnet note
box(ax, 66, -1, 34, 11, "Rail 4 magnet", "closes reed switch → HV allowed", fc="#fff4d6", ec="#d9b44a",
    tsize=12.5, ssize=11)
ax.annotate("", xy=(27.6, 24.5), xytext=(66, 5), arrowprops=dict(arrowstyle="-|>", color="#b38600", lw=1.4,
            ls=(0, (2, 2)), mutation_scale=12), zorder=6)
# legend
ax.plot([104, 112], [4.5, 4.5], color=LV, lw=2.2)
label(ax, 113.5, 4.5, "low-voltage power and data", size=11.5)
ax.plot([104, 112], [0, 0], color=VIOLET, lw=1.6, ls=(0, (4, 3)))
label(ax, 113.5, 0, "wireless", size=11.5)
label(ax, 104, -6, "High voltage exists only between\neach HV board and its plane.", size=11.5, color=HVC)

save(fig, "07-system-overview")

# =============== 10: signal chain ===============
fig = plt.figure(figsize=(13, 5.7))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 130)
ax.set_ylim(1, 58)
ax.axis("off")
label(ax, 2, 55, "From discharge to dot on the screen", size=18, weight="semibold")
row1 = [("Pad", "induced pulse,\n~0.1–1 V"), ("Clamp", "100 kΩ bleed,\n1 kΩ + BAV99"),
        ("Comparator", "¼ LM339 vs\nshared threshold"), ("Shift registers", "6 × 74HC165,\nsnapshot every 5 µs")]
row2 = [("RP2040", "which X and Y fired,\ntimestamp"), ("Master tile", "ESP32-C3 merges 4 tiles,\nsets HV, reads weather"),
        ("Wi-Fi", "dashboard served\nby the panel"), ("Phone or laptop", "live hit map,\nrates, logs")]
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
label(ax, 3, 49.5, "Analog front end: one per channel (44 per tile)", size=12, color=FR4_D, weight="semibold")
label(ax, 3, 24.5, "Digital: per tile, then per panel", size=12, color="#2f6db5", weight="semibold")
save(fig, "04-signal-chain")

# =============== 11: gas fill path ===============
fig = plt.figure(figsize=(13, 7.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 130)
ax.set_ylim(-10, 64)
ax.axis("off")
label(ax, 2, 61, "Filling: like pumping up a basketball", size=18, weight="semibold")
label(ax, 2, 57, "The flow limiter and relief valves make over-filling impossible.", size=12.5, color=TEXT2)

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
label(ax, 71, 14.5, "gas gap: serpentine path (~1.6 L per m²)", size=12, ha="center", color=TEXT2)
# fill port + limiter
rect(ax, 40.8, 40, 3.4, 6, "#d4b13c", "#8a6d0f", z=5)
ax.plot([35, 40.8], [41, 43], color="#333", lw=3, zorder=3)
label(ax, 42.5, 49, "fill port\n(self-sealing)", size=11.5, ha="center")
ax.add_patch(Polygon([(41.3, 37.6), (43.7, 37.6), (42.9, 36.5), (43.7, 35.4), (41.3, 35.4), (42.1, 36.5)],
             facecolor="#555", edgecolor="#222", zorder=6))
label(ax, 36.5, 30.5, "flow\nlimiter", size=11.5, ha="right")
leader(ax, 41, 36.5, 37, 31.5)
# relief valves
for k, x in enumerate((97.6, 101.6)):
    rect(ax, x - 1.4, 40, 2.8, 5, "#d4b13c", "#8a6d0f", z=5)
    for j in range(3):
        arrow(ax, x, 45.5 + j * 2.2, x + (j - 1) * 1.2, 47.5 + j * 2.2, color=BLUE, lw=1.2, ms=8)
label(ax, 104.5, 44, "2 relief valves\nopen at ~1.5 psi", size=11.5)
label(ax, 104.5, 52, "air, then extra gas,\nhisses out", size=11.5, color=BLUE)
label(ax, 71, 43.8, "gap held at ~1.5 psi above room pressure", size=12, ha="center", color=TEXT)
# steps
steps = ["1  Click the hose onto the fill port.", "2  Hold the trigger ~30 s (it hisses).",
         "3  Let go and unclick. The valves seal.", "4  Plug in USB-C; wait for green."]
for i, t in enumerate(steps):
    label(ax, 40 + (i % 2) * 44, 4 - (i // 2) * 6.2, t, size=12.5)
save(fig, "05-gas-fill")

# =============== 12: exploded assembly ===============
fig = plt.figure(figsize=(12.5, 13))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-8, 128)
ax.set_ylim(-10, 132)
ax.axis("off")
label(ax, -6, 129, "Assembly order (bottom to top)", size=18, weight="semibold")
label(ax, -6, 124.5, "Exploded view. Everything drops over keyed alignment pins.", size=12.5, color=TEXT2)

def slab(y, fc, ec, w=62, d=26, x=4, h=1.6, alpha=1.0, z=2):
    dx, dy = d * 0.55, d * 0.32
    top = [(x, y + h), (x + w, y + h), (x + w + dx, y + h + dy), (x + dx, y + h + dy)]
    front = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    side = [(x + w, y), (x + w + dx, y + dy), (x + w + dx, y + h + dy), (x + w, y + h)]
    ax.add_patch(Polygon(front, facecolor=ec, edgecolor=ec, lw=0.8, zorder=z, alpha=alpha))
    ax.add_patch(Polygon(side, facecolor=ec, edgecolor=ec, lw=0.8, zorder=z, alpha=alpha))
    ax.add_patch(Polygon(top, facecolor=fc, edgecolor=ec, lw=1, zorder=z + 0.1, alpha=alpha))
    return (x, y + h, w, dx, dy)

def on_top(base, u, v):
    x, yt, w, dx, dy = base
    return (x + u * w + v * dx, yt + v * dy)

def tiles_grid(base, fc, ec, z):
    for (u0, v0) in [(0, 0), (0.505, 0), (0, 0.505), (0.505, 0.505)]:
        pts = [on_top(base, u0 + a, v0 + b) for a, b in [(0.01, 0.01), (0.485, 0.01), (0.485, 0.485), (0.01, 0.485)]]
        ax.add_patch(Polygon(pts, facecolor=fc, edgecolor=ec, lw=0.9, zorder=z))

layers = []
# 1: rails tray + readout tiles
y = 4
b = slab(y, "#d7dbe0", RAIL_D, h=1.2)
tiles_grid(b, "#f6d3ad", COPPER_D, 3)
layers.append((y + 6, "1", "Rails 1–3 as a tray; 4 readout tiles, pads up; click tiles together"))
# 2: sheet A
y = 20
slab(y, BAKE, BAKE_D, h=1.4)
layers.append((y + 6, "2", "Bakelite sheet A (sticker side up)"))
# 3-4: spacer halves with glue: open frame + ribs, sheet A visible through the channels
y = 36
b = slab(y, "#f3e6d8", FR4_D, h=1.2)
def strip(u0, u1, v0, v1, fc, ec, z):
    pts = [on_top(b, u, v) for u, v in [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]]
    ax.add_patch(Polygon(pts, facecolor=fc, edgecolor=ec, lw=0.6, zorder=z))
FW_U, FW_V = 0.025, 0.06
for (u0, u1, v0, v1) in [(0, 1, 0, FW_V), (0, 1, 1 - FW_V, 1), (0, FW_U, 0, 1), (1 - FW_U, 1, 0, 1),
                         (0.4975, 0.5025, 0, 1)]:
    strip(u0, u1, v0, v1, FR4, FR4_D, 3)
for i in range(12):
    u = 0.07 + i * 0.075
    if abs(u - 0.5) < 0.03:
        continue
    v0, v1 = (FW_V, 0.86) if i % 2 == 0 else (0.14, 1 - FW_V)
    strip(u - 0.006, u + 0.006, v0, v1, FR4, FR4_D, 3)
    p0, p1 = on_top(b, u, v0 + 0.02), on_top(b, u, v1 - 0.02)
    ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=GLUE, lw=1.6, zorder=4)
for (u0, v0, u1, v1) in [(0.012, 0.03, 0.988, 0.03), (0.012, 0.97, 0.988, 0.97)]:
    p0, p1 = on_top(b, u0, v0), on_top(b, u1, v1)
    ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=GLUE, lw=1.6, zorder=4)
layers.append((y + 6, "3–4", "Two serpentine spacer halves (frame + ribs), epoxy rolled on both faces"))
# 5: sheet B with port holes
y = 52
b = slab(y, BAKE, BAKE_D, h=1.4)
for (u, v) in [(0.05, 0.85), (0.05, 0.12), (0.1, 0.12)]:
    px_, py_ = on_top(b, u, v)
    ax.add_patch(Ellipse((px_, py_), 2.6, 1.2, facecolor="white", edgecolor=BAKE_D, zorder=4))
layers.append((y + 6, "5", "Bakelite sheet B (sticker side down)"))
# 6: relief valves into their holes; epoxy ring around the fill hole
y = 66
for (u, v) in [(0.05, 0.12), (0.1, 0.12)]:
    px_, py_ = on_top(b, u, v)
    rect(ax, px_ - 1, y - 2, 2, 5, "#d4b13c", "#8a6d0f", z=6)
    ax.plot([px_, px_], [py_ + 0.8, y - 2], color="#8a6d0f", lw=0.8, ls=(0, (2, 2)), zorder=5)
px_, py_ = on_top(b, 0.05, 0.85)
ax.add_patch(Ellipse((px_, py_), 5.2, 2.4, facecolor="none", edgecolor=GLUE, lw=3, zorder=5))
layers.append((y + 2, "6", "Push in the 2 relief valves (dab of epoxy); ring of epoxy around the fill hole"))
# 7: HV boards, then the fill port glued on HV board 1 over its via
y = 78
b = slab(y, "#e7f0dc", FR4_D, h=1.4)
tiles_grid(b, "#c9ced4", "#7d858e", 3)
px_, py_ = on_top(b, 0.05, 0.85)
ax.add_patch(Circle((px_, py_), 0.35, facecolor="white", edgecolor=COPPER_D, lw=0.8, zorder=5))
rect(ax, px_ - 1, py_ + 0.2, 2, 5, "#d4b13c", "#8a6d0f", z=6)
rect(ax, px_ - 1.3, py_ + 5.2, 2.6, 1.2, "#b8962a", "#8a6d0f", z=6)
layers.append((y + 6, "7", "4 HV boards, ground side up; plug in each 4-pin cable; glue the fill port over the via"))
# 8: rail 4 + books
y = 98
slab(y, "#d7dbe0", RAIL_D, w=62, d=3, h=2.4)
label(ax, 4, y - 3.2, "rail 4 (with magnet)", size=11.5, color=TEXT2)
for k, (bx, bwid, col) in enumerate([(30, 22, "#6a8caf"), (31, 20, "#b05a5a"), (33, 17, "#7a9a6a")]):
    slab(y + 8 + k * 3.2, col, "#333333", w=bwid, d=12, x=bx, h=2.6, z=5 + k)
label(ax, 58, y + 18, "books on top\nwhile the glue cures", size=11.5, color=TEXT2)
layers.append((y + 6, "8", "Slide on rail 4 (magnet), clip covers, books on top overnight"))

for (yy, n, t) in layers:
    ax.add_patch(Circle((88, yy), 3.2, facecolor=TEXT, edgecolor=TEXT, zorder=8))
    label(ax, 88, yy, n, size=11 if len(n) > 1 else 13, ha="center", color="white", weight="semibold", z=9)
    label(ax, 93, yy, t, size=12, va="center", z=9, wrap=True)

label(ax, -6, -6, "Then: cure overnight → fill with R134a (~30 s) → plug in USB-C → wait for green.",
      size=12.5, weight="semibold")
save(fig, "13-assembly-exploded")
print("ok")
