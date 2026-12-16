"""Future-grid factors from NREL Cambium 2022 (Mid-case, hourly, state level).

Average carbon: Cambium aer_gen_co2_c. Average water: Cambium hourly generation by technology x
technology water-consumption intensities of the hub's balancing authority (EIA-923 cooling data, base year).
Marginal factors, two routes:
  srmer: Cambium short-run marginal CO2 rate; marginal water inferred from that rate by linear
         interpolation between non-emitting (0 CO2, 0 water), the BA's gas fleet and its coal fleet
         (CO2 rate, water intensity) -- i.e. the water of the marginal generator implied by its CO2 rate.
  regr:  Siler-Evans regression (same estimator as for the historical data) of hourly changes in modelled
         fossil CO2 and cooling water on changes in modelled fossil generation, per state x season x hour.
Scarcity weights use the BA x fuel x month generator-basin weights of the base year.
"""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, zipfile, numpy as np, pandas as pd
R = os.environ.get("MWC_WORK", WORK)
ZIP = f"{R}/data/cambium/nrelcambium2022_2022__mid_case__all__hourly__states.zip"
HUB_STATE = {"N. Virginia": "VA", "Columbus OH": "OH", "Chicago": "IL", "Dallas": "TX", "Phoenix": "AZ", "Quincy WA": "WA",
             "Hillsboro OR": "OR", "Council Bluffs": "IA", "Atlanta": "GA", "Silicon Valley": "CA", "Reno": "NV",
             "Salt Lake City": "UT", "Charlotte": "NC", "Memphis": "TN", "Tulsa": "OK", "Las Vegas": "NV", "Denver": "CO",
             "San Antonio": "TX", "Abilene": "TX", "Albuquerque": "NM", "Cheyenne": "WY"}
TECH = {"coal_MWh": "coal", "coal-ccs_MWh": "coal", "gas-cc_MWh": "gas", "gas-cc-ccs_MWh": "gas", "gas-ct_MWh": None,
        "o-g-s_MWh": "oil", "nuclear_MWh": "nuclear", "biomass_MWh": "other", "beccs_MWh": "other", "geothermal_MWh": "other",
        "csp_MWh": "other"}
FOSSIL = ["coal_MWh", "coal-ccs_MWh", "gas-cc_MWh", "gas-cc-ccs_MWh", "gas-ct_MWh", "o-g-s_MWh"]
CO2 = {"coal": 1000.0, "gas": 400.0, "oil": 850.0, None: 600.0}   # only for the regr route's fossil CO2 if needed
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}
_z = None


def state_year(st, yr):
    global _z
    _z = _z or zipfile.ZipFile(ZIP)
    d = pd.read_csv(_z.open(f"hourly_state/Cambium22_MidCase_hourly_{st}_{yr}.csv"), skiprows=5)
    d["utc"] = pd.to_datetime(d.timestamp) + pd.Timedelta(hours=5)     # Cambium timestamps are EST
    return d


def intensities(bf, bas):
    """{fuel: (12,) arrays} of water, scarcity-weighted water and CO2 per MWh for a BA blend {ba: w}."""
    nat = bf.groupby(["fc", "month"]).apply(lambda d: pd.Series({c: np.average(d[c].fillna(0), weights=d.gen + 1e-9)
                                            for c in ["water_L_per_mwh", "swater_L_per_mwh", "co2_kg_per_mwh"]})).reset_index()
    out = {}
    for fc in ["coal", "gas", "oil", "nuclear", "other"]:
        acc = {k: np.zeros(12) for k in ["w", "s", "c"]}
        for ba, wt in bas.items():
            x = bf[(bf.ba == ba) & (bf.fc == fc)].set_index("month").reindex(range(1, 13))
            n = nat[nat.fc == fc].set_index("month").reindex(range(1, 13))
            ok = x.gen.fillna(0) > 0
            for k, c in [("w", "water_L_per_mwh"), ("s", "swater_L_per_mwh"), ("c", "co2_kg_per_mwh")]:
                acc[k] += wt * np.where(ok, x[c].fillna(0), n[c].fillna(0))
        out[fc] = acc
    return out


def hub_factors(site, bas, yr, bf, marg="srmer", idx=None, tz=None):
    d = state_year(HUB_STATE[site], yr)
    I = intensities(bf, bas)
    m = d.utc.dt.month.values - 1
    W = np.zeros(len(d)); Sw = np.zeros(len(d)); Wf = np.zeros(len(d)); Sf = np.zeros(len(d)); Cf = np.zeros(len(d)); Gf = np.zeros(len(d))
    for col, fc in TECH.items():
        if col not in d or fc is None: continue
        g = d[col].clip(lower=0).values
        W += g * I[fc]["w"][m]; Sw += g * I[fc]["s"][m]
        if col in FOSSIL:
            Wf += g * I[fc]["w"][m]; Sf += g * I[fc]["s"][m]; Cf += g * I[fc]["c"][m]
    for col in FOSSIL:
        if col in d: Gf += d[col].clip(lower=0).values
    if "gas-ct_MWh" in d: Cf += d["gas-ct_MWh"].clip(lower=0).values * 600.0
    gen = d.generation.replace(0, np.nan).values
    f = pd.DataFrame({"utc": d.utc, "aef": d.aer_gen_co2_c.values, "awf": W / gen, "aswf": Sw / gen})
    if marg == "srmer":
        r = d.srmer_co2_c.clip(lower=0).values
        cg, cc = I["gas"]["c"][m], I["coal"]["c"][m]
        wg, wc = I["gas"]["w"][m], I["coal"]["w"][m]; sg, sc = I["gas"]["s"][m], I["coal"]["s"][m]
        lo = np.clip(r / cg, 0, 1); hi = np.clip((r - cg) / (cc - cg), 0, 1)
        f["mef"] = r
        f["mwf"] = np.where(r <= cg, lo * wg, wg + hi * (wc - wg))
        f["mswf"] = np.where(r <= cg, lo * sg, sg + hi * (sc - sg))
    else:   # regression route
        lt = d.utc.dt.tz_localize("UTC").dt.tz_convert(tz)
        k = pd.DataFrame({"s": [SEASON[x] for x in lt.dt.month], "h": lt.dt.hour.values,
                          "dG": np.r_[np.nan, np.diff(Gf)], "dC": np.r_[np.nan, np.diff(Cf)],
                          "dW": np.r_[np.nan, np.diff(Wf)], "dS": np.r_[np.nan, np.diff(Sf)]}).dropna()
        def slope(g, y):
            x = g.dG.values; yy = g[y].values
            v = np.var(x)
            return float(np.cov(x, yy, bias=True)[0, 1] / v) if v > 1e-6 else 0.0
        co = {key: (slope(g, "dC"), slope(g, "dW"), slope(g, "dS")) for key, g in k.groupby(["s", "h"])}
        keys = list(zip([SEASON[x] for x in lt.dt.month], lt.dt.hour.values))
        arr = np.array([co.get(q, (0, 0, 0)) for q in keys])
        f["mef"], f["mwf"], f["mswf"] = np.clip(arr[:, 0], 0, None), np.clip(arr[:, 1], 0, None), np.clip(arr[:, 2], 0, None)
    f = f.set_index("utc")
    return f


def apply_cambium(out, SI, spec, ba_mix, bf):
    """Replace the grid parts of a factor cube with Cambium-year factors; keeps site PUE, direct water, site WSI."""
    yr, marg = int(spec["year"]), spec.get("marg", "srmer")
    T = out["carbon_avg"].shape[1]
    for s, st in SI.iterrows():
        bas = (ba_mix or {}).get(st.site, {st.ba: 1.0})
        f = hub_factors(st.site, bas, yr, bf, marg, tz=st.tz)
        v = {c: np.resize(f[c].fillna(0).values, T) for c in ["aef", "awf", "aswf", "mef", "mwf", "mswf"]}
        pue, dw, wsi = out["pue"][s], out["direct_water"][s], out["wsi_site"][s]
        out["carbon_avg"][s] = pue * v["aef"]; out["carbon_marg"][s] = pue * v["mef"]
        out["water_avg"][s] = pue * v["awf"] + dw; out["water_marg"][s] = pue * v["mwf"] + dw
        out["scar_site"][s] = (pue * v["awf"] + dw) * wsi
        out["scar_avg"][s] = pue * v["aswf"] + dw * wsi
        out["scar_marg"][s] = pue * v["mswf"] + dw * wsi
    return out
