#!/usr/bin/env python3
"""
Run Fine-Grained Phase Space Analysis

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 2 Step 7.
No API breakage; stable output path and metadata block added.

This script runs the phase space simulation with a finer grid to better
show variation across both σ and ε axes. target_sigma is the regional
sigma passed to scenario construction (see axis_convention.py) and is
compared with sigma_star_regional, not sigma_star * (1 - epsilon).

Output JSON is a dict {core, git_head, n_sigma, n_epsilon, duration,
burn_in, results: [...]} rather than a bare list; a reader must load
data['results'] for the per-cell records.
"""

import sys
import subprocess
import argparse
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from src.poverty_point.integrated_simulation import IntegratedSimulation
from src.poverty_point.environmental_scenarios import create_critical_threshold_scenario
from src.poverty_point.parameters import default_parameters
from src.poverty_point.signaling_core import critical_threshold
from src.poverty_point.signaling_core import AggregationParams

ROOT = Path(__file__).resolve().parent.parent
CORE_TAG = "canonical-2026-09"

# Output directory
OUTPUT_DIR = ROOT / 'results' / 'analysis'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def run_fine_phase_space(n_sigma: int = 12, n_epsilon: int = 10, duration: int = 300,
                          burn_in: int = 50):
    """
    Run phase space analysis with finer grid.
    """
    print("=" * 60)
    print(f"FINE PHASE SPACE ANALYSIS ({n_sigma} × {n_epsilon} grid)")
    print("=" * 60)

    sigma_values = np.linspace(0.25, 0.85, n_sigma)
    epsilon_values = np.linspace(0.05, 0.50, n_epsilon)

    results = []
    total = len(sigma_values) * len(epsilon_values)

    for i, target_sigma in enumerate(sigma_values):
        for j, epsilon in enumerate(epsilon_values):
            idx = i * len(epsilon_values) + j + 1
            print(f"σ={target_sigma:.2f}, ε={epsilon:.2f} ({idx}/{total})")

            scenario = create_critical_threshold_scenario(target_sigma=target_sigma)

            # Modify ecotone parameters
            scenario.env_config.ecotone_base_productivity = 0.5 + epsilon * 0.4
            scenario.expected_epsilon = epsilon

            # params.epsilon is authoritative for the site's ecotone
            # advantage (Ruling P2-10); the former post-construction
            # assignment is now redundant and kept as an assertion.
            params = default_parameters(epsilon=float(epsilon), seed=42)
            params.duration = duration
            params.burn_in = burn_in

            sim = IntegratedSimulation(
                params=params,
                env_config=scenario.env_config,
                shortfall_params=scenario.shortfall_params,
                seed=42,
                signal_conditional_partners=True,
            )
            assert abs(sim.aggregation_site.ecotone_advantage - float(epsilon)) < 1e-12

            sim_results = sim.run(verbose=False)

            # Calculate theoretical prediction (canonical, both axes)
            thr = critical_threshold(epsilon=float(epsilon), n_agg=25)
            sigma_star_regional = float(thr["sigma_star"])
            sigma_site_star = float(thr["sigma_site_star"])

            results.append({
                'target_sigma': float(target_sigma),
                'epsilon': float(epsilon),
                'epsilon_applied': float(sim.epsilon_applied),
                'mean_travel_distance_km': float(sim.mean_travel_distance_km),
                'mean_sigma_regional': float(sim_results.mean_effective_sigma),
                'dominance': float(sim_results.final_strategy_dominance),
                'aggregation_size': float(sim_results.mean_aggregation_size),
                'monument_level': float(sim_results.final_monument_level),
                'sigma_star_regional': sigma_star_regional,
                'sigma_site_star': sigma_site_star,
                'above_threshold': bool(float(sim_results.mean_effective_sigma) > sigma_star_regional),
            })

    return results, sigma_values, epsilon_values


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                     help="Tiny run (20 yr duration, 2 cells) to smoke-test the script.")
    args = ap.parse_args()

    if args.smoke:
        n_sigma, n_epsilon, duration, burn_in = 2, 1, 20, 5
    else:
        n_sigma, n_epsilon, duration, burn_in = 12, 10, 300, 50

    results, sigma_values, epsilon_values = run_fine_phase_space(
        n_sigma=n_sigma, n_epsilon=n_epsilon, duration=duration, burn_in=burn_in)

    payload = {
        'core': CORE_TAG,
        'git_head': _git_head(),
        # The exotic cost this run used. git_head names a tree, not a
        # parameter set, and a run launched from a dirty working tree
        # parts company with it silently (final-branch-review BL-8).
        'C_exotic_applied': float(AggregationParams().C_exotic),
        'signal_conditional_partners': True,
        'n_sigma': len(sigma_values),
        'n_epsilon': len(epsilon_values),
        'duration': duration,
        'burn_in': burn_in,
        'results': results,
    }
    output_file = OUTPUT_DIR / ('phase_space_fine_smoke.json' if args.smoke else 'phase_space_fine.json')
    with open(output_file, 'w') as f:
        json.dump(payload, f, indent=2)
    print(f"\nResults saved to: {output_file}")
    print(f"\nCompleted {len(results)} simulation runs")
    if args.smoke:
        print(f"[smoke] wrote {output_file}; caller should delete it.")


if __name__ == "__main__":
    main()
