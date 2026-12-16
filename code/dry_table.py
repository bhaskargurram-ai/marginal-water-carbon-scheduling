"""Table S6: dry-cooled fleet, marginal vs site-basin scarcity signal by year (from traces.sh dry runs)."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import os, pandas as pd
O = os.environ.get("OUTDIR", WORK + "/out_ext")
rows = []
for y in range(2019, 2026):
    a = pd.read_csv(f"{O}/trace_dryRuleMarg_{y}.csv").set_index("policy")
    b = pd.read_csv(f"{O}/trace_dryRuleSite_{y}.csv").set_index("policy")
    rows.append(dict(year=y, cmarg_real=a.at["C-marg", "d_scar_marg"], cmarg_siteacct=a.at["C-marg", "d_scar_site"],
                     cmarg_co2=a.at["C-marg", "d_carbon_marg"], ssite=a.at["S-site", "d_scar_marg"], smarg=a.at["S-marg", "d_scar_marg"],
                     rule_marg=a.at["R-hub", "d_scar_marg"], rule_marg_co2=a.at["R-hub", "d_carbon_marg"],
                     rule_site=b.at["R-hub", "d_scar_marg"], rule_site_co2=b.at["R-hub", "d_carbon_marg"]))
pd.DataFrame(rows).to_csv(f"{O}/dry_fleet_table.csv", index=False)

d = pd.DataFrame(rows)
f = lambda v: f"+{v:.1f}" if v >= 0.05 else ("$-%.1f$" % abs(v) if v <= -0.05 else "0.0")
body = "\n".join(" & ".join([str(int(r["year"]))] + [f(r[c]) for c in d.columns[1:]]) + r"\\" for _, r in d.iterrows())
body += "\n\\midrule\nMean & " + " & ".join(f(d[c].mean()) for c in d.columns[1:]) + r"\\"
tex = r"""\section*{Table S6. Dry-cooled fleet: value of the marginal scarcity signal by year (\% change versus no shifting)}
Capacity-weighted 21-hub fleet, Phoenix split 57:43, trace-derived workload shapes, dry cooler at every hub (no on-site water). Scar.: scarcity-weighted water under consistent marginal accounting; site acct.: the same C-marg schedule as reported by site-basin accounting; CO$_2$: consequential. Rule (marg.): C-marg with no added load at the four hubs with the highest 2023 marginal scarcity-weighted cost (Phoenix, Denver, Albuquerque, Cheyenne); rule (site): the same with the four highest 2023 site-basin costs (Phoenix, Denver, Cheyenne, Dallas). Both rules are selected in 2023 and applied unchanged in the other years.

{\scriptsize\begin{tabular}{lrrrrrrrrr}\toprule
& \multicolumn{3}{c}{C-marg} & S-site & S-marg & \multicolumn{2}{c}{Rule (marg.)} & \multicolumn{2}{c}{Rule (site)}\\
\cmidrule(lr){2-4}\cmidrule(lr){7-8}\cmidrule(lr){9-10}
Year & Scar. & site acct. & CO$_2$ & Scar. & Scar. & Scar. & CO$_2$ & Scar. & CO$_2$\\\midrule
""" + body + "\n\\bottomrule\\end{tabular}}\n"
open(os.environ.get("SI_TEX", WORK + "/si_s13.tex"), "w").write(tex)
