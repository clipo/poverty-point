#!/usr/bin/env python3
"""Factorial channel ablation.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 2 Step 4.

R3 #9: turn each channel off individually and in factorial combination.
Report threshold shift per channel.

Channels (on/off):
  S: monument stock    -> off = agg.C_signal = 0.0 (lambda_W -> 0, M_g -> 0:
                           no recruitment beyond k_0, no deterrence)
  C: war avoidance     -> off = conf.w0 = 0.0
  X: network buffering -> off = net.k_max = 0.0 (partners never exceed k_0)
  E: ecotone buffering -> off = epsilon = 0.0

Turning S off also removes the signaling cost (agg.C_signal prices lambda_W
via the equilibrium cost model), so the S main effect is "monument stock
and its cost" together. That is the canonical counterfactual: no building
at all, not merely a zeroed within-group reward with the cost retained.

2^4 = 16 cells, each n=8 reps, 200 yr duration. Outcome: equilibrium
strategy dominance (final_strategy_dominance) with the shortfall interval
fixed so the realized regional sigma targets PP regional sigma = 0.64
(was a site-axis target of 0.40 under the pre-canonical W/C/X/E scheme;
the regional target is now held fixed across cells regardless of channel
state, since sigma_regional does not depend on epsilon -- see
axis_convention.py).
"""
import sys
import time
import json
import subprocess
import argparse
from dataclasses import replace
from pathlib import Path
from itertools import product

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from poverty_point.integrated_simulation import IntegratedSimulation
from poverty_point.parameters import default_parameters
from poverty_point.environmental_scenarios import ShortfallParams
from poverty_point.signaling_core import AggregationParams

CORE_TAG = "canonical-2026-09"


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


N_REPS = 8
DURATION = 200
BURN_IN = 50
SIGMA_REGIONAL_TARGET = 0.64
EPSILON_BASE = 0.35
MAG = 0.5

# sigma_regional = mag * sqrt(20/T); T fixed, independent of channel state.
T_FIXED = 20 * (MAG / SIGMA_REGIONAL_TARGET) ** 2

CHANNELS = ["S", "C", "X", "E"]


def make_params(S_on, C_on, X_on, E_on, seed):
    eps = EPSILON_BASE if E_on else 0.0
    p = default_parameters(sigma=0.5, epsilon=eps, seed=seed)
    agg = replace(p.aggregation, C_signal=p.aggregation.C_signal if S_on else 0.0)
    conf = replace(p.conflict, w0=p.conflict.w0 if C_on else 0.0)
    net = replace(p.network, k_max=p.network.k_max if X_on else 0.0)
    return replace(p, aggregation=agg, conflict=conf, network=net), eps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                     help="Tiny run (1 rep, 20 yr duration, 2 cells) to smoke-test the script.")
    args = ap.parse_args()

    n_reps = 1 if args.smoke else N_REPS
    duration = 20 if args.smoke else DURATION
    burn_in = 5 if args.smoke else BURN_IN

    cells = list(product([True, False], repeat=4))  # 16 cells: True = channel ON
    if args.smoke:
        cells = cells[:2]
    print(f"Factorial channel ablation: {len(cells)} cells x {n_reps} reps = {len(cells)*n_reps} sims", flush=True)
    print(f"sigma_regional target = {SIGMA_REGIONAL_TARGET}, T = {T_FIXED:.3f} yr", flush=True)

    OUTPUT_DIR = ROOT / "results" / "ablation"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_file = OUTPUT_DIR / ("factorial_channel_ablation_smoke.json" if args.smoke
                              else "factorial_channel_ablation.json")
    partial_file = OUTPUT_DIR / ("factorial_channel_ablation_partial_smoke.json" if args.smoke
                                  else "factorial_channel_ablation_partial.json")

    if partial_file.exists():
        with open(partial_file) as f:
            results = json.load(f)
        print(f"Resuming from {len(results)} entries", flush=True)
    else:
        results = []

    done = {(r["S"], r["C"], r["X"], r["E"], r["rep"]) for r in results}

    t_start = time.time()
    n_done = len(results)
    n_total = len(cells) * n_reps

    for cell in cells:
        S_on, C_on, X_on, E_on = cell
        for rep in range(n_reps):
            key = (S_on, C_on, X_on, E_on, rep)
            if key in done:
                continue
            seed = 42 + rep + 1000 * (1 if S_on else 0) + 2000 * (1 if C_on else 0) \
                   + 4000 * (1 if X_on else 0) + 8000 * (1 if E_on else 0)
            n_done += 1
            t1 = time.time()
            try:
                sp = ShortfallParams(mean_interval=T_FIXED, magnitude_mean=MAG, magnitude_std=0.15)
                p, eps = make_params(S_on, C_on, X_on, E_on, seed)
                p.duration = duration
                p.burn_in = burn_in
                sim = IntegratedSimulation(params=p, seed=seed,
                                           shortfall_params=sp,
                                           signal_conditional_partners=True)
                # params.epsilon is authoritative for the site (P2-10); the
                # former post-construction assignment is now redundant and
                # kept as an assertion.
                assert abs(sim.aggregation_site.ecotone_advantage - eps) < 1e-12
                res = sim.run(verbose=False)
                results.append({
                    "S": S_on, "C": C_on, "X": X_on, "E": E_on,
                    "rep": rep, "seed": seed,
                    "epsilon_applied": float(sim.epsilon_applied),
                    "mean_travel_distance_km": float(sim.mean_travel_distance_km),
                    "dominance": float(res.final_strategy_dominance),
                    "mean_sigma_regional": float(res.mean_effective_sigma),
                    "monument_level": float(res.final_monument_level),
                    "aggregation_size": float(res.mean_aggregation_size),
                })
            except Exception as e:
                print(f"ERROR cell={cell} rep={rep}: {e}", flush=True)
                continue
            with open(partial_file, "w") as f:
                json.dump(results, f, indent=2)
            elapsed = (time.time() - t_start) / 60
            eta = (n_total - n_done) * (elapsed / max(1, n_done)) / 60
            flags = "".join(c if cell[i] else c.lower() for i, c in enumerate(CHANNELS))
            print(f"  [{n_done}/{n_total}] {flags} rep={rep} dom={res.final_strategy_dominance:+.4f} "
                  f"t={time.time()-t1:.0f}s elapsed={elapsed:.1f}m eta={eta:.1f}h", flush=True)

    payload = {
        "core": CORE_TAG,
        "git_head": _git_head(),
        # The exotic cost this run used. git_head names a tree, not a
        # parameter set, and a run launched from a dirty working tree
        # parts company with it silently (final-branch-review BL-8).
        "C_exotic_applied": float(AggregationParams().C_exotic),
        "channels": CHANNELS,
        "channel_meaning": {
            "S": "monument stock: off -> agg.C_signal = 0.0 (no recruitment beyond k_0, no deterrence; also removes signaling cost)",
            "C": "war avoidance: off -> conf.w0 = 0.0",
            "X": "network buffering: off -> net.k_max = 0.0",
            "E": "ecotone buffering: off -> epsilon = 0.0",
        },
        "n_reps": n_reps,
        "duration": duration,
        "burn_in": burn_in,
        "sigma_regional_target": SIGMA_REGIONAL_TARGET,
        "epsilon_base": EPSILON_BASE,
        "magnitude_mean": MAG,
        "mean_interval": T_FIXED,
        "results": results,
    }
    with open(out_file, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"\nDone in {(time.time()-t_start)/60:.1f}m. Saved: {out_file}", flush=True)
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
