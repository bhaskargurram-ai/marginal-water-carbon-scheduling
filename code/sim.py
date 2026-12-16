"""Trace-driven scheduling simulation: does carbon-aware shifting of flexible AI load raise water use
and water-scarcity impacts, and does the answer depend on the accounting convention?

Usage: python sim.py YEAR [ARCH] [ALPHA] [WINDOW_H] [HEADROOM] [TAG]
"""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os
import sys, json, numpy as np, pandas as pd
from sites import SITES, site_basins, read_isd, wet_bulb, cooling
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from factors_lib import load_factor_cube

O = os.environ.get("OUTDIR", WORK + "/out")
B = 100.0  # MW IT per site baseline
ALPHA, WIN, HEAD = 0.3, 24, 0.5
cube = None; S = T = 0; FORECAST = None


def setup(Y, ARCH="TOWER", alpha=0.3, win=24, head=0.5, **extra):
    global cube, S, T, ALPHA, WIN, HEAD
    global FORECAST
    ALPHA, WIN, HEAD = alpha, win, head
    extra = dict(extra); FORECAST = extra.pop("forecast", None)
    cube = load_factor_cube(Y, ARCH, **extra); S, T = cube["carbon_avg"].shape
    global BV
    sites = list(cube["sites"].site)   # cube order
    w = json.loads(os.environ.get("SITE_W") or "{}")   # optional hub capacity weights {site: weight}
    wv = np.array([float(w.get(x, 1.0)) for x in sites]); BV = B * wv / wv.mean()   # total load preserved
    return cube

METRICS = ["carbon_avg", "carbon_marg", "water_avg", "water_marg", "direct_water", "scar_site", "scar_avg",
           "scar_marg", "energy"]
POLICIES = {"C-avg": "carbon_avg", "C-marg": "carbon_marg", "W-avg": "water_avg", "W-marg": "water_marg",
            "S-site": "scar_site", "S-avg": "scar_avg", "S-marg": "scar_marg"}


def greedy(cost, base, cap, flex):
    """Reallocate `flex` energy among cells (flat arrays) to lowest cost, with floor base-flexshare and cap."""
    order = np.argsort(cost, kind="stable")
    x = base.copy(); room = cap - base; left = flex
    for i in order:
        if left <= 1e-9: break
        add = min(room[i], left); x[i] += add; left -= add
    return x


def schedule(cost, mode):
    Bm = np.repeat(BV[:, None], T, axis=1)
    floor = Bm * (1 - ALPHA); capm = Bm * (1 + HEAD)
    X = Bm.copy()
    nW = T // WIN
    for w in range(nW + (1 if T % WIN else 0)):
        sl = slice(w * WIN, min(T, (w + 1) * WIN)); L = sl.stop - sl.start
        if mode == "temporal":
            for s in range(S):
                c = cost[s, sl]; base = floor[s, sl].copy(); flex = ALPHA * BV[s] * L
                X[s, sl] = greedy(c, base, capm[s, sl], flex)
        elif mode == "spatial":
            for t in range(sl.start, sl.stop):
                c = cost[:, t]; base = floor[:, t].copy(); flex = ALPHA * BV.sum()
                X[:, t] = greedy(c, base, capm[:, t], flex)
        elif mode == "spatiotemporal":
            c = cost[:, sl].ravel(); base = floor[:, sl].ravel().copy(); flex = ALPHA * BV.sum() * L
            X[:, sl] = greedy(c, base, capm[:, sl].ravel(), flex).reshape(S, L)
    return X


def evaluate(X):
    return {m: float((cube[m] * X).sum()) for m in METRICS}


def run_all(Y, ARCH, TAG, extra):
    rows = []
    X0 = np.repeat(BV[:, None], T, axis=1)
    base = evaluate(X0)
    for mode in ["temporal", "spatial", "spatiotemporal"]:
        for pol, key in POLICIES.items():
            sig = cube[key]
            if FORECAST == "persist24":  # schedule on yesterday's signal (persistence forecast), evaluate on actual
                sig = np.concatenate([sig[:, :24], sig[:, :-24]], axis=1)
            X = schedule(sig, mode)
            ev = evaluate(X)
            r = dict(year=Y, arch=ARCH, alpha=ALPHA, win=WIN, head=HEAD, tag=TAG, mode=mode, policy=pol)
            r.update({f"d_{m}": (100 * (ev[m] - base[m]) / base[m] if base[m] else 0.0) for m in METRICS})
            # per-site changes for temporal mode (site-level sign analysis)
            if mode == "temporal":
                for s in range(S):
                    for m in METRICS:
                        b0 = (cube[m][s] * BV[s]).sum(); r[f"site{s}_{m}"] = 100 * ((cube[m][s] * X[s]).sum() - b0) / b0
            # bootstrap uncertainty of marginal-accounted changes
            if "boot" in cube:
                for m, bk in [("carbon_marg", "carbon"), ("water_marg", "water"), ("scar_marg", "scar")]:
                    arr = cube["boot"][bk]  # [nboot, S, T]
                    d = ((arr * X[None]).sum((1, 2)) - (arr * X0[None]).sum((1, 2))) / (arr * X0[None]).sum((1, 2)) * 100
                    r[f"d_{m}_lo"], r[f"d_{m}_hi"] = np.percentile(d, [2.5, 97.5])
                    r[f"p_{m}_pos"] = float((d > 0).mean())
            rows.append(r)
    df = pd.DataFrame(rows); df["extra"] = json.dumps(extra)
    df.to_parquet(f"{O}/sim_{TAG}_{Y}_{ARCH}_{ALPHA}_{WIN}_{HEAD}.parquet")
    return df


if __name__ == "__main__":
    Y = int(sys.argv[1]); ARCH = sys.argv[2] if len(sys.argv) > 2 else "TOWER"
    a = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 24
    h = float(sys.argv[5]) if len(sys.argv) > 5 else 0.5
    TAG = sys.argv[6] if len(sys.argv) > 6 else "base"
    extra = json.loads(sys.argv[7]) if len(sys.argv) > 7 else {}
    setup(Y, ARCH, a, w, h, **extra)
    df = run_all(Y, ARCH, TAG, extra)
    print(df[["mode", "policy"] + [c for c in df.columns if c.startswith("d_") and not c.endswith(("lo", "hi"))]].round(2).to_string())
