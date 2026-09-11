#!/usr/bin/env bash
# Stage 3b: the stage-3 steps after run_memory_probe, relaunched after the
# memory-probe post-processing crash (bootstrap print on a None value). The
# memory probe's post-processing is rerun separately once fixed.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
echo "stage3b batch start $(date)"
git rev-parse HEAD
echo "=== run_initial_adoption_experiment $(date)"
$PY scripts/analysis/run_initial_adoption_experiment.py
echo "=== done run_initial_adoption_experiment $(date)"
echo "=== run_figure_8_ensemble $(date)"
$PY scripts/analysis/run_figure_8_ensemble.py
echo "=== done run_figure_8_ensemble $(date)"
echo "=== calibration $(date)"
$PY scripts/figure_generation/create_figure_12_calibration.py
echo "=== done calibration $(date)"
echo "=== figure_S08_obligation_network $(date)"
$PY scripts/figure_generation/create_figure_S08_obligation_network.py
echo "=== done figure_S08_obligation_network $(date)"
echo "=== figure_S09_exotic_distance_decay $(date)"
$PY scripts/figure_generation/create_figure_S09_exotic_distance_decay.py
echo "=== done figure_S09_exotic_distance_decay $(date)"
echo "stage3b batch end $(date)"
