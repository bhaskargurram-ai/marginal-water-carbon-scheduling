"""Hourly average and marginal carbon / water / scarcity-weighted-water factors per balancing authority.

Average (attributional) factors: EIA-930 hourly generation by fuel x BA-fuel-month intensities from
EIA-923 plant data (build_plants.py).
Marginal (consequential) factors: Siler-Evans-style regressions of hour-to-hour changes in CEMS
fossil CO2, cooling-water consumption and scarcity-weighted water on changes in fossil generation,
estimated per marginal region x season x local hour-of-day (with block-bootstrap uncertainty).
"""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os
import sys, numpy as np, pandas as pd, duckdb
Y = int(sys.argv[1]); R = WORK; O = os.environ.get("OUTDIR", f"{R}/out")
NBOOT = int(sys.argv[2]) if len(sys.argv) > 2 else 200
rng = np.random.default_rng(Y)

# marginal region pooling: hydro-dominated Pacific-Northwest BAs share one marginal pool
NW = ["BPAT", "PGE", "PACW", "GCPD", "CHPD", "DOPD", "PSEI", "AVA", "SCL", "TPWR", "IPCO", "NWMT"]
def mregion(ba): return "NWPOOL" if ba in NW else ba
TZ = {"PJM": "America/New_York", "MISO": "America/Chicago", "ERCO": "America/Chicago", "SWPP": "America/Chicago",
      "SOCO": "America/New_York", "CISO": "America/Los_Angeles", "TVA": "America/Chicago", "DUK": "America/New_York",
      "SRP": "America/Phoenix", "AZPS": "America/Phoenix", "NEVP": "America/Los_Angeles", "PACE": "America/Denver",
      "NWPOOL": "America/Los_Angeles", "GCPD": "America/Los_Angeles", "PGE": "America/Los_Angeles",
      "BPAT": "America/Los_Angeles", "NYIS": "America/New_York", "ISNE": "America/New_York", "PSCO": "America/Denver"}
BAS = ["PJM", "MISO", "ERCO", "SWPP", "SOCO", "CISO", "TVA", "DUK", "SRP", "NEVP", "PACE", "GCPD", "PGE", "AZPS",
       "BPAT", "NYIS", "ISNE", "PSCO"]
if os.environ.get("HUBS") == "ext":   # extended hub set (stressed western basins)
    BAS += ["PNM", "WACM"]; TZ.update({"PNM": "America/Denver", "WACM": "America/Denver"})
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}

con = duckdb.connect()
# ---------- average factors ----------
src_map = {"coal": "coal", "gas": "gas", "oil": "oil", "nuclear": "nuclear", "hydro": "hydro",
           "hydro_excluding_pumped_storage": "hydro", "solar": "solar", "wind": "wind",
           # EIA-930 relabelled these sources from July 2024 (no overlap with the old labels in any hour)
           "solar_w_integrated_battery_storage": "solar", "solar_wo_integrated_battery_storage": "solar",
           "wind_w_integrated_battery_storage": "wind", "wind_wo_integrated_battery_storage": "wind", "geothermal": "other",
           "other": "other", "unknown": "other"}
g = con.execute(f"""SELECT balancing_authority_code_eia AS ba, datetime_utc AS h, generation_energy_source AS src,
       coalesce(net_generation_adjusted_mwh, net_generation_reported_mwh) AS mwh
       FROM '{R}/data/pudl/core_eia930__hourly_net_generation_by_energy_source.parquet'
       WHERE year(datetime_utc) = {Y} AND balancing_authority_code_eia IN ({",".join(f"'{b}'" for b in BAS)})""").df()
g["fc"] = g.src.map(src_map); g = g[g.fc.notna()]
g["mwh"] = g.mwh.astype(float).clip(lower=0).fillna(0)
g = g.groupby(["ba", "h", "fc"]).mwh.sum().reset_index()
g["month"] = g.h.dt.month
bf = pd.read_parquet(f"{O}/ba_fuel_month_{Y}.parquet")
cols = ["co2_kg_per_mwh", "water_L_per_mwh", "swater_L_per_mwh", "swater_b_L_per_mwh", "water_hy_L_per_mwh", "swater_hy_L_per_mwh"]
# fallback for BA-fuel-months with no EIA-923 generation: national fuel-month average
nat = bf.groupby(["fc", "month"]).apply(lambda d: pd.Series({c: np.average(d[c].fillna(0), weights=d.gen) for c in cols})).reset_index()
g = g.merge(bf[["ba", "fc", "month"] + cols], on=["ba", "fc", "month"], how="left")
g = g.merge(nat.rename(columns={c: c + "_nat" for c in cols}), on=["fc", "month"], how="left")
for c in cols:
    g[c] = g[c].fillna(g[c + "_nat"]).fillna(0.0)
for c in cols:
    g[c + "_x"] = g[c] * g.mwh
avg = g.groupby(["ba", "h"]).agg(gen=("mwh", "sum"), **{c: (c + "_x", "sum") for c in cols}).reset_index()
for c in cols:
    avg[c] = avg[c] / avg.gen.replace(0, np.nan)
avg = avg.rename(columns={"co2_kg_per_mwh": "aef_c", "water_L_per_mwh": "awf", "swater_L_per_mwh": "aswf", "swater_b_L_per_mwh": "aswf_b",
                          "water_hy_L_per_mwh": "awf_hy", "swater_hy_L_per_mwh": "aswf_hy"})
avg.to_parquet(f"{O}/avg_factors_{Y}.parquet")

# ---------- marginal factors ----------
cb = pd.read_parquet(f"{O}/cems_ba_hourly_{Y}.parquet")
cb["mr"] = cb.ba.map(mregion)
cb = cb.groupby(["mr", "h"])[["g_mwh", "co2_t", "w_l", "sw_l", "swb_l"]].sum().reset_index()
dem = con.execute(f"""SELECT balancing_authority_code_eia AS ba, datetime_utc AS h,
        coalesce(demand_adjusted_mwh, demand_reported_mwh) AS d
        FROM '{R}/data/pudl/core_eia930__hourly_operations.parquet' WHERE year(datetime_utc)={Y}""").df()
dem["mr"] = dem.ba.map(mregion); dem = dem.groupby(["mr", "h"]).d.sum().reset_index()

WEST = {"AVA", "AZPS", "BANC", "BPAT", "CHPD", "CISO", "DOPD", "EPE", "GCPD", "IID", "IPCO", "LDWP", "NEVP", "NWMT",
        "PACE", "PACW", "PGE", "PNM", "PSCO", "PSEI", "SCL", "SRP", "TEPC", "TIDC", "TPWR", "WACM", "WALC", "WAUW",
        "GRID", "GWA", "WWA", "AVRN", "DEAA", "HGMA", "GRIF"}
def icx(ba): return "ERCOT" if ba == "ERCO" else ("WECC" if ba in WEST else "EAST")
cbi = pd.read_parquet(f"{O}/cems_ba_hourly_{Y}.parquet"); cbi["ic"] = cbi.ba.map(icx)
cbi = cbi.groupby(["ic", "h"])[["g_mwh", "co2_t", "w_l", "sw_l", "swb_l"]].sum().reset_index()
# net load (demand minus wind and solar) per marginal region
ws = con.execute(f"""SELECT balancing_authority_code_eia AS ba, datetime_utc AS h,
        sum(coalesce(net_generation_adjusted_mwh, net_generation_reported_mwh)) AS vre
        FROM '{R}/data/pudl/core_eia930__hourly_net_generation_by_energy_source.parquet'
        WHERE year(datetime_utc)={Y} AND generation_energy_source IN ('wind','solar','wind_w_integrated_battery_storage','wind_wo_integrated_battery_storage','solar_w_integrated_battery_storage','solar_wo_integrated_battery_storage') GROUP BY 1,2""").df()
ws["mr"] = ws.ba.map(mregion); ws = ws.groupby(["mr", "h"]).vre.sum().reset_index()
dem = dem.merge(ws, on=["mr", "h"], how="left"); dem["nl"] = dem.d - dem.vre.fillna(0)

def slopes(dx, dy):
    """OLS slope with intercept; returns slope."""
    X = np.column_stack([np.ones_like(dx), dx]); b, *_ = np.linalg.lstsq(X, dy, rcond=None); return b[1]

rows = []
MRS = sorted(set(mregion(b) for b in BAS))
for mr in MRS:
    d = cb[cb.mr == mr].set_index("h").sort_index()
    if len(d) < 1000:
        print("skip", mr, len(d)); continue
    full = pd.date_range(f"{Y}-01-01", f"{Y}-12-31 23:00", freq="h")
    d = d.reindex(full)
    dd = dem[dem.mr == mr].set_index("h").nl.reindex(full)
    di = cbi[cbi.ic == icx("PJM" if mr == "NWPOOL" and False else ("BPAT" if mr == "NWPOOL" else mr))].set_index("h").reindex(full)
    lt = full.tz_localize("UTC").tz_convert(TZ.get(mr, "America/New_York"))
    D = pd.DataFrame({"dg": d.g_mwh.diff(), "dc": d.co2_t.diff() * 1000, "dw": d.w_l.diff(), "dsw": d.sw_l.diff(), "dswb": d.swb_l.diff(),
                      "dd": dd.diff(), "dgi": di.g_mwh.diff(), "dci": di.co2_t.diff() * 1000, "dwi": di.w_l.diff(),
                      "dswi": di.sw_l.diff(), "hod": lt.hour, "season": [SEASON[m] for m in lt.month],
                      "day": lt.normalize()}, index=full).dropna()
    for (s, hod), q in D.groupby(["season", "hod"]):
        if len(q) < 30: continue
        dg, days = q.dg.values, q.day.values
        est = {k: slopes(dg, q[k].values) for k in ["dc", "dw", "dsw", "dswb"]}
        estd = {k + "_dem": slopes(q.dd.values, q[k].values) for k in ["dc", "dw", "dsw"]}
        esti = {k: slopes(q.dgi.values, q[k + "i"].values) for k in ["dc", "dw", "dsw"]}
        r2 = np.corrcoef(dg, q.dc.values)[0, 1] ** 2
        bs = np.empty((NBOOT, 3)); n = len(q)
        for b in range(NBOOT):
            idx = rng.integers(0, n, n)
            for j, k in enumerate(["dc", "dw", "dsw"]):
                bs[b, j] = slopes(dg[idx], q[k].values[idx])
        rows.append(dict(mr=mr, season=s, hod=hod, n=n, mef_c=est["dc"], mwf=est["dw"], mswf=est["dsw"], mswf_b=est["dswb"],
                         mef_c_dem=estd["dc_dem"], mwf_dem=estd["dw_dem"], mswf_dem=estd["dsw_dem"], r2_c=r2,
                         mef_c_int=esti["dc"], mwf_int=esti["dw"], mswf_int=esti["dsw"],
                         mef_c_lo=np.percentile(bs[:, 0], 2.5), mef_c_hi=np.percentile(bs[:, 0], 97.5),
                         mwf_lo=np.percentile(bs[:, 1], 2.5), mwf_hi=np.percentile(bs[:, 1], 97.5),
                         mswf_lo=np.percentile(bs[:, 2], 2.5), mswf_hi=np.percentile(bs[:, 2], 97.5),
                         boot_c=bs[:, 0].astype(np.float32), boot_w=bs[:, 1].astype(np.float32),
                         boot_sw=bs[:, 2].astype(np.float32)))
M = pd.DataFrame(rows)
M.to_pickle(f"{O}/marg_factors_{Y}.pkl")
summ = M.groupby("mr")[["mef_c", "mef_c_dem", "mef_c_int", "mwf", "mwf_int", "mswf", "mswf_dem", "mswf_int", "r2_c"]].mean().round(1)
A = avg.assign(mr=avg.ba.map(mregion)).groupby("ba")[["aef_c", "awf", "aswf"]].mean().round(1)
print(summ); print(A)
