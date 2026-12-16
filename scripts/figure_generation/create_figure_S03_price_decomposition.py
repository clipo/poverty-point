#!/usr/bin/env python3
"""Figure S05: empirical Price-equation decomposition.

Plots the person-weighted Price decomposition of the year-on-year change in
the frequency of aggregating persons (2026-09-10 revision; external audit
finding 1). Bands persist, so a band-level decomposition with realized
lineage weights has no selection term; the person-weighted version uses each
band's realized per-capita growth n_i(t+1)/n_i(t) as its reproductive weight
and is exact: delta_p = S_person(t) + T_person(t). Panels A-C show
S_person(t), its cumulative sum, and the transmission term T_person(t) across
three scenarios (below, at, and above the maintenance threshold). Panel D
adds the expected-fitness selection index S_W(t), the quantity the earlier
figure plotted, which contrasts the two strategies' analytical expected
fitness and measures the pressure the fitness functions exert rather than a
realized reproductive component.

  - above sigma*: S_person is positive (aggregating persons out-reproduce)
  - below sigma*: S_person is negative
  - at sigma*: S_person is small, with the frequency held by transmission

Axis convention: the scenario targets are REGIONAL sigma (0.20, 0.434, 0.64);
realized regional means are read from the JSON and used in the panel legends.

Input: results/analysis/price_decomposition.json (stable path, written by
    scripts/analysis/run_price_decomposition.py under the canonical core;
    schema {core, git_head, n_reps, duration, burn_in, epsilon,
    magnitude_mean, scenarios: {name: {sigma_target, mean_sigma_regional,
    reps: [...]}}}).
Output: figures/supplemental/figure_S05_price_decomposition.{png,pdf}
    (numbered Figure S05 in the current Supplemental.md order).
"""
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from fig_style import apply_style, panel_label, OI, C_AGG, C_IND, light_grid  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
IN_PATH = PROJECT_ROOT / 'results' / 'analysis' / 'price_decomposition.json'
OUTPUT_DIR = PROJECT_ROOT / 'figures' / 'supplemental'

SCENARIO_ORDER = ['low_sigma', 'near_threshold', 'pp_scenario']
SCENARIO_POSITION = {
    'low_sigma': 'below $\\sigma^*$',
    'near_threshold': 'at $\\sigma^*$',
    'pp_scenario': 'above $\\sigma^*$, PP',
}
SCENARIO_COLOR = {
    'low_sigma': OI['sky'],
    'near_threshold': OI['gray'],
    'pp_scenario': OI['orange'],
}

apply_style(9)


def load_data():
    with open(IN_PATH) as f:
        payload = json.load(f)
    return payload, payload['scenarios'], int(payload['burn_in'])


def scenario_label(name, scen):
    """Legend text. Names the axis, as the other figures in the set do."""
    return (f"regional $\\sigma = {scen['mean_sigma_regional']:.3f}$ "
            f"({SCENARIO_POSITION[name]})")


def series_matrix(scen, key, burn_in):
    """Post-burn-in values on a common year grid: (n_reps, n_years), NaN-filled."""
    years = sorted({int(y) for r in scen['reps']
                    for y in r['decomposition']['year'] if y >= burn_in})
    mat = np.full((len(scen['reps']), len(years)), np.nan)
    index = {y: j for j, y in enumerate(years)}
    for i, r in enumerate(scen['reps']):
        d = r['decomposition']
        for y, v in zip(d['year'], d[key]):
            if y < burn_in or v is None or not np.isfinite(v):
                continue
            mat[i, index[int(y)]] = v
    return np.array(years, dtype=float), mat


def binned_by_replicate(scen, key, width=10):
    """Bin each replicate separately, then summarize across replicates.

    Returns (bin centers, mean across replicates, SD across replicates with
    ddof = 1). Binning within a replicate first, and only then taking the SD
    across the per-replicate bin means, makes the error bar the replicate
    spread the caption describes. Pooling every replicate-year in a bin and
    taking one SD, as this script did before, mixes replicate spread with
    within-bin year-to-year variation and overstates it.
    """
    per_rep = []
    all_years = []
    for r in scen['reps']:
        d = r['decomposition']
        ys, vs = [], []
        for y, v in zip(d['year'], d[key]):
            if v is None or not np.isfinite(v):
                continue
            ys.append(float(y))
            vs.append(float(v))
        if ys:
            per_rep.append((np.array(ys), np.array(vs)))
            all_years.append(max(ys))
    if not per_rep:
        return np.array([]), np.array([]), np.array([])

    bins = np.arange(0, max(all_years) + width + 1, width)
    centers, means, sds = [], [], []
    for b in range(1, len(bins)):
        lo, hi = bins[b - 1], bins[b]
        rep_means, rep_centers = [], []
        for ys, vs in per_rep:
            sel = (ys >= lo) & (ys < hi)
            if sel.any():
                rep_means.append(vs[sel].mean())
                rep_centers.append(ys[sel].mean())
        if not rep_means:
            continue
        centers.append(float(np.mean(rep_centers)))
        means.append(float(np.mean(rep_means)))
        sds.append(float(np.std(rep_means, ddof=1)) if len(rep_means) > 1
                   else np.nan)
    return np.array(centers), np.array(means), np.array(sds)


def _letter(ax, text):
    panel_label(ax, text.strip('()'), x=0.0, y=1.01)


def main():
    payload, scenarios, burn_in = load_data()
    print(f'Loaded {IN_PATH} (core {payload["core"]}, '
          f'{payload["n_reps"]} reps, burn-in {burn_in})')

    # constrained_layout, not bbox_inches='tight', so the saved canvas is
    # exactly the declared 7 in (2100 px at 300 dpi).
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 6.4), constrained_layout=True)
    ax_S, ax_cum = axes[0]
    ax_T, ax_bar = axes[1]

    # --- Panel A: per-year selection differential S(t), binned ---
    for name in SCENARIO_ORDER:
        scen = scenarios[name]
        mx, my, sy = binned_by_replicate(scen, 'selection_person')
        ax_S.errorbar(mx, my, yerr=sy, marker='o', markersize=3, capsize=2,
                      linewidth=1.2, elinewidth=0.7, color=SCENARIO_COLOR[name],
                      label=scenario_label(name, scen), alpha=0.9)
    ax_S.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.6)
    ax_S.axvline(burn_in, color=OI['gray'], linewidth=0.9, linestyle=':')
    ax_S.annotate('end of burn-in', xy=(burn_in, 1.01),
                  xycoords=('data', 'axes fraction'), ha='center', va='bottom',
                  color=OI['gray'], fontsize=7.5)
    ax_S.set_xlabel('Simulated year')
    ax_S.set_ylabel('Person-weighted selection $S_{person}(t)$')
    # Room below the lowest series for the shared scenario legend.
    lo_S, hi_S = ax_S.get_ylim()
    ax_S.set_ylim(lo_S - 0.55 * (hi_S - lo_S), hi_S)
    ax_S.legend(fontsize=7, loc='lower right', framealpha=0.9)
    _letter(ax_S, '(A)')

    # --- Panel B: cumulative sum of S(t) from burn-in onward ---
    finals = {}
    for name in SCENARIO_ORDER:
        scen = scenarios[name]
        years, mat = series_matrix(scen, 'selection_person', burn_in)
        cum = np.nancumsum(np.where(np.isfinite(mat), mat, 0.0), axis=1)
        med = np.median(cum, axis=0)
        lo = np.percentile(cum, 10, axis=0)
        hi = np.percentile(cum, 90, axis=0)
        finals[name] = (med[-1], lo[-1], hi[-1])
        ax_cum.fill_between(years, lo, hi, color=SCENARIO_COLOR[name], alpha=0.20)
        ax_cum.plot(years, med, color=SCENARIO_COLOR[name], linewidth=1.8)
        ax_cum.annotate(f'{finals[name][0]:+.2f}', xy=(years[-1], med[-1]),
                        xytext=(-4, 6),
                        textcoords='offset points', fontsize=7.5,
                        color=SCENARIO_COLOR[name], ha='right')
    ax_cum.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.6)
    ax_cum.set_xlabel('Simulated year (post burn-in)')
    ax_cum.set_ylabel('Cumulative $\\sum_t S_{person}(t)$')
    _letter(ax_cum, '(B)')

    # --- Panel C: transmission residual ---
    for name in SCENARIO_ORDER:
        scen = scenarios[name]
        mx, my, sy = binned_by_replicate(scen, 'transmission_person')
        ax_T.errorbar(mx, my, yerr=sy, marker='s', markersize=3, capsize=2,
                      linewidth=1.2, elinewidth=0.7, color=SCENARIO_COLOR[name],
                      alpha=0.9)
    ax_T.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.6)
    ax_T.axvline(burn_in, color=OI['gray'], linewidth=0.9, linestyle=':')
    ax_T.annotate('end of burn-in', xy=(burn_in, 1.01),
                  xycoords=('data', 'axes fraction'), ha='center', va='bottom',
                  color=OI['gray'], fontsize=7.5)
    ax_T.set_xlabel('Simulated year')
    ax_T.set_ylabel('Person-weighted transmission $T_{person}(t)$')
    _letter(ax_T, '(C)')

    # --- Panel D: post-burn-in component means ---
    # Person-weighted terms are two orders of magnitude smaller than the
    # expected-fitness index, so they are drawn at x100 (stated in the
    # legend). Bars are means of the five replicate post-burn-in means and
    # error bars their across-replicate SD, the same statistics as the
    # supplemental table.
    comps = [('selection_person', 'Selection $S_{person}$ ($\\times 100$)', '#0072B2', 100.0),
             ('transmission_person', 'Transmission $T_{person}$ ($\\times 100$)', '#D55E00', 100.0),
             ('selection', 'Expected-fitness index $S_W$', '#CC79A7', 1.0),
             ('within_agg_cov', 'Within-aggregator $Cov(M, w)$', '#009E73', 1.0)]
    x = np.arange(len(SCENARIO_ORDER))
    width = 0.20
    summary = {}
    for c, (key, label, color, scale) in enumerate(comps):
        means, sds = [], []
        for name in SCENARIO_ORDER:
            _, mat = series_matrix(scenarios[name], key, burn_in)
            rep_means = np.array([np.nanmean(row) for row in mat])
            rep_means = rep_means[np.isfinite(rep_means)]
            means.append(float(rep_means.mean()))
            sds.append(float(rep_means.std(ddof=1)) if len(rep_means) > 1 else 0.0)
            summary.setdefault(name, {})[key] = (means[-1], sds[-1])
        ax_bar.bar(x + (c - 1.5) * width, np.array(means) * scale, width,
                   yerr=np.array(sds) * scale, label=label,
                   color=color, edgecolor='black', linewidth=0.5, capsize=3,
                   error_kw={'elinewidth': 0.7})
    ax_bar.axhline(0, color='black', linewidth=0.6)
    ax_bar.set_xticks(x)
    ax_bar.set_xticklabels(['below', 'at', 'above'])
    ax_bar.set_xlabel('Scenario relative to $\\sigma^*$')
    ax_bar.set_ylabel('Post-burn-in mean $\\pm$ across-replicate SD')
    lo_b, hi_b = ax_bar.get_ylim()
    ax_bar.set_ylim(lo_b - 0.35 * (hi_b - lo_b), hi_b)
    ax_bar.legend(fontsize=7, loc='lower right', framealpha=0.9)
    _letter(ax_bar, '(D)')

    for ax in axes.flat:
        light_grid(ax, 'y')
        ax.tick_params(labelsize=8)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_png = OUTPUT_DIR / 'figure_S05_price_decomposition.png'
    out_pdf = OUTPUT_DIR / 'figure_S05_price_decomposition.pdf'
    fig.savefig(out_png, dpi=300)
    fig.savefig(out_pdf)
    print(f'Saved: {out_png}')
    print(f'Saved: {out_pdf}')

    print('\n=== Values drawn (caption numbers) ===')
    for name in SCENARIO_ORDER:
        scen = scenarios[name]
        med, lo, hi = finals[name]
        s_mean, s_sd = summary[name]['selection_person']
        t_mean, t_sd = summary[name]['transmission_person']
        w_mean, w_sd = summary[name]['selection']
        print(f"{name:>15s}: target {scen['sigma_target']:.3f}, realized regional "
              f"{scen['mean_sigma_regional']:.4f}, cumulative sum S_person = {med:+.2f} "
              f"(10-90 pct {lo:+.2f} to {hi:+.2f}), post-burn-in mean S_person = "
              f"{s_mean:+.4f} +/- {s_sd:.4f}, T_person = {t_mean:+.4f} +/- {t_sd:.4f}, "
              f"expected-fitness index S_W = {w_mean:+.4f} +/- {w_sd:.4f}")


if __name__ == '__main__':
    main()
