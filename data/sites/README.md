# Late Archaic Site Locations

Canonical site locations used by Figure 1 (regional map) and the GIS-ε analyses
(`scripts/analysis/gis_epsilon*.py`).

## File: `late_archaic_sites.csv`

Columns:

| Column | Description |
|--------|-------------|
| `name` | Site name as referenced in the manuscript |
| `trinomial` | Smithsonian trinomial (state-county-site) |
| `parish_or_county` | Civil division per published site reports |
| `state` | LA or MS |
| `landform` | Geomorphic context per published site descriptions |
| `longitude` | Decimal degrees, WGS84 |
| `latitude` | Decimal degrees, WGS84 |
| `coord_precision_km` | Approximate radius (km) within which the published site location lies |
| `coord_source` | How the lat/lon were derived |
| `site_source` | Primary published references for the site |

## Trinomial corrections from the previous version

Three trinomials in earlier project files were incorrect; they have been
corrected here with the canonical sources cited:

- **Frenchman's Bend**: `16OU269` → `16OU259` (Saunders, Allen, and Saucier
  1994, *Southeastern Archaeology* 13:134-153; Saunders et al. 2005).
- **Insley**: `16FR2` → `16FR3` (Girard and McGimsey 2022, *Louisiana
  Comprehensive Archaeological Plan*).
- **J.W. Copes**: `16TE2` → `16MA47`, parish corrected from Tensas to
  Madison Parish, LA (Jackson 1982a; Jackson 1990; Kidder and Grooms 2024).
  The trinomial `16TE2` belongs to a different site (Osceola, Tensas
  Parish), and the two have been confused in earlier compilations because
  both are Tensas Basin Late Archaic / Poverty Point-period sites.

## Note on Insley vs. Linsley

Two distinct sites are sometimes confused in the literature:

- **Insley** (`16FR3`), Franklin Parish, LA: the Middle Archaic mound
  complex on Macon Ridge attested by Sassaman 2005:340-341.
- **Linsley** (`16OR40`), Orleans Parish, LA: a different site appearing
  in Kidder and Grooms 2024 figures.

Only Insley (`16FR3`) is included in the analyses for this project.

## Coordinate precision and provenance

**Superseded 2026-09-03 under ruling R11.** The coordinates in this file were
previously approximate landform centroids with a stated 0.5-3 km precision.
An audit against `data/site_coordinates.csv` found that nine of the eleven
rows disagreed by more than that stated precision, by up to 51 km, and that
`site_coordinates.csv` is the accurate file at all four sites whose earthworks
are identifiable in 1 m USGS 3DEP LiDAR. At Watson Brake this file was 9.3 km
from the site.

Every coordinate here is now taken from `data/site_coordinates.csv`, which is
canonical. The `coord_source` column records, per row, either the LiDAR
verification or the reason the position remains unverified, together with the
value this file previously carried. The full comparison is in
`data/site_coordinates_audit.md`.

`coord_precision_km` now reflects that provenance: 0.05 km at the three sites
whose earthworks sit within metres of the recorded position (Poverty Point,
Lower Jackson, Watson Brake), 0.3 km at Jaketown, and 2.0 km at the seven
sites whose position is unverified.

Caney is a special case. Its coordinate is regionally supported by Gibson 1994
and by Gibson's Catahoula-phase study reprinted in Byrd 2008, both of which
place Caney Mounds in the Catahoula-Larto lowland, but a 10 km search of 1 m
LiDAR around it found no mound group. Treat Caney's position, and every
analysis that depends on it, as unresolved.

## File: `table2_site_inputs.json`

Single source of truth for the per-site values used by the cross-site analyses:
zone weights, Shannon H, static epsilon, the Table 2 monument class and its
ordinal code, the §S16 phenology access flags, the water-route epsilon, n_agg,
and observed earthwork volume. Every value carries its source string.

Read it through `scripts/analysis/site_inputs.py` rather than reproducing any of
these values in a script. Added under blind-audit remediation items A5 and A8,
which found that the magnitude scripts hardcoded the superseded coastal
epsilon of 0.30 (Table 2 publishes 0.40) and ordinal monument-scale codes that
contradicted Table 2's published classes.

Two fields are flagged in the file's `known_issues`:

- `n_agg` is unsourced and is withdrawn as an analysis input under remediation
  ruling R5. It is retained so the existing decompositions remain runnable.
- `observed_volume_m3` is an unsourced rough estimate for nine of the eleven
  sites; remediation Task 4 rebuilds these from LiDAR and published figures.
