"""Marginal factors with wind/solar and interchange controls (sensitivity, marg_spec="ctl").

Same hour-to-hour regression as factors.py, per region x season x local hour, but with the changes in the
region's wind plus solar generation and in its net interchange (EIA-930) as additional regressors:
dX = b dG + g1 dVRE + g2 dINT + a. The coefficient b is stored as mef_c_ctl, mwf_ctl, mswf_ctl."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, sys, numpy as np, pandas as pd, duckdb
Y = int(sys.argv[1]); R = os.environ.get("MWC_WORK", WORK); O = os.environ.get("OUTDIR", f"{R}/out")
NW = ["BPAT", "PGE", "PACW", "GCPD", "CHPD", "DOPD", "PSEI", "AVA", "SCL", "TPWR", "IPCO", "NWMT"]
TZ = {"PJM": "America/New_York", "MISO": "America/Chicago", "ERCO": "America/Chicago", "SWPP": "America/Chicago",
      "SOCO": "America/New_York", "CISO": "America/Los_Angeles", "TVA": "America/Chicago", "DUK": "America/New_York",
      "SRP": "America/Phoenix", "AZPS": "America/Phoenix", "NEVP": "America/Los_Angeles", "PACE": "America/Denver",
      "NWPOOL": "America/Los_Angeles", "NYIS": "America/New_York", "ISNE": "America/New_York", "PSCO": "America/Denver", "PNM": "America/Denver", "WACM": "America/Denver"}
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}
mreg = lambda b: "NWPOOL" if b in NW else b
con = duckdb.connect()
cb = pd.read_parquet(f"{O}/cems_ba_hourly_{Y}.parquet"); cb["mr"] = cb.ba.map(mreg)
cb = cb.groupby(["mr", "h"])[["g_mwh", "co2_t", "w_l", "sw_l"]].sum().reset_index()
ic = con.execute(f"""SELECT balancing_authority_code_eia AS ba, datetime_utc AS h, coalesce(interchange_adjusted_mwh, interchange_reported_mwh) AS ni
    FROM '{R}/data/pudl/core_eia930__hourly_operations.parquet' WHERE year(datetime_utc)={Y}""").df()
ic["mr"] = ic.ba.map(mreg); ic = ic.groupby(["mr", "h"]).ni.sum().reset_index()
ws = con.execute(f"""SELECT balancing_authority_code_eia AS ba, datetime_utc AS h,
        sum(coalesce(net_generation_adjusted_mwh, net_generation_reported_mwh)) AS vre
        FROM '{R}/data/pudl/core_eia930__hourly_net_generation_by_energy_source.parquet'
        WHERE year(datetime_utc)={Y} AND generation_energy_source IN ('wind','solar','wind_w_integrated_battery_storage','wind_wo_integrated_battery_storage','solar_w_integrated_battery_storage','solar_wo_integrated_battery_storage') GROUP BY 1,2""").df()
ws["mr"] = ws.ba.map(mreg); ws = ws.groupby(["mr", "h"]).vre.sum().reset_index()
M = pd.read_pickle(f"{O}/marg_factors_{Y}.pkl")
for c in ["mef_c_ctl", "mwf_ctl", "mswf_ctl"]: M[c] = np.nan
full = pd.date_range(f"{Y}-01-01", f"{Y}-12-31 23:00", freq="h")
def coef(X, y):
    X = np.column_stack([np.ones(len(y))] + X); b, *_ = np.linalg.lstsq(X, y, rcond=None); return b[1]
for mr in M.mr.unique():
    d = cb[cb.mr == mr].set_index("h").sort_index().reindex(full)
    v = ws[ws.mr == mr].set_index("h").vre.sort_index().reindex(full).fillna(0)
    n = ic[ic.mr == mr].set_index("h").ni.sort_index().reindex(full)
    lt = full.tz_localize("UTC").tz_convert(TZ.get(mr, "America/New_York"))
    D = pd.DataFrame({"dg": d.g_mwh.diff(), "dc": d.co2_t.diff() * 1000, "dw": d.w_l.diff(), "dsw": d.sw_l.diff(),
                      "dv": v.diff(), "dn": n.diff(), "hod": lt.hour, "season": [SEASON[m] for m in lt.month]}, index=full).dropna()
    for col in ["dv", "dn"]:   # EIA-930 reporting spikes
        z = (D[col] - D[col].mean()) / (D[col].std() + 1e-9); D = D[z.abs() < 5]
    for (s, h), q in D.groupby(["season", "hod"]):
        m = (M.mr == mr) & (M.season == s) & (M.hod == h)
        X = [q.dg.values, q.dv.values, q.dn.values]
        M.loc[m, "mef_c_ctl"] = coef(X, q.dc.values); M.loc[m, "mwf_ctl"] = coef(X, q.dw.values); M.loc[m, "mswf_ctl"] = coef(X, q.dsw.values)
M.to_pickle(f"{O}/marg_factors_{Y}.pkl")
print(M.groupby("mr")[["mef_c", "mef_c_ctl", "mwf", "mwf_ctl", "mswf", "mswf_ctl"]].mean().round(0).to_string())
