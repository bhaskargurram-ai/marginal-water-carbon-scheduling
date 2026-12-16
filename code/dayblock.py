"""Joint day-block bootstrap of marginal factors.

Resamples whole local days (within each season, with replacement) once per draw and re-estimates all
24 hour-of-day slopes of a region from the same resampled days, so draws keep the correlation between
hours of the same day. Writes marg_factors_Y.pkl with joint draws (boot_c, boot_w, boot_sw) to OUTDIR_DB."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, sys, numpy as np, pandas as pd
Y = int(sys.argv[1]); B = int(sys.argv[2]) if len(sys.argv) > 2 else 200
O = os.environ.get("OUTDIR", WORK + "/out"); ODB = os.environ.get("OUTDIR_DB", WORK + "/out_dayblock")
os.makedirs(ODB, exist_ok=True)
NW = ["BPAT", "PGE", "PACW", "GCPD", "CHPD", "DOPD", "PSEI", "AVA", "SCL", "TPWR", "IPCO", "NWMT"]
TZ = {"PJM": "America/New_York", "MISO": "America/Chicago", "ERCO": "America/Chicago", "SWPP": "America/Chicago",
      "SOCO": "America/New_York", "CISO": "America/Los_Angeles", "TVA": "America/Chicago", "DUK": "America/New_York",
      "SRP": "America/Phoenix", "AZPS": "America/Phoenix", "NEVP": "America/Los_Angeles", "PACE": "America/Denver",
      "NWPOOL": "America/Los_Angeles", "NYIS": "America/New_York", "ISNE": "America/New_York", "PSCO": "America/Denver"}
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}
rng = np.random.default_rng(1000 + Y)
cb = pd.read_parquet(f"{O}/cems_ba_hourly_{Y}.parquet"); cb["mr"] = cb.ba.where(~cb.ba.isin(NW), "NWPOOL")
cb = cb.groupby(["mr", "h"])[["g_mwh", "co2_t", "w_l", "sw_l"]].sum().reset_index()
M = pd.read_pickle(f"{O}/marg_factors_{Y}.pkl")
full = pd.date_range(f"{Y}-01-01", f"{Y}-12-31 23:00", freq="h")
def slopes(x, y):   # x, y: (B, n) -> OLS slope with intercept per row
    xm = x - x.mean(1, keepdims=True); ym = y - y.mean(1, keepdims=True)
    return (xm * ym).sum(1) / (xm * xm).sum(1)
newb = {}
for mr in M.mr.unique():
    d = cb[cb.mr == mr].set_index("h").sort_index().reindex(full)
    lt = full.tz_localize("UTC").tz_convert(TZ.get(mr, "America/New_York"))
    D = pd.DataFrame({"dg": d.g_mwh.diff(), "dc": d.co2_t.diff() * 1000, "dw": d.w_l.diff(), "dsw": d.sw_l.diff(),
                      "hod": lt.hour, "season": [SEASON[m] for m in lt.month], "day": lt.tz_localize(None).normalize()}, index=full).dropna()
    for s, q in D.groupby("season"):
        days = np.array(sorted(q.day.unique())); nd = len(days)
        draws = rng.integers(0, nd, (B, nd))                   # same resampled days for all hours of a draw
        for h, qh in q.groupby("hod"):
            pos = {dd: i for i, dd in enumerate(qh.day.values)}
            idx_day = np.array([[pos.get(days[j], -1) for j in row] for row in draws])
            ok = idx_day >= 0
            n = ok.sum(1).min()
            idx = np.array([r[o][:n] for r, o in zip(idx_day, ok)])
            x = qh.dg.values[idx]
            newb[(mr, s, h)] = [slopes(x, qh[k].values[idx]).astype(np.float32) for k in ["dc", "dw", "dsw"]]
for col, j in [("boot_c", 0), ("boot_w", 1), ("boot_sw", 2)]:
    M[col] = [newb.get((r.mr, r.season, r.hod), [np.full(B, np.nan)] * 3)[j] for r in M.itertuples()]
for k, j in [("mef_c", 0), ("mwf", 1), ("mswf", 2)]:
    M[k + "_lo"] = [np.nanpercentile(v, 2.5) for v in M[["boot_c", "boot_w", "boot_sw"][j]]]
    M[k + "_hi"] = [np.nanpercentile(v, 97.5) for v in M[["boot_c", "boot_w", "boot_sw"][j]]]
M.to_pickle(f"{ODB}/marg_factors_{Y}.pkl")
for f in ["avg_factors", "cems_ba_hourly"]:
    p = f"{ODB}/{f}_{Y}.parquet"
    if not os.path.exists(p): os.symlink(f"{O}/{f}_{Y}.parquet", p)
w = M[M.mr == "SRP"][["mswf", "mswf_lo", "mswf_hi"]].mean(); print("SRP mean MSWF and joint 95% band:", w.round(0).to_dict())
