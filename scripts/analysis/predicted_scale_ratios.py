"""
Extension 7: Predicted equilibrium monument-scale ratios per LMV site.

For each of the eleven LMV sites in Table 1, compute analytical
equilibrium M_g using site-specific (epsilon, n_agg, sigma) and convert
to predicted earthwork volume via the PP-fit calibration ($M_{g,PP} \to
750{,}000$ m^3). Compare predicted volumes with observed ordinal scale
to test whether the framework's equilibrium prediction tracks the
qualitative LMV magnitude hierarchy when n_agg is allowed to vary
per-site.

Inputs combine three operationalizations of epsilon:
  - Static rubric (Table 1)
  - Phenology peak count (S7.6, Test A)
  - Bayesian midpoint of GIS-mixture estimates (placeholder; would
    use water-route catchment if implemented per priority extension #6)

Per-site n_agg is set from the convergence-model literature (Grooms et
al. 2023; Kidder and Grooms 2024) for Jaketown and PP, with
small-n_agg (5-8) defaults for other sites consistent with footprint
scale.

Output: results/sensitivity/predicted_scale_ratios.json
"""
from pathlib import Path
import json
import sys

import numpy as np
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from poverty_point.parameters import SimulationParameters, critical_threshold
from poverty_point.signaling_core import critical_threshold as full_ct

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_inputs as si


# Per-site inputs come from data/sites/table2_site_inputs.json via
# scripts/analysis/site_inputs.py. Static epsilon is Table 2's published value
# (coastal pair 0.40, not the superseded 0.30; audit A5), the phenology peak
# count is derived from the §S16 access flags, and the ordinal monument-scale
# codes are Table 2's published classes (audit A8).
#
# Per-site regional sigma: Late Archaic PP-period sites at 0.64, Middle Archaic
# sites at 0.56 (§4.5).
SIGMA_REGIONAL = {
    'Poverty Point': 0.64, 'Lower Jackson': 0.56, 'Watson Brake': 0.56,
    'Caney': 0.56, "Frenchman's Bend": 0.56, 'Insley': 0.56,
    'J.W. Copes': 0.64, 'Cowpen Slough': 0.64, 'Jaketown': 0.64,
    'Claiborne': 0.64, 'Cedarland': 0.64,
}

# (name, eps_static, eps_phen_peaks, n_agg, sigma_regional, observed_scale_ordinal,
#  observed_volume_m3, volume_method). The volume comes from
# data/sites/monument_volumes.json under ruling R5 and is None where the site
# is UNVERIFIED; the superseded column in table2_site_inputs.json is not used.
SITES = [
    (name, eps, peaks, n, SIGMA_REGIONAL[name], scale, vol, meth)
    for name, eps, peaks, n, scale, vol, meth in zip(
        si.site_order(), si.epsilon_static(), si.phenology_peak_count(),
        si.n_agg(), si.ordinal_scale(), si.observed_volume_m3(), si.volume_method())
]

EPS_MIN_PHEN = 0.10
EPS_MAX_PHEN = 0.50
PEAK_MAX = 5
M3_PER_MG_PP = None  # computed at runtime from PP equilibrium


def phen_eps(peaks: int) -> float:
    return EPS_MIN_PHEN + (peaks / PEAK_MAX) * (EPS_MAX_PHEN - EPS_MIN_PHEN)


def main():
    params = SimulationParameters()

    # First pass: compute PP equilibrium to set the global m^3-per-M_g calibration
    # Poverty Point's static epsilon from data/sites/table2_site_inputs.json
    # rather than a literal. Numerically identical, epsilon_static() returning
    # Table 2's published 0.49, but the literal was a single-source-of-truth
    # deviation in a script feeding a manifest key (final-branch-review minor
    # 18). M_g is epsilon-independent under the canonical form, so nothing here
    # moves either way.
    pp_eps = si.epsilon_static(['Poverty Point'])[0]
    pp_static = full_ct(epsilon=pp_eps, n_agg=25,
                        sig_params=params.signaling, net_params=params.network,
                        conf_params=params.conflict, agg_params=params.aggregation)
    M_g_PP = pp_static['M_g']
    m3_per_Mg = 750000.0 / M_g_PP
    print(f'Calibration: PP M_g = {M_g_PP:.2f} ↔ 750,000 m^3, '
          f'so {m3_per_Mg:.1f} m^3 per M_g unit')
    print()

    rows = []
    for name, eps_static, peaks, n_agg, sigma, scale, obs_vol, vol_method in SITES:
        eps_phen = phen_eps(peaks)

        # Equilibrium with static eps
        r_static = full_ct(epsilon=eps_static, n_agg=n_agg,
                           sig_params=params.signaling, net_params=params.network,
                           conf_params=params.conflict, agg_params=params.aggregation)
        Mg_static = r_static['M_g']
        ss_static = r_static['sigma_star']

        # Equilibrium with phenology eps
        r_phen = full_ct(epsilon=eps_phen, n_agg=n_agg,
                         sig_params=params.signaling, net_params=params.network,
                         conf_params=params.conflict, agg_params=params.aggregation)
        Mg_phen = r_phen['M_g']
        ss_phen = r_phen['sigma_star']

        pred_vol_static = Mg_static * m3_per_Mg
        pred_vol_phen = Mg_phen * m3_per_Mg

        # Margin = sigma - sigma_star (positive = above threshold)
        margin_static = sigma - ss_static
        margin_phen = sigma - ss_phen

        rows.append({
            'name': name,
            'eps_static': eps_static,
            'eps_phen': eps_phen,
            'phen_peaks': peaks,
            'n_agg': n_agg,
            'sigma_regional': sigma,
            'sigma_star_static': ss_static,
            'sigma_star_phen': ss_phen,
            'margin_static': margin_static,
            'margin_phen': margin_phen,
            'M_g_static': Mg_static,
            'M_g_phen': Mg_phen,
            'predicted_volume_static_m3': pred_vol_static,
            'predicted_volume_phen_m3': pred_vol_phen,
            'observed_scale_ordinal': scale,
            'observed_volume_m3': obs_vol,
            'volume_method': vol_method,
            'log_overpred_static': (np.log10(pred_vol_static / obs_vol)
                                    if obs_vol else np.nan),
            'log_overpred_phen': (np.log10(pred_vol_phen / obs_vol)
                                  if obs_vol else np.nan),
        })

    print(f'{"Site":22s} {"n_agg":>6s} {"eps_st":>7s} {"M_g_st":>7s} '
          f'{"pred_st(m3)":>12s} {"obs_m3":>8s} {"log10(p/o)":>10s} {"scale":>6s}')
    print('-' * 95)
    for r in rows:
        log_str = f'{r["log_overpred_static"]:+.2f}' if not np.isnan(r["log_overpred_static"]) else '  N/A'
        obs = r["observed_volume_m3"]
        obs_str = 'UNVERIF' if obs is None else f'{obs:,.0f}'
        print(f'{r["name"]:22s} {r["n_agg"]:6d} {r["eps_static"]:7.3f} '
              f'{r["M_g_static"]:7.2f} {r["predicted_volume_static_m3"]:12,.0f} '
              f'{obs_str:>8s} {log_str:>10s} {str(r["observed_scale_ordinal"]):>6s}')

    # The ordinal correlation runs over the ten sites with a known
    # monument class (Insley's is unknown). The volume correlation runs over
    # the six with a volume under ruling R5. The five UNVERIFIED sites are
    # dropped and named rather than zero-filled, which would have asserted an
    # absence of earthwork that nobody has observed.
    pred_static = [r['predicted_volume_static_m3'] for r in rows]
    pred_phen = [r['predicted_volume_phen_m3'] for r in rows]
    obs_scale = [r['observed_scale_ordinal'] for r in rows]

    vol_rows = [r for r in rows if r['observed_volume_m3'] is not None]
    dropped = [r['name'] for r in rows if r['observed_volume_m3'] is None]
    v_pred_static = [r['predicted_volume_static_m3'] for r in vol_rows]
    v_pred_phen = [r['predicted_volume_phen_m3'] for r in vol_rows]
    v_obs = [r['observed_volume_m3'] for r in vol_rows]

    rho_pv_os, p_pv_os = si.spearman_known(pred_static, obs_scale)
    rho_pp_os, p_pp_os = si.spearman_known(pred_phen, obs_scale)
    rho_pv_ov, p_pv_ov = spearmanr(v_pred_static, v_obs)
    rho_pp_ov, p_pp_ov = spearmanr(v_pred_phen, v_obs)

    print()
    print('Spearman correlations:')
    print(f'  Pred static volume    vs observed ordinal scale (n = {si.n_known(obs_scale)}): '
          f'rho = {rho_pv_os:+.3f}, p = {p_pv_os:.3f}')
    print(f'  Pred phenology volume vs observed ordinal scale (n = {si.n_known(obs_scale)}): '
          f'rho = {rho_pp_os:+.3f}, p = {p_pp_os:.3f}')
    print(f'  Pred static volume    vs observed m3 (n = {len(vol_rows)}): '
          f'rho = {rho_pv_ov:+.3f}, p = {p_pv_ov:.3f}')
    print(f'  Pred phenology volume vs observed m3 (n = {len(vol_rows)}): '
          f'rho = {rho_pp_ov:+.3f}, p = {p_pp_ov:.3f}')
    print(f'  Volume correlations exclude {len(dropped)} UNVERIFIED site(s): '
          f'{", ".join(dropped)}')
    print('  Ruling R10 withdrew the volume correlation as an empirical claim; '
          'it is computed here for the record only.')

    out_dir = Path('results/sensitivity')
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'predicted_scale_ratios.json'
    with open(out_file, 'w') as f:
        json.dump({
            'sites': rows,
            'PP_calibration_M_g': M_g_PP,
            'PP_calibration_volume_m3': 750000.0,
            'm3_per_M_g_unit': m3_per_Mg,
            **si.provenance_block(),
            'volume_source': {
                'file': 'data/sites/monument_volumes.json',
                'ruling': 'R5 (blind-audit remediation); Task 4 rebuilt these '
                          'from 1 m USGS 3DEP LiDAR and published sources',
                'sites_with_volume': [r['name'] for r in vol_rows],
                'sites_unverified_excluded': dropped,
                'note': 'The five excluded sites have no verified volume. They '
                        'are dropped from the volume correlations rather than '
                        'zero-filled: a zero would assert an absence of '
                        'earthwork that nobody has observed. J.W. Copes and '
                        'Cowpen Slough do carry a real 0.0, which Table 2 also '
                        'records, because their absence of earthwork is an '
                        'observation.',
            },
            'spearman': {
                'pred_static_vs_ordinal': {
                    'rho': float(rho_pv_os), 'p': float(p_pv_os), 'n': si.n_known(obs_scale)},
                'pred_phen_vs_ordinal': {
                    'rho': float(rho_pp_os), 'p': float(p_pp_os), 'n': si.n_known(obs_scale)},
                'pred_static_vs_volume': {
                    'rho': float(rho_pv_ov), 'p': float(p_pv_ov), 'n': len(vol_rows),
                    'withdrawn': True,
                    'why': 'ruling R10 withdrew the predicted-versus-observed '
                           'volume correlation as an empirical claim; retained '
                           'here for the record and not to be cited'},
                'pred_phen_vs_volume': {
                    'rho': float(rho_pp_ov), 'p': float(p_pp_ov), 'n': len(vol_rows),
                    'withdrawn': True,
                    'why': 'as above'},
            },
        }, f, indent=2)
    print(f'\nWrote {out_file}')


if __name__ == '__main__':
    main()
