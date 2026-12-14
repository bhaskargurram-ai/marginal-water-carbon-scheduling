import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from make_figs import *
fig, ax = plt.subplots(figsize=(3.25, 1.75))
cats = ["Carbon-aware\n(marginal CO₂)", "Joint\n(λ = 0.1)", "Consistent\nscarcity"]
co2 = [-7.1, -6.0, 0.3]; sc = [13.5, -16.0, -25.2]
x = np.arange(3); w = 0.36
ax.bar(x - w / 2, co2, w, color=INK2, label="Consequential CO$_2$")
ax.bar(x + w / 2, sc, w, color=[RED, ORANGE, AQUA], label="Scarcity-weighted water")
for xi, v in zip(x + w / 2, sc): ax.text(xi, v + (1.2 if v > 0 else -1.2), f"{v:+.1f}%", ha="center", va="bottom" if v > 0 else "top", fontsize=6, color=INK)
for xi, v in zip(x - w / 2, co2): ax.text(xi, v + (1.2 if v > 0 else -1.2), f"{v:+.1f}%", ha="center", va="bottom" if v > 0 else "top", fontsize=6, color=INK)
ax.axhline(0, color=AXIS, lw=0.7); ax.set_xticks(x); ax.set_xticklabels(cats, fontsize=6)
ax.set_ylim(-33, 24); ax.set_ylabel("% change", fontsize=6.5); ax.tick_params(labelsize=6); ax.grid(axis="x", visible=False)
ax.legend(fontsize=5.6, loc="upper right", ncol=1)
ax.set_title("Shifting AI load: CO$_2$ falls, water scarcity rises\nunless water is accounted at the margin", fontsize=6.8)
fig.savefig(f"{FD}/toc_graphic.pdf", bbox_inches="tight"); fig.savefig(f"{FD}/toc_graphic.png", bbox_inches="tight", dpi=300)
