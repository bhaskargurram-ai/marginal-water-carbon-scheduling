"""Aggregate EPA CEMS unit-hour data to BA-hour totals of fossil gross load, CO2, and
(scarcity-weighted) cooling-water consumption, using plant intensities from build_plants.py."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os
import sys, duckdb, pandas as pd, numpy as np
Y = int(sys.argv[1]); R = WORK + ""; O = os.environ.get("OUTDIR", f"{R}/out")
pl = pd.read_parquet(f"{O}/plants_{Y}.parquet")
keep = ["plant_id_eia", "ba", "wi_plant", "pfaf_id"] + [f"wsi_{m:02d}" for m in range(1, 13)] + [f"bws_{m:02d}_raw" for m in range(1, 13)]
pl = pl[keep].copy()
pl["wi_plant"] = pl.wi_plant.fillna(0.0)
con = duckdb.connect(); con.execute("SET threads=4")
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
SELECT pl.ba, c.h, sum(g_mwh) AS g_mwh, sum(co2_t) AS co2_t,
       sum(g_mwh * pl.wi_plant * 3.78541) AS w_l,
       sum(g_mwh * pl.wi_plant * 3.78541 * coalesce({wsi_case},0)) AS sw_l,
       sum(g_mwh * pl.wi_plant * 3.78541 * least(greatest(coalesce({bws_case},0),0),1)) AS swb_l,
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
