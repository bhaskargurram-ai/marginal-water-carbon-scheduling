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
echo ALLDONE
