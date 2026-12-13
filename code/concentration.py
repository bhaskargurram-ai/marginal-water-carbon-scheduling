import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys, numpy as np, pandas as pd
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import sim
from sites import SITES
sim.setup(2023, "TOWER", 0.3, 24, 0.5, nboot=0)
names = list(SITES.site)
B = np.full((sim.S, sim.T), sim.B)
rows = []
for pol in ["C-avg", "C-marg", "S-marg"]:
    X = sim.schedule(sim.cube[sim.POLICIES[pol]], "spatiotemporal")
    for m in ["scar_marg", "carbon_marg"]:
        c = sim.cube[m]; tot0 = (c * B).sum()
        per = ((c * X).sum(1) - (c * B).sum(1)) / tot0 * 100
        print(pol, m, "check", round(per.sum(),2), round(100*((c*X).sum()-tot0)/tot0,2))
        for n, v in zip(names, per):
            rows.append(dict(policy=pol, metric=m, site=n, contrib_pct=v))
df = pd.DataFrame(rows); df.to_csv(WORK + "/out/hub_contrib_2023_TOWER.csv", index=False)
for (pol, m), g in df.groupby(["policy", "metric"]):
    g = g.sort_values("contrib_pct", key=abs, ascending=False)
    tot = g.contrib_pct.sum(); pos = g[g.contrib_pct > 0].contrib_pct.sum()
    print(pol, m, "total %.2f" % tot, "gross+ %.2f" % pos, "| top3:", [(r.site, round(r.contrib_pct, 2)) for r in g.head(3).itertuples()])
