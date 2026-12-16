#!/bin/bash
W=${MWC_WORK:-$(cd "$(dirname "$0")/.." && pwd)}
# Alternative stress characterizations (Aqueduct 4.0, AWARE) for the extended 21-hub fleet, 2023.
set -e
cd $W/code
for S in aq40 aware; do
  export HUBS=ext OUTDIR=$W/out_ext_$S STRESS_SRC=$S
  mkdir -p $OUTDIR
  python3 build_plants.py 2023 > $OUTDIR.log 2>&1
  python3 cems_ba_hourly.py 2023 >> $OUTDIR.log 2>&1
  python3 factors.py 2023 2 >> $OUTDIR.log 2>&1
  echo done $S
done
