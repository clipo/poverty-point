"""
Extension 4: Near-threshold ablation sweep.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.

lambda_W is no longer a free field that can be zeroed out (it is derived
from the labor anchor C_signal). The ablation = monument stock fixed at
zero (no recruitment beyond k_0, no deterrence): a band that aggregates
but whose group produces no effective monument stock (M_g = 0), so it
gets no partner-availability boost above k_0 and no conflict deterrence.
This is the canonical-core equivalent of "signal-blind": it isolates the
fitness contribution of the accumulated monument stock itself, holding the
within-group signaling schedule (lambda_W, and hence the aggregation cost
C_signal) fixed.

The full (signal-conditional) case computes fitness_advantage at the
equilibrium stock M_g(lambda_W); the no-stock counterfactual computes
aggregation_expected_fitness with M_g forced to 0 minus
independent_expected_fitness. Threshold shift is the difference between
the two roots of the resulting fitness-advantage curves.

Output: results/sensitivity/near_threshold_ablation.json
"""
from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from poverty_point.parameters import SimulationParameters
from poverty_point.signaling_core import (
    _threshold_roots,
    aggregation_expected_fitness,
    critical_threshold,
    fitness_advantage,
    independent_expected_fitness,
)


EPS_PP = 0.35
N_AGG = 25
TRAVEL_DISTANCE = 100.0
SIGMA_RANGE = np.linspace(0.30, 0.65, 15)


def main():
    params = SimulationParameters()
    sig, net, conf, agg = params.signaling, params.network, params.conflict, params.aggregation

    def full_advantage(sigma):
        return fitness_advantage(
            sigma, EPS_PP, N_AGG, TRAVEL_DISTANCE,
            sig_params=sig, net_params=net, conf_params=conf, agg_params=agg)

    def nostock_advantage(sigma):
        W_agg_nostock = aggregation_expected_fitness(
            sigma, EPS_PP, N_AGG, TRAVEL_DISTANCE, 0.0, 1.0,
            sig_params=sig, net_params=net, conf_params=conf, agg_params=agg)
        W_ind = independent_expected_fitness(sigma, net, conf)
        return W_agg_nostock - W_ind

    rows = []
    print(f'{"sigma":>7s} {"full_adv":>12s} {"nostock_adv":>12s} {"diff":>10s}')
    print('-' * 48)
    for sigma in SIGMA_RANGE:
        full = float(full_advantage(sigma))
        nostock = float(nostock_advantage(sigma))
        diff = full - nostock
        rows.append({
            'sigma': float(sigma),
            'full_advantage': full,
            'nostock_advantage': nostock,
            'diff': diff,
        })
        print(f'{sigma:7.3f} {full:12.4f} {nostock:12.4f} {diff:10.4f}')

    sigma_star_full = critical_threshold(
        epsilon=EPS_PP, n_agg=N_AGG,
        sig_params=sig, net_params=net, conf_params=conf, agg_params=agg,
    )['sigma_star']

    roots, vals = _threshold_roots(nostock_advantage, (0.01, 0.99), 201)
    if roots:
        sigma_star_nostock = roots[0]
    elif vals[0] >= 0:
        sigma_star_nostock = 0.0
    else:
        sigma_star_nostock = 1.0
    n_roots_nostock = len(roots)

    shift = sigma_star_full - sigma_star_nostock

    print()
    print(f'Full (signal-conditional) sigma*  = {sigma_star_full:.4f}')
    print(f'No-stock counterfactual sigma*     = {sigma_star_nostock:.4f} (n_roots={n_roots_nostock})')
    print(f'Threshold shift (full - nostock)   = {shift:+.4f}')
    print(f'Sigma values for which the monument-stock counterfactual moves regime classification:')
    for r in rows:
        full_above = r['sigma'] > sigma_star_full
        nostock_above = r['sigma'] > sigma_star_nostock
        if full_above != nostock_above:
            print(f'  sigma = {r["sigma"]:.3f}: full above ({full_above}), nostock above ({nostock_above})')

    out_dir = Path('results/sensitivity')
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'near_threshold_ablation.json'
    with open(out_file, 'w') as f:
        json.dump({
            'epsilon': EPS_PP,
            'n_agg': N_AGG,
            'travel_distance': TRAVEL_DISTANCE,
            'sigma_star_full': float(sigma_star_full),
            'sigma_star_nostock': float(sigma_star_nostock),
            'n_roots_nostock': n_roots_nostock,
            'threshold_shift': float(shift),
            'rows': rows,
        }, f, indent=2)
    print(f'\nWrote {out_file}')


if __name__ == '__main__':
    main()
