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

# AI workload traces: Azure LLM inference (2024, one week) and Alibaba PAI GPU cluster (v2020, task table)
mkdir -p $D/traces/pai
for k in code conv; do
  [ -f $D/traces/AzureLLMInferenceTrace_${k}_1week.csv ] || curl -fL -o $D/traces/AzureLLMInferenceTrace_${k}_1week.csv \
    https://github.com/Azure/AzurePublicDataset/releases/download/dataset-llm-2024/AzureLLMInferenceTrace_${k}_1week.csv
done
if [ ! -f $D/traces/pai/pai_task_table.csv ]; then
  curl -fL -o $D/traces/pai_task_table.tar.gz https://raw.githubusercontent.com/qzweng/clusterdata-cluster-trace-gpu-v2020-data/main/pai_task_table.tar.gz
  echo "cd1d6dc3215d2a8607ccf6b6dd952b5db776df86926c73259fea7c1499ac40e5  $D/traces/pai_task_table.tar.gz" | sha256sum -c
  tar -xzf $D/traces/pai_task_table.tar.gz -C $D/traces/pai
fi
# NREL Cambium 2022 Mid-case, hourly by state (member of the Catalyst Cooperative Zenodo archive, doi:10.5281/zenodo.14920259).
# Only the 425 MB state member is fetched, by HTTP range from the 3.6 GB archive.
mkdir -p $D/cambium
CZ=$D/cambium/nrelcambium2022_2022__mid_case__all__hourly__states.zip
if [ ! -f $CZ ]; then
  U="https://zenodo.org/records/14920259/files/Cambium_2022_mid_case.zip?download=1"
  python3 - "$U" "$CZ" <<'PY'
import sys, struct, zlib, urllib.request
url, out = sys.argv[1], sys.argv[2]
OFF, CSIZE = 211959648, 424786452          # local header offset and compressed size of the member (from the central directory)
req = urllib.request.Request(url, headers={"Range": f"bytes={OFF}-{OFF + CSIZE + 199}"})
r = urllib.request.urlopen(req, timeout=3600)
h = r.read(30); assert h[:4] == b"PK\x03\x04"; nl, el = struct.unpack("<HH", h[26:30]); r.read(nl + el)
d = zlib.decompressobj(-15)
with open(out, "wb") as f:
    while not d.eof:
        c = r.read(1 << 22)
        if not c: break
        f.write(d.decompress(c))
PY
fi
