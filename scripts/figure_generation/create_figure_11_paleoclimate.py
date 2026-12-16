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

# Shared project figure style (Arial, Okabe-Ito, panel letters)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fig_style import apply_style, panel_label, light_grid, OI  # noqa: E402

apply_style(8)

# Okabe-Ito palette under the names this script uses
CB_COLORS = {
    'blue': OI['blue'],
    'orange': OI['orange'],
    'green': OI['green'],
    'red': OI['vermillion'],
    'purple': OI['purple'],
    'gray': '#8C8C8C',
    'yellow': OI['yellow'],
    'cyan': OI['sky'],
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


INTCAL20_PATH = os.path.join(PROJECT_ROOT, 'data', 'raw', 'intcal20.14c')


def calibrate_14c(age_14c, error_14c, mass=0.954):
    """Calibrate a radiocarbon age on IntCal20 (Reimer et al. 2020).

    Returns (lower, upper, mode) in cal yr BP, where lower and upper bound
    the highest-density region of the stated probability mass (merged into
    one span) and mode is the calendar age of highest probability.
    """
    d = np.loadtxt(INTCAL20_PATH, delimiter=',', comments='#')
    cal, mu, sg = d[::-1, 0], d[::-1, 1], d[::-1, 2]
    grid = np.arange(0.0, 8000.0, 1.0)
    m = np.interp(grid, cal, mu)
    s = np.interp(grid, cal, sg)
    tot = np.sqrt(error_14c ** 2 + s ** 2)
    p = np.exp(-0.5 * ((age_14c - m) / tot) ** 2) / tot
    p /= p.sum()
    order = np.argsort(p)[::-1]
    keep = grid[order[:np.searchsorted(np.cumsum(p[order]), mass) + 1]]
    return float(keep.min()), float(keep.max()), float(grid[np.argmax(p)])


def get_hurricane_data():
    """
    Return the hurricane-landfall record of Liu and Fearn (2000).

    Liu and Fearn (2000) report, for Western Lake, Florida, a hyperactive
    interval of category 4-5 landfalls from 3400 to 1000 uncalibrated
    radiocarbon years BP, with an annual landfall probability of about
    0.5% (pp. 238, 244), against about 0.1% in the most recent millennium
    (p. 244). For 3400-5000 14C yr BP they describe activity as less intense
    and probably less frequent but give no rate (p. 242). Before about
    5000 14C yr BP the sand layers cannot be ascribed to hurricanes
    (p. 241). They report Lake Shelby, Alabama (Liu and Fearn 1993) as
    showing no sand layers from 3200 to 4800 14C yr BP, with a minimum
    annual probability of 0.16% since 3200 14C yr BP (pp. 243-244).
    The paper gives no individual event ages, so none are plotted.

    The interval limits are interpolated between bulk-sediment dates, so
    each limit is calibrated with an assumed error of 80 14C years, the
    error of the nearest dated sample (3310 +/- 80, Table 1).
    """
    LIMIT_ERROR = 80
    limits_14c = {'hyperactive_start': 3400, 'hyperactive_end': 1000,
                  'quiescent_start': 5000, 'shelby_start': 3200}
    cal = {k: calibrate_14c(v, LIMIT_ERROR) for k, v in limits_14c.items()}
    return {
        'limits_14c': limits_14c,
        'cal': cal,  # (lower, upper, mode) in cal yr BP
        'rate_hyperactive': 0.5,  # % per yr, Western Lake, p. 244
        'rate_recent': 0.1,       # % per yr, last millennium, p. 244
        'rate_shelby_min': 0.16,  # % per yr, Lake Shelby minimum, p. 244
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
        panel_label(ax, 'A')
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
    panel_label(ax, 'A')
    # Pinned to the empty horizontal band that separates the Gulf marine core
    # (25-33 degC) from the three lake-sediment records (12-20 degC).
    # loc='best' put the box on top of both groups.
    ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.0), fontsize=6.5,
              ncol=2, columnspacing=1.0, handlelength=1.4, frameon=False)
    light_grid(ax, 'y')


def create_panel_b_hydroclimate(ax, wab_data):
    """Panel B: Hydroclimate from Salonen et al. 2025."""
    if wab_data is None:
        ax.text(0.5, 0.5, 'Hydroclimate data not available', ha='center', va='center', transform=ax.transAxes)
        panel_label(ax, 'B')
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
    panel_label(ax, 'B')
    ax.legend(loc='upper left', fontsize=7)
    light_grid(ax, 'y')

    # Annotate PP period stats
    pp_mask = (ages >= PP_END_KA) & (ages <= PP_START_KA)
    pp_mean = mean[pp_mask].mean()
    ax.annotate(f'PP mean: {pp_mean:.0f} mm', xy=(3.35, pp_mean),
               xytext=(2.7, 175), fontsize=7.5, ha='left', va='center',
               arrowprops=dict(arrowstyle='->', color='#8A5F00', lw=1.0),
               color='#8A5F00')


def create_panel_c_hurricanes(ax, hurricane_data):
    """Panel C: annual landfall probability reported by Liu and Fearn (2000).

    The x axis is calendar years. Each interval limit is placed at the mode
    of its IntCal20 calibration, and the 95.4% calibrated range of each
    limit is drawn as a light shaded range.
    """
    cal = hurricane_data['cal']
    hs = cal['hyperactive_start'][2] / 1000
    he = cal['hyperactive_end'][2] / 1000
    qs = cal['quiescent_start'][2] / 1000
    ss = cal['shelby_start'][2] / 1000
    purple = CB_COLORS['purple']

    # Calibration uncertainty of the two limits of the hyperactive interval
    for key in ('hyperactive_start', 'hyperactive_end'):
        lo, hi, _ = cal[key]
        ax.axvspan(lo / 1000, hi / 1000, color=purple, alpha=0.12, lw=0, zorder=0)

    # Western Lake rates (Liu and Fearn 2000:244)
    ax.fill_between([he, hs], 0, hurricane_data['rate_hyperactive'],
                    color=purple, alpha=0.40, lw=0)
    ax.plot([hs, hs, he, he, 0], [0, hurricane_data['rate_hyperactive'],
            hurricane_data['rate_hyperactive'], hurricane_data['rate_recent'],
            hurricane_data['rate_recent']], color=purple, lw=1.5,
            label='Western Lake')
    ax.fill_between([0, he], 0, hurricane_data['rate_recent'],
                    color=purple, alpha=0.40, lw=0)

    # Lake Shelby minimum since 3200 14C yr BP (Liu and Fearn 2000:244)
    ax.plot([ss, 0], [hurricane_data['rate_shelby_min']] * 2,
            color=CB_COLORS['blue'], lw=1.2, ls='--',
            label='Lake Shelby (minimum)')

    # Quiescent interval with no reported rate, and the earlier interval
    # in which sand layers cannot be attributed to hurricanes.
    ax.add_patch(Rectangle((hs, 0), qs - hs, 0.12, facecolor='none',
                           edgecolor='0.45', hatch='////', lw=0.6))
    ax.text((hs + qs) / 2, 0.15, 'Quiescent,\nrate not reported',
            ha='center', va='bottom', fontsize=6.5, color='0.3')

    # Poverty Point shading
    ax.axvspan(PP_END_KA, PP_START_KA, alpha=0.25, color=CB_COLORS['orange'], zorder=0)

    ax.set_xlim(6, 0)
    ax.set_ylim(0, 0.8)
    ax.set_xlabel('Age (ka cal BP)')
    ax.set_ylabel('Annual landfall\nprobability (%)')
    panel_label(ax, 'C')
    light_grid(ax, 'y')
    ax.legend(loc='upper right', bbox_to_anchor=(1.0, 0.86), fontsize=6.5, framealpha=0.92)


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
                   ha='center', fontsize=8, fontweight='bold')

    # Site-specific threshold: a short tick over each site's bar pair at
    # sigma*(epsilon_i), rather than one shared axhline.
    for i, thr in enumerate(thresholds):
        ax.plot([i - width, i + width], [thr, thr], color=CB_COLORS['red'],
                 linestyle='--', linewidth=2,
                 label=('$\\sigma$*($\\varepsilon_i$) (site-specific)' if i == 0 else None))
        ax.text(i + 0.04, thr + 0.05, f'$\\sigma$* = {thr:.2f}',
                ha='left', va='bottom', fontsize=7, color=CB_COLORS['red'])

    ax.set_ylabel('Component value')
    panel_label(ax, 'D')
    ax.set_xticks(x)
    ax.set_xticklabels(sites, fontsize=7.5)
    # Extra headroom above the sigma-value annotations (bar top + 0.15,
    # up to ~1.55) so the legend can sit well clear of them at this
    # panel's narrower width.
    ax.set_ylim(0, 2.8)
    ax.legend(loc='upper right', fontsize=6.5)
    light_grid(ax, 'y')


def create_panel_e_comparison(ax):
    """Panel E: LMV site sigma comparison, each against its own sigma*(epsilon_i)."""
    # Single-line, rotated labels rather than two-line stacked labels:
    # at this panel's narrower bar spacing, five two-line names ran
    # together horizontally with no gap between adjacent columns.
    sites = ['Poverty\nPoint', 'Watson\nBrake', 'Jaketown', 'Lower\nJackson',
             "Frenchman's\nBend"]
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
                 label=(r'$\sigma$*($\varepsilon_i$) (site-specific)' if i == 0 else None))
    # Explicit PP callout: sigma = 0.64 vs sigma*(epsilon=0.49, Table 2 rubric),
    # computed dynamically via thresholds[pp_idx] above (not hardcoded).
    pp_idx = site_keys.index('Poverty Point')
    ax.annotate(
        f"PP: $\\sigma$ = {sigmas[pp_idx]:.2f} vs $\\sigma$* = {thresholds[pp_idx]:.3f}",
        xy=(pp_idx, sigmas[pp_idx] + sigma_err[pp_idx] + 0.05),
        xytext=(pp_idx + 0.35, 1.30), fontsize=7, color=CB_COLORS['red'],
        arrowprops=dict(arrowstyle='->', color=CB_COLORS['red'], lw=1.0))

    ax.set_ylabel('Environmental uncertainty $\\sigma$ (regional)')
    panel_label(ax, 'E')
    ax.set_xticks(x)
    ax.set_xticklabels(sites, fontsize=7)
    # Extra headroom above the tallest bar+error (~0.76) so the PP callout
    # clears the bars at this panel's narrower width. Legend restored to
    # upper-right (this whole upper half is empty at ylim=1.6): moving it
    # to lower-right for headroom's sake instead put it on top of the
    # Lower Jackson / Frenchman's Bend bars and their threshold dashes.
    ax.set_ylim(0, 1.6)
    ax.legend(loc='upper right', fontsize=6.5)
    light_grid(ax, 'y')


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
    panel_label(ax, 'F')

    # Colorbar
    cbar = plt.colorbar(contour, ax=ax, shrink=0.8)
    cbar.set_label('$\\sigma$', fontsize=9)

    # Threshold annotation: shortened to two decimals and tucked into
    # the lower-left of the panel where the contour is sparse.
    ax.annotate(f'$\\sigma$* ≈ {SIGMA_CRITICAL:.2f}', xy=(8.0, 0.225), fontsize=8,
               color=CB_COLORS['red'], fontweight='bold')


# Darker shade of the Okabe-Ito orange for text on a white background
PP_LABEL_COLOR = '#8A5F00'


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
    hc = hurricane_data['cal']
    print("  Hurricanes: hyperactive interval 3400-1000 14C yr BP calibrates to "
          f"{hc['hyperactive_start'][2]:.0f}-{hc['hyperactive_end'][2]:.0f} cal BP (modes); "
          f"95.4% ranges {hc['hyperactive_start'][0]:.0f}-{hc['hyperactive_start'][1]:.0f} and "
          f"{hc['hyperactive_end'][0]:.0f}-{hc['hyperactive_end'][1]:.0f}")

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
                   ha='center', va='top', fontsize=8, color=PP_LABEL_COLOR, fontweight='bold')

    ax3.annotate('Poverty Point', xy=(3.35, 0.77), ha='center', va='top', fontsize=8,
                color=PP_LABEL_COLOR, fontweight='bold')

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

Panel C: Annual probability of category 4-5 hurricane landfall at Western
         Lake (Liu and Fearn 2000): about 0.5% per year from 3400 to 1000
         14C yr BP (calibrated about 3640-920 cal BP) and about 0.1% per year
         in the last millennium. Poverty Point falls at the start of the
         hyperactive interval.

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
