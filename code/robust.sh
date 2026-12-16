set -e
for y in 2023 2024; do for a in TOWER ADIAB DRY; do python3 sim.py $y $a 0.3 24 0.5 base >/dev/null 2>&1; done; done
for al in 0.1 0.5; do python3 sim.py 2023 TOWER $al 24 0.5 alpha >/dev/null 2>&1; done
for w in 6 48 168; do python3 sim.py 2023 TOWER 0.3 $w 0.5 win >/dev/null 2>&1; done
for h in 0.25 1.0; do python3 sim.py 2023 TOWER 0.3 24 $h head >/dev/null 2>&1; done
python3 sim.py 2023 TOWER 0.3 24 0.5 hydro '{"hydro": true}' >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 bws '{"stress": "bws"}' >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 dem '{"marg_spec": "dem"}' >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 evapconst '{"evap_mode": "const"}' >/dev/null 2>&1
python3 sim.py 2024 TOWER 0.3 24 0.5 hydro '{"hydro": true}' >/dev/null 2>&1
python3 analysis.py 2024 TOWER > ../out/analysis_2024.txt 2>&1
python3 analysis.py 2023 ADIAB > ../out/analysis_2023_adiab.txt 2>&1
# stress tests of the Phoenix penalty (paper: Table S5, last three rows)
python3 sim.py 2023 TOWER 0.3 24 0.5 phxAZPS '{"ba_map": {"Phoenix": "AZPS"}, "nboot": 0}' >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 phxDRY '{"arch_map": {"Phoenix": "DRY"}, "nboot": 0}' >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 curtail '{"curtail": {"CISO": [9, 16, ["MAM", "JJA", "SON"]]}, "nboot": 0}' >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 phxMIX75 '{"ba_mix": {"Phoenix": {"SRP": 0.75, "AZPS": 0.25}}, "nboot": 0}' >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 phxMIX '{"ba_mix": {"Phoenix": {"SRP": 0.5, "AZPS": 0.5}}, "nboot": 0}' >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 phxMIX25 '{"ba_mix": {"Phoenix": {"SRP": 0.25, "AZPS": 0.75}}, "nboot": 0}' >/dev/null 2>&1
# load-based interconnection regression (adds *_icl columns to the factor tables)
python3 factors_icl.py 2023 >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 icl '{"marg_spec": "icl", "nboot": 0}' >/dev/null 2>&1
# treated effluent counted as non-freshwater (separate output folder)
( export OUTDIR=$(cd ..; pwd)/out_reclaim RECLAIMED=zero; mkdir -p $OUTDIR; python3 build_plants.py 2023 >/dev/null 2>&1; python3 cems_ba_hourly.py 2023 >/dev/null 2>&1; python3 factors.py 2023 20 >/dev/null 2>&1; python3 sim.py 2023 TOWER 0.3 24 0.5 reclaim '{"nboot":20}' >/dev/null 2>&1 )
# second-round review checks: regression controls, AVERT-style benchmark, joint day-block bootstrap
python3 factors_ctl.py 2023 >/dev/null 2>&1
python3 sim.py 2023 TOWER 0.3 24 0.5 ctl '{"marg_spec": "ctl", "nboot": 0}' >/dev/null 2>&1
python3 avert_style.py 2023 > ../out/avert_style_2023.txt 2>&1
( export OUTDIR_DB=$(cd ..; pwd)/out_dayblock; python3 dayblock.py 2023 200 >/dev/null 2>&1; OUTDIR=$OUTDIR_DB python3 sim.py 2023 TOWER 0.3 24 0.5 dayblock '{"nboot":200}' >/dev/null 2>&1 )
# alternative stress indices (Aqueduct 4.0, AWARE; see download_data.sh) and monthly / withdrawal / net-generation runs
bash altstress.sh
bash morerun.sh
echo ALLDONE
