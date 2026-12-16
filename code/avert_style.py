"""AVERT-style benchmark of marginal factors (no regression).

Following EPA AVERT's logic, hours of each region and season are binned by total fossil generation
(20 equal-count bins); the mean CO2, cooling-water consumption and scarcity-weighted water of each bin
trace an empirical dispatch curve, whose local slope (central difference of bin means) is the marginal
factor at that load level. Averaging the slope over all hours gives a uniform-load marginal factor to
compare with the hour-to-hour regression estimates."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, sys, numpy as np, pandas as pd
Y = int(sys.argv[1]) if len(sys.argv) > 1 else 2023
O = os.environ.get("OUTDIR", WORK + "/out")
NW = ["BPAT", "PGE", "PACW", "GCPD", "CHPD", "DOPD", "PSEI", "AVA", "SCL", "TPWR", "IPCO", "NWMT"]
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}
cb = pd.read_parquet(f"{O}/cems_ba_hourly_{Y}.parquet")
cb["mr"] = cb.ba.where(~cb.ba.isin(NW), "NWPOOL")
cb = cb.groupby(["mr", "h"])[["g_mwh", "co2_t", "w_l", "sw_l"]].sum().reset_index()
cb["season"] = pd.to_datetime(cb.h).dt.month.map(SEASON)
M = pd.read_pickle(f"{O}/marg_factors_{Y}.pkl")
reg = M.groupby("mr")[["mef_c", "mwf", "mswf"]].mean()
rows = []
for mr, d in cb.groupby("mr"):
    if mr not in reg.index: continue
    acc = {"c": [], "w": [], "sw": []}
    for s, q in d.groupby("season"):
        q = q[q.g_mwh > 0]
        if len(q) < 200: continue
        q = q.assign(bin=pd.qcut(q.g_mwh.rank(method="first"), 20, labels=False))
        b = q.groupby("bin")[["g_mwh", "co2_t", "w_l", "sw_l"]].mean()
        g = b.g_mwh.values
        for k, col, sc in [("c", "co2_t", 1000.0), ("w", "w_l", 1.0), ("sw", "sw_l", 1.0)]:
            slope = np.gradient(b[col].values * sc, g)             # per MWh fossil
            acc[k].append(slope[q.bin.values])                      # each hour gets its bin's slope
    if not acc["c"]: continue
    rows.append(dict(mr=mr, mef_avert_style=np.mean(np.concatenate(acc["c"])), mwf_avert_style=np.mean(np.concatenate(acc["w"])),
                     mswf_avert_style=np.mean(np.concatenate(acc["sw"])), mef_reg=reg.loc[mr, "mef_c"], mwf_reg=reg.loc[mr, "mwf"],
                     mswf_reg=reg.loc[mr, "mswf"]))
R = pd.DataFrame(rows)
R.to_csv(f"{O}/avert_style_benchmark_{Y}.csv", index=False)
from scipy import stats
for k in ["mef", "mwf", "mswf"]:
    r = stats.pearsonr(R[f"{k}_reg"], R[f"{k}_avert_style"]); rs = stats.spearmanr(R[f"{k}_reg"], R[f"{k}_avert_style"])
    print(k, "pearson %.2f p=%.3g spearman %.2f median ratio reg/avert %.2f" % (r[0], r[1], rs[0], np.median(R[f"{k}_reg"] / R[f"{k}_avert_style"])))
print(R.round(0).to_string())
