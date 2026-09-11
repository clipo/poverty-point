"""
Extension 5: Test the restructured network-saturation function.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.

lambda_X is a diagnostic in the canonical form (compute_lambda_X /
equilibrium_state): it is evaluated once at the equilibrium stock
M_g(lambda_W) but does not enter the investment schedule or the threshold,
which are priced by lambda_W alone (derived from the labor anchor
C_signal). This test therefore no longer measures a threshold shift from
"the restructured extension"; it documents how much the restructured
(xi_X > 0) term would add to the diagnostic return lambda_X at
equilibrium, holding the threshold-relevant apparatus (lambda_W, hence
sigma_star) fixed across settings of xi_X.

Compares, for xi_X in (0.0, 0.25, 0.5):
  - Equilibrium lambda_X at PP parameters (rises with xi_X; diagnostic only)
  - sigma_star and M_g at PP parameters (eps=0.35, n_agg=25) -- both
    unaffected by xi_X, since neither enters the threshold objective
  - The no-stock counterfactual threshold (monument stock fixed at zero;
    same construction as near_threshold_ablation.py Extension 4) and the
    resulting threshold shift, which is also unaffected by xi_X for the
    same reason.

Output: results/sensitivity/restructured_saturation_test.json
"""
from pathlib import Path
import json
import sys
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from poverty_point.parameters import SimulationParameters
from poverty_point.signaling_core import (
    _threshold_roots,
    aggregation_expected_fitness,
    critical_threshold as full_ct,
    independent_expected_fitness,
)


EPS_PP = 0.35
N_AGG = 25
TRAVEL_DISTANCE = 100.0


def nostock_threshold(net, sig, conf, agg):
    def objective(sigma):
        W_agg_nostock = aggregation_expected_fitness(
            sigma, EPS_PP, N_AGG, TRAVEL_DISTANCE, 0.0, 1.0,
            sig_params=sig, net_params=net, conf_params=conf, agg_params=agg)
        W_ind = independent_expected_fitness(sigma, net, conf)
        return W_agg_nostock - W_ind

    roots, vals = _threshold_roots(objective, (0.01, 0.99), 201)
    if roots:
        return roots[0], len(roots)
    return (0.0 if vals[0] >= 0 else 1.0), 0


def main():
    base_params = SimulationParameters()
    sig, conf, agg = base_params.signaling, base_params.conflict, base_params.aggregation

    print(f'{"xi_X":>6s} {"sigma*":>8s} {"M_g":>8s} {"lambda_X":>10s} '
          f'{"sigma*_nostock":>15s} {"shift":>8s}')
    print('-' * 65)

    rows = []
    for xi in [0.0, 0.25, 0.50]:
        net = replace(base_params.network, xi_X=xi)
        r_full = full_ct(epsilon=EPS_PP, n_agg=N_AGG,
                          sig_params=sig, net_params=net, conf_params=conf, agg_params=agg)
        sigma_star_nostock, n_roots_nostock = nostock_threshold(net, sig, conf, agg)
        shift = r_full['sigma_star'] - sigma_star_nostock

        rows.append({
            'xi_X': xi,
            'sigma_star': r_full['sigma_star'],
            'M_g': r_full['M_g'],
            'lambda_X_at_equilibrium': r_full['lambda_X'],
            'lambda_W': r_full['lambda_W'],
            'sigma_star_nostock': sigma_star_nostock,
            'n_roots_nostock': n_roots_nostock,
            'threshold_shift_abs': float(shift),
            'threshold_shift_pct': float(shift / r_full['sigma_star'] * 100) if r_full['sigma_star'] else float('nan'),
        })
        print(f'{xi:6.2f} {r_full["sigma_star"]:8.4f} {r_full["M_g"]:8.2f} '
              f'{r_full["lambda_X"]:10.4f} {sigma_star_nostock:15.4f} {shift:8.4f}')

    print()
    print('Interpretation:')
    print(f'  lambda_X at equilibrium rises with xi_X: '
          f'{rows[0]["lambda_X_at_equilibrium"]:.4f} (xi_X=0.0) -> '
          f'{rows[2]["lambda_X_at_equilibrium"]:.4f} (xi_X=0.5).')
    print('  sigma_star and the no-stock threshold shift are unchanged across xi_X,')
    print('  because lambda_X does not enter the investment schedule or the')
    print('  threshold objective in the canonical form. The restructured term')
    print('  is therefore a diagnostic extension to the marginal network-')
    print('  cooperation return, not a mechanism that moves sigma*.')

    out_dir = Path('results/sensitivity')
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'restructured_saturation_test.json'
    with open(out_file, 'w') as f:
        json.dump({'rows': rows, 'epsilon': EPS_PP, 'n_agg': N_AGG,
                    'travel_distance': TRAVEL_DISTANCE}, f, indent=2)
    print(f'\nWrote {out_file}')


if __name__ == '__main__':
    main()
