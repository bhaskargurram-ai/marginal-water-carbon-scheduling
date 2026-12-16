"""Aggregate EPA CEMS unit-hour data to BA-hour totals of fossil gross load, CO2, and
(scarcity-weighted) cooling-water consumption, using plant intensities from build_plants.py."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os
import sys, duckdb, pandas as pd, numpy as np
Y = int(sys.argv[1]); R = WORK + ""; O = os.environ.get("OUTDIR", f"{R}/out")
pl = pd.read_parquet(f"{O}/plants_{Y}.parquet")
keep = ["plant_id_eia", "ba", "wi_plant", "gen", "pfaf_id"] + [f"wim_{m:02d}" for m in range(1, 13)] + [f"wsi_{m:02d}" for m in range(1, 13)] + [f"bws_{m:02d}_raw" for m in range(1, 13)]
pl = pl[keep].copy()
pl["wi_plant"] = pl.wi_plant.fillna(0.0)
con = duckdb.connect(); con.execute("SET threads=4")
MONTHLY = os.environ.get("MONTHLY_WI") == "1"; NETGEN = os.environ.get("NETGEN") == "1"
wi_expr = ("CASE month(h) " + " ".join(f"WHEN {m} THEN pl.wim_{m:02d}" for m in range(1, 13)) + " END") if MONTHLY else "pl.wi_plant"
# gross-to-net (sensitivity, env NETGEN=1): scale each plant's CEMS gross load by its annual EIA-923 net / CEMS gross ratio
gross = duckdb.connect().execute(f"""SELECT plant_id_eia, sum(gross_load_mw * coalesce(operating_time_hours,1)) AS gross
    FROM '{R}/data/pudl/core_epacems__hourly_emissions.parquet' WHERE year = {Y} GROUP BY 1""").df()
pl = pl.merge(gross, on="plant_id_eia", how="left")
pl["ng"] = np.where(pl.gross > 0, (pl.gen / pl.gross).clip(0.80, 1.0), 0.95) if NETGEN else 1.0
pl["ng"] = pl["ng"].fillna(0.95) if NETGEN else 1.0
print("net/gross ratio, generation-weighted:", float((pl.ng * pl.gross.fillna(0)).sum() / pl.gross.fillna(0).sum()) if NETGEN else 1.0)
con.register("pl", pl)
wsi_case = "CASE month(h) " + " ".join(f"WHEN {m} THEN wsi_{m:02d}" for m in range(1, 13)) + " END"
bws_case = "CASE month(h) " + " ".join(f"WHEN {m} THEN bws_{m:02d}_raw" for m in range(1, 13)) + " END"
for m in range(1, 13): pl[f"bws_{m:02d}_raw"] = pl[f"bws_{m:02d}_raw"].astype(float)
q = f"""
WITH c AS (
  SELECT plant_id_eia, date_trunc('hour', operating_datetime_utc) AS h,
         sum(gross_load_mw * coalesce(operating_time_hours,1)) AS g_mwh,
         sum(coalesce(co2_mass_tons,0)) * 0.90718474 AS co2_t
  FROM '{R}/data/pudl/core_epacems__hourly_emissions.parquet'
  WHERE year = {Y} GROUP BY 1,2)
SELECT pl.ba, c.h, sum(g_mwh * pl.ng) AS g_mwh, sum(co2_t) AS co2_t,
       sum(g_mwh * pl.ng * {wi_expr} * 3.78541) AS w_l,
       sum(g_mwh * pl.ng * {wi_expr} * 3.78541 * coalesce({wsi_case},0)) AS sw_l,
       sum(g_mwh * pl.ng * {wi_expr} * 3.78541 * least(greatest(coalesce({bws_case},0),0),1)) AS swb_l,
       count(*) AS n_plants
FROM c JOIN pl USING (plant_id_eia)
WHERE pl.ba IS NOT NULL
GROUP BY 1,2 ORDER BY 1,2
"""
df = con.execute(q).df()
df.to_parquet(f"{O}/cems_ba_hourly_{Y}.parquet")
print(df.groupby("ba")[["g_mwh", "co2_t", "w_l", "sw_l"]].sum().sort_values("g_mwh", ascending=False).head(20)
      .assign(co2_kg_mwh=lambda d: 1000 * d.co2_t / d.g_mwh, w_l_mwh=lambda d: d.w_l / d.g_mwh,
              sw_l_mwh=lambda d: d.sw_l / d.g_mwh).round(1))
