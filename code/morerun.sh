set -e
cd "$(dirname "$0")"
run() { NAME=$1; shift; export OUTDIR=$(cd ..; pwd)/out_$NAME; mkdir -p $OUTDIR
  env "$@" python3 build_plants.py 2023 > $OUTDIR.log 2>&1
  env "$@" python3 cems_ba_hourly.py 2023 >> $OUTDIR.log 2>&1
  env "$@" python3 factors.py 2023 20 >> $OUTDIR.log 2>&1
  env "$@" python3 sim.py 2023 TOWER 0.3 24 0.5 $NAME '{"nboot":20}' >> $OUTDIR.log 2>&1
  echo done $NAME; }
run monthly MONTHLY_WI=1
run withdrawal WATER_METRIC=withdrawal
run netgen NETGEN=1 TD_LOSS=0.05
