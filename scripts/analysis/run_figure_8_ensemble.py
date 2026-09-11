#!/usr/bin/env python3
"""Re-run Figure 8 temporal-dynamics scenario with 5 replicates.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 2 Step 3.
No API breakage from the canonical-core migration; this script only
gained a stable output path, a metadata block, and a --smoke flag.

R3 #4 requested replicate-ensemble shading for the temporal-dynamics
figure (currently a single trajectory). This script runs the PP scenario
for 500 simulated years with 5 random seeds and saves per-year trajectories
for downstream ensemble plotting.

Output JSON is a dict {core, git_head, n_reps, duration, scenario,
results: [...]} rather than a bare list; a reader must load
data['results'] for the per-replicate trajectories.
"""
import sys
import time
import json
import subprocess
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from poverty_point.integrated_simulation import IntegratedSimulation
from poverty_point.parameters import default_parameters
from poverty_point.environmental_scenarios import get_scenario
from poverty_point.signaling_core import AggregationParams

CORE_TAG = "canonical-2026-09"

# Ecotone advantage for the PP scenario. Passed through params.epsilon, which
# is authoritative for the aggregation site (Ruling P2-10); before that fix
# this script ran at an environment-derived epsilon near 0.49.
EPS = 0.35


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
                     help="Tiny run (1 rep, 20 yr duration) to smoke-test the script.")
    args = ap.parse_args()

    OUTPUT_DIR = ROOT / "results" / "analysis"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    N_REPS = 1 if args.smoke else 5
    DURATION = 20 if args.smoke else 500

    out_file = OUTPUT_DIR / ("figure_8_ensemble_smoke.json" if args.smoke else "figure_8_ensemble.json")

    ensemble = []
    epsilon_applied = None
    mean_travel_distance_km = None
    t_start = time.time()
    for rep in range(N_REPS):
        seed = 42 + rep * 1000
        print(f"=== Replicate {rep+1}/{N_REPS} (seed={seed}) ===", flush=True)
        scenario = get_scenario("poverty_point")
        params = default_parameters(epsilon=EPS, seed=seed)
        params.duration = DURATION
        sim = IntegratedSimulation(
            params=params,
            shortfall_params=scenario.shortfall_params,
            seed=seed,
            signal_conditional_partners=True,
        )
        assert abs(sim.aggregation_site.ecotone_advantage - EPS) < 1e-12, (
            f"site epsilon {sim.aggregation_site.ecotone_advantage} != EPS {EPS}"
        )
        epsilon_applied = float(sim.epsilon_applied)
        mean_travel_distance_km = float(sim.mean_travel_distance_km)
        res = sim.run(verbose=False)
        traj = {
            "rep": rep,
            "seed": seed,
            "years": [int(s.year) for s in res.yearly_states],
            "dominance": [float(s.strategy_dominance) for s in res.yearly_states],
            "agg_size": [float(s.aggregation_size) for s in res.yearly_states],
            "monument": [float(s.monument_level) for s in res.yearly_states],
            "shortfall": [bool(s.in_shortfall) for s in res.yearly_states],
        }
        ensemble.append(traj)
        elapsed = (time.time() - t_start) / 60
        print(f"  done. final dominance={traj['dominance'][-1]:+.3f} "
              f"final monument={traj['monument'][-1]:.0f} "
              f"elapsed={elapsed:.1f}m", flush=True)

    payload = {
        "core": CORE_TAG,
        "git_head": _git_head(),
        # The exotic cost this run used. git_head names a tree, not a
        # parameter set, and a run launched from a dirty working tree
        # parts company with it silently (final-branch-review BL-8).
        "C_exotic_applied": float(AggregationParams().C_exotic),
        "signal_conditional_partners": True,
        "n_reps": N_REPS,
        "duration": DURATION,
        "scenario": "poverty_point",
        "epsilon": EPS,
        "epsilon_applied": epsilon_applied,
        "mean_travel_distance_km": mean_travel_distance_km,
        "results": ensemble,
    }
    with open(out_file, "w") as f:
        json.dump(payload, f)
    print(f"\nSaved: {out_file} ({(time.time()-t_start)/60:.1f}m total)", flush=True)
    if args.smoke:
        print(f"[smoke] wrote {out_file}; caller should delete it.", flush=True)


if __name__ == "__main__":
    main()
