#!/bin/bash
W=${MWC_WORK:-$(cd "$(dirname "$0")/.." && pwd)}
# Trace-driven scheduling (Azure LLM inference + Alibaba PAI), operator rules, sensitivities and NREL Cambium future grid.
set -e
cd $W/code
export HUBS=ext OUTDIR=$W/out_ext SITE_W="$(cat $W/results/dc/hub_weights_osm.json)"
M='"ba_mix":{"Phoenix":{"SRP":0.57,"AZPS":0.43}}'; RH='"rule_hubs":["Phoenix","Albuquerque","Denver","Dallas"],"rule_q":0.8'
for Y in 2019 2020 2021 2022 2023 2024 2025; do
  python3 trace_sim.py $Y traceW "{$M}"            # rule defaults: Phoenix + Albuquerque, top-10% hours
  python3 trace_sim.py $Y rule4q80 "{$M,$RH}"      # rule chosen on 2023: four hubs, top-20% hours
done
i=0; for S in '"interactive_flex":0.5' '"idle":0.2' '"idle":0.6' '"head":0.5' '"head":0.1' '"train_phase_h":6' '"train_phase_h":12' \
  '"train_phase_h":18' '"train_cut_h":6' '"shares":{"train":0.6,"batch":0.1,"inter":0.3}' '"shares":{"train":0.2,"batch":0.2,"inter":0.6}'; do
  i=$((i+1)); python3 trace_sim.py 2023 sens$i "{$M,$S}"; done
for yr in 2024 2030 2035; do for mg in srmer regr; do
  python3 trace_sim.py 2023 cambR${yr}${mg} "{$M,$RH,\"cambium\":{\"year\":$yr,\"marg\":\"$mg\"}}"; done; done
SITE_W= python3 trace_sim.py 2023 sensEq "{$M}"
SITE_W= HUBS= python3 trace_sim.py 2023 sens15 '{}'
# specification, stress, cooling and fleet tests on the headline fleet (2023)
python3 factors_icl.py 2023; python3 factors_ctl.py 2023
SITE_W= HUBS= python3 trace_sim.py 2023 sens15icl '{"marg_spec":"icl"}'
for S in '"marg_spec":"int"' '"marg_spec":"dem"' '"marg_spec":"icl"' '"marg_spec":"ctl"' '"stress":"bws"' '"hydro":true' '"arch":"ADIAB"' \
  '"curtail":{"CISO":[9,16,["MAM","JJA","SON"]],"SRP":[9,16,["MAM","JJA","SON"]],"AZPS":[9,16,["MAM","JJA","SON"]]}'; do
  t=$(echo $S | tr -dc 'a-zA-Z' | cut -c1-14); python3 trace_sim.py 2023 spec_$t "{$M,$S}"; done
python3 trace_sim.py 2023 spec_archDRY "{$M,\"arch\":\"DRY\"}"
bash altstress_ext.sh
for S in aq40 aware; do STRESS_SRC=$S OUTDIR=$W/out_ext_$S python3 trace_sim.py 2023 spec_$S "{$M}"; cp $W/out_ext_$S/trace_spec_${S}_2023.csv $W/out_ext/; done
SITE_W="$(cat $W/results/dc/hub_weights_cbre.json)"
for Y in 2019 2020 2021 2022 2023 2024 2025; do SITE_W="$SITE_W" python3 trace_sim.py $Y cbre "{$M,$RH}"; done
SITE_W="$SITE_W" python3 trace_sim.py 2023 cbre7 "{$M,\"rule_hubs\":[\"Phoenix\",\"Dallas\"],\"rule_q\":0.8,\"sites\":[\"N. Virginia\",\"Atlanta\",\"Dallas\",\"Chicago\",\"Phoenix\",\"Hillsboro OR\",\"Quincy WA\"]}"
python3 trace_tables.py && python3 trace_spec_table.py && python3 fig_traces.py
SITE_W="$(cat $W/results/dc/hub_weights_osm.json)"
# Dry-cooled fleet: hubs to avoid chosen on 2023 marginal (Phoenix, Denver, Albuquerque, Cheyenne) vs site-basin cost (Phoenix, Denver, Cheyenne, Dallas)
for Y in 2019 2020 2021 2022 2023 2024 2025; do
  python3 trace_sim.py $Y dryRuleMarg "{$M,\"nboot\":0,\"arch\":\"DRY\",\"rule_hubs\":[\"Phoenix\",\"Denver\",\"Albuquerque\",\"Cheyenne\"]}"
  python3 trace_sim.py $Y dryRuleSite "{$M,\"nboot\":0,\"arch\":\"DRY\",\"rule_hubs\":[\"Phoenix\",\"Denver\",\"Cheyenne\",\"Dallas\"]}"; done
python3 dry_table.py
