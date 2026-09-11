"""
One-at-a-time (OAT) sensitivity table for the analytical critical threshold.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.
Replaces scripts/sensitivity_analysis.py (deleted 2026-09; superseded per
that script's own docstring).

Computes delta_sigma_star for each model parameter under +/- perturbation
relative to the PP-calibration baseline. sigma_star is on the regional
sigma axis; sigma_site_star = sigma_star * (1 - epsilon) is reported
alongside for the site-axis reader. lambda_W is no longer a free field
(it is derived from the labor anchor C_signal via lambda_W_for), so the
three former ("signaling", "lambda_*") rows are replaced by the four
conflict-layer parameters that were previously untested (w0,
beta_conflict, P_base, kappa) plus the retained C_signal row, now
labeled as the labor anchor from which lambda_W follows.

Since the blind-audit remediation (ruling R4) the aggregation cost
carries an exotic-acquisition term anchored to the agent-based model's
own spend (scripts/analysis/exotic_cost_anchor.py), so C_exotic is swept
here alongside the other cost parameters. Perturbing it does not move
lambda_W, which is derived from C_signal alone.

Output is a numerical table for Supplement Section S3.1 (replacing the
image-only tornado plot).
"""
from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from dataclasses import replace

from poverty_point.parameters import SimulationParameters, critical_threshold

EPS_PP = 0.35
N_AGG = 25


def baseline_sigma_star() -> float:
    return float(critical_threshold(EPS_PP, N_AGG, SimulationParameters()))


def perturb_param(param_group: str, leaf_attr: str, factor: float, eps: float = EPS_PP):
    """Apply a multiplicative factor to a nested-dataclass parameter using replace().

    Returns (sigma_star, sigma_site_star) at the given epsilon.
    """
    p = SimulationParameters()
    sub = getattr(p, param_group)
    base_value = getattr(sub, leaf_attr)
    new_sub = replace(sub, **{leaf_attr: base_value * factor})
    new_p = replace(p, **{param_group: new_sub})
    sigma_star = float(critical_threshold(eps, N_AGG, new_p))
    return sigma_star, sigma_star * (1.0 - eps)


def perturb_eps(eps_value: float):
    sigma_star = float(critical_threshold(eps_value, N_AGG, SimulationParameters()))
    return sigma_star, sigma_star * (1.0 - eps_value)


def perturb_n(n_value: int):
    sigma_star = float(critical_threshold(EPS_PP, n_value, SimulationParameters()))
    return sigma_star, sigma_star * (1.0 - EPS_PP)


def main():
    base = baseline_sigma_star()
    base_site = base * (1.0 - EPS_PP)
    print(f'Baseline sigma* (eps=0.35, n_agg=25) = {base:.4f} '
          f'(sigma_site* = {base_site:.4f})')
    print()

    # Format: name, low_value_descriptor, low_sigma_star, high_value_descriptor, high_sigma_star
    rows = []

    # Parameters with multiplicative perturbations (-50% / +50%)
    mult_params = [
        ("C_signal (labor anchor; lambda_W follows)", ("aggregation", "C_signal")),
        ("C_opportunity (opportunity cost)", ("aggregation", "C_opportunity")),
        ("C_exotic (exotic acquisition cost)", ("aggregation", "C_exotic")),
        ("C_travel_per_km (travel cost)", ("aggregation", "C_travel_per_km")),
        ("delta (monument depreciation)", ("signaling", "delta")),
        ("gamma (network buffering)", ("network", "gamma")),
        ("k_max (max network degree)", ("network", "k_max")),
        ("M_half (network saturation)", ("network", "M_half")),
        ("k_0 (baseline degree)", ("network", "k_0")),
        ("f_agg (aggregation fraction)", ("aggregation", "f_agg")),
        ("delta_net (network decay)", ("aggregation", "delta_net")),
        ("w0 (war-cost scale)", ("conflict", "w0")),
        ("beta_conflict (deterrence coefficient)", ("conflict", "beta_conflict")),
        ("P_base (baseline conflict probability)", ("conflict", "P_base")),
        ("kappa (information gain rate)", ("conflict", "kappa")),
    ]
    for name, path in mult_params:
        try:
            ss_low, sss_low = perturb_param(*path, 0.5)
            ss_high, sss_high = perturb_param(*path, 1.5)
            rows.append({
                "param": name,
                "low_label": "-50%",
                "low_sigma_star": ss_low,
                "low_sigma_site_star": sss_low,
                "high_label": "+50%",
                "high_sigma_star": ss_high,
                "high_sigma_site_star": sss_high,
                "delta_low": ss_low - base,
                "delta_high": ss_high - base,
                "swing": abs(ss_high - ss_low),
            })
        except Exception as exc:
            rows.append({
                "param": name,
                "error": str(exc),
            })

    # Epsilon: 0.10, 0.50
    ss_eps_low, sss_eps_low = perturb_eps(0.10)
    ss_eps_high, sss_eps_high = perturb_eps(0.50)
    rows.append({
        "param": "epsilon (ecotone advantage)",
        "low_label": "0.10",
        "low_sigma_star": ss_eps_low,
        "low_sigma_site_star": sss_eps_low,
        "high_label": "0.50",
        "high_sigma_star": ss_eps_high,
        "high_sigma_site_star": sss_eps_high,
        "delta_low": ss_eps_low - base,
        "delta_high": ss_eps_high - base,
        "swing": abs(ss_eps_high - ss_eps_low),
    })

    # n_agg: 5, 50
    ss_n_low, sss_n_low = perturb_n(5)
    ss_n_high, sss_n_high = perturb_n(50)
    rows.append({
        "param": "n_agg (aggregation size)",
        "low_label": "n=5",
        "low_sigma_star": ss_n_low,
        "low_sigma_site_star": sss_n_low,
        "high_label": "n=50",
        "high_sigma_star": ss_n_high,
        "high_sigma_site_star": sss_n_high,
        "delta_low": ss_n_low - base,
        "delta_high": ss_n_high - base,
        "swing": abs(ss_n_high - ss_n_low),
    })

    # Sort by swing descending
    rows.sort(key=lambda r: -r.get("swing", 0))

    print(f'{"Parameter":42s} {"low->s*":>10s} {"low->s_site*":>13s} '
          f'{"high->s*":>10s} {"high->s_site*":>14s} '
          f'{"d_low":>8s} {"d_high":>8s} {"swing":>8s}')
    print('-' * 130)
    for r in rows:
        if "error" in r:
            print(f'  {r["param"]:40s} ERROR: {r["error"]}')
            continue
        print(f'{r["param"]:42s} '
              f'{r["low_label"]:>3s} {r["low_sigma_star"]:6.4f} '
              f'{r["low_sigma_site_star"]:13.4f} '
              f'{r["high_label"]:>3s} {r["high_sigma_star"]:6.4f} '
              f'{r["high_sigma_site_star"]:14.4f} '
              f'{r["delta_low"]:+8.4f} {r["delta_high"]:+8.4f} '
              f'{r["swing"]:8.4f}')

    out_dir = Path('results/sensitivity')
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / 'oat_sigma_star.json', 'w') as f:
        json.dump({
            "baseline_sigma_star": base,
            "baseline_sigma_site_star": base_site,
            "epsilon_baseline": EPS_PP,
            "n_agg_baseline": N_AGG,
            "rows": rows,
        }, f, indent=2)
    print(f'\nWrote {out_dir / "oat_sigma_star.json"}')


if __name__ == '__main__':
    main()
