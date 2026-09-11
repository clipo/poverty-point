# Audit of `data/site_coordinates.csv` against `data/sites/late_archaic_sites.csv`

Carried out 2026-09-03 under blind-audit remediation, as a follow-up to task 4,
which found that the Caney coordinate in `site_coordinates.csv` places the site
on an active meander-belt surface with no identifiable earthwork.

**Outcome, revised 2026-09-03 under ruling R11.** The Caney correction proposed
during remediation (to 31.85, -91.67) was tested against the 1 m DEM and against
the repository's own published sources, and both disconfirm it. It was not
applied. On that evidence the ruling was revised: `data/site_coordinates.csv` is
canonical, and `data/sites/late_archaic_sites.csv` now takes its coordinates
from it while keeping its own metadata columns. Everything downstream of the
latter file was regenerated; see the last two sections.

## Verification status of each coordinate, for the manuscript pass

**Four of eleven site coordinates are LiDAR-verified. The other seven are
unverified in both files, and were unverified in both files before this audit.**
Choosing `data/site_coordinates.csv` as canonical did not verify them. It
resolved a disagreement in favour of the file that is demonstrably right where a
test exists, which is a different and weaker claim.

Verified, meaning the earthworks are resolved in the 1 m USGS 3DEP DEM at or
beside the recorded position:

| Site | Evidence |
|---|---|
| Poverty Point | The constructed core is resolved in the DEM at this position |
| Watson Brake | Matches the archived site polygon centroid to five decimals; the mound oval is resolved |
| Lower Jackson | A conical mound 3.55 m above local base lies 7 m from the position |
| Jaketown | Two compact mounds lie 198 m and 256 m from the position |

Unverified, meaning no earthwork can be tied to the recorded position:

| Site | Why it could not be verified |
|---|---|
| Caney | 100 km² searched at three window widths; no mound arc, row or enclosure anywhere |
| Insley | Coverage processed; the position is a cultivated field, all detections on a natural drainage corridor |
| Frenchman's Bend | Now a residential subdivision and golf course; the pre-development surface is unrecoverable |
| Cowpen Slough | No mound-form relief, consistent with Ramenofsky 1986, 1991 describing a hamlet without monument architecture |
| J.W. Copes | No mound-form relief, consistent with Table 2 recording no monument |
| Claiborne | No 1 m coverage east of the Pearl River; also largely destroyed |
| Cedarland | No 1 m coverage; also destroyed |

At Cowpen Slough and J.W. Copes the negative result is expected, since neither
site is recorded as having monument architecture, so absence of relief is not
evidence that the coordinate is wrong. At the other five it is a live problem.
Caney is the worst case: its position is regionally supported by Gibson 1994
and Byrd 2008 and is demonstrably not the site location.

**What this means for the analyses.** Every ε value, ecoregion class count,
foraging-buffer composition and band-allocation distance for those seven sites
rests on a position no one has confirmed. That includes all three GIS ε
operationalizations, Figures 1 and 13, and the correlations in §S12. The
manuscript should flag the seven, and should not present any Caney-dependent
number without saying that the site's location is unresolved. Resolving them
needs the Louisiana Division of Archaeology and Mississippi site files, which
this repository does not contain.

## The two files are not versions of the same thing

`data/sites/late_archaic_sites.csv` is a deliberately coarsened file. Its own
README states that "precise feature-level coordinates are protected for many of
these sites under archaeological resource protection laws and are not
appropriate for publication," and records a `coord_precision_km` of 0.5 to 3 km
per row. It is the declared canonical source for Figure 1, the GIS-ε scripts,
Figure 13 and `scripts/analysis/site_inputs.py`.

`data/site_coordinates.csv` carries feature-level UTMs, committed as "Update
site coordinates from authoritative UTMs in data/site utms.xlsx" (`8807167`).
It is read by `scripts/analysis/build_results_manifest.py` and by the LiDAR
pipeline in `scripts/lidar/`.

Both files are internally consistent: every lat/lon in `site_coordinates.csv`
reprojects to its own recorded easting and northing to within 0.5 m.

## Disagreement between the files

Distance between the two files' positions for the same site, against the
precision `late_archaic_sites.csv` claims for that row:

| Site | site_coordinates.csv | late_archaic_sites.csv | Apart (km) | Claimed precision (km) |
|---|---|---|---|---|
| Poverty Point | 32.636628, -91.407391 | 32.636200, -91.408900 | 0.15 | 0.5 |
| Lower Jackson | 32.610470, -91.410785 | 32.617500, -91.410800 | 0.78 | 1.0 |
| Jaketown | 33.234864, -90.487165 | 33.178900, -90.456100 | 6.86 | 1.0 |
| Watson Brake | 32.368369, -92.131142 | 32.447500, -92.097800 | 9.34 | 1.0 |
| Cedarland | 30.218646, -89.580423 | 30.308300, -89.591900 | 10.03 | 1.0 |
| Claiborne | 30.214136, -89.575839 | 30.309700, -89.593300 | 10.76 | 1.0 |
| Frenchman's Bend | 32.635737, -92.043708 | 32.553000, -92.110000 | 11.10 | 1.0 |
| J.W. Copes | 32.533938, -91.389402 | 32.450000, -91.150000 | 24.32 | 3.0 |
| Insley | 32.389250, -91.479145 | 32.083300, -91.675000 | 38.69 | 2.0 |
| Cowpen Slough | 31.329317, -91.934612 | 31.680000, -91.650000 | 47.42 | 2.0 |
| Caney | 31.482183, -92.000365 | 31.850000, -91.670000 | 51.48 | 2.0 |

Nine of eleven rows disagree by more than the coarsened file's own stated
precision. Only Poverty Point and Lower Jackson agree within it. The two files
cannot both be right, and `late_archaic_sites.csv` cannot be described as a
km-scale rounding of `site_coordinates.csv`.

## Which file the LiDAR evidence supports

Four sites can be tested directly, because their earthworks are identifiable in
the 1 m USGS 3DEP DEM. At all four, `site_coordinates.csv` is the accurate file.

- **Watson Brake.** The centroid of the archived site polygon
  `data/lidar/watson_brake/wb_polygon.geojson` reprojects to -92.13109,
  32.36837, matching `site_coordinates.csv` to five decimal places. The DEM
  there shows the oval of mounds with connecting ridges, the enclosure of about
  300 by 200 m, and a tallest mound 9.1 m above local base, all matching
  Saunders et al. 2005:632. `late_archaic_sites.csv` is 9.34 km away.
- **Poverty Point.** Both files land on the earthworks; they differ by 150 m.
- **Lower Jackson.** A single conical mound 3.55 m high lies 7 m from the
  `site_coordinates.csv` position.
- **Jaketown.** The two surviving mounds lie 198 m and 256 m from the
  `site_coordinates.csv` position. `late_archaic_sites.csv` is 6.86 km away.

This matters beyond the coordinates themselves. Figure 1, the GIS-ε analyses
and Figure 13 all read `late_archaic_sites.csv`, and at Watson Brake that file
is 9 km from the actual site.

## Caney: the proposed correction was tested and does not hold

Proposed during remediation: replace 31.482183, -92.000365 with 31.85, -91.67
(UTM 15N 625835, 3524580), on the grounds that `late_archaic_sites.csv`, the
manuscript's Table 2, and Saunders, Allen, Jones and Swoveland 2000 agree on a
Sicily Island Hills locale. Three findings argue against making that change.

**The proposed location has no mounds.** A 1.8 km square window of 1 m 3DEP
data was fetched at 31.85, -91.67 (`data/lidar/caney_alt/`). It is flat
cultivated ground: field boundaries, drainage ditches, a farm pond and a road,
with total local relief of ±1.3 m. There is no mound-form relief anywhere in it.

**The repository's published sources place Caney elsewhere.** Gibson 1994
locates Caney Mounds among sites "on the edges of an old terrace in the
Mississippi River swampland lying between Catahoula and Larto lakes in
east-central Louisiana." Gibson's Catahoula-phase study, reprinted in Byrd
2008, treats Caney Mounds as the largest component of the Catahoula phase in
the "Catahoula Lake Basin" and the "Catahoula-Larto lowland of east-central
Louisiana," grouped with Cowpen Slough. Both statements describe the region the
existing `site_coordinates.csv` position falls in, roughly 31.48 N and 92.00 W
between Catahoula Lake and Larto Lake. Neither describes 31.85, -91.67, which
lies about 50 km north-northeast of that lowland.

**The source behind the proposed value is not held here.** Saunders, Allen,
Jones and Swoveland 2000, *Louisiana Archaeological Society Newsletter*
27(3):14-21, is cited in Saunders et al. 2005 and Sassaman 2005 but is not in
`docs/references/pdfs/`. The "Sicily Island Hills locale" attribution in
`late_archaic_sites.csv` therefore rests on a source that cannot be checked
from this repository.

**But the existing coordinate is not confirmed either.** A 5 km square window
at 31.482183, -92.000365 (`data/lidar/caney_wide/`) shows a floodplain crossed
by a meandering bayou, with no six-mound group and no partial elliptical
enclosure of the kind Gibson 1994 describes for Caney. The existing coordinate
is in the right basin and on the wrong spot within it.

**Status: unresolved.** Caney remains UNVERIFIED in
`data/sites/monument_volumes.json`. Resolving it needs the Louisiana Division of
Archaeology site file for 16CT5, or Saunders et al. 2000, or Gibson 1991
Figure 3, none of which is in this repository. Changing the coordinate now would
replace a position that is regionally supported and locally unconfirmed with one
that is regionally contradicted and locally disconfirmed.

## Everything else that needs deciding

Insley, Cowpen Slough, J.W. Copes and Frenchman's Bend disagree between the two
files by 11 to 47 km and none of the four can be settled from the DEM.
Claiborne and Cedarland disagree by about 10 km and have no 1 m coverage on
either side, so they cannot be tested at all. All six need the same external
sources as Caney: see the verification-status table at the top for what was
tried at each.

## Scripts and figures that read these files

Reading `data/site_coordinates.csv`:

- `scripts/analysis/build_results_manifest.py` (travel-distance median and mean
  across the Table 2 sites, which feeds the R1 landscape-scaling reference)
- `scripts/lidar/fetch_dem_windows.py`, and through it every output in
  `data/lidar/`, `results/lidar/`, `figures/lidar/` and the LiDAR half of
  `data/sites/monument_volumes.json`
- `docs/paper2_empirical/Paper2_Empirical_Evaluation.md` cites it as
  `docs/site_coordinates.csv`, a path that does not exist

Reading `data/sites/late_archaic_sites.csv`:

- `scripts/figure_generation/create_figure_01_poverty_point_map.py` (Figure 1)
- `scripts/figure_generation/create_figure_12_gis_ecoregions.py` (Figure 13)
- `scripts/analysis/site_inputs.py`, and through it every consumer of the
  per-site input table
- `scripts/analysis/gis_epsilon.py`, `gis_epsilon_categorical.py`,
  `gis_epsilon_eparegions.py`
- `scripts/analysis/regional_band_allocation.py`,
  `regional_band_allocation_sensitivity.py`

Any coordinate change to `late_archaic_sites.csv` requires regenerating
Figures 1 and 13 and rerunning the four GIS-ε and two regional-band-allocation
scripts. A change to `site_coordinates.csv` requires rerunning the results
manifest and, for the affected site, the LiDAR pipeline.


---

# Ruling R11 as applied (2026-09-03)

`data/site_coordinates.csv` is canonical and unchanged.
`data/sites/late_archaic_sites.csv` keeps its metadata columns and takes its
coordinates from the canonical file, with a per-row `coord_source` naming
either the LiDAR verification or the reason the position is unverified, and
recording the value the row previously carried. `coord_precision_km` was reset
to match: 0.05 km where an earthwork sits within metres of the position, 0.3 km
at Jaketown, 2.0 km at the seven unverified sites.

Five analysis scripts and one figure script had the coordinates pasted in as
literals rather than read from the CSV they cite, so editing the CSV alone
would have changed nothing. The literals were updated in
`scripts/analysis/gis_epsilon.py`, `gis_epsilon_categorical.py`,
`gis_epsilon_eparegions.py` and
`scripts/figure_generation/create_figure_12_gis_ecoregions.py`.
`regional_band_allocation.py` and `regional_band_allocation_sensitivity.py`
already read through `scripts/analysis/site_inputs.py` and needed no edit.

## Caney: 10 km LiDAR search, negative

A 10 km by 10 km window of 1 m 3DEP data centred on the canonical Caney
coordinate, decimated to 2 m and searched for compact positive relief of at
least 1 m over 300 to 20,000 m², returned no six-mound arc, no mound row and no
partial elliptical enclosure of the kind Gibson 1994 describes for the site.
The 22 candidates the detector kept are channel-bank relief along the bayou
network, a railway or levee embankment in the southwest corner, and scattered
point-bar knolls. The nearest, 94 m from the coordinate and 4.08 m high, sits
directly on a channel bank.

The canonical Caney coordinate is therefore regionally supported and locally
wrong, exactly as the 5 km search suggested. Caney stays UNVERIFIED in
`data/sites/monument_volumes.json`, and every Caney-dependent ε value below
should be read as resting on an unresolved position. Results:
`results/lidar/caney_search10km.json`, `figures/lidar/caney_search10km.png`.

## What moved

Per-site ε under the three GIS operationalizations, old value to new:

| Site | ε geomorphic | ε Level IV | ε category | L4 classes |
|---|---|---|---|---|
| Poverty Point | 0.2210 → 0.2212 | 0.3333 → 0.3332 | 0.2409 → 0.2412 | 4 → 4 |
| Lower Jackson | 0.2199 → 0.2194 | 0.3373 → 0.3384 | 0.2423 → 0.2430 | 4 → 4 |
| Watson Brake | 0.3146 → 0.3182 | 0.5000 → 0.5000 | 0.3108 → 0.2990 | 7 → 7 |
| Caney | 0.2515 → 0.3109 | 0.5000 → 0.4985 | 0.2763 → 0.3040 | 9 → 6 |
| Frenchman's Bend | 0.3200 → 0.3024 | 0.4977 → 0.5000 | 0.3137 → 0.3054 | 6 → 6 |
| Insley | 0.2142 → 0.2129 | 0.3449 → 0.3318 | 0.2161 → 0.2430 | 6 → 3 |
| J.W. Copes | 0.0423 → 0.2061 | 0.1896 → 0.3391 | 0.1389 → 0.2484 | 2 → 3 |
| Cowpen Slough | 0.1599 → 0.1945 | 0.4600 → 0.3989 | 0.2200 → 0.2470 | 8 → 5 |
| Jaketown | 0.0138 → 0.0177 | 0.1617 → 0.1589 | 0.1178 → 0.1164 | 5 → 3 |
| Claiborne | 0.2005 → 0.2216 | 0.4293 → 0.3945 | 0.2161 → 0.2267 | 5 → 5 |
| Cedarland | 0.2003 → 0.2213 | 0.4296 → 0.3948 | 0.2164 → 0.2273 | 5 → 5 |

Three reported correlations moved, and two of them cross the conventional
significance line in opposite directions:

| Correlation | Old | New |
|---|---|---|
| Qualitative vs category ε | ρ = +0.635, p = 0.036 | ρ = +0.460, p = 0.154 |
| Level IV vs category ε | ρ = +0.583, p = 0.060 | ρ = +0.724, p = 0.012 |
| Qualitative vs Level IV ε | ρ = +0.118, p = 0.730 | ρ = +0.071, p = 0.837 |

`regional_band_allocation.json` is unchanged. In
`regional_band_allocation_sensitivity.json`, four sweep cells move Jaketown's
band count from 35 to 34 and the sixth site's from 15 to 16; no conclusion in
that file turns on the difference.

Figures 1 and 13 were regenerated. Figure 1's label offsets were retuned
because J.W. Copes moved 24 km west and Insley 39 km northeast, which brought
both close enough to Poverty Point to overlap the Lower Jackson label.
