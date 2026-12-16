"""Alternative water-stress indices for sensitivity runs (env STRESS_SRC).

aq30 (default): WRI Aqueduct 3.0 monthly baseline water stress (BWS), Pfister transform.
aq40: WRI Aqueduct 4.0 monthly BWS for the same HydroBASINS level-6 basins (pfaf_id), Pfister transform.
aware: AWARE 1.2 monthly characterization factors (WULCA, 0.1-100), assigned through the 0.5-degree
       WaterGAP basin grid published with AWARE 2.0 (Input/mapping/BasinGrid.csv); used directly as the weight.
"""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, glob, numpy as np, pandas as pd
R = WORK
SRC = os.environ.get("STRESS_SRC", "aq30")
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

def aq40_table():
    f = glob.glob(f"{R}/data/aq40/*/CVS/Aqueduct40_baseline_monthly_*.csv")[0]
    d = pd.read_csv(f, usecols=["pfaf_id"] + [f"bws_{m:02d}_raw" for m in range(1, 13)])
    return d.groupby("pfaf_id").first()

def aware_weights(lat, lon):
    """Monthly AWARE CF (12 columns) for arrays of lat/lon."""
    g = pd.read_csv(f"{R}/data/aware/BasinGrid.csv", usecols=["lon", "lat", "Basin_ID"])
    g["k"] = list(zip(np.round(g.lat * 4).astype(int), np.round(g.lon * 4).astype(int)))
    cell = dict(zip(g.k, g.Basin_ID))
    a = pd.read_excel(f"{R}/data/aware/aware12.xlsx", sheet_name="AWARE100").set_index("BAS34S_ID")
    lat = np.asarray(lat, float); lon = np.asarray(lon, float)
    out = np.full((len(lat), 12), np.nan)
    for i, (la, lo) in enumerate(zip(lat, lon)):
        if np.isnan(la) or np.isnan(lo): continue
        k = (int(round((np.floor(la * 2) / 2 + 0.25) * 4)), int(round((np.floor(lo * 2) / 2 + 0.25) * 4)))
        b = cell.get(k)
        if b is None or b not in a.index: continue
        v = a.loc[b, MON].values.astype(float); yr = float(a.loc[b, "YR_NONIRRI"])
        v[v < 0] = yr if yr >= 0 else np.nan
        out[i] = v
    return out

def apply(df, wsi_pfister, latc="latitude", lonc="longitude"):
    """Overwrite bws_MM_raw / wsi_MM of df (which has pfaf_id) according to STRESS_SRC."""
    if SRC == "aq40":
        t = aq40_table()
        for m in range(1, 13):
            c = f"bws_{m:02d}_raw"
            alt = df.pfaf_id.map(t[c])
            df[c] = alt.where(alt.notna() & (alt >= 0), df[c])
            df[f"wsi_{m:02d}"] = wsi_pfister(df[c].astype(float).fillna(0))
    elif SRC == "aware":
        w = aware_weights(df[latc].values, df[lonc].values)
        for m in range(1, 13):
            df[f"wsi_{m:02d}"] = np.nan_to_num(w[:, m - 1], nan=0.0)
    return df
