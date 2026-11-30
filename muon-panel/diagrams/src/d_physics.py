from style import *
import numpy as np

rng = np.random.default_rng(3)

# =============== 01: ionization -> avalanche -> streamer -> quench ===============
fig = plt.figure(figsize=(13, 6.6))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 136)
ax.set_ylim(-15, 56)
ax.axis("off")
label(ax, 2, 53, "What happens in the gas gap when a muon passes", size=18, weight="semibold")
label(ax, 2, 48.5, "The upper plate is positive, so electrons drift upward.", size=12.5, color=TEXT2)

titles = ["1  Ionization", "2  Avalanche", "3  Streamer", "4  Self-quench"]
caps = [
    "The muon frees a few\nelectrons along its track.",
    "Each electron multiplies:\n1 → 2 → 4 ... ~10⁸.",
    "A conducting filament\nbridges the gap in ns.",
    "The plates can only give up\nlocal charge, so it stops.\nThat spot recharges in ms.",
]
PW, GAP0, GAP1 = 30, 10, 30
for p in range(4):
    x0 = 3 + p * 33.5
    # top: HV electrode + bakelite; bottom: bakelite + pads
    rect(ax, x0, GAP1 + 4.2, PW, 1.2, HV, "#a32627", lw=0.6, z=2)
    rect(ax, x0, GAP1, PW, 4.2, BAKE, BAKE_D, lw=0.8, z=2)
    rect(ax, x0, GAP0, PW, GAP1 - GAP0, GAS, GAS_D, lw=0.6, z=1)
    rect(ax, x0, GAP0 - 4.2, PW, 4.2, BAKE, BAKE_D, lw=0.8, z=2)
    for k in range(6):
        rect(ax, x0 + 0.6 + k * 5, GAP0 - 5.4, 4.2, 1.2, COPPER, COPPER_D, lw=0.5, z=2)
    label(ax, x0 + PW / 2, 42.5, titles[p], size=14.5, ha="center", weight="semibold")
    label(ax, x0 + PW / 2, -5.5, caps[p], size=12, ha="center", va="center", color=TEXT, linespacing=1.35)
    xm = x0 + PW / 2
    # muon track
    ax.plot([xm - 3, xm + 3], [39, 1], color=VIOLET, lw=1.6, ls=(0, (5, 3)), zorder=6, alpha=0.9)
    if p == 0:
        for t in [0.18, 0.45, 0.62, 0.83]:
            y = GAP0 + t * (GAP1 - GAP0)
            x = xm - 3 + 6 * (39 - y) / 38
            ax.plot([x + 0.9], [y], "o", ms=5.5, color=BLUE, zorder=7)
            ax.text(x - 1.2, y, "+", color=HV, fontsize=12, ha="center", va="center", zorder=7, fontweight="bold")
        arrow(ax, x0 + 4, 14, x0 + 4, 24, color=BLUE, lw=1.4, ms=12)
        label(ax, x0 + 5.2, 19, "e⁻", size=12, color=BLUE)
    if p == 1:
        y_start = GAP0 + 2.5
        xs_ = xm - 3 + 6 * (39 - y_start) / 38
        for n in range(260):
            t = rng.random() ** 0.55
            yy = y_start + t * (GAP1 - GAP0 - 4)
            spread = 0.4 + 5.0 * t ** 1.6
            xx = xs_ + rng.normal(0, spread / 2.2)
            ax.plot([xx], [yy], "o", ms=2.3, color=BLUE, alpha=0.75, zorder=7)
        label(ax, x0 + 1.2, 27, "×10⁶–10⁸", size=12, color=BLUE, weight="semibold")
    if p == 2:
        ys = np.linspace(GAP0, GAP1, 14)
        xs_ = xm + rng.normal(0, 0.8, len(ys))
        ax.plot(xs_, ys, color="#ffd166", lw=7, alpha=0.6, zorder=6, solid_capstyle="round")
        ax.plot(xs_, ys, color=ORANGE, lw=2.2, zorder=7)
        label(ax, x0 + 1.2, 27, "10–100 pC", size=12, color=ORANGE, weight="semibold")
    if p == 3:
        for yy, dx in ((GAP1, -1.9), (GAP0, 1.9)):
            e = Ellipse((xm + dx, yy + (2.1 if yy == GAP1 else -2.1)), 7, 4.2, facecolor="#5c5c5c",
                        edgecolor="#333", lw=0.8, alpha=0.55, zorder=7)
            ax.add_patch(e)
        label(ax, xm - 8, 20, "dead spot\n~ a few mm²", size=11.5, ha="center", va="center", color=TEXT)
        ax.plot([xm - 8, xm - 4.6], [22.6, 30.6], color=TEXT2, lw=0.9, zorder=8)
        ax.plot([xm - 8, xm - 1.4], [17.4, 9.4], color=TEXT2, lw=0.9, zorder=8)
        label(ax, xm + 8, 20, "rest of panel\nstays live", size=11.5, ha="center", va="center", color=GREEN)

save(fig, "01-ionization-to-streamer")

# =============== 02: how the hit becomes a pad signal ===============
fig = plt.figure(figsize=(13, 6.8))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 140)
ax.set_ylim(-14, 60)
ax.axis("off")
label(ax, 2, 57, "How a discharge becomes a pad signal", size=18, weight="semibold")
label(ax, 2, 52.5, "Moving charge in the gap induces a pulse on the pads outside the bakelite (Shockley–Ramo).",
      size=12.5, color=TEXT2)

X0, X1 = 3, 78
rect(ax, X0, 42, X1 - X0, 1.5, HV, "#a32627", lw=0.6, z=2)
label(ax, X1 + 1.5, 42.8, "HV plane, +10.5 kV", size=12)
rect(ax, X0, 36, X1 - X0, 6, BAKE, BAKE_D, lw=0.8, z=2)
label(ax, X1 + 1.5, 39, "bakelite B", size=12, color=TEXT2)
rect(ax, X0, 29, X1 - X0, 7, GAS, GAS_D, lw=0.6, z=1)
label(ax, X1 + 1.5, 32.5, "gas gap", size=12, color=TEXT2)
rect(ax, X0, 23, X1 - X0, 6, BAKE, BAKE_D, lw=0.8, z=2)
label(ax, X1 + 1.5, 26, "bakelite A", size=12, color=TEXT2)
xc = 40
ys = np.linspace(29, 36, 10)
xs_ = xc + rng.normal(0, 0.5, len(ys))
ax.plot(xs_, ys, color="#ffd166", lw=7, alpha=0.6, zorder=6, solid_capstyle="round")
ax.plot(xs_, ys, color=ORANGE, lw=2.2, zorder=7)
ax.plot([xc - 2, xc + 0.6], [50, 23.2], color=VIOLET, lw=1.6, ls=(0, (5, 3)), zorder=5)
label(ax, xc - 3.2, 47, "muon", size=12, color=VIOLET, ha="right", weight="semibold")
# pads
pw, pg = 5.4, 0.8
xs = np.arange(X0 + 0.5, X1 - pw, pw + pg)
sig = 3.2
for x in xs:
    c = x + pw / 2
    q = np.exp(-0.5 * ((c - xc) / sig) ** 2)
    fires = q > 0.25
    rect(ax, x, 21.6, pw, 1.4, COPPER if fires else "#e9c29e", COPPER_D, lw=0.6, z=3)
label(ax, X1 + 1.5, 22.3, "pads, 0 V via 100 kΩ", size=12)
# induced charge profile
xx = np.linspace(X0, X1, 400)
yy = 20.5 - 9 * np.exp(-0.5 * ((xx - xc) / sig) ** 2)
ax.fill_between(xx, yy, 20.5, color=BLUE, alpha=0.18, zorder=2)
ax.plot(xx, yy, color=BLUE, lw=1.8, zorder=3)
label(ax, xc + 6, 13.6, "induced charge spreads over a few mm,\nso 1–3 neighbouring pads fire", size=12,
      color=TEXT)
leader(ax, xc + 2.5, 12.8, xc + 5.6, 13.2)

# inset: pad voltage vs time
axi = fig.add_axes([0.725, 0.12, 0.255, 0.46])
t = np.linspace(-3, 40, 600)
v = np.where(t < 0, 0, 1.2 * (1 - np.exp(-t / 0.05)) * np.exp(-t / 9))
axi.plot(t, v, color=BLUE, lw=2)
vth = 0.12
axi.axhline(vth, color=TEXT2, lw=1, ls=(0, (4, 3)))
axi.text(39, vth + 0.05, "threshold (~100 mV)", ha="right", va="bottom", fontsize=11, color=TEXT2)
above = (v > vth)
t_end = t[above][-1]
axi.fill_between(t, 0, -0.25, where=(t >= 0) & (t <= t_end), color=TEXT, step="mid", alpha=0.8)
axi.text(t_end + 1.5, -0.13, "comparator out\n(low = hit)", fontsize=10.5, va="center", color=TEXT)
axi.set_xlim(-3, 40)
axi.set_ylim(-0.32, 1.35)
axi.set_xlabel("time (µs)", fontsize=11.5)
axi.set_ylabel("pad voltage (V)", fontsize=11.5)
axi.tick_params(labelsize=10.5)
for sname in ("top", "right"):
    axi.spines[sname].set_visible(False)
axi.set_title("One pad: fast rise, ~10 µs decay", fontsize=12.5, loc="left")
axi.text(39, 1.3, "illustrative shape;\namplitude varies hit to hit", fontsize=10, color=TEXT2,
         va="top", ha="right")

save(fig, "02-pad-signal")
print("ok")
