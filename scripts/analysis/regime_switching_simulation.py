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
  3. Tracks the fraction of years in the construction regime and
     predicts volume as that fraction times the continuous-equilibrium
     prediction (see VOLUME ACCOUNTING below).

The output answers: under stochastic environmental variability around
the WB-mean sigma, what fraction of the 700-year span is spent in
the aggregator regime, and what cumulative monument volume does the
framework predict?

VOLUME ACCOUNTING (changed 2026-11-17). The continuous-equilibrium
prediction is stock-based: WB equilibrium stock times the Poverty Point
conversion (750,000 m^3 / PP equilibrium stock), about 240,000 m^3 at
n_agg = 8 (Supplemental S10.1). The main text defines that case as building
at a steady rate for as long as conditions stay above threshold, so a site
in the construction regime for a fraction f of the span builds f times the
continuous prediction. Regime switching is therefore evaluated at additive
labor (alpha = 0), separately from the per-event labor-scaling extension
(S17.2), as the main text presents the two extensions.

The previous version computed a flow: the Poverty Point annual rate per
unit of stock (750,000 m^3 / 75 yr / PP stock), scaled by (8/25)^alpha with
alpha = 2 always applied, summed over engaged years of a 700-year run. At
f = 1 that gave about 229,400 m^3, which differs from the 240,000 m^3
baseline only because (8/25)^2 x 700/75 = 0.956 happens to be close to 1.
It combined two extensions and used a different accounting basis from the
headline, so the reported volumes could not be reproduced from the share
of years and the 240,000 m^3 baseline. Grid volumes moved up by 4.6%.

The observed volume and its two-sided range are read from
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
WB_DURATION = 700  # years; assumed, inside the 500 to 825 years that Saunders et al. 2005b allow (pp. 663-664)
N_REPLICATES = 100
RNG_SEED = 42

# Per-event labor scaling exponent. Regime switching is evaluated at
# additive labor (alpha = 0); the labor-scaling extension is S17.2.
ALPHA_LABOR_SCALING = 0.0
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
    # Stock-based continuous-equilibrium prediction for WB (S10.1); the
    # factor (8/25)^alpha is 1 at the default alpha = 0.
    m3_per_Mg_wb = base_m3_per_Mg * (WB_N / N_AGG_REF) ** alpha
    continuous_volume_m3 = Mg_wb_eq * m3_per_Mg_wb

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

        # Volume: share of construction-regime years times the stock-based
        # continuous-equilibrium prediction (see VOLUME ACCOUNTING above).
        cum_vol = f_above * continuous_volume_m3
        predicted_volumes_m3.append(cum_vol)

        # Transitions: count regime flips
        regime = above.astype(int)
        n_transitions = int(np.sum(np.abs(np.diff(regime))))
        transitions_per_century.append(n_transitions / (duration / 100.0))

    return {
        'sigma_star_wb': float(sigma_star_wb),
        'Mg_wb_eq': float(Mg_wb_eq),
        'continuous_volume_m3': float(continuous_volume_m3),
        'alpha_labor_scaling': float(alpha),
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
          f'years above threshold. Volume = share of construction years x '
          f'the stock-based continuous prediction at alpha = 0.')

    out_dir = Path('results/sensitivity')
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'regime_switching_wb.json'
    with open(out_file, 'w') as f:
        json.dump({
            'WB_parameters': {'eps': WB_EPS, 'n_agg': WB_N,
                              'sigma_mean': WB_SIGMA_MEAN, 'duration': WB_DURATION},
            'alpha_labor_scaling': ALPHA_LABOR_SCALING,
            'volume_accounting': ('share of construction-regime years x stock-based '
                                  'continuous-equilibrium prediction (S10.1), additive labor'),
            'sweep': results,
        }, f, indent=2)
    print(f'\nWrote {out_file}')


if __name__ == '__main__':
    main()
