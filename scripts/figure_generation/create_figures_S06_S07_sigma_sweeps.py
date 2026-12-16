#!/usr/bin/env python3
"""Supplemental Figures S09 and S10 (file stems S06 and S07): threshold sweeps.

Two single-panel figures, both on the regional sigma axis and both computed
from the canonical core at Poverty Point parameters (epsilon = 0.35, default
cost, network, and conflict parameters):

  figure_S08_sigma_vs_aggregation  (Supplement Figure S08)
      sigma* as a function of attending aggregation size n_agg.
  figure_S09_sigma_vs_cost         (Supplement Figure S09)
      sigma* as a function of the labor anchor C_signal, from which lambda_W
      follows by inverting C_model.

Each curve is the root of W_agg(sigma) - W_ind(sigma) located by the core's
critical_threshold(), and the anchor values drawn as markers are checked
against results/analysis/canonical_threshold_summary.json (keys
sigma_star_by_n_agg and sigma_star_by_C_signal), so the figures cannot drift
from the numbers quoted in the captions and in section S3.1.

The file stems are the ones Supplemental.md references; the current
supplement order numbers these figures S09 and S10.

Previous version of this script drew four panels per figure, including
(sigma, n) and (sigma, C_signal) fitness heat maps and multi-epsilon curve
families that the current captions do not describe, plus an unreferenced
fine-phase-space figure. Those are removed here.

Output: figures/supplemental/figure_S08_sigma_vs_aggregation.{png,pdf}
        figures/supplemental/figure_S09_sigma_vs_cost.{png,pdf}
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from poverty_point.signaling_core import (  # noqa: E402
    AggregationParams, critical_threshold,
)

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from fig_style import apply_style, panel_label, OI, C_AGG, C_IND, light_grid  # noqa: E402

OUTPUT_DIR = ROOT / 'figures' / 'supplemental'
SUMMARY_PATH = ROOT / 'results' / 'analysis' / 'canonical_threshold_summary.json'

EPS_PP = 0.35
N_AGG_DEFAULT = 25
C_SIGNAL_DEFAULT = AggregationParams().C_signal

C_CURVE = OI['blue']   # Okabe-Ito blue
C_MARK = OI['vermillion']    # Okabe-Ito vermillion

apply_style(10)


def sigma_star(epsilon=EPS_PP, n_agg=N_AGG_DEFAULT, agg_params=None):
    kwargs = dict(epsilon=float(epsilon), n_agg=int(n_agg))
    if agg_params is not None:
        kwargs['agg_params'] = agg_params
    return float(critical_threshold(**kwargs)['sigma_star'])


def load_summary():
    with open(SUMMARY_PATH) as f:
        return json.load(f)


def check(name, computed, expected, tol=5e-4):
    ok = abs(computed - expected) <= tol
    flag = 'ok' if ok else 'MISMATCH'
    print(f'  {name}: computed {computed:.4f}, manifest {expected:.4f}  [{flag}]')
    return ok


def figure_sigma_vs_n(summary):
    # The axis runs past the 50-band regional population of the simulation to
    # the gathering sizes implied by the Mound A labor requirement with carried
    # fill (70 to 1,450 bands of 25 people, dependents included, for builds of
    # one year to 90 days; results/analysis/mound_a_labor.json, §S23).
    n_vals = np.unique(np.round(np.geomspace(3, 1500, 100)).astype(int))
    stars = np.array([sigma_star(n_agg=int(n)) for n in n_vals])

    print('Figure S08 (sigma* vs n_agg) anchor checks:')
    anchors = {}
    all_ok = True
    for key, expected in summary['sigma_star_by_n_agg'].items():
        n = int(key)
        val = sigma_star(n_agg=n)
        anchors[n] = val
        all_ok &= check(f'n_agg={n}', val, float(expected))

    fig, ax = plt.subplots(figsize=(7.0, 3.8), constrained_layout=True)
    ax.plot(n_vals, stars, '-', color=C_CURVE, linewidth=2.0)
    ax.plot(list(anchors), list(anchors.values()), 'o', color=C_MARK,
            markersize=5, zorder=4)
    for n, v in anchors.items():
        ax.annotate(f'{v:.3f}', xy=(n, v), xytext=(0, 7),
                    textcoords='offset points', ha='center', fontsize=8,
                    color=C_MARK)
    ax.axvspan(70, 1450, color='0.85', alpha=0.6, linewidth=0, zorder=0)
    ax.annotate('gathering sizes implied by\nthe Mound A labor requirement',
                xy=(np.sqrt(70 * 1450), 0.80), xycoords=('data', 'axes fraction'),
                ha='center', fontsize=8, color='0.25')
    ax.axvline(N_AGG_DEFAULT, color='0.45', linestyle=':', linewidth=1.1)
    ax.annotate(f'reference $n_{{agg}} = {N_AGG_DEFAULT}$',
                xy=(N_AGG_DEFAULT * 1.06, 0.06), xycoords=('data', 'axes fraction'),
                fontsize=8, color='0.35')
    ax.set_xlabel('Attending aggregation size $n_{agg}$ (bands)')
    ax.set_ylabel('Regional maintenance threshold $\\sigma^*$')
    ax.set_xscale('log')
    ax.set_xlim(3, 1900)
    ax.set_xticks([5, 10, 25, 50, 70, 220, 720, 1450])
    ax.set_xticklabels(['5', '10', '25', '50', '70', '220', '720', '1,450'])
    ax.minorticks_off()
    light_grid(ax, 'y')
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    return fig, all_ok, stars


def figure_sigma_vs_cost(summary):
    c_vals = np.linspace(0.04, 0.30, 53)
    stars = np.array([sigma_star(agg_params=AggregationParams(C_signal=float(c)))
                      for c in c_vals])

    print('Figure S09 (sigma* vs C_signal) anchor checks:')
    anchors = {}
    all_ok = True
    for key, expected in summary['sigma_star_by_C_signal'].items():
        c = float(key)
        val = sigma_star(agg_params=AggregationParams(C_signal=c))
        anchors[c] = val
        all_ok &= check(f'C_signal={c:.2f}', val, float(expected))

    fig, ax = plt.subplots(figsize=(7.0, 3.8), constrained_layout=True)
    lo, hi = 0.5 * C_SIGNAL_DEFAULT, 1.5 * C_SIGNAL_DEFAULT
    swing = (sigma_star(agg_params=AggregationParams(C_signal=hi))
             - sigma_star(agg_params=AggregationParams(C_signal=lo)))
    ax.axvspan(lo, hi, color='0.93', zorder=0)
    ax.plot(c_vals, stars, '-', color=C_CURVE, linewidth=2.0, zorder=3)
    ax.plot(list(anchors), list(anchors.values()), 'o', color=C_MARK,
            markersize=5, zorder=4)
    for c, v in anchors.items():
        ax.annotate(f'{v:.3f}', xy=(c, v), xytext=(6, -10),
                    textcoords='offset points', ha='left', fontsize=8,
                    color=C_MARK)
    ax.axvline(C_SIGNAL_DEFAULT, color='0.45', linestyle=':', linewidth=1.1,
               zorder=2)
    ax.annotate(f'calibrated $C_{{signal}} = {C_SIGNAL_DEFAULT:.2f}$',
                xy=(C_SIGNAL_DEFAULT + 0.004, 0.06),
                xycoords=('data', 'axes fraction'), fontsize=8, color='0.35')
    ax.annotate(f'$\\pm 50\\%$ of the default:\nswing {abs(swing):.3f}',
                xy=(lo + 0.002, 0.90), xycoords=('data', 'axes fraction'),
                fontsize=8, color='0.35', va='top')
    ax.set_xlabel('Labor anchor $C_{signal}$ (fraction of annual production)')
    ax.set_ylabel('Regional maintenance threshold $\\sigma^*$')
    ax.set_xlim(0.04, 0.30)
    light_grid(ax, 'y')
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    print(f'  swing across +/-50% of the default: {abs(swing):.4f}')
    return fig, all_ok, stars


def main():
    summary = load_summary()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    fig_n, ok_n, stars_n = figure_sigma_vs_n(summary)
    fig_n.savefig(OUTPUT_DIR / 'figure_S08_sigma_vs_aggregation.png', dpi=300)
    fig_n.savefig(OUTPUT_DIR / 'figure_S08_sigma_vs_aggregation.pdf')
    plt.close(fig_n)
    print(f'  curve range n=3..50: {stars_n[0]:.4f} down to {stars_n[-1]:.4f}')
    print('  Saved: figure_S08_sigma_vs_aggregation.{png,pdf} '
          '(Supplement Figure S08)')

    fig_c, ok_c, stars_c = figure_sigma_vs_cost(summary)
    fig_c.savefig(OUTPUT_DIR / 'figure_S09_sigma_vs_cost.png', dpi=300)
    fig_c.savefig(OUTPUT_DIR / 'figure_S09_sigma_vs_cost.pdf')
    plt.close(fig_c)
    print('  Saved: figure_S09_sigma_vs_cost.{png,pdf} (Supplement Figure S09)')

    if not (ok_n and ok_c):
        print('WARNING: at least one anchor disagrees with '
              'canonical_threshold_summary.json')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
