"""Memory-adjustment probe: crossover with the decision memory effect off.

Plan 2 Task 9 (Ruling P3-8). Band.decide_strategy (src/poverty_point/agents.py)
adds +/-0.05 to the fitness difference passed to the logit, driven by
recent-vs-long-term fitness history (SimulationParameters.memory_adjustment,
default 0.05). This probe repeats the signal-conditional half of the
canonical regime-shift sweep (scripts/analysis/signal_conditional_ablation_sweep.py)
with memory_adjustment=0.0, so the manuscript can report a measured shift in
the regional-axis crossover rather than an unquantified claim about the
memory term's effect.

Same construction as the sweep: ten site-axis targets converted to a
regional target and shortfall mean interval via
axis_convention.sweep_target_to_shortfall (epsilon = 0.35, magnitude = 0.5),
signal-conditional partner formation only (mode=True). 10 targets x 10
replicates x 200 years (burn-in 50) with memory_adjustment=0.0.
Seeds are offset from the sweep's own signal-conditional seeds
(42 + rep + int(target*1000)) by +50000 so this probe's runs never collide
with the sweep's cached seeds.

~100 runs at ~15 s/run (~25 min total).

Output: results/ablation/memory_probe.json
  metadata (core tag, git head, epsilon, magnitude, n_agg, targets,
  regional targets, intervals, analytical thresholds, memory_adjustment=0.0)
  dominance: {target: [dominance per rep]}
  mean_sigma_regional: {target: [realized regional sigma per rep]}
  crossover_regional, crossover_site: point estimates from the project's
  single shared zero-crossing rule, scripts/analysis/axis_convention.py::
  crossover (Ruling P2-11: exact zero returns that x, otherwise linear
  interpolation at the first y[i] < 0 < y[i+1]). The same function is
  imported by build_results_manifest.py and by the Figure 7 and S05
  scripts, so no two readers of the same series can disagree.

Bootstrap uncertainty (added 2026-09-02 per review of commit 259d3bb,
task-9-review.md B1; revised 2026-09-02 per Ruling P2-9 / Re-review 1 to
a full-series, unconditional design): the point crossover at n=10/cell is
not resolved from the memory-on sweep's crossover (n=20/cell) or from the
analytical threshold. bootstrap_crossover_shift() resamples, with
replacement, the per-replicate (dominance, mean_sigma_regional) pairs
jointly within EVERY one of the ten site-target cells (not just the two
that bracket the point-estimate sign change), rebuilds the full ten-point
series on each of 20,000 resamples, and locates the crossover with the
same whole-series strict sign-change scan
axis_convention.crossover applies -- for both this probe's
memory-off data and the sweep's memory-on data -- then differences the
two crossover distributions to get a shift distribution. A resample with
no sign change anywhere in its series is excluded from that side's
interval, and the exclusion count is reported rather than silently
dropped (an earlier version conditioned on a fixed bracket pair, which
review found truncates the low tail; see task-9-review.md Re-review 1
"Reconciliation of the two bootstrap results"). Written into the output
JSON as:
  crossover_regional_ci95, crossover_site_ci95 (95% percentile interval
    of the memory-off regional/site crossover)
  crossover_regional_sd_bootstrap (bootstrap sd of the regional crossover)
  crossover_regional_memory_on, crossover_site_memory_on (point values
    read from results/ablation/phase_transition_summary.json for
    reference)
  shift_regional_vs_memory_on, shift_regional_ci95, p_shift_regional_le_0
    (bootstrap shift = memory-off crossover - memory-on crossover; the
    probability the true shift is at or below zero)
  bootstrap_n_resamples, bootstrap_seed, bootstrap_method,
  bootstrap_point_estimate_bracket_targets (informational only -- where
    the POINT estimate's sign change falls; not a resampling restriction),
  n_resamples_no_crossing_off, n_resamples_no_crossing_on (resamples
    excluded because the resampled series never crossed zero),
  n_resamples_multiple_crossings_off, n_resamples_multiple_crossings_on
    (resamples that crossed zero more than once, counted with
    axis_convention.count_crossings; for these the reported crossover is
    the first crossing along sigma),
  bootstrap_valid_fraction_off/_shift, bootstrap_note (explains any
    exclusions in prose)

Resumable: re-running continues any target/rep cells not yet recorded in
the existing output file. The bootstrap re-runs (deterministically, same
seed) every time main() completes the sim loop, so it always reflects the
current contents of memory_probe.json and phase_transition_sweep.json.
"""
from __future__ import annotations

import sys
import time
import json
import subprocess
import argparse
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from poverty_point.integrated_simulation import IntegratedSimulation  # noqa: E402
from poverty_point.parameters import default_parameters  # noqa: E402
from poverty_point.environmental_scenarios import ShortfallParams  # noqa: E402
from poverty_point.signaling_core import critical_threshold  # noqa: E402
from poverty_point.signaling_core import AggregationParams
from axis_convention import count_crossings, crossover, sweep_target_to_shortfall  # noqa: E402

CORE_TAG = "canonical-2026-09"


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


EPS = 0.35
MAG = 0.5
N_AGG = 25
SEED_OFFSET = 50000  # keeps this probe's seeds disjoint from the sweep's

SIGMA_SITE_TARGETS = [0.16, 0.20, 0.24, 0.28, 0.32, 0.36, 0.40, 0.44, 0.50, 0.55]

# Bracketing targets confirmed by inspecting both memory_probe.json (n=10)
# and phase_transition_sweep.json's dominance_signal (n=20): mean dominance
# is negative at 0.28 and positive at 0.32 in both datasets, and this is
# the only sign change in the series in both cases.
BRACKET_LO = 0.28
BRACKET_HI = 0.32
BOOTSTRAP_N = 20000
BOOTSTRAP_SEED = 20260902  # date-stamped, fixed for reproducibility


def _bootstrap_all_cells(dom_by_cell, sigma_by_cell, targets, n_boot, rng):
    """Resample (dominance, mean_sigma_regional) pairs jointly, with
    replacement, independently within EVERY cell in `targets`. Returns two
    (n_boot, len(targets)) arrays of resampled cell means, columns ordered
    to match `targets`.
    """
    n_cells = len(targets)
    dom_boot = np.empty((n_boot, n_cells), dtype=float)
    sigma_boot = np.empty((n_boot, n_cells), dtype=float)
    for j, t in enumerate(targets):
        dom = np.asarray(dom_by_cell[str(t)], dtype=float)
        sigma = np.asarray(sigma_by_cell[str(t)], dtype=float)
        n = len(dom)
        idx = rng.integers(0, n, size=(n_boot, n))
        dom_boot[:, j] = dom[idx].mean(axis=1)
        sigma_boot[:, j] = sigma[idx].mean(axis=1)
    return dom_boot, sigma_boot


def _series_crossover(sigma_row, dom_row):
    """Crossover of one resampled ten-cell series, scanning the WHOLE series
    rather than a fixed pair of cells. Delegates to the project's shared
    rule (axis_convention.crossover, Ruling P2-11), so the bootstrap
    estimator and the point estimator are the same function. Returns None
    if the resampled series never crosses zero.
    """
    return crossover(sigma_row, dom_row)


def bootstrap_crossover_shift(results, eps, n_boot=BOOTSTRAP_N, seed=BOOTSTRAP_SEED):
    """Bootstrap the memory-off crossover's sampling uncertainty and its
    shift relative to the memory-on (n=20) sweep's crossover, per
    task-9-review.md B1 and Ruling P2-9. Returns a dict of fields to merge
    into the output JSON, or None (with a printed reason) if the
    memory-on sweep file is missing or incomplete.

    Design (Ruling P2-9, full-series / unconditional bootstrap, replacing
    the bracket-only version reviewed in Re-review 1): on each of n_boot
    resamples, resample every one of the ten cells independently (with
    replacement, per-replicate (dominance, mean_sigma_regional) pairs
    moving together within a cell), rebuild the full ten-point
    dominance-vs-mean_sigma_regional series, and locate the crossover with
    the SAME shared scan axis_convention.crossover applies over the whole
    series -- not a fixed pair of cells. This matches
    what the production estimator (the manifest's crossover()) actually
    does, and does not discard a resample just because the point-estimate
    bracketing cells (0.28, 0.32) stopped bracketing; a resample is only
    dropped if NO adjacent pair in the whole resampled series changes
    sign, which is recorded via n_resamples_no_crossing_off /
    n_resamples_no_crossing_on rather than silently excluded. The prior
    bracket-only method conditioned on the observed bracket and truncated
    the low tail of the memory-off distribution (task-9-review.md
    Re-review 1, "Reconciliation of the two bootstrap results"); this
    version does not condition on anything.
    """
    off_targets = results["sigma_site_targets"]
    off_dom_by_cell = results["dominance"]
    off_sigma_by_cell = results["mean_sigma_regional"]
    if any(not off_dom_by_cell.get(str(t)) for t in off_targets):
        print("[bootstrap] skipped: probe missing data for one or more cells", flush=True)
        return None

    sweep_path = ROOT / "results" / "ablation" / "phase_transition_sweep.json"
    if not sweep_path.exists():
        print(f"[bootstrap] skipped: {sweep_path} not found", flush=True)
        return None
    with open(sweep_path) as f:
        sweep = json.load(f)
    on_targets = sweep["sigma_site_targets"]
    on_n_reps = sweep.get("n_replicates", 20)
    on_dom_by_cell = sweep.get("dominance_signal", {})
    on_sigma_by_cell = sweep.get("mean_sigma_regional_signal", {})
    if any(len(on_dom_by_cell.get(str(t), [])) < on_n_reps for t in on_targets):
        print("[bootstrap] skipped: memory-on sweep incomplete at one or more cells", flush=True)
        return None

    rng = np.random.default_rng(seed)

    off_dom_boot, off_sigma_boot = _bootstrap_all_cells(
        off_dom_by_cell, off_sigma_by_cell, off_targets, n_boot, rng)
    on_dom_boot, on_sigma_boot = _bootstrap_all_cells(
        on_dom_by_cell, on_sigma_by_cell, on_targets, n_boot, rng)

    off_cross = np.full(n_boot, np.nan, dtype=float)
    n_no_cross_off = 0
    n_multi_cross_off = 0
    for i in range(n_boot):
        c = _series_crossover(off_sigma_boot[i], off_dom_boot[i])
        if c is None:
            n_no_cross_off += 1
        else:
            off_cross[i] = c
        if count_crossings(off_sigma_boot[i], off_dom_boot[i]) > 1:
            n_multi_cross_off += 1

    on_cross = np.full(n_boot, np.nan, dtype=float)
    n_no_cross_on = 0
    n_multi_cross_on = 0
    for i in range(n_boot):
        c = _series_crossover(on_sigma_boot[i], on_dom_boot[i])
        if c is None:
            n_no_cross_on += 1
        else:
            on_cross[i] = c
        if count_crossings(on_sigma_boot[i], on_dom_boot[i]) > 1:
            n_multi_cross_on += 1

    shift = off_cross - on_cross  # NaN wherever either side had no crossing

    valid_off = off_cross[~np.isnan(off_cross)]
    valid_shift = shift[~np.isnan(shift)]
    if len(valid_off) == 0 or len(valid_shift) == 0:
        print("[bootstrap] skipped: no resamples had a sign change (unexpected)", flush=True)
        return None

    cross_regional_ci = [float(np.percentile(valid_off, 2.5)), float(np.percentile(valid_off, 97.5))]
    cross_site_ci = [x * (1.0 - eps) for x in cross_regional_ci]
    shift_ci = [float(np.percentile(valid_shift, 2.5)), float(np.percentile(valid_shift, 97.5))]
    p_shift_le_0 = float(np.mean(valid_shift <= 0))

    valid_on = on_cross[~np.isnan(on_cross)]
    on_sd_bootstrap = float(np.std(valid_on, ddof=1)) if len(valid_on) > 1 else None

    on_means = np.array([np.mean(on_dom_by_cell[str(t)]) for t in on_targets])
    on_sigmas = np.array([np.mean(on_sigma_by_cell[str(t)]) for t in on_targets])
    on_cross_point = crossover(on_sigmas, on_means)

    # The note reports counted facts, not an assumption. Both the
    # no-crossing count and the more-than-one-crossing count come from
    # axis_convention.count_crossings applied to every resampled series,
    # under the same rule crossover() uses to pick the reported value. An
    # earlier version asserted "exactly one sign change" while only ever
    # counting the resamples the estimator returned None for.
    note_parts = []
    if n_no_cross_off:
        note_parts.append(
            f"{n_no_cross_off}/{n_boot} memory-off resamples ({n_no_cross_off / n_boot:.3%}) had no "
            f"crossing anywhere in the resampled series and were excluded; "
            f"crossover_regional_ci95 is the interval over the remaining resamples."
        )
    if n_no_cross_on:
        note_parts.append(
            f"{n_no_cross_on}/{n_boot} memory-on resamples ({n_no_cross_on / n_boot:.3%}) had no "
            f"crossing and were excluded from the shift distribution."
        )
    if n_multi_cross_off:
        note_parts.append(
            f"{n_multi_cross_off}/{n_boot} memory-off resamples "
            f"({n_multi_cross_off / n_boot:.3%}) crossed zero more than once; the reported "
            f"crossover is the first crossing along sigma."
        )
    if n_multi_cross_on:
        note_parts.append(
            f"{n_multi_cross_on}/{n_boot} memory-on resamples "
            f"({n_multi_cross_on / n_boot:.3%}) crossed zero more than once; the reported "
            f"crossover is the first crossing along sigma."
        )
    bootstrap_note = " ".join(note_parts) if note_parts else (
        f"Crossings were counted in all {n_boot} resamples of both series: every one crossed "
        f"zero exactly once, so nothing was excluded and no first-crossing choice was needed."
    )

    return {
        "crossover_regional_ci95": cross_regional_ci,
        "crossover_regional_sd_bootstrap": float(np.std(valid_off, ddof=1)),
        "crossover_regional_memory_on_sd_bootstrap": on_sd_bootstrap,
        "crossover_site_ci95": cross_site_ci,
        "crossover_regional_memory_on": on_cross_point,
        "crossover_site_memory_on": (on_cross_point * (1.0 - eps)) if on_cross_point is not None else None,
        "shift_regional_vs_memory_on_ci95": shift_ci,
        "p_shift_regional_le_0": p_shift_le_0,
        "bootstrap_n_resamples": n_boot,
        "bootstrap_seed": seed,
        "bootstrap_method": "full_series_all_cells_resampled",
        "bootstrap_point_estimate_bracket_targets": [BRACKET_LO, BRACKET_HI],
        "n_resamples_no_crossing_off": n_no_cross_off,
        "n_resamples_no_crossing_on": n_no_cross_on,
        "n_resamples_multiple_crossings_off": n_multi_cross_off,
        "n_resamples_multiple_crossings_on": n_multi_cross_on,
        "bootstrap_valid_fraction_off": float(len(valid_off) / n_boot),
        "bootstrap_valid_fraction_shift": float(len(valid_shift) / n_boot),
        "bootstrap_note": bootstrap_note,
        "bootstrap_source_memory_on_file": "results/ablation/phase_transition_sweep.json",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                     help="Tiny run (1 rep, 20 yr duration, 2 cells) to smoke-test the script.")
    args = ap.parse_args()

    n_replicates = 1 if args.smoke else 10
    duration = 20 if args.smoke else 200
    burn_in = 5 if args.smoke else 50
    sigma_site_targets = SIGMA_SITE_TARGETS[:2] if args.smoke else SIGMA_SITE_TARGETS

    shortfalls = {
        t: sweep_target_to_shortfall(t, EPS, magnitude=MAG) for t in sigma_site_targets
    }
    sigma_regional_targets = {t: shortfalls[t]["sigma_regional"] for t in sigma_site_targets}
    intervals = {t: shortfalls[t]["mean_interval"] for t in sigma_site_targets}

    print("sigma_site target -> sigma_regional target -> mean_interval (years):", flush=True)
    for t in sigma_site_targets:
        print(f"  {t:.2f} -> {sigma_regional_targets[t]:.3f} -> T = {intervals[t]:.2f}", flush=True)
    print(flush=True)

    thr = critical_threshold(epsilon=EPS, n_agg=N_AGG)
    sigma_star_regional = float(thr["sigma_star"])
    sigma_site_star = float(thr["sigma_site_star"])
    print(f"sigma_star_regional = {sigma_star_regional:.4f}, sigma_site_star = {sigma_site_star:.4f}", flush=True)

    OUTDIR = ROOT / "results" / "ablation"
    OUTDIR.mkdir(parents=True, exist_ok=True)
    OUTFILE = OUTDIR / ("memory_probe_smoke.json" if args.smoke else "memory_probe.json")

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
            "memory_adjustment": 0.0,
            "n_replicates": n_replicates,
            "duration": duration,
            "burn_in": burn_in,
            "epsilon": EPS,
            # Ecotone advantage the model actually ran at (Ruling P2-10).
            "epsilon_applied": None,
            "mean_travel_distance_km": None,
            "magnitude_mean": MAG,
            "n_agg": N_AGG,
            "sigma_site_targets": sigma_site_targets,
            "sigma_regional_targets": {str(t): sigma_regional_targets[t] for t in sigma_site_targets},
            "intervals": {str(t): intervals[t] for t in sigma_site_targets},
            "sigma_star_regional": sigma_star_regional,
            "sigma_site_star": sigma_site_star,
            "dominance": {str(t): [] for t in sigma_site_targets},
            "mean_sigma_regional": {str(t): [] for t in sigma_site_targets},
        }
    results["core"] = CORE_TAG
    results["git_head"] = _git_head()

    t_start = time.time()
    sim_count = 0
    n_total = len(sigma_site_targets) * n_replicates

    for sigma_site_target in sigma_site_targets:
        T = intervals[sigma_site_target]
        already = len(results["dominance"][str(sigma_site_target)])
        for rep in range(already, n_replicates):
            sim_count += 1
            seed = SEED_OFFSET + 42 + rep + int(sigma_site_target * 1000)
            t1 = time.time()
            try:
                sp = ShortfallParams(mean_interval=T, magnitude_mean=MAG, magnitude_std=0.15)
                p = default_parameters(sigma=0.5, epsilon=EPS, seed=seed)  # sigma unused; T drives realized sigma
                p.duration = duration
                p.burn_in = burn_in
                p.memory_adjustment = 0.0
                sim = IntegratedSimulation(params=p, seed=seed,
                                           shortfall_params=sp,
                                           signal_conditional_partners=True)
                # params.epsilon is authoritative for the site (P2-10).
                assert abs(sim.aggregation_site.ecotone_advantage - EPS) < 1e-12, (
                    f"site epsilon {sim.aggregation_site.ecotone_advantage} != EPS {EPS}"
                )
                results["epsilon_applied"] = float(sim.epsilon_applied)
                results["mean_travel_distance_km"] = float(
                    sim.mean_travel_distance_km)
                res = sim.run(verbose=False)
                results["dominance"][str(sigma_site_target)].append(float(res.final_strategy_dominance))
                results["mean_sigma_regional"][str(sigma_site_target)].append(float(res.mean_effective_sigma))
            except Exception as e:
                print(f"  sigma_site={sigma_site_target:.2f} rep={rep}: ERROR {e}", flush=True)
                continue
            t2 = time.time()
            elapsed_min = (time.time() - t_start) / 60
            est_total_min = elapsed_min * n_total / max(sim_count, 1)
            print(f"  sigma_site={sigma_site_target:.2f} rep={rep}: dom={res.final_strategy_dominance:+.3f} "
                  f"mean_sigma_regional={res.mean_effective_sigma:.3f} ({t2-t1:.1f}s) "
                  f"[{sim_count}/{n_total}, {elapsed_min:.0f}m elapsed, ~{est_total_min:.0f}m total]", flush=True)
            with open(OUTFILE, "w") as f:
                json.dump(results, f, indent=2)
        vals = results["dominance"][str(sigma_site_target)]
        if vals:
            m = np.mean(vals); sd = np.std(vals, ddof=1) if len(vals) > 1 else 0
            print(f"  sigma_site={sigma_site_target:.2f}: mean dom = {m:+.3f} +/- {sd:.3f} (n={len(vals)})", flush=True)

    t_total = time.time() - t_start
    print(f"\nTotal: {t_total/60:.1f} min ({sim_count} new sims)", flush=True)

    print("\n=== Final results (memory_adjustment=0.0) ===", flush=True)
    for t in sigma_site_targets:
        vals = results["dominance"][str(t)]
        if vals:
            m = np.mean(vals); sd = np.std(vals, ddof=1) if len(vals) > 1 else 0
            real = np.mean(results["mean_sigma_regional"][str(t)])
            print(f"  sigma_site={t:.2f} (realized regional {real:.3f}): dom = {m:+.3f} +/- {sd:.3f} (n={len(vals)})", flush=True)

    means, sigmas = [], []
    for t in sigma_site_targets:
        doms = results["dominance"][str(t)]
        sig = results["mean_sigma_regional"][str(t)]
        means.append(np.mean(doms) if doms else np.nan)
        sigmas.append(np.mean(sig) if sig else np.nan)

    cross_regional = crossover(sigmas, means)
    cross_site = (cross_regional * (1.0 - EPS)) if cross_regional is not None else None
    results["crossover_regional"] = cross_regional
    results["crossover_site"] = cross_site

    print("\n=== Crossover (memory_adjustment=0.0) ===", flush=True)
    print(f"Regional: {cross_regional}", flush=True)
    print(f"Site:     {cross_site}", flush=True)
    print(f"Analytical sigma_star_regional = {sigma_star_regional:.4f}, sigma_site_star = {sigma_site_star:.4f}", flush=True)

    if not args.smoke:
        boot = bootstrap_crossover_shift(results, EPS)
        if boot is not None:
            # Drop field names from the prior (bracket-only, Re-review 1)
            # bootstrap version that Ruling P2-9's full-series version does
            # not produce, so a resumed file never carries stale keys.
            for stale_key in ("bootstrap_bracket_targets",):
                results.pop(stale_key, None)
            results.update(boot)
            print(f"\n=== Bootstrap ({boot['bootstrap_method']}, "
                  f"{boot['bootstrap_n_resamples']} resamples, seed {boot['bootstrap_seed']}) ===",
                  flush=True)
            print(f"Memory-off regional crossover: {cross_regional:.5f}, "
                  f"sd {boot['crossover_regional_sd_bootstrap']:.5f}, "
                  f"95% CI {boot['crossover_regional_ci95']}", flush=True)
            print(f"Memory-off site crossover:     {cross_site:.5f}, "
                  f"95% CI {boot['crossover_site_ci95']}", flush=True)
            print(f"Memory-on regional crossover (point, from sweep n=20): "
                  f"{boot['crossover_regional_memory_on']}", flush=True)
            shift_point = cross_regional - boot['crossover_regional_memory_on']
            print(f"Shift (off - on), point: {shift_point:+.5f}, "
                  f"95% CI {boot['shift_regional_vs_memory_on_ci95']}, "
                  f"P(shift <= 0) = {boot['p_shift_regional_le_0']:.3f}", flush=True)
            print(f"No-crossing exclusions: off {boot['n_resamples_no_crossing_off']}, "
                  f"on {boot['n_resamples_no_crossing_on']}. "
                  f"Multiple crossings: off {boot['n_resamples_multiple_crossings_off']}, "
                  f"on {boot['n_resamples_multiple_crossings_on']}. "
                  f"{boot['bootstrap_note']}", flush=True)
            results["shift_regional_vs_memory_on"] = shift_point

    with open(OUTFILE, "w") as f:
        json.dump(results, f, indent=2)

    print("\nDONE.", flush=True)

    if args.smoke:
        print(f"\n[smoke] wrote {OUTFILE}; caller should delete it.", flush=True)


if __name__ == "__main__":
    main()
