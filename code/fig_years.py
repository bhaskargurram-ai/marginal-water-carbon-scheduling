"""Figure: carbon-aware and scarcity-aware scheduling outcomes by year (2019-2025) and fleet configuration."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys; sys.argv = sys.argv[:1]
import pandas as pd, numpy as np, matplotlib.pyplot as plt
import make_figs as mf
T = pd.read_csv(WORK + "/out_ext/multiyear_table.csv")
CFG = [("base15", "15 hubs, equal size, Phoenix on SRP", mf.BLUE, 1.0),
       ("ext", "21 hubs, equal size, Phoenix on SRP", mf.ORANGE, 1.0),
       ("extMIX57", "21 hubs, equal size, observed Phoenix split", mf.AQUA, 1.0),
       ("extWMIX57", "21 hubs, capacity-weighted, observed split", mf.VIOLET, 2.0)]
P = [("C-marg_scar", "Marginal-carbon scheduling (C-marg)"), ("C-avg_scar", "Average-carbon scheduling (C-avg)"),
     ("S-marg_scar", "Scarcity-aware scheduling (S-marg)")]
fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.6), sharey=True)
for k, (ax, (col, ttl)) in enumerate(zip(axs, P)):
    for tag, lab, c, lw in CFG:
        d = T[T.config == tag].sort_values("year")
        ax.plot(d.year, d[col], color=c, lw=lw, marker="o", ms=3.2 if lw > 1 else 2.6, label=lab,
                mec="white", mew=0.5, zorder=3 if lw > 1 else 2)
    ax.axhline(0, color=mf.AXIS, lw=0.8, zorder=1)
    ax.set_title(ttl, fontsize=7, fontweight="normal"); ax.set_xticks(range(2019, 2026))
    ax.set_xticklabels([str(y)[2:] if y not in (2019, 2025) else str(y) for y in range(2019, 2026)])
    ax.grid(axis="x", visible=False); mf.panel(ax, "abc"[k])
axs[0].set_ylabel("Δ scarcity-weighted water (%)\nconsistent marginal accounting")
axs[0].set_ylim(-30, 22)
axs[0].yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: mf.MINUS(f"{v:+.0f}") if v else "0"))
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=2, fontsize=6.3, bbox_to_anchor=(0.5, -0.12))
fig.tight_layout(rect=(0, 0.08, 1, 1))
for d in [WORK + "/paper/figs", WORK + "/paper_est/figs"]:
    fig.savefig(f"{d}/fig7_years.pdf", bbox_inches="tight"); fig.savefig(f"{d}/fig7_years.png", bbox_inches="tight", dpi=300)
print("ok")
