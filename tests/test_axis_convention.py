import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))

from axis_convention import (  # noqa: E402
    above_threshold_regional, count_crossings, crossover, regional_threshold,
    site_threshold, sweep_target_to_shortfall,
)
from poverty_point.signaling_core import critical_threshold  # noqa: E402


def test_regional_threshold_matches_core():
    assert regional_threshold(0.35) == pytest.approx(critical_threshold(epsilon=0.35)["sigma_star"])


def test_site_threshold_is_scaled_regional():
    assert site_threshold(0.35) == pytest.approx(regional_threshold(0.35) * 0.65)


def test_pp_scenario_is_above_threshold_on_regional_axis():
    assert above_threshold_regional(0.64, 0.35)


def test_double_scaling_would_have_been_wrong():
    """The old scripts compared sigma*(1-eps) with sigma_star: 0.416 vs 0.434 -> 'below'.
    On one axis the PP scenario is above: 0.64 vs 0.434, or 0.416 vs 0.282."""
    assert 0.64 * 0.65 < regional_threshold(0.35)          # the old, wrong comparison
    assert 0.64 * 0.65 > site_threshold(0.35)              # the site-axis comparison
    assert 0.64 > regional_threshold(0.35)                 # the regional-axis comparison


def test_sweep_target_mapping():
    d = sweep_target_to_shortfall(0.40, 0.35, magnitude=0.5)
    assert d["sigma_regional"] == pytest.approx(0.40 / 0.65)
    assert d["mean_interval"] == pytest.approx(20 * (0.5 / (0.40 / 0.65)) ** 2)


# ── crossover(): the project's single zero-crossing rule (Ruling P2-11) ──────
#
# Before this rule existed, four scripts carried private copies with two
# different conventions. The strict copies returned None for a series whose
# cell mean landed exactly on zero, which is what crashed the memory probe's
# post-processing on 2026-09-02: the site-target 0.32 cell mean was exactly
# 0.0 in float64 and the strict scan reported "no crossing".


def test_crossover_ordinary_sign_change_interpolates():
    """Plain negative-to-positive crossing, linearly interpolated."""
    assert crossover([0.0, 1.0], [-1.0, 1.0]) == pytest.approx(0.5)
    assert crossover([0.0, 1.0], [-1.0, 3.0]) == pytest.approx(0.25)


def test_crossover_exact_zero_returns_that_x():
    """A y of exactly zero IS the crossing; it must not be reported as absent."""
    x = [0.10, 0.20, 0.30, 0.40]
    y = [-0.5, -0.2, 0.0, 0.3]
    assert crossover(x, y) == pytest.approx(0.30)


def test_crossover_exact_zero_takes_priority_over_later_interpolation():
    """An exact zero wins over a LATER interpolated sign change."""
    x = [0.1, 0.2, 0.3, 0.4]
    y = [0.0, -0.2, -0.1, 0.4]
    assert crossover(x, y) == pytest.approx(0.1)


def test_crossover_earlier_interpolation_beats_a_later_exact_zero():
    """The scan is sequential, so the first event along x wins whatever its kind.

    A two-pass version that swept the whole series for exact zeros first
    would return 0.4 here, skipping the genuine crossing at 0.15.
    """
    x = [0.1, 0.2, 0.3, 0.4]
    y = [-1.0, 1.0, 2.0, 0.0]
    assert crossover(x, y) == pytest.approx(0.15)


def test_crossover_event_order_is_by_x_not_by_kind():
    """Same two events, order swapped: whichever comes first in x is returned."""
    zero_first = crossover([0.1, 0.2, 0.3, 0.4], [0.0, -1.0, -1.0, 1.0])
    assert zero_first == pytest.approx(0.1)
    interp_first = crossover([0.1, 0.2, 0.3, 0.4], [-1.0, 1.0, 1.0, 0.0])
    assert interp_first == pytest.approx(0.15)


def test_crossover_first_of_several_exact_zeros():
    x = [0.1, 0.2, 0.3]
    y = [-1.0, 0.0, 0.0]
    assert crossover(x, y) == pytest.approx(0.2)


def test_crossover_no_crossing_returns_none():
    assert crossover([0.1, 0.2, 0.3], [-3.0, -2.0, -1.0]) is None
    assert crossover([0.1, 0.2, 0.3], [1.0, 2.0, 3.0]) is None
    # A positive-to-negative descent is not a crossing under this rule.
    assert crossover([0.1, 0.2, 0.3], [1.0, 0.5, -1.0]) is None


def test_crossover_sorts_by_x_before_scanning():
    """Unsorted input gives the same answer as the sorted equivalent."""
    x = [0.4, 0.1, 0.3, 0.2]
    y = [0.4, -0.4, 0.1, -0.1]
    assert crossover(x, y) == pytest.approx(crossover([0.1, 0.2, 0.3, 0.4],
                                                      [-0.4, -0.1, 0.1, 0.4]))
    assert crossover(x, y) == pytest.approx(0.25)


def test_crossover_reproduces_the_memory_probe_zero_cell():
    """The exact cell means that crashed run_memory_probe.py on 2026-09-02.

    The site-target 0.32 cell's ten replicate dominance values sum to exactly
    zero over their common 1/7500 denominator, so np.mean returns 0.0 and no
    strict y[i] < 0 < y[i+1] pair exists anywhere in the series.
    """
    import numpy as np
    cell_032 = [-0.008533333333333334, -0.015733333333333335, -0.03253333333333334,
                0.018133333333333335, -0.0024, 0.0010666666666666645,
                0.00026666666666666766, 0.009600000000000003,
                0.025066666666666668, 0.005066666666666667]
    assert float(np.mean(cell_032)) == 0.0
    sigma = [0.229, 0.291, 0.352, 0.414, 0.476, 0.537, 0.599, 0.660, 0.752, 0.830]
    dom = [-0.731, -0.585, -0.415, -0.210, float(np.mean(cell_032)),
           0.199, 0.366, 0.518, 0.674, 0.764]
    assert crossover(sigma, dom) == pytest.approx(0.476)


def test_crossover_empty_and_single_point():
    assert crossover([], []) is None
    assert crossover([0.3], [-1.0]) is None
    assert crossover([0.3], [0.0]) == pytest.approx(0.3)


def test_crossover_rejects_mismatched_shapes():
    with pytest.raises(ValueError):
        crossover([0.1, 0.2], [-1.0])


# ── count_crossings(): same rule, used to report how many times a series
# crosses rather than assuming it crosses once ──────────────────────────────


def test_count_crossings_matches_crossover_on_absence():
    """count_crossings == 0 exactly when crossover returns None."""
    for x, y in [([0.1, 0.2, 0.3], [-3.0, -2.0, -1.0]),
                 ([0.1, 0.2, 0.3], [1.0, 2.0, 3.0]),
                 ([0.1, 0.2, 0.3], [1.0, 0.5, -1.0]),
                 ([], [])]:
        assert (count_crossings(x, y) == 0) == (crossover(x, y) is None)


def test_count_crossings_counts_each_event_once():
    assert count_crossings([0.1, 0.2, 0.3, 0.4], [-1.0, 1.0, 2.0, 3.0]) == 1
    # An exact zero approached from below is one event, not two.
    assert count_crossings([0.1, 0.2, 0.3], [-1.0, 0.0, 1.0]) == 1
    # Down and back up: one negative-to-positive crossing.
    assert count_crossings([0.1, 0.2, 0.3, 0.4], [1.0, -1.0, 1.0, 2.0]) == 1


def test_count_crossings_detects_more_than_one():
    x = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
    y = [-1.0, 1.0, -1.0, 1.0, -1.0, 1.0]
    assert count_crossings(x, y) == 3
    assert crossover(x, y) == pytest.approx(0.15)


def test_count_crossings_sorts_by_x():
    assert count_crossings([0.4, 0.1, 0.3, 0.2], [0.4, -0.4, 0.1, -0.1]) == 1
