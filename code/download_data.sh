#!/usr/bin/env bash
# Download all public inputs into $MWC_WORK/data (default: repository root/data).
set -euo pipefail
W=${MWC_WORK:-$(cd "$(dirname "$0")/.." && pwd)}; D=$W/data; mkdir -p $D/pudl $D/aqueduct $D/isd $D/avert
PUDL=https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/stable
for t in _core_eia860__cooling_equipment _core_eia923__monthly_cooling_system_information core_eia860__scd_plants \
         core_eia923__monthly_generation_fuel core_eia923__monthly_generation_fuel_nuclear core_eia__entity_plants \
         core_eia930__hourly_net_generation_by_energy_source core_eia930__hourly_operations core_epacems__hourly_emissions; do
  [ -f $D/pudl/$t.parquet ] || curl -fL -o $D/pudl/$t.parquet $PUDL/$t.parquet
done
# WRI Aqueduct 3.0 monthly baseline water stress (HydroBASINS level 6)
if [ ! -f $D/aqueduct/y2019m07d12_rh_aqueduct30_data_download_monthly_v01.gpkg ]; then
  curl -fL -o $D/aqueduct/aq.zip https://wri-projects.s3.amazonaws.com/Aqueduct30/finalData/Y2019M07D12_Aqueduct30_V01.zip
  unzip -j -o $D/aqueduct/aq.zip '*y2019m07d12_rh_aqueduct30_data_download_monthly_v01.gpkg' -d $D/aqueduct
fi
# NOAA ISD-Lite hourly weather for the 21 hubs (15 stylized + 6 extended), 2019-2025
for st in 724030-93738 724280-14821 725300-94846 722590-03927 722780-23183 727827-24110 726986-94261 725500-14942 \
          722190-13874 724945-23293 724880-23185 725720-24127 723140-13881 723340-13893 723560-13968 \
          723860-23169 725650-03017 722530-12921 722660-13962 723650-23050 725640-24018; do
  for y in 2019 2020 2021 2022 2023 2024 2025; do [ -f $D/isd/$st-$y.gz ] || curl -fL -o $D/isd/$st-$y.gz https://noaa-isd-pds.s3.amazonaws.com/isd-lite/data/$y/$st-$y.gz; done
done
# EPA AVERT avoided emission rates (validation only)
[ -f $D/avert/avert.xlsx ] || curl -fL -o $D/avert/avert.xlsx https://www.epa.gov/system/files/documents/2024-04/avert_emission_rates_04-11-24_0.xlsx

# Aqueduct 4.0 monthly baseline (sensitivity) and AWARE 1.2 factors with the AWARE 2.0 basin grid (sensitivity)
mkdir -p $D/aq40 $D/aware
if [ ! -d $D/aq40/Aqueduct40_waterrisk_download_Y2023M07D05 ]; then
  curl -fL -o $D/aq40/aq40.zip https://files.wri.org/aqueduct/aqueduct-4-0-water-risk-data.zip
  (cd $D/aq40 && unzip -o -q aq40.zip "*/CVS/Aqueduct40_baseline_monthly*")
fi
[ -f $D/aware/aware12.xlsx ] || curl -fL -o $D/aware/aware12.xlsx https://wulca-waterlca.org/wordpress/wp-content/uploads/AWARE_watersheds_v12_20240531.xlsx
[ -f $D/aware/BasinGrid.csv ] || curl -fL -o $D/aware/BasinGrid.csv https://raw.githubusercontent.com/GeAaSe/AWARE2.0/main/Input/mapping/BasinGrid.csv
