#!/usr/bin/env python3
"""Figure S01: one-at-a-time sensitivity tornado for the maintenance threshold.

Draws the OAT table computed by scripts/analysis/oat_sensitivity_table.py
(results/sensitivity/oat_sigma_star.json) as a tornado plot. Each bar spans
the two perturbed values of the regional maintenance threshold sigma* around
the PP baseline (epsilon = 0.35, n_agg = 25), and bars are sorted by absolute
swing. Multiplicative parameters are perturbed by +/-50%; epsilon is swept
over [0.10, 0.50] and n_agg over [5, 50], as the table records in its labels.

The previous version of this figure predated the canonical core and was drawn
by an archived script (scripts/figure_generation/_archive/price_equation_
figures.py, fig_08_sensitivity_tornado) from a superseded parameterization
with an elasticity x-axis. This script reads the canonical OAT output and
plots sigma* itself, so the baseline reference line is the published 0.434.

Axis: regional sigma. sigma_site* = sigma*(1 - epsilon) is not drawn.

Input:  results/sensitivity/oat_sigma_star.json
Output: figures/supplemental/figure_S01_sensitivity_tornado.{png,pdf}
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[2]
IN_PATH = ROOT / 'results/sensitivity/oat_sigma_star.json'
OUT_DIR = ROOT / 'figures/supplemental'

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig_style import apply_style, OI  # noqa: E402

apply_style(10)

# Okabe-Ito
C_LOW = OI['blue']   # blue: the low-side perturbation
C_HIGH = OI['vermillion']  # vermillion: the high-side perturbation

# Display labels keyed by the leading token of the OAT "param" string.
LABELS = {
    'C_signal': '$C_{signal}$ (labor anchor)',
    'epsilon': '$\\varepsilon$ (ecotone advantage)',
    'C_opportunity': '$C_{opportunity}$ (opportunity cost)',
    'C_exotic': '$C_{exotic}$ (exotic acquisition cost)',
    'w0': '$w_{0}$ (war-cost scale)',
    'C_travel_per_km': '$C_{travel}$ (travel cost per km)',
    'k_max': '$k_{max}$ (maximum network degree)',
    'gamma': '$\\gamma$ (network buffering)',
    'n_agg': '$n_{agg}$ (aggregation size)',
    'beta_conflict': '$\\beta_{d}$ (deterrence coefficient)',
    'delta_net': '$\\delta_{net}$ (network decay)',
    'delta': '$\\delta$ (signal depreciation)',
    'k_0': '$k_{0}$ (baseline degree)',
    'kappa': '$\\kappa$ (information gain rate)',
    'f_agg': '$f_{agg}$ (aggregation fraction)',
    'M_half': '$M_{half}$ (network half-saturation)',
    'P_base': '$P_{base}$ (baseline conflict probability)',
}


def load_rows():
    with open(IN_PATH) as f:
        data = json.load(f)
    rows = [r for r in data['rows'] if 'error' not in r]
    rows.sort(key=lambda r: r['swing'])  # smallest first: drawn bottom-up
    return data, rows


def make_figure(data, rows):
    base = float(data['baseline_sigma_star'])
    # constrained_layout, not bbox_inches='tight', so the saved canvas is
    # exactly the declared 7 in (2100 px at 300 dpi).
    fig, ax = plt.subplots(figsize=(7.0, 5.2), constrained_layout=True)

    for i, r in enumerate(rows):
        key = r['param'].split(' ')[0]
        for value, color in ((r['low_sigma_star'], C_LOW),
                             (r['high_sigma_star'], C_HIGH)):
            ax.barh(i, value - base, left=base, height=0.62, color=color,
                    edgecolor='white', linewidth=0.4)
        lo = min(r['low_sigma_star'], r['high_sigma_star'])
        hi = max(r['low_sigma_star'], r['high_sigma_star'])
        # Swing annotation on whichever side has more room.
        if (hi - base) >= (base - lo):
            ax.text(hi + 0.004, i, f"{r['swing']:.3f}", va='center', ha='left',
                    fontsize=8)
        else:
            ax.text(lo - 0.004, i, f"{r['swing']:.3f}", va='center', ha='right',
                    fontsize=8)

    ax.axvline(base, color='black', linewidth=1.2, zorder=3)
    ax.text(base, len(rows) - 0.25, f'  baseline $\\sigma^* = {base:.3f}$',
            fontsize=8, va='bottom', ha='left')

    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([LABELS.get(r['param'].split(' ')[0], r['param'])
                        for r in rows], fontsize=9)
    ax.set_xlabel('Regional maintenance threshold $\\sigma^*$', fontsize=10)
    # Extra room below the shortest bar so the legend sits clear of the data.
    ax.set_ylim(-0.7, len(rows) - 0.1)
    # Limits from the data, not pinned: the exotic cost of ruling R4 moved
    # the baseline and the epsilon bar past the old hard-coded 0.57, which
    # clipped the longest bar and pushed its swing label off the canvas. The
    # margin leaves room for a swing annotation on either side.
    ends = [v for r in rows for v in (r['low_sigma_star'], r['high_sigma_star'])]
    margin = 0.05
    ax.set_xlim(min(ends) - margin, max(ends) + margin)
    ax.tick_params(labelsize=9)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    ax.grid(axis='x', color='#E3E3E3', linewidth=0.5)
    ax.set_axisbelow(True)

    ax.legend(handles=[Patch(facecolor=C_LOW, label='low perturbation ($-50\\%$; '
                                                    '$\\varepsilon=0.10$, $n_{agg}=5$)'),
                       Patch(facecolor=C_HIGH, label='high perturbation ($+50\\%$; '
                                                     '$\\varepsilon=0.50$, $n_{agg}=50$)')],
              loc='upper center', bbox_to_anchor=(0.5, -0.11), ncol=1,
              fontsize=8, frameon=False)

    return fig


def main():
    data, rows = load_rows()
    fig = make_figure(data, rows)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    png = OUT_DIR / 'figure_S01_sensitivity_tornado.png'
    pdf = OUT_DIR / 'figure_S01_sensitivity_tornado.pdf'
    fig.savefig(png, dpi=300)
    fig.savefig(pdf)
    print(f"Baseline sigma* = {data['baseline_sigma_star']:.4f} "
          f"(sigma_site* = {data['baseline_sigma_site_star']:.4f})")
    print('Top swings: ' + ', '.join(
        f"{r['param'].split(' ')[0]} {r['swing']:.3f}" for r in rows[::-1][:4]))
    print(f'Saved: {png}')
    print(f'Saved: {pdf}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
