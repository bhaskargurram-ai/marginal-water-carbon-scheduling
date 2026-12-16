"""Load-based interconnection marginal factors (sensitivity).

Regresses hour-to-hour changes in interconnection-wide CEMS fossil CO2, cooling-water consumption and
scarcity-weighted water on changes in interconnection-wide EIA-930 demand, per season x local hour of
the hub region. Adds columns mef_c_icl, mwf_icl, mswf_icl to marg_factors_Y.pkl (marg_spec="icl")."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, sys, numpy as np, pandas as pd, duckdb
Y = int(sys.argv[1]); R = os.environ.get("MWC_WORK", WORK); O = os.environ.get("OUTDIR", f"{R}/out")
NW = ["BPAT", "PGE", "PACW", "GCPD", "CHPD", "DOPD", "PSEI", "AVA", "SCL", "TPWR", "IPCO", "NWMT"]
TZ = {"PJM": "America/New_York", "MISO": "America/Chicago", "ERCO": "America/Chicago", "SWPP": "America/Chicago",
      "SOCO": "America/New_York", "CISO": "America/Los_Angeles", "TVA": "America/Chicago", "DUK": "America/New_York",
      "SRP": "America/Phoenix", "AZPS": "America/Phoenix", "NEVP": "America/Los_Angeles", "PACE": "America/Denver",
      "NWPOOL": "America/Los_Angeles", "NYIS": "America/New_York", "ISNE": "America/New_York", "PSCO": "America/Denver"}
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}
WEST = {"AVA", "AZPS", "BANC", "BPAT", "CHPD", "DOPD", "EPE", "GCPD", "IID", "IPCO", "LDWP", "NEVP", "NWMT",
        "PACE", "PACW", "PGE", "PNM", "PSCO", "PSEI", "SCL", "SRP", "TEPC", "TIDC", "TPWR", "WACM", "WALC", "WAUW",
        "GRID", "GWA", "WWA", "AVRN", "DEAA", "HGMA", "GRIF", "CISO"}
def icx(ba): return "ERCOT" if ba in ("ERCO", "ERCOT") else ("WECC" if ba in WEST or ba == "NWPOOL" else "EAST")
con = duckdb.connect()
cb = pd.read_parquet(f"{O}/cems_ba_hourly_{Y}.parquet"); cb["ic"] = cb.ba.map(icx)
cb = cb.groupby(["ic", "h"])[["co2_t", "w_l", "sw_l"]].sum().reset_index()
dem = con.execute(f"""SELECT balancing_authority_code_eia AS ba, datetime_utc AS h,
        coalesce(demand_adjusted_mwh, demand_reported_mwh) AS d
        FROM '{R}/data/pudl/core_eia930__hourly_operations.parquet' WHERE year(datetime_utc)={Y}""").df()
dem["ic"] = dem.ba.map(icx); dem = dem.groupby(["ic", "h"]).d.sum().reset_index()
full = pd.date_range(f"{Y}-01-01", f"{Y}-12-31 23:00", freq="h")
def slope(x, y):
    X = np.column_stack([np.ones_like(x), x]); b, *_ = np.linalg.lstsq(X, y, rcond=None); return b[1]
M = pd.read_pickle(f"{O}/marg_factors_{Y}.pkl")
for c in ["mef_c_icl", "mwf_icl", "mswf_icl"]: M[c] = np.nan
for mr in M.mr.unique():
    ic = icx(mr)
    c = cb[cb.ic == ic].set_index("h").sort_index().reindex(full)
    d = dem[dem.ic == ic].set_index("h").d.sort_index().reindex(full)
    lt = full.tz_localize("UTC").tz_convert(TZ.get(mr, "America/New_York"))
    D = pd.DataFrame({"dd": d.diff(), "dc": c.co2_t.diff() * 1000, "dw": c.w_l.diff(), "dsw": c.sw_l.diff(),
                      "hod": lt.hour, "season": [SEASON[m] for m in lt.month]}, index=full).dropna()
    # drop demand jumps beyond 5 sd (EIA-930 reporting errors)
    z = (D.dd - D.dd.mean()) / D.dd.std(); D = D[z.abs() < 5]
    for (s, h), q in D.groupby(["season", "hod"]):
        m = (M.mr == mr) & (M.season == s) & (M.hod == h)
        M.loc[m, "mef_c_icl"] = slope(q.dd.values, q.dc.values)
        M.loc[m, "mwf_icl"] = slope(q.dd.values, q.dw.values)
        M.loc[m, "mswf_icl"] = slope(q.dd.values, q.dsw.values)
M.to_pickle(f"{O}/marg_factors_{Y}.pkl")
print(M.groupby("mr")[["mef_c", "mef_c_int", "mef_c_icl", "mswf", "mswf_int", "mswf_icl"]].mean().round(0).to_string())
