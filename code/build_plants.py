"""Build plant-level water-consumption intensity, CO2 intensity, location, basin and
monthly scarcity factors from public EIA (via PUDL) and WRI Aqueduct 3.0 data.

Outputs (per year Y):
  out/plants_Y.parquet         one row per plant: BA, lat/lon, pfaf_id, water intensity (gal/MWh)
  out/plant_month_Y.parquet    plant x month: net gen by fuel class, CO2 (t), water (gal), WSI
  out/ba_fuel_month_Y.parquet  BA x fuel class x month average intensities (for average accounting)
"""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os
import sys, numpy as np, pandas as pd, geopandas as gpd

Y = int(sys.argv[1]) if len(sys.argv) > 1 else 2023
D = WORK + "/data"; P = f"{D}/pudl"; O = os.environ.get("OUTDIR", WORK + "/out")
import os; os.makedirs(O, exist_ok=True)

# EPA default CO2 factors (kg CO2 / mmBtu), 40 CFR 98 Table C-1 (fuel-class averages)
CO2_KG_PER_MMBTU = {"coal": 95.52, "gas": 53.06, "oil": 74.0, "waste": 90.7, "other": 0.0}
FUELCLASS = {"coal": "coal", "gas": "gas", "oil": "oil", "nuclear": "nuclear", "hydro": "hydro",
             "wind": "wind", "solar": "solar", "waste": "other", "other": "other"}
THERMAL_PM_STEAM = {"ST", "CA", "CS", "CT"}  # prime movers that share a steam cycle / cooling system

def wsi_pfister(wta):
    """Pfister et al. (2009, ES&T) water stress index from withdrawal-to-availability ratio."""
    wta = np.clip(np.asarray(wta, float), 0, None)
    return 1.0 / (1.0 + np.exp(-6.4 * wta) * (1.0 / 0.01 - 1.0))

# ---------------- plants: location + BA ----------------
ent = pd.read_parquet(f"{P}/core_eia__entity_plants.parquet",
                      columns=["plant_id_eia", "plant_name_eia", "state", "latitude", "longitude"])
scd = pd.read_parquet(f"{P}/core_eia860__scd_plants.parquet",
                      columns=["plant_id_eia", "report_date", "balancing_authority_code_eia"])
scd["y"] = pd.to_datetime(scd.report_date).dt.year
scd = scd[scd.y <= Y].sort_values("y").groupby("plant_id_eia").last().reset_index()
plants = ent.merge(scd[["plant_id_eia", "balancing_authority_code_eia"]], on="plant_id_eia", how="left")
plants = plants.rename(columns={"balancing_authority_code_eia": "ba"})

# ---------------- monthly generation and fuel by plant ----------------
gf = pd.read_parquet(f"{P}/core_eia923__monthly_generation_fuel.parquet")
_nuc = pd.read_parquet(f"{P}/core_eia923__monthly_generation_fuel_nuclear.parquet")
gf = pd.concat([gf, _nuc[[c for c in gf.columns if c in _nuc.columns]]], ignore_index=True)
gf["date"] = pd.to_datetime(gf.report_date); gf = gf[gf.date.dt.year == Y].copy()
gf["month"] = gf.date.dt.month
gf["fc"] = gf.fuel_type_code_pudl.map(FUELCLASS).fillna("other")
gf["co2_t"] = gf.fuel_consumed_for_electricity_mmbtu.fillna(0) * gf.fc.map(CO2_KG_PER_MMBTU).fillna(0) / 1000.0
gf["gen"] = gf.net_generation_mwh.fillna(0)
gf["steam_gen"] = np.where(gf.prime_mover_code.isin(THERMAL_PM_STEAM), gf.gen, 0.0)

# ---------------- cooling water consumption by plant-month ----------------
cw = pd.read_parquet(f"{P}/_core_eia923__monthly_cooling_system_information.parquet")
cw["date"] = pd.to_datetime(cw.report_date); cw = cw[cw.date.dt.year == Y].copy()
cw["month"] = cw.date.dt.month
cwm = cw.groupby(["plant_id_eia", "month"]).agg(
    cons_gal=("monthly_total_consumption_volume_gallons", lambda s: s.sum(min_count=1)),
    wd_gal=("monthly_total_withdrawal_volume_gallons", lambda s: s.sum(min_count=1)),
    ctype=("cooling_type", lambda s: ",".join(sorted(set(map(str, s.dropna())))))).reset_index()

# plant annual steam-cycle generation and dominant fuel class
pa = gf.groupby("plant_id_eia").agg(gen=("gen", "sum"), steam_gen=("steam_gen", "sum")).reset_index()
dom = (gf.groupby(["plant_id_eia", "fc"]).gen.sum().reset_index()
         .sort_values("gen").groupby("plant_id_eia").last().reset_index()[["plant_id_eia", "fc"]])
pa = pa.merge(dom, on="plant_id_eia", how="left")
WMET = os.environ.get("WATER_METRIC", "consumption")   # "withdrawal": withdrawal volumes instead of consumption (sensitivity)
if WMET == "withdrawal": cwm["cons_gal"] = cwm["wd_gal"]
WI_CAP = 100000.0 if WMET == "withdrawal" else 3000.0
ca = cwm.groupby("plant_id_eia").agg(cons_gal=("cons_gal", lambda s: s.sum(min_count=1)),
                                     ctype=("ctype", "first")).reset_index()
pa = pa.merge(ca, on="plant_id_eia", how="left")
# intensity referenced to all thermal (steam-cycle) generation at the plant (gal/MWh)
pa["wi_raw"] = np.where(pa.steam_gen > 1000, pa.cons_gal / pa.steam_gen, np.nan)
pa.loc[(pa.wi_raw < 0) | (pa.wi_raw > WI_CAP), "wi_raw"] = np.nan  # implausible reports
# fallback: national median by fuel class among plants with valid reports
FILLQ = float(os.environ.get("FILLQ", "0.5"))
# dry-cooled plants (EIA-923 cooling type DC only) consume almost no cooling water and often report none;
# they are filled with the dry-cooling value (Macknick et al. 2012, ~2 gal/MWh), not the wet-cooled median
DRY_WI = float(os.environ.get("DRY_WI", "2.0"))
_ce = pd.read_parquet(f"{P}/_core_eia860__cooling_equipment.parquet",
                      columns=["plant_id_eia", "report_date"] + [f"cooling_type_{i}" for i in range(1, 5)])
_ce = _ce[pd.to_datetime(_ce.report_date).dt.year <= Y]
_ce = _ce[pd.to_datetime(_ce.report_date).dt.year == pd.to_datetime(_ce.report_date).dt.year.max()]
_t860 = (_ce.melt(id_vars="plant_id_eia", value_vars=[f"cooling_type_{i}" for i in range(1, 5)]).dropna()
           .groupby("plant_id_eia").value.agg(lambda v: ",".join(sorted(set(map(str, v))))))
pa["ctype860"] = pa.plant_id_eia.map(_t860)
_dry = lambda c: isinstance(c, str) and c != "" and set(c.split(",")) == {"DC"}
pa["dry_only"] = [(_dry(a) if isinstance(a, str) and a != "" else _dry(b)) for a, b in zip(pa.ctype, pa.ctype860)]
med = pa[pa.wi_raw.notna() & (pa.steam_gen > 1e4) & ~pa.dry_only].groupby("fc").wi_raw.quantile(FILLQ)
pa["wi_steam"] = pa.wi_raw
miss = pa.wi_steam.isna() & (pa.steam_gen > 0) & pa.fc.isin(["coal", "gas", "oil", "nuclear", "other"])
pa.loc[miss, "wi_steam"] = pa.loc[miss, "fc"].map(med)
pa.loc[miss & pa.dry_only, "wi_steam"] = DRY_WI
print("dry-only plants filled with dry value:", int((miss & pa.dry_only).sum()),
      "steam-gen share:", round(pa.loc[miss & pa.dry_only, "steam_gen"].sum() / pa.steam_gen.sum(), 3))
pa["wi_steam"] = pa.wi_steam.fillna(0.0)
pa["wi_filled"] = miss
# freshwater share: plants cooled only with saline/brackish water do not draw on freshwater basins
ce = pd.read_parquet(f"{P}/_core_eia860__cooling_equipment.parquet", columns=["plant_id_eia", "report_date", "water_type_code"])
ce = ce[pd.to_datetime(ce.report_date).dt.year <= Y]
ce = ce[pd.to_datetime(ce.report_date).dt.year == pd.to_datetime(ce.report_date).dt.year.max()]
NONFRESH = ["SA", "BR"] + (["BE"] if os.environ.get("RECLAIMED", "fresh") == "zero" else [])   # BE: treated effluent (sensitivity)
ff = ce.assign(fresh=~ce.water_type_code.isin(NONFRESH)).groupby("plant_id_eia").fresh.mean().rename("fresh_frac")
pa = pa.merge(ff, on="plant_id_eia", how="left"); pa["fresh_frac"] = pa.fresh_frac.fillna(1.0)
pa["wi_steam"] = pa.wi_steam * pa.fresh_frac
# plant-level intensity per MWh of total plant generation (CT/IC peakers ~0 cooling water)
pa["wi_plant"] = np.where(pa.gen > 0, pa.wi_steam * pa.steam_gen / pa.gen.clip(lower=1e-9), 0.0)
pa["wi_plant"] = pa.wi_plant.clip(0, WI_CAP)
# monthly plant intensities (sensitivity, env MONTHLY_WI=1): reported monthly volume / monthly steam-cycle generation
# where plausible, otherwise the annual intensity; per MWh of total plant generation like wi_plant
_g = gf.groupby(["plant_id_eia", "month"]).agg(gen_m=("gen", "sum"), steam_m=("steam_gen", "sum")).reset_index()
_g = _g.merge(cwm[["plant_id_eia", "month", "cons_gal"]], on=["plant_id_eia", "month"], how="left")
_g["wis_m"] = np.where(_g.steam_m > 100, _g.cons_gal / _g.steam_m.clip(lower=1e-9), np.nan)
_g.loc[(_g.wis_m < 0) | (_g.wis_m > WI_CAP), "wis_m"] = np.nan
_g = _g.merge(pa[["plant_id_eia", "wi_steam", "wi_plant", "fresh_frac", "wi_filled"]], on="plant_id_eia", how="left")
_g["wis_m"] = np.where(_g.wis_m.notna() & ~_g.wi_filled.fillna(False).astype(bool), _g.wis_m * _g.fresh_frac, _g.wi_steam)
_g["wim"] = np.where(_g.gen_m > 0, _g.wis_m * _g.steam_m / _g.gen_m.clip(lower=1e-9), _g.wi_plant).clip(0, WI_CAP)
_wim = _g.pivot(index="plant_id_eia", columns="month", values="wim")
for m in range(1, 13):
    pa[f"wim_{m:02d}"] = pa.plant_id_eia.map(_wim[m]) if m in _wim.columns else np.nan
    pa[f"wim_{m:02d}"] = pa[f"wim_{m:02d}"].fillna(pa.wi_plant)
_wsm = _g.set_index(["plant_id_eia", "month"]).wis_m
print("median steam-cycle intensity by fuel (gal/MWh):\n", med.round(0))

# ---------------- basins and monthly water stress ----------------
aq = gpd.read_file(f"{D}/aqueduct/y2019m07d12_rh_aqueduct30_data_download_monthly_v01.gpkg",
                   columns=["pfaf_id"] + [f"bws_{m:02d}_raw" for m in range(1, 13)])
plants = plants.dropna(subset=["latitude", "longitude"])
pg = gpd.GeoDataFrame(plants, geometry=gpd.points_from_xy(plants.longitude, plants.latitude), crs="EPSG:4326")
aq = aq.to_crs("EPSG:4326")
pj = gpd.sjoin(pg, aq, how="left", predicate="within").drop(columns=["index_right", "geometry"])
pj = pj.drop_duplicates("plant_id_eia")
plants = pd.DataFrame(pj).merge(pa, on="plant_id_eia", how="right")
for m in range(1, 13):
    plants[f"wsi_{m:02d}"] = wsi_pfister(plants[f"bws_{m:02d}_raw"].astype(float).fillna(0.0))
import stress_alt; plants = stress_alt.apply(plants, wsi_pfister)
plants.to_parquet(f"{O}/plants_{Y}.parquet")

# ---------------- plant x month x fuel-class table ----------------
pm = gf.groupby(["plant_id_eia", "month", "fc"]).agg(gen=("gen", "sum"), steam_gen=("steam_gen", "sum"),
                                                    co2_t=("co2_t", "sum")).reset_index()
pm = pm.merge(plants[["plant_id_eia", "ba", "wi_steam", "pfaf_id", "latitude", "longitude"] +
                     [f"bws_{m:02d}_raw" for m in range(1, 13)] + [f"wsi_{m:02d}" for m in range(1, 13)]],
              on="plant_id_eia", how="left")
pm["water_gal"] = pm.wi_steam * pm.steam_gen.clip(lower=0)
if os.environ.get("MONTHLY_WI") == "1":
    _w = pd.Series(_wsm.reindex(list(zip(pm.plant_id_eia, pm.month))).values, index=pm.index)
    pm["water_gal"] = _w.fillna(pm.wi_steam) * pm.steam_gen.clip(lower=0)
HYDRO_EVAP_GAL_PER_MWH = 4491.0
pm["water_hy_gal"] = pm.water_gal + np.where(pm.fc == "hydro", HYDRO_EVAP_GAL_PER_MWH * pm.gen.clip(lower=0), 0.0)
pm["wsi"] = [r[f"wsi_{int(m):02d}"] for m, r in zip(pm.month, pm.to_dict("records"))]
pm["bws"] = [r[f"bws_{int(m):02d}_raw"] for m, r in zip(pm.month, pm.to_dict("records"))]
pm["swater_gal"] = pm.water_gal * pm.wsi.fillna(0)
pm["swater_hy_gal"] = pm.water_hy_gal * pm.wsi.fillna(0)
pm["swater_b_gal"] = pm.water_gal * pm.bws.astype(float).fillna(0).clip(0, 1)
pm = pm[["plant_id_eia", "ba", "month", "fc", "gen", "steam_gen", "co2_t", "water_gal", "swater_gal", "water_hy_gal", "swater_hy_gal", "swater_b_gal",
         "wsi", "bws", "pfaf_id", "latitude", "longitude"]]
pm.to_parquet(f"{O}/plant_month_{Y}.parquet")

# ---------------- BA x fuel x month average intensities ----------------
pos = pm[pm.gen > 0]
bf = pos.groupby(["ba", "fc", "month"]).agg(gen=("gen", "sum"), co2_t=("co2_t", "sum"),
                                            water_gal=("water_gal", "sum"), swater_gal=("swater_gal", "sum"),
                                            water_hy_gal=("water_hy_gal", "sum"), swater_hy_gal=("swater_hy_gal", "sum"),
                                            swater_b_gal=("swater_b_gal", "sum"),
                                            wsi_gen=("wsi", lambda s: np.average(s.fillna(0), weights=pos.loc[s.index, "gen"])))\
         .reset_index()
bf["co2_kg_per_mwh"] = 1000 * bf.co2_t / bf.gen
bf["water_L_per_mwh"] = 3.78541 * bf.water_gal / bf.gen
bf["swater_L_per_mwh"] = 3.78541 * bf.swater_gal / bf.gen
bf["swater_b_L_per_mwh"] = 3.78541 * bf.swater_b_gal / bf.gen
bf["water_hy_L_per_mwh"] = 3.78541 * bf.water_hy_gal / bf.gen
bf["swater_hy_L_per_mwh"] = 3.78541 * bf.swater_hy_gal / bf.gen
bf.to_parquet(f"{O}/ba_fuel_month_{Y}.parquet")
print(bf[bf.ba.isin(["PJM", "CISO"]) & (bf.month == 7)].round(2).to_string())
print("plants with basin:", plants.pfaf_id.notna().mean().round(3), "filled intensity share:", pa.wi_filled.mean().round(3))
