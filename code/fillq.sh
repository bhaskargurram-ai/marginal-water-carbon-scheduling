set -e
for q in 25 75; do
  export OUTDIR=${MWC_WORK:-..}/out_fill$q FILLQ=0.$q
  mkdir -p $OUTDIR
  [ -f $OUTDIR/cems_ba_hourly_2023.parquet ] || { python3 build_plants.py 2023 > $OUTDIR.log 2>&1; python3 cems_ba_hourly.py 2023 >> $OUTDIR.log 2>&1; }
  python3 factors.py 2023 20 >> $OUTDIR.log 2>&1
  python3 sim.py 2023 TOWER 0.3 24 0.5 fill$q '{"nboot":20}' >> $OUTDIR.log 2>&1
done
echo ALLDONE
