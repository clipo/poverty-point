"""Phase-transition sweep: signal-conditional vs random partner formation.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 2 Step 1.

Runs at PP-scenario parameters with the realized regional uncertainty
controlled via ShortfallParams. The sweep is specified on the site axis
(sigma_site = sigma_regional * (1 - epsilon), epsilon = 0.35) and each
site target is converted to a regional target and a shortfall mean
interval by axis_convention.sweep_target_to_shortfall, so the ABM's
mean_sigma_regional output can be compared directly against
sigma_star_regional (see axis_convention.py for the axis rule).

Ten site-axis targets span the maintenance threshold (sigma* = 0.434
regional = 0.282 site) and the invasion threshold (sigma*_inv(0.5) =
0.604 regional = 0.393 site): [0.16, 0.20, 0.24, 0.28, 0.32, 0.36, 0.40,
0.44, 0.50, 0.55]. n_replicates = 20 per (target, mode) cell.
10 targets x 2 modes x 20 reps = 400 sims, ~3 h at ~26 s/sim.

Per-cell output also records agg_size_signal/agg_size_random
(res.mean_aggregation_size) and monument_signal/monument_random
(res.final_monument_level, the cumulative monument stock at the end of
the run), added 2026-09 for Figure 7's aggregation-size and
monument-investment panels; each is a dict keyed by str(sigma_site_target)
of per-replicate float lists, appended in lockstep with dominance_*/
mean_sigma_regional_* every replicate.

Saves intermediate results after each simulation so partial data is
preserved if the run is interrupted (resume by re-running).
"""
from __future__ import annotations

import sys
import os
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
from axis_convention import sweep_target_to_shortfall  # noqa: E402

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

SIGMA_SITE_TARGETS = [0.16, 0.20, 0.24, 0.28, 0.32, 0.36, 0.40, 0.44, 0.50, 0.55]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                     help="Tiny run (1 rep, 20 yr duration, 2 cells) to smoke-test the script.")
    args = ap.parse_args()

    n_replicates = 1 if args.smoke else 20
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
    OUTFILE = OUTDIR / ("phase_transition_sweep_smoke.json" if args.smoke else "phase_transition_sweep.json")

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
            "n_replicates": n_replicates,
            "duration": duration,
            "burn_in": burn_in,
            "epsilon": EPS,
            # Ecotone advantage the model actually ran at, read back from the
            # constructed simulation (Ruling P2-10). Before the fix this was
            # environment-derived (~0.49) regardless of "epsilon" above.
            "epsilon_applied": None,
            "mean_travel_distance_km": None,
            "magnitude_mean": MAG,
            "n_agg": N_AGG,
            "sigma_site_targets": sigma_site_targets,
            "sigma_regional_targets": {str(t): sigma_regional_targets[t] for t in sigma_site_targets},
            "intervals": {str(t): intervals[t] for t in sigma_site_targets},
            "sigma_star_regional": sigma_star_regional,
            "sigma_site_star": sigma_site_star,
            "dominance_signal": {str(t): [] for t in sigma_site_targets},
            "dominance_random": {str(t): [] for t in sigma_site_targets},
            "mean_sigma_regional_signal": {str(t): [] for t in sigma_site_targets},
            "mean_sigma_regional_random": {str(t): [] for t in sigma_site_targets},
            "agg_size_signal": {str(t): [] for t in sigma_site_targets},
            "agg_size_random": {str(t): [] for t in sigma_site_targets},
            "monument_signal": {str(t): [] for t in sigma_site_targets},
            "monument_random": {str(t): [] for t in sigma_site_targets},
        }
    # Backward-compatible init: a resumed run from a partial file written
    # before these fields existed won't have them yet.
    for key in ("agg_size_signal", "agg_size_random", "monument_signal", "monument_random"):
        results.setdefault(key, {str(t): [] for t in sigma_site_targets})
        for t in sigma_site_targets:
            results[key].setdefault(str(t), [])
    # Always refresh the head/constants in case of a resumed run from an older head.
    results["core"] = CORE_TAG
    results["git_head"] = _git_head()

    t_start = time.time()
    sim_count = 0
    n_total = len(sigma_site_targets) * n_replicates * 2

    for mode in [True, False]:
        dom_key = "dominance_signal" if mode else "dominance_random"
        sigma_key = "mean_sigma_regional_signal" if mode else "mean_sigma_regional_random"
        agg_key = "agg_size_signal" if mode else "agg_size_random"
        mon_key = "monument_signal" if mode else "monument_random"
        label = "signal_conditional" if mode else "random_partners"
        print(f"\n=== Mode: {label} ===", flush=True)
        for sigma_site_target in sigma_site_targets:
            T = intervals[sigma_site_target]
            already = len(results[dom_key][str(sigma_site_target)])
            for rep in range(already, n_replicates):
                sim_count += 1
                seed = 42 + rep + (10000 if not mode else 0) + int(sigma_site_target * 1000)
                t1 = time.time()
                try:
                    sp = ShortfallParams(mean_interval=T, magnitude_mean=MAG, magnitude_std=0.15)
                    p = default_parameters(sigma=0.5, epsilon=EPS, seed=seed)  # sigma unused; T drives realized sigma
                    p.duration = duration
                    p.burn_in = burn_in
                    sim = IntegratedSimulation(params=p, seed=seed,
                                               shortfall_params=sp,
                                               signal_conditional_partners=mode)
                    # params.epsilon is authoritative for the site (P2-10);
                    # fail loudly rather than silently run at another epsilon.
                    assert abs(sim.aggregation_site.ecotone_advantage - EPS) < 1e-12, (
                        f"site epsilon {sim.aggregation_site.ecotone_advantage} != EPS {EPS}"
                    )
                    results["epsilon_applied"] = float(sim.epsilon_applied)
                    results["mean_travel_distance_km"] = float(
                        sim.mean_travel_distance_km)
                    res = sim.run(verbose=False)
                    results[dom_key][str(sigma_site_target)].append(float(res.final_strategy_dominance))
                    results[sigma_key][str(sigma_site_target)].append(float(res.mean_effective_sigma))
                    results[agg_key][str(sigma_site_target)].append(float(res.mean_aggregation_size))
                    results[mon_key][str(sigma_site_target)].append(float(res.final_monument_level))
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
            vals = results[dom_key][str(sigma_site_target)]
            if vals:
                m = np.mean(vals); sd = np.std(vals, ddof=1) if len(vals) > 1 else 0
                print(f"  sigma_site={sigma_site_target:.2f} ({label}): mean dom = {m:+.3f} +/- {sd:.3f} (n={len(vals)})", flush=True)

    t_total = time.time() - t_start
    print(f"\nTotal: {t_total/60:.1f} min ({sim_count} new sims)", flush=True)

    print("\n=== Final results ===", flush=True)
    for dom_key, label in [("dominance_signal", "signal_conditional"), ("dominance_random", "random_partners")]:
        print(f"\n{label}:", flush=True)
        for t in sigma_site_targets:
            vals = results[dom_key][str(t)]
            if vals:
                m = np.mean(vals); sd = np.std(vals, ddof=1) if len(vals) > 1 else 0
                sigma_key = "mean_sigma_regional_signal" if dom_key == "dominance_signal" else "mean_sigma_regional_random"
                real = np.mean(results[sigma_key][str(t)])
                print(f"  sigma_site={t:.2f} (realized regional {real:.3f}): dom = {m:+.3f} +/- {sd:.3f} (n={len(vals)})", flush=True)

    def find_threshold(d):
        sorted_t = sorted(d.keys(), key=lambda x: float(x))
        means = [np.mean(d[t]) if d[t] else None for t in sorted_t]
        pairs = [(float(t), m) for t, m in zip(sorted_t, means) if m is not None]
        for i in range(len(pairs) - 1):
            if pairs[i][1] <= 0 < pairs[i + 1][1]:
                ta, ma = pairs[i]; tb, mb = pairs[i + 1]
                return ta + (0 - ma) / (mb - ma) * (tb - ta) if mb != ma else ta
        return None

    ts = find_threshold(results["dominance_signal"])
    tr = find_threshold(results["dominance_random"])
    print("\n=== Thresholds (site axis) ===", flush=True)
    print(f"Signal-conditional partners: sigma_site* approx {ts}", flush=True)
    print(f"Random partner formation:    sigma_site* approx {tr}", flush=True)
    print(f"Analytical sigma_site_star = {sigma_site_star:.4f} (sigma_star_regional = {sigma_star_regional:.4f})", flush=True)
    if ts and tr:
        shift = tr - ts; pct = 100 * shift / ts
        print(f"Shift (random - signal): {shift:+.3f} ({pct:+.1f}%)", flush=True)
    print("\nDONE.", flush=True)

    if args.smoke:
        print(f"\n[smoke] wrote {OUTFILE}; caller should delete it.", flush=True)


if __name__ == "__main__":
    main()
