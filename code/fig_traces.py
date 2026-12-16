"""Figure: trace-driven scheduling in the capacity-weighted fleet, 2019-2025, the operator rule, and a future grid (Cambium)."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys; sys.argv = sys.argv[:1]
import pandas as pd, numpy as np, matplotlib.pyplot as plt
import make_figs as mf
O = WORK + "/out_ext"
T = pd.read_csv(f"{O}/trace_rules_table.csv"); T = T[T.tag == "rule4q80"]
C = pd.read_csv(f"{O}/cambium_table.csv")
POL = [("C-marg", "Marginal-carbon (C-marg)", mf.ORANGE), ("C-avg", "Average-carbon (C-avg)", mf.BLUE),
       ("R-hub", "Operator rule: C-marg, no added load at\nPhoenix, Albuquerque, Denver, Dallas", mf.AQUA),
       ("S-marg", "Scarcity-aware (S-marg)", mf.VIOLET)]
fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.7), gridspec_kw=dict(width_ratios=[1.25, 1.25, 0.9]))
fmt = plt.FuncFormatter(lambda v, _: mf.MINUS(f"{v:+.0f}") if v else "0")
for k, (col, yl) in enumerate([("scar", "Δ scarcity-weighted water (%)"), ("co2", "Δ consequential CO₂ (%)")]):
    ax = axs[k]
    for p, lab, c in POL:
        d = T[T.policy == p].sort_values("year")
        ax.plot(d.year, d[col], color=c, lw=1.6, marker="o", ms=3, mec="white", mew=0.5, label=lab)
    ax.axhline(0, color=mf.AXIS, lw=0.8, zorder=1); ax.set_xticks(range(2019, 2026))
    ax.set_xticklabels([str(y)[2:] if y not in (2019, 2025) else str(y) for y in range(2019, 2026)])
    ax.set_ylabel(yl); ax.yaxis.set_major_formatter(fmt); ax.grid(axis="x", visible=False)
    ax.set_title(["Real AI workload traces, observed grid", "Real AI workload traces, observed grid"][k], fontsize=7, fontweight="normal")
    mf.panel(ax, "abc"[k])
axs[0].set_ylim(-42, 24); axs[1].set_ylim(-8, 1.5)
ax = axs[2]; yrs = [2024, 2030, 2035]; xs = np.arange(3)
for j, (p, lab, c) in enumerate(POL):
    for mg, mk, fc in [("srmer", "o", None), ("regr", "D", "white")]:
        d = C[(C.policy == p) & (C.marg == mg)].set_index("cyear").reindex(yrs)
        ax.plot(xs + (j - 1.5) * 0.12, d.scar, ls="-" if mg == "srmer" else ":", color=c, lw=1.2 if mg == "srmer" else 0.9,
                marker=mk, ms=3.2, mfc=fc or c, mec=c if fc else "white", mew=0.7 if fc else 0.5)
ax.axhline(0, color=mf.AXIS, lw=0.8, zorder=1); ax.set_xticks(xs); ax.set_xticklabels([str(y) for y in yrs])
ax.set_ylim(-42, 24); ax.yaxis.set_major_formatter(fmt); ax.grid(axis="x", visible=False)
ax.set_title("Projected grid (NREL Cambium Mid-case)", fontsize=7, fontweight="normal"); mf.panel(ax, "c")
ax.plot([], [], color=mf.AXIS, marker="o", ms=3, lw=1.2, label="Cambium marginal rate")
ax.plot([], [], color=mf.AXIS, marker="D", ms=3, mfc="white", ls=":", lw=0.9, label="fossil-dispatch regression")
ax.legend(fontsize=5.6, loc="upper left", frameon=False, borderaxespad=0.2)
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, fontsize=6.0, bbox_to_anchor=(0.5, -0.02))
fig.tight_layout(rect=(0, 0.07, 1, 1))
import os
for d in [WORK + "/paper/figs", WORK + "/paper_est/figs"]:
    os.makedirs(d, exist_ok=True)
    fig.savefig(f"{d}/fig8_traces.pdf", bbox_inches="tight"); fig.savefig(f"{d}/fig8_traces.png", bbox_inches="tight", dpi=300)
print("ok")
