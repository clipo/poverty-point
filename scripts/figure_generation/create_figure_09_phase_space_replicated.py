#!/usr/bin/env python3
"""Figure 9: joint (sigma, epsilon) phase space, n=5 replicates per cell.

Reviewer R3 (round 6) asked for replicate spread on the phase space; the
original figure was n=1 per cell. This script reads the replicated run
(scripts/analysis/run_phase_space_replicated.py, 12x10 grid x 5 reps) and
produces a 3-panel figure:

  A) mean strategy dominance across (sigma, epsilon), sigma*(epsilon) overlaid
  B) mean monument investment across (sigma, epsilon)
  C) per-cell standard deviation of strategy dominance across the 5 reps
     (replicate-consistency diagnostic)

Axis convention: the horizontal axis is REGIONAL sigma (the ecotone factor
(1 - epsilon) is inside W_agg, not in the axis). Cell positions are the
realized regional sigma of each grid column (the mean of mean_sigma_regional
over epsilon and replicates), which undershoots the nominal target by 1-8%.
Realized sigma is effectively independent of epsilon (SD across the ten
epsilon rows is below 0.001 in every column), so one x coordinate per column
is exact to three decimals. The overlaid line is the analytical maintenance
threshold sigma*(epsilon) from the canonical core, on the same regional axis.

Input: results/analysis/phase_space_replicated.json (stable path; produced by
    scripts/analysis/run_phase_space_replicated.py under the canonical core).
    Schema: {core, git_head, ..., results: [...]}, the per-cell-rep records
    are under the "results" key. There is no partial-file fallback: the resume
    checkpoint was deleted once the run completed (ruling P2-6).
Output: figures/manuscript/figure_09_phase_space.{png,pdf}
"""
import sys
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'analysis'))

from poverty_point.signaling_core import critical_threshold, invasion_threshold  # noqa: E402

# Project-wide zero-crossing rule (Ruling P2-11). The manifest computes this
# same phase-space boundary (build_results_manifest.py) through this helper,
# so the figure and the manifest must not read the same grid under two rules.
from axis_convention import boundary_from_grids, crossover  # noqa: E402,F401

RESULTS_DIR = ROOT / 'results/analysis'
OUT_MS = ROOT / 'figures/manuscript'
FINAL_PATH = RESULTS_DIR / 'phase_space_replicated.json'
PARTIAL_PATH = RESULTS_DIR / 'phase_space_replicated_partial.json'

# Consistent sans-serif per project figure conventions
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig_style import apply_style  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.legend_handler import HandlerTuple  # noqa: E402

apply_style(9)
# Heat maps keep a full frame.
plt.rcParams['axes.spines.top'] = True
plt.rcParams['axes.spines.right'] = True


def _threshold_legend(ax):
    """Legend whose handle matches the drawn line (white dashes on black)."""
    handle = (Line2D([], [], color='black', linewidth=2.0),
              Line2D([], [], color='white', linewidth=1.0, linestyle='--'))
    half = Line2D([], [], color='black', linewidth=1.4, linestyle=':')
    ax.legend([handle, half], ['Analytical $\\sigma$*($\\varepsilon$)',
                               'Same equations, half attendance'],
              handler_map={tuple: HandlerTuple(ndivide=1)}, handlelength=3.0,
              loc='lower left', fontsize=8, framealpha=0.85)


def load_results():
    """Load the stable final replicated run.

    The resume checkpoint (PARTIAL_PATH) was deleted once the full run
    completed (ruling P2-6) and the final file is tracked, so a missing final
    file is an error rather than a reason to draw partial data silently.
    """
    path = FINAL_PATH
    if not path.exists():
        raise SystemExit(
            f"{path} is missing. It is tracked in git; restore it, or re-run "
            f"scripts/analysis/run_phase_space_replicated.py (about 3 h). "
            f"This script does not fall back to {PARTIAL_PATH.name}."
        )
    with open(path) as f:
        payload = json.load(f)
    data = payload['results'] if isinstance(payload, dict) else payload
    return data, path


def build_grids(data):
    """Return (sigma_real, eps_vals, mean_dom, mean_mon, sd_dom, n_grid).

    sigma_real is the per-column realized regional sigma (mean over epsilon
    rows and replicates); eps_vals are the grid's epsilon values.
    """
    sigma_targets = sorted(set(r['target_sigma'] for r in data))
    eps_vals = sorted(set(r['epsilon'] for r in data))
    shape = (len(eps_vals), len(sigma_targets))

    dom = {(i, j): [] for i in range(len(eps_vals)) for j in range(len(sigma_targets))}
    mon = {(i, j): [] for i in range(len(eps_vals)) for j in range(len(sigma_targets))}
    real = {j: [] for j in range(len(sigma_targets))}

    for r in data:
        i = eps_vals.index(r['epsilon'])
        j = sigma_targets.index(r['target_sigma'])
        dom[(i, j)].append(r['dominance'])
        mon[(i, j)].append(r['monument_level'])
        real[j].append(r['mean_sigma_regional'])

    mean_dom = np.full(shape, np.nan)
    mean_mon = np.full(shape, np.nan)
    sd_dom = np.full(shape, np.nan)
    n_grid = np.zeros(shape, dtype=int)

    for (i, j), vals in dom.items():
        if vals:
            mean_dom[i, j] = np.mean(vals)
            sd_dom[i, j] = np.std(vals, ddof=1) if len(vals) > 1 else 0.0
            n_grid[i, j] = len(vals)
    for (i, j), vals in mon.items():
        if vals:
            mean_mon[i, j] = np.mean(vals)

    sigma_real = np.array([np.mean(real[j]) if real[j] else np.nan
                           for j in range(len(sigma_targets))])

    return sigma_real, np.array(eps_vals), mean_dom, mean_mon, sd_dom, n_grid


def _edges(centers):
    """Cell edges from (possibly non-uniform) cell centers, for pcolormesh."""
    c = np.asarray(centers, dtype=float)
    mid = 0.5 * (c[:-1] + c[1:])
    return np.concatenate([[c[0] - (mid[0] - c[0])], mid, [c[-1] + (c[-1] - mid[-1])]])


def _panel_letter(ax, letter):
    ax.text(0.015, 0.97, letter, transform=ax.transAxes, fontsize=10,
            fontweight='bold', va='top', ha='left',
            bbox=dict(boxstyle='square,pad=0.18', facecolor='white',
                      edgecolor='none', alpha=0.75))


def boundary_by_epsilon(sigma_real, eps_vals, mean_dom):
    """First crossing of mean dominance through zero, per epsilon row.

    Delegates to axis_convention.boundary_from_grids, the project's single
    implementation of this boundary, which the results manifest also calls.
    The manifest previously computed the same quantity against the nominal
    target_sigma instead of realized sigma and reported a boundary 0.015 to
    0.017 higher than this figure plots (branch review B2); sharing one
    function is what stops that recurring.
    """
    return boundary_from_grids(sigma_real, eps_vals, mean_dom)


def make_figure(data):
    sigma_real, eps_vals, mean_dom, mean_mon, sd_dom, n_grid = build_grids(data)
    xe = _edges(sigma_real)
    ye = _edges(eps_vals)

    # constrained_layout, not bbox_inches='tight' at savefig time, so the saved
    # canvas is exactly the declared 7 in (2100 px at 300 dpi).
    fig, axes = plt.subplots(3, 1, figsize=(7.0, 8.6), sharex=True,
                             constrained_layout=True)

    # Analytical maintenance threshold sigma*(epsilon), regional axis.
    eps_line = np.linspace(eps_vals.min(), eps_vals.max(), 60)
    sigma_stars = [critical_threshold(epsilon=float(e), n_agg=25)['sigma_star']
                   for e in eps_line]
    half_line = [invasion_threshold(0.5, epsilon=float(e)) for e in eps_line]

    # --- Panel A: mean strategy dominance (diverging, white at parity) ---
    colors = ['#7b3294', '#c2a5cf', '#f7f7f7', '#fdae61', '#e66101']
    cmap_dom = LinearSegmentedColormap.from_list('strategy', colors, N=256)
    ax = axes[0]
    im = ax.pcolormesh(xe, ye, mean_dom, cmap=cmap_dom, vmin=-1.0, vmax=1.0,
                       shading='flat', rasterized=True)
    ax.plot(sigma_stars, eps_line, color='black', linewidth=2.0,
            label='Analytical $\\sigma$*($\\varepsilon$)')
    ax.plot(sigma_stars, eps_line, color='white', linewidth=1.0, linestyle='--')
    ax.plot(half_line, eps_line, color='black', linewidth=1.4, linestyle=':')
    ax.set_ylabel('Ecotone advantage $\\varepsilon$')
    cbar = fig.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label('Strategy dominance\n($-1$ all independent, $+1$ all aggregator)',
                   fontsize=8)
    cbar.ax.tick_params(labelsize=8)
    _threshold_legend(ax)
    _panel_letter(ax, '(A)')

    # --- Panel B: mean monument investment ---
    ax = axes[1]
    im = ax.pcolormesh(xe, ye, mean_mon, cmap='YlOrBr', shading='flat',
                       rasterized=True)
    ax.plot(sigma_stars, eps_line, color='black', linewidth=2.0,
            label='Analytical $\\sigma$*($\\varepsilon$)')
    ax.plot(sigma_stars, eps_line, color='white', linewidth=1.0, linestyle='--')
    ax.plot(half_line, eps_line, color='black', linewidth=1.4, linestyle=':')
    ax.set_ylabel('Ecotone advantage $\\varepsilon$')
    cbar = fig.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label('Mean monument stock (units)', fontsize=8)
    cbar.ax.tick_params(labelsize=8)
    _threshold_legend(ax)
    _panel_letter(ax, '(B)')

    # --- Panel C: replicate spread (SD of dominance) ---
    ax = axes[2]
    im = ax.pcolormesh(xe, ye, sd_dom, cmap='viridis', shading='flat',
                       rasterized=True)
    ax.plot(sigma_stars, eps_line, color='white', linewidth=2.0,
            label='Analytical $\\sigma$*($\\varepsilon$)')
    ax.plot(half_line, eps_line, color='white', linewidth=1.4, linestyle=':',
            label='Same equations, half attendance')
    ax.set_xlabel('Regional environmental uncertainty $\\sigma$ (realized)')
    ax.set_ylabel('Ecotone advantage $\\varepsilon$')
    cbar = fig.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label('SD of dominance ($n=5$)', fontsize=8)
    cbar.ax.tick_params(labelsize=8)
    ax.legend(loc='lower left', fontsize=8, framealpha=0.85)
    _panel_letter(ax, '(C)')

    for ax in axes:
        ax.set_xlim(xe[0], xe[-1])
        ax.set_ylim(ye[0], ye[-1])
        ax.tick_params(labelsize=9)

    return fig, n_grid, (sigma_real, eps_vals, mean_dom, mean_mon, sd_dom)


def main():
    data, path = load_results()
    n_cells_complete = len({(r['target_sigma'], r['epsilon']) for r in data})
    print(f"Loaded {len(data)} cell-reps from {path.name}")
    fig, n_grid, grids = make_figure(data)
    sigma_real, eps_vals, mean_dom, mean_mon, sd_dom = grids

    incomplete = int(np.sum((n_grid > 0) & (n_grid < 5)))
    empty = int(np.sum(n_grid == 0))
    print(f"Grid cells with data: {n_cells_complete}; "
          f"cells with <5 reps: {incomplete}; empty cells: {empty}")
    if empty or incomplete:
        print("WARNING: figure rendered from a NON-FINAL (partial) run. "
              "Re-run after the replicated job completes.")

    # Values quoted in the Figure 9 caption and section 4.2.
    bnd = boundary_by_epsilon(sigma_real, eps_vals, mean_dom)
    print("\nSimulated boundary (mean dominance crosses 0) vs analytical sigma*:")
    for e, b in bnd.items():
        s_star = critical_threshold(epsilon=float(e), n_agg=25)['sigma_star']
        off = '  n/a' if b is None else f"{b - s_star:+.3f}"
        shown = '  n/a' if b is None else f"{b:.3f}"
        print(f"  eps={e:.2f}: boundary {shown}  sigma* {s_star:.3f}  offset {off}")
    i, j = np.unravel_index(np.nanargmax(mean_mon), mean_mon.shape)
    # Two defensible sigma values for this cell: the column coordinate the
    # figure plots it at (the mean over all epsilon rows) and the cell's own
    # mean realized sigma. The manifest key phase_space_monument_max_cell uses
    # the plotted column coordinate, which is what a reader measures off the
    # figure; both are printed so the difference is on the record.
    targets = sorted(set(r['target_sigma'] for r in data))
    cell_sigma = float(np.mean([r['mean_sigma_regional'] for r in data
                                if r['epsilon'] == eps_vals[i]
                                and r['target_sigma'] == targets[j]]))
    print(f"Monument maximum: eps={eps_vals[i]:.2f}, plotted regional sigma "
          f"{sigma_real[j]:.3f} (column mean; this cell's own realized mean is "
          f"{cell_sigma:.4f}), mean stock {mean_mon[i, j]:.0f} units "
          f"(range {np.nanmin(mean_mon):.0f}-{np.nanmax(mean_mon):.0f})")
    print(f"Replicate SD of dominance: min {np.nanmin(sd_dom):.3f}, "
          f"median {np.nanmedian(sd_dom):.3f}, max {np.nanmax(sd_dom):.3f}")

    OUT_MS.mkdir(parents=True, exist_ok=True)
    png = OUT_MS / 'figure_09_phase_space.png'
    pdf = OUT_MS / 'figure_09_phase_space.pdf'
    fig.savefig(png, dpi=300)
    fig.savefig(pdf)
    print(f"Saved: {png}")
    print(f"Saved: {pdf}")


if __name__ == '__main__':
    main()
