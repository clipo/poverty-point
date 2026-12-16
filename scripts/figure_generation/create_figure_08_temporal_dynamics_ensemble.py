#!/usr/bin/env python3
"""Figure 8: Temporal dynamics with replicate ensemble.

R3 #4 requested ensemble shading on the temporal-dynamics figure
(previously single-trajectory). Reads the 5-replicate ensemble produced
by `scripts/analysis/run_figure_8_ensemble.py` and plots:
  - Strategy dominance over 500 yr with replicate envelope
  - Monument level over 500 yr with replicate envelope
  - Aggregation size over 500 yr with replicate envelope
  - Shortfall years as light vertical bars

Input: results/analysis/figure_8_ensemble.json (stable path; produced by
    scripts/analysis/run_figure_8_ensemble.py under the canonical core).
    Schema: {core, git_head, n_reps, duration, scenario, results: [...]},
    the per-replicate records are under the "results" key.
Output: figures/manuscript/figure_08_temporal_dynamics.{png,pdf}
"""
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent
import json
from pathlib import Path

import sys
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

sys.path.insert(0, str(_Path(__file__).resolve().parent))
from fig_style import apply_style, light_grid, OI  # noqa: E402

PROJECT_ROOT = _REPO_ROOT
OUTPUT_DIR = PROJECT_ROOT / 'figures' / 'manuscript'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ENSEMBLE_PATH = PROJECT_ROOT / 'results' / 'analysis' / 'figure_8_ensemble.json'


def load_ensemble():
    if not ENSEMBLE_PATH.exists():
        raise SystemExit(f'{ENSEMBLE_PATH} not found; run '
                          f'scripts/analysis/run_figure_8_ensemble.py first.')
    with open(ENSEMBLE_PATH) as f:
        data = json.load(f)
    return data['results'], str(ENSEMBLE_PATH), data


def main():
    ensemble, fname, meta = load_ensemble()
    print(f'Loaded {fname}: {len(ensemble)} replicates')

    apply_style(9)

    # Stack trajectories: assume all reps have same year length
    years = np.array(ensemble[0]['years'])
    dom = np.array([r['dominance'] for r in ensemble])
    mon = np.array([r['monument'] for r in ensemble])
    agg = np.array([r['agg_size'] for r in ensemble])
    short = np.array([r['shortfall'] for r in ensemble])

    # Median and percentile envelopes
    dom_med = np.median(dom, axis=0)
    dom_lo = np.percentile(dom, 10, axis=0)
    dom_hi = np.percentile(dom, 90, axis=0)

    mon_med = np.median(mon, axis=0)
    mon_lo = np.percentile(mon, 10, axis=0)
    mon_hi = np.percentile(mon, 90, axis=0)

    agg_med = np.median(agg, axis=0)
    agg_lo = np.percentile(agg, 10, axis=0)
    agg_hi = np.percentile(agg, 90, axis=0)

    # Fraction of replicates in shortfall, per year
    short_frac = short.mean(axis=0)

    # constrained_layout, not bbox_inches='tight', so the saved canvas is
    # exactly the declared 7 in (2100 px at 300 dpi).
    fig, axes = plt.subplots(3, 1, figsize=(7.0, 8.5), sharex=True,
                             constrained_layout=True)
    ax_dom, ax_mon, ax_agg = axes

    # Strategy dominance
    for r in dom:
        ax_dom.plot(years, r, color='#888888', alpha=0.35, linewidth=0.4)
    ax_dom.fill_between(years, dom_lo, dom_hi, alpha=0.35, linewidth=0, color='#0072B2',
                        label='10-90 percentile')
    ax_dom.plot(years, dom_med, color='#0072B2', linewidth=0.9, label='median')
    ax_dom.axhline(0, color='black', linewidth=0.6, linestyle='--', alpha=0.5)
    # Mark shortfall-heavy years
    for y, f in zip(years, short_frac):
        if f > 0.5:
            ax_dom.axvspan(y - 0.5, y + 0.5, color=OI['vermillion'], alpha=0.30, linewidth=0, zorder=0)
    ax_dom.set_ylabel('Strategy dominance\n(aggregator - independent)')
    ax_dom.text(0.01, 0.97, '(A)', transform=ax_dom.transAxes, fontsize=11,
                fontweight='bold', va='top')
    h, l = ax_dom.get_legend_handles_labels()
    h.append(Patch(facecolor=OI['vermillion'], alpha=0.30, linewidth=0))
    l.append('shortfall year in more than half of replicates')
    ax_dom.set_ylim(bottom=-0.2)  # room for the legend below the zero line
    ax_dom.legend(h, l, loc='lower right', ncol=3)
    light_grid(ax_dom, 'y')

    # Monument level
    for r in mon:
        ax_mon.plot(years, r, color='#888888', alpha=0.35, linewidth=0.4)
    ax_mon.fill_between(years, mon_lo, mon_hi, alpha=0.35, linewidth=0, color='#009E73',
                        label='10-90 percentile')
    ax_mon.plot(years, mon_med, color='#009E73', linewidth=0.9, label='median')
    ax_mon.set_ylabel('Cumulative monument\ninvestment (units)')
    ax_mon.text(0.01, 0.97, '(B)', transform=ax_mon.transAxes, fontsize=11,
                fontweight='bold', va='top')
    ax_mon.legend(loc='lower right')
    light_grid(ax_mon, 'y')

    # Aggregation size
    for r in agg:
        ax_agg.plot(years, r, color='#888888', alpha=0.35, linewidth=0.4)
    ax_agg.fill_between(years, agg_lo, agg_hi, alpha=0.35, linewidth=0, color='#E69F00',
                        label='10-90 percentile')
    ax_agg.plot(years, agg_med, color='#E69F00', linewidth=0.9, label='median')
    ax_agg.set_ylabel('Aggregation size\n(bands per gathering)')
    ax_agg.set_xlabel('Simulated year')
    ax_agg.text(0.01, 0.97, '(C)', transform=ax_agg.transAxes, fontsize=11,
                fontweight='bold', va='top')
    ax_agg.legend(loc='lower right')
    light_grid(ax_agg, 'y')

    out_png = OUTPUT_DIR / 'figure_08_temporal_dynamics.png'
    out_pdf = OUTPUT_DIR / 'figure_08_temporal_dynamics.pdf'
    plt.savefig(out_png, dpi=300)
    plt.savefig(out_pdf)
    print(f'Saved: {out_png}')
    print(f'Saved: {out_pdf}')

    # Summary statistics
    print('\nFinal values per replicate (year', int(years[-1]), '):')
    for i, r in enumerate(ensemble):
        print(f"  rep {r['rep']} (seed={r['seed']}): "
              f"dominance={r['dominance'][-1]:+.3f}, "
              f"monument={r['monument'][-1]:.0f}, "
              f"agg_size={r['agg_size'][-1]:.1f}")
    post = years >= 100
    print(f"\nPost-burn-in (year >= 100), pooled over replicate-years:")
    print(f"  median dominance: {np.median(dom[:, post]):+.3f}")
    print(f"  10-90 percentile: {np.percentile(dom[:, post], 10):+.3f} to "
          f"{np.percentile(dom[:, post], 90):+.3f}")
    print(f"  minimum single replicate-year: {dom[:, post].min():+.3f}")
    print(f"  final-year monument stock: {mon[:, -1].min():,.0f} to "
          f"{mon[:, -1].max():,.0f}")
    print(f"  final-year aggregation size: {agg[:, -1].min():.0f} to "
          f"{agg[:, -1].max():.0f}")
    print(f"  epsilon_applied = {meta.get('epsilon_applied')}, "
          f"signal_conditional = {meta.get('signal_conditional_partners')}")


if __name__ == '__main__':
    main()
