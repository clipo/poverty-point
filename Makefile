# Poverty Point Costly Signaling — reproducibility targets.
#
# See REPRODUCE.md for full step-by-step documentation of each analysis,
# random-seed strategy, and expected outputs.
#
# Standard targets:
#   make figures      regenerate every figure in figures/manuscript/ and figures/supplemental/
#   make sweeps       rerun the long canonical-core ABM sweeps (~13 hours; see scripts/run_canonical_sweeps.sh)
#   make calibration  rerun the calibration replicates (~15-30 min; produces Figure 12)
#   make analyses     rerun all closed-form analyses (GIS-eps, sensitivity, Bayesian, tier-3, axis audit)
#   make manuscript   build the Manuscript and Supplemental docx files
#   make all          analyses + figures + manuscript (skips slow sweeps/calibration; run those explicitly)
#   make clean        remove generated docx files (keeps figures and JSON results)

PYTHON ?= .venv/bin/python
SCRIPTS_FIG := scripts/figure_generation
SCRIPTS_ANA := scripts/analysis

.PHONY: all figures sweeps calibration analyses manifest manuscript clean help connectivity-inputs macon-ridge-a macon-ridge-c

help:
	@echo "Poverty Point Costly Signaling reproducibility targets:"
	@echo "  make figures      regenerate every figure"
	@echo "  make sweeps       rerun the long canonical-core ABM sweeps (~13 hours)"
	@echo "  make calibration  rerun calibration replicates (~15-30 min; Figure 12)"
	@echo "  make analyses     rerun closed-form analyses (GIS-eps, sensitivity, Bayesian, tier-3, axis audit)"
	@echo "  make manuscript   build Manuscript and Supplemental docx files"
	@echo "  make all          analyses + figures + manuscript (skips slow sweeps/calibration)"
	@echo "  make clean        remove generated docx files"

all: analyses figures manuscript

# --- Long ABM sweeps (slow; ~13 hours total) --------------------------------
# Produces the stable JSON inputs several figures below depend on:
# results/analysis/figure_8_ensemble.json, results/analysis/price_decomposition.json,
# results/ablation/factorial_channel_ablation.json,
# results/ablation/phase_transition_sweep.json,
# results/analysis/phase_space_replicated.json,
# results/calibration_replicates/calibration_replicates.json (+ Figure 12),
# results/analysis/phase_space_fine.json. Not invoked by `make figures` or
# `make all`; run explicitly, then `make figures` once the JSON exists.

sweeps:
	scripts/run_canonical_sweeps.sh

# --- Figures ---------------------------------------------------------------

figures:
	# Manuscript figures (output: figures/manuscript/figure_NN_*.{png,pdf})
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_01_poverty_point_map.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_02_site_architecture.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_03_mls_decomposition.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_04_ecotone_seasonal.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_05_fitness_crossover.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_06_model_architecture.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_07_phase_transition.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_08_temporal_dynamics_ensemble.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_09_phase_space_replicated.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_09_regional_chronology.py  # output: figure_10_regional_chronology
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_11_paleoclimate.py         # output: figure_11_paleoclimate_proxy
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_12_calibration.py --from-cache
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_12_gis_ecoregions.py       # output: figure_13_gis_ecoregions
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_13_multi_drainage.py       # output: figure_14_multi_drainage
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_14_seasonal_phenology.py   # writes figure_15_seasonal_phenology.* directly
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_16_connectivity.py         # needs results/connectivity/ (make analyses)
	# Supplemental figures (output: figures/supplemental/figure_SNN_*.{png,pdf})
	# NOTE: output stems match the supplemental figure numbers as of 2026-09-03.
	# The script names do not: create_figure_S03_price_decomposition.py writes
	# figure_S05_price_decomposition, create_figure_S05_ablation_n20.py writes
	# figure_S07_ablation_n20, create_figures_S06_S07_sigma_sweeps.py writes
	# figure_S08_sigma_vs_aggregation and figure_S09_sigma_vs_cost,
	# create_figure_S08_obligation_network.py writes
	# figure_S10_obligation_network, create_figure_S09_exotic_distance_decay.py
	# writes figure_S11_exotic_distance_decay, and
	# create_figure_S10_initial_adoption.py writes figure_S06_initial_adoption.
	# figures/supplemental/README.md carries the authoritative mapping.
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S01_sensitivity_tornado.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S02_joint_mc_diagnostic.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S03_price_decomposition.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S03_conceptual_signaling_system.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S04_factorial_ablation.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S05_ablation_n20.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figures_S06_S07_sigma_sweeps.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S08_obligation_network.py  # runs its own 500-yr simulation
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S09_exotic_distance_decay.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S10_initial_adoption.py
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_S12_tree_ring_drought.py  # needs the Stahle et al. 2013 workbook in pdfs/

# --- Calibration (Figure 12; ~15-30 min without --from-cache) --------------
# `make figures` above calls create_figure_12_calibration.py --from-cache,
# which re-renders from the existing results/calibration_replicates/
# calibration_replicates.json without re-running any simulation. Use this
# target to actually regenerate that JSON (32 simulations).

calibration:
	$(PYTHON) $(SCRIPTS_FIG)/create_figure_12_calibration.py --rerun

# --- Analyses (closed-form; fast) -------------------------------------------

analyses:
	$(PYTHON) $(SCRIPTS_ANA)/gis_epsilon.py
	$(PYTHON) $(SCRIPTS_ANA)/gis_epsilon_eparegions.py
	$(PYTHON) $(SCRIPTS_ANA)/gis_epsilon_categorical.py
	$(PYTHON) $(SCRIPTS_ANA)/gis_buffer_sensitivity.py
	$(PYTHON) $(SCRIPTS_ANA)/calculate_sigma_comparison.py
	$(PYTHON) $(SCRIPTS_ANA)/gibson_griffing_table2_shares.py
	$(PYTHON) $(SCRIPTS_ANA)/tier3_extensions.py
	$(PYTHON) $(SCRIPTS_ANA)/axis_audit.py
	$(PYTHON) $(SCRIPTS_ANA)/coupling_sensitivity.py
	$(PYTHON) $(SCRIPTS_ANA)/joint_parameter_uncertainty.py
	$(PYTHON) $(SCRIPTS_ANA)/near_threshold_ablation.py
	$(PYTHON) $(SCRIPTS_ANA)/restructured_saturation_test.py
	$(PYTHON) $(SCRIPTS_ANA)/renovation_ratio.py
	$(PYTHON) $(SCRIPTS_ANA)/run_morris_sa.py
	$(PYTHON) $(SCRIPTS_ANA)/oat_sensitivity_table.py
	$(PYTHON) $(SCRIPTS_ANA)/bayesian_threshold_posterior.py
	$(PYTHON) $(SCRIPTS_ANA)/regime_switching_simulation.py
	$(PYTHON) $(SCRIPTS_ANA)/seasonal_aggregation_timing.py
	$(PYTHON) $(SCRIPTS_ANA)/canonical_threshold_table.py
	$(PYTHON) $(SCRIPTS_ANA)/mound_a_labor.py
	$(PYTHON) $(SCRIPTS_ANA)/decision_map_fixed_points.py
	$(PYTHON) $(SCRIPTS_ANA)/threshold_probability_simulated.py
	$(PYTHON) $(SCRIPTS_ANA)/partial_correlation_eps_nagg.py
	$(PYTHON) $(SCRIPTS_ANA)/predicted_scale_ratios.py
	$(PYTHON) $(SCRIPTS_ANA)/phenology_epsilon_test.py
	$(PYTHON) $(SCRIPTS_ANA)/per_event_labor_scaling.py
	$(PYTHON) $(SCRIPTS_ANA)/regional_band_allocation.py
	$(PYTHON) $(SCRIPTS_ANA)/regional_band_allocation_sensitivity.py
	$(PYTHON) $(SCRIPTS_ANA)/connectivity_analysis.py

# Rebuilds the connectivity inputs from the HydroRIVERS download
# (see data/hydrography/README.md). Not part of `all`.
connectivity-inputs:
	$(PYTHON) $(SCRIPTS_ANA)/connectivity_prepare.py

# Macon Ridge locality tests (design 2026-11-19). Not part of `all`; run only
# after the Codex build audit. The axis DEM is fetched with
#   scripts/lidar/fetch_dem_windows.py --bbox 647750 3608220 650750 3616500 --zone 15 --slug macon_ridge_axis
macon-ridge-a:
	$(PYTHON) $(SCRIPTS_ANA)/macon_ridge_prepare.py
	$(PYTHON) $(SCRIPTS_ANA)/macon_ridge_location.py
	$(PYTHON) $(SCRIPTS_ANA)/macon_ridge_connectivity.py

macon-ridge-c:
	$(PYTHON) scripts/lidar/macon_ridge_footprints.py
	$(PYTHON) $(SCRIPTS_ANA)/macon_ridge_alignment.py
	$(PYTHON) $(SCRIPTS_ANA)/macon_ridge_alignment.py --include-all
	$(PYTHON) $(SCRIPTS_ANA)/macon_ridge_alignment.py --escarpment dem
	$(PYTHON) $(SCRIPTS_ANA)/macon_ridge_alignment.py --smooth 100
	$(PYTHON) $(SCRIPTS_ANA)/macon_ridge_alignment.py --smooth 500

manifest:
	$(PYTHON) scripts/analysis/build_results_manifest.py

# --- Manuscript ------------------------------------------------------------

manuscript:
	# Active JAMT draft: Manuscript and Supplemental (in docs/jamt/)
	pandoc docs/jamt/Manuscript.md \
	    -o docs/jamt/Manuscript.docx \
	    --reference-doc docs/jamt/reference_template.docx \
	    --resource-path docs/jamt \
	    --from markdown --to docx
	pandoc docs/jamt/Supplemental.md \
	    -o docs/jamt/Supplemental.docx \
	    --reference-doc docs/jamt/reference_template.docx \
	    --resource-path docs/jamt \
	    --from markdown --to docx
	# Older drafts in docs/_archive/ are not rebuilt by default. See docs/_archive/README.md
	# for the build commands if regeneration is needed.

clean:
	rm -f docs/jamt/Manuscript.docx
	rm -f docs/jamt/Supplemental.docx
