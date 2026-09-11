"""
Extension 1: Simple regime-switching simulation for Watson Brake.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.

The §4.5 main text proposes that WB is best read as a near-threshold
bistable case operating in the framework's transition zone, with most
centuries spent below threshold in the independent regime and a small
number of brief above-threshold episodes producing the multi-stage
construction record. Implementation requires sigma to fluctuate
stochastically across the threshold over multi-century timescales.

This simple regime-switching simulation:
  1. Generates a 700-year time series of sigma on the regional axis
     (see scripts/analysis/axis_convention.py) at WB parameters, with
     mean = 0.56 (the WB sigma) and a sd swept over the range below
     (the numeric sd values are unchanged from the pre-migration
     version; only the axis they are applied to changed, from the
     site-axis sigma_eff to the regional sigma).
  2. At each year, classifies regime by comparing sigma to
     sigma_star_wb = critical_threshold(epsilon=0.43, n_agg=8, ...)['sigma_star'],
     which already has the ecotone factor built in (regional axis; see
     axis_convention.py).
  3. Tracks fraction of time above threshold and (optionally)
     accumulates monument investment only during above-threshold years.

The output answers: under stochastic environmental variability around
the WB-mean sigma, what fraction of the 700-year span is spent in
the aggregator regime, and what cumulative monument volume does the
framework predict?

The intent is to bracket the WB volume prediction: the equilibrium
calculation overshoots the LiDAR-derived volume of 37,546 m^3 (§5.1,
ruling R5), and the regime-switching version, with realistic stochastic
excursions, should produce a much smaller prediction. The combination of
regime switching plus per-event labor scaling (alpha=2.0 from extension
2) should bring the prediction into the same order of magnitude. The
observed volume and its two-sided range are read from
data/sites/monument_volumes.json rather than pinned in this file.

Output: results/sensitivity/regime_switching_wb.json
"""
from pathlib import Path
import json
import sys
from dataclasses import replace

import numpy as np
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from poverty_point.parameters import SimulationParameters

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_inputs as si  # noqa: E402
from poverty_point.signaling_core import critical_threshold as full_ct


# Watson Brake parameters
WB_EPS = 0.43
WB_N = 8
WB_SIGMA_MEAN = 0.56
WB_DURATION = 700  # years (5400-4700 cal BP)
N_REPLICATES = 100
RNG_SEED = 42

# Per-event labor scaling exponent (extension 2)
ALPHA_LABOR_SCALING = 2.0
N_AGG_REF = 25
PP_VOLUME_M3 = 750000.0

# The observed Watson Brake volume, read from the volumes data file rather
# than pinned here. Ruling R5 rebuilt it from state LiDAR (Task 4, commits
# b4c5623 and 990ea11), which raised it from the 27,065 m^3 of earlier
# drafts to 37,546 m^3 with a two-sided range of 22,195 to 76,258 m^3.
VOLUMES_FILE = Path(__file__).resolve().parents[2] / 'data' / 'sites' / 'monument_volumes.json'


def observed_wb_volume() -> dict:
    """Watson Brake's preferred volume and its two-sided range (ruling R5)."""
    with open(VOLUMES_FILE) as fh:
        pref = json.load(fh)['sites']['Watson Brake']['preferred']
    unc = pref.get('uncertainty', {})
    return {
        'volume_m3': float(pref['volume_m3']),
        'method': pref.get('method'),
        'range_m3': [float(v) for v in unc.get('range_m3', [])] or None,
        'source_file': str(VOLUMES_FILE.relative_to(VOLUMES_FILE.parents[2])),
    }


def simulate_wb_regime_switching(sigma_sd: float, n_replicates: int = N_REPLICATES,
                                 duration: int = WB_DURATION,
                                 alpha: float = ALPHA_LABOR_SCALING,
                                 min_persistence: int = 5,
                                 rng_seed: int = RNG_SEED):
    params = SimulationParameters()
    observed = observed_wb_volume()
    # Compute WB equilibrium at WB parameters
    wb_res = full_ct(epsilon=WB_EPS, n_agg=WB_N,
                     sig_params=params.signaling, net_params=params.network,
                     conf_params=params.conflict, agg_params=params.aggregation)
    sigma_star_wb = wb_res['sigma_star']
    Mg_wb_eq = wb_res['M_g']

    # PP equilibrium for calibration
    # Poverty Point's static epsilon from data/sites/table2_site_inputs.json
    # rather than a literal. Numerically identical, epsilon_static() returning
    # Table 2's published 0.49, but the literal was a single-source-of-truth
    # deviation in a script feeding a manifest key (final-branch-review minor
    # 18). M_g is epsilon-independent under the canonical form, so nothing here
    # moves either way.
    pp_eps = si.epsilon_static(['Poverty Point'])[0]
    pp_res = full_ct(epsilon=pp_eps, n_agg=25,
                     sig_params=params.signaling, net_params=params.network,
                     conf_params=params.conflict, agg_params=params.aggregation)
    Mg_pp_eq = pp_res['M_g']
    base_m3_per_Mg = PP_VOLUME_M3 / Mg_pp_eq
    # Per-event labor scaling for WB
    m3_per_Mg_wb = base_m3_per_Mg * (WB_N / N_AGG_REF) ** alpha

    # WB mean sigma (regional axis)
    mu_sigma = WB_SIGMA_MEAN

    rng = np.random.default_rng(rng_seed)
    fraction_above = []
    predicted_volumes_m3 = []
    transitions_per_century = []

    for r in range(n_replicates):
        # Annual sigma (regional axis): mean mu_sigma, sd sigma_sd, truncated at 0
        sigma_series = np.maximum(0.0, rng.normal(mu_sigma, sigma_sd, duration))
        above_raw = sigma_series > sigma_star_wb
        # Require min_persistence consecutive above-threshold years to
        # trigger an aggregation event (band coordination takes time).
        above = np.zeros(duration, dtype=bool)
        run_length = 0
        for t in range(duration):
            if above_raw[t]:
                run_length += 1
                if run_length >= min_persistence:
                    above[t] = True
            else:
                run_length = 0
        f_above = float(np.mean(above))
        fraction_above.append(f_above)

        # Cumulative monument investment: only during above-threshold years
        # The §S7.1 PP calibration is STOCK-based: M_g_PP = 129.78 ↔ 750k m^3
        # represents the steady-state buildup over PP's 75-year active window.
        # Annual buildup rate at PP scale = 750k m^3 / 75 yr = 10,000 m^3/yr.
        # Per M_g unit: 10,000 / 129.78 = 77 m^3/M_g/yr at PP scale.
        # Apply per-event labor scaling: m3/M_g/yr at WB = 77 * (8/25)^alpha
        annual_pp_flow_per_Mg = 750000 / 75 / Mg_pp_eq  # ~77 m^3 per M_g per yr
        annual_wb_flow_per_Mg = annual_pp_flow_per_Mg * (WB_N / N_AGG_REF) ** alpha
        annual_flow_above_m3 = Mg_wb_eq * annual_wb_flow_per_Mg
        cum_vol = float(np.sum(above) * annual_flow_above_m3)
        predicted_volumes_m3.append(cum_vol)

        # Transitions: count regime flips
        regime = above.astype(int)
        n_transitions = int(np.sum(np.abs(np.diff(regime))))
        transitions_per_century.append(n_transitions / (duration / 100.0))

    return {
        'sigma_star_wb': float(sigma_star_wb),
        'Mg_wb_eq': float(Mg_wb_eq),
        'mu_sigma': float(mu_sigma),
        'sigma_sd_input': float(sigma_sd),
        'fraction_above_mean': float(np.mean(fraction_above)),
        'fraction_above_sd': float(np.std(fraction_above, ddof=1)),
        'predicted_volume_m3_mean': float(np.mean(predicted_volumes_m3)),
        'predicted_volume_m3_sd': float(np.std(predicted_volumes_m3, ddof=1)),
        'predicted_volume_m3_median': float(np.median(predicted_volumes_m3)),
        'predicted_volume_m3_ci95': [
            float(np.percentile(predicted_volumes_m3, 2.5)),
            float(np.percentile(predicted_volumes_m3, 97.5)),
        ],
        'transitions_per_century_mean': float(np.mean(transitions_per_century)),
        'observed_volume_m3': observed['volume_m3'],
        'observed_volume_source': observed,
        'overpred_factor_mean': float(np.mean(predicted_volumes_m3) / observed['volume_m3']),
        'overpred_factor_range': (
            [float(np.mean(predicted_volumes_m3) / observed['range_m3'][1]),
             float(np.mean(predicted_volumes_m3) / observed['range_m3'][0])]
            if observed.get('range_m3') else None
        ),
        'observed_inter_stage_gap_year_min': 200,
    }


def main():
    # 2D sweep: sigma_sd × min_persistence
    # The §3.3 paleoclimate CI gives sd = 0.13 (one-sigma equivalent to the
    # 0.41-0.94 95% CI on regional sigma). The numeric sd values swept here
    # are unchanged from the pre-migration version (they were not rescaled
    # by (1-eps) even before this migration); what changed is that they are
    # now applied directly to the regional-axis sigma series rather than to
    # a site-axis sigma_eff series. Range tested 0.075-0.20.
    # Min persistence captures the band-coordination delay before regime
    # transition; range tested 1-5 years.
    sds = [0.075, 0.10, 0.125, 0.15, 0.20]
    persistences = [1, 2, 3, 5]

    results = {}
    print(f'WB regime-switching simulation (alpha = {ALPHA_LABOR_SCALING}, '
          f'duration = {WB_DURATION}y, n = {N_REPLICATES} replicates)')
    print()
    print(f'{"sigma_sd":>10s} {"persist":>8s} {"f_above":>10s} '
          f'{"vol_mean(m3)":>15s} {"vol_ci_low":>12s} {"vol_ci_high":>12s} '
          f'{"overpred":>10s}')
    print('-' * 95)
    for sd in sds:
        for p in persistences:
            r = simulate_wb_regime_switching(sd, min_persistence=p)
            results[f'sd_{sd:.3f}_persist_{p}'] = r
            print(f'{sd:10.3f} {p:8d} {r["fraction_above_mean"]:10.3f} '
                  f'{r["predicted_volume_m3_mean"]:15,.0f} '
                  f'{r["predicted_volume_m3_ci95"][0]:12,.0f} '
                  f'{r["predicted_volume_m3_ci95"][1]:12,.0f} '
                  f'{r["overpred_factor_mean"]:10.2f}')

    overpreds = [r['overpred_factor_mean'] for r in results.values()]
    print()
    obs = observed_wb_volume()
    rng_txt = (f' [{obs["range_m3"][0]:,.0f}-{obs["range_m3"][1]:,.0f}]'
               if obs.get('range_m3') else '')
    print(f'Observed WB volume: {obs["volume_m3"]:,.0f} m^3{rng_txt} '
          f'({obs["method"]}, {obs["source_file"]}; §5.1)')
    print(f'Regime-switching overprediction factor across the sd x persistence '
          f'sweep: {min(overpreds):.2f}x - {max(overpreds):.2f}x observed. '
          f'On the regional-axis comparison (sigma vs sigma_star_wb, both '
          f'already carrying the ecotone factor), WB spends most simulated '
          f'years above threshold, so regime switching narrows but does not '
          f'close the overprediction gap; see docs/superpowers/plans/'
          f'2026-09-02-canonical-mls-regeneration.md Task 1 for the axis fix '
          f'that produced this shift from the pre-migration site-axis result.')

    out_dir = Path('results/sensitivity')
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'regime_switching_wb.json'
    with open(out_file, 'w') as f:
        json.dump({
            'WB_parameters': {'eps': WB_EPS, 'n_agg': WB_N,
                              'sigma_mean': WB_SIGMA_MEAN, 'duration': WB_DURATION},
            'alpha_labor_scaling': ALPHA_LABOR_SCALING,
            'sweep': results,
        }, f, indent=2)
    print(f'\nWrote {out_file}')


if __name__ == '__main__':
    main()
