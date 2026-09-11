#!/usr/bin/env bash
# Runs every ABM regeneration in sequence; each script is resumable. Roughly 10-12 h.
# Plan 2 Task 3 (docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
LOG=results/analysis/sweep_batch.log
mkdir -p results/analysis
{
  echo "batch start $(date)"; git rev-parse HEAD
  for s in run_figure_8_ensemble run_price_decomposition run_factorial_channel_ablation signal_conditional_ablation_sweep run_phase_space_replicated; do
    echo "=== $s $(date)"; $PY scripts/analysis/$s.py; echo "=== done $s $(date)"
  done
  echo "=== calibration $(date)"; $PY scripts/figure_generation/create_figure_12_calibration.py; echo "=== done calibration $(date)"
  echo "=== fine phase space $(date)"; $PY scripts/run_fine_phase_space.py; echo "=== done fine phase space $(date)"
  echo "batch end $(date)"
} 2>&1 | tee -a "$LOG"
