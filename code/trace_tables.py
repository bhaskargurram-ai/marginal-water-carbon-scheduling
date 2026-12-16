"""Collect trace-driven results into summary tables."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import pandas as pd
O = WORK + "/out_ext"; rows = []
for tag in ["traceW", "rule4q80"]:
    for Y in range(2019, 2026):
        d = pd.read_csv(f"{O}/trace_{tag}_{Y}.csv").set_index("policy")
        for p in ["C-avg", "C-marg", "S-marg", "R-hub", "R-hour"]:
            rows.append(dict(tag=tag, year=Y, policy=p, co2=d.loc[p, "d_carbon_marg"], co2_rep=d.loc[p, "d_carbon_avg"],
                             water=d.loc[p, "d_water_marg"], scar=d.loc[p, "d_scar_marg"],
                             keep=d.loc[p, "d_carbon_marg"] / d.loc["C-marg", "d_carbon_marg"]))
pd.DataFrame(rows).to_csv(f"{O}/trace_rules_table.csv", index=False)
rows = []
for yr in [2024, 2030, 2035]:
    for mg in ["srmer", "regr"]:
        d = pd.read_csv(f"{O}/trace_cambR{yr}{mg}_2023.csv").set_index("policy")
        for p in d.index:
            rows.append(dict(cyear=yr, marg=mg, policy=p, co2=d.loc[p, "d_carbon_marg"], co2_rep=d.loc[p, "d_carbon_avg"],
                             water=d.loc[p, "d_water_marg"], scar=d.loc[p, "d_scar_marg"], scar_site=d.loc[p, "d_scar_site"]))
pd.DataFrame(rows).to_csv(f"{O}/cambium_table.csv", index=False)
print("ok")
