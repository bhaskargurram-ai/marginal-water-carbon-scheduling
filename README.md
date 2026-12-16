# Marginal water–carbon accounting for carbon-aware AI scheduling

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25144727.svg)](https://doi.org/10.5281/zenodo.25144727)

Code and data products for:

> Gurram, B. *Carbon-Aware Scheduling of AI Computing Can Shift Water Use into Stressed Basins: Marginal Carbon–Water Factors and Trace-Driven Simulation.* Manuscript in preparation, 2026.

The pipeline estimates hourly **marginal CO₂ (MEF), marginal water-consumption (MWF) and marginal scarcity-weighted water (MSWF) factors** for 18 US grid regions from public unit-level data, 2019–2025. It then audits carbon-, water- and scarcity-aware scheduling of flexible data-centre load at up to 21 US hubs under every accounting convention, driven by public AI workload traces (Azure LLM inference, Alibaba PAI GPU cluster), on the observed grid and on a projected 2030–2035 grid (NREL Cambium), and tests a simple operator rule. Everything runs on a CPU from open data.

## Data products (`results/`)
| File | Contents |
|---|---|
| `marginal_factors_season_hour_{2023,2024}.csv` | MEF, MWF, MSWF by region × season × local hour, with 95% bootstrap intervals |
| `average_factors_hourly_{2023,2024}.csv.gz` | Hourly grid-average CO₂, water and scarcity-weighted water factors by balancing authority |
| `robustness_table.csv` | Main outcomes for 20 sensitivity configurations |
| `mc_fleet_2023.csv` | 2,000 random fleet compositions (Monte Carlo) |
| `ai_mix_{2023,2024}.csv` | AI workload mix (training / batch / interactive inference) |
| `leave_one_hub_out_2023.csv`, `hub_contributions_2023.csv` | Fleet-composition diagnostics |
| `avert_validation_2023.csv` | Comparison of marginal CO₂ factors with EPA AVERT |
| `multiyear/marginal_factors_season_hour_{2019..2025}_18regions.csv` | Marginal factors for 18 regions (adds PNM and WACM), every year 2019–2025 |
| `multiyear/average_factors_hourly_{2019..2025}_18regions.csv.gz` | Hourly average factors for the same regions |
| `multiyear/multiyear_table.csv` | Scheduling outcomes by year (2019–2025) and fleet (stylized 15 hubs; 21 hubs equal; observed Phoenix split; capacity-weighted) |
| `multiyear/leave_one_hub_out_2023_weighted_fleet.csv` | Leave-one-hub-out for the capacity-weighted 21-hub fleet |
| `dc/phx_dc_utility_assign.csv` | Phoenix-area data centers (OpenStreetMap, ODbL) with SRP/APS assignment and footprint proxy |
| `dc/hub_footprint_osm.json`, `dc/hub_weights_osm.json` | Data-center footprint within 50 km of each hub, used as hub sizes |
| `traces/trace_rules_table.csv` | Trace-driven outcomes by year (2019–2025) for C-avg, C-marg, S-marg and the operator rules |
| `traces/cambium_table.csv` | Trace-driven outcomes on the NREL Cambium 2022 Mid-case grid (2024, 2030, 2035), two marginal-water routes |
| `traces/trace_*.csv` | Per-run outputs (all policies and metrics), including trace sensitivities (`sens*`) |
| `traces/trace_spec_table_2023.csv` | Specification, stress-index, cooling and fleet-size tests on the trace-driven fleet (Table S4) |
| `traces/trace_*_hubcontrib.csv` | Each hub's contribution (percentage points) to the change in scarcity-weighted water, by policy, with the hub's load change (Table S5) |
| `traces/dry_fleet_table.csv` | Dry-cooled fleet by year: C-marg as reported by site-basin accounting, S-site vs S-marg, and hubs to avoid chosen on marginal vs site-basin cost (Table S6) |
| `dc/hub_weights_cbre.json` | Hub sizes anchored to the CBRE H2 2025 market inventory (sensitivity) |
| `traces/hub_marginal_costs_2023.csv` | Mean marginal CO₂, water and scarcity-weighted cost per hub, used to choose the operator rule |

Units: CO₂ kg/MWh; water L/MWh; scarcity-weighted water L-eq/MWh (Pfister WSI on WRI Aqueduct 3.0 monthly baseline water stress).

## Reproduce
```bash
pip install -r requirements.txt
export MWC_WORK=$(pwd)            # data/ and out/ are created here
bash code/download_data.sh        # PUDL (EIA-860/923/930, EPA CEMS), WRI Aqueduct 3.0, NOAA ISD-Lite, EPA AVERT
cd code
for Y in 2023 2024; do python build_plants.py $Y; python cems_ba_hourly.py $Y; python factors.py $Y 200; done
python sim.py 2023 TOWER 0.3 24 0.5 base      # main case
bash robust.sh                                # 20 sensitivity configurations
bash fillq.sh                                 # plant water-intensity filling bounds
python sim.py 2023 TOWER 0.3 24 0.5 fcst '{"forecast": "persist24"}'
python sim.py 2023 TOWER 0.5 168 0.5 aitrain; python sim.py 2023 TOWER 0.2 24 0.5 aiint   # AI workload classes
python mc_fleet.py 2023 2000; python loo.py; python concentration.py
python analysis.py 2023 TOWER
python make_figs.py; python make_figs2.py     # figures to $MWC_WORK/paper/figs
# extended 21-hub fleet, 2019-2025 (HUBS=ext adds six hubs and the PNM/WACM regions)
mkdir -p $MWC_WORK/out_ext; bash multiyear.sh 2019 2020 2021 2022 2023 2024 2025
export HUBS=ext OUTDIR=$MWC_WORK/out_ext SITE_W="$(cat $MWC_WORK/results/dc/hub_weights_osm.json)"
for Y in 2019 2020 2021 2022 2023 2024 2025; do python sim.py $Y TOWER 0.3 24 0.5 extWMIX57 '{"nboot":0,"ba_mix":{"Phoenix":{"SRP":0.57,"AZPS":0.43}}}'; done
python loho_ext.py 2023; python fig_years.py
# real AI workload traces, operator rules, sensitivities and the Cambium future grid
unset HUBS OUTDIR SITE_W; python trace_prep.py; bash traces.sh
```
`SITE_W` sizes hubs by mapped data-center footprint (total load unchanged); `ba_mix` splits the Phoenix hub between SRP and AZPS as located facilities indicate. From July 2024 EIA-930 reports hydropower, wind and solar under new source labels; `factors.py` maps them to the earlier categories.
On four CPU cores the main pipeline takes about 30 minutes, most of it spent downloading and aggregating the CEMS data.

## Code map
- `build_plants.py`: plant water intensities, freshwater share, Aqueduct basin join, monthly WSI
- `cems_ba_hourly.py`: CEMS unit-hours to balancing-authority hourly fossil generation, CO₂, water and scarcity-weighted water
- `factors.py`: average factors and the marginal regressions (Siler-Evans), with block bootstrap
- `sites.py`: hubs, NOAA weather, wet bulb and cooling archetypes (tower, adiabatic, dry)
- `factors_lib.py`, `sim.py`: cost cubes, exact greedy scheduler, evaluation under all conventions
- `mc_fleet.py`, `loo.py`, `concentration.py`: fleet-composition analyses
- `trace_prep.py`, `trace_sim.py`, `traces.sh`, `trace_tables.py`, `fig_traces.py`: trace-driven scheduling (Azure, Alibaba), operator rules and sensitivities
- `cambium.py`: future-grid factors from NREL Cambium (marginal-rate and regression routes); `remote_zip.py` reads members of a remote ZIP by HTTP range

## License
Code: MIT. The derived data in `results/` are released under CC BY 4.0. Input data remain under their providers' terms (EIA, EPA, WRI, NOAA, Catalyst Cooperative PUDL, Microsoft Azure Public Dataset, Alibaba Cluster Data, NREL Cambium); the raw traces are not redistributed here.
