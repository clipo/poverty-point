#!/usr/bin/env bash
# Stage 3 relaunch after Ruling P2-10 (params.epsilon applied to the aggregation
# site). Re-runs every analysis and figure whose output was produced at the
# environment-derived epsilon (~0.49 +- 0.11) instead of the intended 0.35.
#
# Run it after the stage-2 fine phase space finishes, and log via the caller:
#   nohup scripts/run_canonical_sweeps_stage3.sh \
#       > results/analysis/sweep_batch_stage3.log 2>&1 &
#
# Resumable. The three sweep scripts resume from their own output files, so the
# archive step below removes those files once, after copying them, to force a
# clean rerun rather than a resume onto pre-fix cells. The archive step is
# guarded on results/_pre_P2-10/ so a restart never overwrites the archive with
# post-fix output.
#
# Estimated wall time: ~3.3 h (see task-p2-10-report.md for the per-step
# derivation from the stage-2 log's measured 0.317 min/sim at 200 years).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
ARCHIVE=results/_pre_P2-10

echo "stage3 batch start $(date)"
git rev-parse HEAD

echo "=== archive_pre_P2-10 $(date)"
if [ -d "$ARCHIVE" ]; then
  echo "  $ARCHIVE already exists; archive step already ran, skipping."
else
  mkdir -p "$ARCHIVE/ablation" "$ARCHIVE/analysis" \
           "$ARCHIVE/calibration_replicates" "$ARCHIVE/figures"
  for f in results/ablation/phase_transition_sweep.json \
           results/ablation/phase_transition_summary.json \
           results/ablation/memory_probe.json \
           results/ablation/initial_adoption_experiment.json; do
    if [ -f "$f" ]; then cp -p "$f" "$ARCHIVE/ablation/"; echo "  archived $f"; fi
  done
  for f in results/analysis/figure_8_ensemble.json; do
    if [ -f "$f" ]; then cp -p "$f" "$ARCHIVE/analysis/"; echo "  archived $f"; fi
  done
  for f in results/calibration_replicates/calibration_replicates.json \
           results/calibration_replicates/replicates_n8_d200.json; do
    if [ -f "$f" ]; then cp -p "$f" "$ARCHIVE/calibration_replicates/"; echo "  archived $f"; fi
  done
  for f in figures/supplemental/figure_S08_obligation_network.png \
           figures/supplemental/figure_S08_obligation_network.pdf \
           figures/supplemental/figure_S09_exotic_distance_decay.png \
           figures/supplemental/figure_S09_exotic_distance_decay.pdf; do
    if [ -f "$f" ]; then cp -p "$f" "$ARCHIVE/figures/"; echo "  archived $f"; fi
  done
  cat > "$ARCHIVE/README.md" <<'EOF'
# Pre-P2-10 outputs

Copies of the analysis and figure outputs produced before Ruling P2-10, when
`IntegratedSimulation` derived the aggregation site's ecotone advantage from
the environment (mean 0.49, SD 0.11 across seeds) and ignored `params.epsilon`.
Every file here was produced at that environment-derived epsilon, not at the
epsilon = 0.35 its own metadata reports. They are kept for the record only and
must not be cited. The stage-3 batch regenerated the live versions at the
intended epsilon; those carry an `epsilon_applied` field.

See `.superpowers/sdd/2026-09-02-canonical-mls-regeneration/fig9-offset-diagnosis.md`
and `task-p2-10-report.md`.
EOF
  # The three sweep scripts resume from these files. Remove the live copies so
  # stage 3 reruns every cell; the archive above preserves the record.
  rm -f results/ablation/phase_transition_sweep.json \
        results/ablation/memory_probe.json \
        results/ablation/initial_adoption_experiment.json
  echo "  removed live resumable sweep outputs to force clean reruns"
fi
echo "=== done archive_pre_P2-10 $(date)"

echo "=== signal_conditional_ablation_sweep $(date)"
$PY scripts/analysis/signal_conditional_ablation_sweep.py
echo "=== done signal_conditional_ablation_sweep $(date)"

echo "=== run_memory_probe $(date)"
$PY scripts/analysis/run_memory_probe.py
echo "=== done run_memory_probe $(date)"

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

echo "stage3 batch end $(date)"
