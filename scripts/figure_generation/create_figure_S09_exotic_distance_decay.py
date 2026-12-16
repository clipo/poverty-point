#!/usr/bin/env python3
"""
Create Figure S11: the exotic acquisition rule and the simulated counts.

2 panels (1x2):
  A. The distance weight exp(-d/500) in the acquisition rule, with a marker
     at each of the five source distances, and the probability that a
     band's one acquisition in a year is each material (first success in the
     nearest-first loop, zero prestige, resources above every cost gate).
  B. Simulated counts by material (multiple seeds, error bars) beside the
     first-success probabilities of panel A scaled to the simulated total.

Until 2026-12-01 panel A labeled the distance weight as the acquisition
probability, and panel B scaled the distance weight alone. The weight is one
factor of the rule: the probability also carries the capped value-to-cost
ratio, the prestige term, and the order of the loop (Codex spec audit
2026-11-30, finding on Figure S11). No archaeological comparison is made
here or anywhere else: the comparison of counts with the published inventory
was withdrawn on 2026-12-01 (Supplemental section S14). The published
inventory is still loaded, because the distance guard below compares the
reference file with the model's own EXOTIC_SOURCES.

Output: figures/supplemental/figure_S11_exotic_distance_decay.png + .pdf
"""
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent

import sys
import json
import subprocess
sys.path.insert(0, str(_REPO_ROOT))

import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

from src.poverty_point.integrated_simulation import IntegratedSimulation
from src.poverty_point.parameters import default_parameters
from src.poverty_point.environmental_scenarios import get_scenario
from src.poverty_point.agents import EXOTIC_SOURCES
from src.poverty_point.signaling_core import (
    AggregationParams, exotic_signaling_cost, exotic_signal_value)

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from fig_style import apply_style, panel_label, OI, C_AGG, C_IND, light_grid  # noqa: E402

PROJECT_ROOT = _REPO_ROOT
OUTPUT_DIR = PROJECT_ROOT / 'figures' / 'supplemental'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Publication formatting
apply_style(9)

# Published counts and source distances come from the single source of record
# shared with Figure 12 Panel C (ruling P2-14). The approximate figures this
# script used until 2026-09-03, attributed to Hill et al. 2016 and Webb 1968
# (novaculite 1200, crystal quartz 800, galena 450, steatite 350, copper 78),
# are superseded by the audited Gibson and Griffing 1994 / Webb 1982 set.
EXOTIC_REFERENCE_PATH = PROJECT_ROOT / 'data' / 'exotic_reference_counts.json'


def load_exotic_reference():
    with open(EXOTIC_REFERENCE_PATH) as f:
        return json.load(f)


_REFERENCE = load_exotic_reference()
ARCHAEOLOGICAL_COUNTS = {k: v['count'] for k, v in _REFERENCE['materials'].items()}
ARCHAEOLOGICAL_DISTANCES = {k: float(v['distance_km'])
                            for k, v in _REFERENCE['materials'].items()}
# One distance per material (ruling P2-15). This figure draws the model's own
# acquisition function, so it uses EXOTIC_SOURCES; the guard is what keeps that
# equal to the reference file rather than equal by coincidence.
_mismatched = {k: (v, float(EXOTIC_SOURCES[k]))
               for k, v in ARCHAEOLOGICAL_DISTANCES.items()
               if k in EXOTIC_SOURCES and abs(v - float(EXOTIC_SOURCES[k])) > 1e-9}
if _mismatched:
    raise SystemExit(
        f"exotic_reference_counts.json disagrees with the model's EXOTIC_SOURCES "
        f"(material: file km, model km): {_mismatched}. Ruling P2-15 requires one "
        "distance per material."
    )
ARCHAEOLOGICAL_CITATION = 'Gibson and Griffing 1994;\nWebb 1982'

DISTANCE_LAMBDA = float(_REFERENCE['decay_lambda_km'])  # km, model decay constant

# Ecotone advantage. Passed through params.epsilon, which is authoritative
# for the aggregation site (Ruling P2-10); before that fix this script ran
# at an environment-derived epsilon near 0.49.
EPS = 0.35


def first_success_probabilities(prestige=0.0, rho_exotic=0.70, order=None):
    """Probability that a band's one acquisition in a year is each material.

    Mirrors Band.acquire_exotic (src/poverty_point/agents.py): materials are
    tried in the order of EXOTIC_SOURCES and the loop stops at the first
    success. Assumes the band's resources clear every cost gate.
    """
    base_prob = 0.25 * (1 + prestige / (1 + prestige))
    out, untried = {}, 1.0
    for material in (order or list(EXOTIC_SOURCES)):
        distance = EXOTIC_SOURCES[material]
        cost = exotic_signaling_cost(distance)
        value = exotic_signal_value(distance, rho_exotic)
        p = min(base_prob * np.exp(-distance / 500.0)
                * min(value / (cost + 0.01), 2.0), 0.5)
        out[material] = untried * p
        untried *= 1.0 - p
    return out


def run_multi_seed_simulations(n_seeds=5, duration=500):
    """Run simulations with multiple seeds and collect exotic counts."""
    all_counts = []
    epsilon_applied = None
    scenario = get_scenario('poverty_point')

    for seed in range(42, 42 + n_seeds):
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
        epsilon_applied = float(sim.epsilon_applied)
        results = sim.run(verbose=False)

        # Get final exotic counts by material
        final_state = results.yearly_states[-1]
        counts = final_state.exotic_counts_by_material
        all_counts.append(counts)
        print(f"  Seed {seed}: {counts}")

    return all_counts, epsilon_applied


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parents[2], text=True).strip()
    except Exception:
        return "unknown"


def _write_provenance(epsilon_applied, n_seeds=5, duration=500):
    """Record the epsilon the figure was produced at (Ruling P2-10)."""
    sidecar = OUTPUT_DIR / 'figure_S11_exotic_distance_decay.provenance.json'
    with open(sidecar, 'w') as f:
        json.dump({
            'figure': 'S09',
            'script': 'create_figure_S09_exotic_distance_decay.py',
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
            'n_seeds': n_seeds,
            'seeds': list(range(42, 42 + n_seeds)),
            'duration': duration,
            'epsilon': EPS,
            'epsilon_applied': epsilon_applied,
        }, f, indent=2)
    print(f"  provenance: {sidecar}")


def create_exotic_distance_decay_figure():
    """Create Figure S11."""
    print("Running multi-seed simulations...")
    all_counts, epsilon_applied = run_multi_seed_simulations(n_seeds=5)
    _write_provenance(epsilon_applied, n_seeds=5)

    # Material properties
    materials = list(EXOTIC_SOURCES.keys())
    distances = np.array([EXOTIC_SOURCES[m] for m in materials])
    sort_idx = np.argsort(distances)
    materials_sorted = [materials[i] for i in sort_idx]
    distances_sorted = distances[sort_idx]

    # Colors for materials (colorblind-safe)
    material_colors = {
        'novaculite': OI['purple'],
        'crystal_quartz': OI['green'],
        'galena': OI['gray'],
        'steatite': OI['blue'],
        'copper': OI['orange'],
    }

    # constrained_layout, not bbox_inches='tight' plus manual gridspec
    # margins, so the saved canvas is exactly the declared 7 in (2100 px at
    # 300 dpi) and the panels fill it rather than leaving a band of white
    # between the rows.
    fig = plt.figure(figsize=(7.0, 3.5), layout='constrained')
    gs = fig.add_gridspec(1, 2)
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])

    # ── Panel A: Theoretical decay curve ──
    ax = ax_a
    d = np.linspace(0, 2000, 500)
    p = np.exp(-d / DISTANCE_LAMBDA)

    ax.plot(d, p, 'k-', linewidth=1.6,
            label=f'Distance weight $\\exp(-d/{int(DISTANCE_LAMBDA)})$')
    first = first_success_probabilities()

    # Per-material label offsets (dx km, dy probability), tuned for the
    # narrower 2-column panel so the five nearby-distance labels
    # (novaculite/crystal_quartz at ~260-300 km, galena/steatite at
    # ~600-650 km) do not overlap each other.
    label_offsets = {
        'novaculite': (120, 0.16),
        'crystal_quartz': (230, 0.02),
        'galena': (330, 0.02),
        'steatite': (160, 0.12),
        'copper': (-60, 0.20),
    }
    for mat in materials_sorted:
        dist = EXOTIC_SOURCES[mat]
        prob = np.exp(-dist / DISTANCE_LAMBDA)
        ax.plot(dist, prob, 'o', color=material_colors[mat], markersize=7,
                markeredgecolor='black', markeredgewidth=0.6, zorder=3)
        label_name = mat.replace('_', ' ').title()
        ax.plot(dist, first[mat], 's', color=material_colors[mat], markersize=6,
                markeredgecolor='black', markeredgewidth=0.6, zorder=3)
        offset_x, offset_y = label_offsets[mat]
        ax.annotate(f'{label_name}\n({int(dist)} km)',
                    xy=(dist, prob), xytext=(dist + offset_x, prob + offset_y),
                    fontsize=7, ha='left', va='center',
                    arrowprops=dict(arrowstyle='-', color='gray', lw=0.5,
                                    shrinkB=4))

    ax.set_xlabel('Distance from Poverty Point (km)', fontsize=8)
    ax.set_ylabel('Weight or probability', fontsize=8)
    panel_label(ax, 'A', x=0.0, y=1.01)
    from matplotlib.lines import Line2D
    ax.legend(handles=[
        Line2D([], [], color='k', linewidth=1.6,
               label=f'Distance weight $\\exp(-d/{int(DISTANCE_LAMBDA)})$'),
        Line2D([], [], marker='o', linestyle='none', markerfacecolor='0.6',
               markeredgecolor='black', markersize=6,
               label='Weight at each source'),
        Line2D([], [], marker='s', linestyle='none', markerfacecolor='0.6',
               markeredgecolor='black', markersize=6,
               label='Probability of acquisition\n(zero prestige)')],
        loc='upper right', fontsize=6.5)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlim(-50, 2050)
    ax.tick_params(labelsize=7)

    # ── Panel B: Simulated vs predicted frequencies ──
    ax = ax_b

    # Collect simulated counts per material across seeds
    sim_counts = {m: [] for m in materials_sorted}
    for counts in all_counts:
        for mat in materials_sorted:
            sim_counts[mat].append(counts.get(mat, 0))

    sim_means = [np.mean(sim_counts[m]) for m in materials_sorted]
    sim_stds = [np.std(sim_counts[m], ddof=1) for m in materials_sorted]

    # The rule's first-success probabilities at zero prestige, as shares
    first = first_success_probabilities()
    raw_probs = np.array([first[m] for m in materials_sorted])
    # Scale the rule's shares to the simulated total
    total_sim = sum(sim_means)
    predicted = raw_probs / raw_probs.sum() * total_sim

    x_pos = np.arange(len(materials_sorted))
    bar_width = 0.35

    bars_sim = ax.bar(x_pos - bar_width / 2, sim_means, bar_width,
                      yerr=sim_stds, capsize=3, error_kw={'elinewidth': 0.8},
                      color=[material_colors[m] for m in materials_sorted],
                      edgecolor='black', linewidth=0.5,
                      label='Simulated (5 seeds)')
    bars_pred = ax.bar(x_pos + bar_width / 2, predicted, bar_width,
                       color='white',
                       edgecolor=[material_colors[m] for m in materials_sorted],
                       linewidth=1.2, hatch='///',
                       label='Rule at zero prestige, scaled')

    ax.set_ylabel('Simulated item count', fontsize=8)
    # Headroom above the tallest error bar (novaculite) so the corner
    # label and legend do not collide with the bar/whisker.
    ax.set_ylim(0, (max(sim_means) + max(sim_stds)) * 1.28)
    panel_label(ax, 'B', x=0.0, y=1.01)
    labels = [m.replace('_', ' ').title() for m in materials_sorted]
    ax.set_xticks(x_pos)
    ax.set_xticklabels([l.replace(' ', '\n') for l in labels], fontsize=7)
    ax.tick_params(axis='y', labelsize=7)
    # Neutral handles: the bars are colored by material, so a handle taken
    # from the first bar would suggest the key applies to novaculite only.
    from matplotlib.patches import Patch
    ax.legend(handles=[
        Patch(facecolor='0.6', edgecolor='black', linewidth=0.5,
              label='Simulated (5 seeds)'),
        Patch(facecolor='white', edgecolor='0.4', linewidth=1.2, hatch='///',
              label='Rule at zero prestige, scaled')],
        loc='upper right', fontsize=7)

    return fig


def main():
    print("Creating Figure S11: exotic acquisition rule")
    print("=" * 60)

    fig = create_exotic_distance_decay_figure()

    output_png = OUTPUT_DIR / 'figure_S11_exotic_distance_decay.png'
    output_pdf = OUTPUT_DIR / 'figure_S11_exotic_distance_decay.pdf'

    fig.savefig(output_png, dpi=300, facecolor='white')
    fig.savefig(output_pdf, facecolor='white')

    print(f"\nFigure saved to:")
    print(f"  PNG: {output_png}")
    print(f"  PDF: {output_pdf}")

    plt.close(fig)


if __name__ == '__main__':
    main()
