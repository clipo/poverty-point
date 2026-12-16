"""Initial-adoption bistability experiment (Plan 2, Task 8; Ruling P3-4).

The analytical (mean-field) model predicts a bistable band in regional sigma
between the maintenance threshold sigma* and the rare-invader threshold:
inside that band, aggregation should
establish only if the initial adoption fraction phi_0 exceeds a critical
fraction phi*(sigma) (see results/analysis/canonical_threshold_summary.json,
key critical_adoption_fraction_by_sigma; the band is 0.487 to 0.653 at the
current exotic cost, and was 0.434 to 0.604 when the grid below was designed).
The narrative numbers in this docstring are the ones the experiment was laid
out against and are kept for that reason; the script computes its own
thresholds at run time and its output is correct whatever they are. The
manuscript's Section 4 writer
observed the ABM growing from phi_0 = 0.4 at sigma ~= 0.475 where the mean
field predicts decay, and found no bimodality in the phase-transition sweep.
This script tests directly whether final ABM outcomes inside the bistable
band depend on the initial adoption fraction, as the mean-field theory
predicts.

Grid: sigma_regional in {0.45, 0.47, 0.49, 0.50, 0.55} x phi_0 in
{0.1, 0.3, 0.5, 0.7, 0.9}
x 5 replicates x 200 years (burn-in 50). epsilon = 0.35, n_agg = 25,
signal-conditional partner formation (the canonical ABM default). The
regional sigma target is realized via the shortfall interval
T = 20 * (magnitude / sigma_regional) ** 2 (magnitude_mean = 0.5), the same
mapping axis_convention.sweep_target_to_shortfall uses on the site axis,
applied directly to the regional target here since the grid is specified on
the regional axis already (see axis_convention.py docstring for the axis
rule: sigma_star is compared directly against a regional sigma).

Targets 0.47 and 0.49 were added 2026-09-03 under Ruling P2-12. The
original three targets left the interval between the analytical sigma* and
the ABM's own crossover empty: realized regional sigma was 0.4333, 0.4832
and 0.5333, so no cell fell between the sigma* of 0.434 then in force and the
ABM crossover of 0.473 that went with it. That interval is exactly where the
mean field predicts a bistable
band while the ABM sits below its own transition, so it is where an
initial-condition dependence, if the ABM has one, should be visible.

Bands are initialized with a phi_0 fraction as AGGREGATOR via
SimulationParameters.population.initial_aggregator_fraction (added for this
experiment; default 0.4 preserves prior model behavior for all other
scripts).

Saves intermediate results after each simulation so partial data survives
an interruption (resume by re-running).
"""
from __future__ import annotations

import sys
import os
import time
import json
import math
import subprocess
import argparse
from pathlib import Path

import numpy as np
from typing import Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from poverty_point.integrated_simulation import IntegratedSimulation  # noqa: E402
from poverty_point.parameters import default_parameters  # noqa: E402
from poverty_point.environmental_scenarios import ShortfallParams  # noqa: E402
from poverty_point.signaling_core import critical_adoption_fraction  # noqa: E402
from poverty_point.signaling_core import AggregationParams

CORE_TAG = "canonical-2026-09"

EPS = 0.35
MAG = 0.5
N_AGG = 25

# 0.47 and 0.49 added 2026-09-03 (Ruling P2-12) to put cells between the
# analytical sigma* and the ABM crossover as they stood when this grid
# was designed, 0.434 and 0.473, which the
# original three targets straddled without sampling.
# 0.60 and 0.64 added 2026-12-15 so that the scenario value is tested.
SIGMA_REGIONAL_TARGETS = [0.45, 0.47, 0.49, 0.50, 0.55, 0.60, 0.64]
PHI0_GRID = [0.1, 0.3, 0.5, 0.7, 0.9]
N_REPLICATES = 5
DURATION = 200
BURN_IN = 50


def mean_field_phi_star(sigma_regional: float) -> Optional[float]:
    """Mean-field critical adoption fraction phi*(sigma) at epsilon = 0.35,
    n_agg = 25: the unstable saddle in adoption fraction inside the bistable
    band.

    Called from the canonical core rather than transcribed. The three
    values this script previously hardcoded (0.8768186645266108 at 0.45,
    0.5373610459571633 at 0.50, 0.2574775222406812 at 0.55, taken from
    results/analysis/canonical_threshold_summary.json ->
    critical_adoption_fraction_by_sigma) are reproduced bit-for-bit by this
    call, so nothing about the original three cells changes. Computing it
    means a new sigma target needs no hand-entered constant, and the value
    cannot drift from the core if the parameters change.

    Returns None, not nan, where aggregation is never favored (sigma below
    sigma*, so no adoption fraction establishes it). None is what JSON can
    represent: a bare NaN is not valid JSON and any strict parser reading
    this file downstream, or the results manifest built from it, would
    reject it. create_figure_S10_initial_adoption.py already treats None as
    "phi* undefined, series below sigma*".
    """
    phi_star = float(critical_adoption_fraction(
        float(sigma_regional), epsilon=EPS, n_agg=N_AGG))
    return phi_star if math.isfinite(phi_star) else None


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def _mean_interval(sigma_regional: float, magnitude: float = MAG) -> float:
    """T such that the realized regional sigma ~= sigma_regional under
    sigma = magnitude * sqrt(20 / T) (see axis_convention.sweep_target_to_shortfall)."""
    return 20.0 * (magnitude / sigma_regional) ** 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                     help="Tiny run (1 rep, 20 yr duration, 1 sigma x 2 phi0) to smoke-test the script.")
    args = ap.parse_args()

    n_replicates = 1 if args.smoke else N_REPLICATES
    duration = 20 if args.smoke else DURATION
    burn_in = 5 if args.smoke else BURN_IN
    sigma_targets = SIGMA_REGIONAL_TARGETS[:1] if args.smoke else SIGMA_REGIONAL_TARGETS
    phi0_grid = PHI0_GRID[:2] if args.smoke else PHI0_GRID

    intervals = {s: _mean_interval(s) for s in sigma_targets}

    print("sigma_regional target -> mean_interval (years):", flush=True)
    for s in sigma_targets:
        print(f"  {s:.2f} -> T = {intervals[s]:.2f}", flush=True)
    print(flush=True)

    OUTDIR = ROOT / "results" / "ablation"
    OUTDIR.mkdir(parents=True, exist_ok=True)
    OUTFILE = OUTDIR / ("initial_adoption_experiment_smoke.json" if args.smoke
                        else "initial_adoption_experiment.json")

    def _empty_cell_dict():
        return {str(s): {str(p): [] for p in phi0_grid} for s in sigma_targets}

    if OUTFILE.exists():
        with open(OUTFILE) as f:
            results = json.load(f)
        print(f"Resuming from existing {OUTFILE.name}", flush=True)
    else:
        results = {
            "core": CORE_TAG,
            "git_head": _git_head(),
            # The exotic cost this run used. git_head names a tree, not a
            # parameter set, and a run launched from a dirty working tree
            # parts company with it silently (final-branch-review BL-8).
            "C_exotic_applied": float(AggregationParams().C_exotic),
            "signal_conditional_partners": True,
            "epsilon": EPS,
            # Ecotone advantage the model actually ran at (Ruling P2-10).
            "epsilon_applied": None,
            "mean_travel_distance_km": None,
            "magnitude_mean": MAG,
            "n_agg": N_AGG,
            "n_replicates": n_replicates,
            "duration": duration,
            "burn_in": burn_in,
            "sigma_regional_targets": sigma_targets,
            "phi0_grid": phi0_grid,
            "mean_interval_by_sigma": {str(s): intervals[s] for s in sigma_targets},
            "mean_field_phi_star_by_sigma": {
                str(s): mean_field_phi_star(s) for s in sigma_targets
            },
            "final_strategy_dominance": _empty_cell_dict(),
            "final_adoption_fraction": _empty_cell_dict(),
            "mean_sigma_regional": _empty_cell_dict(),
        }
    # Backward-compatible init for a resumed run from an older partial file.
    results["initial_state"] = (
        "primed: initial aggregators registered as the previous year's "
        "attendees and site stock set to its steady state for that "
        "attendance (IntegratedSimulation.prime_initial_attendance); ties "
        "start empty; seed shared across phi0")
    for key in ("final_strategy_dominance", "final_adoption_fraction", "mean_sigma_regional",
                "primed_attendance", "first_year_attendance", "attendance_first_20_years"):
        results.setdefault(key, _empty_cell_dict())
        for s in sigma_targets:
            results[key].setdefault(str(s), {})
            for p in phi0_grid:
                results[key][str(s)].setdefault(str(p), [])
    results["core"] = CORE_TAG
    results["git_head"] = _git_head()
    # A resumed run that adds sigma targets must carry the new targets and
    # their derived metadata, not the set the file was first written with.
    results["sigma_regional_targets"] = sigma_targets
    results["phi0_grid"] = phi0_grid
    results["mean_interval_by_sigma"] = {str(s): intervals[s] for s in sigma_targets}
    results["mean_field_phi_star_by_sigma"] = {str(s): mean_field_phi_star(s) for s in sigma_targets}

    t_start = time.time()
    sim_count = 0
    n_total = len(sigma_targets) * len(phi0_grid) * n_replicates

    for sigma_target in sigma_targets:
        T = intervals[sigma_target]
        for phi0 in phi0_grid:
            already = len(results["final_strategy_dominance"][str(sigma_target)][str(phi0)])
            for rep in range(already, n_replicates):
                sim_count += 1
                # The seed does not depend on phi0 (common random numbers):
                # within a sigma cell and replicate, runs at different
                # starting fractions share one random stream, so a
                # difference between them is an effect of the starting
                # state and not of the draw. Until 2026-11-17 the seed
                # included phi0 and the starting state was not primed, so
                # the starting fraction changed labels only and every
                # difference across phi0 was a seed difference (Codex audit
                # 2026-11-16, finding F10).
                seed = 42 + rep + int(round(sigma_target * 1000))
                t1 = time.time()
                try:
                    sp = ShortfallParams(mean_interval=T, magnitude_mean=MAG, magnitude_std=0.15)
                    p = default_parameters(sigma=0.5, epsilon=EPS, seed=seed)  # sigma unused; T drives realized sigma
                    p.duration = duration
                    p.burn_in = burn_in
                    p.population.initial_aggregator_fraction = phi0
                    sim = IntegratedSimulation(params=p, seed=seed,
                                               shortfall_params=sp,
                                               signal_conditional_partners=True)
                    # params.epsilon is authoritative for the site (P2-10).
                    assert abs(sim.aggregation_site.ecotone_advantage - EPS) < 1e-12, (
                        f"site epsilon {sim.aggregation_site.ecotone_advantage} != EPS {EPS}"
                    )
                    primed_n = sim.prime_initial_attendance()
                    results["epsilon_applied"] = float(sim.epsilon_applied)
                    results["mean_travel_distance_km"] = float(
                        sim.mean_travel_distance_km)
                    res = sim.run(verbose=False)
                    att = [int(y.aggregation_size) for y in res.yearly_states]
                    results["primed_attendance"][str(sigma_target)][str(phi0)].append(int(primed_n))
                    results["first_year_attendance"][str(sigma_target)][str(phi0)].append(att[0])
                    results["attendance_first_20_years"][str(sigma_target)][str(phi0)].append(att[:20])
                    dom = float(res.final_strategy_dominance)
                    adoption = (dom + 1.0) / 2.0
                    results["final_strategy_dominance"][str(sigma_target)][str(phi0)].append(dom)
                    results["final_adoption_fraction"][str(sigma_target)][str(phi0)].append(adoption)
                    results["mean_sigma_regional"][str(sigma_target)][str(phi0)].append(
                        float(res.mean_effective_sigma))
                except Exception as e:
                    print(f"  sigma={sigma_target:.2f} phi0={phi0:.1f} rep={rep}: ERROR {e}", flush=True)
                    continue
                t2 = time.time()
                elapsed_min = (time.time() - t_start) / 60
                est_total_min = elapsed_min * n_total / max(sim_count, 1)
                print(f"  sigma={sigma_target:.2f} phi0={phi0:.1f} rep={rep}: dom={dom:+.3f} "
                      f"adoption={adoption:.3f} mean_sigma_regional={res.mean_effective_sigma:.3f} "
                      f"({t2-t1:.1f}s) [{sim_count}/{n_total}, {elapsed_min:.0f}m elapsed, "
                      f"~{est_total_min:.0f}m total]", flush=True)
                with open(OUTFILE, "w") as f:
                    json.dump(results, f, indent=2)
            vals = results["final_adoption_fraction"][str(sigma_target)][str(phi0)]
            if vals:
                m = np.mean(vals); sd = np.std(vals, ddof=1) if len(vals) > 1 else 0
                print(f"  sigma={sigma_target:.2f} phi0={phi0:.1f}: mean adoption = {m:.3f} +/- {sd:.3f} "
                      f"(n={len(vals)})", flush=True)

    t_total = time.time() - t_start
    print(f"\nTotal: {t_total/60:.1f} min ({sim_count} new sims)", flush=True)

    # Per-sigma summary: mean final adoption by phi0, and dependence range
    # (max minus min of the mean final adoption across phi0).
    summary = {}
    for sigma_target in sigma_targets:
        mean_by_phi0 = {}
        for phi0 in phi0_grid:
            vals = results["final_adoption_fraction"][str(sigma_target)][str(phi0)]
            mean_by_phi0[str(phi0)] = float(np.mean(vals)) if vals else None
        present = [v for v in mean_by_phi0.values() if v is not None]
        dependence_range = float(max(present) - min(present)) if len(present) >= 2 else None
        # Realized regional sigma of the row, pooled over phi0 and replicates.
        # The realized value undershoots the target, so phi* is reported at
        # both: at the target for continuity with the original file, and at
        # the realized sigma, which is the one the ABM cells actually sat at.
        realized = [v for phi0 in phi0_grid
                    for v in results["mean_sigma_regional"][str(sigma_target)][str(phi0)]]
        mean_realized = float(np.mean(realized)) if realized else None
        summary[str(sigma_target)] = {
            "mean_final_adoption_by_phi0": mean_by_phi0,
            "dependence_range": dependence_range,
            "mean_field_phi_star": mean_field_phi_star(sigma_target),
            "mean_realized_sigma_regional": mean_realized,
            "mean_field_phi_star_at_realized_sigma": (
                mean_field_phi_star(mean_realized) if mean_realized is not None else None),
        }
    results["summary_by_sigma"] = summary

    with open(OUTFILE, "w") as f:
        json.dump(results, f, indent=2)

    print("\n=== Per-sigma summary ===", flush=True)
    for sigma_target in sigma_targets:
        s = summary[str(sigma_target)]
        print(f"\nsigma_regional = {sigma_target:.2f} "
              f"(realized {s['mean_realized_sigma_regional']}; "
              f"mean-field phi* at target = {s['mean_field_phi_star']}, "
              f"at realized sigma = {s['mean_field_phi_star_at_realized_sigma']}):",
              flush=True)
        for phi0 in phi0_grid:
            v = s["mean_final_adoption_by_phi0"][str(phi0)]
            print(f"  phi0={phi0:.1f}: mean final adoption = {v}", flush=True)
        print(f"  dependence range (max-min across phi0) = {s['dependence_range']}", flush=True)

    print("\nDONE.", flush=True)

    if args.smoke:
        print(f"\n[smoke] wrote {OUTFILE}; caller should delete it.", flush=True)


if __name__ == "__main__":
    main()
