"""Two distinct statistics for Table 3: rank-partial correlations and marginal
contributions.

Blind-audit finding A1: Table 3's two right columns are headed "Partial rho ...
given n_agg", the §6.6 text explains at length that "the standard statistical
tool for this is partial correlation", and this script computed neither. It
computed the difference of two Spearman correlations, joint minus
n_agg-alone. That difference is a legitimate statistic and §S17.5 labels it
correctly as a marginal contribution, but it is not a partial correlation.

This version computes both and labels both:

  1. Rank-partial Spearman correlation of epsilon against the outcome,
     controlling for n_agg. This is the quantity Table 3's column heading and
     the §6.6 text describe. Computed from the three pairwise Spearman
     coefficients by the standard first-order partial formula, which is the
     rank analogue of a partial Pearson correlation on the ranks.

  2. Marginal contribution: the joint M_g(epsilon, n_agg, alpha) prediction's
     Spearman correlation minus the n_agg-alone Spearman correlation. This is
     the statistic the previous version computed and the one §S17.5 reports.

Both are reported against both outcomes (ordinal monument scale and observed
volume) for each of the three epsilon operationalizations, giving the six cells
Table 3 needs, twice over.

Resolution limit. At n = 10 with one covariate, a Fisher-z interval on a partial
correlation uses a standard error of 1/sqrt(n - 3 - k) with k = 1, so
1/sqrt(7) = 0.378 on the z scale. The resulting 95% intervals are roughly one
unit wide and every one of them contains zero. The design cannot resolve either
statistic in either direction to any useful precision, and the script reports
the intervals so that the manuscript cannot state a ceiling it has not earned.

Input caveat (remediation ruling R5). The per-site n_agg values that both
statistics condition on are unsourced. §S17.5 attributes them to "the
convergence-model literature (Grooms et al. 2023; Kidder and Grooms 2024)", but
no per-site crowd size appears in those sources. They are withdrawn as inputs
under R5 and are retained here only so that the decomposition remains runnable.
Every number this script produces inherits that caveat.

Output: results/sensitivity/partial_correlation_eps_nagg.json
"""
from pathlib import Path
import json
import sys

import numpy as np
from scipy.stats import rankdata, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from poverty_point.parameters import SimulationParameters
from poverty_point.signaling_core import critical_threshold as full_ct

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_inputs as si


ALPHA = 2.0          # per-event labor-scaling exponent (§S17.2)
N_REF = 25           # reference n_agg for the volume conversion (Poverty Point)
PP_VOLUME_M3 = 750000.0
CI_LEVEL = 0.95
Z_CRIT = 1.959963984540054   # two-sided 95%

# Superseded coding, retained only to show what the corrections moved. The
# coastal pair sat at epsilon = 0.30 where Table 2 publishes 0.40 (audit A5),
# and Frenchman's Bend was coded 1 and the coastal pair 1 each where Table 2's
# published classes give 2, 0 and 0 (audit A8).
SUPERSEDED_EPS_STATIC = {'Claiborne': 0.30, 'Cedarland': 0.30}
SUPERSEDED_ORDINAL = {"Frenchman's Bend": 1, 'Claiborne': 1, 'Cedarland': 1}


def partial_spearman(x, y, z):
    """First-order rank-partial correlation of x and y controlling for z.

    Spearman's rho is Pearson's r on the ranks, so the partial rank correlation
    is the first-order partial formula applied to the three pairwise Spearman
    coefficients. Equivalent to correlating the residuals of rank(x) on rank(z)
    with the residuals of rank(y) on rank(z); the script asserts the two agree.
    """
    r_xy = spearmanr(x, y).statistic
    r_xz = spearmanr(x, z).statistic
    r_yz = spearmanr(y, z).statistic
    denom = np.sqrt((1.0 - r_xz ** 2) * (1.0 - r_yz ** 2))
    if denom <= 0:
        return float('nan')
    rho = (r_xy - r_xz * r_yz) / denom
    # Residual cross-check on the ranks.
    rx, ry, rz = rankdata(x), rankdata(y), rankdata(z)
    zc = np.column_stack([np.ones_like(rz, dtype=float), rz.astype(float)])
    ex = rx - zc @ np.linalg.lstsq(zc, rx.astype(float), rcond=None)[0]
    ey = ry - zc @ np.linalg.lstsq(zc, ry.astype(float), rcond=None)[0]
    check = float(np.corrcoef(ex, ey)[0, 1])
    assert abs(check - rho) < 1e-9, f'partial formula {rho} != residual {check}'
    return float(rho)


def fisher_z_interval(rho, n, n_controls=0, level=CI_LEVEL):
    """Fisher-z confidence interval for a (partial) correlation.

    Standard error 1/sqrt(n - 3 - k), where k is the number of controlled
    variables. At n = 11 with k = 1 this is 1/sqrt(7) = 0.378.
    """
    dof = n - 3 - n_controls
    if dof <= 0 or not np.isfinite(rho) or abs(rho) >= 1:
        return [float('nan'), float('nan')], float('nan')
    se = 1.0 / np.sqrt(dof)
    z = np.arctanh(rho)
    lo, hi = np.tanh(z - Z_CRIT * se), np.tanh(z + Z_CRIT * se)
    return [float(lo), float(hi)], float(se)


def joint_predicted_volume(eps_values, n_agg_values, params):
    """Predicted volume per site under the joint M_g(eps, n_agg, alpha) model."""
    pp_res = full_ct(epsilon=eps_values[0], n_agg=n_agg_values[0],
                     sig_params=params.signaling, net_params=params.network,
                     conf_params=params.conflict, agg_params=params.aggregation)
    base_m3_per_Mg = PP_VOLUME_M3 / pp_res['M_g']
    out = []
    for eps, n in zip(eps_values, n_agg_values):
        r = full_ct(epsilon=max(0.05, eps), n_agg=n,
                    sig_params=params.signaling, net_params=params.network,
                    conf_params=params.conflict, agg_params=params.aggregation)
        out.append(r['M_g'] * base_m3_per_Mg * (n / N_REF) ** ALPHA)
    return out


def analyze(label, eps_sets, n_agg, scale, volume, params):
    """Both statistics for every epsilon operationalization in eps_sets.

    The volume outcome runs on the subset of sites that carry a volume under
    ruling R5. Five sites are UNVERIFIED and are dropped rather than
    zero-filled: a zero would assert an absence of earthwork that nobody has
    observed, and it would enter the rank statistics as a real tied-lowest
    value. Every volume cell therefore has a smaller n than its ordinal-scale
    counterpart, and each cell records the n it used.
    """
    n = len(n_agg)
    keep = [v is not None for v in volume]
    known = [v is not None for v in scale]
    def sub(seq):
        return [x for x, k in zip(seq, keep) if k]
    def sub_s(seq):
        return [x for x, k in zip(seq, known) if k]
    scale_kept = sub_s(scale)
    n = len(scale_kept)
    volume_kept = sub(volume)
    n_vol = len(volume_kept)

    rho_n_scale = float(spearmanr(sub_s(n_agg), scale_kept).statistic)
    rho_n_volume = float(spearmanr(sub(n_agg), volume_kept).statistic)

    rows = []
    for eps_label, eps in eps_sets:
        joint = joint_predicted_volume(eps, n_agg, params)
        entry = {'epsilon_operationalization': eps_label, 'epsilon': list(eps)}
        for out_label, outcome in [('ordinal_scale', scale_kept), ('volume', volume_kept)]:
            is_vol = out_label == 'volume'
            eps_o = sub(eps) if is_vol else sub_s(eps)
            n_agg_o = sub(n_agg) if is_vol else sub_s(n_agg)
            joint_o = sub(joint) if is_vol else sub_s(joint)
            n_o = n_vol if is_vol else n

            zero = spearmanr(eps_o, outcome)
            joint_rho = float(spearmanr(joint_o, outcome).statistic)
            n_alone = rho_n_volume if is_vol else rho_n_scale
            prho = partial_spearman(eps_o, outcome, n_agg_o)
            pci, pse = fisher_z_interval(prho, n_o, n_controls=1)
            zci, zse = fisher_z_interval(float(zero.statistic), n_o, n_controls=0)
            entry[out_label] = {
                'zero_order_spearman_eps_vs_outcome': {
                    'rho': float(zero.statistic), 'p': float(zero.pvalue),
                    'fisher_z_ci95': zci, 'fisher_z_se': zse,
                },
                'partial_spearman_eps_vs_outcome_given_n_agg': {
                    'rho': prho, 'fisher_z_ci95': pci, 'fisher_z_se': pse,
                    'n': n_o, 'n_controls': 1,
                    'definition': ('first-order rank-partial correlation; the '
                                   'quantity Table 3 column heading and §6.6 describe'),
                },
                'marginal_contribution_joint_minus_n_agg_alone': {
                    'value': joint_rho - n_alone,
                    'joint_rho': joint_rho,
                    'n_agg_alone_rho': n_alone,
                    'definition': ('Spearman rho of the joint M_g(eps, n_agg, alpha) '
                                   'prediction minus Spearman rho of n_agg alone; the '
                                   'statistic §S17.5 reports'),
                },
            }
        rows.append(entry)

    return {
        'coding': label,
        'n_sites': n,
        'n_sites_with_volume': n_vol,
        'n_agg_alone': {'rho_vs_ordinal_scale': rho_n_scale,
                        'rho_vs_volume': rho_n_volume,
                        'n_ordinal_scale': n, 'n_volume': n_vol},
        'rows': rows,
    }


def print_block(block):
    print(f"\n=== {block['coding']} ===")
    print(f"n_agg alone: rho vs ordinal scale = {block['n_agg_alone']['rho_vs_ordinal_scale']:+.3f}, "
          f"rho vs volume = {block['n_agg_alone']['rho_vs_volume']:+.3f}")
    print()
    print(f"{'epsilon':<14s} {'outcome':<14s} {'zero-order':>11s} "
          f"{'partial|n_agg':>14s} {'partial 95% CI':>22s} {'marginal':>10s}")
    print('-' * 92)
    for row in block['rows']:
        for out_label in ('ordinal_scale', 'volume'):
            c = row[out_label]
            p = c['partial_spearman_eps_vs_outcome_given_n_agg']
            print(f"{row['epsilon_operationalization']:<14s} {out_label:<14s} "
                  f"{c['zero_order_spearman_eps_vs_outcome']['rho']:>+11.3f} "
                  f"{p['rho']:>+14.3f} "
                  f"  [{p['fisher_z_ci95'][0]:+.3f}, {p['fisher_z_ci95'][1]:+.3f}]  "
                  f"{c['marginal_contribution_joint_minus_n_agg_alone']['value']:>+10.3f}")


def main():
    params = SimulationParameters()
    names = si.site_order()

    n_agg = si.n_agg(names)
    volume = si.observed_volume_m3(names)

    published = {
        'scale': si.ordinal_scale(names),
        'eps_sets': [
            ('static', si.epsilon_static(names)),
            ('phenology', si.epsilon_phenology(names)),
            ('water_route', si.epsilon_water_route(names)),
        ],
    }
    superseded = {
        'scale': [SUPERSEDED_ORDINAL.get(nm, s)
                  for nm, s in zip(names, si.ordinal_scale(names))],
        'eps_sets': [
            ('static', [SUPERSEDED_EPS_STATIC.get(nm, e)
                        for nm, e in zip(names, si.epsilon_static(names))]),
            ('phenology', si.epsilon_phenology(names)),
            ('water_route', si.epsilon_water_route(names)),
        ],
    }

    main_block = analyze('Table 2 published coding (coastal eps = 0.40, Table 2 monument classes)',
                         published['eps_sets'], n_agg, published['scale'], volume, params)
    old_block = analyze('Superseded coding (coastal eps = 0.30, pre-A8 ordinal codes)',
                        superseded['eps_sets'], n_agg, superseded['scale'], volume, params)

    print_block(main_block)
    print_block(old_block)

    print()
    print('Reading. The two statistics are not interchangeable. Under the canonical')
    print('core the joint prediction ranks the eleven sites in exactly n_agg order for')
    print('all three epsilon operationalizations, so every marginal contribution is')
    print('exactly zero, where §S17.5 still reports -0.019, +0.015 and +0.029 from the')
    print('pre-canonical parameterization. The rank-partial correlations are not zero;')
    print('the static-versus-scale partial reaches +0.84 under Table 2\'s coding. Every')
    print('partial 95% interval above spans zero except that one, so the design')
    print('resolves almost nothing either way: n = 10 with one covariate for the')
    print('ordinal-scale rows, and n = 6 for the volume rows, five sites having no')
    print('verified volume under ruling R5.')
    print()
    print('CAVEAT (ruling R5): the per-site n_agg values conditioned on here are')
    print('unsourced. Every number above inherits that caveat.')

    out_dir = Path('results/sensitivity')
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'partial_correlation_eps_nagg.json'
    payload = {
        'generated_by': 'scripts/analysis/partial_correlation_eps_nagg.py',
        'audit_findings_addressed': ['A1', 'A5', 'A8'],
        'statistics_reported': {
            'partial_spearman_eps_vs_outcome_given_n_agg':
                'first-order rank-partial Spearman correlation of epsilon against the '
                'outcome, controlling for n_agg. This is what Table 3 column headings and '
                'the §6.6 text describe.',
            'marginal_contribution_joint_minus_n_agg_alone':
                'Spearman rho of the joint M_g(eps, n_agg, alpha) prediction minus Spearman '
                'rho of n_agg alone. This is what §S17.5 reports and what the previous '
                'version of this script computed under the "partial" label.',
        },
        'marginal_contribution_note': (
            'Under the canonical core the joint M_g(eps, n_agg, alpha) prediction ranks '
            'the eleven sites in exactly n_agg order for all three epsilon '
            'operationalizations, so every marginal contribution is exactly zero. '
            '§S17.5 still reports -0.019 (static), +0.015 (phenology) and +0.029 '
            '(water-route) from the pre-canonical parameterization.'),
        'resolution_limit': {
            'n_ordinal_scale': si.n_known(si.ordinal_scale(names)),
            'n_volume': sum(v is not None for v in volume),
            'n_controls': 1,
            'fisher_z_se_ordinal_scale': float(1.0 / np.sqrt(si.n_known(si.ordinal_scale(names)) - 3 - 1)),
            'fisher_z_se_volume': float(
                1.0 / np.sqrt(sum(v is not None for v in volume) - 3 - 1)),
            'note': 'every partial 95% interval in this file contains zero except '
                    'the static-versus-ordinal-scale cell under Table 2\'s coding. '
                    'The volume rows run on six sites, not eleven: under ruling R5 '
                    'five sites have no verified volume and are dropped rather than '
                    'zero-filled, which raises the standard error further.',
        },
        'volume_source': {
            'file': 'data/sites/monument_volumes.json',
            'ruling': 'R5 (blind-audit remediation)',
            'sites_with_volume': [n for n, v in zip(names, volume) if v is not None],
            'sites_unverified_excluded': [n for n, v in zip(names, volume) if v is None],
        },
        'input_caveat_R5': (
            'The per-site n_agg values are unsourced. §S17.5 attributes them to the '
            'convergence-model literature (Grooms et al. 2023; Kidder and Grooms 2024) '
            'but no per-site crowd size appears in those sources. They are withdrawn as '
            'inputs under remediation ruling R5; every statistic in this file conditions '
            'on them and inherits that caveat.'),
        'alpha': ALPHA, 'n_ref': N_REF, 'pp_volume_m3': PP_VOLUME_M3,
        'sites': names,
        'n_agg': n_agg,
        'observed_volume_m3': volume,
        'published_coding': main_block,
        'superseded_coding': old_block,
        **si.provenance_block(),
    }
    with open(out_file, 'w') as f:
        json.dump(payload, f, indent=2)
    print(f'\nWrote {out_file}')


if __name__ == '__main__':
    main()
