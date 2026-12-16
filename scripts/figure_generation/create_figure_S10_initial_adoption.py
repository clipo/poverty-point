#!/usr/bin/env python3
"""
Create the initial-adoption test figure (Supplement Figure S06).

Plots final ABM adoption fraction (mean +/- 1 SD across 5 replicates) against
the initial adoption fraction phi_0, at three regional sigma targets chosen
inside the mean-field bistable band (sigma* = 0.434 to the phi -> 0 invasion
limit 0.604, at epsilon = 0.35, n_agg = 25).

Series are labeled by each cell's REALIZED regional sigma, not by its target:
the shortfall generator undershoots the target by 3 to 4%, which is what
decides whether a cell is above sigma* at all. The mean-field critical
adoption fraction phi* is likewise recomputed at the realized sigma with
critical_adoption_fraction() rather than read from the run's target-based
field, and a cell whose realized sigma falls below sigma* has no phi*: the
aggregator's fitness advantage is negative even at full adoption, so the mean
field predicts decay from every starting fraction. Such cells are annotated as
undefined rather than given a marker.

Data: results/ablation/initial_adoption_experiment.json (produced by
scripts/analysis/run_initial_adoption_experiment.py; Plan 2 Task 8, re-run
after ruling P2-10 with epsilon applied to the aggregation site).

No title (per project figure convention) and no panel letter (single panel);
descriptive detail belongs in the caption. Sans-serif, 7 in wide, 300 dpi,
constrained_layout so the saved canvas is exactly 2100 px.

Output: figures/supplemental/figure_S06_initial_adoption.png + .pdf
"""

import sys
import json
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

from poverty_point.signaling_core import (  # noqa: E402
    critical_adoption_fraction, critical_threshold, fitness_advantage,
)

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from fig_style import apply_style, panel_label, OI, C_AGG, C_IND, light_grid  # noqa: E402

DATA_FILE = PROJECT_ROOT / 'results' / 'ablation' / 'initial_adoption_experiment.json'
OUTPUT_DIR = PROJECT_ROOT / 'figures' / 'supplemental'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Publication formatting
apply_style(10)

# Colorblind-safe (Okabe-Ito) colors, one per sigma series. 0.47 and 0.49
# were added with those sweep targets (Ruling P2-12); without entries here
# both would fall back to the same gray and be indistinguishable. The three
# original series keep their colors.
SIGMA_COLORS = {
    '0.45': OI['blue'],  # blue
    '0.47': OI['sky'],  # sky blue
    '0.49': OI['purple'],  # reddish purple
    '0.5': OI['vermillion'],   # vermillion
    '0.55': OI['green'],  # bluish green
    '0.6': OI['orange'],
    '0.64': OI['black'],
}


def load_data():
    with open(DATA_FILE) as f:
        data = json.load(f)
    return data


def cell_stats(data, skey):
    """Realized regional sigma and the mean-field phi* recomputed there."""
    epsilon = float(data['epsilon'])
    n_agg = int(data['n_agg'])
    realized = float(np.mean([v for lst in data['mean_sigma_regional'][skey].values()
                              for v in lst]))
    # phi* exists only where the aggregator can win at full adoption.
    adv_full = float(fitness_advantage(realized, epsilon=epsilon, n_agg=n_agg,
                                       travel_distance=100.0))
    if adv_full <= 0:
        return realized, None, adv_full
    phi_star = float(critical_adoption_fraction(realized, epsilon=epsilon,
                                                n_agg=n_agg))
    return realized, (None if np.isnan(phi_star) else phi_star), adv_full


def create_figure(data):
    sigma_targets = data['sigma_regional_targets']
    phi0_grid = data['phi0_grid']
    adoption = data['final_adoption_fraction']
    epsilon = float(data['epsilon'])
    n_agg = int(data['n_agg'])
    sigma_star = float(critical_threshold(epsilon=epsilon, n_agg=n_agg)['sigma_star'])

    # constrained_layout, not bbox_inches='tight', so the saved canvas is
    # exactly the declared 7 in (2100 px at 300 dpi).
    fig, ax = plt.subplots(1, 1, figsize=(7.0, 4.9), constrained_layout=True)

    printed = []
    for sigma in sigma_targets:
        skey = str(sigma)
        color = SIGMA_COLORS.get(skey, '#333333')
        realized, phi_star, adv_full = cell_stats(data, skey)

        means, stds = [], []
        for phi0 in phi0_grid:
            vals = adoption[skey].get(str(phi0), [])
            means.append(np.mean(vals) if vals else np.nan)
            stds.append(np.std(vals, ddof=1) if len(vals) > 1 else 0.0)
        means = np.array(means)
        stds = np.array(stds)

        if phi_star is None:
            label = (f'realized $\\sigma$ = {realized:.3f}'
                     f' (below $\\sigma^*$; $\\phi^*$ undefined)')
        else:
            label = (f'realized $\\sigma$ = {realized:.3f}'
                     f' ($\\phi^*$ = {phi_star:.2f})')
        ax.errorbar(phi0_grid, means, yerr=stds, marker='o', markersize=5,
                    color=color, linewidth=1.6, capsize=3, label=label,
                    zorder=3)

        if phi_star is not None:
            ax.axvline(phi_star, color=color, linestyle='--', linewidth=1.2,
                       alpha=0.8, zorder=1)
            ax.annotate(f'$\\phi^*$ = {phi_star:.2f}', xy=(phi_star, 0.06),
                        xytext=(-3, 0), textcoords='offset points',
                        fontsize=9, color=color, ha='right', va='bottom',
                        rotation=90)
        printed.append((sigma, realized, phi_star, adv_full, means, stds))

    # Parity reference. Labelled so it is not an unexplained line on the panel.
    ax.axhline(0.5, color=OI['gray'], linestyle=':', linewidth=0.9, zorder=0,
               label='parity (half the bands aggregating)')
    ax.set_xlabel('Initial adoption fraction $\\phi_0$')
    ax.set_ylabel('Final adoption fraction after 200 years')
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_xlim(0.0, 1.02)
    # Below the axes: inside the panel the six-entry key covered part of
    # one series wherever it was placed.
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.14), ncol=2,
              fontsize=8, frameon=False)

    print(f"sigma* = {sigma_star:.4f} (epsilon {epsilon}, n_agg {n_agg}); "
          f"epsilon_applied = {data.get('epsilon_applied')}")
    for sigma, realized, phi_star, adv_full, means, stds in printed:
        ps = 'undefined' if phi_star is None else f'{phi_star:.3f}'
        print(f"  target {sigma}: realized {realized:.4f}, phi* {ps} "
              f"(advantage at full adoption {adv_full:+.5f})")
        print("     final adoption by phi0: " + ", ".join(
            f"{p}: {m:.3f}+-{s:.3f}" for p, m, s in zip(data['phi0_grid'], means, stds)))
        print(f"     range across phi0 = {np.nanmax(means) - np.nanmin(means):.3f}, "
              f"max replicate SD = {np.nanmax(stds):.3f}")
    return fig


def main():
    if not DATA_FILE.exists():
        print(f"ERROR: {DATA_FILE} not found. Run "
              f"scripts/analysis/run_initial_adoption_experiment.py first.")
        sys.exit(1)

    print("Initial-adoption test (Supplement Figure S06)")
    data = load_data()
    fig = create_figure(data)

    output_png = OUTPUT_DIR / 'figure_S06_initial_adoption.png'
    output_pdf = OUTPUT_DIR / 'figure_S06_initial_adoption.pdf'

    fig.savefig(output_png, dpi=300, facecolor='white')
    fig.savefig(output_pdf, facecolor='white')

    print(f"  PNG: {output_png}")
    print(f"  PDF: {output_pdf}")

    plt.close(fig)


if __name__ == '__main__':
    main()
