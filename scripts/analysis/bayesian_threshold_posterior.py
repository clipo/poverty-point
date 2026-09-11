"""
Bayesian posterior over (sigma, sigma_star) at Poverty Point.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.

sigma_star from parameters.critical_threshold() is on the regional axis, so
the threshold comparison is sigma > sigma_star (regional); the site-axis
quantities sigma_site = sigma*(1-eps) and sigma_site_star = sigma_star*(1-eps)
are reported alongside, identical in above/below classification.

Reproduces the §4.5 posterior-predictive check under two prior choices:
  (i)  Original manuscript prior: T ~ U[6,18], m ~ U[0.30, 0.60],
       five PP zone weights ~ U(rubric_value ± 0.20). This prior is
       informative on epsilon: it centers on the qualitative rubric's
       0.49 value with a +/- 0.10 (max) range in epsilon space.
  (ii) Flat-epsilon prior: T ~ U[6,18], m ~ U[0.30, 0.60],
       epsilon ~ U[0.10, 0.50]. This treats the GIS-vs-qualitative
       disagreement (Saucier-categorical 0.22; EPA-L4 0.33; rubric
       0.49; phenology 0.50) as expressing genuine uncertainty over
       the operative epsilon and uses a uniform prior over the
       plausible range.

Outputs to results/bayesian/threshold_posterior.json with key summary
statistics for both priors, plus the prior-sensitivity comparison.
"""
from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from poverty_point.parameters import (SimulationParameters, critical_threshold,
                                      calculate_sigma_from_shortfall)


# sigma* is evaluated on a 61-point epsilon grid and interpolated (see
# threshold_grid), so 40,000 draws per prior cost about a second. This matches
# the draw count the blind audit used when reproducing the posteriors.
N_SAMPLES = 40000
RNG_SEED = 42
N_AGG = 25

# Rubric weights for the five PP zones (Table 1, AA §4.5)
PP_RUBRIC = np.array([1.0, 1.0, 1.0, 1.0, 0.5])
H_MAX = np.log(5)  # max Shannon entropy with 5 zones


def shannon_eps(weights: np.ndarray) -> float:
    """Compute epsilon from zone weights (Shannon entropy, 0.5 scaling)."""
    w = np.maximum(weights, 0.0)
    if w.sum() <= 0:
        return 0.0
    p = w / w.sum()
    p = p[p > 0]
    H = float(-np.sum(p * np.log(p)))
    return (H / H_MAX) * 0.5


def sigma_from_T_m(T: float, m: float) -> float:
    """Canonical sigma = m * sqrt(20 / T), the manuscript's §3.3 operationalization.

    Blind-audit finding A3: this function used to return ``m * sqrt(2.0)``,
    which discards the drawn T and pins the recurrence interval at 10 years
    regardless of the U[6, 18] prior §6.2 says it draws from. Every posterior
    the script produced therefore propagated uncertainty in the shortfall
    magnitude and the ecotone advantage but none in the recurrence interval,
    and the error ran in the direction that inflates support for the
    threshold-crossing claim. It now calls the single source of truth in
    parameters.py, which is the same prior joint_parameter_uncertainty.py has
    always implemented correctly.
    """
    return calculate_sigma_from_shortfall(frequency=T, magnitude=m)


_GRID_CACHE: dict = {}


def threshold_grid(n_agg: int, params, n_points: int = 61,
                   eps_lo: float = 0.0, eps_hi: float = 0.60):
    """Interpolation grid for sigma*(epsilon) at fixed n_agg.

    sigma* is a smooth monotone function of epsilon at fixed n_agg and each
    exact evaluation costs a multi-root scan, so the posterior is pushed
    through a 61-point grid with linear interpolation. This is what makes
    40,000 draws per prior affordable. The grid's worst-case interpolation
    error against exact evaluation is measured and reported.
    """
    key = (n_agg, n_points, eps_lo, eps_hi, id(params))
    if key in _GRID_CACHE:
        return _GRID_CACHE[key]
    eps_grid = np.linspace(eps_lo, eps_hi, n_points)
    ss_grid = np.array([critical_threshold(float(e), n_agg, params) for e in eps_grid])
    # Worst-case interpolation error, measured at the grid midpoints.
    mids = 0.5 * (eps_grid[:-1] + eps_grid[1:])
    exact = np.array([critical_threshold(float(e), n_agg, params) for e in mids])
    err = float(np.max(np.abs(np.interp(mids, eps_grid, ss_grid) - exact)))
    _GRID_CACHE[key] = (eps_grid, ss_grid, err)
    return _GRID_CACHE[key]


def draw_prior(prior_label: str, rng: np.random.Generator, n: int,
               sample_T: bool = True):
    """Draw n (sigma, epsilon) pairs from one of the three priors.

    sample_T=False reproduces the pre-remediation behaviour, in which T was
    drawn and then discarded so that sigma collapsed to m * sqrt(2), i.e. a
    recurrence interval pinned at 10 years (audit A3).
    """
    T = rng.uniform(6.0, 18.0, size=n)
    m = rng.uniform(0.30, 0.60, size=n)
    if sample_T:
        sigma = np.clip(m * np.sqrt(20.0 / T), 0.0, 1.0)
    else:
        sigma = np.clip(m * np.sqrt(2.0), 0.0, 1.0)

    if prior_label == "rubric":
        w = np.clip(PP_RUBRIC[None, :] + rng.uniform(-0.20, 0.20, size=(n, 5)), 0.0, None)
        p = w / w.sum(axis=1, keepdims=True)
        with np.errstate(divide='ignore', invalid='ignore'):
            terms = np.where(p > 0, -p * np.log(np.where(p > 0, p, 1.0)), 0.0)
        eps = terms.sum(axis=1) / H_MAX * 0.5
    elif prior_label == "flat":
        eps = rng.uniform(0.10, 0.50, size=n)
    elif prior_label == "gis_mixture":
        estimates = np.array([0.22, 0.33, 0.49, 0.50])
        base = rng.choice(estimates, size=n)
        eps = np.clip(base + rng.uniform(-0.05, 0.05, size=n), 0.05, 0.55)
    else:
        raise ValueError(f"Unknown prior: {prior_label}")
    return sigma, eps, T, m


def _summary(x):
    return {
        "mean": float(np.mean(x)),
        "median": float(np.median(x)),
        "ci95": [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))],
    }


def run_posterior(prior_label: str, rng: np.random.Generator,
                  n: int = N_SAMPLES, params=None,
                  n_agg: int = N_AGG, sample_T: bool = True):
    """Sample n times from the prior, push through the model, return posterior."""
    if params is None:
        params = SimulationParameters()

    eps_grid, ss_grid, interp_err = threshold_grid(n_agg, params)
    sigmas, epsilons, T, m = draw_prior(prior_label, rng, n, sample_T=sample_T)
    sigma_stars = np.interp(epsilons, eps_grid, ss_grid)   # regional axis
    sigma_sites = sigmas * (1.0 - epsilons)
    sigma_site_stars = sigma_stars * (1.0 - epsilons)

    gap_regional = sigmas - sigma_stars
    gap_site = sigma_sites - sigma_site_stars
    return {
        "prior": prior_label,
        "n_samples": n,
        "recurrence_interval_sampled": bool(sample_T),
        "sigma_operationalization": ("sigma = m * sqrt(20 / T), T ~ U[6, 18], m ~ U[0.30, 0.60]"
                                     if sample_T else
                                     "sigma = m * sqrt(2), T drawn and discarded (pre-A3 behaviour)"),
        "threshold_grid": {"n_points": int(len(eps_grid)),
                           "epsilon_range": [float(eps_grid[0]), float(eps_grid[-1])],
                           "max_interpolation_error": interp_err},
        "T": _summary(T),
        "m": _summary(m),
        "epsilon": _summary(epsilons),
        "sigma": _summary(sigmas),
        "sigma_site": _summary(sigma_sites),
        "sigma_star": _summary(sigma_stars),
        "sigma_site_star": _summary(sigma_site_stars),
        "P_above_threshold": float(np.mean(sigmas > sigma_stars)),
        "gap_regional": {"mean": float(gap_regional.mean()),
                         "ci95": [float(np.percentile(gap_regional, 2.5)),
                                  float(np.percentile(gap_regional, 97.5))]},
        "gap_site": {"mean": float(gap_site.mean()),
                     "ci95": [float(np.percentile(gap_site, 2.5)),
                              float(np.percentile(gap_site, 97.5))]},
    }


def main():
    params = SimulationParameters()
    priors = ["rubric", "flat", "gis_mixture"]

    out = {
        "generated_by": "scripts/analysis/bayesian_threshold_posterior.py",
        "audit_finding_addressed": "A3",
        "n_agg": N_AGG,
        "rng_seed": RNG_SEED,
        "n_samples": N_SAMPLES,
        "note_on_published_values": (
            "§6.2 publishes P(sigma > sigma*) of 1.00 (rubric), 0.91 (flat) and 0.95 "
            "(GIS mixture). Two separate corrections move those numbers. First, this "
            "script pinned the recurrence interval at 10 years (audit A3); the T_fixed "
            "entries here isolate that effect. Second, the published values were computed "
            "against the pre-canonical threshold, where sigma*(epsilon = 0.49) was about "
            "0.39; the canonical core gives 0.443, which lowers every posterior further. "
            "The T_fixed entries in this file therefore do not reproduce 1.00 / 0.91 / "
            "0.95 exactly, and the difference between the published values and the "
            "T_fixed entries is the core migration, not the A3 fix."),
        "priors": {
            "T": "U[6, 18] years (recurrence interval, §6.2)",
            "m": "U[0.30, 0.60] (shortfall magnitude)",
            "rubric": "five PP zone weights ~ U(rubric value +/- 0.20), epsilon by Shannon rubric",
            "flat": "epsilon ~ U[0.10, 0.50]",
            "gis_mixture": "epsilon ~ one of {0.22, 0.33, 0.49, 0.50} +/- U[-0.05, 0.05]",
        },
    }
    for label in priors:
        seed = RNG_SEED + priors.index(label)
        out[label] = run_posterior(label, np.random.default_rng(seed),
                                   params=params, sample_T=True)
        out[label + "_T_fixed"] = run_posterior(
            label, np.random.default_rng(seed), params=params, sample_T=False)

    print(f'{"Prior":14s} {"eps_mean":>9s} {"P(s>s*) T sampled":>19s} '
          f'{"P(s>s*) T fixed":>17s} {"change":>9s}')
    print('-' * 74)
    for label in priors:
        a = out[label]["P_above_threshold"]
        b = out[label + "_T_fixed"]["P_above_threshold"]
        print(f'{label:14s} {out[label]["epsilon"]["mean"]:9.3f} '
              f'{a:19.3f} {b:17.3f} {a - b:+9.3f}')

    print()
    print(f'{"Prior":14s} {"gap 95% CI, T sampled":>28s} {"gap 95% CI, T fixed":>28s}')
    print('-' * 74)
    for label in priors:
        a = out[label]["gap_regional"]["ci95"]
        b = out[label + "_T_fixed"]["gap_regional"]["ci95"]
        print(f'{label:14s} '
              f'{"[%+.3f, %+.3f]" % (a[0], a[1]):>28s} '
              f'{"[%+.3f, %+.3f]" % (b[0], b[1]):>28s}')

    print()
    print('Audit A3. The T-fixed column reproduces what the script used to')
    print('compute: T was drawn from U[6, 18] and then discarded, pinning the')
    print('recurrence interval at 10 years. Sampling T as §6.2 states lowers')
    print('every posterior, and the rubric-prior gap interval crosses zero.')
    print(f'Sigma* interpolation error on the {out["rubric"]["threshold_grid"]["n_points"]}-point grid: '
          f'{out["rubric"]["threshold_grid"]["max_interpolation_error"]:.2e}')

    out_dir = Path('results/bayesian')
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'threshold_posterior.json'
    with open(out_file, 'w') as f:
        json.dump(out, f, indent=2)
    print(f'\nWrote {out_file}')


if __name__ == '__main__':
    main()
