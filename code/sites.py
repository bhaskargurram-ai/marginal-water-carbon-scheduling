"""Data-centre hub sites, hourly weather (NOAA ISD-Lite) and facility cooling models.

Cooling archetypes (IT load -> facility energy and on-site water):
  TOWER : chilled-water plant with evaporative cooling tower and water-side economiser
  ADIAB : air-side economiser with direct/adiabatic evaporative assist (hyperscale-style)
  DRY   : closed-loop dry coolers with mechanical trim (no on-site water)
"""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, gzip, numpy as np, pandas as pd, geopandas as gpd
R = WORK

SITES = pd.DataFrame([
    # name, BA, ISD station, lat, lon, tz
    ("N. Virginia", "PJM", "724030-93738", 39.04, -77.49, "America/New_York"),
    ("Columbus OH", "PJM", "724280-14821", 40.08, -82.81, "America/New_York"),
    ("Chicago", "PJM", "725300-94846", 41.88, -87.90, "America/Chicago"),
    ("Dallas", "ERCO", "722590-03927", 32.90, -97.00, "America/Chicago"),
    ("Phoenix", "SRP", "722780-23183", 33.40, -111.70, "America/Phoenix"),
    ("Quincy WA", "GCPD", "727827-24110", 47.23, -119.85, "America/Los_Angeles"),
    ("Hillsboro OR", "PGE", "726986-94261", 45.54, -122.94, "America/Los_Angeles"),
    ("Council Bluffs", "MISO", "725500-14942", 41.26, -95.86, "America/Chicago"),
    ("Atlanta", "SOCO", "722190-13874", 33.75, -84.39, "America/New_York"),
    ("Silicon Valley", "CISO", "724945-23293", 37.37, -121.92, "America/Los_Angeles"),
    ("Reno", "NEVP", "724880-23185", 39.53, -119.80, "America/Los_Angeles"),
    ("Salt Lake City", "PACE", "725720-24127", 40.76, -111.90, "America/Denver"),
    ("Charlotte", "DUK", "723140-13881", 35.20, -80.85, "America/New_York"),
    ("Memphis", "TVA", "723340-13893", 35.10, -90.00, "America/Chicago"),
    ("Tulsa", "SWPP", "723560-13968", 36.30, -95.30, "America/Chicago"),
], columns=["site", "ba", "station", "lat", "lon", "tz"])
if os.environ.get("HUBS") == "ext":   # extended hub set: additional data-centre hubs in water-stressed basins
    SITES = pd.concat([SITES, pd.DataFrame([
        ("Las Vegas", "NEVP", "723860-23169", 36.07, -115.16, "America/Los_Angeles"),
        ("Denver", "PSCO", "725650-03017", 39.85, -104.66, "America/Denver"),
        ("San Antonio", "ERCO", "722530-12921", 29.54, -98.48, "America/Chicago"),
        ("Abilene", "ERCO", "722660-13962", 32.41, -99.68, "America/Chicago"),
        ("Albuquerque", "PNM", "723650-23050", 35.04, -106.62, "America/Denver"),
        ("Cheyenne", "WACM", "725640-24018", 41.16, -104.81, "America/Denver"),
    ], columns=SITES.columns)], ignore_index=True)


def wsi_pfister(wta):
    wta = np.clip(np.asarray(wta, float), 0, None)
    return 1.0 / (1.0 + np.exp(-6.4 * wta) * (1.0 / 0.01 - 1.0))


def site_basins():
    aq = gpd.read_file(f"{R}/data/aqueduct/y2019m07d12_rh_aqueduct30_data_download_monthly_v01.gpkg",
                       columns=["pfaf_id"] + [f"bws_{m:02d}_raw" for m in range(1, 13)])
    pg = gpd.GeoDataFrame(SITES, geometry=gpd.points_from_xy(SITES.lon, SITES.lat), crs="EPSG:4326")
    j = gpd.sjoin(pg, aq.to_crs("EPSG:4326"), how="left", predicate="within").drop_duplicates("site")
    out = pd.DataFrame(j.drop(columns=["geometry", "index_right"]))
    for m in range(1, 13):
        out[f"wsi_{m:02d}"] = wsi_pfister(out[f"bws_{m:02d}_raw"].astype(float).fillna(0))
    import stress_alt
    return stress_alt.apply(out, wsi_pfister, latc="lat", lonc="lon")


def read_isd(station, year):
    """ISD-Lite hourly: air temperature and dew point (deg C), sea-level pressure (hPa)."""
    rows = []
    with gzip.open(f"{R}/data/isd/{station}-{year}.gz", "rt") as f:
        for line in f:
            p = line.split()
            rows.append((int(p[0]), int(p[1]), int(p[2]), int(p[3]), int(p[4]), int(p[5]), int(p[6])))
    d = pd.DataFrame(rows, columns=["y", "m", "d", "h", "t", "td", "slp"]).replace(-9999, np.nan)
    d.index = pd.to_datetime(dict(year=d.y, month=d.m, day=d.d, hour=d.h))
    d = d[~d.index.duplicated()]
    full = pd.date_range(f"{year}-01-01", f"{year}-12-31 23:00", freq="h")
    d = d.reindex(full)
    out = pd.DataFrame({"tdb": d.t / 10, "tdp": d.td / 10, "p": d.slp / 10}, index=full)
    out = out.interpolate(limit_direction="both")
    out["p"] = out.p.fillna(1013.25)
    return out


def wet_bulb(tdb, tdp):
    """Stull (2011) wet-bulb from dry-bulb and relative humidity (from dew point)."""
    es = lambda T: 6.112 * np.exp(17.67 * T / (T + 243.5))
    rh = np.clip(100 * es(tdp) / es(tdb), 1, 100)
    return (tdb * np.arctan(0.151977 * np.sqrt(rh + 8.313659)) + np.arctan(tdb + rh) - np.arctan(rh - 1.676331)
            + 0.00391838 * rh ** 1.5 * np.arctan(0.023101 * rh) - 4.686035)


H_FG = 2.43e6  # J/kg latent heat of vaporisation near 30 C


def cooling(tdb, twb, arch="TOWER", cycles=5.0, evap_frac_mode="temp"):
    """Return (PUE, on-site water consumption in L per kWh of IT energy) for each hour.

    TOWER: heat rejected = IT + chiller compressor work; evaporated fraction of rejected heat rises with
      dry-bulb temperature (0.6 at <=0 C to 0.95 at >=35 C; 'const' mode uses 0.8); blowdown via cycles of
      concentration N adds a factor N/(N-1). Chiller COP declines with wet bulb; full water-side economiser
      below 10 C wet bulb, linear blend to full mechanical cooling at 16 C.
    ADIAB: outside air below 24 C dry bulb needs no water; above it, direct evaporative cooling brings supply
      air towards 24 C with 85% saturation effectiveness (water = sensible heat removed / h_fg); if the wet-bulb
      limit prevents reaching 24 C, compressor trim makes up the difference (no water).
    DRY: dry coolers with compressor trim above 20 C dry bulb; zero on-site water.
    """
    tdb = np.asarray(tdb, float); twb = np.asarray(twb, float)
    if arch == "TOWER":
        econ = np.clip((16.0 - twb) / 6.0, 0, 1)             # share of hours' load on free cooling
        cop = np.clip(7.5 - 0.18 * (twb - 10.0), 3.0, 7.5)
        mech = (1 - econ) * (1.0 / cop)                       # chiller kWh per kWh IT
        aux = 0.04 + 0.02 * (1 - econ)                        # pumps, tower fans, UPS/distribution losses
        pue = 1.06 + mech + aux
        f = 0.8 if evap_frac_mode == "const" else np.clip(0.6 + 0.01 * tdb, 0.6, 0.95)
        heat_kwh = 1.0 + mech
        water = heat_kwh * 3.6e6 * f / H_FG * cycles / (cycles - 1.0)   # kg == L per kWh IT
        return pue, water
    if arch == "ADIAB":
        target = 24.0
        need = np.clip(tdb - target, 0, None)
        reach = 0.85 * np.clip(tdb - twb, 0, None)
        dT_evap = np.minimum(need, reach)
        # air mass flow per kWh IT: delta-T across servers 12 K, cp 1006 J/kgK
        m_air = 3.6e6 / (1006 * 12.0)
        water = m_air * 1006 * dT_evap / H_FG * 1.1          # 10% bleed
        trim = np.clip(need - dT_evap, 0, None) / 12.0 * (1 / 4.0)
        pue = 1.08 + trim + 0.02
        return pue, water
    if arch == "DRY":
        trim = np.clip((tdb - 20.0) / 15.0, 0, 1) * (1 / 3.5)
        pue = 1.10 + trim + 0.03
        return pue, np.zeros_like(tdb)
    raise ValueError(arch)


if __name__ == "__main__":
    sb = site_basins()
    print(sb[["site", "ba", "pfaf_id", "bws_07_raw", "wsi_07", "wsi_01"]])
    for arch in ["TOWER", "ADIAB", "DRY"]:
        res = []
        for _, s in SITES.iterrows():
            w = read_isd(s.station, 2023); twb = wet_bulb(w.tdb.values, w.tdp.values)
            pue, wat = cooling(w.tdb.values, twb, arch)
            res.append((s.site, pue.mean().round(3), wat.mean().round(3), wat.max().round(2)))
        print(arch, res)
