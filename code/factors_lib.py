"""Assemble per-site, per-hour cost cube (per MWh of IT energy) under each accounting convention."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os
import numpy as np, pandas as pd
from sites import SITES, site_basins, read_isd, wet_bulb, cooling, wsi_pfister

O = os.environ.get("OUTDIR", WORK + "/out")
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA",
          9: "SON", 10: "SON", 11: "SON"}
NW = ["BPAT", "PGE", "PACW", "GCPD", "CHPD", "DOPD", "PSEI", "AVA", "SCL", "TPWR", "IPCO", "NWMT"]
_cache = {}


def load_factor_cube(Y, arch="TOWER", hydro=False, stress="pfister", marg_spec="gen", nboot=100,
                     evap_mode="temp", sites=None, ba_map=None, arch_map=None, curtail=None, ba_mix=None, cambium=None):
    # ba_mix: {site: {BA: weight}} blends the average and marginal factors of several BAs for a hub
    #         (hub load split between utilities; point estimates only, nboot must be 0)
    # ba_map: {site: BA} uses another BA's average and marginal factors for a hub (stress test)
    # arch_map: {site: archetype} overrides the cooling archetype for a hub
    # curtail: {mr: [first_hour, last_hour, [seasons]]} sets marginal factors to zero in those
    #          local hours (bound for curtailed renewables on the margin)
    key = (Y, arch, hydro, stress, marg_spec, nboot, evap_mode, tuple(sites) if sites else None,
           str(ba_map), str(arch_map), str(curtail), str(ba_mix), str(cambium))
    if key in _cache: return _cache[key]
    SI = SITES if sites is None else SITES[SITES.site.isin(sites)].reset_index(drop=True)
    idx = pd.date_range(f"{Y}-01-01", f"{Y}-12-31 23:00", freq="h")
    T, S = len(idx), len(SI)
    avg = pd.read_parquet(f"{O}/avg_factors_{Y}.parquet")
    M = pd.read_pickle(f"{O}/marg_factors_{Y}.pkl")
    sb = site_basins().set_index("site")
    out = {k: np.zeros((S, T)) for k in ["carbon_avg", "carbon_marg", "water_avg", "water_marg", "direct_water",
                                         "scar_site", "scar_avg", "scar_marg", "energy", "pue", "wsi_site"]}
    nb = min(nboot, len(M.boot_c.iloc[0])) if nboot else 0
    boot = {k: np.zeros((nb, S, T), dtype=np.float32) for k in ["carbon", "water", "scar"]} if nb else None
    sfx = "_hy" if hydro else ""
    for s, st in SI.iterrows():
        w = read_isd(st.station, Y); twb = wet_bulb(w.tdb.values, w.tdp.values)
        _arch = (arch_map or {}).get(st.site, arch)
        pue, dw = cooling(w.tdb.values, twb, _arch, evap_frac_mode=evap_mode)   # L per kWh IT
        dw = dw * 1000.0                                                        # L per MWh IT
        _ba = (ba_map or {}).get(st.site, st.ba)
        a = avg[avg.ba == _ba].drop(columns="ba").set_index("h").astype(float).reindex(idx).interpolate(limit_direction="both")
        mr = "NWPOOL" if _ba in NW else _ba
        lt = idx.tz_localize("UTC").tz_convert(st.tz)
        mm = M[M.mr == mr].set_index(["season", "hod"])
        keys = list(zip([SEASON[m] for m in lt.month], lt.hour))
        sel = mm.reindex(keys)
        sfx2 = {"gen": "", "dem": "_dem", "netload": "_dem", "int": "_int", "icl": "_icl", "ctl": "_ctl"}[marg_spec]
        mef, mwf, mswf = sel["mef_c" + sfx2].values.copy(), sel["mwf" + sfx2].values.copy(), sel["mswf" + sfx2].values.copy()
        if ba_mix and st.site in ba_mix:
            assert not nboot, "ba_mix supports point estimates only"
            a = sum(wt * avg[avg.ba == b].drop(columns="ba").set_index("h").astype(float).reindex(idx).interpolate(limit_direction="both")
                    for b, wt in ba_mix[st.site].items())
            mef = mwf = mswf = 0
            for b, wt in ba_mix[st.site].items():
                sb_ = M[M.mr == ("NWPOOL" if b in NW else b)].set_index(["season", "hod"]).reindex(keys)
                mef = mef + wt * sb_["mef_c" + sfx2].values; mwf = mwf + wt * sb_["mwf" + sfx2].values; mswf = mswf + wt * sb_["mswf" + sfx2].values
        zmask = np.zeros(T, bool)
        if curtail and mr in curtail:
            h0, h1, seas = curtail[mr]
            zmask = np.array([(SEASON[m] in seas) and (h0 <= h <= h1) for m, h in zip(lt.month, lt.hour)])
            mef[zmask] = 0; mwf[zmask] = 0; mswf[zmask] = 0
        _gl = 1.0 / (1.0 - float(os.environ.get("TD_LOSS", "0")))   # delivery losses (sensitivity)
        if _gl != 1.0:
            mef = mef * _gl; mwf = mwf * _gl; mswf = mswf * _gl; a = a * _gl
        if stress == "pfister":
            wsi_m = np.array([sb.loc[st.site, f"wsi_{m:02d}"] for m in range(1, 13)])
        elif stress == "bws":   # raw baseline-water-stress ratio capped at 1
            wsi_m = np.clip(np.array([float(sb.loc[st.site, f"bws_{m:02d}_raw"]) for m in range(1, 13)]), 0, 1)
        wsi = wsi_m[idx.month - 1]
        awf, aswf = a["awf" + sfx].values, a["aswf" + sfx].values
        if stress == "bws":
            aswf = a["aswf_b"].values; mswf = sel["mswf_b"].values.copy(); mswf[zmask] = 0
        out["pue"][s] = pue; out["energy"][s] = pue
        out["carbon_avg"][s] = pue * a.aef_c.values
        out["carbon_marg"][s] = pue * mef
        out["direct_water"][s] = dw
        out["water_avg"][s] = pue * awf + dw
        out["water_marg"][s] = pue * mwf + dw
        out["wsi_site"][s] = wsi
        out["scar_site"][s] = (pue * awf + dw) * wsi            # conventional: all water charged to site basin
        out["scar_avg"][s] = pue * aswf + dw * wsi              # generator-basin, average
        out["scar_marg"][s] = pue * mswf + dw * wsi             # generator-basin, marginal (proposed)
        if nb:
            bc = np.stack(sel.boot_c.values)[:, :nb].T; bw = np.stack(sel.boot_w.values)[:, :nb].T
            bs = np.stack(sel.boot_sw.values)[:, :nb].T
            bc[:, zmask] = 0; bw[:, zmask] = 0; bs[:, zmask] = 0
            bc = bc * _gl; bw = bw * _gl; bs = bs * _gl
            boot["carbon"][:, s] = pue * bc; boot["water"][:, s] = pue * bw + dw; boot["scar"][:, s] = pue * bs + dw * wsi
    if cambium:   # future grid (NREL Cambium) in place of the base-year grid; base-year weather and cooling
        assert not nb, "cambium supports point estimates only"
        from cambium import apply_cambium
        apply_cambium(out, SI, cambium, ba_mix, pd.read_parquet(f"{O}/ba_fuel_month_{Y}.parquet"))
    out["idx"] = idx; out["sites"] = SI
    if nb: out["boot"] = boot
    _cache[key] = out
    return out
