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
R4). The offset from the analytical threshold is now small and negative
rather than the +0.039 the branch used to claim, and the tests below pin
that reading rather than the superseded one.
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
    assert at(from_manifest, 0.35) == pytest.approx(0.4748, abs=5e-4)


def test_grids_match_the_figures_own_grid_construction(rows, figure_module):
    """The shared grid builder reproduces the figure's column coordinates."""
    fig_sigma_real, fig_eps, fig_dom, _mon, _sd, _n = figure_module.build_grids(rows)
    sigma_real, eps_vals, mean_dom = phase_space_grids(rows)
    assert np.array_equal(sigma_real, fig_sigma_real)
    assert np.array_equal(eps_vals, fig_eps)
    assert np.array_equal(mean_dom, fig_dom, equal_nan=True)


def test_boundary_is_on_the_realized_axis_not_the_target_axis(rows):
    """Guards the specific regression: crossing against target_sigma gives a
    systematically higher boundary, and that is not what this key reports."""
    realized = phase_space_boundary_by_epsilon(rows)

    by_eps = {}
    for row in rows:
        by_eps.setdefault(row["epsilon"], {}).setdefault(
            row["target_sigma"], []).append(row["dominance"])
    target_axis = {}
    for eps, by_target in by_eps.items():
        targets = np.array(sorted(by_target))
        means = np.array([np.mean(by_target[t]) for t in targets])
        target_axis[float(eps)] = crossover(targets, means)

    for eps in realized:
        assert realized[eps] < target_axis[eps], eps
        # The gap is systematic, 0.015 to 0.017 across the grid.
        assert 0.010 < target_axis[eps] - realized[eps] < 0.025, eps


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


def test_abm_crossover_agrees_with_the_analytical_threshold(rows):
    """Post-rerun, the ABM crossover tracks sigma* to within about 0.02.

    Pinned values refreshed 2026-09-10 after the partner-formation correction
    (rows regenerated by scripts/run_partner_cohort_rerun.sh).

    The rows come from the remediation rerun (rulings R1 to R4): one seasonal
    phase per year, bands a mean 100 km from the site, and the exotic cost in
    C_total, which is the same cost the reference line is evaluated at. The
    +0.039 offset earlier drafts reported was the gap between a 193 km ABM
    landscape and a 100 km reference line, and it is gone. What remains is a
    small negative residual: the simulation crosses just below the mean-field
    threshold at every epsilon, which is the direction spatial structure and
    signal-conditional partner choice push it.
    """
    realized = phase_space_boundary_by_epsilon(rows)
    offsets = {eps: realized[eps] - regional_threshold(eps, n_agg=25)
               for eps in realized}
    assert at(offsets, 0.35) == pytest.approx(-0.012, abs=0.003)
    assert all(-0.025 < off < 0.0 for off in offsets.values()), offsets


def test_the_exotic_cost_accounts_for_the_shift_in_the_reference_line(rows):
    """What ruling R4 moved, held separately from where the crossover sits.

    Against the pre-R4 monument-only cost the same rows sit about +0.041 above
    the reference line; against the current cost they sit about -0.012 below
    it. The whole difference is the exotic term, so neither reading can be
    quoted without saying which cost it is on.
    """
    realized = phase_space_boundary_by_epsilon(rows)
    offset_no_exotic = at(realized, 0.35) - regional_threshold(
        0.35, n_agg=25, params=_no_exotic_params())
    offset_now = at(realized, 0.35) - regional_threshold(0.35, n_agg=25)
    assert offset_no_exotic > 0 > offset_now
    assert offset_no_exotic == pytest.approx(0.041, abs=0.003)
    assert offset_no_exotic - offset_now == pytest.approx(0.053, abs=0.004)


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
