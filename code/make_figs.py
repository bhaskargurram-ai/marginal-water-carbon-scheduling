"""Publication figures (PDF + PNG). Palette from the reference categorical/diverging scheme; sans-serif,
light dashed grids behind data, open spines, markers on lines, direct labels where possible."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import glob, json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

O = WORK + "/out"; FD = WORK + "/paper/figs"
import os; os.makedirs(FD, exist_ok=True)
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5, "axes.edgecolor": AXIS, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linestyle": "--", "grid.linewidth": 0.5,
                     "axes.axisbelow": True, "legend.frameon": False, "axes.titlesize": 8, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "pdf.fonttype": 42, "savefig.dpi": 300, "axes.unicode_minus": True})
MINUS = lambda t: t.replace("-", "\u2212")
DIV = LinearSegmentedColormap.from_list("div", ["#1b64be", "#84b9f3", "#efefef", "#f59a9b", "#c22d2e"])
SEAS = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}
REG = ["PJM", "MISO", "ERCO", "SWPP", "SOCO", "TVA", "DUK", "CISO", "NEVP", "SRP", "PACE", "NWPOOL"]
REGNAME = {"NWPOOL": "Northwest pool", "ERCO": "ERCOT"}


def save(fig, name):
    fig.savefig(f"{FD}/{name}.pdf", bbox_inches="tight"); fig.savefig(f"{FD}/{name}.png", bbox_inches="tight"); plt.close(fig)


def panel(ax, letter):
    ax.text(-0.13, 1.06, letter, transform=ax.transAxes, fontsize=10, fontweight="bold", va="bottom")


# ------------------------------------------------------------ Fig 1: framework schematic
def fig1():
    fig, ax = plt.subplots(figsize=(7.2, 3.3)); ax.set_axis_off(); ax.set_xlim(0, 100); ax.set_ylim(0, 46)
    def box(x, y, w, h, title, body, fc, ec):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2", fc=fc, ec=ec, lw=0.9))
        ax.text(x + w / 2, y + h - 2.0, title, ha="center", va="top", fontweight="bold", fontsize=6.3, color=INK)
        ax.text(x + w / 2, y + h - 5.6, body, ha="center", va="top", fontsize=6.1, color=INK2, linespacing=1.35)
    def arrow(x0, y0, x1, y1, style="-", color=INK2):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=8, lw=0.9, color=color,
                                     linestyle=style, connectionstyle="arc3,rad=0"))
    # zones
    ax.add_patch(FancyBboxPatch((0.5, 24.5), 99, 21, boxstyle="round,pad=0,rounding_size=1.5", fc="#E6F3FF", ec="none"))
    ax.add_patch(FancyBboxPatch((0.5, 0.5), 99, 22.5, boxstyle="round,pad=0,rounding_size=1.5", fc="#F5F5DC", ec="none"))
    ax.text(1.5, 44.3, "Conventional (attributional) accounting", fontsize=7.5, fontweight="bold", color=BLUE, va="top")
    ax.text(1.5, 21.8, "Unified consequential carbon–water accounting (this study)", fontsize=7.5, fontweight="bold", color="#b4531c", va="top")
    X = [(1.5, 21), (26.5, 23), (53.5, 22), (79.5, 19.5)]
    box(X[0][0], 26, X[0][1], 14.5, "Workload shift", "ΔE = +1 MWh IT\nat site s, hour t", "white", AXIS)
    box(X[1][0], 26, X[1][1], 14.5, "Grid-average factors", "hourly fuel mix ×\nBA-average CO₂ and\nL MWh⁻¹ by fuel", "white", BLUE)
    box(X[2][0], 26, X[2][1], 14.5, "Site-basin stress", "all water charged to\nthe data-center basin\n(WSI of site s)", "white", BLUE)
    box(X[3][0], 26, X[3][1], 14.5, "Footprint", "average CO₂,\naverage water,\nscarcity at site", "white", BLUE)
    for k in range(3): arrow(X[k][0] + X[k][1] + 0.8, 33, X[k + 1][0] - 0.8, 33)
    box(X[0][0], 2, X[0][1], 15.5, "Workload shift", "ΔE × PUE from hourly\ndry- and wet-bulb\ntemperature, plus\non-site evaporation", "white", AXIS)
    box(X[1][0], 2, X[1][1], 15.5, "Responding generators", "Δ fossil output by\nregion × season × hour\n(EPA CEMS regression)", "white", ORANGE)
    box(X[2][0], 2, X[2][1], 15.5, "Generator basins", "plant cooling-water\nintensity (EIA-923) ×\nmonthly WSI of the\nplant's own basin", "white", ORANGE)
    box(X[3][0], 2, X[3][1], 15.5, "Consistent footprint", "MEF, MWF, MSWF\n+ direct water ×\nsite WSI", "white", ORANGE)
    for k in range(3): arrow(X[k][0] + X[k][1] + 0.8, 9.5, X[k + 1][0] - 0.8, 9.5)
    save(fig, "fig1_framework")


# ------------------------------------------------------------ Fig 2: factors
def fig2(Y=2023):
    M = pd.read_pickle(f"{O}/marg_factors_{Y}.pkl"); A = pd.read_parquet(f"{O}/avg_factors_{Y}.parquet")
    NW = ["BPAT", "PGE", "PACW", "GCPD"]
    A["mr"] = np.where(A.ba.isin(NW), "NWPOOL", A.ba)
    # generation-weighted average factors for the pool
    Ag = A.groupby("mr").apply(lambda d: pd.Series({c: np.nansum(d[c] * d.gen) / np.nansum(d.gen) for c in ["aef_c", "awf", "aswf"]}))
    rows = []
    for mr in REG:
        m = M[M.mr == mr]
        bc = np.stack(m.boot_c.values).mean(0); bw = np.stack(m.boot_w.values).mean(0); bs = np.stack(m.boot_sw.values).mean(0)
        rows.append(dict(mr=mr, mef=m.mef_c.mean(), mef_lo=np.percentile(bc, 2.5), mef_hi=np.percentile(bc, 97.5),
                         mwf=m.mwf.mean(), mwf_lo=np.percentile(bw, 2.5), mwf_hi=np.percentile(bw, 97.5),
                         mswf=m.mswf.mean(), mswf_lo=np.percentile(bs, 2.5), mswf_hi=np.percentile(bs, 97.5),
                         aef=Ag.loc[mr, "aef_c"], awf=Ag.loc[mr, "awf"], aswf=Ag.loc[mr, "aswf"]))
    F = pd.DataFrame(rows); F.to_csv(f"{O}/factor_summary_{Y}.csv", index=False)
    fig = plt.figure(figsize=(7.4, 5.4)); gs = fig.add_gridspec(2, 3, hspace=0.55, wspace=0.55)
    y = np.arange(len(F)); names = [REGNAME.get(r, r) for r in F.mr]
    specs = [("aef", "mef", "CO₂ (kg MWh⁻¹)", "a"), ("awf", "mwf", "Water consumption (L MWh⁻¹)", "b"),
             ("aswf", "mswf", "Scarcity-weighted water (L-eq MWh⁻¹)", "c")]
    for j, (a, m, lab, L) in enumerate(specs):
        ax = fig.add_subplot(gs[0, j])
        ax.hlines(y, np.minimum(F[a], F[m]), np.maximum(F[a], F[m]), color=AXIS, lw=1.0, zorder=1)
        ax.scatter(F[a], y, s=16, color=BLUE, zorder=3, label="Average", edgecolor="white", linewidth=0.5)
        ax.errorbar(F[m], y, xerr=[F[m] - F[m + "_lo"], F[m + "_hi"] - F[m]], fmt="D", ms=3.6, color=ORANGE,
                    ecolor=ORANGE, elinewidth=0.8, capsize=0, zorder=4, label="Marginal (95% CI)", mec="white", mew=0.4)
        ax.set_yticks(y); ax.set_yticklabels(names if j == 0 else []); ax.invert_yaxis(); ax.set_xlabel(lab)
        if j == 2: ax.set_xscale("log"); ax.set_xlim(2, 4000)
        ax.grid(axis="y", visible=False); panel(ax, L)
        if j == 0: H = ax.get_legend_handles_labels()
    # diurnal profiles (summer) for 4 regions
    show = [("CISO", BLUE), ("ERCO", ORANGE), ("PJM", AQUA), ("SRP", MAGENTA)]
    for j, (col, lab, L) in enumerate([("mef_c", "Marginal CO₂ (kg MWh⁻¹)", "d"), ("mwf", "Marginal water (L MWh⁻¹)", "e"),
                                       ("mswf", "Marginal scarcity water (L-eq MWh⁻¹)", "f")]):
        ax = fig.add_subplot(gs[1, j])
        for mr, c in show:
            q = M[(M.mr == mr) & (M.season == "JJA")].sort_values("hod")
            ax.plot(q.hod, q[col], color=c, lw=1.4, marker="o", ms=2.2, label=REGNAME.get(mr, mr))
            ax.fill_between(q.hod, q[col.replace("_c", "_c") + "_lo" if col != "mef_c" else "mef_c_lo"],
                            q[col + "_hi" if col != "mef_c" else "mef_c_hi"], color=c, alpha=0.12, lw=0)
        ax.set_xticks([0, 6, 12, 18, 23]); ax.set_xlabel("Local hour (June–August)"); ax.set_ylabel(lab); panel(ax, L)
        if j == 0: ax.legend(fontsize=6.3, ncol=2, loc="upper left", columnspacing=0.8, handlelength=1.4)
    fig.legend(*H, loc="upper center", ncol=2, fontsize=6.5, bbox_to_anchor=(0.5, 0.99), handletextpad=0.3)
    save(fig, "fig2_factors"); return F


# ------------------------------------------------------------ Fig 3: policy x accounting heatmap
def fig3(Y=2023):
    d = pd.read_parquet(f"{O}/sim_base_{Y}_TOWER_0.3_24_0.5.parquet")
    cols = ["d_carbon_avg", "d_carbon_marg", "d_water_avg", "d_water_marg", "d_direct_water", "d_scar_site", "d_scar_avg", "d_scar_marg"]
    clab = ["CO₂\navg", "CO₂\nmarg", "Water\navg", "Water\nmarg", "Direct\nwater", "Scar.\nsite", "Scar.\ngen.\navg", "Scar.\ngen.\nmarg"]
    pols = ["C-avg", "C-marg", "W-avg", "W-marg", "S-site", "S-avg", "S-marg"]
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 3.3), gridspec_kw=dict(wspace=0.22))
    for ax, mode, L, vmax in [(axs[0], "spatiotemporal", "a", 28), (axs[1], "temporal", "b", 3.5)]:
        q = d[d["mode"] == mode].set_index("policy").loc[pols, cols].values
        im = ax.imshow(q, cmap=DIV, norm=TwoSlopeNorm(0, -vmax, vmax), aspect="auto")
        for i in range(q.shape[0]):
            for j in range(q.shape[1]):
                v = q[i, j]; ax.text(j, i, ("0.0" if abs(v) < 0.05 else MINUS(f"{v:+.1f}")), ha="center", va="center", fontsize=6.0,
                                     color="white" if abs(v) > 0.6 * vmax else INK)
        ax.set_xticks(range(len(cols))); ax.set_xticklabels(clab, fontsize=6.0)
        ax.set_yticks(range(len(pols))); ax.set_yticklabels(pols if L == "a" else [])
        ax.grid(False); ax.tick_params(length=0)
        for sp in ax.spines.values(): sp.set_visible(False)
        ax.set_title(f"{'Spatio-temporal' if mode == 'spatiotemporal' else 'Temporal-only'} shifting, % change", fontsize=7)
        panel(ax, L)
        cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.015); cb.ax.tick_params(labelsize=6); cb.outline.set_visible(False)
    axs[0].set_ylabel("Scheduling objective")
    save(fig, "fig3_policy_accounting")


# ------------------------------------------------------------ Fig 4: frontiers
def fig4():
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.0), gridspec_kw=dict(wspace=0.3))
    for ax, Y, L in [(axs[0], 2023, "a"), (axs[1], 2024, "b")]:
        try: F = pd.read_parquet(f"{O}/frontier_{Y}_TOWER.parquet")
        except Exception: continue
        F = F[F["mode"] == "spatiotemporal"]
        for fam, c, mk, lab in [("marginal", ORANGE, "D", "Optimized with consistent marginal accounting"),
                                ("conventional", BLUE, "o", "Optimized with conventional accounting")]:
            q = F[F.family == fam].sort_values("lam")
            ax.plot(q.d_carbon_marg, q.d_scar_marg, color=c, marker=mk, ms=3.2, lw=1.3, label=lab, mec="white", mew=0.4)
        q = F[F.family == "conventional"].sort_values("lam")
        ax.plot(q.d_carbon_avg, q.d_scar_site, color=BLUE, lw=1.0, ls="--", marker="o", ms=2.4, mfc="white",
                label="Same conventional schedules, as reported\nunder conventional accounting")
        m0 = F[(F.family == "marginal") & (F.lam == 0)].iloc[0]
        ax.annotate("carbon-only\n(λ = 0)", (m0.d_carbon_marg, m0.d_scar_marg), xytext=(-7, -1), textcoords="offset points", fontsize=6.2, color=ORANGE, ha="right", va="center")
        ax.axhline(0, color=AXIS, lw=0.7); ax.axvline(0, color=AXIS, lw=0.7)
        ax.set_xlabel("Change in consequential CO₂ (%)"); ax.set_ylabel("Change in scarcity-weighted water (%)")
        ax.set_title(f"{Y}", fontsize=7.5); panel(ax, L)
        from matplotlib.ticker import MultipleLocator; ax.xaxis.set_major_locator(MultipleLocator(2))
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, [x.replace("\n", " ") for x in l], fontsize=6.2, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.1), handlelength=1.8)
    save(fig, "fig4_frontier")


# ------------------------------------------------------------ Fig 5: load relocation
def fig5(Y=2023):
    sh = pd.read_csv(f"{O}/site_share_{Y}_TOWER.csv", index_col=0) * 100
    from sites import site_basins
    sb = site_basins().set_index("site"); wsi = sb[[f"wsi_{m:02d}" for m in range(1, 13)]].mean(1)
    sh = sh.loc[wsi.sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(4.6, 4.4))
    y = np.arange(len(sh)); h = 0.26
    for k, (pol, c, lab) in enumerate([("C-avg", BLUE, "Carbon-aware, average signal"), ("C-marg", VIOLET, "Carbon-aware, marginal signal"),
                                       ("S-marg", ORANGE, "Scarcity-aware, consistent accounting")]):
        ax.barh(y + (k - 1) * h, sh[pol] - sh["baseline"], height=h - 0.03, color=c, label=lab, edgecolor="white", linewidth=0.3)
    ax.axvline(0, color=AXIS, lw=0.7)
    ax.set_yticks(y); ax.set_yticklabels([f"{s} ({sb.loc[s, 'ba']}, WSI {wsi[s]:.2f})" for s in sh.index], fontsize=6.3)
    ax.invert_yaxis(); ax.grid(axis="y", visible=False)
    ax.set_xlabel("Change in share of annual IT energy (percentage points)")
    ax.legend(fontsize=6.0, loc="lower center", bbox_to_anchor=(0.4, -0.3), ncol=1)
    ax.text(1.0, -0.6, "sites ordered by annual-mean water stress of the site basin", fontsize=5.8, color=INK2, ha="right", transform=ax.transData)
    save(fig, "fig5_relocation")


# ------------------------------------------------------------ Fig 6: robustness forest
def fig6():
    rows = []
    for f in sorted(glob.glob(f"{O}/sim_*.parquet")):
        d = pd.read_parquet(f); st = d[d["mode"] == "spatiotemporal"].set_index("policy")
        r0 = d.iloc[0]; ex = json.loads(r0.get("extra", "{}") or "{}")
        if r0.tag in ("aitrain", "aiint", "fcst", "noPHX", "dem", "phxAZPS", "phxDRY", "curtail", "base0", "phxMIX", "phxMIX75", "phxMIX25", "phxMIX55", "phxMIX59", "icl", "reclaim", "ctl") or (r0.tag == "alpha" and int(r0.year) == 2024): continue
        lab = f"{int(r0.year)} {r0.arch}"
        if r0.tag == "alpha": lab += f", flexible share {r0.alpha:.0%}"
        if r0.tag == "win": lab += f", window {int(r0.win)} h"
        if r0.tag == "head": lab += f", headroom {r0['head']:.0%}"
        if r0.tag == "hydro": lab += ", + hydro evaporation"
        if r0.tag == "bws": lab += ", raw BWS stress index"
        if r0.tag == "int": lab += ", interconnection-pooled MEF"
        if r0.tag == "netload": lab += ", BA net-load regression"
        if r0.tag == "evapconst": lab += ", constant evap. fraction"
        rows.append(dict(label=lab, tag=r0.tag, year=r0.year, arch=r0.arch,
                         c_scar=st.loc["C-marg", "d_scar_marg"], c_scar_lo=st.loc["C-marg"].get("d_scar_marg_lo", np.nan),
                         c_scar_hi=st.loc["C-marg"].get("d_scar_marg_hi", np.nan),
                         cavg_scar=st.loc["C-avg", "d_scar_marg"],
                         over=st.loc["C-avg", "d_carbon_avg"] / st.loc["C-avg", "d_carbon_marg"],
                         s_c=st.loc["S-marg", "d_carbon_marg"], s_s=st.loc["S-marg", "d_scar_marg"],
                         ssite_true=st.loc["S-site", "d_scar_marg"], ssite_rep=st.loc["S-site", "d_scar_site"]))
    R = pd.DataFrame(rows); R.to_csv(f"{O}/robustness_table.csv", index=False)
    order = ["base", "alpha", "win", "head", "hydro", "evapconst", "bws", "int", "netload"]
    R["o"] = R.tag.map({t: i for i, t in enumerate(order)}); R = R.sort_values(["o", "year", "arch"]).reset_index(drop=True)
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 0.18 * len(R) + 1.0), sharey=True, gridspec_kw=dict(wspace=0.12))
    y = np.arange(len(R))
    ax = axs[0]
    ax.hlines(y, R.c_scar_lo, R.c_scar_hi, color=VIOLET, lw=0.8)
    ax.scatter(R.c_scar, y, marker="D", s=10, color=VIOLET, label="C-marg (95% CI)", zorder=3)
    ax.scatter(R.cavg_scar, y, s=10, color=BLUE, label="C-avg", zorder=3)
    ax.axvline(0, color=AXIS, lw=0.7); ax.set_xlabel("Carbon-aware shifting:\nΔ scarcity-weighted water (%)"); panel(ax, "a")
    ax.legend(fontsize=5.8, loc="lower right")
    ax = axs[1]; ax.scatter(R.over, y, s=12, color=BLUE, zorder=3); ax.axvline(1, color=AXIS, lw=0.7)
    ax.set_xlabel("Carbon-aware (average signal):\nreported ÷ consequential CO₂ saving"); panel(ax, "b")
    ax = axs[2]; ax.scatter(R.s_s, y, s=12, color=ORANGE, label="Δ scarcity", zorder=3)
    ax.scatter(R.s_c, y, s=12, color=GRID, edgecolor=INK2, label="Δ CO₂ (consequential)", zorder=3)
    ax.axvline(0, color=AXIS, lw=0.7); ax.set_xlabel("Scarcity-aware (consistent):\n% change"); panel(ax, "c")
    ax.legend(fontsize=6, loc="lower left")
    axs[0].set_yticks(y); axs[0].set_yticklabels(R.label, fontsize=6); axs[0].invert_yaxis()
    for a in axs: a.grid(axis="y", visible=False)
    save(fig, "fig6_robustness"); return R


if __name__ == "__main__":
    import sys
    sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    fig1(); F = fig2(); print(F.round(1).to_string()); fig3(); fig4(); fig5(); R = fig6(); print(R.round(2).to_string())
