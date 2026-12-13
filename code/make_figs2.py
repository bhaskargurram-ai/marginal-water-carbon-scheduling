"""Additional figures: fleet-composition Monte Carlo + AI workload mix (Fig. 6 new), AVERT validation (SI)."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from make_figs import *
from scipy import stats

def fig_fleet():
    mc = pd.read_csv(f"{O}/mc_fleet_2023.csv")
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.9), gridspec_kw=dict(wspace=0.38, width_ratios=[1.15, 1]))
    ax = axs[0]
    pols = [("C-avg", BLUE), ("C-marg", VIOLET), ("S-marg", ORANGE)]
    rng = np.random.default_rng(0)
    for i, (p, col) in enumerate(pols):
        for j, (h, mk) in enumerate([(True, "o"), (False, "^")]):
            v = mc[mc.has_phx == h][f"{p}|scar_marg"].values
            x = i + (-0.18 if h else 0.18) + rng.uniform(-0.09, 0.09, len(v))
            ax.scatter(x, v, s=2.5, color=col, alpha=0.35 if h else 0.6, marker=mk, lw=0, zorder=2)
            q = np.percentile(v, [25, 50, 75])
            xc = i + (-0.18 if h else 0.18)
            ax.vlines(xc, q[0], q[2], color=INK, lw=1.6, zorder=3); ax.scatter([xc], [q[1]], color="white", edgecolor=INK, s=14, zorder=4)
    ax.axhline(0, color=AXIS, lw=0.7)
    ax.set_xticks(range(3)); ax.set_xticklabels([p for p, _ in pols])
    ax.set_ylabel("Δ scarcity-weighted water,\nconsistent accounting (%)")
    ax.scatter([], [], color=INK2, marker="o", s=8, label="fleet includes Phoenix (n=%d)" % (mc.has_phx.sum()))
    ax.scatter([], [], color=INK2, marker="^", s=8, label="fleet without Phoenix (n=%d)" % ((~mc.has_phx).sum()))
    ax.legend(fontsize=6, loc="upper left", bbox_to_anchor=(0.0, -0.1), ncol=1); ax.grid(axis="x", visible=False); panel(ax, "a")
    ax.set_title("2,000 random fleets (5–15 hubs, random sizes)", fontsize=7, fontweight="normal")
    # panel b: AI workload mix
    ax = axs[1]
    tr = pd.read_parquet(f"{O}/sim_aitrain_2023_TOWER_0.5_168_0.5.parquet").query("mode=='spatiotemporal'").set_index("policy")
    ba = pd.read_parquet(f"{O}/sim_alpha_2023_TOWER_0.5_24_0.5.parquet").query("mode=='spatiotemporal'").set_index("policy")
    it = pd.read_parquet(f"{O}/sim_aiint_2023_TOWER_0.2_24_0.5.parquet").query("mode=='spatial'").set_index("policy")
    mix = 0.4 * tr[["d_carbon_marg", "d_scar_marg"]] + 0.2 * ba[["d_carbon_marg", "d_scar_marg"]] + 0.4 * it[["d_carbon_marg", "d_scar_marg"]]
    cls = [("Training\n(50% flex, 7 d)", tr), ("Batch inference\n(50% flex, 1 d)", ba), ("Interactive inf.\n(20% flex, spatial)", it), ("AI mix\n40/20/40", mix)]
    y = np.arange(len(cls)); h = 0.36
    for k, (p, col) in enumerate([("C-marg", VIOLET), ("S-marg", ORANGE)]):
        vs = [c.loc[p, "d_scar_marg"] for _, c in cls]; vc = [c.loc[p, "d_carbon_marg"] for _, c in cls]
        ax.barh(y + (k - 0.5) * h, vs, height=h - 0.04, color=col, label=f"{p}: Δ scarcity", zorder=2)
        ax.scatter(vc, y + (k - 0.5) * h, marker="|", s=60, color=INK, zorder=3, label="Δ CO₂ (consequential)" if k == 0 else None)
        for yy, v in zip(y + (k - 0.5) * h, vs):
            ax.text(v + (1 if v > 0 else -1), yy, f"{v:+.0f}", va="center", ha="left" if v > 0 else "right", fontsize=5.8, color=INK)
    ax.axvline(0, color=AXIS, lw=0.7); ax.set_yticks(y); ax.set_yticklabels([c for c, _ in cls], fontsize=6.3); ax.invert_yaxis()
    ax.set_xlabel("% change vs no shifting"); ax.set_xlim(-50, 28); ax.grid(axis="y", visible=False)
    ax.legend(fontsize=5.8, loc="upper left", bbox_to_anchor=(-0.05, -0.16), ncol=2); panel(ax, "b")
    save(fig, "fig6_fleet_ai")

def fig_avert():
    v = pd.read_csv(f"{O}/avert_validation_2023.csv")
    fig, ax = plt.subplots(figsize=(3.4, 3.0))
    ax.scatter(v.avert, v.mef, s=18, color=BLUE, zorder=3)
    for r in v.itertuples():
        off = {"ERCO": (-4, 4), "SWPP": (3, -7), "MISO": (-4, 5)}.get(r.mr, (3, 2)); ha = "right" if r.mr in ("ERCO", "MISO") else "left"
        ax.annotate(r.mr if r.mr != "NWPOOL" else "NW pool", (r.avert, r.mef), xytext=off, textcoords="offset points", fontsize=5.8, color=INK, ha=ha)
    lim = [350, 850]; ax.plot(lim, lim, color=AXIS, lw=0.7, ls="-"); ax.set_xlim(lim); ax.set_ylim(lim)
    r = stats.pearsonr(v.avert, v.mef)
    ax.set_xlabel("EPA AVERT 2023 uniform-EE avoided CO₂\n(kg/MWh, retail, incl. T&D losses)"); ax.set_ylabel("This study: annual-mean MEF (kg/MWh, gross fossil)")
    ax.text(0.03, 0.95, f"Pearson r = {r[0]:.2f} (p = {r[1]:.3f}), n = {len(v)}\nmean ratio = {(v.mef / v.avert).mean():.2f}", transform=ax.transAxes, va="top", fontsize=6.3)
    save(fig, "figS1_avert")

if __name__ == "__main__":
    fig_fleet(); fig_avert()
