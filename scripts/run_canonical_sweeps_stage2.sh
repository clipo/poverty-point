#!/usr/bin/env bash
# Stage 2 relaunch after Ruling P2-6 (signal-conditional ties canonical): re-run the stages
# that had used the random-partner default. Resumable. Appends to the same batch log.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
LOG=results/analysis/sweep_batch.log
{
  echo "stage2 batch start $(date)"; git rev-parse HEAD
  echo "=== run_figure_8_ensemble $(date)"; $PY scripts/analysis/run_figure_8_ensemble.py; echo "=== done run_figure_8_ensemble $(date)"
  echo "=== run_phase_space_replicated $(date)"; $PY scripts/analysis/run_phase_space_replicated.py; echo "=== done run_phase_space_replicated $(date)"
  echo "=== calibration $(date)"; $PY scripts/figure_generation/create_figure_12_calibration.py; echo "=== done calibration $(date)"
  echo "=== fine phase space $(date)"; $PY scripts/run_fine_phase_space.py; echo "=== done fine phase space $(date)"
  echo "batch end $(date)"
} 2>&1 | tee -a "$LOG"
