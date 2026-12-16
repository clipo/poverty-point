"""
Seasonal phenology of resource peaks in the Lower Mississippi Valley
====================================================================

Figure for §S7.5: visualizes the temporal staggering of resource peaks
across the four canoe-accessible drainages near Poverty Point, and the
extent to which each of the 11 LMV mound-building sites can integrate
those peaks within a 25 km terrestrial + ~1-day canoe catchment.

The argument: the framework's epsilon parameter encodes shortfall buffering
through *negative covariance* between local zone productivity and the
regional shortfall driver. Static Shannon-diversity proxies (qualitative,
geomorphic, EPA L4) measure raw zone count, not temporal staggering. A
site with four ecological zones whose productivity peaks all coincide in
fall has lower negative covariance than a site with three zones whose
peaks span fall, spring, and summer. This figure makes that distinction
visible.

Sources for resource phenology:

- Hardwood mast (hickory, pecan, acorn): coded Sep-Nov. The window is the
  authors' coding of the fall nut season. Jackson (1986) gives no such
  window. Ramenofsky (1991:163, Table 3) enters nuts at Cowpen Slough for
  September through December. Webb (1982:1, per the claims file; the PDF
  is not held) reports "fall and winter provide acorns and other nuts."

- Spring fish spawning runs (drum, gar, buffalo, catfish): peaks Feb-May.
  Webb (1982:18) reports "spring and summer offer ... most varieties of
  fish and crustaceans." PP fauna is fish-dominated (Jackson 1986).

- Summer freshwater mussels and aquatic plants (lotus, cattail): peaks
  May-Aug. Webb (1982) inventories mussel and aquatic plant resources for
  the LMV.

- Falling-water aquatic concentration (oxbow shrinkage, fish trapping in
  cutoff lakes): peaks Aug-Oct. Standard LMV hydrographic phenology
  documented in fish-weir ethnography.

- Migratory waterfowl on the Mississippi Flyway: peaks Sep-Dec (fall
  migration) and Feb-Apr (spring migration). Webb (1982:18) reports
  "millions of migratory waterfowl, ducks, geese, swans, pigeons, filled
  the Mississippi central flyway, cutoff lakes, and the coastal areas."

Site catchment access is coded conservatively from published site
descriptions (Saunders et al. 2005 for Watson Brake and Frenchman's
Bend; Jackson 1981 for J.W. Copes; Sassaman 2005 for Caney and Insley;
Ward et al. 2022 for Jaketown; Webb 1982 for site hierarchy generally).
The five access categories are: hardwood mast (HM), spring fish spawn
(SFS), summer aquatic (SA), falling-water aquatic (FWA), waterfowl
flyway (WF). A site is coded as having access to a peak if its 25 km
terrestrial buffer plus ~1-day canoe radius spans the relevant zone.
The independence count (Panel B) is the number of *independent* peak
windows: peaks driven by different climate mechanisms, so multi-drainage
access is needed for high counts.

Output: figures/manuscript/figure_14_seasonal_phenology.{png,pdf}
"""
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib import gridspec

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig_style import apply_style, panel_label, OI  # noqa: E402

apply_style(9)

# Resolved from __file__, not relative to the working directory: every other
# figure script does this, and a relative path silently wrote the figure to
# whatever directory the script happened to be launched from.
OUTPUT_DIR = Path(__file__).resolve().parents[2] / 'figures' / 'manuscript'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Resource peaks: name, short label, color, peak-month range (Jan=1)
RESOURCE_PEAKS = [
    ('Hardwood mast (hickory, acorn, pecan)',           'HM',  OI['orange'], (9, 11)),
    ('Spring fish spawn (drum, gar, buffalo, catfish)', 'SFS', OI['blue'], (2, 5)),
    ('Summer aquatic (mussels, lotus, cattail)',        'SA',  OI['green'], (5, 8)),
    ('Falling-water aquatic concentration',             'FWA', '#5B3A9B', (8, 10)),
    ('Migratory waterfowl (fall + spring)',             'WF',  OI['purple'], (9, 12)),
    ('Migratory waterfowl (spring)',                    'WF',  OI['purple'], (2, 4)),
]

# Site name, parish, # independent drainages, peak-access flags
# Flags tuple order: (HM, SFS, SA, FWA, WF)
# 1.0 = full access; 0.5 = partial / single-drainage limited; 0.0 = absent
SITES = [
    ('Poverty Point',     'WC',     4, (1.0, 1.0, 1.0, 1.0, 1.0)),  # 4-drainage confluence
    ('Lower Jackson',     'WC',     1, (1.0, 0.5, 0.5, 0.5, 1.0)),  # Macon Ridge, shares PP setting
    ('Watson Brake',      'OU',     1, (1.0, 0.5, 0.5, 0.5, 0.5)),  # Bayou Bartholomew + terrace
    ('Frenchman\'s Bend', 'OU',     1, (1.0, 0.5, 0.5, 0.0, 0.5)),  # Ouachita tributary near Monroe
    ('Caney',             'CT',     1, (1.0, 0.0, 0.5, 0.0, 0.5)),  # Sicily Island Hills, small tributary
    ('Insley',            'FR',     1, (1.0, 0.5, 0.5, 0.0, 0.5)),  # Macon Ridge / Boeuf margin
    ('Cowpen Slough',     'CT',     1, (0.0, 1.0, 1.0, 0.5, 0.5)),  # Catahoula Basin floodplain only; no upland (§6.5)
    ('J.W. Copes',        'MA',     1, (1.0, 1.0, 1.0, 0.5, 0.5)),  # Tensas Basin + Macon Ridge upland (§6.5)
    ('Jaketown',          'HU',     1, (1.0, 1.0, 0.5, 0.5, 1.0)),  # Yazoo Basin meander belt + Loess Hills
    ('Claiborne',         'HA',     1, (0.0, 0.5, 0.5, 0.0, 1.0)),  # Pearl River mouth (marine-estuarine)
    ('Cedarland',         'HA',     1, (0.0, 0.5, 0.5, 0.0, 1.0)),  # adjacent to Claiborne
]


def _draw_phenology_strip(ax, peaks, ylabel_size=8):
    """Top panel: month-by-month resource phenology calendar."""
    ax.set_xlim(0.5, 12.5)
    ax.set_ylim(-0.5, len(peaks) - 0.5)
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'],
                       fontsize=8)
    ax.set_yticks(range(len(peaks)))
    # The two migratory-waterfowl rows share the short code 'WF', which keys
    # the access categories used by panel B, so they cannot be renamed there.
    # Disambiguate them here by their migration season instead of printing
    # 'WF' twice with nothing to tell the rows apart.
    # Spelled out on the axis, with the short code that the access coding
    # (docstring, section S16) uses in parentheses.
    full = {'HM': 'Hardwood mast', 'SFS': 'Spring fish spawn',
            'SA': 'Summer aquatic', 'FWA': 'Falling-water aquatic',
            'WF': 'Waterfowl'}
    tick_labels = []
    for p_name, p_code, _, _ in peaks:
        if sum(1 for q in peaks if q[1] == p_code) > 1:
            season = 'fall' if 'fall' in p_name.lower() else 'spring'
            tick_labels.append(f"{full[p_code]}, {season} ({p_code})")
        else:
            tick_labels.append(f"{full[p_code]} ({p_code})")
    ax.set_yticklabels(tick_labels, fontsize=ylabel_size)
    ax.invert_yaxis()
    for i, (name, label, color, (m_start, m_end)) in enumerate(peaks):
        ax.add_patch(Rectangle((m_start - 0.4, i - 0.35),
                               (m_end - m_start) + 0.8, 0.7,
                               facecolor=color, edgecolor='black',
                               linewidth=0.6))
    ax.grid(axis='x', color='#E3E3E3', linewidth=0.5)
    ax.set_axisbelow(True)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)


def _draw_site_matrix(ax, sites, peaks):
    """Middle panel: site x month matrix; cell value is # of accessible peaks."""
    n_sites = len(sites)
    matrix = np.zeros((n_sites, 12))
    # Collapse spring + fall waterfowl into a single category
    peak_indices_by_label = {}
    for k, (_, label, _, _) in enumerate(peaks):
        peak_indices_by_label.setdefault(label, []).append(k)
    n_categories = len(peak_indices_by_label)

    label_order = list(peak_indices_by_label.keys())
    for i, (name, _, _, flags) in enumerate(sites):
        for cat_idx, label in enumerate(label_order):
            access = flags[cat_idx]
            for k in peak_indices_by_label[label]:
                _, _, _, (m_start, m_end) = peaks[k]
                for m in range(m_start, m_end + 1):
                    matrix[i, m - 1] += access
    im = ax.imshow(matrix, aspect='auto', cmap='YlOrBr',
                   vmin=0, vmax=n_categories,
                   extent=(0.5, 12.5, n_sites - 0.5, -0.5))
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'],
                       fontsize=8)
    ax.set_yticks(range(n_sites))
    ax.set_yticklabels([s[0] for s in sites], fontsize=8)
    ax.set_xlim(0.5, 12.5)
    ax.set_ylim(n_sites - 0.5, -0.5)
    return im, matrix


def _mc_perturb_weights(sites, n_draws=1000, perturb_sd=0.10, rng=None):
    """Monte Carlo perturbation of per-peak access weights.

    For each draw, perturb each non-zero access flag by N(0, perturb_sd)
    truncated to [0, 1]. Recompute the weighted sum and the per-site rank.
    Return per-site (mean, sd) of the sum and (mean, lo, hi) of the rank.
    """
    import numpy as np
    rng = rng or np.random.default_rng(42)
    n_sites = len(sites)
    sums = np.zeros((n_draws, n_sites))
    ranks = np.zeros((n_draws, n_sites), dtype=int)
    for d in range(n_draws):
        for i, (_, _, _, flags) in enumerate(sites):
            perturbed = []
            for f in flags:
                if f == 0:
                    perturbed.append(0.0)
                else:
                    p = f + rng.normal(0.0, perturb_sd)
                    perturbed.append(float(np.clip(p, 0.0, 1.0)))
            sums[d, i] = sum(perturbed)
        ranks[d] = (-sums[d]).argsort().argsort() + 1
    return {
        'mean': sums.mean(axis=0),
        'sd': sums.std(axis=0, ddof=1),
        'rank_mean': ranks.mean(axis=0),
        'rank_lo': np.percentile(ranks, 2.5, axis=0),
        'rank_hi': np.percentile(ranks, 97.5, axis=0),
    }


def _draw_independence_bars(ax, sites):
    """Right panel: weighted peak-access sum per site, with MC error bars.

    The y-axis is shared with the site x month matrix; the matrix uses
    imshow extent to put row 0 at the top, so we must NOT call
    invert_yaxis here (that would double-invert the shared axis).

    Metric is the sum of per-peak access fractions (each in {0.0, 0.5,
    1.0}) across the five peak windows, max value 5.0. The weighted
    sum preserves graded discrimination between sites that all clear a
    binary access threshold; full access contributes 1.0 per peak,
    partial (single-drainage) access contributes 0.5.

    Error bars show ±1 SD across 1,000 Monte Carlo draws in which each
    non-zero access flag is perturbed by N(0, 0.10) truncated to [0, 1],
    bracketing the rank-order sensitivity to coding choices.
    """
    weighted = [sum(flags) for _, _, _, flags in sites]
    mc = _mc_perturb_weights(sites)
    bars = ax.barh(range(len(sites)), weighted, color='#999999',
                   edgecolor='black', linewidth=0.6,
                   xerr=mc['sd'], error_kw={'capsize': 2.5, 'elinewidth': 0.9,
                                            'ecolor': '#222222'})
    for i, w in enumerate(weighted):
        ax.text(w + mc['sd'][i] + 0.30, i, f'{w:.1f}', va='center', fontsize=8)
    pp_idx = next(i for i, s in enumerate(sites) if s[0] == 'Poverty Point')
    bars[pp_idx].set_facecolor(OI['vermillion'])
    # Hide this panel's y labels only. set_yticks([]) clears the shared
    # Locator, which also strips the site names from panel B.
    ax.tick_params(axis='y', labelleft=False, left=False)
    ax.set_xlim(0, 6.6)  # room for the value labels at the bar ends
    ax.set_xticks([0, 1, 2, 3, 4, 5])
    # Shortened: the full phrasing is wider than this narrow panel at 7 in
    # and was clipped at the figure edge.
    ax.set_xlabel('Weighted peak-access\nsum (max 5.0)',
                  fontsize=8)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.grid(axis='x', color='#E3E3E3', linewidth=0.5)
    ax.set_axisbelow(True)
    # Stash MC result on axes for downstream reporting
    ax._mc_result = mc


def main():
    # constrained layout with no tight savefig bbox, so the saved canvas is
    # exactly the declared 7 in (2100 px at 300 dpi).
    fig = plt.figure(figsize=(7.0, 6.4), layout='constrained')
    gs = gridspec.GridSpec(
        nrows=2, ncols=2,
        height_ratios=[1.1, 3.4],
        width_ratios=[3.2, 1.0],
        figure=fig,
    )

    ax_phen = fig.add_subplot(gs[0, 0])
    ax_mat = fig.add_subplot(gs[1, 0])
    ax_bar = fig.add_subplot(gs[1, 1], sharey=ax_mat)
    panel_label(ax_phen, 'A', x=0.0)
    _draw_phenology_strip(ax_phen, RESOURCE_PEAKS)

    panel_label(ax_mat, 'B', x=0.0)
    for sp in ax_mat.spines.values():
        sp.set_visible(True)
    im, _ = _draw_site_matrix(ax_mat, SITES, RESOURCE_PEAKS)
    cbar = plt.colorbar(im, ax=ax_mat, orientation='vertical',
                        fraction=0.025, pad=0.04, aspect=20)
    cbar.set_label('Resource peaks accessible (weighted)', fontsize=8)

    panel_label(ax_bar, 'C', x=0.0)
    _draw_independence_bars(ax_bar, SITES)

    # Written straight to the figure_15 stem the manuscript embeds. The
    # script used to write figure_14 and rely on a mv in the Makefile, which
    # is how the embedded render came to differ from the script's output.
    out_png = OUTPUT_DIR / 'figure_15_seasonal_phenology.png'
    out_pdf = OUTPUT_DIR / 'figure_15_seasonal_phenology.pdf'
    fig.savefig(out_png, dpi=300)
    fig.savefig(out_pdf)
    plt.close(fig)
    print(f'Saved: {out_png}')
    print(f'Saved: {out_pdf}')


if __name__ == '__main__':
    main()
