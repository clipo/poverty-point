# Figure-generation scripts

This folder contains the scripts that produce the figures in the active JAMT manuscript and supplemental.

## Active scripts (referenced by `make figures`)

Each script writes its output directly to `figures/manuscript/figure_NN_*.{png,pdf}` or `figures/supplemental/figure_SNN_*.{png,pdf}`. Script names and output stems agree for most figures but not all, so the tables below give both.

**Manuscript figures (1-15).** Several scripts keep a name from an earlier
numbering; the output stem is authoritative and is given where it differs.

| Figure | Script | Output stem |
|---|---|---|
| Figure 1 | `create_figure_01_poverty_point_map.py` | `figure_01_poverty_point_map` |
| Figure 2 | `create_figure_02_site_architecture.py` | `figure_02_site_architecture` |
| Figure 3 | `create_figure_03_mls_decomposition.py` | `figure_03_mls_decomposition` |
| Figure 4 | `create_figure_04_ecotone_seasonal.py` | `figure_04_ecotone_seasonal` |
| Figure 5 | `create_figure_05_fitness_crossover.py` | `figure_05_fitness_crossover` |
| Figure 6 | `create_figure_06_model_architecture.py` | `figure_06_model_architecture` |
| Figure 7 | `create_figure_07_phase_transition.py` | `figure_07_phase_transition` |
| Figure 8 | `create_figure_08_temporal_dynamics_ensemble.py` | `figure_08_temporal_dynamics` |
| Figure 9 | `create_figure_09_phase_space_replicated.py` | `figure_09_phase_space` |
| Figure 10 | `create_figure_09_regional_chronology.py` | `figure_10_regional_chronology` |
| Figure 11 | `create_figure_11_paleoclimate.py` | `figure_11_paleoclimate_proxy` |
| Figure 12 | `create_figure_12_calibration.py` (use `--from-cache` to skip the 8-replicate run) | `figure_12_calibration` |
| Figure 13 | `create_figure_12_gis_ecoregions.py` | `figure_13_gis_ecoregions` |
| Figure 14 | `create_figure_13_multi_drainage.py` | `figure_14_multi_drainage` |
| Figure 15 | `create_figure_14_seasonal_phenology.py` | writes `figure_14_seasonal_phenology`; the Makefile renames it to `figure_15_seasonal_phenology` |
| Figure 16 | `create_figure_16_connectivity.py` | reads `results/connectivity/reference_fields.npz` and `connectivity.json` |

**Supplemental figures (S01-S12).** Output stems match the supplemental figure
numbers; the script names do not. `figures/supplemental/README.md` carries the
authoritative mapping.

| Figure | Script | Output stem |
|---|---|---|
| Figure S01 | `create_figure_S01_sensitivity_tornado.py` | `figure_S01_sensitivity_tornado` |
| Figure S02 | `create_figure_S02_joint_mc_diagnostic.py` | `figure_S02_joint_mc_diagnostic` |
| Figure S03 | `create_figure_S03_conceptual_signaling_system.py` | `figure_S03_conceptual_signaling_system` |
| Figure S04 | `create_figure_S04_factorial_ablation.py` | `figure_S04_factorial_ablation` |
| Figure S05 | `create_figure_S03_price_decomposition.py` | `figure_S05_price_decomposition` |
| Figure S06 | `create_figure_S10_initial_adoption.py` | `figure_S06_initial_adoption` |
| Figure S07 | `create_figure_S05_ablation_n20.py` | `figure_S07_ablation_n20` |
| Figures S08 + S09 | `create_figures_S06_S07_sigma_sweeps.py` (multi-output) | `figure_S08_sigma_vs_aggregation`, `figure_S09_sigma_vs_cost` |
| Figure S10 | `create_figure_S08_obligation_network.py` (runs its own 500-year simulation) | `figure_S10_obligation_network` |
| Figure S11 | `create_figure_S09_exotic_distance_decay.py` | `figure_S11_exotic_distance_decay` |
| Figure S12 | `create_figure_S12_tree_ring_drought.py` (reads the Stahle et al. 2013 workbook in `pdfs/`, which is not tracked, and `data/raw/noaa_louisiana_division_2/`) | `figure_S12_tree_ring_drought` |

The testable-predictions summary that was Figure S04 in earlier versions of the
supplement has been withdrawn; its script is in `_archive/` and its render in
`figures/_archive/`.

To regenerate every active figure, run `make figures` from the project root.

## Archived scripts (`_archive/`)

The `_archive/` subfolder contains 16 scripts from earlier drafts of this project. They are preserved for reference but are not invoked by `make figures` and do not produce figures referenced by the current JAMT manuscript or supplemental. Examples:

- `abm_validation.py` — validation figures from an earlier ABM iteration
- `dissertation_guide_figures.py` — figures used in a dissertation chapter version
- `pacific_comparison_figures.py` — pacific-rim comparison figures from an earlier theoretical scope
- `population_dynamics.py`, `monument_trajectories.py`, `theoretical_phase_space.py`, `price_equation_figures.py`, etc. — single-purpose visualizations from prior drafts

If you need to regenerate one of these, invoke it directly with `python scripts/figure_generation/_archive/<script>.py`. Output paths in those scripts may still point to the legacy `figures/final/` or `figures/integrated/` locations.

## Adding a new figure

1. Pick the next available number (or the figure number it replaces).
2. Create `scripts/figure_generation/create_figure_NN_short_name.py` for a manuscript figure or `create_figure_SNN_short_name.py` for a supplemental.
3. The script should write to `figures/manuscript/figure_NN_short_name.{png,pdf}` (or the supplemental equivalent) at 300 dpi.
4. Add the script to the appropriate block in the `figures:` target of the project-root `Makefile`.
5. Update this README and the figures-folder READMEs (`figures/manuscript/README.md` and `figures/supplemental/README.md`) with the new mapping.
