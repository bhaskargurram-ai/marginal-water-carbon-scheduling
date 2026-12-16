import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from make_figs import *
plt.rcParams["axes.unicode_minus"] = True
fig = plt.figure(figsize=(3.25, 1.75))
ax = fig.add_axes([0.14, 0.27, 0.85, 0.5])
cats = ["Carbon-aware\n(marginal CO₂)", "Carbon-aware,\navoid 4 hubs", "Scarcity in\nobjective"]
# 21-hub capacity-weighted fleet, observed Phoenix split, real AI workload traces, 2023
co2 = [-6.5, -5.6, -0.7]; sc = [9.8, -11.4, -37.7]
x = np.arange(3); w = 0.36
ax.bar(x - w / 2, co2, w, color=INK2, label="Consequential CO₂")
ax.bar(x + w / 2, sc, w, color=[RED, YELLOW, AQUA], label="Scarcity-weighted water")
for xs, vals in ((x - w / 2, co2), (x + w / 2, sc)):
    for xi, v in zip(xs, vals):
        ax.text(xi, v + (1.3 if v >= 0 else -1.3), MINUS(f"{v:+.1f}%"), ha="center", va="bottom" if v >= 0 else "top", fontsize=5.8, color=INK)
ax.axhline(0, color=AXIS, lw=0.7); ax.set_xticks(x); ax.set_xticklabels(cats, fontsize=6.8, linespacing=1.0); ax.tick_params(axis="x", pad=1)
ax.set_ylim(-48, 18); ax.set_xlim(-0.6, 2.6); ax.set_ylabel("Change (%)", fontsize=7, labelpad=1); ax.tick_params(labelsize=7, length=0, axis="x"); ax.tick_params(labelsize=7, axis="y")
ax.grid(axis="x", visible=False)
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
fig.legend(fontsize=6.5, loc="lower center", bbox_to_anchor=(0.55, -0.01), frameon=False, ncol=2, handlelength=1, columnspacing=1.2)
fig.text(0.5, 0.97, "Carbon-aware AI load shifting cuts CO₂ but moves water\nuse into stressed basins unless stress enters the decision", ha="center", va="top", fontsize=7.0, color=INK, fontweight="bold")
fig.savefig(f"{FD}/toc_graphic.pdf"); fig.savefig(f"{FD}/toc_graphic.png", dpi=300)
