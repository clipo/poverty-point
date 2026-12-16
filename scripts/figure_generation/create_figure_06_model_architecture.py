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

# Shared figure style (Arial, sizes, spines).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fig_style import apply_style  # noqa: E402

apply_style(8.5)

# The schematic panels (A, B, C, E) are drawn in inch units: each axes has
# xlim (0, PANEL_W) and ylim (0, panel height in inches), so box sizes and
# line spacing can be set against the point size of the text. One 8 pt line
# needs about 0.17 in.
PANEL_W = 6.8
LINE = 0.18
FS_HEAD = 8.5
FS_BODY = 7.5


def panel_heading(ax, letter, text):
    """Panel heading in the manuscript style: bold "(A)" plus a short name."""
    ax.set_title(f'({letter}) {text}', fontweight='bold', fontsize=10,
                 loc='left', pad=5)


def schematic_axes(ax, height):
    ax.set_xlim(0, PANEL_W)
    ax.set_ylim(0, height)
    ax.axis('off')


def box(ax, x0, y0, x1, y1, facecolor, edgecolor='black', alpha=1.0, lw=1.0):
    """Rounded box from (x0, y0) to (x1, y1) in panel inches."""
    patch = FancyBboxPatch((x0 + 0.04, y0 + 0.04), x1 - x0 - 0.08, y1 - y0 - 0.08,
                           boxstyle='round,pad=0.04,rounding_size=0.06',
                           facecolor=facecolor, edgecolor=edgecolor,
                           alpha=alpha, linewidth=lw)
    ax.add_patch(patch)
    return patch


def draw_panel_a_environment(ax):
    """Panel A: Environment Module - 4 resource zones with ecotone advantage."""
    H = 1.95
    schematic_axes(ax, H)
    panel_heading(ax, 'A', 'Environment module')

    # Four zone boxes across the top row, with a gap between each.
    zones = [
        ('AQUATIC', 'Fish, waterfowl\nPeak: Summer', 'aquatic'),
        ('MAST', 'Nuts, acorns\nPeak: Fall', 'mast'),
        ('TERRESTRIAL', 'Deer, game\nPeak: Winter', 'terrestrial'),
        ('ECOTONE', 'Multi-zone access', 'ecotone'),
    ]
    w, gap, x = 1.57, 0.14, 0.05
    y0, y1 = 1.05, 1.90
    for title, sub, key in zones:
        is_eco = key == 'ecotone'
        box(ax, x, y0, x + w, y1, ZONE_COLORS[key],
            edgecolor=CB_COLORS['orange'] if is_eco else 'black',
            alpha=ZONE_FILL_ALPHA, lw=2.0 if is_eco else 1.0)
        cx = x + w / 2
        ax.text(cx, y1 - 0.20, title, ha='center', va='center',
                fontsize=FS_HEAD, fontweight='bold')
        if is_eco:
            ax.text(cx, y1 - 0.44, sub, ha='center', va='center', fontsize=FS_BODY)
            ax.text(cx, y1 - 0.63, '(Poverty Point)', ha='center', va='center',
                    fontsize=FS_BODY, fontstyle='italic', color='#8A5A00')
        else:
            ax.text(cx, y1 - 0.53, sub, ha='center', va='center',
                    fontsize=FS_BODY, linespacing=1.3)
        x += w + gap

    # Parameter box
    box(ax, 0.05, 0.05, 3.95, 0.92, CB_COLORS['light_gray'], alpha=0.7)
    ax.text(0.22, 0.74, 'Key parameters', fontsize=FS_HEAD, fontweight='bold', va='center')
    ax.text(0.22, 0.74 - LINE * 1.1, r'$\sigma$ = Environmental uncertainty (0-1)',
            fontsize=FS_BODY, va='center')
    ax.text(0.22, 0.74 - LINE * 2.1, r'$\varepsilon$ = Ecotone advantage (0-0.5)',
            fontsize=FS_BODY, va='center')
    ax.text(0.22, 0.74 - LINE * 3.1, 'Zone covariance: Negative = buffering',
            fontsize=FS_BODY, va='center')

    # Equation box
    box(ax, 4.10, 0.05, 6.75, 0.92, 'white', edgecolor=CB_COLORS['orange'], lw=1.5)
    ex = (4.10 + 6.75) / 2
    ax.text(ex, 0.74, 'Ecotone effect', fontsize=FS_HEAD, fontweight='bold',
            ha='center', va='center')
    ax.text(ex, 0.47, r'$\sigma_{site} = \sigma(1-\varepsilon)$', fontsize=10,
            ha='center', va='center')
    ax.text(ex, 0.21, 'Site-axis uncertainty', fontsize=FS_BODY, ha='center', va='center')


def draw_panel_b_agents(ax):
    """Panel B: Agents Module - Two strategies and band attributes."""
    H = 2.37
    schematic_axes(ax, H)
    panel_heading(ax, 'B', 'Agent module')

    # C_total is read from the live AggregationParams at the reference travel
    # distance rather than hardcoded, so the schematic cannot drift from the
    # cost the canonical core actually charges (manifest cost_components).
    agg_p = AggregationParams()
    c_total = (agg_p.C_travel_per_km * REFERENCE_TRAVEL_KM
               + agg_p.C_opportunity + agg_p.C_signal + agg_p.C_exotic)

    # The independent strategy's asymmetry in the canonical form is simply
    # that it pays none of the aggregation cost. An older draft of this panel
    # carried "Advantage: R_ind = 1.10", a parameter that no longer exists
    # anywhere in src/poverty_point; it is not reintroduced here.
    strategies = [
        (0.05, 3.33, 'AGGREGATOR', CB_COLORS['agg'],
         ['Travels to central site', 'Invests in monuments',
          'Acquires exotic goods', 'Forms obligations'],
         rf'Cost: $C_{{total}} = {c_total:.3f}$'),
        (3.47, 6.75, 'INDEPENDENT', CB_COLORS['ind'],
         ['Remains in home territory', 'Full foraging time',
          'No aggregation costs', 'Higher shortfall vulnerability'],
         r'Cost: $C_{total} = 0$'),
    ]
    y0, y1 = 0.88, 2.34
    for x0, x1, title, color, items, cost in strategies:
        box(ax, x0, y0, x1, y1, color, alpha=0.25, lw=1.2)
        ax.text((x0 + x1) / 2, y1 - 0.20, title, ha='center', va='center',
                fontsize=FS_HEAD + 0.5, fontweight='bold', color=color)
        for i, txt in enumerate(items):
            ax.text(x0 + 0.22, y1 - 0.44 - i * LINE, f'• {txt}',
                    fontsize=FS_BODY, va='center')
        ax.text((x0 + x1) / 2, y0 + 0.19, cost, ha='center', va='center',
                fontsize=FS_BODY, color=color, fontstyle='italic')

    # Band attributes box (bottom)
    box(ax, 0.05, 0.05, 6.75, 0.78, CB_COLORS['light_gray'], alpha=0.7)
    ax.text(PANEL_W / 2, 0.62, 'Band attributes', ha='center', va='center',
            fontsize=FS_HEAD, fontweight='bold')
    left_attrs = ['size: Population (5-50)', 'resources: Holdings [0,1]']
    right_attrs = ['prestige: Status level', 'obligations: Social network']
    for i, txt in enumerate(left_attrs):
        ax.text(0.9, 0.41 - i * LINE, f'• {txt}', fontsize=FS_BODY, va='center')
    for i, txt in enumerate(right_attrs):
        ax.text(3.9, 0.41 - i * LINE, f'• {txt}', fontsize=FS_BODY, va='center')


def draw_panel_c_annual_cycle(ax):
    """Panel C: Annual Cycle - 4-phase circular flowchart."""
    H = 3.15
    schematic_axes(ax, H)
    panel_heading(ax, 'C', 'Annual cycle')

    bw, bh = 1.75, 1.12
    cx = PANEL_W / 2
    cy = H / 2
    # Box centers (spring at top, then clockwise)
    positions = {
        'spring': (cx, H - 0.03 - bh / 2),
        'summer': (PANEL_W - 0.05 - bw / 2, cy),
        'fall': (cx, 0.03 + bh / 2),
        'winter': (0.05 + bw / 2, cy),
    }

    # Season colors: a neutral four-step sequence. These deliberately avoid
    # CB_COLORS['agg'] and CB_COLORS['ind'], which carry the strategy meaning
    # in panels B and D.
    colors = {
        'spring': '#8FD1C0',
        'summer': '#F2D399',
        'fall': '#C9A98B',
        'winter': '#A9C4DC',
    }

    content = {
        'spring': ('SPRING', ['Dispersal season', 'Independent foraging', 'Shortfall check']),
        'summer': ('SUMMER', ['Strategy decision', 'Travel to site', 'Monument invest', 'Exotic acquisition']),
        'fall': ('FALL', ['Harvest season', 'Shortfall impacts', 'Obligation calls']),
        'winter': ('WINTER', ['Reproduction', 'Mortality', 'Band dynamics']),
    }

    for season, (x, y) in positions.items():
        box(ax, x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2,
            colors[season], alpha=0.45, lw=1.2)
        title, items = content[season]
        top = y + bh / 2
        ax.text(x, top - 0.19, title, ha='center', va='center',
                fontsize=FS_HEAD, fontweight='bold')
        # Center the bullet block in the space below the heading.
        block = (len(items) - 1) * 0.17
        first = (top - 0.33 + (y - bh / 2) + 0.08) / 2 + block / 2
        for i, item in enumerate(items):
            ax.text(x, first - i * 0.17, f'• {item}',
                    ha='center', va='center', fontsize=7)

    # Clockwise arrows between the facing edges of consecutive boxes.
    arrow_props = dict(arrowstyle='-|>', color=CB_COLORS['gray'], lw=1.8,
                       mutation_scale=12, connectionstyle='arc3,rad=-0.25',
                       shrinkA=3, shrinkB=3)
    sp, su, fa, wi = (positions[k] for k in ('spring', 'summer', 'fall', 'winter'))
    links = [
        ((sp[0] + bw / 2, sp[1]), (su[0], su[1] + bh / 2)),   # spring -> summer
        ((su[0], su[1] - bh / 2), (fa[0] + bw / 2, fa[1])),   # summer -> fall
        ((fa[0] - bw / 2, fa[1]), (wi[0], wi[1] - bh / 2)),   # fall -> winter
        ((wi[0], wi[1] + bh / 2), (sp[0] - bw / 2, sp[1])),   # winter -> spring
    ]
    for start, end in links:
        ax.annotate('', xy=end, xytext=start, arrowprops=arrow_props)

    # Center label. 500 is the simulated run length; 1700-1100 BCE is the
    # ~600-year occupation the run stands in for.
    box(ax, cx - 1.05, cy - 0.23, cx + 1.05, cy + 0.23, 'white',
        edgecolor=CB_COLORS['gray'], lw=1.0)
    ax.text(cx, cy + 0.08, '500 simulated years', ha='center', va='center',
            fontsize=FS_BODY, fontweight='bold')
    ax.text(cx, cy - 0.10, 'PP occupation ca. 1700-1100 BCE', ha='center', va='center',
            fontsize=6.5)


def draw_panel_d_fitness(ax):
    """Panel D: Fitness Functions - W_agg vs W_ind with critical threshold."""
    panel_heading(ax, 'D', 'Fitness functions')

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
    ax.axvspan(0.0, sigma_star, alpha=0.1, color=CB_COLORS['ind'], lw=0)
    ax.axvspan(sigma_star, 0.8, alpha=0.1, color=CB_COLORS['agg'], lw=0)

    # Region labels. Placed in axis-fraction height (x still in data units)
    # in the part of each region the two curves leave empty: below both
    # curves on the left, above both on the right. Fixing them at data
    # y = 0.50 put the left label on top of the aggregator line.
    ax.text(sigma_star / 2, 0.28, 'Independent\nfavored', ha='center', va='center',
            fontsize=8, color=CB_COLORS['ind'], transform=ax.get_xaxis_transform())
    ax.text(sigma_star + (0.8 - sigma_star) / 2, 0.70, 'Aggregation\nfavored',
            ha='center', va='center', fontsize=8, color=CB_COLORS['agg'],
            transform=ax.get_xaxis_transform())

    ax.set_xlabel(r'Environmental uncertainty $\sigma$ (regional)', fontsize=9)
    ax.set_ylabel('Expected fitness $W$', fontsize=9)
    ax.set_xlim(0, 0.8)
    y_min = min(w_agg_vals.min(), w_ind_vals.min()) - 0.05
    y_max = max(w_agg_vals.max(), w_ind_vals.max()) + 0.05
    ax.set_ylim(max(0, y_min), y_max)
    ax.legend(loc='upper right', fontsize=8)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)


def draw_panel_e_outputs(ax):
    """Panel E: Model Outputs and Predictions."""
    H = 1.5
    schematic_axes(ax, H)
    panel_heading(ax, 'E', 'Model outputs and behavior')

    # Outputs box (left)
    box(ax, 0.05, 0.05, 3.33, 1.47, CB_COLORS['light_gray'], alpha=0.7)
    ax.text((0.05 + 3.33) / 2, 1.27, 'Model outputs', ha='center', va='center',
            fontsize=FS_HEAD, fontweight='bold')

    # The caption for this figure lists obligation network density among the
    # outputs, so it is drawn here too.
    outputs = [
        r'Strategy dominance: $(n_{agg} - n_{ind})\,/\,n_{total}$',
        'Monument accumulation: Cumulative investment',
        'Exotic goods: Total across bands',
        'Population dynamics: Size over time',
        'Obligation network: Tie density and strength',
    ]
    for i, txt in enumerate(outputs):
        ax.text(0.22, 1.02 - i * LINE, f'• {txt}', fontsize=FS_BODY, va='center')

    # Predictions box (right)
    box(ax, 3.47, 0.05, 6.75, 1.47, ZONE_COLORS['ecotone'],
        edgecolor=CB_COLORS['orange'], alpha=0.30, lw=1.5)
    ax.text((3.47 + 6.75) / 2, 1.27, 'Model behavior', ha='center', va='center',
            fontsize=FS_HEAD, fontweight='bold')

    predictions = [
        r'Most bands gather only at high $\sigma$',
        r'Investment rises gradually with $\sigma$',
        r'Higher $\varepsilon$ lowers the $\sigma$ required',
        r'Location of the center: not predicted',
    ]
    for i, txt in enumerate(predictions):
        ax.text(3.64, 0.98 - i * 0.21, txt, fontsize=FS_BODY, va='center')


def create_figure():
    """Create the complete 5-panel model architecture figure."""
    # One panel per row at the full 7 in page width. The schematic panels
    # are drawn in inch units, so each row's height ratio is the panel's
    # height in inches.
    fig = plt.figure(figsize=(7.0, 12.7), layout="constrained")
    gs = GridSpec(5, 1, figure=fig, height_ratios=[1.95, 2.37, 3.15, 2.6, 1.5])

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
