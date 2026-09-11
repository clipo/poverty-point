# Poverty Point Signaling Model

Agent-based model of aggregation-based signaling (group-level index signaling via earthwork construction; band-level index signaling via exotic-goods acquisition) at Poverty Point, Louisiana (ca. 1700-1100 BCE). This project investigates why mobile hunter-gatherers constructed one of the largest earthwork complexes in prehistoric North America while accumulating exotic materials from across the midcontinent.

## Authors

- Carl P. Lipo (Binghamton University, ORCID 0000-0003-4391-3590) — corresponding author
- Diana M. Greenlee (Station Archaeologist, Poverty Point World Heritage Site, University of Louisiana at Monroe)
- Robert J. DiNapoli (Binghamton University, ORCID 0000-0003-2180-2195)

## The Puzzle

Poverty Point encompasses approximately 140 hectares of constructed landscape, including six concentric C-shaped ridges, 36 timber post circles, and Mound A (22 m high, 238,500 cubic meters of fill built in fewer than 90 days). Total earthwork volume is estimated at 750,000 to 1,000,000 cubic meters. Bayesian modeling of 157 radiocarbon dates places the occupation at 164-397 years (3535-3135 cal BP), with active earthwork construction compressed to roughly 75 years (ca. 3300-3225 cal BP). The site also served as a focal point for long-distance exchange networks spanning 1,600+ km (copper, galena, steatite, novaculite). Standard models of hunter-gatherer behavior predict mobility and minimal investment in fixed infrastructure, making this combination of massive collective construction and extensive individual exotic goods acquisition paradoxical.

## The Hypothesis

Poverty Point represents an **adaptive signaling system** operating through seasonal aggregation dynamics. Using multilevel selection theory (Price equation framework), the model shows that when environmental uncertainty exceeds a critical threshold, aggregation with monument construction and exotic-goods acquisition becomes fitness-enhancing:

1. **Environmental uncertainty** creates conditions favoring inter-group cooperation
2. **Seasonal aggregation** at locations with shortfall buffering provides resource stability and cooperation opportunities
3. **Monument construction** functions as a group-level *index* signal of collective cooperative-labor mobilization (the signal is hard to fake because the underlying labor is required to produce it)
4. **Exotic goods** function as band-level *index* signals of long-distance network access (a galena nodule from Potosi cannot be produced by a band that has not directly or indirectly accessed Potosi material)
5. Both signal types solve free-rider, partner-identification, and commitment problems without requiring aggrandizers, religious motivation, or incipient complexity
6. **Multi-drainage shortfall buffering** is the framework's distinctive prediction: aggregation concentrates at sites where multiple resource zones, drawing on independent shortfall drivers, deliver productivity during the periods when surrounding areas are in shortfall. Poverty Point's confluence position integrates four canoe-accessible drainages (Bayou Maçon, Mississippi, Tensas, Yazoo) with non-synchronized hydrographs, the strongest shortfall buffering of any LMV mound-building site

The framework treats convergence dynamics (Grooms et al. 2023; Kidder and Grooms 2024) as the contingent historical fact that supplied attained aggregation size at Poverty Point: multiple groups with independent histories converged on the type-site over a compressed window. Jaketown developed Poverty Point cultural traits 400+ years before the type-site, and exchange networks were distributed rather than radiating from a single center (Ward et al. 2022).

## Key Results

The framework delivers three classes of empirical evaluation: independent tests with stated bounds, calibration anchors, and consistency demonstrations conditional on inputs the framework does not derive. The §6 status table and the §7.4 audit in the manuscript catalog each evaluation explicitly. Headline findings:

- **Maintenance threshold and its simulation test (§2.4, §4.1)**: the two canonical fitness functions cross once, at $\sigma^* = 0.487$ at PP-scenario parameters ($\varepsilon = 0.35$, $n_{agg} = 25$; $0.678$ with no ecotone advantage, $0.442$ at the rubric value $\varepsilon = 0.49$). The agent-based sweep crosses parity at realized regional $\sigma = 0.474$ under the signal-conditional partner rule, against the analytical $0.487$, with the two layers evaluated at the same 100 km travel distance. The §4.2 phase-space boundary tracks the analytical $\sigma^*(\varepsilon)$ line across the joint $(\sigma, \varepsilon)$ plane, sitting below it by 0.008 to 0.024.
- **Mean-field bistability not reproduced (§2.5, §4.1)**: the general framework's mean-field treatment predicts a bistable band from $0.487$ to $0.653$ on the regional axis. Final adoption in the simulation is graded in $\sigma$ and independent of the starting fraction at every value tested (one of which lies inside the band), so the band is reported as an open prediction of the mean-field description rather than a result.
- **Signaling-vs-cooperation ablation (§4.3)**: the random-partner control crosses at $0.493$, a shift of $+0.019$ on the regional axis (about 4% of the threshold). The factorial channel ablation puts the main effects on strategy dominance at $+0.76$ for ecotone buffering, $+0.16$ for war avoidance, $+0.13$ for network buffering, and $-0.14$ for monument stock. The framework's discriminating empirical content lies on the spatial-flow dimension (§6.1), not the threshold-location dimension.
- **Person-weighted Price decomposition (§2.1, §S5.5)**: realized selection on the persons in aggregating bands is positive at and above the threshold (about $+0.0005$ per year, a cumulative displacement near $+0.05$ over 150 years) and indistinguishable from zero below it. It is two orders of magnitude smaller than the expected-fitness contrast the bands choose on, so the equilibrium is held mainly by the payoff-biased strategy-choice rule with realized differential reproduction adding a small push in the same direction.
- **Paleoclimate threshold proximity (§6.2, necessity condition met on the balance of the propagated probability)**: the proxy-derived regional $\sigma_{LMV} \approx 0.64$ (95% CI 0.41-0.94) exceeds $\sigma^*$ with propagated probability $0.848$, $0.689$, and $0.764$ under the rubric, flat, and GIS-mixture ecotone priors; joint propagation over the five $\sigma^*$-defining parameters gives $0.846$. Every gap interval crosses zero. The calculation is forward uncertainty propagation, not Bayesian updating.
- **Type-site calibration (anchor, not test; §6.1)**: the PP-scenario run accumulates $4{,}199 \pm 179$ investment units over eight 200-year replicates, giving a scaling factor of $178.6$ m³ per unit against the 750,000 m³ target.
- **Exotic distance decay (fails; §6.1)**: the uniform-acquisition decay curve returns Spearman $\rho = -0.40$ and log-space $R^2 = -1.27$ against the five published counts. The model underproduces all three distant materials (copper 54 against 155 recovered, galena 353 against 740, steatite 240 against 2,221 fragments) and overproduces both near ones (novaculite 3,664 against 101, crystal quartz 1,828 against 395); no material's replicate interval contains its count. Reported as the clearest negative result.
- **Hub concentration of durable exotics (§6.1, §7.2)**: the framework's discriminating claim, argued from its receiver structure rather than derived from its equations (the simulation carries no deposition state). The record matches: 95.7% of regional steatite and 97% of regional galena sit at the type-site, with hinterland quantities one to two orders of magnitude smaller.
- **Watson Brake (§6.3, fit rather than prediction)**: the equilibrium stock is proportional to attendance, so predicted volume scales as $n_{agg}^{\alpha+1}$ and additive labor (Erasmus's 2.6 m³ per person-day) is $\alpha = 0$, which overpredicts the 37,546 m³ LiDAR volume 6.4-fold; $\alpha = 1$ still overpredicts twofold. The exponent fitted on the four sites with verified volumes, $\alpha = 1.5$, brings Watson Brake to a ratio of $1.16$ while missing Jaketown by 2.5 and Lower Jackson by 5. Watson Brake is inside the fitted set, so this is calibration, not a passed test.
- **Construction tempo (§6.8)**: at Poverty Point 83% of labor over the 75-year active window is renewal of a near-saturated stock (cumulative maintenance-to-new ratio 5.01), against 3.06 for an episodic Watson Brake history. The event-density contrast runs 33 to 85 times on like-for-like construction windows and 6 to 85 times across every pairing of denominators, so its direction is supported and an order-of-magnitude claim holds only on the narrow denominators.
- **Cross-LMV screening (§6.4, sample-selection-bounded)**: all nine interior monument-building sites fall in the high-$\varepsilon$ band ($0.40$ to $0.49$) and the coastal Pearl River pair sits at the band's lower edge, so the screen discriminates weakly. The qualitative rubric does not track either GIS index (Saucier-geomorphic $\rho = 0.28$, EPA Level IV $\rho = 0.07$), and against the ordinal monument classes it correlates at $\rho = +0.62$ ($p = 0.043$) with a multiplicity caveat.
- **Multi-drainage shortfall buffering (§6.5, descriptive)**: modern USGS gauge data identify three substantively independent shortfall regimes at Poverty Point's confluence (Macon Ridge: Bayou Maçon + Tensas at $r = 0.90$ functioning as one; Mississippi mainstem; Yazoo Basin), the strongest multi-regime buffering among LMV mound-building sites. The temporal phenology hierarchy (§6.7, Figure 15) converges on the same conclusion. Modern-as-proxy concession explicit.
- **Cross-site magnitude (§6.6, withdrawn)**: the framework does not predict monument magnitude, which depends on attained crowd size; the crowd sizes earlier drafts used are unsourced and are withdrawn as inputs, and the cross-site magnitude correlation with them.
- **The visitor-band outflow asymmetry test (§7.4(f))** is identified as the genuinely signaling-discriminating empirical work the framework calls for; not performed in this article.

## Manuscript

The primary submission targets **Journal of Archaeological Method and Theory** (JAMT) and combines the theoretical framework with empirical evaluation against the Lower Mississippi Valley record:

| Component | Path |
|---|---|
| **Main text** | `docs/jamt/Manuscript.{md,docx}` |
| **Supplemental** | `docs/jamt/Supplemental.{md,docx}` |
| **Reference template** (pandoc styling) | `docs/jamt/reference_template.docx` |
| **Outline** | `docs/jamt/Merged_JAMT_Outline.md` |
| **Peer-review report** | `docs/jamt/peer_review_report.md` |
| **Source-check report** | `docs/jamt/source_check_report.md` |
| **Change log** | `CHANGELOG.md` |

The manuscript opens with Poverty Point as the canonical case, develops the multilevel-selection threshold framework, formalizes it in an ABM (motivated by Lewontin's 1974 distinction between dynamic and empirical sufficiency), validates the analytical predictions against agent-based simulation in §4 (phase transition, phase-space structure, signaling-vs-cooperation ablation, sensitivity), and evaluates the framework against the LMV record in §6 (eight evaluations catalogued in the §6 status table as calibration anchors, independent tests with stated bounds, or consistency demonstrations). Engages explicitly with cultural-historical accounts (Sanger 2023/2024 institutional flexibility; Kidder and Grooms 2025 revitalization; Sassaman 2005 structure-event-process; Carballo 2013 collective-action institutions; Peacock and Rafferty 2013 bet-hedging) and with the methodological challenge of evaluating mechanistic models against records assembled under culture-historical paradigms (Perreault 2019).

Supplemental structure:

- **§S1** ODD Protocol (complete model specification with signal-conditional receiver-response apparatus); §S1.4 includes the σ normalization-invariance demonstration
- **§S2** Parameter estimation and justification (Tables S1 symbol glossary; S2 full parameter list)
- **§S3** Sensitivity analyses; §S3.1 includes the joint parameter uncertainty propagation result for §6.2; §S3.6 documents the coupling-form sensitivity (multiplicative vs additive vs hazard composition)
- **§S4** Supplemental theoretical figures
- **§S5** Two unnumbered structural-architecture extensions (near-threshold parameter sweep; restructured network-saturation function)
- **§S6** Zone-access scoring rubric for Table 2
- **§S7-§S9** Detailed scenario results, testable predictions, supplemental empirical figures
- **§S10** Watson Brake bistable analysis
- **§S11-§S14** Magnitude-prediction gaps, GIS ecoregion comparison, Monte Carlo perturbation, per-material exotic decomposition
- **§S15** Modern hydrograph data: empirical test of multi-drainage independence
- **§S16** Seasonal resource phenology
- **§S17** Six numbered model components used in §6 (regime switching, per-event labor scaling, regional band allocation, water-route catchment, per-site $n_{agg}$ scale ratios, seasonally resolved aggregation timing) plus a consolidated list of priority follow-up work

### Predecessor manuscripts (archival)

Older drafts are preserved in `docs/_archive/` for version history but are not part of the active build. See `docs/_archive/README.md` for what each contains and how to rebuild any archived draft if needed:

- `docs/_archive/manuscript_AA/` — single-file *American Antiquity*–format draft
- `docs/_archive/manuscript_v2.0/` — split *JAS v2* draft (separate main and supplemental)
- `docs/_archive/manuscript_old/` — earliest single-file JAS-format drafts and various dated revisions plus method-development notes

These were merged into the current JAMT manuscript on 2026-05-03 to remove the dependency that paper 2 could not be submitted until paper 1 was accepted, and to let JAMT reviewers evaluate theory and application in one pass.

## Project Structure

```
poverty-point-signaling/
├── src/poverty_point/              # Core simulation package
│   ├── simulation.py               # Main simulation engine
│   ├── core_simulation.py          # Core simulation logic
│   ├── integrated_simulation.py    # Full integrated simulation (signal-conditional toggle)
│   ├── signaling_core.py           # Signaling equilibrium calculations
│   ├── agents.py                   # Band agent behavior and decisions
│   ├── environment.py              # Multi-zone resource dynamics
│   ├── environmental_scenarios.py  # Scenario definitions
│   └── parameters.py               # Model parameters
├── scripts/
│   ├── figure_generation/          # Active scripts producing Figures 1-15 + S01-S11
│   │   ├── README.md               # Figure-to-script mapping; "active vs archive" convention
│   │   └── _archive/               # Legacy figure scripts from earlier drafts (16 scripts)
│   ├── analysis/                   # GIS ε, sigma comparison, sensitivity, partial correlations
│   ├── data_extraction/            # PDF and data extraction tools
│   ├── exploration/                # Parameter space exploration
│   └── build_manuscript_v2.py      # Builds the archived v2.0 docx (active build is `make manuscript`)
├── data/
│   ├── site_coordinates.csv        # Site coordinates (lat/lon and UTM), exported from data/sites/late_archaic_sites.csv (canonical)
│   ├── site utms.xlsx              # Source UTM coordinates from field survey
│   ├── calibration/                # Archaeological calibration data
│   ├── paleoclimate/               # Paleoclimate proxy records
│   ├── geology/                    # USGS Saucier 1994 LMV geomorphology
│   ├── ecoregions/                 # EPA Level IV ecoregions (AR, LA, MS)
│   ├── compiled/                   # Compiled datasets
│   └── raw/                        # Raw source data
├── docs/
│   ├── jamt/                       # Active JAMT manuscript (Manuscript.md/.docx, Supplemental.md/.docx, reference template)
│   ├── _archive/                   # Older drafts (manuscript_AA, manuscript_v2.0, manuscript_old) preserved for history
│   ├── references/                 # Reference pipeline (44+ processed sources)
│   │   ├── claims/                 # Claims extractions with page numbers
│   │   ├── summaries/              # Structured source summaries
│   │   ├── INDEX.md                # Master reference index
│   │   ├── crosscheck_log.md       # Verification audit log
│   │   └── methods_code_alignment_report.md
│   ├── paper1_theory/              # Split-paper theoretical draft (legacy)
│   ├── paper2_empirical/           # Split-paper empirical draft (legacy)
│   ├── working/                    # Working notes
│   └── evidence/                   # Evidence documentation
├── figures/
│   ├── manuscript/                 # 15 active manuscript figures, named figure_NN_*.png/.pdf to match figure numbers
│   │   └── README.md               # Figure-to-script mapping
│   ├── supplemental/               # 11 active supplemental figures, named figure_SNN_*.png/.pdf to match figure numbers
│   │   └── README.md               # Figure-to-script mapping
│   ├── final/                      # Legacy outputs from earlier drafts (preserved for backwards compatibility)
│   └── integrated/                 # Legacy outputs from earlier drafts
├── results/
│   ├── analysis/                   # Phase space, Figure 8 ensemble, Price decomposition, results manifest
│   ├── ablation/                   # Uncertainty sweep, factorial channel ablation, memory probe, initial adoption
│   ├── bayesian/                   # Threshold-proximity uncertainty propagation
│   ├── calibration_replicates/     # Figure 12 replicate-spread data
│   ├── gis/                        # GIS-ε analysis results
│   ├── sensitivity/                # OAT, joint Monte Carlo, regional band allocation, etc.
│   └── tier3/                      # Tier-3 sensitivity extensions
├── Makefile                        # `make analyses`, `make figures`, `make manuscript`, `make all`, `make calibration`
├── requirements.txt                # Pinned package versions (Python 3.12.2)
├── REPRODUCE.md                    # Step-by-step reproduction guide
└── tests/                          # Test suite
```

## Model Architecture

The simulation consists of three interacting modules:

**Environment Module**: Four ecological zones (aquatic, terrestrial, mast, ecotone) with seasonal productivity cycles, stochastic shortfalls, and a specified inter-zone correlation structure. Ecotone locations provide variance reduction through portfolio effects, with effective uncertainty $\sigma_{eff} = \sigma(1-\varepsilon)$.

**Agent Module**: Bands (initialized at 25 ± 5 individuals and bounded to 5-50; band identity persists for a run, with no fission or fusion) choose annually between AGGREGATOR and INDEPENDENT strategies based on expected fitness. Aggregators travel to a central site, invest in monuments, acquire exotic goods, and form reciprocal obligation networks. Under signal-conditional mode (default), tie formation probability scales with each band's normalized monument-and-exotic display level (focal probability 0.20 + 0.20 × normalized own-display, partner-choice weights 0.5× to 1.5×); shortfall help is tie-strength weighted (strongest ties tapped first, multi-call until need is met); and aggregator network density augments local ε via $\varepsilon_{eff} = \varepsilon + (1-\varepsilon) \beta \rho$. Strategy decisions are probabilistic with a small softmax temperature ($\tau = 0.1$).

**Simulation Controller**: Executes a four-phase annual cycle (spring dispersal, summer aggregation, fall harvest, winter reproduction) over 200-500 year runs. Calibration uses 8 stochastic replicates of 200 simulated years per scenario.

The agent-based model serves as a **dynamic-sufficiency test** in Lewontin's (1974) sense: it asks whether the framework's individual-level mechanisms, when implemented as agent-level rules, actually produce the predicted aggregate behavior (sharp phase transition, lock-in dynamics, monument-network feedback) under stochastic, finite-population, spatially explicit conditions. Empirical sufficiency (whether the framework accounts for the LMV record) is a separate question, addressed in §6.

## Theoretical Framework

The model applies the canonical form of the multilevel signaling framework of DiNapoli and Lipo (submitted):

**Aggregator fitness**: $W_{agg} = (1 - C_{total}) \cdot S(\sigma_{site}, k_{eff}) \cdot K_{build}$

**Independent fitness**: $W_{ind} = S(\sigma, k_0) \cdot K_{non}$

where $S(\sigma, k) = 1 - \sigma / (1 + \gamma k)$ is the survival factor, $K_{build} = 1 - w_0 \sigma (1 - \phi r)$ and $K_{non} = 1 - w_0 \sigma$ are the war-avoidance factors for building and non-building groups, $C_{total}$ is the aggregation cost (travel + signaling labor + opportunity), $\sigma_{site} = \sigma(1-\varepsilon)$ is the locally-buffered uncertainty, and $r$ is monument-mediated conflict reduction. There is no additive individual-reward term: the canonical form is a pure product of the cost, survival, and war-avoidance factors, with $\lambda_W$ (derived from the labor anchor $C_{signal}$) the only quantity pricing the investment schedule. The framework's $\varepsilon$ encodes shortfall buffering through negative covariance between local zone productivity and the regional shortfall driver, not raw zone count.

The model implements the canonical form of the multilevel signaling framework of DiNapoli and Lipo (submitted), with $\lambda_W$ derived from the labor anchor and the between-group returns realized through survival and war avoidance. The composite feedback loop is retained only as a robustness diagnostic (`composite_lambda_fixed_point`), not as the mechanism generating $\sigma^*$.

## Reproducibility

The repository includes pinned dependency versions (`requirements.txt`) and a step-by-step regeneration guide (`REPRODUCE.md`). All stochastic simulations use deterministic seeds; running the canonical commands in REPRODUCE.md produces numerically identical outputs to those reported in the manuscripts and supplemental.

**Quick start.** From the project root:

```bash
make analyses    # rerun all analyses (GIS-ε, σ comparison, distance decay, sensitivity)
make figures     # regenerate every figure into figures/manuscript/ and figures/supplemental/
make manuscript  # rebuild active jamt docx (docs/jamt/Manuscript.docx + Supplemental.docx)
make all         # analyses + figures + manuscript (skips slow calibration; run that explicitly)
make calibration # rerun the calibration replicates (~15-30 min; produces Figure 12)
make sweeps      # rerun the long agent-based sweeps (about 2-13 hours depending on hardware)
```

**Container.** The `Dockerfile` provides a self-contained environment (Python 3.12, pinned dependencies, pandoc, and the figure fonts) that avoids the GEOS/PROJ/GDAL toolchain issues that make cartopy and geopandas hard to install natively. Build with `docker build -t poverty-point .` and run, for example, `docker run --rm -v "$PWD/figures:/opt/poverty-point/figures" poverty-point make figures`. Podman and Apptainer/Singularity are also supported; see "Reproducing in a container" in `REPRODUCE.md`. Every script derives the repository root from its own location, so the tree can be cloned to any path.

Figure-to-script mappings live in `figures/manuscript/README.md`, `figures/supplemental/README.md`, and `scripts/figure_generation/README.md`. Each active figure-generation script is named to match the figure number it produces (e.g., `create_figure_07_phase_transition.py` → Figure 7), and writes its output directly into the corresponding `figures/manuscript/` or `figures/supplemental/` folder with a clean numbered filename. Legacy scripts from earlier drafts are kept in `scripts/figure_generation/_archive/` for reference. See `REPRODUCE.md` for the full step-by-step.

External data dependencies:

| Dataset | Repo path | Source |
|---------|-----------|--------|
| LMV site UTM coordinates | `data/site utms.xlsx`, `data/site_coordinates.csv` | Field survey (NAD83, UTM Zone 15N for nine interior LA/MS sites; Zone 16N for the coastal MS pair) |
| Saucier (1994) LMV geomorphology | `data/geology/Saucier_Geomorph_shapefile/` | USGS ScienceBase 59b7ddd6e4b08b1644df5cf6 (doi:10.5066/F7N878QN) |
| EPA Level IV ecoregions (LA, MS, AR) | `data/ecoregions/{la,ms,ar}_eco_l4/` | EPA Office of Research and Development |

## Reference Pipeline

The project maintains a systematic reference pipeline with 44+ processed sources. Each source has:
- **Claims extraction**: Specific claims with page numbers, typed by evidence category
- **Structured summary**: Relevance assessment, key data, methodological notes, cross-source connections
- **INDEX entry**: Searchable by tags (chronology, construction, environment, signaling, exchange, etc.)

Key recent additions include revised Bayesian chronologies (Kidder and Grooms 2024), the convergence thesis (Grooms et al. 2023), rapid construction evidence (Kidder et al. 2021), ritual space documentation (Clay 2023; Hargrave et al. 2021), flood-driven collapse data (Kidder et al. 2018), and theoretical engagement with bet-hedging (Peacock and Rafferty 2013), institutional flexibility (Sanger 2023), the archaeology of awe (Sanger 2024), revitalization (Kidder and Grooms 2025), the multilevel-selection framework on territorial cases (DiNapoli et al. 2019), and ethnographic grounding for $\lambda_W$ (Hawkes 2000; Hawkes and Bliege Bird 2002; Wiessner 2002). Lewontin (1974) was added to motivate the dynamic-sufficiency framing of the ABM.

## Geology and Ecoregion Data

**Figure 1** uses the USGS digitization of Saucier (1994) Lower Mississippi River Valley geomorphology (ScienceBase item 59b7ddd6e4b08b1644df5cf6, doi:10.5066/F7N878QN, public domain). The figure distinguishes Holocene deposits (Mississippi alluvial valley, deltaic and chenier plains) from Pleistocene deposits (Wisconsin Stage valley trains, Prairie Complex including Macon Ridge, Deweyville Complex). Poverty Point's coordinates (NAD83, UTM Zone 15N: 649390 E / 3612125 N → 32.6366 N, −91.4074 W) fall on the Pleistocene `Pve` formation at the eastern margin of Macon Ridge. Site coordinates for all eleven Table 1 sites are drawn from `data/sites/late_archaic_sites.csv`, the canonical coordinate source (carrying the June 2026 corrections); `data/site_coordinates.csv` is a UTM-annotated export of the same coordinates.

**Figure 13** (and supplemental GIS analyses) use the EPA Office of Research and Development Level IV ecoregion classification (Omernik and Griffith 2014). Ecoregion shapefiles for Arkansas, Louisiana, and Mississippi are loaded from `data/ecoregions/{ar,la,ms}_eco_l4/`. The figure shows the 11 LMV mound-building sites with their 25 km foraging buffers overlaid on the Level IV polygon background. On the corrected site coordinates Caney's buffer crosses the highest count of distinct Level IV polygons (9), with Cowpen Slough (8) and Watson Brake (7) next; PP integrates 4. The 25-km terrestrial-buffer count does not predict observed monument scale. The framework's ε is operative through the *covariance-based* multi-drainage analysis of §6.5 (Figure 14) and the temporal-staggering analysis of §6.7 (Figure 15), not through static-buffer ecological diversity.

## Dependencies

See `requirements.txt` for pinned versions. Tested with Python 3.13 on macOS and Python 3.12 in the container.

- NumPy 2.4.3, SciPy 1.17.1, Pandas 3.0.1
- Matplotlib 3.10.8, Seaborn 0.13.2, NetworkX 3.3
- GeoPandas 1.1.0, Cartopy 0.25.0, Shapely 2.1.1, PyProj 3.7.2, Rasterio 1.4.2 (geospatial; conda-forge recommended on macOS)
- python-docx 1.1.0, PyYAML 6.0.1, tqdm 4.66.5
- Pandoc ≥ 3.0 (system package; for Markdown to Word conversion)

## Usage

See `REPRODUCE.md` for the complete reproduction runbook. Quick examples (run from project root):

Generate all figures:
```bash
make figures
```

Generate Figure 1 only (regional map with Saucier geology and 11 LMV sites):
```bash
PYTHONPATH=src python scripts/figure_generation/create_figure_01_poverty_point_map.py
```

Generate the calibration replicates (Figure 12; about 15-30 minutes for the underlying simulation):
```bash
make calibration
```

Build the active JAMT manuscript and supplemental Word documents:
```bash
make manuscript
```

Build an archived draft (e.g., AA single-file):
```bash
pandoc docs/_archive/manuscript_AA/Poverty_Point_AA.md \
    -o docs/_archive/manuscript_AA/Poverty_Point_AA.docx \
    --reference-doc docs/jamt/reference_template.docx \
    --resource-path docs/_archive/manuscript_AA \
    --from markdown --to docx
```

## Related Projects

This project applies the multilevel-selection signaling framework developed in parallel studies:
- **Rapa Nui** (Easter Island): Moai and ahu as territorial signals (DiNapoli et al. 2019)
- **Chaco Canyon**: Great houses and exotic goods as dual signaling channels

The theoretical framework (multilevel selection via the Price equation) is shared across all three projects, but model mechanics differ: Rapa Nui and Chaco are agriculturalists with territorial fixity; Poverty Point is a fission-fusion mobile-forager system in which cooperation is re-established with partial strangers each year. The aggregator/independent strategy formalism, the seasonal four-phase annual cycle, and the multi-drainage shortfall-buffering ε formulation are specific to the Poverty Point case.

## Key References

- Bliege Bird, R., Smith, E.A. 2005. Signaling theory, strategic interaction, and symbolic capital. *Current Anthropology* 46:221-248.
- Brent, R.P. 1973. *Algorithms for Minimization without Derivatives*. Prentice-Hall.
- Carballo, D.M. (Ed.) 2013. *Cooperation and Collective Action: Archaeological Perspectives*. University Press of Colorado.
- Clay, R.B. 2023. Two types of ritual space at the Poverty Point Site 16WC5. *American Antiquity* 88:187-206.
- DiNapoli, R.J., et al. 2019. Rapa Nui (Easter Island) monument (ahu) locations explained by freshwater sources. *PLoS ONE* 14:e0210409.
- Gibson, J.L. 2000. *The Ancient Mounds of Poverty Point: Place of Rings*. University Press of Florida.
- Grooms, S.B., Ward, G.M.V., Kidder, T.R. 2023. Convergence at Poverty Point. *Antiquity* 97:1453-1469.
- Hawkes, K., Bliege Bird, R. 2002. Showing off, handicap signaling, and the evolution of men's work. *Evolutionary Anthropology* 11(2):58-67.
- Kidder, T.R., Grooms, S.B. 2024. Chronological hygiene and Bayesian modeling of Poverty Point sites. *American Antiquity* 89:98-118.
- Kidder, T.R., Grooms, S.B. 2025. Performance, ritual, and revitalization at Poverty Point. *Southeastern Archaeology*, in press.
- Kidder, T.R., Henry, E.R., Arco, L.J. 2018. Rapid climate change-induced collapse. *Science China Earth Sciences* 61:178-189.
- Lewontin, R.C. 1974. *The Genetic Basis of Evolutionary Change*. Columbia University Press.
- Omernik, J.M., Griffith, G.E. 2014. Ecoregions of the conterminous United States. *Environmental Management* 54:1249-1266.
- Ortmann, A.L., Kidder, T.R. 2013. Building Mound A at Poverty Point. *Geoarchaeology* 28(1):66-86.
- Peacock, E., Rafferty, J. 2013. The bet-hedging model and Eastern Woodlands earthworks. In Fontijn et al. (eds.), *Beyond Barrows*, pp. 253-279. Sidestone Press.
- Sanger, M.C. 2023. Anarchy, institutional flexibility, and containment of authority at Poverty Point. *World Archaeology* 54:555-571.
- Sanger, M.C. 2024. The archaeology of awe. *Journal of Archaeological Method and Theory* 31:1462-1484.
- Sassaman, K.E. 2005. Poverty Point as structure, event, process. *Journal of Archaeological Method and Theory* 12(4):335-364.
- Saunders, J.W., et al. 2005. Watson Brake, a Middle Archaic mound complex. *American Antiquity* 70:631-668.
- Saucier, R.T. 1994. *Geomorphology and Quaternary Geologic History of the Lower Mississippi Valley*. U.S. Army Corps of Engineers, Vicksburg.
- Ward, G.M.V., et al. 2022. The view from Jaketown. *American Antiquity* 87:758-775.
- Wiessner, P. 2002. Hunting, healing, and Hxaro exchange. *Evolutionary Anthropology* 11(2):63-65.
