"""Headline analytical thresholds under the canonical MLS form.

Writes results/analysis/canonical_threshold_summary.json. Plans 2 and 3
(figure regeneration, manuscript rewrite) read their numbers from here.

Since the blind-audit remediation (ruling R4) the aggregation cost carries
an exotic-acquisition term, C_total = C_travel + C_opportunity + C_signal
+ C_exotic, with C_exotic anchored to the agent-based model's own spend
(scripts/analysis/exotic_cost_anchor.py). Every threshold below is
computed at the current default, which includes it. The
``c_exotic_ablation`` block reports the same headline quantities with the
term switched off, which is the pre-R4 monument-only cost, and the
``channel_decomposition`` block separates the cost and benefit channels
under both settings.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from poverty_point.signaling_core import (  # noqa: E402
    AggregationParams, ConflictParams, NetworkParams,
    aggregation_cost_components, critical_threshold, equilibrium_state,
    invasion_threshold, critical_adoption_fraction,
)

PP_SIGMA, PP_EPS, N_AGG = 0.64, 0.35, 25
REF_DISTANCE_KM = 100.0
NO_EXOTIC = AggregationParams(C_exotic=0.0)


def headline(agg_params: AggregationParams) -> dict:
    """sigma*, sigma*_site, the invasion band and the cost split at the PP
    reference point (epsilon 0.35, n_agg 25, 100 km)."""
    res = critical_threshold(epsilon=PP_EPS, n_agg=N_AGG,
                             travel_distance=REF_DISTANCE_KM, agg_params=agg_params)
    return {
        'sigma_star': res['sigma_star'],
        'sigma_site_star': res['sigma_site_star'],
        'n_roots': res['n_roots'],
        'invasion_threshold_phi_0.05': invasion_threshold(
            0.05, epsilon=PP_EPS, n_agg=N_AGG,
            travel_distance=REF_DISTANCE_KM, agg_params=agg_params),
        'invasion_threshold_phi_1.0': invasion_threshold(
            1.0, epsilon=PP_EPS, n_agg=N_AGG,
            travel_distance=REF_DISTANCE_KM, agg_params=agg_params),
        'cost_components': aggregation_cost_components(REF_DISTANCE_KM, agg_params),
    }


def channel_decomposition(agg_params: AggregationParams) -> dict:
    """sigma* with one channel removed at a time.

    Cost side: each cost component zeroed in turn, the rest held. Benefit
    side: the war-avoidance channel off (w0 = 0) and the network channel
    off (k_max = 0). Removing a cost lowers sigma*; removing a benefit
    raises it.
    """
    def s(agg=agg_params, net=NetworkParams(), conf=ConflictParams()) -> float:
        return critical_threshold(epsilon=PP_EPS, n_agg=N_AGG,
                                  travel_distance=REF_DISTANCE_KM,
                                  net_params=net, conf_params=conf,
                                  agg_params=agg)['sigma_star']

    base = s()
    from dataclasses import replace
    out = {'sigma_star_full': base, 'cost_channels': {}, 'benefit_channels': {}}
    for field, kwargs in (
        ('C_travel', {'C_travel_per_km': 0.0}),
        ('C_opportunity', {'C_opportunity': 0.0}),
        ('C_exotic', {'C_exotic': 0.0}),
    ):
        v = s(agg=replace(agg_params, **kwargs))
        out['cost_channels'][field] = {'sigma_star_without': v, 'delta': base - v}
    # C_signal is not ablatable: zeroing it would zero lambda_W, which
    # prices the schedule the cost is derived from (see M:298, S:390).
    out['cost_channels']['C_signal'] = {
        'sigma_star_without': None,
        'delta': None,
        'note': 'not ablatable in the canonical form: C_signal fixes lambda_W by '
                'inversion of C_model, so zeroing it removes the schedule it prices',
    }
    for name, net, conf in (
        ('war_avoidance_w0', NetworkParams(), ConflictParams(w0=0.0)),
        ('network_k_max', NetworkParams(k_max=0.0), ConflictParams()),
    ):
        v = s(net=net, conf=conf)
        out['benefit_channels'][name] = {'sigma_star_without': v, 'delta': v - base}
    return out

out = {
    'sigma_star_by_epsilon': {},
    'sigma_site_star_by_epsilon': {},
    'invasion_threshold_by_phi': {},
    'sigma_star_by_C_signal': {},
    'sigma_star_by_n_agg': {},
    'critical_adoption_fraction_by_sigma': {},
}
for eps in (0.0, 0.10, 0.15, 0.25, 0.35, 0.49):
    res = critical_threshold(epsilon=eps, n_agg=N_AGG)
    out['sigma_star_by_epsilon'][str(eps)] = res['sigma_star']
    out['sigma_site_star_by_epsilon'][str(eps)] = res['sigma_site_star']
for phi in (0.05, 0.1, 0.25, 0.5, 0.75, 1.0):
    out['invasion_threshold_by_phi'][str(phi)] = invasion_threshold(phi, epsilon=PP_EPS, n_agg=N_AGG)
for cs in (0.05, 0.10, 0.18, 0.25):
    out['sigma_star_by_C_signal'][str(cs)] = critical_threshold(
        epsilon=PP_EPS, n_agg=N_AGG, agg_params=AggregationParams(C_signal=cs))['sigma_star']
for n in (5, 10, 25, 50, 70, 220, 720, 1450):
    out['sigma_star_by_n_agg'][str(n)] = critical_threshold(epsilon=PP_EPS, n_agg=n)['sigma_star']
for s in (0.45, 0.50, 0.55, 0.60, 0.64):
    out['critical_adoption_fraction_by_sigma'][str(s)] = critical_adoption_fraction(s, epsilon=PP_EPS, n_agg=N_AGG)
out['pp_scenario_equilibrium'] = equilibrium_state(PP_SIGMA, n_bands=N_AGG)
out['pp_scenario'] = {'sigma': PP_SIGMA, 'epsilon': PP_EPS, 'sigma_site': PP_SIGMA * (1 - PP_EPS), 'n_agg': N_AGG}

# ── Ruling R4: the exotic channel's cost, on and off ──────────────────
default_agg = AggregationParams()
out['cost_components'] = aggregation_cost_components(REF_DISTANCE_KM, default_agg)
out['c_exotic_ablation'] = {
    'reference_travel_distance_km': REF_DISTANCE_KM,
    'epsilon': PP_EPS,
    'n_agg': N_AGG,
    'C_exotic': default_agg.C_exotic,
    'source': 'results/analysis/exotic_cost_anchor.json',
    'with_C_exotic': headline(default_agg),
    'without_C_exotic': headline(NO_EXOTIC),
}
out['c_exotic_ablation']['sigma_star_shift'] = (
    out['c_exotic_ablation']['with_C_exotic']['sigma_star']
    - out['c_exotic_ablation']['without_C_exotic']['sigma_star']
)
out['channel_decomposition'] = {
    'with_C_exotic': channel_decomposition(default_agg),
    'without_C_exotic': channel_decomposition(NO_EXOTIC),
}
out['sigma_star_by_epsilon_without_C_exotic'] = {
    str(eps): critical_threshold(epsilon=eps, n_agg=N_AGG,
                                 agg_params=NO_EXOTIC)['sigma_star']
    for eps in (0.0, 0.10, 0.15, 0.25, 0.35, 0.49)
}

path = ROOT / 'results' / 'analysis' / 'canonical_threshold_summary.json'
path.write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
