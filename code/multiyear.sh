#!/bin/bash
W=${MWC_WORK:-$(cd "$(dirname "$0")/.." && pwd)}
# Multi-year robustness: factors and simulations for 2019-2025, extended hub set (HUBS=ext).
cd "$(dirname "$0")"
export HUBS=ext OUTDIR=$W/out_ext
B15=$(python3 -c "import json;from sites import SITES;print(json.dumps(list(SITES.site[:15])))")
for Y in "$@"; do
  L=$OUTDIR/multiyear_$Y.log
  if [ ! -f $OUTDIR/cems_ba_hourly_$Y.parquet ]; then
    if [ -f $W/out/cems_ba_hourly_$Y.parquet ]; then cp $W/out/{plants,ba_fuel_month,cems_ba_hourly}_$Y.parquet $OUTDIR/;
    else python3 build_plants.py $Y > $L 2>&1 && python3 cems_ba_hourly.py $Y >> $L 2>&1 || { echo FAIL $Y; continue; }; fi
  fi
  [ -f $OUTDIR/marg_factors_$Y.pkl ] || python3 factors.py $Y 20 >> $L 2>&1
  python3 sim.py $Y TOWER 0.3 24 0.5 ext '{"nboot":20}' >> $L 2>&1
  python3 sim.py $Y TOWER 0.3 24 0.5 extMIX57 '{"nboot":0,"ba_mix":{"Phoenix":{"SRP":0.57,"AZPS":0.43}}}' >> $L 2>&1
  python3 sim.py $Y TOWER 0.3 24 0.5 base15 "{\"nboot\":0,\"sites\":$B15}" >> $L 2>&1
  echo done $Y
done
