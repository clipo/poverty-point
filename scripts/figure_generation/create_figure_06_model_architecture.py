#!/usr/bin/env python3
"""
Create Model Architecture Figure for Poverty Point ABM Manuscript.

This script generates a 6-panel figure summarizing the agent-based model:
- Panel A: Environment Module (4 resource zones, ecotone advantage)
- Panel B: Agents Module (two strategies, band attributes)
- Panel C: Annual Cycle (4-phase flowchart, spanning both columns)
- Panel D: Fitness Functions (W_agg vs W_ind, critical threshold)
- Panel E: Model Outputs and Predictions

Output: figures/manuscript/figure_06_model_architecture.png
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Wedge
from matplotlib.gridspec import GridSpec
import numpy as np

from src.poverty_point.signaling_core import (
    AggregationParams, ConflictParams, NetworkParams, SignalingParams,
    critical_threshold, fitness_advantage, independent_expected_fitness,
)

# Project paths
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUTPUT_DIR = os.path.join(PROJECT_ROOT, 'figures', 'manuscript')
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Colorblind-safe palette.
#
# 'agg' and 'ind' carry the manuscript-wide strategy convention: aggregator
# orange (#D55E00) and independent purple (#5E3C99), the same two hues used
# in Figures 3, 5, 7, 9 and S07. Do not swap them here; the schematic is
# read alongside those panels.
CB_COLORS = {
    'agg': '#D55E00',        # Aggregators (orange)
    'ind': '#5E3C99',        # Independents (purple)
    'green': '#029E73',      # Resources/positive
    'orange': '#DE8F05',     # Costs/stress
    'purple': '#CC78BC',     # Neutral/balance
    'yellow': '#ECE133',     # Highlights
    'gray': '#949494',       # Arrows/neutral
    'black': '#000000',
    'light_gray': '#E5E5E5',
}

# Resource-zone hues, held identical to Figure 4 (create_figure_04_
# ecotone_seasonal.py) so the same four zones read the same way in both
# figures. Panel A tints these with alpha, so the fills are pale versions
# of the Figure 4 line colors rather than new hues.
ZONE_COLORS = {
    'aquatic': '#0072B2',
    'terrestrial': '#009E73',
    'mast': '#D55E00',
    'ecotone': '#E69F00',
}

# Reference one-way travel distance to the gathering, matching the value the
# canonical core and the results manifest use for the cost decomposition.
REFERENCE_TRAVEL_KM = 100.0

# Zone boxes are filled at low alpha so the black labels on top stay legible
# against the saturated Figure 4 hues.
ZONE_FILL_ALPHA = 0.45

# Font settings (sans-serif per CLAUDE.md)
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.size'] = 11
plt.rcParams['axes.titlesize'] = 12
plt.rcParams['axes.labelsize'] = 11


def add_fancy_box(ax, x, y, width, height, text, facecolor='white',
                  edgecolor='black', fontsize=10, text_va='center',
                  boxstyle='round,pad=0.02', alpha=0.9, linewidth=1.5):
    """Add a fancy box with text to an axes."""
    box = FancyBboxPatch((x, y), width, height,
                         boxstyle=boxstyle,
                         facecolor=facecolor,
                         edgecolor=edgecolor,
                         alpha=alpha,
                         linewidth=linewidth,
                         transform=ax.transAxes)
    ax.add_patch(box)

    # Add text
    if text:
        ax.text(x + width/2, y + height/2, text,
                ha='center', va=text_va,
                fontsize=fontsize,
                transform=ax.transAxes,
                wrap=True)


def draw_panel_a_environment(ax):
    """Panel A: Environment Module - 4 resource zones with ecotone advantage."""
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    ax.set_title('A. Environment Module', fontweight='bold', fontsize=12, loc='left')

    # Draw stylized landscape cross-section
    # Aquatic zone (left)
    aquatic = FancyBboxPatch((0.02, 0.55), 0.22, 0.35,
                              boxstyle='round,pad=0.01',
                              facecolor=ZONE_COLORS['aquatic'],
                              edgecolor='black', alpha=ZONE_FILL_ALPHA, linewidth=1)
    ax.add_patch(aquatic)
    ax.text(0.13, 0.72, 'AQUATIC', ha='center', va='center', fontsize=9, fontweight='bold')
    ax.text(0.13, 0.62, 'Fish, waterfowl\nPeak: Summer', ha='center', va='center', fontsize=7)

    # Mast zone (center-left)
    mast = FancyBboxPatch((0.26, 0.55), 0.22, 0.35,
                           boxstyle='round,pad=0.01',
                           facecolor=ZONE_COLORS['mast'],
                           edgecolor='black', alpha=ZONE_FILL_ALPHA, linewidth=1)
    ax.add_patch(mast)
    ax.text(0.37, 0.72, 'MAST', ha='center', va='center', fontsize=9, fontweight='bold')
    ax.text(0.37, 0.62, 'Nuts, acorns\nPeak: Fall', ha='center', va='center', fontsize=7)

    # Terrestrial zone (center-right)
    terr = FancyBboxPatch((0.50, 0.55), 0.22, 0.35,
                           boxstyle='round,pad=0.01',
                           facecolor=ZONE_COLORS['terrestrial'],
                           edgecolor='black', alpha=ZONE_FILL_ALPHA, linewidth=1)
    ax.add_patch(terr)
    ax.text(0.61, 0.72, 'TERRESTRIAL', ha='center', va='center', fontsize=9, fontweight='bold')
    ax.text(0.61, 0.62, 'Deer, game\nPeak: Winter', ha='center', va='center', fontsize=7)

    # Ecotone zone (right, highlighted)
    ecotone = FancyBboxPatch((0.74, 0.55), 0.24, 0.35,
                              boxstyle='round,pad=0.01',
                              facecolor=ZONE_COLORS['ecotone'],
                              edgecolor=CB_COLORS['orange'], alpha=ZONE_FILL_ALPHA, linewidth=2.5)
    ax.add_patch(ecotone)
    ax.text(0.86, 0.75, 'ECOTONE', ha='center', va='center', fontsize=9, fontweight='bold')
    ax.text(0.86, 0.65, 'Multi-zone\naccess', ha='center', va='center', fontsize=7)
    ax.text(0.86, 0.57, '(Poverty Point)', ha='center', va='center', fontsize=7,
            fontstyle='italic', color=CB_COLORS['orange'])

    # Parameter box
    param_box = FancyBboxPatch((0.02, 0.08), 0.55, 0.38,
                                boxstyle='round,pad=0.02',
                                facecolor=CB_COLORS['light_gray'],
                                edgecolor='black', alpha=0.7, linewidth=1)
    ax.add_patch(param_box)
    ax.text(0.05, 0.40, 'Key Parameters:', fontsize=9, fontweight='bold')
    ax.text(0.05, 0.32, r'$\sigma$ = Environmental uncertainty (0-1)', fontsize=8)
    ax.text(0.05, 0.24, r'$\varepsilon$ = Ecotone advantage (0-0.5)', fontsize=8)
    ax.text(0.05, 0.16, 'Zone covariance: Negative = buffering', fontsize=8)

    # Equation box
    eq_box = FancyBboxPatch((0.60, 0.08), 0.38, 0.38,
                             boxstyle='round,pad=0.02',
                             facecolor='white',
                             edgecolor=CB_COLORS['orange'], alpha=0.9, linewidth=1.5)
    ax.add_patch(eq_box)
    ax.text(0.79, 0.38, 'Ecotone Effect:', fontsize=9, fontweight='bold', ha='center')
    ax.text(0.79, 0.32, r'$\sigma_{site} = \sigma(1-\varepsilon)$', fontsize=11, ha='center')
    ax.text(0.79, 0.13, 'Site-axis\nuncertainty', fontsize=8, ha='center')


def draw_panel_b_agents(ax):
    """Panel B: Agents Module - Two strategies and band attributes."""
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    ax.set_title('B. Agent Module', fontweight='bold', fontsize=12, loc='left')

    # AGGREGATOR box (left)
    agg_box = FancyBboxPatch((0.02, 0.45), 0.45, 0.50,
                              boxstyle='round,pad=0.02',
                              facecolor=CB_COLORS['agg'],
                              edgecolor='black', alpha=0.3, linewidth=1.5)
    ax.add_patch(agg_box)
    ax.text(0.245, 0.90, 'AGGREGATOR', ha='center', va='center',
            fontsize=10, fontweight='bold', color=CB_COLORS['agg'])

    # Aggregator attributes
    agg_text = [
        'Travels to central site',
        'Invests in monuments',
        'Acquires exotic goods',
        'Forms obligations',
    ]
    for i, txt in enumerate(agg_text):
        ax.text(0.05, 0.80 - i*0.09, f'• {txt}', fontsize=8, va='center')

    # C_total is read from the live AggregationParams at the reference travel
    # distance rather than hardcoded, so the schematic cannot drift from the
    # cost the canonical core actually charges (manifest cost_components).
    agg_p = AggregationParams()
    c_total = (agg_p.C_travel_per_km * REFERENCE_TRAVEL_KM
               + agg_p.C_opportunity + agg_p.C_signal + agg_p.C_exotic)
    ax.text(0.245, 0.44, rf'Cost: $C_{{total}} = {c_total:.3f}$', ha='center', fontsize=8,
            color=CB_COLORS['agg'], fontstyle='italic')

    # INDEPENDENT box (right)
    ind_box = FancyBboxPatch((0.53, 0.45), 0.45, 0.50,
                              boxstyle='round,pad=0.02',
                              facecolor=CB_COLORS['ind'],
                              edgecolor='black', alpha=0.3, linewidth=1.5)
    ax.add_patch(ind_box)
    ax.text(0.755, 0.90, 'INDEPENDENT', ha='center', va='center',
            fontsize=10, fontweight='bold', color=CB_COLORS['ind'])

    # Independent attributes
    ind_text = [
        'Remains in home territory',
        'Full foraging time',
        'No aggregation costs',
        'Higher shortfall vulnerability',
    ]
    for i, txt in enumerate(ind_text):
        ax.text(0.56, 0.80 - i*0.09, f'• {txt}', fontsize=8, va='center')

    # The independent strategy's asymmetry in the canonical form is simply
    # that it pays none of the aggregation cost. An older draft of this panel
    # carried "Advantage: R_ind = 1.10", a parameter that no longer exists
    # anywhere in src/poverty_point; it is not reintroduced here.
    ax.text(0.755, 0.44, r'Cost: $C_{total} = 0$', ha='center', fontsize=8,
            color=CB_COLORS['ind'], fontstyle='italic')

    # Band attributes box (bottom)
    attr_box = FancyBboxPatch((0.02, 0.02), 0.96, 0.38,
                               boxstyle='round,pad=0.02',
                               facecolor=CB_COLORS['light_gray'],
                               edgecolor='black', alpha=0.7, linewidth=1)
    ax.add_patch(attr_box)
    ax.text(0.50, 0.35, 'Band Attributes', ha='center', fontsize=9, fontweight='bold')

    # Two columns of attributes
    left_attrs = ['size: Population (10-50)', 'resources: Holdings [0,1]']
    right_attrs = ['prestige: Status level', 'obligations: Social network']

    for i, txt in enumerate(left_attrs):
        ax.text(0.08, 0.25 - i*0.10, f'• {txt}', fontsize=8)
    for i, txt in enumerate(right_attrs):
        ax.text(0.52, 0.25 - i*0.10, f'• {txt}', fontsize=8)


def draw_panel_c_annual_cycle(ax):
    """Panel C: Annual Cycle - 4-phase circular flowchart."""
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    ax.set_title('C. Annual Cycle', fontweight='bold', fontsize=12, loc='left')

    # Center point
    cx, cy = 0.5, 0.50
    radius = 0.32

    # Season positions (top, right, bottom, left)
    positions = {
        'spring': (cx, cy + radius),
        'summer': (cx + radius * 1.1, cy),
        'fall': (cx, cy - radius),
        'winter': (cx - radius * 1.1, cy),
    }

    # Season colors: a neutral four-step sequence. These deliberately avoid
    # CB_COLORS['agg'] and CB_COLORS['ind'], which carry the strategy meaning
    # in panels B and D; an earlier version drew WINTER in the aggregator
    # orange, which read as a strategy label rather than a season.
    colors = {
        'spring': '#8FD1C0',
        'summer': '#F2D399',
        'fall': '#C9A98B',
        'winter': '#A9C4DC',
    }

    # Season content
    content = {
        'spring': ('SPRING', ['Dispersal season', 'Independent foraging', 'Shortfall check']),
        'summer': ('SUMMER', ['Strategy decision', 'Travel to site', 'Monument invest', 'Exotic acquisition']),
        'fall': ('FALL', ['Harvest season', 'Shortfall impacts', 'Obligation calls']),
        'winter': ('WINTER', ['Reproduction', 'Mortality', 'Band dynamics']),
    }

    box_width = 0.22
    box_height = 0.28

    # Draw season boxes
    for season, (x, y) in positions.items():
        box = FancyBboxPatch((x - box_width/2, y - box_height/2),
                              box_width, box_height,
                              boxstyle='round,pad=0.02',
                              facecolor=colors[season],
                              edgecolor='black', alpha=0.4, linewidth=1.5)
        ax.add_patch(box)

        title, items = content[season]
        ax.text(x, y + box_height/2 - 0.04, title, ha='center', va='center',
                fontsize=9, fontweight='bold')

        for i, item in enumerate(items):
            ax.text(x, y + box_height/2 - 0.08 - i*0.055, f'• {item}',
                    ha='center', va='center', fontsize=7)

    # Draw curved arrows between seasons
    arrow_props = dict(arrowstyle='->', color=CB_COLORS['gray'],
                       lw=2, connectionstyle='arc3,rad=0.3')

    # Spring -> Summer
    ax.annotate('', xy=(positions['summer'][0] - 0.12, positions['summer'][1] + 0.10),
                xytext=(positions['spring'][0] + 0.10, positions['spring'][1] - 0.10),
                arrowprops=arrow_props)

    # Summer -> Fall
    ax.annotate('', xy=(positions['fall'][0] + 0.10, positions['fall'][1] + 0.10),
                xytext=(positions['summer'][0] - 0.08, positions['summer'][1] - 0.12),
                arrowprops=arrow_props)

    # Fall -> Winter
    ax.annotate('', xy=(positions['winter'][0] + 0.12, positions['winter'][1] - 0.10),
                xytext=(positions['fall'][0] - 0.10, positions['fall'][1] + 0.10),
                arrowprops=arrow_props)

    # Winter -> Spring
    ax.annotate('', xy=(positions['spring'][0] - 0.10, positions['spring'][1] - 0.10),
                xytext=(positions['winter'][0] + 0.08, positions['winter'][1] + 0.12),
                arrowprops=arrow_props)

    # Center label
    center_box = FancyBboxPatch((cx - 0.13, cy - 0.07), 0.26, 0.14,
                                 boxstyle='round,pad=0.01',
                                 facecolor='white',
                                 edgecolor=CB_COLORS['gray'], alpha=0.9, linewidth=1)
    ax.add_patch(center_box)
    # 500 is the simulated run length; 1700-1100 BCE is the ~600-year
    # occupation the run stands in for. An earlier version set the two
    # equal, which read as though 1700-1100 BCE spanned 500 years.
    ax.text(cx, cy + 0.025, '500 simulated years', ha='center', va='center',
            fontsize=8, fontweight='bold')
    ax.text(cx, cy - 0.035, 'PP occupation ca. 1700-1100 BCE', ha='center', va='center',
            fontsize=6)


def draw_panel_d_fitness(ax):
    """Panel D: Fitness Functions - W_agg vs W_ind with critical threshold."""
    ax.set_title('D. Fitness Functions', fontweight='bold', fontsize=12, loc='left')

    sig_p = SignalingParams()
    net_p = NetworkParams()
    conf_p = ConflictParams()
    agg_p = AggregationParams()
    n = 25
    epsilon = 0.35

    # Compute sigma* (regional axis) from the canonical core
    ct = critical_threshold(
        epsilon=epsilon, n_agg=n,
        sig_params=sig_p, net_params=net_p, conf_params=conf_p, agg_params=agg_p,
    )
    sigma_star = ct['sigma_star']

    # Generate fitness curves on the regional sigma axis
    sigma = np.linspace(0.01, 0.8, 100)
    diff = np.array([
        fitness_advantage(
            s, epsilon=epsilon, n_agg=n, travel_distance=100.0,
            sig_params=sig_p, net_params=net_p, conf_params=conf_p, agg_params=agg_p,
        )
        for s in sigma
    ])
    w_ind_vals = np.array([
        independent_expected_fitness(s, net_params=net_p, conf_params=conf_p)
        for s in sigma
    ])
    w_agg_vals = w_ind_vals + diff

    idx = np.argmin(np.abs(diff))

    # Plot
    ax.plot(sigma, w_agg_vals, color=CB_COLORS['agg'], linewidth=2.5, label='Aggregator')
    ax.plot(sigma, w_ind_vals, color=CB_COLORS['ind'], linewidth=2.5, label='Independent')

    # Critical threshold: strategy crossover at sigma*. Label placed near
    # the bottom of the panel (not the top, which collides with the
    # upper-right curve legend) and right-aligned so it reads cleanly
    # against the axvline without overlapping the "Independent favored" /
    # "Aggregation favored" region labels at mid-height.
    ax.axvline(x=sigma_star, color=CB_COLORS['gray'], linestyle='--', linewidth=1.5)
    ax.text(sigma_star - 0.02, 0.06,
            f'strategy crossover\nat $\\sigma^* = {sigma_star:.3f}$', fontsize=8,
            ha='right', va='bottom', transform=ax.get_xaxis_transform())

    # Shaded regions
    ax.fill_between(sigma[:idx], 0.2, 1.1, alpha=0.1, color=CB_COLORS['ind'])
    ax.fill_between(sigma[idx:], 0.2, 1.1, alpha=0.1, color=CB_COLORS['agg'])

    # Region labels. Placed in axis-fraction height (x still in data units)
    # in the part of each region the two curves leave empty: below both
    # curves on the left, above both on the right. Fixing them at data
    # y = 0.50 put the left label on top of the aggregator line.
    ax.text(sigma_star / 2, 0.28, 'Independent\nfavored', ha='center', va='center',
            fontsize=8, color=CB_COLORS['ind'], transform=ax.get_xaxis_transform())
    ax.text(sigma_star + (0.8 - sigma_star) / 2, 0.70, 'Aggregation\nfavored',
            ha='center', va='center', fontsize=8, color=CB_COLORS['agg'],
            transform=ax.get_xaxis_transform())

    ax.set_xlabel(r'Environmental uncertainty $\sigma$ (regional)', fontsize=10)
    ax.set_ylabel('Expected fitness $W$', fontsize=10)
    ax.set_xlim(0, 0.8)
    y_min = min(w_agg_vals.min(), w_ind_vals.min()) - 0.05
    y_max = max(w_agg_vals.max(), w_ind_vals.max()) + 0.05
    ax.set_ylim(max(0, y_min), y_max)
    ax.legend(loc='upper right', fontsize=8)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)


def draw_panel_e_outputs(ax):
    """Panel E: Model Outputs and Predictions."""
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    ax.set_title('E. Model Outputs & Predictions', fontweight='bold', fontsize=12, loc='left')

    # Outputs box (top)
    out_box = FancyBboxPatch((0.02, 0.55), 0.96, 0.42,
                              boxstyle='round,pad=0.02',
                              facecolor=CB_COLORS['light_gray'],
                              edgecolor='black', alpha=0.7, linewidth=1)
    ax.add_patch(out_box)
    ax.text(0.50, 0.92, 'Model Outputs', ha='center', fontsize=10, fontweight='bold')

    # The caption for this figure lists obligation network density among the
    # outputs, so it is drawn here too; an earlier version described five
    # outputs in the caption and drew four.
    outputs = [
        'Strategy dominance: (n_agg - n_ind) / n_total',
        'Monument accumulation: Cumulative investment',
        'Exotic goods: Total across bands',
        'Population dynamics: Size over time',
        'Obligation network: Tie density and strength',
    ]
    for i, txt in enumerate(outputs):
        ax.text(0.06, 0.84 - i*0.065, f'• {txt}', fontsize=8)

    # Predictions box (bottom)
    pred_box = FancyBboxPatch((0.02, 0.02), 0.96, 0.48,
                               boxstyle='round,pad=0.02',
                               facecolor=ZONE_COLORS['ecotone'],
                               edgecolor=CB_COLORS['orange'], alpha=0.30, linewidth=1.5)
    ax.add_patch(pred_box)
    ax.text(0.50, 0.46, 'Key Predictions', ha='center', fontsize=10, fontweight='bold')

    predictions = [
        r'P1: Aggregation emerges when $\sigma > \sigma^*$',
        r'P2: Monument investment $\propto$ to $\sigma$',
        r'P3: Site primacy at maximum ecotone ($\varepsilon$)',
        r'P4: System collapse when $\sigma$ drops below $\sigma^*$',
    ]
    for i, txt in enumerate(predictions):
        ax.text(0.06, 0.38 - i*0.09, txt, fontsize=8)


def create_figure():
    """Create the complete 5-panel model architecture figure."""
    # Create figure with GridSpec layout
    # One panel per row at the full 7 in page width. The panels' contents are
    # laid out in axes fractions at fixed point sizes, so halving the canvas
    # width from 14 in while keeping the 3x2 grid overflowed every text box
    # (the zone labels in A collided, the bullet lines in B ran outside the
    # panel). Stacked full width, each of A, B, D and E is 7 in across rather
    # than the 6.5 in they had at 14 in wide, so their text fits unchanged;
    # only C, which used to span the full 14 in, is narrower than before.
    fig = plt.figure(figsize=(7.0, 12.6), layout="constrained")
    gs = GridSpec(5, 1, figure=fig, height_ratios=[1.15, 1.15, 1.15, 1.25, 1.0])

    ax_a = fig.add_subplot(gs[0, 0])
    draw_panel_a_environment(ax_a)

    ax_b = fig.add_subplot(gs[1, 0])
    draw_panel_b_agents(ax_b)

    ax_c = fig.add_subplot(gs[2, 0])
    draw_panel_c_annual_cycle(ax_c)

    ax_d = fig.add_subplot(gs[3, 0])
    draw_panel_d_fitness(ax_d)

    ax_e = fig.add_subplot(gs[4, 0])
    draw_panel_e_outputs(ax_e)

    return fig


def main():
    """Generate and save the model architecture figure."""
    print("Creating model architecture figure...")

    fig = create_figure()

    # Save outputs
    png_path = os.path.join(OUTPUT_DIR, 'figure_06_model_architecture.png')
    pdf_path = os.path.join(OUTPUT_DIR, 'figure_06_model_architecture.pdf')

    fig.savefig(png_path, dpi=300, facecolor='white')
    fig.savefig(pdf_path, facecolor='white')

    print(f"Saved: {png_path}")
    print(f"Saved: {pdf_path}")

    plt.close(fig)
    print("Done!")


if __name__ == '__main__':
    main()
