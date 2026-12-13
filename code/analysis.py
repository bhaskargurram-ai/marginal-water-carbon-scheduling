"""Pareto frontier (joint carbon + scarcity objective), load relocation diagnostics, signal correlations."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys, json, numpy as np, pandas as pd
import sim
O = WORK + "/out"
Y = int(sys.argv[1]) if len(sys.argv) > 1 else 2023
ARCH = sys.argv[2] if len(sys.argv) > 2 else "TOWER"
cube = sim.setup(Y, ARCH)
S, T = sim.S, sim.T
B = sim.B
base = sim.evaluate(np.full((S, T), B))
sites = cube["sites"].site.tolist()

# ---- (a) frontiers: consistent (marginal) objective vs conventional (average, site-basin) objective ----
rows = []
for fam, (ck, sk) in {"marginal": ("carbon_marg", "scar_marg"), "conventional": ("carbon_avg", "scar_site")}.items():
    nc, ns = cube[ck].mean(), cube[sk].mean()
    for lam in [0, 0.03, 0.1, 0.2, 0.3, 0.5, 0.75, 1, 1.5, 2, 3, 5, 10, 30, 1e3]:
        cost = cube[ck] / nc + lam * cube[sk] / ns
        for mode in ["spatiotemporal", "temporal"]:
            X = sim.schedule(cost, mode); ev = sim.evaluate(X)
            r = dict(family=fam, lam=lam, mode=mode, year=Y, arch=ARCH)
            r.update({f"d_{m}": (100 * (ev[m] - base[m]) / base[m] if base[m] else 0.0) for m in sim.METRICS})
            rows.append(r)
F = pd.DataFrame(rows); F.to_parquet(f"{O}/frontier_{Y}_{ARCH}.parquet")
print(F[F["mode"] == "spatiotemporal"][["family", "lam", "d_carbon_marg", "d_scar_marg", "d_carbon_avg", "d_scar_site", "d_water_marg"]].round(2).to_string())

# ---- (b) where does flexible load go? (spatiotemporal, energy share by site) ----
sh = {}
for pol, key in sim.POLICIES.items():
    X = sim.schedule(cube[key], "spatiotemporal"); sh[pol] = X.sum(1) / X.sum()
sh = pd.DataFrame(sh, index=sites); sh["baseline"] = 1 / S
sh.to_csv(f"{O}/site_share_{Y}_{ARCH}.csv")
print((100 * sh).round(1).to_string())

# ---- (c) hour-level correlation between carbon and water signals per site ----
cor = []
for s, nm in enumerate(sites):
    c = {k: cube[k][s] for k in ["carbon_avg", "carbon_marg", "water_avg", "water_marg", "scar_avg", "scar_marg", "direct_water"]}
    cor.append(dict(site=nm,
                    r_cavg_wavg=np.corrcoef(c["carbon_avg"], c["water_avg"])[0, 1],
                    r_cmarg_wmarg=np.corrcoef(c["carbon_marg"], c["water_marg"])[0, 1],
                    r_cavg_cmarg=np.corrcoef(c["carbon_avg"], c["carbon_marg"])[0, 1],
                    r_wavg_wmarg=np.corrcoef(c["water_avg"], c["water_marg"])[0, 1],
                    r_cavg_direct=np.corrcoef(c["carbon_avg"], c["direct_water"])[0, 1],
                    r_savg_smarg=np.corrcoef(c["scar_avg"], c["scar_marg"])[0, 1]))
cor = pd.DataFrame(cor); cor.to_csv(f"{O}/signal_corr_{Y}_{ARCH}.csv", index=False)
print(cor.round(2).to_string())
