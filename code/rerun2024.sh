#!/bin/bash
W=${MWC_WORK:-$(cd "$(dirname "$0")/.." && pwd)}
# Re-run 2024 after mapping EIA-930 source labels introduced in July 2024.
cd "$(dirname "$0")"
python3 factors.py 2024 > ../out/log_factors_2024.txt 2>&1
for a in TOWER ADIAB DRY; do python3 sim.py 2024 $a 0.3 24 0.5 base > /dev/null 2>&1 & done; wait
python3 sim.py 2024 TOWER 0.3 24 0.5 hydro '{"hydro": true}' > /dev/null 2>&1 &
python3 sim.py 2024 TOWER 0.5 168 0.5 aitrain '{}' > /dev/null 2>&1 &
python3 sim.py 2024 TOWER 0.2 24 0.5 aiint '{}' > /dev/null 2>&1 &
wait
python3 sim.py 2024 TOWER 0.5 24 0.5 alpha '{"nboot": 100}' > /dev/null 2>&1 &
python3 sim.py 2024 TOWER 0.3 24 0.5 int '{"marg_spec": "int", "nboot": 0}' > /dev/null 2>&1 &
python3 analysis.py 2024 TOWER > ../out/analysis_2024.txt 2>&1 &
wait
echo ALLDONE
