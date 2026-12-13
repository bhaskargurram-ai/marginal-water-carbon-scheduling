import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys, numpy as np, pandas as pd
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import sim
from sites import SITES
rows = []
for drop in [None] + list(SITES.site):
    s = [x for x in SITES.site if x != drop]
    sim.setup(2023, "TOWER", 0.3, 24, 0.5, sites=s, nboot=0)
    B = np.full((sim.S, sim.T), sim.B); b = sim.evaluate(B)
    for pol in ["C-avg", "C-marg", "S-marg"]:
        e = sim.evaluate(sim.schedule(sim.cube[sim.POLICIES[pol]], "spatiotemporal"))
        rows.append(dict(dropped=drop or "none", policy=pol, **{f"d_{k}": 100 * (e[k] - b[k]) / b[k] for k in ["carbon_avg", "carbon_marg", "scar_site", "scar_marg"]}))
df = pd.DataFrame(rows); df.to_csv(WORK + "/out/loo_2023_TOWER.csv", index=False)
print(df.pivot(index="dropped", columns="policy", values="d_scar_marg").round(2).to_string())
print(df.pivot(index="dropped", columns="policy", values="d_carbon_marg").round(2).to_string())
