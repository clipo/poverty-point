"""The manifest's phase-space boundary is the same quantity Figure 9 plots.

Branch review B2: the manifest built `phase_space_boundary_by_epsilon` by
crossing mean dominance against the nominal `target_sigma`, while
create_figure_09_phase_space_replicated.py crossed it against realized
regional sigma. Both were labeled `"axis": "regional"`. They differ by 0.015
to 0.017 at every epsilon, which inflates the ABM's offset from the
analytical sigma* from about +0.039 to about +0.055. A reader tracing the
branch's headline offset claim to the manifest did not reproduce it.

Both now call axis_convention.boundary_from_grids. These tests hold that
identity, and hold the axis itself, so neither can drift back.

The rows they read are the blind-audit remediation rerun's (rulings R1 to
R4), repeated on 2026-12-15 with partner scarcity in the band decision and
the published source distances. With scarcity, a band expects only the
partners who gathered last year, so the simulated crossing lies above the
full-attendance threshold sigma* and below the half-attendance line. Without
scarcity it lay just below sigma* (offset -0.015 at epsilon = 0.35).
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))

from axis_convention import (  # noqa: E402
    boundary_from_grids, crossover, phase_space_boundary_by_epsilon,
    phase_space_grids, regional_threshold,
)

PHASE_SPACE = ROOT / "results" / "analysis" / "phase_space_replicated.json"
FIGURE_9 = ROOT / "scripts" / "figure_generation" / "create_figure_09_phase_space_replicated.py"


def at(boundary, eps):
    """Look up an epsilon row by nearest key.

    The grid's epsilon values come off a linspace, so the PP value is stored
    as 0.35000000000000003 and a literal 0.35 raises KeyError. That is the
    file's existing convention, shared by the manifest and the fine grid; the
    tests work with it rather than renaming keys.
    """
    key = min(boundary, key=lambda k: abs(float(k) - eps))
    assert abs(float(key) - eps) < 1e-9, (key, eps)
    return boundary[key]


@pytest.fixture(scope="module")
def rows():
    if not PHASE_SPACE.exists():
        pytest.skip(f"{PHASE_SPACE} not present in this working tree")
    with open(PHASE_SPACE) as f:
        return json.load(f)["results"]


@pytest.fixture(scope="module")
def figure_module():
    spec = importlib.util.spec_from_file_location(
        "create_figure_09_phase_space_replicated", FIGURE_9)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_manifest_boundary_equals_figure_boundary(rows, figure_module):
    """The whole point of B2: one boundary, not two."""
    sigma_real, eps_vals, mean_dom, _mon, _sd, _n = figure_module.build_grids(rows)
    from_figure = figure_module.boundary_by_epsilon(sigma_real, eps_vals, mean_dom)
    from_manifest = phase_space_boundary_by_epsilon(rows)
    assert from_manifest == from_figure


def test_boundary_at_pp_epsilon_matches_the_figure(rows, figure_module):
    """Stated separately for epsilon = 0.35, the Poverty Point value."""
    sigma_real, eps_vals, mean_dom, _mon, _sd, _n = figure_module.build_grids(rows)
    from_figure = figure_module.boundary_by_epsilon(sigma_real, eps_vals, mean_dom)
    from_manifest = phase_space_boundary_by_epsilon(rows)
    assert at(from_manifest, 0.35) == at(from_figure, 0.35)
    # 0.5465 from the rerun of 2026-12-15 (partner scarcity in the decision,
    # published source distances, C_exotic 0.048). 0.4710 in the rerun of
    # 2026-11-17, without scarcity; 0.4748 before that.
    assert at(from_manifest, 0.35) == pytest.approx(0.5465, abs=5e-4)


def test_grids_match_the_figures_own_grid_construction(rows, figure_module):
    """The shared grid builder reproduces the figure's column coordinates."""
    fig_sigma_real, fig_eps, fig_dom, _mon, _sd, _n = figure_module.build_grids(rows)
    sigma_real, eps_vals, mean_dom = phase_space_grids(rows)
    assert np.array_equal(sigma_real, fig_sigma_real)
    assert np.array_equal(eps_vals, fig_eps)
    assert np.array_equal(mean_dom, fig_dom, equal_nan=True)


def test_realized_axis_equals_the_target_axis(rows):
    """sigma in the simulation is m * sqrt(20 / T) exactly, so a cell's
    realized regional sigma is the value its shortfall parameters define,
    and the boundary, which lies above the one exempt column, is the same
    on either axis.

    Until 2026-11-17 the simulation added a productivity-variance term to
    sigma (Codex audit 2026-11-16, finding F2), realized values fell below
    their targets, and this test asserted a systematic gap of 0.010 to 0.025
    between the two boundaries. A gap reappearing here means sigma has
    again acquired a term its definition does not contain.
    """
    # One grid column is exempt: at the target of 0.3045 the scenario
    # generator's stepped shortfall magnitude and its bound on the interval
    # give sigma = 0.3266, a property of the generator and not of the
    # simulation. Every other column realizes its target exactly, and each
    # column realizes a single value across all its cells and replicates.
    by_target = {}
    for row in rows:
        by_target.setdefault(round(row["target_sigma"], 6), set()).add(
            round(row["mean_sigma_regional"], 9))
    assert all(len(v) == 1 for v in by_target.values())
    off = [t for t, v in by_target.items() if abs(next(iter(v)) - t) > 1e-6]
    assert off == [0.304545], off

    realized = phase_space_boundary_by_epsilon(rows)
    by_eps = {}
    for row in rows:
        by_eps.setdefault(row["epsilon"], {}).setdefault(
            row["target_sigma"], []).append(row["dominance"])
    for eps, by_target in by_eps.items():
        targets = np.array(sorted(by_target))
        means = np.array([np.mean(by_target[t]) for t in targets])
        assert realized[float(eps)] == pytest.approx(
            crossover(targets, means), abs=1e-9), eps


def _no_exotic_params():
    """Parameters with the exotic-acquisition cost switched off.

    The pre-R4 monument-only cost, kept as a comparison point rather than as
    the reference line. Before the remediation rerun the stored rows were
    themselves pre-R4 output and had to be read against this cost; the rows
    are now post-remediation, so the live reference is the current default
    and this exists only to show what the exotic term accounts for.
    """
    from dataclasses import replace

    from poverty_point.parameters import default_parameters

    p = default_parameters()
    p.aggregation = replace(p.aggregation, C_exotic=0.0)
    return p


def test_abm_crossover_lies_between_full_and_half_attendance(rows):
    """With partner scarcity, the crossing lies between two calculated lines.

    sigma* assumes every band attends. At the crossing half of them do, and a
    band in the simulation expects partners in proportion to last year's
    attendance, so the crossing should sit near the threshold calculated at
    half attendance and above sigma*. Noise in the choice and the memory
    adjustment keep it somewhat below the half-attendance line.

    Until 2026-12-15 the decision ignored attendance and this test held an
    offset of -0.015 from sigma* at epsilon = 0.35, negative at every epsilon.
    """
    from poverty_point.signaling_core import invasion_threshold

    realized = phase_space_boundary_by_epsilon(rows)
    above_full = {e: realized[e] - regional_threshold(e, n_agg=25)
                  for e in realized}
    below_half = {e: invasion_threshold(0.5, epsilon=e, n_agg=25) - realized[e]
                  for e in realized}
    assert at(above_full, 0.35) == pytest.approx(0.058, abs=0.003)
    assert all(0.04 < d < 0.12 for d in above_full.values()), above_full
    assert all(0.0 < d < 0.03 for d in below_half.values()), below_half


def test_the_exotic_cost_raises_the_reference_line(rows):
    """The exotic-goods cost raises sigma*, held apart from the crossing.

    The same rows are read against the threshold with and without the exotic
    cost. The crossing is above both, and the difference between the two
    offsets is the part of the threshold that the exotic cost accounts for.
    """
    realized = phase_space_boundary_by_epsilon(rows)
    offset_no_exotic = at(realized, 0.35) - regional_threshold(
        0.35, n_agg=25, params=_no_exotic_params())
    offset_now = at(realized, 0.35) - regional_threshold(0.35, n_agg=25)
    assert offset_no_exotic > offset_now > 0
    assert offset_no_exotic - offset_now == pytest.approx(0.052, abs=0.004)


def test_boundary_handles_a_single_replicate_per_cell():
    """The fine grid has one replicate per cell; a mean over one value is it."""
    rows = [
        {"epsilon": 0.35, "target_sigma": 0.30, "mean_sigma_regional": 0.28,
         "dominance": -1.0},
        {"epsilon": 0.35, "target_sigma": 0.40, "mean_sigma_regional": 0.38,
         "dominance": 1.0},
    ]
    boundary = phase_space_boundary_by_epsilon(rows)
    assert at(boundary, 0.35) == pytest.approx(0.33)


def test_boundary_from_grids_returns_none_where_no_crossing():
    sigma_real = np.array([0.2, 0.3, 0.4])
    eps_vals = np.array([0.35])
    mean_dom = np.array([[-0.9, -0.5, -0.2]])
    assert boundary_from_grids(sigma_real, eps_vals, mean_dom) == {0.35: None}
