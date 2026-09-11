#!/usr/bin/env python3
"""Figure S07: Regime-shift validation with n=20 ablation data
(signal-conditional vs random-partner), regional sigma axis.

Sourced from the canonical regime-shift sweep (10 site-axis targets x
2 modes x 20 replicates; scripts/analysis/signal_conditional_ablation_sweep.py).
The sweep is specified on the site axis (sigma_site targets) but realized
dominance is compared against the REGIONAL threshold sigma_star_regional,
per axis_convention.py: sigma (regional, realized as mean_sigma_regional_*)
vs sigma_star_regional, not sigma_site vs sigma_star_regional (which would
double-count the ecotone benefit).

  (A) Strategy dominance vs realized regional sigma for both modes, with
      replicate envelope
  (B) Realized regional sigma vs the site-axis target's regional
      equivalent (sweep diagnostic)
  (C) Per-cell dominance difference (random - signal) with +/-1 SE
  (D) Crossover detail (zoomed view near the threshold)

The threshold reference (sigma_star_regional) is read from the sweep JSON
itself rather than hardcoded, so this figure cannot silently drift from
whatever epsilon/n_agg the sweep was actually run at.

Input: results/ablation/phase_transition_sweep.json (stable path)
Output: figures/supplemental/figure_S07_ablation_n20.{png,pdf}
"""
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

PROJECT_ROOT = _REPO_ROOT
sys.path.insert(0, str(PROJECT_ROOT / 'scripts' / 'analysis'))

# Project-wide zero-crossing rule (Ruling P2-11), shared with
# build_results_manifest.py, Figure 7 and the memory probe.
from axis_convention import crossover  # noqa: E402

OUTPUT_DIR = PROJECT_ROOT / 'figures' / 'supplemental'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
INPUT_PATH = PROJECT_ROOT / 'results' / 'ablation' / 'phase_transition_sweep.json'


def main():
    if not INPUT_PATH.exists():
        raise SystemExit(f'{INPUT_PATH} not found; run '
                          f'scripts/analysis/signal_conditional_ablation_sweep.py first.')
    with open(INPUT_PATH) as f:
        data = json.load(f)
    sigma_site_targets = data['sigma_site_targets']
    sigma_star_regional = float(data['sigma_star_regional'])
    n_reps = data['n_replicates']

    sig_means, sig_sds = [], []
    rand_means, rand_sds = [], []
    sig_sigma, rand_sigma = [], []
    target_regional = []
    for t in sigma_site_targets:
        sig_doms = data['dominance_signal'][str(t)]
        rand_doms = data['dominance_random'][str(t)]
        sig_means.append(np.mean(sig_doms))
        sig_sds.append(np.std(sig_doms, ddof=1) if len(sig_doms) > 1 else 0.0)
        rand_means.append(np.mean(rand_doms))
        rand_sds.append(np.std(rand_doms, ddof=1) if len(rand_doms) > 1 else 0.0)
        sig_sigma.append(np.mean(data['mean_sigma_regional_signal'][str(t)]))
        rand_sigma.append(np.mean(data['mean_sigma_regional_random'][str(t)]))
        target_regional.append(data['sigma_regional_targets'][str(t)])

    sig_means = np.array(sig_means)
    sig_sds = np.array(sig_sds)
    rand_means = np.array(rand_means)
    rand_sds = np.array(rand_sds)
    sig_sigma = np.array(sig_sigma)
    rand_sigma = np.array(rand_sigma)
    target_regional = np.array(target_regional)

    # Crossovers on the regional axis, via the project's shared rule
    # (axis_convention.crossover, Ruling P2-11).
    sig_cross = crossover(sig_sigma, sig_means)
    rand_cross = crossover(rand_sigma, rand_means)

    plt.rcParams['font.family'] = 'sans-serif'
    plt.rcParams['font.size'] = 9
    # Same series colors and the same mapping as Figure 7
    # (create_figure_07_phase_transition.py): signal-conditional is
    # vermillion, random-partner is purple. The two figures show the same
    # contrast, so a reader must not have to relearn the key between them.
    C_SIGNAL = '#D55E00'
    C_RANDOM = '#5E3C99'
    # Same grey dashed sigma* reference that Figure 7 draws, so the one
    # analytical threshold looks like one quantity across the two figures.
    # This panel had it in red dotted at 1.2-1.5 pt.
    C_THRESH = '#666666'
    C_NEUTRAL = '#666666'
    # constrained_layout, not bbox_inches='tight', so the saved canvas is
    # exactly the declared 7 in (2100 px at 300 dpi).
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 6.5), constrained_layout=True)

    # ── Panel A: strategy dominance vs realized regional sigma for both modes ──
    ax = axes[0, 0]
    order_s = np.argsort(sig_sigma)
    order_r = np.argsort(rand_sigma)
    ax.fill_between(sig_sigma[order_s], (sig_means - sig_sds)[order_s],
                    (sig_means + sig_sds)[order_s],
                    color=C_SIGNAL, alpha=0.18, label=None)
    ax.plot(sig_sigma[order_s], sig_means[order_s], marker='o', color=C_SIGNAL,
            linewidth=2.0, markersize=5, label='Signal-conditional')
    ax.fill_between(rand_sigma[order_r], (rand_means - rand_sds)[order_r],
                    (rand_means + rand_sds)[order_r],
                    color=C_RANDOM, alpha=0.18, label=None)
    ax.plot(rand_sigma[order_r], rand_means[order_r], marker='s', color=C_RANDOM,
            linewidth=2.0, markersize=5, label='Random-partner')
    ax.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.5)
    ax.axvline(sigma_star_regional, color=C_THRESH, linewidth=1.0, linestyle='--',
               label=f'Analytical $\\sigma^*$ = {sigma_star_regional:.3f}')
    if sig_cross is not None:
        ax.axvline(sig_cross, color=C_SIGNAL, linewidth=0.8, linestyle='--',
                   alpha=0.6)
    if rand_cross is not None:
        ax.axvline(rand_cross, color=C_RANDOM, linewidth=0.8, linestyle='--',
                   alpha=0.6)
    ax.set_xlabel(r'Realized $\sigma$ (regional)', fontsize=8)
    ax.set_ylabel('Strategy dominance\n(−1 = all independent, +1 = all aggregator)',
                  fontsize=8)
    ax.text(0.02, 0.97, '(A)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top')
    ax.set_ylim(-1.0, 1.0)
    ax.legend(loc='lower right', fontsize=7, framealpha=0.92)
    ax.grid(True, alpha=0.3)
    # Annotate crossovers (axes-fraction placement in the empty upper-left
    # region, clear of the lower-right legend at this panel size)
    if sig_cross is not None and rand_cross is not None:
        ax.text(0.04, 0.85,
                f'signal $\\sigma^*$ = {sig_cross:.3f}', fontsize=6.5,
                color=C_SIGNAL, rotation=0, transform=ax.transAxes)
        ax.text(0.04, 0.78,
                f'random $\\sigma^*$ = {rand_cross:.3f}', fontsize=6.5,
                color=C_RANDOM, rotation=0, transform=ax.transAxes)

    # ── Panel B: realized regional sigma vs the site-target's regional
    # equivalent (sweep diagnostic) ──
    ax = axes[0, 1]
    order_t = np.argsort(target_regional)
    ax.plot(target_regional[order_t], sig_sigma[order_t], marker='o', color=C_SIGNAL,
            linewidth=2.0, markersize=5, label='Signal-conditional')
    ax.plot(target_regional[order_t], rand_sigma[order_t], marker='s', color=C_RANDOM,
            linewidth=2.0, markersize=5, label='Random-partner', linestyle='--')
    lo, hi = target_regional.min(), target_regional.max()
    ax.plot([lo, hi], [lo, hi], color='black', linewidth=0.6, linestyle=':',
            label='1:1 line')
    ax.set_xlabel(r'Target $\sigma$ (regional; from site-axis sweep target)', fontsize=8)
    ax.set_ylabel(r'Realized $\sigma$ (regional)', fontsize=8)
    ax.text(0.02, 0.97, '(B)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top')
    ax.legend(loc='lower right', fontsize=7)
    ax.grid(True, alpha=0.3)

    # ── Panel C: per-cell dominance difference (random − signal) ──
    ax = axes[1, 0]
    diffs = rand_means - sig_means
    diff_sds = np.sqrt(sig_sds**2 + rand_sds**2) / np.sqrt(n_reps)
    order_c = np.argsort(sig_sigma)
    ax.bar(sig_sigma[order_c], diffs[order_c], width=0.02, yerr=diff_sds[order_c],
           color=C_NEUTRAL,
           edgecolor='black', linewidth=0.7, capsize=4)
    ax.axhline(0, color='black', linewidth=0.7)
    ax.axvline(sigma_star_regional, color=C_THRESH, linewidth=1.0, linestyle='--',
               label=f'Analytical $\\sigma^*$ = {sigma_star_regional:.3f}')
    ax.set_xlabel(r'Realized $\sigma$ (regional)', fontsize=8)
    ax.set_ylabel(f'Dominance difference (random − signal)\nwith ±1 SE (n={n_reps} each)',
                  fontsize=8)
    ax.text(0.02, 0.97, '(C)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top')
    ax.legend(loc='upper right', fontsize=7)
    ax.grid(True, axis='y', alpha=0.3)

    # ── Panel D: crossover detail (zoomed near threshold) ──
    ax = axes[1, 1]
    lo_zoom, hi_zoom = sigma_star_regional - 0.15, sigma_star_regional + 0.15
    near_mask_s = (sig_sigma[order_s] > lo_zoom) & (sig_sigma[order_s] < hi_zoom)
    near_mask_r = (rand_sigma[order_r] > lo_zoom) & (rand_sigma[order_r] < hi_zoom)
    xs, ys, yss = sig_sigma[order_s][near_mask_s], sig_means[order_s][near_mask_s], sig_sds[order_s][near_mask_s]
    xr, yr, yrs = rand_sigma[order_r][near_mask_r], rand_means[order_r][near_mask_r], rand_sds[order_r][near_mask_r]
    ax.fill_between(xs, ys - yss, ys + yss, color=C_SIGNAL, alpha=0.20)
    ax.plot(xs, ys, marker='o', color=C_SIGNAL, linewidth=2.2, markersize=6,
            label='Signal-conditional')
    ax.fill_between(xr, yr - yrs, yr + yrs, color=C_RANDOM, alpha=0.20)
    ax.plot(xr, yr, marker='s', color=C_RANDOM, linewidth=2.2, markersize=6,
            label='Random-partner')
    ax.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.5)
    ax.axvline(sigma_star_regional, color=C_THRESH, linewidth=1.0, linestyle='--',
               label=f'Analytical $\\sigma^*$ = {sigma_star_regional:.3f}')
    if sig_cross is not None:
        ax.axvline(sig_cross, color=C_SIGNAL, linewidth=1.2, linestyle='--',
                   label=f'Signal $\\sigma^*$ = {sig_cross:.3f}')
    if rand_cross is not None:
        ax.axvline(rand_cross, color=C_RANDOM, linewidth=1.2, linestyle='--',
                   label=f'Random $\\sigma^*$ = {rand_cross:.3f}')
    ax.set_xlabel(r'Realized $\sigma$ (regional)', fontsize=8)
    ax.set_ylabel('Strategy dominance', fontsize=8)
    ax.text(0.02, 0.97, '(D)', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top')
    ax.legend(loc='lower right', fontsize=7, framealpha=0.92)
    ax.grid(True, alpha=0.3)

    out_png = OUTPUT_DIR / 'figure_S07_ablation_n20.png'
    out_pdf = OUTPUT_DIR / 'figure_S07_ablation_n20.pdf'
    plt.savefig(out_png, dpi=300)
    plt.savefig(out_pdf)
    print(f'Saved: {out_png}')
    print(f'Saved: {out_pdf}')
    if sig_cross is not None and rand_cross is not None:
        print(f'Crossovers (regional axis): signal {sig_cross:.4f}, random {rand_cross:.4f}, '
              f'shift {rand_cross - sig_cross:+.4f}')
    else:
        print('Crossovers: one or both modes did not cross zero in the sampled range.')


if __name__ == '__main__':
    main()
