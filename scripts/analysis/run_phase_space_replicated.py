#!/usr/bin/env python3
"""Phase space at 5 replicates per cell.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 2 Step 2.

Reviewer R3 requested replicate spread on the (sigma, epsilon) phase space.
12x10 grid x 5 reps x 300 yr duration. Saves intermediate results after each
cell so partial data is preserved if interrupted.

target_sigma is the regional sigma passed to scenario construction
(environmental_scenarios.create_critical_threshold_scenario computes the
shortfall interval directly from target_sigma with no (1 - epsilon)
factor; the ecotone benefit only enters via ecotone_advantage /
ecotone_base_productivity). It is therefore compared with
sigma_star_regional, not sigma_star * (1 - epsilon); see axis_convention.py.

Output JSON is a dict {core, git_head, n_sigma, n_eps, n_reps, duration,
burn_in, results: [...]} rather than a bare list; a reader must load
data['results'] for the per-cell records.
"""
import sys
import os
import time
import json
import subprocess
import argparse
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from poverty_point.integrated_simulation import IntegratedSimulation
from poverty_point.environmental_scenarios import create_critical_threshold_scenario
from poverty_point.parameters import default_parameters
from poverty_point.signaling_core import critical_threshold
from poverty_point.signaling_core import AggregationParams

CORE_TAG = "canonical-2026-09"


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                     help="Tiny run (1 rep, 20 yr duration, 2 cells) to smoke-test the script.")
    args = ap.parse_args()

    OUTPUT_DIR = ROOT / "results" / "analysis"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    N_SIGMA = 12
    N_EPS = 10
    N_REPS = 1 if args.smoke else 5
    DURATION = 20 if args.smoke else 300
    BURN_IN = 5 if args.smoke else 50

    sigma_values = np.linspace(0.25, 0.85, N_SIGMA)
    epsilon_values = np.linspace(0.05, 0.50, N_EPS)
    if args.smoke:
        sigma_values = sigma_values[:2]
        epsilon_values = epsilon_values[:1]

    out_file = OUTPUT_DIR / ("phase_space_replicated_smoke.json" if args.smoke
                              else "phase_space_replicated.json")
    partial_file = OUTPUT_DIR / ("phase_space_replicated_partial_smoke.json" if args.smoke
                                  else "phase_space_replicated_partial.json")

    # Resume if partial exists
    if partial_file.exists():
        with open(partial_file) as f:
            results = json.load(f)
        print(f"Resuming from partial: {len(results)} cell-reps already done", flush=True)
    else:
        results = []

    done_keys = {(r["target_sigma"], r["epsilon"], r["rep"]) for r in results}

    total = len(sigma_values) * len(epsilon_values) * N_REPS
    t_start = time.time()
    sim_count = 0

    print(f"Phase space replicated: {len(sigma_values)}x{len(epsilon_values)} grid, {N_REPS} reps, {DURATION} yr", flush=True)
    print(f"Total simulations: {total}", flush=True)
    print(f"Output: {out_file}", flush=True)

    for i, target_sigma in enumerate(sigma_values):
        for j, epsilon in enumerate(epsilon_values):
            thr = critical_threshold(epsilon=float(epsilon), n_agg=25)
            sigma_star_regional = float(thr["sigma_star"])
            sigma_site_star = float(thr["sigma_site_star"])
            for rep in range(N_REPS):
                key = (float(target_sigma), float(epsilon), rep)
                if key in done_keys:
                    continue

                sim_count += 1
                seed = 42 + rep * 1000 + i * 100 + j

                scenario = create_critical_threshold_scenario(target_sigma=target_sigma)
                scenario.env_config.ecotone_base_productivity = 0.5 + epsilon * 0.4
                scenario.expected_epsilon = epsilon

                # params.epsilon is authoritative for the site's ecotone
                # advantage (Ruling P2-10); the former post-construction
                # assignment is now redundant and kept as an assertion.
                params = default_parameters(epsilon=float(epsilon), seed=seed)
                params.duration = DURATION
                params.burn_in = BURN_IN

                sim = IntegratedSimulation(
                    params=params,
                    env_config=scenario.env_config,
                    shortfall_params=scenario.shortfall_params,
                    seed=seed,
                    signal_conditional_partners=True,
                )
                assert abs(sim.aggregation_site.ecotone_advantage - float(epsilon)) < 1e-12
                res = sim.run(verbose=False)

                results.append({
                    "target_sigma": float(target_sigma),
                    "epsilon": float(epsilon),
                    "epsilon_applied": float(sim.epsilon_applied),
                    "mean_travel_distance_km": float(sim.mean_travel_distance_km),
                    "rep": rep,
                    "seed": seed,
                    "mean_sigma_regional": float(res.mean_effective_sigma),
                    "dominance": float(res.final_strategy_dominance),
                    "aggregation_size": float(res.mean_aggregation_size),
                    "monument_level": float(res.final_monument_level),
                    "sigma_star_regional": sigma_star_regional,
                    "sigma_site_star": sigma_site_star,
                    "above_threshold": bool(float(res.mean_effective_sigma) > sigma_star_regional),
                })

                # Save partial every 5 cells
                if sim_count % 5 == 0:
                    with open(partial_file, "w") as f:
                        json.dump(results, f, indent=2)
                    elapsed = (time.time() - t_start) / 60
                    rate = elapsed / sim_count
                    eta = rate * (total - len(results)) / 60
                    print(f"  [{len(results)}/{total}] sigma={target_sigma:.2f} eps={epsilon:.2f} rep={rep} "
                          f"elapsed={elapsed:.1f}m rate={rate:.2f}m/sim eta={eta:.1f}h", flush=True)

    payload = {
        "core": CORE_TAG,
        "git_head": _git_head(),
        # The exotic cost this run used. git_head names a tree, not a
        # parameter set, and a run launched from a dirty working tree
        # parts company with it silently (final-branch-review BL-8).
        "C_exotic_applied": float(AggregationParams().C_exotic),
        "signal_conditional_partners": True,
        "n_sigma": len(sigma_values),
        "n_eps": len(epsilon_values),
        "n_reps": N_REPS,
        "duration": DURATION,
        "burn_in": BURN_IN,
        "results": results,
    }
    with open(out_file, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"\nDone. {len(results)} sims in {(time.time()-t_start)/60:.1f} min", flush=True)
    print(f"Saved: {out_file}", flush=True)
    # The checkpoint has served its purpose; leaving it behind is what let a
    # later batch resume a run made at a different parameter setting and emit
    # it under the new commit's git_head with no other sign. Remove it on
    # success so the tree never holds a stale one. The smoke run keeps it, its
    # caller asserting on both files.
    if args.smoke:
        print(f"[smoke] wrote {out_file} and {partial_file}; caller should delete both.", flush=True)
    elif partial_file.exists():
        partial_file.unlink()
        print(f"Removed checkpoint: {partial_file}", flush=True)


if __name__ == "__main__":
    main()
