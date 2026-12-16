"""Trace-driven AI workload scheduling.

Load shapes and flexibility come from public traces instead of a flat baseline:
  * training: hourly GPU demand and task durations from the Alibaba PAI GPU cluster trace (2020);
    GPU-hours in tasks of at most 24 h are deferrable within a day, longer tasks are not shifted;
  * interactive inference: hourly token volume of the Azure LLM inference traces (code + conversation,
    one week, May 2024), mapped to power with an idle floor and tiled over the year by UTC weekday-hour;
    a share of requests can be re-routed between hubs within the hour, none deferred;
  * batch inference: flat, half flexible within a day (no public trace; as in the stylized mix).
Each class schedules within its own share of hub capacity; capacity = (1 + headroom) x the class's peak baseline.

Usage: python trace_sim.py YEAR TAG '{"ba_mix":..., "sites":..., "interactive_flex":0.2, "idle":0.4, "head":0.25}'
Environment: HUBS, OUTDIR, SITE_W as for sim.py.
"""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, sys, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factors_lib import load_factor_cube
from sites import SITES

R = os.environ.get("MWC_WORK", WORK); TR = f"{R}/data/traces"
O = os.environ.get("OUTDIR", f"{R}/out")
Y = int(sys.argv[1]); TAG = sys.argv[2]; ex = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
IFLEX = ex.pop("interactive_flex", 0.2); IDLE = ex.pop("idle", 0.4); HEAD = ex.pop("head", 0.25)
SHARES = ex.pop("shares", {"train": 0.4, "batch": 0.2, "inter": 0.4})
TRAIN_CUT = ex.pop("train_cut_h", 24.0)
RULE_HUBS = ex.pop("rule_hubs", ["Phoenix", "Albuquerque"])   # operator rule: add no load at these hubs
RULE_Q = ex.pop("rule_q", 0.9)   # operator rule: add no load in hub-hours above this fleet quantile of marginal scarcity
PHASE = int(ex.pop("train_phase_h", 0))   # PAI time origin is relative; rotate to test phase
ex.setdefault("nboot", 0)
ARCH = ex.pop("arch", "TOWER")
cube = load_factor_cube(Y, ARCH, **ex)
cube = dict(cube); cube["scar_direct"] = cube["direct_water"] * cube["wsi_site"]; cube["scar_grid"] = cube["scar_marg"] - cube["scar_direct"]
S, T = cube["carbon_avg"].shape
idx = pd.date_range(f"{Y}-01-01", periods=T, freq="h", tz="UTC")
sites = list(cube["sites"].site)   # cube order (SITES order), not the order given
w = json.loads(os.environ.get("SITE_W") or "{}"); wv = np.array([float(w.get(x, 1.0)) for x in sites])
BV = 100.0 * wv / wv.mean()

# ---- training shape and deferrable share from the Alibaba PAI trace
t = pd.read_csv(f"{TR}/pai/pai_task_table.csv", header=None,
                names="job_name,task_name,inst_num,status,start_time,end_time,plan_cpu,plan_mem,plan_gpu,gpu_type".split(","))
t = t.dropna(subset=["start_time", "end_time", "plan_gpu"]); t = t[(t.end_time > t.start_time) & (t.plan_gpu > 0)]
g = (t.plan_gpu / 100 * t.inst_num.fillna(1)).values; dur = (t.end_time - t.start_time).values / 3600
s0, e0 = (t.start_time // 3600).astype(int).values, (t.end_time // 3600).astype(int).values
H = e0.max() + 1; d = np.zeros(H + 1); np.add.at(d, s0, g); np.add.at(d, e0, -g); prof = np.cumsum(d)[:H]
steady = prof[24 * 7: 24 * 60]                     # skip trace warm-up and tail
u_train = np.resize(np.roll(steady / steady.mean(), PHASE), T)
gpuh = g * dur; f_train = gpuh[dur <= TRAIN_CUT].sum() / gpuh.sum()

# ---- interactive inference shape from the Azure LLM traces (UTC)
tok = sum(pd.read_csv(f"{TR}/AzureLLMInferenceTrace_{k}_1week_hourly_tokens.csv", index_col=0, parse_dates=True).iloc[:, 0]
          .pipe(lambda s: s.groupby([s.index.dayofweek, s.index.hour]).mean()) for k in ["code", "conv"])
tok = tok / tok.mean()
u_int = np.array([tok.loc[(ts.dayofweek, ts.hour)] for ts in idx]); u_int = IDLE + (1 - IDLE) * u_int; u_int /= u_int.mean()
u_batch = np.ones(T)

def greedy_windows(cost, Bm, cap, alpha, win, mode):
    X = Bm.copy(); floor = Bm * (1 - alpha)
    for w0 in range(0, T, win):
        sl = slice(w0, min(T, w0 + win)); L = sl.stop - sl.start
        if mode == "spatiotemporal":
            c = cost[:, sl].ravel(); base = floor[:, sl].ravel().copy(); room = cap[:, sl].ravel() - base
            flex = alpha * Bm[:, sl].sum()
            o = np.argsort(c, kind="stable"); r = room[o]; cum = np.cumsum(r); add = np.clip(flex - (cum - r), 0, r)
            x = base.copy(); x[o] += add; X[:, sl] = x.reshape(S, L)
        elif mode == "spatial":
            for tt in range(sl.start, sl.stop):
                c = cost[:, tt]; base = floor[:, tt].copy(); room = cap[:, tt] - base; flex = alpha * Bm[:, tt].sum()
                o = np.argsort(c, kind="stable"); r = room[o]; cum = np.cumsum(r); add = np.clip(flex - (cum - r), 0, r)
                x = base.copy(); x[o] += add; X[:, tt] = x
    return X

CLASSES = [("train", u_train, f_train, 24, "spatiotemporal"), ("batch", u_batch, 0.5, 24, "spatiotemporal"),
           ("inter", u_int, IFLEX, 1, "spatial")]
POL = {"C-avg": "carbon_avg", "C-marg": "carbon_marg", "W-avg": "water_avg", "S-site": "scar_site", "S-avg": "scar_avg", "S-marg": "scar_marg"}
MET = ["carbon_avg", "carbon_marg", "water_avg", "water_marg", "scar_site", "scar_avg", "scar_marg", "scar_direct", "scar_grid"]
# operator rules: carbon-marginal scheduling with a no-added-load mask
mask_hub = np.zeros((S, T), bool); mask_hub[[sites.index(h) for h in RULE_HUBS if h in sites]] = True
mask_hour = cube["scar_marg"] > np.quantile(cube["scar_marg"], RULE_Q)
RULES = {"R-hub": mask_hub, "R-hour": mask_hour}
hubstat = pd.DataFrame({"site": sites, "w": BV / 100, "mef": cube["carbon_marg"].mean(1), "mswf": cube["scar_marg"].mean(1),
                        "mwf": cube["water_marg"].mean(1), "frac_hours_masked": mask_hour.mean(1)})
hubstat.to_csv(f"{O}/trace_{TAG}_{Y}_hubs.csv", index=False)
rows = []
base_tot = {m: 0.0 for m in MET}; Xs = {}
for name, u, a, win, mode in CLASSES:
    Bm = SHARES[name] * BV[:, None] * u[None, :]
    cap = np.repeat((1 + HEAD) * Bm.max(axis=1, keepdims=True), T, axis=1)
    for m in MET: base_tot[m] += float((cube[m] * Bm).sum())
    for p, k in POL.items():
        Xs[(name, p)] = greedy_windows(cube[k], Bm, cap, a, win, mode)
    for p, mk in RULES.items():
        Xs[(name, p)] = greedy_windows(cube["carbon_marg"], Bm, np.where(mk, Bm, cap), a, win, mode)
for p in list(POL) + list(RULES):
    r = dict(year=Y, tag=TAG, policy=p, f_train=f_train, interactive_flex=IFLEX, idle=IDLE, head=HEAD)
    for m in MET:
        tot = sum(float((cube[m] * Xs[(c[0], p)]).sum()) for c in CLASSES)
        r[f"d_{m}"] = 100 * (tot - base_tot[m]) / base_tot[m] if base_tot[m] else float("nan")
        if m in ("scar_direct", "scar_grid"):   # contribution to the change in total scarcity (percentage points)
            r[f"c_{m}"] = 100 * (tot - base_tot[m]) / base_tot["scar_marg"]
    rows.append(r)
# hub-level contributions (percentage points of the fleet change in scarcity-weighted water) and load change
hc = []
for p in ["C-avg", "C-marg", "S-site", "S-marg", "R-hub"]:
    Xp = sum(Xs[(c[0], p)] for c in CLASSES); X0 = sum(SHARES[c[0]] * BV[:, None] * c[1][None, :] for c in CLASSES)
    for i, h in enumerate(sites):
        hc.append(dict(policy=p, site=h, c_scar=100 * float((cube["scar_marg"][i] * (Xp[i] - X0[i])).sum()) / base_tot["scar_marg"],
                       c_scar_direct=100 * float((cube["scar_direct"][i] * (Xp[i] - X0[i])).sum()) / base_tot["scar_marg"],
                       d_load=100 * float((Xp[i] - X0[i]).sum() / X0[i].sum())))
pd.DataFrame(hc).to_csv(f"{O}/trace_{TAG}_{Y}_hubcontrib.csv", index=False)
df = pd.DataFrame(rows); df["extra"] = json.dumps(ex)
df.to_csv(f"{O}/trace_{TAG}_{Y}.csv", index=False)
print(f"f_train={f_train:.3f}"); print(df[["policy", "d_carbon_avg", "d_carbon_marg", "d_water_marg", "d_scar_site", "d_scar_marg", "c_scar_direct", "c_scar_grid"]].round(2).to_string())
