#!/usr/bin/env python3
"""Figure S04: Factorial channel ablation.

R3 #9 requested ablating each signaling/buffering channel individually and
in factorial combination. Under the canonical core the four channels are
S (monument stock; agg.C_signal -> 0, also removing the signaling cost),
C (war avoidance; conf.w0 -> 0), X (network buffering; net.k_max -> 0),
and E (ecotone buffering; epsilon -> 0) -- see
scripts/analysis/run_factorial_channel_ablation.py. 16 cells x 8
replicates at a fixed REGIONAL sigma target of 0.64 (the PP scenario;
shortfall interval computed once from this target, not per-epsilon-state
since sigma_regional does not depend on epsilon). Visualizes:

  (A) Per-cell mean dominance ± SD, sorted by mean, with cell labels
      indicating which channels are on (uppercase) vs off (lowercase).
  (B) Main effects: average dominance with channel ON minus OFF, for
      each of the four channels.

Input: results/ablation/factorial_channel_ablation.json (stable path).
    Schema: {core, git_head, channels, channel_meaning, ..., results: [...]},
    the per-cell-rep records are under the "results" key.
Output: figures/supplemental/figure_S04_factorial_ablation.{png,pdf}
"""
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent
import json
from pathlib import Path
from collections import defaultdict

import numpy as np
import matplotlib.pyplot as plt

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from fig_style import apply_style, panel_label, OI, C_AGG, C_IND, light_grid  # noqa: E402

PROJECT_ROOT = _REPO_ROOT
OUTPUT_DIR = PROJECT_ROOT / 'figures' / 'supplemental'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
INPUT_PATH = PROJECT_ROOT / 'results' / 'ablation' / 'factorial_channel_ablation.json'


def load_latest():
    if not INPUT_PATH.exists():
        raise SystemExit(f'{INPUT_PATH} not found; run '
                          f'scripts/analysis/run_factorial_channel_ablation.py first.')
    with open(INPUT_PATH) as f:
        payload = json.load(f)
    return payload['results'], str(INPUT_PATH)


def cell_label(S, C, X, E):
    return ('S' if S else 's') + ('C' if C else 'c') \
         + ('X' if X else 'x') + ('E' if E else 'e')


def main():
    data, fname = load_latest()
    print(f'Loaded {fname}, n records = {len(data)}')

    cells = defaultdict(list)
    for r in data:
        cells[(r['S'], r['C'], r['X'], r['E'])].append(r['dominance'])

    rows = []
    for key, doms in cells.items():
        W, C, X, E = key
        rows.append({
            'key': key, 'label': cell_label(*key),
            'mean': float(np.mean(doms)),
            'sd': float(np.std(doms, ddof=1)),
            'n_on': sum(key),
        })
    rows.sort(key=lambda r: r['mean'])

    apply_style(9)
    # Stacked rather than abreast: panel A carries sixteen cell labels, which
    # do not fit in half of the 7 in page width. constrained layout with no
    # tight savefig bbox keeps the canvas at exactly 7 in.
    fig, (ax_cells, ax_main) = plt.subplots(2, 1, figsize=(7.0, 7.4),
                                            layout='constrained',
                                            gridspec_kw={'height_ratios': [1.55, 1.0]})

    # Panel A: per-cell mean dominance with error bars
    labels = [r['label'] for r in rows]
    means = [r['mean'] for r in rows]
    sds = [r['sd'] for r in rows]
    # Color by ε state: ON in orange, OFF in blue
    colors = [OI['orange'] if r['key'][3] else OI['sky'] for r in rows]
    y_pos = np.arange(len(rows))
    ax_cells.barh(y_pos, means, xerr=sds, color=colors,
                  edgecolor='black', linewidth=0.5, capsize=2,
                  error_kw={'elinewidth': 0.8}, zorder=2)
    ax_cells.set_yticks(y_pos)
    ax_cells.set_yticklabels(labels, fontsize=8.5)
    ax_cells.axvline(0, color='black', linewidth=0.8)
    ax_cells.set_xlabel('Strategy dominance (mean ± 1 SD, n=8 replicates)',
                        fontsize=10)
    panel_label(ax_cells, 'A', x=0.0, y=1.01)
    ax_cells.set_xlim(-1.0, 1.0)
    light_grid(ax_cells, 'x')
    # Legend for color
    from matplotlib.patches import Patch
    leg = [Patch(facecolor=OI['orange'], edgecolor='black', linewidth=0.5,
                 label=r'$\varepsilon$ ON'),
           Patch(facecolor=OI['sky'], edgecolor='black', linewidth=0.5,
                 label=r'$\varepsilon$ OFF')]
    ax_cells.legend(handles=leg, loc='lower right', fontsize=9)
    # Annotate channel-on count
    for i, r in enumerate(rows):
        ax_cells.text(0.98 * np.sign(r['mean']) if r['mean'] != 0 else 0.02,
                      i, f"{r['n_on']}/4 on",
                      ha='right' if r['mean'] > 0 else 'left',
                      va='center', fontsize=7, color='#555555')

    # Panel B: main effects
    main_effects = {}
    channels = ['S', 'C', 'X', 'E']
    for idx, ch in enumerate(channels):
        on = np.mean([r['mean'] for r in rows if r['key'][idx]])
        off = np.mean([r['mean'] for r in rows if not r['key'][idx]])
        main_effects[ch] = on - off
    ch_labels = {
        'S': 'S\n(monument stock)',
        'C': 'C\n(war avoidance)',
        'X': 'X\n(network buffering)',
        'E': r'$\varepsilon$' + '\n(ecotone buffering)',
    }
    x = np.arange(len(channels))
    vals = [main_effects[ch] for ch in channels]
    colors_main = [OI['blue'] if v >= 0 else OI['vermillion'] for v in vals]
    ax_main.bar(x, vals, color=colors_main, edgecolor='black', linewidth=0.5,
                zorder=2)
    ax_main.axhline(0, color='black', linewidth=0.7)
    ax_main.set_xticks(x)
    ax_main.set_xticklabels([ch_labels[c] for c in channels], fontsize=8.5)
    ax_main.set_ylabel('Main effect on strategy dominance\n(channel ON minus OFF)',
                       fontsize=10)
    panel_label(ax_main, 'B', x=0.0, y=1.01)
    light_grid(ax_main, 'y')
    for xi, v in zip(x, vals):
        ax_main.text(xi, v + (0.04 if v >= 0 else -0.04),
                     f'{v:+.3f}', ha='center',
                     va='bottom' if v >= 0 else 'top', fontsize=9)
    # The monument-stock bar reaches -0.136 and its label is drawn a further
    # 0.04 below it, which sat on the axis floor at -0.28. Dropped to -0.34
    # so the label clears the spine.
    ax_main.set_ylim(-0.34, 1.1)

    out_png = OUTPUT_DIR / 'figure_S04_factorial_ablation.png'
    out_pdf = OUTPUT_DIR / 'figure_S04_factorial_ablation.pdf'
    plt.savefig(out_png, dpi=300)
    plt.savefig(out_pdf)
    print(f'Saved: {out_png}')
    print(f'Saved: {out_pdf}')

    # Print summary
    print('\nPer-cell means (sorted):')
    for r in rows:
        print(f"  {r['label']:>4s}  ({r['n_on']}/4 on)  mean={r['mean']:+.4f}  sd={r['sd']:.4f}")
    print('\nMain effects (mean dom with channel ON minus OFF):')
    for ch in channels:
        print(f"  {ch} ({ch_labels[ch].split(chr(10))[1].strip('()')}): {main_effects[ch]:+.4f}")


if __name__ == '__main__':
    main()
