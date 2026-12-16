# Connectivity of the Poverty Point location: analysis design

Date: 2026-11-18. Version 2.5 (section 13 added 2026-11-19; section 14 approved, audited, and repaired 2026-11-19; not run). Version 2 was revised the same day after the Codex design audit; 2.1 and 2.2 add amendments and one correction made during the build, each marked where it occurs in sections 4 and 5 (`docs/audits/codex_audit_2026-11-18_spec_ledger.md`). Status: design, not yet built or run. Version 1 is at commit `adae3d4`.

## 1. Question and the claim a result can support

The manuscript states that the framework does not answer where monument building occurs, because all eleven Lower Mississippi Valley (LMV) sites meet its necessity condition. The author's hypothesis is that the Poverty Point location is distinctive in its spatial connectivity: it joins regions to the south and north and gives access to the sources of exotic materials.

The claim this analysis can support is descriptive (author decision, 2026-11-18): among navigable river locations in the evaluation region defined in section 5, the Poverty Point location ranks at a stated percentile for idealized geometric accessibility by water. It does not show that connectivity caused people to gather there, it does not derive crowd size, and it leaves the manuscript's limits on magnitude prediction (section 6.6) in place. The framework still does not derive location. A positive result lets the manuscript say that the location is unusually accessible and name that as an input the framework takes as given.

The seasonal-resource part of the hypothesis is not tested here. Sections 6.4 to 6.7 address it.

Everything below is fixed before any connectivity score is computed.

## 2. Author decisions (2026-11-18)

1. Comparison set: navigable river locations across the eastern United States, with the eleven sites marked on the same distribution.
2. Measures: access to exotic sources, reach to people, and north-south integration. The north-south measure must require a link between the Gulf coast and the interior basins.
3. Rivers: modern network as the primary analysis. Late Archaic courses are an additional scenario only where a mapped source supports them.
4. Distinctiveness is judged against fixed trunk and tributary-mouth localities and the other sites, with Lower Jackson treated as the same locality as Poverty Point.
5. Reporting: a main-text subsection of about 350 words with one map figure, full methods in the supplement.

## 3. Data

- River network: HydroRIVERS v1.0, North America (Lehner and Grill 2013). Fields used: `HYRIV_ID`, `NEXT_DOWN`, `LENGTH_KM`, `DIS_AV_CMS`, `ENDORHEIC`, `MAIN_RIV`. Downloaded to `data/hydrography/hydrorivers/` with the source URL and SHA-256 recorded in a README. The audit confirmed the fields exist from the HydroRIVERS documentation.
- Great Lakes: the five lakes from Natural Earth 10 m lakes, selected by name. No other lake or reservoir polygon is used. Rivers through reservoirs are represented by their HydroRIVERS reaches.
- Coast: Natural Earth 10 m land polygon (downloaded if absent from the cache) for the land-area grid and for identifying river mouths on the Gulf of Mexico.
- Sites: `data/sites/late_archaic_sites.csv` through `scripts/analysis/site_inputs.py`, with the recorded precision of each coordinate (0.05 km verified, 2.0 km unverified).
- Source regions: four points, because novaculite and crystal quartz share the Ouachita source. Copper (-88.3, 47.2), galena (-90.5, 38.0), steatite (-82.5, 35.0), Ouachita (-93.5, 34.5). These are the points drawn in the Figure 1 script and are not individually sourced. [UNVERIFIED: source-region coordinates]. Section 7 varies them.

## 4. Travel-cost model: a reach graph

Version 1 proposed a 4 km raster. The audit showed that the rasterization, edge costs, and topology were unspecified and that a raster can break or short-circuit narrow rivers. Version 2 uses the river reaches directly.

**Routing domain.** All HydroRIVERS reaches with outlet coordinates between longitude -105 and -70 and latitude 25 and 52, and with `DIS_AV_CMS` at or above the navigability threshold Q of the draw. The domain is larger than the evaluation region (section 5) so that reach is not cut off at an edge. A check reruns the reference draw with the domain reduced by 2 degrees on every side. Scores are accepted as free of edge effects if no site or comparator percentile on any reported measure changes by more than 1 point. If the check fails, the overall conclusion is withheld until the domain is enlarged and the run repeated (author decision 2026-11-18, build audit finding F4).

**Nodes.** One node at the downstream end of every retained reach.

**Edges, all undirected:**

- *River edges* join each reach node to the node of its `NEXT_DOWN` reach, with cost equal to the `LENGTH_KM` of that downstream reach, which is the river distance between the two downstream ends. Reach nodes at the same point (tributaries ending at one confluence) are joined at negligible cost. (Corrected 2026-11-18 during the build, before any score was computed. The audited text said the upstream reach's length, which is the wrong reach.)
- *Lake edges* are the edges of a Delaunay triangulation of the nodes that lie within 5 km of the same Great Lake, with cost equal to the distance between them times the open-water factor w. (Amended 2026-11-18 during the build, before any score was computed. Lake Superior alone has about 2,200 such nodes, so joining every pair gives several million edges.)
- *Coast edges* join every pair of Gulf of Mexico river-mouth nodes (reaches whose own `NEXT_DOWN` is 0 and that end within 10 km of the Gulf coast between longitude -97.5 and -82) that are less than 400 km apart, with cost equal to geodesic distance times 1.3 (to allow for coastline shape) times w.
- *Overland edges* are the edges of a Delaunay triangulation of all graph nodes together with the land-grid points of section 5, sites, comparators, and sources, with cost equal to geodesic distance times the land factor m. An edge is dropped if it is longer than 150 km or if its midpoint is not on land. (Amended 2026-11-18 during the build, before any score was computed. The version audited by Codex joined every pair of nodes within 60 km. With about 62,000 reach nodes at Q = 5 that gives several million edges and makes M2 infeasible to compute over 400 draws. A Delaunay triangulation has about three edges per node, and paths along it are typically a few percent longer than the straight line, which is small against the 3 to 15 range of m.)

**Points that are not network nodes** (sites, comparators, sources, land-grid points) are nodes of the triangulation. Sites, comparators, and sources are in addition joined by overland edges to every reach node within 60 km great-circle distance, subject to the same land-midpoint test. Routing from them is unrestricted, so the cheapest entry to the network is found by the algorithm and is not forced through the nearest node.

**Cost unit and symmetry.** Costs are in river-kilometer equivalents. A gathering requires each participant to travel out and back. On a round trip a river edge of length L costs L times (downstream cost + upstream cost), whichever direction is traveled first, so round-trip cost on rivers is symmetric and proportional to L. Upstream difficulty therefore changes only the ratio of river cost to land cost, which the land factor m already varies. All distances in this analysis are one-way distances on the symmetric graph, read as half of a round trip. The analysis does not represent rapids, seasonal flow, or the choice of a different return route.

Shortest paths use Dijkstra's algorithm (`scipy.sparse.csgraph.dijkstra`).

## 5. Reference population and measures

**Candidates.** Reach nodes on reaches with `DIS_AV_CMS` at or above Q whose coordinates lie between longitude -98 and -80 and latitude 29 and 45. This is the population every percentile refers to: navigable river locations in the central and eastern United States south of 45 degrees. Each candidate is weighted by its reach length, so the reference distribution is by river length and does not depend on how HydroRIVERS splits reaches. Because Q changes the candidate set, every reported percentile is accompanied by the number of candidates and total river length in that draw.

**M1, access to exotic sources (lower is better).** The mean of the four least-cost distances from the location to the source points. Secondary form: the largest of the four.

**M2, reach to people (higher is better).** The land area within least-cost distance B of the location. Land is represented by points on a 25 km equal-area grid over the routing domain's land, each standing for 625 square kilometers and attached to the graph as in section 4. This assumes people were spread evenly over land, because no Late Archaic population surface exists.

**M3, north-south integration (lower is better).** Half the least-cost distance from the location to the Gulf coast (the set of Gulf river-mouth nodes) plus half the mean of its least-cost distances to six interior basins (Upper Mississippi above the Missouri confluence, Missouri, Ohio above the Tennessee confluence, Tennessee, Arkansas, and Red). The distance to a basin is the distance to the nearest node in it. A basin is the set of reaches upstream of a fixed outlet reach, found by following `NEXT_DOWN`. The six outlet `HYRIV_ID` values were identified from the downloaded data at each confluence and are recorded in `data/hydrography/basin_outlets.json`. The Red River outlet is the last Red River reach above its confluence with the Black River, so that the Ouachita, Black, and Tensas drainage, which contains Poverty Point, is not part of the Red basin. With the outlet below that confluence Poverty Point would lie inside the basin at distance zero. Secondary forms: the plain mean of the seven distances, and the largest of the seven.

(Amended 2026-11-18 during the build, before any score was computed. The audited version 2 made the plain mean of seven distances primary. A unit test written for audit finding F1 failed on it: on a synthetic network a location inside a northern basin and far from the Gulf scored better than a mid-trunk location, because six interior basins outweigh one Gulf term. That contradicts the author's requirement that a location score well only if it is close to both. The equal-weight form meets the requirement. Its expected behavior is stated here in advance. Along a single trunk the sum of the distance to the downstream end and the distance to an upstream confluence is constant, so the measure is flat along the Mississippi below the Red River mouth and rises to the north. It therefore favors the lower trunk as a whole, and a location off the trunk, such as Poverty Point, is not expected to beat the trunk comparators south of it. The plain mean is instead smallest near the Ohio and Tennessee confluences. Neither form was chosen by its effect on Poverty Point's rank.)

Distances are great-circle distances on a sphere of mean Earth radius, in the graph and in the baselines.

Equal weight is given to each source in M1 and each region in M3. No evidence in the repository supports unequal weights.

**Baseline for each measure.** The same measure computed with straight-line (geodesic) distance in place of network distance. The difference between a location's network percentile and its straight-line percentile is its river-specific advantage. A location that scores well on both is well placed geographically. A location that scores well only on the network measure owes its position to the rivers.

**Percentiles.** A location's percentile on a measure is the length-weighted share of candidates it beats, plus half the share it ties (midpoint convention), scaled so that 100 is best connected. A draw in which more than 25% of candidate length ties with Poverty Point on a measure is saturated. A saturated draw does not count toward the share of draws at or above the 90th percentile, and the share of saturated draws is reported. (Made explicit 2026-11-18 after the build audit, finding F5, by author decision, before any score was computed.)

## 6. Comparators

Fixed coordinates, attached to the graph as points:

| Locality | Longitude | Latitude |
|---|---|---|
| Ohio River mouth (Cairo) | -89.18 | 37.00 |
| Memphis | -90.05 | 35.15 |
| Arkansas River mouth | -91.07 | 33.78 |
| Yazoo River mouth (Vicksburg) | -90.88 | 32.35 |
| Natchez | -91.40 | 31.56 |
| Red River mouth | -91.75 | 31.02 |
| Baton Rouge | -91.19 | 30.45 |

The Yazoo mouth and Vicksburg in the author's list are one locality. The other ten sites are also scored. Lower Jackson is 2.9 km from Poverty Point and is reported with it as one locality.

## 7. Uncertain inputs

The parameters below are not measured. Their ranges are stipulated scenarios, not priors supported by evidence, and the analysis is forward propagation of those input ranges. It is not a posterior. Each draw samples all inputs jointly and independently:

- Land factor m: log-uniform on 3 to 15.
- Navigability threshold Q: log-uniform on 5 to 50 cubic meters per second.
- Open-water factor w for the Great Lakes and Gulf coast: uniform on 1 to 3.
- Budget B for M2: log-uniform on 150 to 900 river-kilometer equivalents one way. At the 30 km per day the manuscript already assumes for canoe travel (Supplemental S17.3; itself unsourced) that is 5 to 30 days each way.
- Source points: each displaced by a bivariate normal draw with standard deviation 75 km, redrawn if the displaced point is not on the mainland, meaning in water or on an island. (Amended 2026-11-18 after the first run. In that run the copper point, on the narrow Keweenaw Peninsula, fell in Lake Superior in 246 of 400 draws and was cut off from the graph in 141 of them, which made M1 infinite for every location and gave Poverty Point a percentile of zero by the non-finite rule. Those draws were invalid for every location. Redraws use a second random stream, so the other inputs of every draw, and therefore M2 and M3, are unchanged. The first run's summary is kept at `results/connectivity/run1_sources_in_water/`. Its outcome under the decision rules was the same as the corrected run's.)
- Site coordinates: each displaced by a bivariate normal draw with standard deviation equal to its recorded precision.

[UNVERIFIED: canoe and overland travel rates; no source in the repository.]

400 draws, fixed seed, draws saved. At a probability of 0.8 the Monte Carlo standard error is 0.02. So that the weighting of the ranges is not hidden, results are also tabulated at the 27 fixed combinations of m in {3, 7, 15}, Q in {5, 15, 50}, and B in {150, 400, 900}, with w = 2 and no displacement.

## 8. Decision rules

For each primary measure (M1 mean, M2, M3), on the modern network:

- **Percentile criterion.** Met if the share of draws in which Poverty Point's percentile is at or above 90 is at least 0.85. (0.85 and not 0.80, so that a pass is more than two Monte Carlo standard errors above 0.8.) Failed if the median percentile is below 75. Otherwise inconclusive.
- **Locality criterion.** Met if, in at least 85% of draws, Poverty Point scores better than at least five of the seven comparators.

Interpretation, fixed in advance:

| Outcome on a measure | What the manuscript says |
|---|---|
| Both criteria met | The location is distinctive on this measure. |
| Percentile met, locality not | The lower Mississippi trunk is well connected on this measure, and this location is not distinguished from the rest of it. |
| Percentile inconclusive or saturated | Not established. |
| Percentile failed | The location is not unusually connected on this measure. |

The manuscript states that connectivity distinguishes the Poverty Point location only if both criteria are met on at least two of the three primary measures. With fewer, it reports each measure's outcome and keeps the present statement that the framework does not answer where.

Secondary forms, straight-line baselines, fixed-combination tables, other sites' scores, and any Late Archaic scenario are reported and cannot change the outcome above.

## 9. Late Archaic river courses

The primary analysis uses modern rivers and says so. (Section rewritten 2026-11-18, after the primary run and before any scenario was run, when the author supplied Saucier 1994 Volume I, Arco et al. 2006, and Kidder et al. 2008. Page-numbered extracts are in `docs/references/claims/`.)

**What the sources say about the Poverty Point occupation.** The stream beside the site, Joes Bayou and Bayou Macon, formed as a Mississippi distributary at about 4000 to 3800 cal BP and was an underfit stream during the occupation (Kidder et al. 2008:1263-1264; Arco et al. 2006:594). The Arkansas course in the Tensas Basin was abandoned before about 5200 cal BP (Kidder et al. 2008:1262; Arco et al. 2006:610). The modern network has Bayou Macon as a stream of about 36 cubic meters per second 2 km from the site, which approximates that condition, so no change is made there. In Saucier's reconstruction the Mississippi in Stage 2 was divided north of Vicksburg between an eastern channel through the Yazoo Basin and a western channel along the present river's route, which he calls a very tenuous identification (Saucier 1994:262, 329). The western channel coincides with the modern river, and the eastern channel cannot be traced as HydroRIVERS reaches from the text alone, so no Mississippi scenario is run. The Stage 2 Arkansas River followed Bayou Bartholomew to the vicinity of Bastrop, entered the Ouachita lowland, and continued down the western margin of the valley (Saucier 1994:273), with a date of 3,890 years B.P. from its point bar deposits and an estimated end at 2,200 years B.P. (Saucier 1994:274). Kidder et al. (2008:1263) question the dating of that course.

**Scenarios.** Three runs use the same 400 draws as the primary analysis. Inputs are in `data/hydrography/arkansas_stage2.json`, written by `connectivity_prepare.py`.

1. *Control.* The modern network, with the Arkansas basin redefined as the reaches upstream of the Arkansas River reach nearest the head of Bayou Bartholomew (reach 70711854, near Pine Bluff). The redefinition is needed because the scenarios change the lower course, and the control isolates its effect.
2. *Stage 2 course added.* The control, plus the Bayou Bartholomew main stem (48 reaches, 425 km, from its head to the Ouachita near Sterlington) given the discharge of the Pine Bluff reach, so that it is navigable in every draw. The head of the bayou is joined to the Pine Bluff reach by a link of 1.3 times the 11.8 km straight-line gap. The Ouachita below the junction is already navigable in every draw. The modern lower Arkansas is kept.
3. *Stage 2 course replacing the modern one.* As 2, with the 34 modern Arkansas reaches between Pine Bluff and the Mississippi removed.

The Arkansas basin is deliberately not defined as everything upstream of the Stage 2 Arkansas mouth. That definition would take in the Ouachita, Black, and Tensas drainage and put Poverty Point inside the basin at distance zero, the same problem avoided for the Red River in section 5.

These are hypothetical changes to the modern network, not a reconstruction of the Late Archaic network. They are reported beside the primary result and cannot change its outcome. Expectation stated in advance: M1 and M2 change little for Poverty Point; M3 may improve for Poverty Point and at least as much for Watson Brake, Frenchman's Bend, and the lower trunk.

## 10. Relation to analyses already in the manuscript

**Withdrawn 2026-11-19.** The comparison with the S17.4 water-route catchment described below was not built. The two analyses use different networks and travel rules, and the comparison would add no test of the proposition examined here. The withdrawal is stated in Supplemental §S19.8 (numbered S19.7 before the section on exploratory test 2 was added). Lower Jackson is reported beside Poverty Point in Table S19.2 as the same locality.


Supplemental S17.4 assigns each site hand-coded access weights to four drainages within one canoe-day, to estimate shortfall buffering. Supplemental S17.3 allocates bands among the eleven sites using straight-line travel. This analysis differs from both: it concerns travel at the scale of the eastern United States, and it uses routed distance on the river network. It does not replace the S17.4 weights, which concern local buffering. The supplement will state the difference, and will report for each site the number of the four S17.4 drainages reached within 30 river-kilometer equivalents on the graph, beside the hand-coded weights, with any disagreement listed.

## 11. Outputs and tests

- `scripts/analysis/connectivity_analysis.py`, `results/connectivity/` (summary JSON, saved draws, per-draw scores for sites and comparators), and a Makefile target.
- `scripts/figure_generation/create_figure_16_connectivity.py`: maps of the three primary measures at the reference draw (m = 7, Q = 15, w = 2, B = 400) with sites, comparators, and sources. No title; viridis; 300 dpi; 7 inches wide.
- Tests on synthetic networks with known answers: a tree where the cheapest entry is not the nearest node (audit F3); a north-only location that must score poorly on M3 (F1); length-weighted percentiles with ties (F9); a rescaling test showing ranks are unchanged when all costs and B are multiplied by one constant and can change when B is held fixed (F6); the domain-reduction check (F4).
- Manuscript: new subsection in section 6, Supplemental section S19, and the "where" statements revised according to the table in section 8.

## 12. Limitations to be stated in the text

The measures describe the geometry of the modern river network. Modern discharge stands in for Late Archaic navigability, and dams, levees, and channel changes are ignored. Population is assumed uniform over land. Sources are points with stipulated uncertainty. Costs are stipulated ratios, not measured travel times. The analysis does not show that people used these routes or that access caused aggregation.

## 13. Exploratory test: connected locations on flood-free ground (added 2026-11-19)

**Status and why it is exploratory.** This test was designed after the primary result was known (connectivity does not distinguish the location; section 8 outcome 0 of 3). The author then proposed that the location matters because flood-free ground on Macon Ridge meets navigable water. The test cannot overturn the primary outcome. It is reported beside it and labeled as designed after the fact. Its definition is fixed here before any restricted percentile is computed.

**Question.** Among navigable river locations in the Lower Mississippi alluvial valley that lie beside ground that does not flood, is the Poverty Point location unusually well connected?

**Data.** The USGS digitization of the Saucier (1994) plates (`data/geology/Saucier_Geomorph_shapefile`, Wacaster et al. 2017), which classifies the valley floor into Holocene and Pleistocene units. Its extent is longitude -93.0 to -88.8 and latitude 29.0 to 37.3.

**Definitions.**

- *Mapped valley*: the union of all polygons in the shapefile.
- *Flood-free ground*: land that is not a Holocene unit. Inside the mapped valley this is the Pleistocene units (valley trains such as Macon Ridge, the Prairie Complex, and others). Outside it this is the uplands and bluffs, including upland remnants enclosed by the valley such as Crowley's Ridge. Holocene units are treated as subject to flooding. This is a geological proxy and not a flood model: low Pleistocene surfaces can flood and high Holocene natural levees may not, and unmapped tributary floodplains in the uplands are counted as flood-free.
- *Restricted candidates*: candidates of section 5 whose node lies inside the mapped valley and within D of flood-free ground (distance zero if the node is on it). D = 2 km is the main value. D = 1 km and D = 5 km are reported as sensitivity.

**Measures and reporting.** The same three primary measures, the same graph, and the same 400 draws as the primary analysis. Poverty Point's percentile is computed among the restricted candidates, weighted by reach length. The percentile criterion of section 8 (share of draws at or above 90 of at least 0.85; failed if the median is below 75) is applied and reported as an exploratory outcome for each measure, with the number of restricted candidates and their total length. The locality criterion is not repeated: by the author's general knowledge four of the seven comparators (Memphis, Vicksburg, Natchez, Baton Rouge) stand on bluffs beside the river, so the primary locality comparison already compares Poverty Point with flood-free trunk locations. [UNVERIFIED: bluff setting of those four towns; the restricted-candidate flag of the reach nearest each is reported as the check.] The other sites are scored in the same way.

**Expectation stated in advance.** The restricted set includes the reaches where the Mississippi runs against its eastern valley wall, which are among the best-connected locations in the primary analysis. Poverty Point is therefore not expected to reach the 90th percentile on M1 or M2. If it does not, the manuscript states that the combination of flood-free ground and water access does not distinguish the location on these measures either, and describes the terrace setting as sourced description only (Ford 1954:283).

**What the test cannot show.** That flood safety mattered to the builders, or that Poverty Point differs from the rest of the eastern edge of Macon Ridge. Lower Jackson and Insley share the setting and are reported with it.

**Outputs.** `data/hydrography/connectivity_floodfree.csv` (per reach: in the mapped valley, on a Holocene unit, distance to flood-free ground), written by `connectivity_prepare.py`. Restricted percentiles are stored in `draws.npz` and summarized under `floodfree` in `connectivity.json`. The primary numbers must be unchanged by the addition, which is checked against the committed results.

## 14. Exploratory test 2: equal access from a persistent location (approved 2026-11-19; audited and repaired 2026-11-19; run 2026-11-19: not supported)

**Result, 2026-11-19.** Not supported. Criterion 1 failed at 2, 1, and 5 km (median percentiles 45.0, 43.0, 47.3; pass share 0 at each). Criterion 2 not met (share 0.000; Memphis has the lower cost in every draw). Lower Jackson is not distinguishable from Poverty Point (median paired difference -0.9). Reported in Supplemental §S19.7 and main text §6.9.

**Status.** Approved by the author on 2026-11-19. Audited by Codex the same day (`codex/audits/2026-11-19_spec_*`; ledger `docs/audits/codex_audit_2026-11-19_spec_ledger.md`). This text is the repaired version. The six audit findings changed the decision rules, the extent report, the scenario population, the disclosure, and the wording of the proposition. Nothing in this section has been computed. It is the third test of the location question. The first (section 8) and second (section 13) did not distinguish the Poverty Point location.

**Proposition, and its standing.** Two hypotheses motivate the test. Neither is derived from the model's equations. (a) A gathering site whose monument persists is favored, because in the model the stock of signal value decays and earthworks on active floodplain are buried or eroded. (b) A site that hosts bands from several regions is favored if the travel cost for the worst-placed region is low. The model contains no competition among locations and no participant home regions, so (b) is an added assumption. The proposition tested is that Poverty Point is unusual among persistent locations in its cost to the farthest destination.

**What was known when the test was defined.**

Results inspected before the measure, restriction, and rules were chosen:

- `M3_max` among all candidates: Poverty Point median percentile 92.5, 97.0% of draws at or above 90, at least five of seven trunk points outranked in 40% of draws, median of four outranked. The measure was chosen with this in view.
- `M1_max`, the same idea with the four source regions: median percentile 47.2.
- `M3_mean7`: median percentile 88.0, 19.5% of draws at or above 90.
- The primary measures among all candidates, including which trunk points outrank Poverty Point on `M3` in what share of draws.
- The primary measures in the flood-free set at 1, 2, and 5 km (section 13), including the per-site medians. On `M3` at 2 km they are 74.8 for Poverty Point, 76.4 for Lower Jackson, and 74.7 for Insley. The 2-point margin of rule 5 was set knowing these three values lie within 2 points of each other.
- Which trunk points have their nearest reach in the flood-free set at 2 km (Memphis, Natchez, Baton Rouge). The trunk criterion was defined from this.
- The Arkansas scenario results for the primary measures (section 9).

Available but not inspected: the share of draws in which each individual trunk point is outranked on `M3_max` (in `connectivity.json`), and the restricted percentiles of `M3_max`, `M1_max`, and `M3_mean7` (in `draws.npz`, a by-product of the section 13 run).

Inherited without change: the candidate definition, the seven destinations, the 400 draws, the 90th-percentile and 85% thresholds, the saturation threshold, and the restriction distances. Newly stipulated here: the trunk criterion and the 2-point margin.

The test is exploratory whatever its outcome. A supporting outcome would be reported as a lead that needs confirmation on data not used here, and not as an explanation of the location.

**Why regions and not sources.** The proposition concerns where participating bands came from. Source regions are where materials originated, and material can pass through several hands. The seven destinations of section 5 stand for directions of approach by water. No evidence in the repository identifies the home regions of participants, so the destinations are a stipulated stand-in. [UNVERIFIED: participant home regions]

**Definitions. No new quantities are introduced.**

- *Persistent locations*: the restricted candidates of section 13 (in the mapped alluvial valley, within D of land that is not a Holocene unit). D = 2 km is the main value. D = 1 km and D = 5 km are sensitivity.
- *Measure*: `M3_max` as defined in section 5 (the largest of the least costs to the Gulf coast and to each of the six interior basins; lower is better), on the modern network, over the same 400 draws.
- *Saturated draw*: more than 25% of persistent river length ties with Poverty Point (section 8).

**Decision rules.**

1. *Percentile criterion*, evaluated at each D. The pass share is the proportion of all 400 draws in which Poverty Point is at or above the 90th percentile of persistent locations, weighted by reach length, and the draw is not saturated. This is the rule of section 8. The outcome is the first that applies:
   - *cannot discriminate*, if more than 25% of draws are saturated;
   - *met*, if the pass share is at least 0.85;
   - *failed*, if the median percentile over all draws is below 75;
   - *inconclusive*, otherwise.
2. *Trunk criterion.* In a draw Poverty Point passes if its `M3_max` is strictly lower than that of each of Memphis, Natchez, and Baton Rouge, using the scores of the named points. Ties do not pass. The criterion is met if Poverty Point passes in at least 85% of all draws, and is not met otherwise.
3. *Extent*, at D = 2 km, with no pass mark. For each draw, the length of persistent river whose `M3_max` is at or below Poverty Point's, in kilometers and as a share of persistent length. Reported as the median and the 5th to 95th percentile of draws. For every named site and trunk point, the proportion of draws in which its `M3_max` is at or below Poverty Point's. (The count of separate stretches in the first version is withdrawn. Audit finding F2: it could not be computed without several new definitions.)
4. *Conclusion*, the first row that applies:

   | Criterion 1 at 2 km | Criterion 2 | Criterion 1 at 1 km and 5 km | Conclusion |
   |---|---|---|---|
   | cannot discriminate | any | any | The test cannot discriminate. No statement about the location. |
   | failed | any | any | Not supported. |
   | inconclusive | any | any | Inconclusive. Reported as such, not as failed. |
   | met | not met | any | Not supported: flood-free trunk locations do as well. |
   | met | met | failed at either | Not supported: the result depends on the restriction distance. |
   | met | met | met, inconclusive, or cannot discriminate at both | Supported as an exploratory lead. |

5. *Neighboring sites.* For Lower Jackson and for Insley separately, the statistic is the median over the 400 draws of Poverty Point's percentile minus the site's percentile, both on `M3_max` among persistent locations at 2 km. If its absolute value is 2 points or less, the site is reported as not distinguishable from Poverty Point on this measure. If Lower Jackson is not distinguishable, any conclusion is stated for the locality that contains both sites and not for the earthworks. The statement names the sites compared. It makes no claim about the rest of Macon Ridge.

**Checks reported with the result, none of which changes the conclusion.**

- Criterion 1 at 2 km with `M1_max` and with `M3_mean7`, so that the dependence on the choice of destinations is visible.
- The three Arkansas scenarios of section 9. The comparison population in every scenario is the modern persistent set: reaches a scenario adds are never candidates, because they carry no geological classification, and a modern reach a scenario removes drops out. The number of persistent candidates is reported for each scenario. Only travel costs differ between scenarios.

**If the test is not supported, inconclusive, or cannot discriminate.** The manuscript states the outcome under its own label and that three tests of location did not distinguish the site. It may add, labeled as a hypothesis, that the realized location could be one of many suitable places. The mean-field bistable interval (main text section 2.5) concerns whether aggregation becomes established in a population. It is not a derived prediction about which place is chosen, and the manuscript will not present it as one. Lower Jackson, a Middle Archaic mound 3 km away, may be cited as prior use of the locality, without a claim that it caused the choice.

**What the test cannot show.** That persistence or equal access entered anyone's decision, that the seven destinations correspond to participant regions, or that the provisioning capacity of the locality (food within a day's foraging at the season of gathering) is unusual. Provisioning is not measured anywhere in this analysis.

**Author decisions.**

1. 2026-11-19: the seven existing destinations of section 5 are used.
2. 2026-11-19: the full test is run with decision rules, and the disclosures above are reported with the result.
3. 2026-11-19, after the audit: the pass share is taken over all draws as in section 8 (F1). Extent is reported as length and named points, without a stretch count (F2). Scenarios use the modern persistent set (F4).
