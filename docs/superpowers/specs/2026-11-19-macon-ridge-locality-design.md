# The Macon Ridge locality: analysis design

Date: 2026-11-19. Version 2. Status: design, not built or run.

Version 2 was revised the same day after the Codex design audit. The audit stem is `2026-11-19_spec_2`, and the ledger is `docs/audits/codex_audit_2026-11-19_spec_2_ledger.md`. Version 1 is at commit `57afc74`. Every repair names the finding it answers.

The three author decisions of 2026-11-19 recorded in section 2 (items 4 to 6) set the claim of Test A, the target of Test C, and the primary statistic of Test C.

## 1. Question and the claims a result can support

The manuscript's three connectivity tests compare locations at one point in time, and none distinguishes the Poverty Point location (§6.9; Supplemental §S19). The author's hypothesis is that the Macon Ridge escarpment at Poverty Point and Lower Jackson was a locality people returned to over at least two millennia. On this hypothesis, it sits where flood-free upland meets several wetland and river habitats, and that combination made it attractive in more than one period.

Published support for the hypothesis:

- Middle Archaic material occurs at both Poverty Point and Lower Jackson, and Poverty Point-period occupation occurs at both (Gibson 2000:219; Saunders et al. 2001:68-69).
- Gibson (2000:219) states that "Poverty Point's location obviously had been attractive for a long time, and being a flood-safe spot amidst superabundant foods was a major reason."
- Lower Jackson lies on the line of Mounds B, A, and E at an azimuth of 352.5° (Gibson 2000:98). Whether the alignment is deliberate or a product of the escarpment's orientation is disputed (Saunders et al. 2001:76).

Three tests address it. Each supports only the descriptive claim stated here.

- **Test A (location score).** Among flood-free locations in the Lower Mississippi alluvial valley, the Poverty Point and Lower Jackson locality ranks at a stated percentile on a score built from mapped landforms. A high rank supports the statement that the locality ranks high on mapped landform edge, landform diversity, and drainage count. The rank is consistent with the hypothesis of a persistently attractive place, but does not demonstrate it. Test A measures neither the shortfall covariance that ε encodes nor persistence over time. Both remain hypotheses (F1; author decision 4).
- **Test B (earthwork density).** The rate of Archaic earthwork sites per kilometer of terrace margin on eastern Macon Ridge, compared with other terrace margins, with survey effort taken into account. A higher rate supports the statement that earthwork building was denser on this margin than on other terrace margins. Test B runs only if the data gate in section 5 is met.
- **Test C (alignment through Lower Jackson).** Whether the alignment of Lower Jackson with Poverty Point mounds is better predicted by a model of deliberate placement on a line through Lower Jackson than by a model of placement at the observed distances back from the escarpment. A Bayes factor in favor of deliberate placement supports the statement that the alignment through Lower Jackson is tighter than escarpment placement predicts. It does not establish intent or the order of construction, and it does not date the mound (F9; author decisions 5 and 6).

None of the three tests derives location from the model. The framework takes ε and crowd size as inputs.

Everything in sections 2 to 7 is fixed before any score is computed.

## 2. Author decisions (2026-11-19)

1. Poverty Point and Lower Jackson are treated as one locality, the Macon Ridge escarpment between them, and the relation between the two sites is a question in its own right.
2. The location question combines habitat diversity across seasons with connectivity.
3. The design is audited by Codex before anything runs.
4. Test A claims a rank on the mapped-landform score only (answer to the audit's question on F1).
5. Test C targets Lower Jackson specifically. Inventory-wide alignment is secondary (answer on F9).
6. Test C's primary result is a Bayes factor between two fully specified generative models. The tail probability is a diagnostic (answer on F8).

## 3. What is known before the tests are defined

These results were inspected before this design was written, and the measures were chosen with them in view (F2).

**Bearing on Test A.**

- Table 2 of the manuscript ranks Poverty Point first on the authors' zone rubric (ε = 0.49), with Lower Jackson second (0.48). Poverty Point ranks first in 87.4% of perturbed draws (§S13). The zone weights are the authors' judgments.
- Figure 13: a 25 km buffer around Poverty Point crosses 4 EPA Level IV ecoregion polygons, against 7 for Watson Brake. This is the only objective habitat count in the manuscript, and it does not favor Poverty Point.
- §6.4: under the phenology operationalization of ε, five of the eleven sites fall below their maintenance thresholds, Lower Jackson by 0.038. The ecotone result therefore depends on how ε is operationalized.
- §6.5: Poverty Point and Lower Jackson each draw on four independent shortfall regimes, the most in the sample. The upland row that raises them to four is stipulated, not measured.

**Bearing on the second stage of Test A.**

- Connectivity (§S19): the three primary measures do not distinguish the location (0 of 3).
- On `M3_max` among all candidates, Poverty Point's median percentile is 92.5. Among flood-free candidates (exploratory test 2), its median percentile on the same measure is 45.0 at 2 km, 43.0 at 1 km, and 47.3 at 5 km, and Memphis has the lower cost in every draw. That test was not supported.
- On `M3` among flood-free candidates at 2 km, Poverty Point's median percentile is 74.8, and Lower Jackson's is 76.4.

**Bearing on Test C.**

- Gibson (2000:98-99) reports the alignment and a probability of "only once in a quarter-million chances", with no method.
- Sassaman (2005:342) gives the same north-south axis.
- Saunders et al. (2001:76) propose the escarpment explanation.
- Kidder and Grooms (2024:113-114) note that the axis argument depends on dates that fail their hygiene criteria.
- No mound position, footprint, or alignment statistic has been measured in this repository.

Nothing in Tests A, B, or C has been computed. The Saucier unit list has been read, and two geometric facts were checked during the audit repair, with no score computed. First, no polygons overlap. Second, the east and west edges of the mapped extent meet the valley only south of latitude 30.0°.

## 4. Test A: location score

**Data.**

- Saucier (1994) plates as digitized by Wacaster et al. (2017), `data/geology/Saucier_Geomorph_shapefile`, with 29 units and no overlapping polygons. The extent is longitude -93.005 to -88.810 and latitude 29.000 to 37.260.
- HydroRIVERS v1.0 (Lehner and Grill 2013), `data/hydrography/hydrorivers/`.

All geometry is in EPSG:5070.

**Landform classes (F3).** The classes are geological proxies for habitat. They are not habitat maps. Each unit is assigned to its surface landform.

| Class | Units | Proxy for |
|---|---|---|
| U, flood-free terrace | Pve, Pvl, Pvcl, Ppu, Ppp, Ppch, Ptc, Ptu, Pi, Ps, Pdu, Pdp, Pdch, Plm | mast forest and terrestrial game |
| B, backswamp | Hb, Hds, Hpu (point bar buried by backswamp, whose surface is backswamp) | flooded forest, high-water fish, waterfowl |
| C, abandoned channels and oxbows | Hchm, Hcom | lakes, fish, shellfish, waterfowl |
| P, meander belt and levee | Hp, Hnl | levee forest, river margin |
| S, small-stream alluvium | Hal, Hcom-Projected (a former course whose surface is now small-stream alluvium) | tributary bottoms |
| X, excluded deltaic | Hdi, Hcp, Hc, Hdlp, Had | outside the evaluation region |
| (overlay) | RiverTrack | see below |

RiverTrack polygons record historic courses of the Mississippi and Arkansas Rivers and oxbow lakes, and the unit description says they do not represent current courses. They postdate the Late Archaic. Their area is assigned to class P in the primary analysis and to class C in a sensitivity case.

Land outside the mapped valley is a separate class O. In the primary analysis O counts as U, because the valley is bounded by uplands and bluffs. In the sensitivity case O is unknown:
- O area is left out of the denominator for E2;
- the boundary between O and Holocene units does not count toward E1.

The outcome rule (below) requires the result to hold under both treatments.

Some Holocene units, among them parts of the modern meander belt, are younger than the Late Archaic. The Saucier digitization does not date units individually. This limitation is stated in the text.

**Reference population (F4).** Grid points have coordinates at integer multiples of 1,000 m in EPSG:5070. A point is in the population if it meets five conditions:

1. it lies on class U or O;
2. it lies inside the mapped valley or within 10 km of its margin;
3. its latitude is between 30.5° and 36.8°;
4. its 25 km circle contains no class X polygon;
5. its 25 km circle lies entirely south of 37.26° and does not cross the east or west edge of the mapped extent.

The build asserts condition 5 and stops if it fails. The audit repair showed that the east and west edges meet the valley only south of 30.0°. Each point is weighted equally.

**Measures.** Each is computed within a circle of radius r, drawn as a polygon with 64 segments per quarter circle.

- **E1, terrace edge length (higher is better).** The length, in kilometers, of shared boundary between class U (or O in the primary analysis) and any of classes B, C, P, or S, clipped to the circle. The circle's own perimeter is never counted.
- **E2, landform diversity (higher is better).** The Shannon index of the areas of classes U (with O in the primary analysis), B, C, P, and S within the circle, using proportions of the known area.
- **E3, drainage count (higher is better).** The number of distinct HydroRIVERS `MAIN_RIV` values among reaches whose line geometry intersects the circle and whose `DIS_AV_CMS` is at least the threshold of the draw.

**Redundancy check (fixed before any site is scored).** At r = 10 km with default inputs, the Spearman correlations among E1, E2, and E3 across the population are computed and reported. If any pair has |ρ| ≥ 0.8, the two measures are averaged into one component before the composite is formed. This averaging is fixed in advance, and the correlations are reported whether or not it applies. The audit showed that on a straight terrace edge E1 and E2 rank locations identically.

**Primary score.** Each component's percentile is taken within the population for that draw, using the midpoint convention for ties. The composite is the mean of the component percentiles, converted again to a percentile. Components have equal weight.

Secondary forms, reported but not affecting the outcome:

- each measure alone;
- the minimum of the component percentiles;
- the area of classes B plus C;
- the area of class U.

**Uncertain inputs.** Each draw samples the following independently from a fixed seed:

- radius r, log-uniform on 5 to 25 km;
- the RiverTrack assignment, P or C with equal probability;
- the E3 discharge threshold, log-uniform on 0.5 to 5 m³/s.

The O treatment is not sampled. Both treatments are run on all 400 draws. Results are also tabulated at r = 5, 10, and 25 km with defaults.

[UNVERIFIED: foraging radius. 5 to 25 km brackets the 25 km buffer of Figure 13; no source in the repository gives a Late Archaic foraging radius.]

**Scored locations.**

- Poverty Point and Lower Jackson, at their verified coordinates.
- The other sites of Table 2 that fall inside the population.
- Every grid point, for the map.

**Decision rule.** The rule is applied separately under each O treatment.

- **Met:** in at least 85% of draws, Poverty Point and Lower Jackson are both at or above the 90th percentile in the same draw.
- **Failed:** Poverty Point's median percentile is below 75.
- **Inconclusive:** otherwise.

The locality is reported as high-scoring only if the rule is met under both O treatments.

If the rule is met, the manuscript says the locality ranks among the highest flood-free locations in the valley on mapped landform edge, diversity, and drainage count. It also names the other areas at or above the 90th percentile, and says whether earthworks are known in them. In every case Lower Jackson's median paired difference from Poverty Point is reported.

**Second stage: combination with connectivity (exploratory; F5).**

- *Points.* Population points within 2 km of a reach whose `DIS_AV_CMS` is at least the Q of the connectivity draw.
- *Graph.* Each such point is added to the special-point list passed to `assemble()` in `scripts/analysis/connectivity_analysis.py`. A new optional argument is added for this. Points attach to the graph exactly as sites do: overland edges to every reach node within 60 km, subject to the land-midpoint test.
- *Measure.* `M3_max` is the largest of the seven distances to the Gulf mouth set and the six basin sets, as computed at `connectivity_analysis.py:340`. It uses one-way distances on the symmetric graph and multi-source Dijkstra from each of the seven sets, so the cost per draw does not grow with the number of points.
- *Draw pairing.* Test A draw i is paired with connectivity draw i of the saved 400. The connectivity inputs come from `draws.npz`, and Test A's own inputs come from a separate random stream.
- *Percentile population.* The points in that draw, equally weighted. The number of points in each draw is reported.
- *Reported quantity.* The share of points at or above the 90th percentile on both the primary score and `M3_max`, and whether Poverty Point and Lower Jackson are among them.

This stage cannot change the outcome above. It is labeled exploratory because the `M3_max` results in section 3 were known when it was defined.

**Expectation stated in advance.** The eastern margin of Macon Ridge is expected to score high. Other places where terrace meets backswamp, oxbows, and several drainages are expected to score as high, such as the valley wall near Vicksburg, Sicily Island, and the margins of Crowley's Ridge and the Bastrop Hills. Poverty Point is expected to reach the 75th percentile but not to be unique.

**Build amendments (2026-11-19, made during the build before any score was computed).**

1. *E3 river identity.* HydroRIVERS documents `MAIN_RIV` as the "HYRIV_ID of the most downstream reach of the connected river basin" (HydroRIVERS Technical Documentation v1.0, field table). Every reach of the Mississippi system therefore shares one value. Of the 18,047 reaches with mean discharge of at least 0.5 m³/s in the Test A domain, only 54 distinct values occur. E3 as audited would equal 1 almost everywhere in the valley. A river is instead the backbone defined by the classical order field `ORD_CLAS`, where "order 1 represents the main stem river from sink to source; order 2 represents all tributaries that flow into a 1st order river" (same table). It is identified as a maximal chain of reaches connected through `NEXT_DOWN` with the same `ORD_CLAS`, keyed by the chain's most downstream reach. E3 counts distinct backbones with a qualifying reach in the circle. The audit did not catch this.
2. *Circle sums by raster convolution.* Exact polygon intersection for about 80,000 points over 400 draws is not feasible. Class areas and edge lengths are therefore computed in four steps:
   - class polygons are rasterized at 100 m and averaged to 200 m fractional cover;
   - edge lines are binned by length into the same 200 m cells;
   - each layer is convolved with a disk kernel whose weights are the fraction of each pixel inside the circle, from 4 × 4 supersampling;
   - values are read at cell centers, which coincide with the 1,000 m grid points.

   Accuracy is checked against exact polygon geometry at 200 random population points at r = 5, 10, and 25 km. The median and maximum relative errors are reported, with acceptance at a median below 2% for areas and below 5% for E1. E3 uses exact point-to-line distances.
3. *Radius quantization.* r is drawn log-uniform on 5 to 25 km as specified, then rounded to the nearest 0.5 km so that convolutions can be precomputed at 41 radii. Percentiles depend on r only through ranks, and the rounding changes r by at most 0.25 km.
4. *Default E3 threshold.* The redundancy check and the fixed-r table use t = √(0.5 × 5) = 1.58 m³/s, the log-midpoint of the stated range. The spec gave no default.
5. *Condition 5.* The condition is applied as a filter on population points, and the number excluded is reported. The build separately asserts that the mapped valley meets the east and west edges of the extent only south of latitude 30.0°. The second condition is the clipping the audit was concerned with.
6. *Land and water outside the valley.* Class O is land outside the mapped valley, from the Natural Earth land polygon already used for connectivity (`data/hydrography/connectivity_land.wkb`). Water outside the valley contributes to no class, and its area is excluded from E2 proportions under both O treatments.
7. *Redundancy check treatment.* The Spearman check is computed under the primary O treatment, and the resulting component structure is used under both treatments.
8. *Second-stage attachment.* Grid points are not inserted into the connectivity graph. For each connectivity draw, three steps replace the insertion:
   - the graph is assembled unchanged;
   - distances from the seven target sets are computed by multi-source Dijkstra;
   - each eligible point is attached by the overland edges this section specifies, which run to every reach node within 60 km with the land-midpoint test, at cost m times great-circle distance.

   Points therefore lack the Delaunay edges that sites also receive. The attachment was checked on Poverty Point and Lower Jackson at their displaced coordinates in four draws. It reproduced their saved graph values of `M3_max` exactly, with a relative difference of 0.0 in every draw. The check is repeated in the full run. A point counts as within 2 km of a qualifying reach when the largest discharge among reaches within 2 km of it, taken from the E3 distance table, is at least q.

**What Test A cannot show.** That people chose the place for these reasons. That the mapped Holocene landforms existed in their present form during the Late Archaic. That the locality buffered shortfalls in the sense of ε.

## 5. Test B: earthwork density on terrace margins

**Estimand (F6).** The ratio of two rates of Archaic earthwork sites per surveyed kilometer of terrace margin. The numerator rate is for the eastern Macon Ridge margin, and the denominator rate is for all other terrace margins in the Test A region.

**Data gate.** All of the following are required:

1. An inventory of earthwork sites with locations known to at least 1 km.
2. For each site, evidence of construction age. That means a date from mound fill or from a sealed surface beneath the mound, or diagnostic artifacts from mound fill. Artifacts from occupation around a mound do not date its construction. A sensitivity case admits sites assigned to the Archaic by surrounding artifacts, and it is reported separately.
3. A survey-coverage layer: polygons of systematic survey.
4. Positive surveyed length in at least 5 eastern Macon Ridge segments and at least 30 other segments. At least 10% of total margin length in each group must be surveyed.

Possible sources are the Louisiana Division of Archaeology and Mississippi Department of Archives and History site files, which are restricted, and published inventories (Gibson 2019; Saunders et al. 1994; Webb 1968, whose tables need transcribing). If the gate is not met, Test B is not run. The manuscript then names the sourced sites on the margin only. Gibson (2000:185) names mounds at Ray's Brake, Neeley, Insley, Jackson, and Lower Jackson, and states: "None had been recently excavated or radiocarbon dated." (F11).

**Allocation.**

- *Segments.* The terrace margin is the class U boundary of section 4, split into 10 km segments.
- *Exposure.* A segment's exposure is the length of margin within the segment whose 2 km strip on the terrace side intersects surveyed area. It is measured in kilometers.
- *Sites.* Each site is assigned to its single nearest segment if it lies within 2 km of the margin.
- *Survey area.* Assigned by nearest segment (Voronoi allocation), so that no site or survey area is counted twice.
- *Exclusions.* Segments with zero exposure are excluded, and their number is reported.

**Model.** The count in segment j follows NegBinomial2(μ_j, φ). The mean is log μ_j = α + β·MR_j + log(exposure_j), where MR_j indicates the eastern Macon Ridge margin.

Priors:

- α ~ Normal(log(0.05), 1.5), centered on one site per 20 surveyed km and spanning about 0.003 to 0.95 per km at the 95% level;
- β ~ Normal(0, 1);
- 1/√φ ~ HalfNormal(1).

The model is fit in Stan via cmdstanpy. Reported diagnostics are R-hat, bulk and tail ESS, divergences, treedepth, and E-BFMI. A prior predictive check and a posterior predictive check of segment counts are run.

**Decision rule.**

- **Supported:** the posterior probability that exp(β) exceeds 1 is at least 0.95.
- **Not supported:** that probability is below 0.75.
- **Inconclusive:** otherwise.

The posterior median and 90% interval of exp(β) are reported in every case. The audit confirmed that these thresholds are coherent with the Normal(0, 1) prior.

## 6. Test C: alignment through Lower Jackson

**Claims tested.**

- Gibson (2000:98): Mounds B, A, and E lie on one line at 352.5°, and Lower Jackson is "also on the same line". The line passes "through the centers of all mounds except for Mound A, where it passed along the inside edge of the wing."
- Sassaman (2005:342) gives the same axis.

Clark (2004) and Gibson (2019) are on order. Any claim from them is added here with page numbers before any statistic is computed. If they arrive after the run, their claims are tested in a declared second round.

**Inventory, frozen (F7).** The seven mounds within 3 km of the plaza that Ortmann (2010:659) lists:

| Mound | Note |
|---|---|
| A, B, C, E | Archaic mounds of the main complex |
| D | lower stage of Poverty Point age (Ortmann 2010:666) |
| Motley | about 2.3 km north of the plaza |
| Lower Jackson | about 2.7 km south of the plaza |

The Jackson site, a Late Woodland mound group a few hundred meters south, is excluded (Ortmann 2010:659).

Mound D sits at the south end of the ridges, and whether it is a distinct mound has been debated (Ortmann 2010:666). A sensitivity case excludes it.

**DEM and footprints (F10).**

- *Window.* A bounding box from 1 km north of Motley Mound to 1 km south of Lower Jackson, extending 1.5 km on each side of the line joining them.
- *Fetch.* `scripts/lidar/fetch_dem_windows.py` gains a `--bbox` option. The tile query covers the whole box. The fetch fails if any land pixel in the box has no data.
- *Detection.* `scripts/lidar/mound_volumes.py` is run once per named mound. Each run is centered on the mound's recorded coordinate with a search radius of 400 m, so the existing 1,300 m Poverty Point setting is not used.
- *Acceptance.* A new record, `data/lidar/macon_ridge_axis/accepted_components.json`, maps each accepted component to a mound name. Each acceptance is documented with an overlay figure.
- *Ambiguous footprints.* A footprint that merges with a ridge is cut at the ridge's toe by the residual-relief threshold, and the cut is shown in the figure. If a mound cannot be separated, it is recorded as missing, and the test runs without it.

**Escarpment.** The primary escarpment is the boundary between Pve (Macon Ridge) and Holocene units on the Saucier map within the window. It is smoothed with a 250 m moving average along its length and parameterized by arc length s.

Two sensitivity cases:
- smoothing at 100 m and 500 m;
- the line of maximum slope on the DEM smoothed to 10 m, traced between the ridge surface and the floodplain.

**Geometry of a footprint.** Each footprint is described relative to the escarpment by four quantities:

- an anchor, its centroid;
- s0, the arc length of the anchor's nearest point on the escarpment;
- h, the signed perpendicular distance from that point, positive toward the ridge;
- θ, its orientation relative to the local tangent at s0.

**Statistic (primary, Lower Jackson specific).** For a set of four footprints, d is the smallest value, over all straight lines, of the largest distance from the line to any of the four footprints. The distance is zero where the line intersects a footprint.

d is computed in two steps:
- a grid search over line angle at 0.05° steps and perpendicular offset at 1 m steps;
- local refinement by Nelder-Mead from the 10 best grid cells.

The statistic is d*, the minimum of d over the 20 four-mound sets that contain Lower Jackson and three of the other six mounds. Taking the minimum over all such sets includes in the statistic the freedom to choose which three mounds line up with Lower Jackson, so the named claim is not favored (F7, F9). The value of d for the named set (B, A, E, Lower Jackson) is also reported.

**Secondary statistic (inventory-wide).** k is the largest number of footprints that one straight line intersects. Only lines along which the outermost intersected footprints lie at least 2 km apart count.

**Model E (escarpment placement; the explanation of Saunders et al. 2001:76).**

- Lower Jackson's footprint stays at its observed position.
- For each of the other six mounds, s is drawn uniformly on the interval from 1 km north of Motley's s0 to 1 km south of Lower Jackson's s0.
- The footprint is placed with its observed h and θ at that s.
- A configuration is rejected and redrawn whole if any two footprints overlap or any footprint crosses the escarpment. The rejection rate is reported.

**Model D (deliberate placement on a line through Lower Jackson).**

- Lower Jackson's footprint stays at its observed position. A line through its centroid is drawn at an angle φ uniform within ±30° of the escarpment's mean bearing over the window.
- Three of the other six mounds are chosen uniformly.
- For each of those three, s is drawn as in Model E. The centroid is placed where the perpendicular to the escarpment at s meets the line, then displaced perpendicular to the line by e ~ Normal(0, τ²). θ is the observed value.
- The other three mounds are placed as in Model E.
- τ has a half-normal prior with scale σ_τ.
- The same rejection rule applies.

The two models differ only in whether three mounds are placed on a line through Lower Jackson.

**Bayes factor (primary; F8).** d* has positive probability at zero, because a line can intersect all four footprints. The data are therefore coarsened to the event A = {d* ≤ δ}, with δ = max(observed d*, 5 m). The Bayes factor is

BF = P(A | Model D) / P(A | Model E).

Each probability is estimated from 100,000 simulated configurations. The Monte Carlo standard error of log BF is reported. BF is reported at σ_τ = 10, 25, and 50 m.

[UNVERIFIED: placement-error scale; no source in the repository. The three values bracket plausible survey and construction error at the scale of mound footprints, and the prior sensitivity is the reported result.]

Before the observed value is used, two validation runs are made. Synthetic configurations generated from Model D must give BF > 1 in most draws, and configurations from Model E must give BF < 1 in most draws. Both shares are reported.

**Diagnostic.** P(d* ≤ observed d* | Model E), the tail probability under escarpment placement, is reported. It does not enter the decision.

**Decision rule.**

- **Supported:** BF > 10 at all three σ_τ. The manuscript says the alignment through Lower Jackson is tighter than escarpment placement predicts.
- **Not supported:** BF < 1/3 at all three. The manuscript says the alignment is compatible with escarpment placement, and that escarpment placement accounts for it as well as or better than deliberate placement.
- **Inconclusive:** otherwise.

In no case does the manuscript say the alignment proves intent, or that it shows which mound came first (F9).

**Build amendments to Test C (recorded 2026-11-19, before any observed statistic was computed).**

9. *Computation of d.* Each footprint is connected, so its projection on the normal of a line is an interval. For a fixed line angle, the best offset is therefore exact: d(θ) = max(0, (max a_j − min b_j)/2), where [a_j, b_j] are the footprint intervals, obtained from each footprint's support function. Only the angle is searched:
   - a 0.5° grid over 180°;
   - refinement on a 0.005° grid of every grid angle whose value, minus a Lipschitz bound, does not exceed the grid minimum;
   - golden-section search.

   The angular tolerance is below 0.35 m. This replaces the two-dimensional grid and Nelder-Mead step of the design without changing the statistic. A unit test checks the result against a brute-force search using shapely line-to-polygon distances.
10. *Escarpment placement rule.* A placed footprint must lie on the same side of the escarpment as that mound's observed footprint. It must not cross the escarpment, unless the observed footprint crosses it, in which case the crossing test is not applied to that mound. The design did not say how to treat a mound whose observed footprint already crosses the coarse Saucier boundary, or a Model D placement that lands on the floodplain side.
11. *Coarsening of the Bayes factor (author decision, 2026-11-19).* The event A = {d* ≤ δ} is replaced by the window A = {d* ∈ [lo, lo + 10 m]}, with lo = max(0, d* observed − 5 m). For an observed d* below 5 m the window is [0, 10 m].

    Model D places three mounds on a line and Model E does not, so P(d* ≤ δ | D) ≥ P(d* ≤ δ | E) for every δ. Under the tail event, BF ≥ 1 always. The "not supported" outcome could never occur, and the Model E validation run could not pass: in a synthetic geometry, 0% of Model E configurations gave BF < 1. With the window, 98.8% of Model D configurations gave BF > 1 and 95.4% of Model E configurations gave BF < 1. The decision rule is unchanged. Unit tests cover both the window validation and the dominance under the tail event.

    When the observed d* is near zero, the window and the tail event nearly coincide, so the change matters mainly for the validation runs and for configurations with a large d*.
12. *Mound positions.* The repository has no recorded coordinates for Mounds A–E or Motley. Detection is run on the whole axis window, and each accepted component is assigned a mound name in the acceptance record with the source of its identification.
    - A, B, E, and Motley are identified on the 1 m DEM (`figures/lidar/macon_ridge_axis_core_candidates.png`).
    - C and D are located from coordinates the author supplies.
    - The 400 m search radius centered on a recorded coordinate is not used.

    The axis window is the box from 1 km south of Lower Jackson to about 4.4 km north of the Poverty Point site coordinate, 1.5 km on each side of easting 649,250 (NAD83 UTM 15N). It was fetched before Motley was located. Motley lies about 2.1 km inside its northern edge.

13. *Primary inventory without Mound D (author decision, 2026-11-19).* Ortmann (2010:667) identifies the lower stage of Mound D as "almost certainly a part of the ridges, not a mound during the Late Archaic occupation of the site." The upper stage, which makes it a mound, contains Coles Creek ceramics and dates "no earlier than the Late Woodland Period" (p. 667). He adds that "Mound D existed only as part of the south sector ridges until perhaps two thousand years after the Late Archaic occupation" (p. 674).

    The inventory note in this section ("lower stage of Poverty Point age") is accurate as to date but omits that the stage is a ridge segment. The primary inventory is therefore six mounds: A, B, C, E, Motley, and Lower Jackson, giving 10 four-mound sets that contain Lower Jackson. The seven-mound run becomes the sensitivity case.

    Ortmann (2010:668) also reports, citing Clark (2004), that Mound C and Motley form a second axis nearly parallel to the A, B, E, and Lower Jackson axis. Both axes are among the sets the statistic searches, so this changes no computation. Its claims are in `docs/references/claims/ortmann_2010_claims.md`.
14. *DEM escarpment.* The DEM sensitivity escarpment cannot follow the design's "line of maximum slope". On the window, that rule selects the banks of the Bayou Macon channel, which are steeper than the bluff. It is replaced by three steps:
    - the 10 m-smoothed DEM is contoured at the trough of its elevation histogram between the floodplain mode (26.0–26.5 m) and the terrace mode (29.5 m), which gives 27.75 m;
    - gullies narrower than 300 m are closed with a 150 m disk;
    - the boundary of the closed terrace is taken as the escarpment.

    The line follows the bluff on the hillshade (`figures/lidar/macon_ridge_axis_escarpment.png`). The Saucier boundary departs from that bluff by several hundred meters north of Mound B and around Motley. On the Saucier line Mound D falls on the floodplain side. The Saucier boundary stays primary as specified, and both escarpments are run and reported. Under the DEM line, the observed footprints of C and Lower Jackson cross the escarpment, so amendment 10 exempts them from the crossing test.

15. *Build-audit repairs (Codex build audit 2026-11-19, ledger `docs/audits/codex_audit_2026-11-19_build_2_ledger.md`). These were recorded before any score or observed statistic was computed.*
    - **Test A population.** Condition 2 buffers the full mapped valley, which gives a population of 58,404 points (F6). Under the unknown treatment, a circle with no known mapped area is left out of that draw's population, and the number left out is reported (F1, author decision). Convolutions are computed in float64, and values below 1e-4 km² (areas) or 1e-5 km (edges) are set to zero (F1).
    - **Test A edges.** E1 uses exact shared boundaries without buffers (F7).
    - **Test A scoring.** A merged component's mean percentile is re-percentiled before the composite is formed (F9, author decision). Sites outside the population are reported as labeled external comparisons: Watson Brake, Insley, Cowpen Slough, J.W. Copes, Jaketown, Claiborne, and Cedarland (F9, author decision). The secondary forms (minimum component percentile, area of B plus C, area of U) are reported.
    - **Test A second stage.** The second stage is computed (F4).
    - **Test C Model D prior.** The angle prior is centered on the escarpment's axial mean bearing inside the DEM window: azimuth 9.16° on the Saucier line, against 12.32° for the whole extracted line (F3).
    - **Test C Bayes factor.** A zero window count is never turned into 0 or infinity. With both counts zero the estimate is unresolved. With one count zero, the rule of three bounds that probability, and the Wilson lower bound (z = 2) bounds the other. Each scale is classified from its approximately 95% BF interval, and a scale whose interval straddles a threshold is "undetermined (Monte Carlo)" (F2).
    - **Test C validation and power.** The decision is withheld if the directional validation fails at any scale (F5). Decision rates under each model and the maximum attainable BF are computed from held-out simulations and written to `results/macon_ridge/test_c_<tag>_operating.json` before d* is observed (F5).

    **Pre-registered power statement (author decision, 2026-11-19; corrected the same day after the repair check, see amendment 16).** The BF > 10 threshold is kept. With the accepted footprints, Model E alone puts d* in [0, 10 m] in about 17% of configurations (Codex prior-predictive estimate, 2,000 reference simulations; 0.170 Saucier, 0.163 DEM). This bounds the BF only for an observed d* below 5 m, whose window is [0, 10 m]: there the BF cannot exceed about 1/0.17 ≈ 6, so a near-perfect alignment cannot by itself return "supported". It does not bound the BF for other observed values. A window farther out can have a much smaller probability under E. Whether "supported" can be returned for any observed value is decided by the scan over all windows in the operating-characteristics file (amendment 16), computed and reported before d* is observed. The reason for the near-zero limit is stated plainly: mounds up to about 200 m across, placed along a 9 km escarpment, often align with Lower Jackson by chance. A tight observed alignment is therefore weak evidence for deliberate placement under this design.
    - **Footprint delineation.** A summit below threshold, or a footprint still merged at the maximum threshold, is recorded as missing. Footprints are exported only if they match the accepted record (F8).

16. *Repair-check corrections (Codex repair check 2026-11-19, recorded in the same ledger). These were recorded before any score or observed statistic was computed.*
    - **Test A population.** Grid points and sites are tested with one predicate, and condition 2 uses exact distance to the valley. The earlier containment test in a polygonal buffer fell up to about 50 m short of 10 km. The population is now 58,423 points (repair check F5).
    - **Test A sites.** Under the unknown treatment, a site whose circle has no known mapped area receives no percentile in that draw. If Poverty Point has none in any draw, the outcome is "undetermined" (F4). No current site has zero known area at any cached radius.
    - **Test A second stage.** As section 4 specifies, both the primary score and M3_max are ranked against the points of the draw, which are the population members eligible in the paired connectivity draw (F2, author decision). A named site counts only if it meets the 2 km reach rule at its coordinates in that connectivity draw. These are the displaced coordinates that produce its M3_max (F2, author decision). Poverty Point meets the rule in 350 of 400 draws, Lower Jackson in 352, and both together in 350. The count of eligible but unreachable points is computed directly (F6).
    - **Test C attainability.** The operating-characteristics file scans every window position (lo from 0 on a 0.1 m grid, to beyond the largest simulated d*). For each scale it reports the largest BF point estimate, the largest lower bound of the approximately 95% interval, and the share of scanned values classified "supported". It also reports whether any single observed value would be "supported" at all three scales. The largest point estimate over the scan is biased upward and is descriptive only. Attainability is judged from the intervals. Decision rates under held-out E and D carry Wilson (z = 2) intervals, so that a rate of zero has a nonzero upper bound (F1, author decision).
    - **Footprints.** Each accepted footprint is bound to a SHA-256 digest of its normalized polygon (vertices snapped to 1 cm) and its CRS. Export requires the regenerated polygon to match the digest (F3). The digests were computed from the accepted `footprints.geojson`, and each regenerated polygon had zero symmetric difference with it.

**What Test C cannot show.** When Lower Jackson was built, whether builders knew its age, or which mound was placed relative to which. The two models are the alternatives tested. Other siting processes are not represented.

## 7. Outputs and tests

Code and results:

- `scripts/analysis/macon_ridge_location.py` (Test A, both stages);
- `scripts/analysis/macon_ridge_alignment.py` (Test C);
- if the gate is met, `scripts/analysis/terrace_margin_density.py` with `stan/terrace_margin_density.stan` (Test B);
- the `--bbox` option in `fetch_dem_windows.py` and the per-mound detection runs in `mound_volumes.py`;
- results in `results/macon_ridge/`, with Makefile targets.

Unit tests on synthetic inputs with known answers:

- a circle crossing one straight terrace edge, where E1 equals the chord and the circle's perimeter is not counted;
- two classes of equal area, where E2 equals ln 2;
- a circle partly over class O, where E1 and E2 change as specified under each O treatment;
- collinear footprints, where d = 0 and k equals the count;
- a line tangent to a footprint, where the distance is 0;
- Model E on a straight escarpment with equal h for every mound, where a line parallel to the escarpment intersects every footprint, so d* = 0 in every configuration;
- the Model D and Model E validation runs above.

The manuscript would gain a subsection in section 6 of about 400 words with one map figure (Test A surface with the Test C axis inset) and a Supplemental section S20. The manuscript is above its length target, so the subsection replaces text in §6.9 where it can.

## 8. Limitations to be stated in the text

- The landform classes are present-day geological proxies, and not all Holocene units existed during the Late Archaic.
- The radius, the class assignments, the treatment of land outside the mapped valley, and the placement-error scale are stipulated.
- Test A describes placement on mapped landforms, not choice, buffering, or persistence.
- Test B depends on a survey record and is not run without it.
- Test C compares two siting models and not every alternative. It establishes neither intent nor sequence.
- None of the tests dates Lower Jackson.
