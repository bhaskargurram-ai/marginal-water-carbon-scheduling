set -e
cd "$(dirname "$0")"
for S in aq40 aware; do
  export OUTDIR=$(cd ..; pwd)/out_$S STRESS_SRC=$S
  mkdir -p $OUTDIR
  python3 build_plants.py 2023 > $OUTDIR.log 2>&1
  python3 cems_ba_hourly.py 2023 >> $OUTDIR.log 2>&1
  python3 factors.py 2023 20 >> $OUTDIR.log 2>&1
  python3 sim.py 2023 TOWER 0.3 24 0.5 $S '{"nboot":20}' >> $OUTDIR.log 2>&1
  echo done $S
done
