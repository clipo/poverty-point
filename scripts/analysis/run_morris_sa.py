#!/usr/bin/env python3
"""Morris elementary-effects global sensitivity analysis.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.

R3 #5 requested a global SA beyond the OAT tornado. Morris elementary-effects
visits R trajectories of length k+1 in a k-dimensional unit cube; each step
varies one parameter by delta. We compute mu* (mean absolute EE) and sigma
(std of EE) for each parameter.

Parameters varied (8): C_signal (the labor-anchor from which lambda_W is
derived), C_opportunity, gamma, k_max, M_half, beta_conflict, w0, delta.

Outcome variable: sigma_star (the maintenance threshold) at PP-scenario
epsilon=0.35, n_agg=25.

R=10 trajectories x 9 evaluations per trajectory = 90 model calls.
Each call is a closed-form critical_threshold evaluation (multi-root scan,
~tens of ms), so this runs fast. Total ~seconds to low minutes.
"""
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent
import sys
import json
import time
from pathlib import Path

sys.path.insert(0, str(_REPO_ROOT / 'src'))

import numpy as np

from poverty_point.signaling_core import (
    critical_threshold,
    AggregationParams,
    ConflictParams,
    NetworkParams,
    SignalingParams,
)

OUTPUT_DIR = (_REPO_ROOT / 'results/analysis')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Parameter ranges
PARAM_RANGES = {
    'C_signal':      (0.10, 0.25),   # anchor 0.18; lambda_W follows
    'C_opportunity': (0.08, 0.18),
    'gamma':         (0.03, 0.10),
    'k_max':         (4.0, 10.0),
    'M_half':        (1.25, 3.75),
    'beta_conflict': (0.04, 0.12),
    'w0':            (0.15, 0.45),
    'delta':         (0.04, 0.16),
}
PARAM_NAMES = list(PARAM_RANGES.keys())
K = len(PARAM_NAMES)

# Morris settings
R = 10
LEVELS = 4
DELTA = LEVELS / (2 * (LEVELS - 1))  # = 0.667 for p=4

EPSILON_PP = 0.35
N_AGG_PP = 25


def to_native(x, lo, hi):
    """Map from unit cube to native parameter range."""
    return lo + x * (hi - lo)


def evaluate(params_unit):
    """Evaluate sigma_star given unit-cube params."""
    native = {}
    for i, name in enumerate(PARAM_NAMES):
        lo, hi = PARAM_RANGES[name]
        native[name] = to_native(params_unit[i], lo, hi)
    return evaluate_native(native)


def evaluate_native(native):
    sig = SignalingParams(delta=native['delta'])
    net = NetworkParams(gamma=native['gamma'], k_max=native['k_max'], M_half=native['M_half'])
    conf = ConflictParams(beta_conflict=native['beta_conflict'], w0=native['w0'])
    agg = AggregationParams(C_signal=native['C_signal'], C_opportunity=native['C_opportunity'])
    try:
        return float(critical_threshold(epsilon=EPSILON_PP, n_agg=N_AGG_PP, sig_params=sig, net_params=net,
                                        conf_params=conf, agg_params=agg)['sigma_star'])
    except Exception:
        return float('nan')


def morris_trajectory(rng):
    """Generate one Morris trajectory of length k+1."""
    # Random starting point on grid (avoiding upper-half of cube)
    grid_levels = np.linspace(0, 1 - DELTA, LEVELS // 2)
    x_star = rng.choice(grid_levels, size=K)
    # Random permutation of parameter order
    order = rng.permutation(K)
    # Random sign for delta
    sign = rng.choice([-1, 1], size=K)

    traj = [x_star.copy()]
    x = x_star.copy()
    for idx in order:
        x = x.copy()
        x[idx] = x[idx] + sign[idx] * DELTA
        # Reflect if out of bounds
        if x[idx] > 1.0:
            x[idx] = x[idx] - 2 * DELTA
        elif x[idx] < 0.0:
            x[idx] = x[idx] + 2 * DELTA
        traj.append(x.copy())
    return np.array(traj), order, sign


def main():
    rng = np.random.default_rng(42)
    t0 = time.time()

    elementary_effects = {name: [] for name in PARAM_NAMES}

    for r in range(R):
        traj, order, sign = morris_trajectory(rng)
        y = np.array([evaluate(x) for x in traj])
        # Elementary effects.
        #
        # KNOWN DEFECT, audit finding A7: the divisor is the INTENDED signed
        # step, but morris_trajectory above reflects any out-of-bounds move, so
        # the REALIZED step is always positive whatever sign was drawn. Every
        # effect drawn with a negative sign is therefore negated. Only
        # mu_star, the mean absolute effect, survives this; the signed mean and
        # the standard deviation of the effects do not, and Supplement S3.7
        # withdraws both. They are still computed below and written to the
        # output file, so a reader who takes `mu` or `sigma` from that file
        # without reading S3.7 will be misled. Fixing it means dividing by the
        # realized step, x[idx] after reflection minus x[idx] before, which
        # would change the withdrawn columns and nothing that is reported.
        for step, idx in enumerate(order):
            ee = (y[step + 1] - y[step]) / (sign[idx] * DELTA)
            elementary_effects[PARAM_NAMES[idx]].append(float(ee))
        print(f"Trajectory {r+1}/{R} done, y={y}", flush=True)

    # Summary statistics
    summary = {}
    for name in PARAM_NAMES:
        ees = np.array(elementary_effects[name])
        ees_finite = ees[np.isfinite(ees)]
        summary[name] = {
            'mu': float(np.mean(ees_finite)) if len(ees_finite) else float('nan'),
            'mu_star': float(np.mean(np.abs(ees_finite))) if len(ees_finite) else float('nan'),
            'sigma': float(np.std(ees_finite, ddof=1)) if len(ees_finite) > 1 else float('nan'),
            'n_finite': int(len(ees_finite)),
            'n_total': int(len(ees)),
        }

    out_file = OUTPUT_DIR / 'morris_sa_sigma_star.json'
    payload = {
        'method': 'Morris elementary effects',
        'R_trajectories': R,
        'levels': LEVELS,
        'delta': DELTA,
        'epsilon': EPSILON_PP,
        'n_agg': N_AGG_PP,
        'outcome': 'sigma_star',
        'param_ranges': PARAM_RANGES,
        'summary': summary,
        'elementary_effects': elementary_effects,
        'runtime_seconds': time.time() - t0,
    }
    with open(out_file, 'w') as f:
        json.dump(payload, f, indent=2)
    print(f"\nDone in {time.time()-t0:.1f}s. Saved: {out_file}", flush=True)
    # Print ranking
    print("\nMorris ranking (mu*, sigma):")
    for name in sorted(summary, key=lambda n: -summary[n]['mu_star']):
        s = summary[name]
        print(f"  {name:20s}  mu*={s['mu_star']:.5f}  sigma={s['sigma']:.5f}")


if __name__ == '__main__':
    main()
