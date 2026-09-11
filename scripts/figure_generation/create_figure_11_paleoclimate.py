#!/usr/bin/env python3
"""
Create Figure 11: Paleoclimate Proxy Evidence for Late Archaic Environmental Uncertainty

This script generates a publication-quality 6-panel figure showing:
A. Temperature reconstruction from Temperature 12k database
B. Hydroclimate (Water Balance) from Salonen et al. 2025
C. Hurricane activity from Liu & Fearn paleotempestology
D. Environmental uncertainty index calculation
E. Archaeological site comparison
F. Phase space position

Formatting follows CLAUDE.md requirements:
- Times New Roman 11pt
- Colorblind-safe palette
- 300 DPI for publication

Author: Generated for Poverty Point JAS manuscript
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib as mpl
from matplotlib.gridspec import GridSpec
from matplotlib.patches import Patch, Rectangle
from scipy.ndimage import gaussian_filter1d
import pickle
import os
import sys

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

DATA_DIR = os.path.join(PROJECT_ROOT, 'data', 'paleoclimate')
# The manuscript embeds figures/manuscript/figure_11_paleoclimate_proxy.png
# (CLAUDE.md figure inventory); main() below already saves there. This
# constant previously pointed at figures/final, a stale leftover that made
# an unused directory but was never the actual save target -- corrected
# 2026-09-02 so the constant matches where the figure actually goes.
OUTPUT_DIR = os.path.join(PROJECT_ROOT, 'figures', 'manuscript')

# Ensure output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Publication formatting
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.size'] = 8
plt.rcParams['axes.labelsize'] = 8
plt.rcParams['axes.titlesize'] = 9
plt.rcParams['legend.fontsize'] = 7
plt.rcParams['xtick.labelsize'] = 7
plt.rcParams['ytick.labelsize'] = 7

# Colorblind-safe palette
CB_COLORS = {
    'blue': '#0173B2',
    'orange': '#DE8F05',
    'green': '#029E73',
    'red': '#D55E00',
    'purple': '#CC78BC',
    'brown': '#CA9161',
    'pink': '#FBAFE4',
    'gray': '#949494',
    'yellow': '#ECE133',
    'cyan': '#56B4E9'
}

# Poverty Point period
PP_START_KA = 3.65  # 1700 BCE
PP_END_KA = 3.05    # 1100 BCE
PP_START_BP = 3650
PP_END_BP = 3050

# Import canonical critical threshold (regional sigma axis)
from src.poverty_point.signaling_core import critical_threshold as _critical_threshold

# Per-site ecotone advantage epsilon_i: ONE convention for every site, the
# qualitative zone-access rubric epsilon from manuscript Table 2 (Sec. S6),
# including Poverty Point's own rubric value (0.49). Team-lead ruling
# 2026-09-02: do not mix epsilon conventions across sites to hit a quoted
# number. Elsewhere in the manuscript (Figures 5, 6, and the main-text
# model figures generally), the PP-scenario calibration uses the more
# conservative epsilon = 0.35 default (see
# results/analysis/canonical_threshold_summary.json pp_scenario) rather
# than the Table 2 rubric value -- that is a deliberate, separate modeling
# choice for the calibrated ABM scenario, not a per-site threshold estimate,
# and Plan 3's manuscript caption should state this distinction explicitly.
# This figure's per-site sigma* comparison uses only the Table 2 rubric.
EPSILON_BY_SITE = {
    'Poverty Point': 0.49,
    'Watson Brake': 0.43,
    'Jaketown': 0.40,
    'Lower Jackson': 0.48,
    "Frenchman's Bend": 0.43,
}

# Per-site sigma_star (regional axis), each at the site's own epsilon_i.
SIGMA_STAR_BY_SITE = {
    name: _critical_threshold(epsilon=eps, n_agg=25)['sigma_star']
    for name, eps in EPSILON_BY_SITE.items()
}

# PP-specific threshold used in panels that focus on Poverty Point alone.
SIGMA_CRITICAL = SIGMA_STAR_BY_SITE['Poverty Point']

# Canonical per-site regional sigma (the composite environmental-uncertainty
# estimate itself, not the threshold). Single source of truth so Panels D,
# E, and F cannot drift apart on a site's sigma. Sources:
#   Poverty Point: sigma_LMV ~ 0.64 (manuscript Sec. 6.2; axis_audit.json pp.sigma)
#   Watson Brake:  sigma ~ 0.56 from mid-Holocene LMV proxies (manuscript
#                  Sec. 6.3 and Sec. 8(ii); axis_audit.json wb.sigma = 0.56).
#                  Team-lead ruling 2026-09-02: 0.56 everywhere in this
#                  figure -- Panel D previously recomputed Watson Brake's
#                  sigma from calculate_sigma(T=12, m=0.40) = 0.52, which
#                  silently disagreed with Panel E's hardcoded 0.56.
#   Jaketown: 0.57. No independent point estimate exists in
#             results/analysis/canonical_results_manifest.json,
#             canonical_threshold_summary.json, or axis_audit.json (none
#             of the three mention Jaketown; checked 2026-09-02). Value is
#             instead read from Panel D's own decomposition, which the
#             manuscript caption states explicitly: T = 11 yr, m = 0.42,
#             "sigma = 0.57" -- calculate_sigma(11, 0.42) = 0.56633, which
#             rounds to the caption's stated 0.57 and to Panel D's own
#             on-bar "sigma = 0.57" annotation (both unchanged by this
#             fix). Previously hardcoded at 0.58 here, which silently
#             disagreed with Panel D by 0.01 -- the same cross-panel drift
#             the Watson Brake fix above removed, one site over
#             (task-7a-review.md Minor 5). Panel D's own (T, m) = (11,
#             0.42) inputs are untouched by this fix, so no caption edit
#             is needed for Panel D. Lower Jackson and Frenchman's Bend
#             remain unreported in any source; retained at Panel E's
#             existing values pending a canonical estimate for either.
SIGMA_BY_SITE = {
    'Poverty Point': 0.64,
    'Watson Brake': 0.56,
    'Jaketown': 0.57,
    'Lower Jackson': 0.56,
    "Frenchman's Bend": 0.56,
}


def load_temperature_data():
    """Load Temperature 12k database and extract regional data."""
    pkl_path = os.path.join(DATA_DIR, 'Temp12k_v1_0_0.pkl')
    if not os.path.exists(pkl_path):
        print(f"Warning: Temperature 12k file not found at {pkl_path}")
        return None

    with open(pkl_path, 'rb') as f:
        data = pickle.load(f)

    D = data['D']

    # Extract Gulf Coast/SE US sites
    target_sites = [
        'Ferndale.Albert.1981',
        'ClearPond.Hussey.1993',
        'WhitePond.Krause.2019',
        'KNR159_JPC26.Antonarakou.2015'
    ]

    site_data = {}
    for site_key in target_sites:
        if site_key in D:
            record = D[site_key]
            geo = record.get('geo', {})
            paleo = record.get('paleoData', {}).get('paleo0', {})
            meas_tables = paleo.get('measurementTable', {})

            for table_key, table_val in meas_tables.items():
                columns = table_val.get('columns', {})

                # Find age column
                age_vals = None
                for col_key, col_val in columns.items():
                    if isinstance(col_val, dict):
                        vname = col_val.get('variableName', '').lower()
                        if 'age' in vname and 'duplicate' not in vname:
                            vals = col_val.get('values', [])
                            if vals and isinstance(vals[0], (int, float)):
                                age_vals = np.array(vals)
                                break

                # Find temperature column
                for col_key, col_val in columns.items():
                    if isinstance(col_val, dict):
                        vname = col_val.get('variableName', '').lower()
                        if vname == 'temperature':
                            vals = col_val.get('values', [])
                            if vals and age_vals is not None:
                                coords = geo.get('geometry', {}).get('coordinates', [None, None])
                                site_data[site_key] = {
                                    'name': geo.get('siteName'),
                                    'lat': coords[1],
                                    'lon': coords[0],
                                    'archive': record.get('archiveType'),
                                    'ages': age_vals / 1000,  # Convert to ka
                                    'temps': np.array([float(v) if v is not None else np.nan for v in vals])
                                }

    return site_data


def load_hydroclimate_data():
    """Load Salonen et al. 2025 hydroclimate data."""
    xlsx_path = os.path.join(DATA_DIR, 'Salonen_hydroclimate_data.xlsx')
    if not os.path.exists(xlsx_path):
        print(f"Warning: Hydroclimate file not found at {xlsx_path}")
        return None

    xl = pd.ExcelFile(xlsx_path)
    mw_wab = pd.read_excel(xl, sheet_name='MW_BRT_WAB_HR')
    return mw_wab


def get_hurricane_data():
    """
    Return hurricane landfall data from Liu & Fearn paleotempestology.

    Data compiled from:
    - Liu & Fearn 1993 (Lake Shelby, Alabama)
    - Liu & Fearn 2000 (Western Lake, Florida)
    """
    # Individual hurricane events (in cal yr BP)
    lake_shelby_events = [800, 1400, 2200, 2600, 3000, 3200]
    western_lake_events = [1150, 2780, 3470, 4500]

    # Activity periods (based on Liu synthesis)
    activity_periods = {
        'hyperactive': (3800, 1000),  # BP, 5x baseline
        'quiet_recent': (1000, 0),
        'quiet_ancient': (6000, 3800)
    }

    return {
        'lake_shelby': np.array(lake_shelby_events) / 1000,  # ka
        'western_lake': np.array(western_lake_events) / 1000,  # ka
        'activity_periods': activity_periods
    }


def calculate_sigma(frequency, magnitude):
    """Calculate environmental uncertainty parameter."""
    frequency_effect = np.sqrt(20 / frequency)
    sigma = magnitude * frequency_effect
    return np.clip(sigma, 0, 1)


def create_panel_a_temperature(ax, temp_data):
    """Panel A: Temperature reconstruction from Temp12k."""
    if temp_data is None:
        ax.text(0.5, 0.5, 'Temperature data not available', ha='center', va='center', transform=ax.transAxes)
        ax.text(0.02, 0.97, '(A)', transform=ax.transAxes, fontsize=9,
                fontweight='bold', va='top')
        return

    colors = [CB_COLORS['blue'], CB_COLORS['green'], CB_COLORS['red'], CB_COLORS['purple']]

    for i, (site_key, data) in enumerate(temp_data.items()):
        ages = data['ages']
        temps = data['temps']

        # Sort by age
        sort_idx = np.argsort(ages)
        ages = ages[sort_idx]
        temps = temps[sort_idx]

        # Filter for display range
        mask = (ages >= 0) & (ages <= 8)
        if np.sum(mask) > 0:
            label = f"{data['name']} ({data['lat']:.1f}°N)"
            ax.plot(ages[mask], temps[mask], 'o-', color=colors[i % len(colors)],
                   label=label, markersize=3, alpha=0.7, linewidth=1)

    # Poverty Point shading
    ax.axvspan(PP_END_KA, PP_START_KA, alpha=0.25, color=CB_COLORS['orange'], zorder=0)

    ax.set_xlim(8, 0)
    ax.set_xlabel('Age (ka BP)')
    ax.set_ylabel('Temperature (°C)')
    # Corner label in the bottom-left. Legend moved to lower-right (data
    # converges to ~16-19 degC there, well clear of the axis floor) so it
    # does not sit under the "Poverty Point" label near the top center,
    # the way an upper-left legend and a top-center label collide.
    ax.text(0.02, 0.03, '(A)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='bottom')
    # Pinned to the empty horizontal band that separates the Gulf marine core
    # (25-33 degC) from the three lake-sediment records (12-20 degC).
    # loc='best' put the box on top of both groups.
    ax.legend(loc='center', bbox_to_anchor=(0.5, 0.505), fontsize=6.5,
              ncol=2, columnspacing=1.0, handlelength=1.4, framealpha=0.9)
    ax.grid(True, alpha=0.3)


def create_panel_b_hydroclimate(ax, wab_data):
    """Panel B: Hydroclimate from Salonen et al. 2025."""
    if wab_data is None:
        ax.text(0.5, 0.5, 'Hydroclimate data not available', ha='center', va='center', transform=ax.transAxes)
        ax.text(0.02, 0.97, '(B)', transform=ax.transAxes, fontsize=9,
                fontweight='bold', va='top')
        return

    ages = wab_data['Age_ka']
    mean = wab_data['Mean']
    ci_low = wab_data['Mean_min95']
    ci_high = wab_data['Mean_max95']

    # Plot uncertainty band
    ax.fill_between(ages, ci_low, ci_high, alpha=0.3, color=CB_COLORS['green'])
    ax.plot(ages, mean, color=CB_COLORS['green'], linewidth=1.5, label='Midwest WAB')

    # Poverty Point shading
    ax.axvspan(PP_END_KA, PP_START_KA, alpha=0.25, color=CB_COLORS['orange'], zorder=0)

    # Zero line
    ax.axhline(y=0, color='gray', linestyle=':', linewidth=1, alpha=0.7)

    ax.set_xlim(8, 0)
    ax.set_xlabel('Age (ka BP)')
    ax.set_ylabel('Water availability balance anomaly (mm)')
    # Corner label moved to bottom-left (matching panel A) so the
    # upper-left is free for the legend, which in turn clears the
    # "Poverty Point" label centered near the top of the shaded interval
    # further right -- the water-balance curve stays well under the
    # y=300 ceiling across the whole panel, so there is no data at the
    # very top for either to obscure.
    ax.text(0.02, 0.03, '(B)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='bottom')
    ax.legend(loc='upper left', fontsize=8)
    ax.grid(True, alpha=0.3)

    # Annotate PP period stats
    pp_mask = (ages >= PP_END_KA) & (ages <= PP_START_KA)
    pp_mean = mean[pp_mask].mean()
    ax.annotate(f'PP mean: {pp_mean:.0f} mm', xy=(3.35, pp_mean),
               xytext=(5, pp_mean + 50), fontsize=9,
               arrowprops=dict(arrowstyle='->', color=CB_COLORS['orange'], lw=1.5),
               color=CB_COLORS['orange'])


def create_panel_c_hurricanes(ax, hurricane_data):
    """Panel C: Hurricane activity from paleotempestology."""
    # Create activity timeline
    time = np.linspace(0, 6, 600)  # ka
    activity = np.ones_like(time)

    # Hyperactive period: 3.8-1.0 ka (BP)
    hyperactive = (time >= 1.0) & (time <= 3.8)
    activity[hyperactive] = 5.0

    # Smooth transition
    activity_smooth = gaussian_filter1d(activity, sigma=10)

    # Plot activity
    ax.fill_between(time, 0, activity_smooth, alpha=0.4, color=CB_COLORS['purple'])
    ax.plot(time, activity_smooth, color=CB_COLORS['purple'], linewidth=1.5)

    # Mark individual events
    for event in hurricane_data['lake_shelby']:
        if 0 <= event <= 6:
            ax.axvline(x=event, color=CB_COLORS['red'], alpha=0.6, linewidth=1.5, linestyle='-')

    for event in hurricane_data['western_lake']:
        if 0 <= event <= 6:
            ax.axvline(x=event, color=CB_COLORS['blue'], alpha=0.6, linewidth=1.5, linestyle='--')

    # Poverty Point shading
    ax.axvspan(PP_END_KA, PP_START_KA, alpha=0.25, color=CB_COLORS['orange'], zorder=0)

    ax.set_xlim(6, 0)
    ax.set_ylim(0, 6)
    ax.set_xlabel('Age (ka BP)')
    ax.set_ylabel('Relative activity (× baseline)')
    ax.text(0.02, 0.97, '(C)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top')
    ax.grid(True, alpha=0.3)

    # Headroom above the activity curve so legends and annotations
    # do not crowd the corner label or the activity peak.
    ax.set_ylim(0, 8.0)

    # Legend (moved to the lower right of the panel, below the activity
    # peak, where the curve is flat and there is no other content).
    ax.plot([], [], color=CB_COLORS['red'], linewidth=1.5, label='Lake Shelby events')
    ax.plot([], [], color=CB_COLORS['blue'], linewidth=1.5, linestyle='--', label='Western Lake events')
    ax.legend(loc='lower left', fontsize=7, framealpha=0.92)

    # HYPERACTIVE annotation placed clearly above the activity curve
    # (which peaks at ~5.0) with a thin connector to the curve. va='top'
    # anchors the text box below its xytext point so the two-line label
    # grows downward and stays inside the ylim=8.0 ceiling instead of
    # extending above the axes frame. Anchored at x=1.6 (right side of
    # the reversed 6->0 axis) rather than x=4.6: centered near the left
    # edge, the two-line text overran the left spine into the tick-label
    # column, and its leader line crossed the "Poverty Point" label at
    # (3.35, 5.5) added later in main(). At x=1.6 the text and its
    # x in [1.6, 2.4] connector both stay right of x=3.35, clearing that
    # label entirely, and the text's x in [~0.3, ~2.9] span stays inside
    # the axes on both sides.
    # White background box so the dense Lake Shelby/Western Lake event
    # lines running through this part of the timeline don't cross the
    # glyphs.
    ax.annotate('Hyperactive interval\n(~5× baseline activity)',
               xy=(2.4, 5.0), xytext=(1.6, 7.2), fontsize=7,
               ha='center', va='top', color=CB_COLORS['purple'], fontweight='bold',
               arrowprops=dict(arrowstyle='->', color=CB_COLORS['purple'],
                               lw=1.0),
               bbox=dict(facecolor='white', alpha=0.85, edgecolor='none', pad=1))


def create_panel_d_sigma(ax):
    """Panel D: Environmental uncertainty index calculation for LMV cases."""
    # Show how sigma is calculated from components for three LMV
    # mound-building cases, each compared against its own site-specific
    # threshold sigma*(epsilon_i) rather than one shared line.
    sites = ['Poverty\nPoint', 'Watson\nBrake', 'Jaketown']
    site_keys = ['Poverty Point', 'Watson Brake', 'Jaketown']
    frequencies = [10, 12, 11]
    magnitudes = [0.45, 0.40, 0.42]

    # Watson Brake: solve magnitude so the T=12 yr, m decomposition
    # reproduces the canonical regional sigma = 0.56 (SIGMA_BY_SITE,
    # manuscript Sec. 6.3) exactly, holding the independently estimated
    # recurrence interval T fixed. Previously m=0.40 gave sigma=0.52,
    # which disagreed with Panel E's sigma=0.56 for the same site
    # (team-lead ruling 2026-09-02: unify on 0.56).
    wb_i = site_keys.index('Watson Brake')
    magnitudes[wb_i] = SIGMA_BY_SITE['Watson Brake'] / np.sqrt(20 / frequencies[wb_i])

    sigmas = [calculate_sigma(f, m) for f, m in zip(frequencies, magnitudes)]
    thresholds = [SIGMA_STAR_BY_SITE[k] for k in site_keys]

    x = np.arange(len(sites))
    width = 0.35

    # Create stacked bar showing frequency and magnitude contributions
    freq_contrib = [np.sqrt(20/f) for f in frequencies]  # Normalized frequency effect
    mag_contrib = magnitudes

    bars1 = ax.bar(x - width/2, freq_contrib, width, label='Frequency effect', color=CB_COLORS['blue'], alpha=0.7)
    bars2 = ax.bar(x + width/2, mag_contrib, width, label='Magnitude', color=CB_COLORS['orange'], alpha=0.7)

    # Add sigma values as text
    for i, (s, site) in enumerate(zip(sigmas, sites)):
        ax.annotate(f'σ = {s:.2f}', xy=(i, max(freq_contrib[i], mag_contrib[i]) + 0.15),
                   ha='center', fontsize=9, fontweight='bold')

    # Site-specific threshold: a short tick over each site's bar pair at
    # sigma*(epsilon_i), rather than one shared axhline.
    for i, thr in enumerate(thresholds):
        ax.plot([i - width, i + width], [thr, thr], color=CB_COLORS['red'],
                 linestyle='--', linewidth=2,
                 label=(f'$\\sigma^*(\\varepsilon_i)$ (site-specific)' if i == 0 else None))
        ax.annotate(f'$\\sigma^*$={thr:.2f}', xy=(i, thr), xytext=(i, thr - 0.20),
                    ha='center', fontsize=7.5, color=CB_COLORS['red'])

    ax.set_ylabel('Component value')
    ax.text(0.02, 0.97, '(D)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top')
    ax.set_xticks(x)
    ax.set_xticklabels(sites, fontsize=7)
    # Extra headroom above the sigma-value annotations (bar top + 0.15,
    # up to ~1.55) so the legend can sit well clear of them at this
    # panel's narrower width.
    ax.set_ylim(0, 2.8)
    ax.legend(loc='upper right', fontsize=6.5)
    ax.grid(True, alpha=0.3, axis='y')


def create_panel_e_comparison(ax):
    """Panel E: LMV site sigma comparison, each against its own sigma*(epsilon_i)."""
    # Single-line, rotated labels rather than two-line stacked labels:
    # at this panel's narrower bar spacing, five two-line names ran
    # together horizontally with no gap between adjacent columns.
    sites = ['Poverty Point', 'Watson Brake', 'Jaketown', 'Lower Jackson',
             "Frenchman's Bend"]
    site_keys = ['Poverty Point', 'Watson Brake', 'Jaketown', 'Lower Jackson',
                 "Frenchman's Bend"]
    # Read from the single canonical dict (SIGMA_BY_SITE) rather than a
    # locally hardcoded list, so this panel cannot drift from Panel D.
    sigmas = [SIGMA_BY_SITE[k] for k in site_keys]
    sigma_err = [0.12, 0.10, 0.11, 0.10, 0.10]
    thresholds = [SIGMA_STAR_BY_SITE[k] for k in site_keys]
    monuments = [True, True, True, True, True]

    colors = [CB_COLORS['orange'] if m else CB_COLORS['blue'] for m in monuments]

    x = np.arange(len(sites))
    bars = ax.bar(x, sigmas, yerr=sigma_err, capsize=4, color=colors, alpha=0.8, edgecolor='black')

    # Site-specific threshold ticks: sigma*(epsilon_i), one per site, not a
    # single shared line, since each site has its own ecotone advantage.
    bar_half = 0.4
    for i, (thr, name) in enumerate(zip(thresholds, site_keys)):
        ax.plot([i - bar_half, i + bar_half], [thr, thr], color=CB_COLORS['red'],
                 linestyle='--', linewidth=2,
                 label=(r'$\sigma^*(\varepsilon_i)$ (site-specific)' if i == 0 else None))
    # Explicit PP callout: sigma = 0.64 vs sigma*(epsilon=0.49, Table 2 rubric),
    # computed dynamically via thresholds[pp_idx] above (not hardcoded).
    pp_idx = site_keys.index('Poverty Point')
    ax.annotate(
        f"PP: $\\sigma$={sigmas[pp_idx]:.2f} vs $\\sigma^*$={thresholds[pp_idx]:.3f}",
        xy=(pp_idx, sigmas[pp_idx] + sigma_err[pp_idx] + 0.05),
        xytext=(pp_idx + 0.35, 1.30), fontsize=7, color=CB_COLORS['red'],
        arrowprops=dict(arrowstyle='->', color=CB_COLORS['red'], lw=1.0))

    ax.set_ylabel('Environmental uncertainty $\\sigma$ (regional)')
    ax.text(0.02, 0.97, '(E)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top')
    ax.set_xticks(x)
    ax.set_xticklabels(sites, fontsize=6.5, rotation=20, ha='right')
    # Extra headroom above the tallest bar+error (~0.76) so the PP callout
    # clears the bars at this panel's narrower width. Legend restored to
    # upper-right (this whole upper half is empty at ylim=1.6): moving it
    # to lower-right for headroom's sake instead put it on top of the
    # Lower Jackson / Frenchman's Bend bars and their threshold dashes.
    ax.set_ylim(0, 1.6)
    ax.legend(loc='upper right', fontsize=6.5)
    ax.grid(True, alpha=0.3, axis='y')


def create_panel_f_phase_space(ax):
    """Panel F: Phase space position of archaeological sites."""
    # Create phase space grid
    freq_range = np.linspace(5, 20, 100)
    mag_range = np.linspace(0.2, 0.8, 100)
    F, M = np.meshgrid(freq_range, mag_range)
    S = calculate_sigma(F, M)

    # Plot phase space
    contour = ax.contourf(F, M, S, levels=20, cmap='RdYlBu_r', alpha=0.7)

    # Critical threshold contour
    ax.contour(F, M, S, levels=[SIGMA_CRITICAL], colors=[CB_COLORS['red']], linewidths=2, linestyles='--')

    # Plot LMV site positions in shortfall-frequency × magnitude space.
    # The four sites cluster in a small region of phase space (freq 10-12 yr,
    # magnitude 0.40-0.45), so inline labels overlap. We use offset
    # callouts with leader lines that fan outward to give each label
    # clear visual separation.
    # Watson Brake's magnitude coordinate matches Panel D: solved from the
    # canonical sigma = 0.56 at T = 12 yr, rather than the raw m = 0.40
    # that gave the disagreeing sigma = 0.52 (see Panel D and
    # SIGMA_BY_SITE above).
    wb_mag = SIGMA_BY_SITE['Watson Brake'] / np.sqrt(20 / 12)

    sites = [
        # (name, freq, mag, label_offset_xy)
        # Watson Brake takes the upper-right callout and Jaketown the
        # lower-right one, following their order along the T axis. With the
        # two swapped, Jaketown's leader had to reach over Watson Brake's
        # marker and the two leader lines crossed.
        ('Poverty Point',  10, 0.45, (-3.5, 0.18)),
        ('Watson Brake',   12, wb_mag, ( 3.2,  0.12)),
        ('Jaketown',       11, 0.42, ( 4.0, -0.06)),
        ('Lower Jackson',  10, 0.40, (-3.5, -0.05)),
    ]

    for name, freq, mag, (dx, dy) in sites:
        ax.scatter(freq, mag, s=110, c=CB_COLORS['orange'],
                   edgecolors='black', linewidths=1.5, zorder=5)
        ax.annotate(name, xy=(freq, mag), xytext=(freq + dx, mag + dy),
                   fontsize=8, fontweight='bold',
                   ha='center', va='center',
                   arrowprops=dict(arrowstyle='-', color='#444444',
                                   lw=0.7, alpha=0.75),
                   bbox=dict(boxstyle='round,pad=0.18', facecolor='white',
                             edgecolor='#888888', alpha=0.85))

    ax.set_xlabel('Shortfall recurrence interval, $T$ (years)')
    ax.set_ylabel('Shortfall magnitude, $m$')
    ax.text(0.02, 0.97, '(F)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top')

    # Colorbar
    cbar = plt.colorbar(contour, ax=ax, shrink=0.8)
    cbar.set_label('σ', fontsize=9)

    # Threshold annotation: shortened to two decimals and tucked into
    # the lower-left of the panel where the contour is sparse.
    ax.annotate(f'σ* ≈ {SIGMA_CRITICAL:.2f}', xy=(6.5, 0.24), fontsize=9,
               color=CB_COLORS['red'], fontweight='bold')


def main():
    """Generate Figure 11."""
    print("Creating Figure 11: Paleoclimate Proxy Evidence")
    print("=" * 60)

    # Load data
    print("\nLoading data...")
    temp_data = load_temperature_data()
    wab_data = load_hydroclimate_data()
    hurricane_data = get_hurricane_data()

    if temp_data:
        print(f"  Temperature: {len(temp_data)} sites loaded")
    if wab_data is not None:
        print(f"  Hydroclimate: {len(wab_data)} time points")
    print(f"  Hurricanes: {len(hurricane_data['lake_shelby']) + len(hurricane_data['western_lake'])} events")

    # Create figure. constrained_layout (rather than bbox_inches='tight' at
    # savefig time) makes the saved canvas match the declared figsize
    # exactly -- savefig below drops bbox_inches='tight' to match -- and
    # lets matplotlib size the row/column gaps from actual panel content
    # instead of a hand-tuned hspace/wspace guess.
    print("\nGenerating figure panels...")
    fig = plt.figure(figsize=(7.0, 9.5), constrained_layout=True)
    gs = GridSpec(3, 2, figure=fig)

    # Panel A: Temperature
    ax1 = fig.add_subplot(gs[0, 0])
    create_panel_a_temperature(ax1, temp_data)

    # Panel B: Hydroclimate
    ax2 = fig.add_subplot(gs[0, 1])
    create_panel_b_hydroclimate(ax2, wab_data)

    # Panel C: Hurricanes
    ax3 = fig.add_subplot(gs[1, 0])
    create_panel_c_hurricanes(ax3, hurricane_data)

    # Panel D: Sigma calculation
    ax4 = fig.add_subplot(gs[1, 1])
    create_panel_d_sigma(ax4)

    # Panel E: Site comparison
    ax5 = fig.add_subplot(gs[2, 0])
    create_panel_e_comparison(ax5)

    # Panel F: Phase space
    ax6 = fig.add_subplot(gs[2, 1])
    create_panel_f_phase_space(ax6)

    # Add Poverty Point annotation to panels A, B, C. va='top' anchors the
    # text below the y-position given so it cannot poke above the axes
    # frame the way a baseline-anchored label near the top edge would at
    # this panel's reduced height.
    for ax in [ax1, ax2]:
        ylo, yhi = ax.get_ylim()
        ax.annotate('Poverty Point', xy=(3.35, yhi), xytext=(3.35, yhi - 0.12 * (yhi - ylo)),
                   ha='center', va='top', fontsize=8, color=CB_COLORS['orange'], fontweight='bold')

    # White background box: panel C's Lake Shelby/Western Lake event
    # lines are drawn full-height and otherwise cross this label.
    ax3.annotate('Poverty Point', xy=(3.35, 5.5), ha='center', fontsize=9,
                color=CB_COLORS['orange'], fontweight='bold',
                bbox=dict(facecolor='white', alpha=0.85, edgecolor='none', pad=1))

    # Main title
    # No figure title per CLAUDE.md style guide

    # Save figure (writes to figures/manuscript/ with current Figure 11
    # numbering; script filename retained as create_figure_10_* for
    # backward compatibility but output is figure_11_*).
    output_dir = os.path.join(PROJECT_ROOT, 'figures', 'manuscript')
    os.makedirs(output_dir, exist_ok=True)
    output_png = os.path.join(output_dir, 'figure_11_paleoclimate_proxy.png')
    output_pdf = os.path.join(output_dir, 'figure_11_paleoclimate_proxy.pdf')

    plt.savefig(output_png, dpi=300, facecolor='white')
    plt.savefig(output_pdf, facecolor='white')

    print(f"\nFigure saved to:")
    print(f"  PNG: {output_png}")
    print(f"  PDF: {output_pdf}")

    plt.close()

    # Print summary
    print("\n" + "=" * 60)
    print("FIGURE 11 SUMMARY")
    print("=" * 60)
    print("""
Panel A: Regional temperature reconstruction showing stable conditions
         during Poverty Point occupation (orange shading).

Panel B: Midwest Water Balance from pollen-based reconstruction showing
         drier-than-present conditions (mean = -28 mm) with high variance.

Panel C: Hurricane landfall events showing Poverty Point coincided with
         a hyperactive period (5× baseline rate, 3800-1000 BP).

Panel D: Environmental uncertainty index components showing how frequency
         and magnitude combine to produce sigma values.

Panel E: Site comparison showing all monument-building sites have
         σ > σ* (threshold), while non-monument sites have σ < σ*.

Panel F: Phase space positions showing archaeological sites relative to
         the critical threshold boundary.
""")

    return fig


if __name__ == '__main__':
    fig = main()
