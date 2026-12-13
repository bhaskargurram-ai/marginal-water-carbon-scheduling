"""Fleet-composition Monte Carlo: random hub subsets and random hub sizes (Dirichlet), spatio-temporal
scheduling solved exactly (vectorized greedy continuous knapsack per window)."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import sys, numpy as np, pandas as pd
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from factors_lib import load_factor_cube
from sites import SITES
Y = int(sys.argv[1]) if len(sys.argv) > 1 else 2023
NDRAW = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
ALPHA, WIN, HEAD, TOT = 0.3, 24, 0.5, 1500.0
cube = load_factor_cube(Y, "TOWER", nboot=0)
S, T = cube["carbon_avg"].shape; nW = T // WIN; TT = nW * WIN
names = list(SITES.site)
POL = {"C-avg": "carbon_avg", "C-marg": "carbon_marg", "S-marg": "scar_marg"}
EV = ["carbon_avg", "carbon_marg", "scar_site", "scar_marg"]
C = {k: cube[k][:, :TT].reshape(S, nW, WIN).transpose(1, 0, 2).reshape(nW, S * WIN) for k in set(POL.values()) | set(EV)}

def schedule(cost, Bs):
    """cost [nW, S*WIN]; Bs [S] MW. Returns X [nW, S*WIN]."""
    base = np.repeat(Bs, WIN)[None, :] * (1 - ALPHA)
    room = np.repeat(Bs, WIN)[None, :] * (ALPHA + HEAD)
    flex = ALPHA * Bs.sum() * WIN
    order = np.argsort(cost, axis=1, kind="stable")
    r = np.take_along_axis(np.broadcast_to(room, cost.shape), order, 1)
    cum = np.cumsum(r, 1); add = np.clip(flex - (cum - r), 0, r)
    X = np.empty_like(cost); np.put_along_axis(X, order, base[0][order] + add if False else np.take_along_axis(np.broadcast_to(base, cost.shape), order, 1) + add, 1)
    return X

rng = np.random.default_rng(42)
rows = []
for d in range(NDRAW):
    k = rng.integers(5, S + 1)                      # fleet of 5-15 hubs
    idx = rng.choice(S, k, replace=False)
    w = rng.dirichlet(np.ones(k))
    Bs = np.zeros(S); Bs[idx] = w * TOT
    B0 = np.repeat(Bs, WIN)[None, :]
    base = {m: float((C[m] * B0).sum()) for m in EV}
    r = dict(draw=d, n_hubs=int(k), has_phx=bool(Bs[names.index("Phoenix")] > 0), w_phx=float(Bs[names.index("Phoenix")] / TOT))
    for p, key in POL.items():
        X = schedule(C[key], Bs)
        for m in EV:
            r[f"{p}|{m}"] = 100 * (float((C[m] * X).sum()) - base[m]) / base[m]
    rows.append(r)
df = pd.DataFrame(rows); df.to_csv(f"{WORK}/out/mc_fleet_{Y}.csv", index=False)
# sanity: equal fleet reproduces main result
Bs = np.full(S, 100.0); B0 = np.repeat(Bs, WIN)[None, :]
for p, key in POL.items():
    X = schedule(C[key], Bs)
    print("equal fleet", p, {m: round(100 * ((C[m] * X).sum() - (C[m] * B0).sum()) / (C[m] * B0).sum(), 2) for m in ["carbon_marg", "scar_marg"]})
for p in POL:
    s = df[f"{p}|scar_marg"]; c = df[f"{p}|carbon_marg"]
    print(p, "scar_marg median %.1f IQR [%.1f, %.1f] P(>0)=%.2f | carbon_marg median %.1f P(<0)=%.2f" % (s.median(), s.quantile(.25), s.quantile(.75), (s > 0).mean(), c.median(), (c < 0).mean()))
    for h in [True, False]:
        g = df[df.has_phx == h][f"{p}|scar_marg"]; print("   phx" if h else "   no-phx", len(g), "median %.1f P(>0)=%.2f" % (g.median(), (g > 0).mean()))
