# Hydrography inputs for the connectivity analysis

Design: `docs/superpowers/specs/2026-11-18-connectivity-analysis-design.md`.

## Raw data (not committed)

HydroRIVERS v1.0, North America, shapefile (Lehner and Grill 2013).

- URL: https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_na_shp.zip
- Downloaded: 2026-11-18
- SHA-256: 47c2e30041b1a6e07ba3c1d82f07c70f2bfdd376a263153699902cf96ea006ea
- Unzip into `data/hydrography/hydrorivers/` (ignored by git; 321 MB unpacked).

Natural Earth 10 m `land` and `lakes` layers are read from the cartopy cache
(`~/.local/share/cartopy/shapefiles/natural_earth/physical/`).

## Derived files (committed)

Written by `scripts/analysis/connectivity_prepare.py`:

- `connectivity_reaches.csv.gz`: reaches in the routing domain (longitude -105 to -70, latitude 25 to 52) with average discharge of at least 5 cubic meters per second. Columns: `hyriv_id`, `next_down`, `length_km`, `dis_av_cms`, `lon` and `lat` of the downstream end, `lake` (1 to 5 for a Great Lake within 5 km, else 0), `coast_km` (distance to the sea coast), `basin` (1 to 6 in the order of `basin_order`, else 0).
- `connectivity_land_grid.csv`: 25 km equal-area grid points on land (EPSG:5070 grid, coordinates in degrees).
- `connectivity_land.wkb`: the land polygon without the Great Lakes, EPSG:5070.
- `basin_outlets.json`: the outlet reach defining each interior basin, and counts.
