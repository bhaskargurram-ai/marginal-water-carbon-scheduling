"""Table S11: specification and fleet tests on the trace-driven headline fleet (2023)."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import pandas as pd
O = WORK + "/out_ext"
def f(v): s = f"{v:+.1f}"; return f"${s}$" if v < 0 else s
rows = [("Main case", "traceW"), ("Interconnection-pooled regression", "spec_margspecint"),
        ("Net-load regression (BA)", "spec_margspecdem"), ("Load-based interconnection regr.", "spec_margspecicl"),
        ("Wind, solar, interchange controls", "spec_margspecctl"), ("Raw WTA ratio (capped at 1)", "spec_stressbws"),
        ("Aqueduct 4.0 baseline water stress", "spec_aq40"), ("AWARE 1.2 characterization factors", "spec_aware"),
        ("Hydropower reservoir evaporation", "spec_hydrotrue"), ("Curtailed midday solar (CISO, SRP, AZPS)", "spec_curtailCISOMAM"),
        ("Adiabatic air-side economizer", "spec_ADIAB"), ("Dry cooler (no on-site water)", "spec_archDRY"),
        ("Sizes anchored to CBRE H2 2025", "cbre"), ("CBRE primary markets only (7 hubs)", "cbre7"),
        ("Equal hub sizes", "sensEq"), ("Stylized 15 hubs, Phoenix on SRP", "sens15")]
L = [r"""\section*{Table S11. Specification and fleet tests on the trace-driven headline fleet, 2023 (\% change versus no shifting)}
Capacity-weighted 21-hub fleet with Phoenix split 57:43 and trace-derived workload shapes unless noted. Scar.: scarcity-weighted water and CO$_2$: consequential CO$_2$, both under consistent marginal accounting for the specification in the row; on-site: contribution of on-site evaporation to the change in scarcity-weighted water (percentage points). S-site is the conventional objective that charges all water to the hub basin; rep.: the change it reports for itself.

{\scriptsize\begin{tabular}{lrrrrrrrr}\toprule
& \multicolumn{2}{c}{C-marg} & \multicolumn{3}{c}{S-site} & \multicolumn{3}{c}{S-marg}\\
\cmidrule(lr){2-3}\cmidrule(lr){4-6}\cmidrule(lr){7-9}
Variant & Scar. & CO$_2$ & Scar. & rep. & CO$_2$ & Scar. & on-site & CO$_2$\\\midrule"""]
out = []
for lab, tag in rows:
    d = pd.read_csv(f"{O}/trace_{tag}_2023.csv").set_index("policy")
    L.append(f"{lab} & {f(d.loc['C-marg','d_scar_marg'])} & {f(d.loc['C-marg','d_carbon_marg'])} & {f(d.loc['S-site','d_scar_marg'])} & "
             f"{f(d.loc['S-site','d_scar_site'])} & {f(d.loc['S-site','d_carbon_marg'])} & {f(d.loc['S-marg','d_scar_marg'])} & "
             f"{f(d.loc['S-marg','c_scar_direct'])} & {f(d.loc['S-marg','d_carbon_marg'])}\\\\")
    out.append(dict(variant=lab, tag=tag, cmarg_scar=d.loc["C-marg", "d_scar_marg"], cmarg_co2=d.loc["C-marg", "d_carbon_marg"],
                    ssite_scar=d.loc["S-site", "d_scar_marg"], ssite_rep=d.loc["S-site", "d_scar_site"], smarg_scar=d.loc["S-marg", "d_scar_marg"],
                    smarg_onsite=d.loc["S-marg", "c_scar_direct"], smarg_co2=d.loc["S-marg", "d_carbon_marg"]))
L.append(r"\bottomrule\end{tabular}}" + "\n")
open(WORK + "/si_s11.tex", "w").write("\n".join(L))
pd.DataFrame(out).to_csv(f"{O}/trace_spec_table_2023.csv", index=False)
print(pd.DataFrame(out).round(1).drop(columns="variant").to_string())
