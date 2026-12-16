Phoenix SRP/APS split from real data-centre locations (2026-12-16)
- Sites: OpenStreetMap telecom/building=data_center, bbox 32.9,-113.0,34.0,-111.4 (62 elements, 42 "major").
- Utility: HIFLD Electric Retail Service Territories (services6.arcgis.com layer) point-in-polygon,
  overridden where APS's FERC largest-customer list (reported by New Project Media, 2026-02-17) names the facility:
  Microsoft Goodyear (PHX-10..14), Iron Mountain AZP-1 (and co-located AZP-2), Stream PHX-1 (Goodyear campus next to Microsoft).
  HIFLD polygons placed these in SRP, so HIFLD alone is unreliable in central/west Phoenix.
- 5 sites left uncertain (PhoenixNAP, Cogent, 1GServers, QTS x2) -> counted as SRP in upper bound.
- Capacity proxy: footprint area = (perimeter/4)^2 from OSM way length.
- SRP share: 0.55 (uncertain as APS) to 0.59 (uncertain as SRP).
Results (2023, TOWER, change in scarcity-weighted water, spatiotemporal):
  SRP 55%: C-avg -9.1, C-marg +4.3, S-marg -25.3
  SRP 59%: C-avg -8.3, C-marg +5.4, S-marg -25.3
