from style import *
import numpy as np

S1, S2 = "#257de0", "#f47230"
fig, ax = plt.subplots(figsize=(11, 6.6))
fig.subplots_adjust(left=0.09, right=0.97, top=0.82, bottom=0.13)
v = np.linspace(8.6, 12.2, 400)

def curve(v, knee):
    eff = 100 / (1 + np.exp(-(v - knee) / 0.08))
    noise = 6 * np.exp((v - (knee + 1.6)) / 0.25)
    return eff + noise

k1, k2 = 9.6, 10.15
ax.plot(v, curve(v, k1), color=S1, lw=2.2)
ax.plot(v, curve(v, k2), color=S2, lw=2.2)
ax.set_xlim(8.6, 12.2)
ax.set_ylim(0, 132)
ax.set_xlabel("HV setting (kV)", fontsize=13)
ax.set_ylabel("hit rate (% of plateau)", fontsize=13)
ax.tick_params(labelsize=11.5)
ax.grid(axis="y", color=GRID, lw=0.8)
for s_ in ("top", "right"):
    ax.spines[s_].set_visible(False)

kn = k1 + 0.08 * np.log(19)          # knee: 95 % of the plateau
wp = kn + 0.5
ax.plot([wp], [curve(np.array([wp]), k1)[0]], "o", ms=9, color=S1, markeredgecolor="white", mew=2, zorder=5)
wy = curve(np.array([wp]), k1)[0]
ax.annotate("working point\n(knee + ~500 V)", xy=(wp - 0.03, wy + 2.5), xytext=(wp - 0.6, 112),
            fontsize=12, color=TEXT, arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.9))
ax.plot([kn], [95], "o", ms=6, color=S1, zorder=5)
ax.annotate("knee\n(95 % of plateau)", xy=(kn - 0.03, 94), xytext=(kn - 1.05, 84), fontsize=12, color=TEXT,
            arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.9))
ax.annotate("", xy=(k2, 50), xytext=(k1, 50),
            arrowprops=dict(arrowstyle="-|>", color=TEXT2, lw=1.2, mutation_scale=12))
ax.text(k2 + 0.14, 50, "knee drifts up\nas air leaks in", fontsize=11.5, ha="left", va="center", color=TEXT2)
ax.text(11.15, 92, "plateau", fontsize=12, color=TEXT2, ha="center")
nx = 11.42
ax.annotate("noise rises", xy=(nx, curve(np.array([nx]), k1)[0]), xytext=(10.9, 121), fontsize=11.5,
            color=TEXT2, ha="right", va="center", arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.9))
# direct labels
ax.text(10.95, 20, "fresh gas", fontsize=12.5, color=TEXT, weight="semibold")
ax.plot([10.86, 10.92], [21.2, 21.2], color=S1, lw=3)
ax.text(10.95, 12, "diluted gas: light turns amber", fontsize=12.5, color=TEXT, weight="semibold")
ax.plot([10.86, 10.92], [13.2, 13.2], color=S2, lw=3)

fig.text(0.09, 0.93, "Self-test: the plateau scan", fontsize=18, weight="semibold")
fig.text(0.09, 0.875, "Illustrative curves. The panel finds the knee itself and re-checks it weekly.",
         fontsize=12.5, color=TEXT2)
save(fig, "06-plateau-scan")
print("ok")
