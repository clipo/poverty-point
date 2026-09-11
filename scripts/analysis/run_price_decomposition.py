#!/usr/bin/env python3
"""Empirical Price-equation decomposition from ABM output.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 2 Step 5.
No API breakage; scenario sigma targets moved to the regional axis and the
near-threshold scenario targets sigma_star_regional, computed at run
time from the canonical core (0.434 before ruling R4 put the exotic
acquisition cost into C_total, 0.487 after).

Runs simulations and reports two year-to-year decompositions of the change
in aggregator frequency.

  A. Person-weighted Price decomposition (added 2026-09-10; external audit
     finding 1). The units are persons, grouped by band. Band i carries
     n_i(t) persons, strategy indicator z_i(t) in {0, 1}, and realized
     per-capita growth w_i = n_i(t+1) / n_i(t), which is the band's actual
     reproductive weight over the year (births minus baseline and
     shortfall deaths). With person weights the Price identity is exact:

         p(t)      = sum_i n_i z_i / N
         delta_p   = Cov_n(w, z) / w_bar  +  E_n[w (z'_i - z_i)] / w_bar

     where Cov_n and E_n are n_i-weighted and w_bar = N(t+1) / N(t). The
     first term is the selection component (aggregating persons
     out-reproducing independent persons); the second is transmission
     (persons whose band switched strategy, weighted by that band's
     growth).

  B. Expected-fitness selection index (the quantity reported before
     2026-09-10). Bands are never created, split, merged or removed, so
     a band-level Price decomposition with realized lineage weights has
     w_i = 1 for every band, a zero covariance term, and all frequency
     change in the transmission term. The index
         S(t) = (n_agg n_ind / N^2) * (w_agg - w_ind) / w_bar
     substitutes each band's analytical expected fitness for its lineage
     weight. It is a normalized contrast of the two strategies' expected
     payoffs, weighted by the band-frequency variance, and it measures the
     selection pressure the fitness functions exert on strategy choice. It
     is not a realized selection component, and delta_p - S(t) is a
     residual of that contrast, not the Price transmission term. Both
     series are retained so the two readings can be compared.

  C. Within-aggregator covariance between monument contribution and
     expected fitness, indexing whether the cooperation-network reward
     operates at the within-group level.

The framework's MLS prediction is that the selection terms go positive
above sigma* and are negative or zero below it.

Runs three scenarios (all on the regional sigma axis; see axis_convention.py):
  - PP-scenario at regional σ = 0.64 (above-threshold)
  - Near-threshold at regional σ = sigma_star_regional, computed at run time
  - Low σ at regional σ = 0.20 (below-threshold)

Each scenario: 5 replicates × 200 yr, sampling per-band state each year.
"""
import sys
import time
import json
import subprocess
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from poverty_point.integrated_simulation import IntegratedSimulation
from poverty_point.parameters import default_parameters
from poverty_point.environmental_scenarios import ShortfallParams
from poverty_point.agents import Strategy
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


OUTPUT_DIR = ROOT / "results" / "analysis"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

N_REPS = 5
DURATION = 200
BURN_IN = 50
EPS = 0.35
N_AGG = 25  # bands per gathering, the analytical reference point
MAG = 0.5


def interval_for_sigma_regional(sigma_regional_target):
    """Solve magnitude × √(20/T) = σ_regional for T (mean interval years).

    sigma_regional_target is on the REGIONAL axis (no ecotone factor):
    mean_effective_sigma = MAG * sqrt(20/T), independent of epsilon (see
    axis_convention.py). Do NOT divide by (1 - eps) here -- this script's
    sigma targets (0.20, sigma*, 0.64) are already regional; dividing by
    (1 - eps) would silently re-target sigma_site values instead (the bug
    this replaced: realized regional sigmas landed at ~0.308, ~0.668, ~0.985
    instead of the intended values).
    """
    return 20 * (MAG / sigma_regional_target) ** 2


def snapshot_band_data(sim, _year):
    """Extract per-band data for the current simulated year."""
    bands = sim.bands
    data = []
    for b in bands:
        # Latest fitness in the band's history (this year's realized fitness)
        if len(b.fitness_history) > 0:
            fit = b.fitness_history[-1]
        else:
            fit = float('nan')
        data.append({
            'band_id': b.band_id,
            'strategy': 'agg' if b.strategy == Strategy.AGGREGATOR else 'ind',
            'fitness': float(fit),
            'monument_contributions': float(b.monument_contributions),
            'total_exotic_count': int(b.total_exotic_count),
            'size': int(b.size),
            'quality': float(b.quality),
            'resources': float(b.resources),
            'n_obligations': len(b.obligations),
        })
    return data


def run_scenario_with_snapshots(sigma_target, seed, duration=DURATION, burn_in=BURN_IN):
    """Run a single replicate and return per-year per-band snapshots."""
    T = interval_for_sigma_regional(sigma_target)
    sp = ShortfallParams(mean_interval=T, magnitude_mean=MAG, magnitude_std=0.15)
    params = default_parameters(sigma=sigma_target, epsilon=EPS, seed=seed)
    params.duration = duration
    params.burn_in = burn_in
    sim = IntegratedSimulation(
        params=params,
        shortfall_params=sp,
        seed=seed,
        signal_conditional_partners=True,
    )
    # params.epsilon is authoritative for the site (P2-10); the former
    # post-construction assignment is now redundant and kept as an assertion.
    assert abs(sim.aggregation_site.ecotone_advantage - EPS) < 1e-12
    epsilon_applied = float(sim.epsilon_applied)
    mean_travel_distance_km = float(sim.mean_travel_distance_km)

    yearly_snapshots = []
    # Step through years using the public step_year method, snapshotting
    # per-band state after each year.
    for year in range(duration):
        sim.step_year()
        snap = snapshot_band_data(sim, year)
        yearly_snapshots.append({'year': year, 'bands': snap})

    # sim.run() would call compute_summary() to get mean_effective_sigma;
    # this script drives step_year() directly instead, so replicate that
    # burn-in-filtered mean here from the accumulated yearly_states.
    post_burn = [s.effective_sigma for s in sim.results.yearly_states if s.year >= burn_in]
    mean_sigma_regional = float(np.mean(post_burn)) if post_burn else float('nan')

    return (yearly_snapshots, mean_sigma_regional, epsilon_applied,
            mean_travel_distance_km)


def person_weighted_price(bands_t, bands_t1):
    """Exact person-weighted Price decomposition for one year step.

    Returns (p_person, delta_p_person, selection_person,
    transmission_person, w_bar_person) or None if the step cannot be
    formed. Units are persons; band i contributes n_i(t) persons with
    strategy z_i(t) and realized growth w_i = n_i(t+1)/n_i(t).
    """
    by_id_t1 = {b['band_id']: b for b in bands_t1}
    n = []
    z = []
    z1 = []
    w = []
    for b in bands_t:
        b1 = by_id_t1.get(b['band_id'])
        if b1 is None or b['size'] <= 0:
            continue
        n.append(float(b['size']))
        z.append(1.0 if b['strategy'] == 'agg' else 0.0)
        z1.append(1.0 if b1['strategy'] == 'agg' else 0.0)
        w.append(float(b1['size']) / float(b['size']))
    if len(n) < 2:
        return None
    n = np.array(n); z = np.array(z); z1 = np.array(z1); w = np.array(w)
    N = n.sum()
    if N <= 0:
        return None
    p = float((n * z).sum() / N)
    w_bar = float((n * w).sum() / N)
    if w_bar <= 0:
        return None
    cov = float((n * (w - w_bar) * (z - p)).sum() / N)
    sel = cov / w_bar
    trans = float((n * w * (z1 - z)).sum() / N) / w_bar
    p_next = float((n * w * z1).sum() / (n * w).sum())
    d_p = p_next - p
    # Identity check: delta_p = selection + transmission (exact)
    assert abs(d_p - (sel + trans)) < 1e-9, (d_p, sel, trans)
    return p, d_p, sel, trans, w_bar


def price_decomposition(snapshots, _burn_in=BURN_IN):
    """Compute the year-by-year decompositions described in the module docstring.

    Returns a dict with year-indexed arrays of:
      delta_p: change in band-frequency of aggregators at year t to t+1
      selection: expected-fitness selection index S(t) (reading B)
      transmission: delta_p - S(t) (residual of reading B)
      p_person, delta_p_person, selection_person, transmission_person,
      w_bar_person: person-weighted Price decomposition (reading A)
      within_agg_cov: within-aggregator covariance(M, fitness)
      n_agg, n_ind: counts per year
      w_agg, w_ind: mean expected fitness per strategy group per year
    """
    years = []
    p_t = []
    delta_p = []
    selection = []
    transmission = []
    p_person = []
    delta_p_person = []
    selection_person = []
    transmission_person = []
    w_bar_person = []
    within_agg_cov = []
    n_agg = []
    n_ind = []
    w_agg_list = []
    w_ind_list = []

    for t in range(len(snapshots) - 1):
        bands_t = snapshots[t]['bands']
        bands_t1 = snapshots[t + 1]['bands']

        n_t = len(bands_t)
        n_t1 = len(bands_t1)
        if n_t == 0 or n_t1 == 0:
            continue

        # Filter out NaN fitness (initial year, etc.)
        finite_t = [b for b in bands_t if np.isfinite(b['fitness'])]
        if len(finite_t) < 2:
            continue

        agg_t = [b for b in finite_t if b['strategy'] == 'agg']
        ind_t = [b for b in finite_t if b['strategy'] == 'ind']
        if len(agg_t) == 0 or len(ind_t) == 0:
            # No within-strategy variation; selection undefined
            continue

        n_a = len(agg_t)
        n_i = len(ind_t)
        N = n_a + n_i

        w_a = float(np.mean([b['fitness'] for b in agg_t]))
        w_i = float(np.mean([b['fitness'] for b in ind_t]))
        w_bar = (n_a * w_a + n_i * w_i) / N

        if w_bar <= 0 or not np.isfinite(w_bar):
            continue

        # Two-group Price selection term (between strategies)
        # Cov(w_g, p_g) = (n_a n_i / N²) * (w_a - w_i)
        cov_wp = (n_a * n_i / N ** 2) * (w_a - w_i)
        S = cov_wp / w_bar

        # Aggregator frequency at t and t+1
        p_now = n_a / N
        finite_t1 = [b for b in bands_t1 if np.isfinite(b['fitness'])]
        if not finite_t1:
            continue
        n_a1 = sum(1 for b in finite_t1 if b['strategy'] == 'agg')
        p_next = n_a1 / len(finite_t1)
        d_p = p_next - p_now

        # Within-aggregator covariance: corr(monument_contribution, fitness)
        if len(agg_t) >= 3:
            M = np.array([b['monument_contributions'] for b in agg_t])
            W = np.array([b['fitness'] for b in agg_t])
            if M.std(ddof=1) > 1e-9 and W.std(ddof=1) > 1e-9:
                cov_MW = float(np.cov(M, W, ddof=1)[0, 1])
            else:
                cov_MW = 0.0
        else:
            cov_MW = float('nan')

        pw = person_weighted_price(finite_t, finite_t1)
        if pw is None:
            continue

        years.append(snapshots[t]['year'])
        p_t.append(p_now)
        delta_p.append(d_p)
        selection.append(S)
        transmission.append(d_p - S)
        p_person.append(pw[0])
        delta_p_person.append(pw[1])
        selection_person.append(pw[2])
        transmission_person.append(pw[3])
        w_bar_person.append(pw[4])
        within_agg_cov.append(cov_MW)
        n_agg.append(n_a)
        n_ind.append(n_i)
        w_agg_list.append(w_a)
        w_ind_list.append(w_i)

    return {
        'year': years,
        'p_t': p_t,
        'delta_p': delta_p,
        'selection': selection,
        'transmission': transmission,
        'p_person': p_person,
        'delta_p_person': delta_p_person,
        'selection_person': selection_person,
        'transmission_person': transmission_person,
        'w_bar_person': w_bar_person,
        'within_agg_cov': within_agg_cov,
        'n_agg': n_agg,
        'n_ind': n_ind,
        'w_agg': w_agg_list,
        'w_ind': w_ind_list,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                     help="Tiny run (1 rep, 20 yr duration, 2 scenarios) to smoke-test the script.")
    args = ap.parse_args()

    n_reps = 1 if args.smoke else N_REPS
    duration = 20 if args.smoke else DURATION
    burn_in = 5 if args.smoke else BURN_IN

    # The near-threshold scenario is defined as sitting AT sigma*, so its
    # target is computed from the core at run time rather than pinned. It was
    # pinned at 0.434 while the analytical cost carried no exotic term; ruling
    # R4 moved sigma* and left the pinned scenario 0.05 below the threshold it
    # was meant to sit on, with the figure still labeling it "at sigma*".
    sigma_star = round(float(critical_threshold(epsilon=EPS, n_agg=N_AGG)['sigma_star']), 3)
    print(f"near-threshold scenario target = sigma* = {sigma_star:.3f} "
          f"(epsilon {EPS}, n_agg {N_AGG}, 100 km)", flush=True)
    scenarios = [
        ('low_sigma', 0.20),
        ('near_threshold', sigma_star),
        ('pp_scenario', 0.64),
    ]
    if args.smoke:
        scenarios = scenarios[:2]
    t_start = time.time()

    all_results = {}
    epsilon_applied = None
    mean_travel_distance_km = None
    for name, sigma_target in scenarios:
        print(f"\n=== Scenario: {name} (σ_target = {sigma_target}) ===", flush=True)
        reps = []
        for rep in range(n_reps):
            seed = 42 + rep * 100 + int(sigma_target * 1000)
            t1 = time.time()
            (snaps, mean_sigma_regional, epsilon_applied,
             mean_travel_distance_km) = run_scenario_with_snapshots(
                sigma_target, seed=seed, duration=duration, burn_in=burn_in)
            decomp = price_decomposition(snaps)
            reps.append({
                'rep': rep, 'seed': seed,
                'epsilon_applied': epsilon_applied,
                'mean_travel_distance_km': mean_travel_distance_km,
                'decomposition': decomp,
                'mean_sigma_regional': mean_sigma_regional,
                'final_p': decomp['p_t'][-1] if decomp['p_t'] else float('nan'),
                'mean_selection_post_burn': (
                    float(np.mean([s for s, y in zip(decomp['selection'], decomp['year'])
                                   if y >= burn_in]))
                    if any(y >= burn_in for y in decomp['year']) else float('nan')
                ),
                'mean_transmission_post_burn': (
                    float(np.mean([t for t, y in zip(decomp['transmission'], decomp['year'])
                                   if y >= burn_in]))
                    if any(y >= burn_in for y in decomp['year']) else float('nan')
                ),
                'mean_selection_person_post_burn': (
                    float(np.mean([s for s, y in zip(decomp['selection_person'], decomp['year'])
                                   if y >= burn_in]))
                    if any(y >= burn_in for y in decomp['year']) else float('nan')
                ),
                'mean_transmission_person_post_burn': (
                    float(np.mean([t for t, y in zip(decomp['transmission_person'], decomp['year'])
                                   if y >= burn_in]))
                    if any(y >= burn_in for y in decomp['year']) else float('nan')
                ),
                'sum_selection_person_post_burn': (
                    float(np.sum([s for s, y in zip(decomp['selection_person'], decomp['year'])
                                  if y >= burn_in]))
                    if any(y >= burn_in for y in decomp['year']) else float('nan')
                ),
                'mean_within_agg_cov_post_burn': (
                    float(np.nanmean([c for c, y in zip(decomp['within_agg_cov'], decomp['year'])
                                      if y >= burn_in]))
                    if any(y >= burn_in for y in decomp['year']) else float('nan')
                ),
            })
            elapsed = (time.time() - t1) / 60
            print(f"  rep {rep+1}/{n_reps} (seed={seed}): "
                  f"mean_sigma_regional = {mean_sigma_regional:.3f} (target {sigma_target:.3f}), "
                  f"final p̄ = {reps[-1]['final_p']:.3f}, "
                  f"mean S = {reps[-1]['mean_selection_post_burn']:+.5f}, "
                  f"mean trans = {reps[-1]['mean_transmission_post_burn']:+.5f}, "
                  f"person-weighted S = {reps[-1]['mean_selection_person_post_burn']:+.5f}, "
                  f"person-weighted trans = {reps[-1]['mean_transmission_person_post_burn']:+.5f}, "
                  f"mean within-agg cov = {reps[-1]['mean_within_agg_cov_post_burn']:+.4f}, "
                  f"({elapsed:.1f}m)", flush=True)
        mean_sigma_across_reps = float(np.nanmean([r['mean_sigma_regional'] for r in reps]))
        print(f"  scenario mean_sigma_regional across reps = {mean_sigma_across_reps:.3f} "
              f"(target {sigma_target:.3f}, diff {mean_sigma_across_reps - sigma_target:+.3f})", flush=True)
        all_results[name] = {
            'sigma_target': sigma_target,
            'mean_sigma_regional': mean_sigma_across_reps,
            'reps': reps,
        }

    payload = {
        'core': CORE_TAG,
        'git_head': _git_head(),
        # The exotic cost this run used. git_head names a tree, not a
        # parameter set, and a run launched from a dirty working tree
        # parts company with it silently (final-branch-review BL-8).
        'C_exotic_applied': float(AggregationParams().C_exotic),
        'n_reps': n_reps,
        'duration': duration,
        'burn_in': burn_in,
        'epsilon': EPS,
        'epsilon_applied': epsilon_applied,
        'mean_travel_distance_km': mean_travel_distance_km,
        'magnitude_mean': MAG,
        'scenarios': all_results,
    }
    out_file = OUTPUT_DIR / ('price_decomposition_smoke.json' if args.smoke else 'price_decomposition.json')
    with open(out_file, 'w') as f:
        json.dump(payload, f, indent=2)
    print(f"\nDone in {(time.time()-t_start)/60:.1f}m. Saved: {out_file}", flush=True)
    if args.smoke:
        print(f"[smoke] wrote {out_file}; caller should delete it.", flush=True)


if __name__ == '__main__':
    main()
