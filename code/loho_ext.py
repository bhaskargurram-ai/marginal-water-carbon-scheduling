"""Leave-one-hub-out for the extended, capacity-weighted fleet with the observed Phoenix utility split."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, sys, json, subprocess
from concurrent.futures import ThreadPoolExecutor
os.environ.update(HUBS="ext", OUTDIR=WORK + "/out_ext")
os.environ["SITE_W"] = open(WORK + "/results/dc/hub_weights_osm.json").read()
from sites import SITES
Y = sys.argv[1] if len(sys.argv) > 1 else "2023"
def run(h):
    keep = [s for s in SITES.site if s != h]
    ex = {"nboot": 0, "sites": keep}
    if h != "Phoenix": ex["ba_mix"] = {"Phoenix": {"SRP": 0.57, "AZPS": 0.43}}
    tag = "lohoW_" + h.replace(" ", "").replace(".", "")
    subprocess.run(["python3", "sim.py", Y, "TOWER", "0.3", "24", "0.5", tag, json.dumps(ex)], capture_output=True, cwd=os.path.dirname(os.path.abspath(__file__)))
    return tag
with ThreadPoolExecutor(4) as p: tags = list(p.map(run, list(SITES.site)))
print("\n".join(tags))
