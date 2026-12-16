#!/usr/bin/env python3
"""
Create the obligation-network figure (Supplement Figure S10).

Redesigned under ruling P2-13. At the corrected epsilon the network is nearly
complete: about 23 out-ties per band among roughly 50 bands, so a tie COUNT no
longer discriminates between the strategies and the raw graph renders as a
filled disc. The figure now shows what still varies, which is tie STRENGTH.

  A. Network at the snapshot year, drawing only ties whose summed strength is
     in the top quartile of that year's ties. The threshold is computed from
     the run and printed, and it belongs in the caption.
  B. Strength-weighted degree (the sum of a band's tie weights, not its tie
     count) for aggregators against independents, across five seeds, with the
     post-burn-in difference and its across-seed SD printed.
  C. Aggregator fitness against strength-weighted degree in shortfall and
     normal years, with both slopes printed so the caption can state whether
     they differ.

Panels A and C use seed 42; panel B pools all five seeds.

Output: figures/supplemental/figure_S10_obligation_network.png + .pdf
"""
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent

import sys
import json
import subprocess
sys.path.insert(0, str(_REPO_ROOT))

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from pathlib import Path
from scipy.ndimage import uniform_filter1d

from src.poverty_point.integrated_simulation import IntegratedSimulation
from src.poverty_point.parameters import default_parameters
from src.poverty_point.environmental_scenarios import get_scenario
from src.poverty_point.agents import Strategy
from src.poverty_point.signaling_core import AggregationParams

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from fig_style import apply_style, panel_label, OI, C_AGG, C_IND, light_grid  # noqa: E402

PROJECT_ROOT = _REPO_ROOT
OUTPUT_DIR = PROJECT_ROOT / 'figures' / 'supplemental'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Publication formatting
apply_style(9)

# Ecotone advantage. Passed through params.epsilon, which is authoritative
# for the aggregation site (Ruling P2-10); before that fix this script ran
# at an environment-derived epsilon near 0.49.
EPS = 0.35
SNAPSHOT_YEAR = 300


def run_simulation_with_snapshots(seed=42, duration=500, snapshot_year=SNAPSHOT_YEAR):
    """Run simulation and capture band-level data at a snapshot year."""
    scenario = get_scenario('poverty_point')
    params = default_parameters(epsilon=EPS, seed=seed)
    params.duration = duration

    sim = IntegratedSimulation(
        params=params,
        shortfall_params=scenario.shortfall_params,
        seed=seed,
        signal_conditional_partners=True,
    )
    assert abs(sim.aggregation_site.ecotone_advantage - EPS) < 1e-12, (
        f"site epsilon {sim.aggregation_site.ecotone_advantage} != EPS {EPS}"
    )

    snapshot_bands = None
    # Strength-weighted out-degree per year: the sum of a band's tie weights,
    # averaged within each strategy. The tie COUNT saturates at the corrected
    # epsilon; the weights do not.
    wdeg_agg, wdeg_ind = [], []

    for yr in range(duration):
        sim.step_year()
        a_vals = [sum(b.obligations.values()) for b in sim.bands
                  if b.strategy == Strategy.AGGREGATOR]
        i_vals = [sum(b.obligations.values()) for b in sim.bands
                  if b.strategy != Strategy.AGGREGATOR]
        wdeg_agg.append(float(np.mean(a_vals)) if a_vals else np.nan)
        wdeg_ind.append(float(np.mean(i_vals)) if i_vals else np.nan)
        if sim.year == snapshot_year:
            # Capture band-level snapshot
            snapshot_bands = []
            for b in sim.bands:
                snapshot_bands.append({
                    'band_id': b.band_id,
                    'strategy': b.strategy,
                    'prestige': b.prestige,
                    'size': b.size,
                    'obligations': dict(b.obligations),
                    'total_exotics': b.total_exotic_count,
                })

    sim.results.compute_summary(burn_in=params.burn_in)
    return (sim.results.yearly_states, snapshot_bands, float(sim.epsilon_applied),
            np.array(wdeg_agg), np.array(wdeg_ind))


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parents[2], text=True).strip()
    except Exception:
        return "unknown"


def _write_provenance(epsilon_applied, seed=42, duration=500, snapshot_year=300,
                      stats=None):
    """Record the epsilon and the panel statistics the figure was drawn from.

    Ruling P2-10 introduced this sidecar to carry the applied epsilon. It now
    also carries the panel B and C numbers, which the manuscript quotes: they
    were previously available only on the script's stdout, so a reader had no
    committed file to check them against.
    """
    sidecar = OUTPUT_DIR / 'figure_S10_obligation_network.provenance.json'
    with open(sidecar, 'w') as f:
        json.dump({
            'figure': 'S10',
            'script': 'create_figure_S08_obligation_network.py',
            'git_head': _git_head(),
            # This script runs the agent-based model itself, so the sidecar
            # must record the exotic cost the run used. git_head names a tree,
            # not a parameter set, and a run launched from a dirty working tree
            # parts company with it silently (final-branch-review BL-8).
            # Emitted here rather than patched in afterwards, so re-rendering
            # the figure cannot drop the field again.
            'C_exotic_applied': float(AggregationParams().C_exotic),
            'code_state_note': (
                'Written by the figure script, which runs the simulation live '
                'rather than reading a cached batch. C_exotic_applied is read '
                'from the live AggregationParams at render time and is the '
                'authoritative record of the cost this run charged; git_head '
                'is HEAD when the sidecar was written and identifies a tree, '
                'not a parameter set. Recorded under final-branch-review '
                'finding BL-8.'),
            'signal_conditional_partners': True,
            'scenario': 'poverty_point',
            'seed': seed,
            'duration': duration,
            'snapshot_year': snapshot_year,
            'epsilon': EPS,
            'epsilon_applied': epsilon_applied,
            'seeds': SEEDS,
            **({'statistics': stats} if stats else {}),
        }, f, indent=2)
    print(f"  provenance: {sidecar}")


SEEDS = [42, 43, 44, 45, 46]


def create_obligation_network_figure():
    """Render the three panels. Panels A and C use SEEDS[0]; B pools all."""
    runs = []
    for seed in SEEDS:
        print(f"  running seed {seed} ...")
        runs.append(run_simulation_with_snapshots(seed=seed))
    states, snapshot_bands, epsilon_applied, _, _ = runs[0]
    wdeg_agg_all = np.vstack([r[3] for r in runs])
    wdeg_ind_all = np.vstack([r[4] for r in runs])
    provenance_epsilon = epsilon_applied
    # Collected as the panels are drawn and written to the provenance sidecar
    # at the end, so every number the manuscript quotes has a committed source.
    stats = {}

    # Colors
    # Strategy colours follow the manuscript convention: aggregator orange,
    # independent purple, as in Figures 3, 5, 6, 7 and 9. Independent was
    # '#2166ac' here, the only place in the article where the non-aggregating
    # side is blue.
    color_agg = C_AGG
    color_ind = C_IND
    color_edge = '#999999'
    # Panel C separates shortfall from normal years, which has nothing to do
    # with strategy. It previously reused color_agg and color_ind, so the same
    # two swatches carried two different meanings inside one figure.
    color_shortfall = '#222222'
    color_normal = OI['blue']

    # constrained_layout, not bbox_inches='tight' plus manual gridspec
    # margins, so the saved canvas is exactly the declared 7 in (2100 px at
    # 300 dpi) and the panels fill it rather than leaving a band of white
    # between the rows.
    fig = plt.figure(figsize=(7.0, 6.9), layout='constrained')
    gs = fig.add_gridspec(2, 2)
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, :])

    # ── Panel A: Network graph at snapshot year ──
    ax = ax_a

    if snapshot_bands:
        n_bands = len(snapshot_bands)

        # Position nodes in a circle
        angles = np.linspace(0, 2 * np.pi, n_bands, endpoint=False)
        radius = 1.0
        x_pos = radius * np.cos(angles)
        y_pos = radius * np.sin(angles)

        # Draw edges first (obligations).
        # Note: form_obligation() records ties on the initiating band only
        # (see IntegratedSimulation._aggregation_phase), so the underlying
        # relation is directional rather than mutually reciprocal. Combine
        # both directions per undirected pair so each tie is drawn once,
        # with width reflecting the summed obligation strength.
        band_id_to_idx = {b['band_id']: i for i, b in enumerate(snapshot_bands)}
        pair_strength = {}
        for i, band in enumerate(snapshot_bands):
            for partner_id, strength in band['obligations'].items():
                if partner_id in band_id_to_idx:
                    j = band_id_to_idx[partner_id]
                    if i == j:
                        continue
                    key = (min(i, j), max(i, j))
                    pair_strength[key] = pair_strength.get(key, 0.0) + strength

        # At the corrected epsilon the graph is nearly complete, so drawing
        # every tie fills the disc solid. Draw only the strongest quartile
        # (ruling P2-13); the threshold is printed and belongs in the caption.
        all_strengths = np.array(sorted(pair_strength.values()))
        edge_threshold = float(np.percentile(all_strengths, 75)) if len(all_strengths) else 0.0
        kept = {k: v for k, v in pair_strength.items() if v >= edge_threshold}
        print(f"  panel A: {len(pair_strength)} ties at year {SNAPSHOT_YEAR}, "
              f"drawing the top quartile ({len(kept)}) with summed strength "
              f">= {edge_threshold:.3f}; strength range "
              f"{all_strengths.min():.3f} to {all_strengths.max():.3f}")
        stats['panel_a'] = {
            'snapshot_year': SNAPSHOT_YEAR,
            'n_ties': len(pair_strength),
            'n_drawn_top_quartile': len(kept),
            'edge_threshold_summed_strength': round(edge_threshold, 4),
            'strength_min': round(float(all_strengths.min()), 4),
            'strength_max': round(float(all_strengths.max()), 4),
        }
        s_max = max(kept.values()) if kept else 1.0
        for (i, j), strength in kept.items():
            rel = strength / s_max
            ax.plot([x_pos[i], x_pos[j]], [y_pos[i], y_pos[j]],
                    color=color_edge, alpha=0.15 + 0.45 * rel,
                    linewidth=0.3 + 1.4 * rel, zorder=1)

        # Draw nodes
        for i, band in enumerate(snapshot_bands):
            is_agg = band['strategy'] == Strategy.AGGREGATOR
            color = color_agg if is_agg else color_ind
            size = 20 + band['prestige'] * 8
            size = min(size, 200)
            ax.scatter(x_pos[i], y_pos[i], s=size, c=color, edgecolors='black',
                       linewidth=0.5, zorder=2, alpha=0.85)

        # Legend
        agg_patch = mpatches.Patch(color=color_agg, label='Aggregator')
        ind_patch = mpatches.Patch(color=color_ind, label='Independent')
        ax.legend(handles=[agg_patch, ind_patch], loc='upper center',
                  bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=8,
                  frameon=False)

        # Asymmetric margins open the upper-left corner for the legend, which
        # at (-1.4, 1.4) sat on the top-left arc of the node ring.
        ax.set_xlim(-1.3, 1.3)
        ax.set_ylim(-1.55, 1.45)
        ax.set_aspect('equal')

    panel_label(ax, 'A', x=0.0, y=1.01)
    ax.text(0, -1.22, 'Node size: prestige. Line width: tie strength.\n'
            'Strongest quartile of ties only.',
            ha='center', va='top', fontsize=7.5, color='0.25')
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

    # ── Panel B: Network density over time ──
    ax = ax_b
    years = np.array([s.year for s in states])
    cal_years = 1700 - years

    smooth = 15
    agg_mean = np.nanmean(wdeg_agg_all, axis=0)
    ind_mean = np.nanmean(wdeg_ind_all, axis=0)
    agg_smooth = uniform_filter1d(agg_mean, smooth)
    ind_smooth = uniform_filter1d(ind_mean, smooth)

    # Post-burn-in comparison on the strength-weighted degree, per seed and
    # then across seeds, so the caption's claim about the two strategies is
    # checked against the run rather than assumed (ruling P2-13).
    post = slice(100, None)
    per_seed_diff = []
    print("  panel B, post-burn-in strength-weighted degree (sum of tie weights):")
    for k, seed in enumerate(SEEDS):
        a = np.nanmean(wdeg_agg_all[k, post])
        i = np.nanmean(wdeg_ind_all[k, post])
        per_seed_diff.append(a - i)
        print(f"    seed {seed}: aggregators {a:.3f}, independents {i:.3f}, "
              f"difference {a - i:+.3f}")
    per_seed_diff = np.array(per_seed_diff)
    print(f"    across {len(SEEDS)} seeds: mean difference "
          f"{per_seed_diff.mean():+.3f}, SD {per_seed_diff.std(ddof=1):.3f}, "
          f"range {per_seed_diff.min():+.3f} to {per_seed_diff.max():+.3f}")
    print(f"    aggregator mean {np.nanmean(wdeg_agg_all[:, post]):.3f}, "
          f"independent mean {np.nanmean(wdeg_ind_all[:, post]):.3f}")
    stats['panel_b'] = {
        'quantity': 'post-burn-in strength-weighted degree, sum of tie weights per band',
        'post_burn_in_from_year': 100,
        'per_seed': {str(seed): {
            'aggregators': round(float(np.nanmean(wdeg_agg_all[k, post])), 4),
            'independents': round(float(np.nanmean(wdeg_ind_all[k, post])), 4),
            'difference': round(float(per_seed_diff[k]), 4),
        } for k, seed in enumerate(SEEDS)},
        'mean_difference': round(float(per_seed_diff.mean()), 4),
        'sd_difference': round(float(per_seed_diff.std(ddof=1)), 4),
        'difference_range': [round(float(per_seed_diff.min()), 4),
                             round(float(per_seed_diff.max()), 4)],
        'aggregator_mean': round(float(np.nanmean(wdeg_agg_all[:, post])), 4),
        'independent_mean': round(float(np.nanmean(wdeg_ind_all[:, post])), 4),
    }

    for k in range(wdeg_agg_all.shape[0]):
        ax.plot(cal_years, wdeg_agg_all[k], color=color_agg, alpha=0.16,
                linewidth=0.6)
        ax.plot(cal_years, wdeg_ind_all[k], color=color_ind, alpha=0.16,
                linewidth=0.6)
    ax.plot(cal_years, agg_smooth, color=color_agg, linewidth=2,
            label='Aggregators')
    ax.plot(cal_years, ind_smooth, color=color_ind, linewidth=2,
            label='Independents')

    ax.set_ylabel('Strength-weighted degree\n(sum of tie weights per band)',
                  fontsize=8)
    ax.set_xlabel('Calendar year (BCE)', fontsize=8)
    panel_label(ax, 'B', x=0.0, y=1.01)
    ax.legend(loc='upper left', fontsize=7)
    ax.set_ylim(bottom=0)
    ax.invert_xaxis()
    ax.tick_params(labelsize=7)

    # ── Panel C: fitness against strength-weighted degree ──
    ax = ax_c

    # Seed 42's series, split by whether the year was a shortfall year. The
    # previous version sampled the first N non-shortfall years as the control,
    # which drew them all from the low-tie start of the run; the comparison is
    # now over the whole post-burn-in series for both groups.
    wdeg_seed0 = wdeg_agg_all[0]
    fitness = np.array([st.mean_fitness_aggregators for st in states])
    in_short = np.array([bool(st.in_shortfall) for st in states])
    n = min(len(wdeg_seed0), len(fitness), len(in_short))
    keep = np.zeros(n, dtype=bool)
    keep[100:] = True
    good = keep & np.isfinite(wdeg_seed0[:n]) & np.isfinite(fitness[:n])

    stats['panel_c'] = {
        'quantity': 'aggregator mean fitness against strength-weighted degree',
        'seed': SEEDS[0],
        'post_burn_in_from_year': 100,
    }

    def _slope(mask, label):
        x, y = wdeg_seed0[:n][mask], fitness[:n][mask]
        if mask.sum() < 6:
            print(f"    {label}: too few years ({int(mask.sum())})")
            return None, x, y
        z = np.polyfit(x, y, 1)
        print(f"    {label}: n={int(mask.sum())}, slope {z[0]:+.4f}, "
              f"mean degree {x.mean():.2f}, mean fitness {y.mean():.4f}")
        stats['panel_c'][label.replace(' ', '_')] = {
            'n_years': int(mask.sum()),
            'slope': round(float(z[0]), 5),
            'mean_degree': round(float(x.mean()), 4),
            'mean_fitness': round(float(y.mean()), 5),
        }
        return z, x, y

    print("  panel C, aggregator fitness against strength-weighted degree "
          "(seed 42, post burn-in):")
    z_s, x_s, y_s = _slope(good & in_short[:n], 'shortfall years')
    z_n, x_n, y_n = _slope(good & ~in_short[:n], 'normal years')
    if z_s is not None and z_n is not None:
        print(f"    slope difference (shortfall - normal): "
              f"{z_s[0] - z_n[0]:+.4f}")
        stats['panel_c']['slope_difference_shortfall_minus_normal'] = round(
            float(z_s[0] - z_n[0]), 5)

    ax.scatter(x_n, y_n, c=color_normal, alpha=0.35, s=14, label='Normal years',
               zorder=1, linewidths=0)
    ax.scatter(x_s, y_s, c=color_shortfall, alpha=0.75, s=22,
               label='Shortfall years', zorder=2, linewidths=0)
    # The two fitted lines nearly coincide. The normal-year line is drawn
    # solid and wide and the shortfall-year line dashed and narrow on top of
    # it, so both remain visible where they overlap.
    for z, x, col, lab, ls, lw, zo in (
            (z_n, x_n, color_normal, 'Normal', '-', 2.6, 3),
            (z_s, x_s, color_shortfall, 'Shortfall', (0, (4, 3)), 1.3, 4)):
        if z is None or len(x) == 0:
            continue
        xt = np.linspace(x.min(), x.max(), 50)
        ax.plot(xt, np.poly1d(z)(xt), linestyle=ls, color=col, linewidth=lw,
                zorder=zo, label=f'{lab} trend (slope {z[0]:+.4f})')

    ax.set_xlabel('Strength-weighted degree (sum of tie weights per band)',
                  fontsize=8)
    ax.set_ylabel('Mean fitness (aggregators)', fontsize=8)
    panel_label(ax, 'C', x=0.0, y=1.01)
    ax.legend(loc='lower right', fontsize=7)
    ax.tick_params(labelsize=7)

    _write_provenance(provenance_epsilon, stats=stats)

    return fig


def main():
    print("Creating Supplemental Figure S10: obligation network")
    print("=" * 60)

    fig = create_obligation_network_figure()

    output_png = OUTPUT_DIR / 'figure_S10_obligation_network.png'
    output_pdf = OUTPUT_DIR / 'figure_S10_obligation_network.pdf'

    fig.savefig(output_png, dpi=300, facecolor='white')
    fig.savefig(output_pdf, facecolor='white')

    print(f"\nFigure saved to:")
    print(f"  PNG: {output_png}")
    print(f"  PDF: {output_pdf}")

    plt.close(fig)


if __name__ == '__main__':
    main()
