"""Joint parameter uncertainty propagation matching §6.2 priors exactly.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.

§6.2 rubric prior:
- T ~ U[6, 18] years
- m ~ U[0.30, 0.60]
- ε rubric: uniform ±0.2 on each of 5 PP zone weights, central 0.49

Then add joint propagation over 5 σ*-defining parameters (each ±50% of its
default, except C_signal which uses the Table S2 range [0.10, 0.25]
directly). lambda_W is no longer a free parameter in the canonical core: it
is derived from C_signal by inverting the equilibrium cost model
(signaling_core.lambda_W_for), so the sampling dimension that used to vary
lambda_W directly now varies C_signal instead.

All threshold comparisons use the regional sigma axis (sigma vs sigma_star);
the site axis (sigma_site = sigma*(1-eps) vs sigma_site_star) is reported
alongside for Figure S02, which plots the site-axis gap.

Every run also writes results/bayesian/joint_parameter_uncertainty_samples.json
(added 2026-09-02 per team-lead ruling): the per-sample arrays underlying
this script's summary statistics (sigma, epsilon, sigma_site, sigma_star,
sigma_site_star, gap_regional, gap_site, above, the five sampled parameter
values, seed, N, git_head), one entry per successfully-evaluated joint-MC
draw (same filter as the summary JSON: samples where critical_threshold
raised are dropped from both). create_figure_S02_joint_mc_diagnostic.py
reads this samples file directly and does not run its own MC.
"""
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent
import subprocess
import sys, os
sys.path.insert(0, str(_REPO_ROOT / 'src'))
import numpy as np
from poverty_point.signaling_core import (
    SignalingParams, NetworkParams, AggregationParams, ConflictParams,
    critical_threshold,
)

ROOT = str(_REPO_ROOT)


def _git_head():
    try:
        return subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return 'unknown'

# §6.2 rubric prior on σ (via T × m)
def sample_sigma(rng, n):
    T = rng.uniform(6, 18, n)
    m = rng.uniform(0.30, 0.60, n)
    sigma = m * np.sqrt(20.0 / T)
    return np.clip(sigma, 0.01, 0.99)

# §6.2 rubric prior on ε: uniform ±0.2 on each of 5 zone weights, central rubric values for PP
# PP weights from Table 2: (1.0, 1.0, 1.0, 1.0, 0.5)
def sample_epsilon(rng, n):
    pp_weights = np.array([1.0, 1.0, 1.0, 1.0, 0.5])
    eps = []
    for _ in range(n):
        w = pp_weights + rng.uniform(-0.2, 0.2, 5)
        w = np.clip(w, 0.01, 1.0)
        # Shannon entropy / ln(5), scaled by 0.5 (rubric formula)
        p = w / w.sum()
        H = -np.sum(p * np.log(p))
        eps_val = (H / np.log(5)) * 0.5
        eps.append(eps_val)
    return np.array(eps)

defaults = {'C_signal': 0.18, 'C_opportunity': 0.12,
            'k_max': 6.0, 'M_half': 2.5, 'gamma': 0.05}
prior_bounds = {k: (v * 0.5, v * 1.5) for k, v in defaults.items()}
# Table S2 range for the labor anchor, replacing the ad hoc ±50% band and
# the separate (now removed) lambda_W sampling dimension.
prior_bounds['C_signal'] = (0.10, 0.25)

N = 1000
rng = np.random.default_rng(42)
samples_sigma = sample_sigma(rng, N)
samples_eps = sample_epsilon(rng, N)
sample_params = {k: rng.uniform(*prior_bounds[k], N) for k in defaults}

# Baseline: σ + ε rubric, parameters fixed (regional axis)
above_baseline = []
for i in range(N):
    try:
        result = critical_threshold(epsilon=float(samples_eps[i]), n_agg=25,
                                    sig_params=SignalingParams(), net_params=NetworkParams(),
                                    conf_params=ConflictParams(), agg_params=AggregationParams())
        above_baseline.append(samples_sigma[i] > result['sigma_star'])
    except Exception:
        continue
P_baseline = np.mean(above_baseline)
print(f'Baseline P(σ > σ*) [σ + ε rubric, parameters fixed]: {P_baseline:.3f}')
print(f'  (§6.2 reports 0.36 for rubric prior — should match within Monte Carlo noise)')

# Joint: σ + ε + 5 parameters
results_sigma, results_sigma_star = [], []
results_sigma_site, results_sigma_site_star = [], []
results_epsilon = []
results_params = {k: [] for k in defaults}
above_joint = []
for i in range(N):
    sp = SignalingParams()
    np_ = NetworkParams(gamma=float(sample_params['gamma'][i]),
                        k_max=float(sample_params['k_max'][i]),
                        M_half=float(sample_params['M_half'][i]))
    cp = ConflictParams()
    ap = AggregationParams(C_signal=float(sample_params['C_signal'][i]),
                           C_opportunity=float(sample_params['C_opportunity'][i]))
    try:
        eps = float(samples_eps[i])
        result = critical_threshold(epsilon=eps, n_agg=25,
                                    sig_params=sp, net_params=np_,
                                    conf_params=cp, agg_params=ap)
        sigma_star = result['sigma_star']
    except Exception:
        continue
    sigma = float(samples_sigma[i])
    sigma_site = sigma * (1.0 - eps)
    sigma_site_star = sigma_star * (1.0 - eps)
    above = sigma > sigma_star            # identical to sigma_site > sigma_site_star
    results_sigma.append(sigma)
    results_sigma_star.append(sigma_star)
    results_sigma_site.append(sigma_site)
    results_sigma_site_star.append(sigma_site_star)
    results_epsilon.append(eps)
    for k in defaults:
        results_params[k].append(float(sample_params[k][i]))
    above_joint.append(above)

P_joint = np.mean(above_joint)
results_sigma = np.array(results_sigma)
results_sigma_star = np.array(results_sigma_star)
results_sigma_site = np.array(results_sigma_site)
results_sigma_site_star = np.array(results_sigma_site_star)
gap_regional = results_sigma - results_sigma_star
gap_site = results_sigma_site - results_sigma_site_star

print(f'\nJoint P(σ > σ*) [σ + ε + 5 model parameters, regional axis]: {P_joint:.3f}')
print(f'\nPosterior σ* under joint uncertainty (regional axis):')
print(f'  mean={results_sigma_star.mean():.3f}, 95% CI=[{np.percentile(results_sigma_star,2.5):.3f}, {np.percentile(results_sigma_star,97.5):.3f}]')
print(f'\nPosterior σ:')
print(f'  mean={results_sigma.mean():.3f}, 95% CI=[{np.percentile(results_sigma,2.5):.3f}, {np.percentile(results_sigma,97.5):.3f}]')
print(f'\nPosterior on σ - σ* (regional-axis gap):')
print(f'  mean={gap_regional.mean():+.3f}, 95% CI=[{np.percentile(gap_regional,2.5):+.3f}, {np.percentile(gap_regional,97.5):+.3f}]')
print(f'  P(σ - σ* > 0) = {(gap_regional > 0).mean():.3f}')
print(f'\nPosterior on σ_site - σ_site* (site-axis gap; Figure S02 plots this):')
print(f'  mean={gap_site.mean():+.3f}, 95% CI=[{np.percentile(gap_site,2.5):+.3f}, {np.percentile(gap_site,97.5):+.3f}]')
print(f'  P(σ_site - σ_site* > 0) = {(gap_site > 0).mean():.3f}')

# Save
import json
out = {
    'N': int(len(results_sigma_star)),
    'priors_match_section_6_2_rubric': True,
    'P_baseline_sigma_epsilon_only': float(P_baseline),
    'P_joint_with_5_parameters': float(P_joint),
    'posterior_sigma': {'mean': float(results_sigma.mean()), 'q025': float(np.percentile(results_sigma,2.5)), 'q975': float(np.percentile(results_sigma,97.5))},
    'posterior_sigma_star': {'mean': float(results_sigma_star.mean()), 'q025': float(np.percentile(results_sigma_star,2.5)), 'q975': float(np.percentile(results_sigma_star,97.5))},
    'posterior_sigma_site': {'mean': float(results_sigma_site.mean()), 'q025': float(np.percentile(results_sigma_site,2.5)), 'q975': float(np.percentile(results_sigma_site,97.5))},
    'posterior_sigma_site_star': {'mean': float(results_sigma_site_star.mean()), 'q025': float(np.percentile(results_sigma_site_star,2.5)), 'q975': float(np.percentile(results_sigma_site_star,97.5))},
    'gap_regional_sigma_minus_sigma_star': {'mean': float(gap_regional.mean()), 'q025': float(np.percentile(gap_regional,2.5)), 'q975': float(np.percentile(gap_regional,97.5)), 'p_above': float((gap_regional > 0).mean())},
    'gap_site_sigma_site_minus_sigma_site_star': {'mean': float(gap_site.mean()), 'q025': float(np.percentile(gap_site,2.5)), 'q975': float(np.percentile(gap_site,97.5)), 'p_above': float((gap_site > 0).mean())},
    'parameter_bounds_used': {k: [float(v[0]), float(v[1])] for k, v in prior_bounds.items()},
}
os.makedirs(str(_REPO_ROOT / 'results/bayesian'), exist_ok=True)
with open(str(_REPO_ROOT / 'results/bayesian/joint_parameter_uncertainty.json'), 'w') as f:
    json.dump(out, f, indent=2)
print('\nResults saved.')

# Per-sample arrays (always written; not gated behind a flag) so
# create_figure_S02_joint_mc_diagnostic.py can plot the site-axis scatter
# and gap histogram without running its own MC.
above_arr = np.array(above_joint, dtype=bool)
samples_out = {
    'core': 'canonical-2026-09',
    'git_head': _git_head(),
    'seed': 42,
    'N': int(len(results_sigma_star)),
    'sigma': results_sigma.tolist(),
    'epsilon': [float(e) for e in results_epsilon],
    'sigma_site': results_sigma_site.tolist(),
    'sigma_star': results_sigma_star.tolist(),
    'sigma_site_star': results_sigma_site_star.tolist(),
    'gap_regional': gap_regional.tolist(),
    'gap_site': gap_site.tolist(),
    'above': above_arr.tolist(),
    'params': results_params,
    'parameter_bounds_used': {k: [float(v[0]), float(v[1])] for k, v in prior_bounds.items()},
}
samples_path = str(_REPO_ROOT / 'results/bayesian/joint_parameter_uncertainty_samples.json')
with open(samples_path, 'w') as f:
    json.dump(samples_out, f, indent=2)
print(f'Per-sample arrays saved to {samples_path}')
