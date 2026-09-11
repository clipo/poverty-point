"""The memory-probe bootstrap (Ruling P2-9) behaves as its docstring claims.

Branch review minor 6: `bootstrap_crossover_shift` produces the interval the
manuscript quotes for the memory-adjustment null, and it had no test. The
estimator is the full-series, unconditional design: resample every cell,
rebuild the whole ten-point series, locate the crossover with the project's
shared rule, and difference the memory-off and memory-on crossover
distributions.

These tests do not re-run any simulation. They exercise the estimator against
the committed probe and sweep JSON at a small resample count, plus synthetic
inputs for the pieces.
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

from axis_convention import crossover  # noqa: E402

PROBE_SCRIPT = ROOT / "scripts" / "analysis" / "run_memory_probe.py"
PROBE_JSON = ROOT / "results" / "ablation" / "memory_probe.json"
SWEEP_JSON = ROOT / "results" / "ablation" / "phase_transition_sweep.json"

# Small enough to keep the suite fast, large enough that percentiles mean
# something. The committed numbers come from 20000; these tests check the
# estimator's behavior, not those specific digits.
N_BOOT = 300
SEED = 4242


@pytest.fixture(scope="module")
def probe_module():
    spec = importlib.util.spec_from_file_location("run_memory_probe", PROBE_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def probe_results():
    if not PROBE_JSON.exists():
        pytest.skip(f"{PROBE_JSON} not present in this working tree")
    with open(PROBE_JSON) as f:
        return json.load(f)


def test_series_crossover_delegates_to_the_shared_rule(probe_module):
    x = np.array([0.2, 0.3, 0.4, 0.5])
    y = np.array([-1.0, -0.5, 0.5, 1.0])
    assert probe_module._series_crossover(x, y) == crossover(x, y)


def test_bootstrap_all_cells_shapes_and_bounds(probe_module):
    """Each resampled cell mean must lie inside that cell's own range.

    Resampling is with replacement within a cell, so no resample can produce a
    mean outside the cell's observed min and max. This is what catches a cell
    index or a transposed array.
    """
    dom = {"0.1": [-0.4, -0.2, -0.3], "0.2": [0.1, 0.3, 0.2]}
    sigma = {"0.1": [0.30, 0.31, 0.32], "0.2": [0.40, 0.41, 0.42]}
    targets = [0.1, 0.2]
    rng = np.random.default_rng(1)
    dom_boot, sigma_boot = probe_module._bootstrap_all_cells(
        dom, sigma, targets, 50, rng)

    assert dom_boot.shape == (50, 2)
    assert sigma_boot.shape == (50, 2)
    for j, t in enumerate(targets):
        assert dom_boot[:, j].min() >= min(dom[str(t)])
        assert dom_boot[:, j].max() <= max(dom[str(t)])
        assert sigma_boot[:, j].min() >= min(sigma[str(t)])
        assert sigma_boot[:, j].max() <= max(sigma[str(t)])


def test_bootstrap_all_cells_is_reproducible_from_the_seed(probe_module):
    dom = {"0.1": [-0.4, -0.2, -0.3], "0.2": [0.1, 0.3, 0.2]}
    sigma = {"0.1": [0.30, 0.31, 0.32], "0.2": [0.40, 0.41, 0.42]}
    a = probe_module._bootstrap_all_cells(
        dom, sigma, [0.1, 0.2], 20, np.random.default_rng(7))
    b = probe_module._bootstrap_all_cells(
        dom, sigma, [0.1, 0.2], 20, np.random.default_rng(7))
    assert np.array_equal(a[0], b[0])
    assert np.array_equal(a[1], b[1])


def test_bootstrap_returns_none_when_a_cell_is_empty(probe_module, probe_results):
    """A probe that has not finished every cell must not yield an interval."""
    incomplete = dict(probe_results)
    incomplete["dominance"] = dict(probe_results["dominance"])
    first = str(probe_results["sigma_site_targets"][0])
    incomplete["dominance"][first] = []
    assert probe_module.bootstrap_crossover_shift(
        incomplete, 0.35, n_boot=10, seed=SEED) is None


@pytest.fixture(scope="module")
def boot(probe_module, probe_results):
    if not SWEEP_JSON.exists():
        pytest.skip(f"{SWEEP_JSON} not present in this working tree")
    result = probe_module.bootstrap_crossover_shift(
        probe_results, 0.35, n_boot=N_BOOT, seed=SEED)
    if result is None:
        pytest.skip("bootstrap declined to run against the committed inputs")
    return result


def test_bootstrap_emits_every_documented_field(boot):
    expected = {
        "crossover_regional_ci95", "crossover_regional_sd_bootstrap",
        "crossover_regional_memory_on_sd_bootstrap", "crossover_site_ci95",
        "crossover_regional_memory_on", "crossover_site_memory_on",
        "shift_regional_vs_memory_on_ci95", "p_shift_regional_le_0",
        "bootstrap_n_resamples", "bootstrap_seed", "bootstrap_method",
        "n_resamples_no_crossing_off", "n_resamples_no_crossing_on",
        "n_resamples_multiple_crossings_off", "n_resamples_multiple_crossings_on",
        "bootstrap_valid_fraction_off", "bootstrap_valid_fraction_shift",
        "bootstrap_note", "bootstrap_source_memory_on_file",
    }
    assert expected <= set(boot)
    assert boot["bootstrap_method"] == "full_series_all_cells_resampled"
    assert boot["bootstrap_n_resamples"] == N_BOOT
    assert boot["bootstrap_seed"] == SEED


def test_intervals_are_ordered_and_bracket_the_point_estimate(boot, probe_results):
    lo, hi = boot["crossover_regional_ci95"]
    assert lo < hi
    assert lo <= probe_results["crossover_regional"] <= hi

    slo, shi = boot["crossover_site_ci95"]
    assert slo < shi
    # The site interval is the regional one scaled by (1 - epsilon).
    assert slo == pytest.approx(lo * 0.65)
    assert shi == pytest.approx(hi * 0.65)

    shift_lo, shift_hi = boot["shift_regional_vs_memory_on_ci95"]
    assert shift_lo < shift_hi


def test_memory_on_crossover_comes_from_the_sweep(boot):
    with open(SWEEP_JSON) as f:
        sweep = json.load(f)
    targets = sweep["sigma_site_targets"]
    means = np.array([np.mean(sweep["dominance_signal"][str(t)]) for t in targets])
    sigmas = np.array(
        [np.mean(sweep["mean_sigma_regional_signal"][str(t)]) for t in targets])
    assert boot["crossover_regional_memory_on"] == crossover(sigmas, means)


def test_every_resample_crossed_and_none_was_excluded(boot):
    """The committed series are clean: one crossing per resample, both sides."""
    assert boot["n_resamples_no_crossing_off"] == 0
    assert boot["n_resamples_no_crossing_on"] == 0
    assert boot["n_resamples_multiple_crossings_off"] == 0
    assert boot["n_resamples_multiple_crossings_on"] == 0
    assert boot["bootstrap_valid_fraction_off"] == 1.0
    assert boot["bootstrap_valid_fraction_shift"] == 1.0
    assert "exactly once" in boot["bootstrap_note"]


def test_p_shift_is_a_probability(boot):
    assert 0.0 <= boot["p_shift_regional_le_0"] <= 1.0


def test_bootstrap_is_deterministic_for_a_fixed_seed(probe_module, probe_results, boot):
    again = probe_module.bootstrap_crossover_shift(
        probe_results, 0.35, n_boot=N_BOOT, seed=SEED)
    assert again["crossover_regional_ci95"] == boot["crossover_regional_ci95"]
    assert again["shift_regional_vs_memory_on_ci95"] == boot["shift_regional_vs_memory_on_ci95"]
    assert again["p_shift_regional_le_0"] == boot["p_shift_regional_le_0"]


def test_a_different_seed_moves_the_interval(probe_module, probe_results, boot):
    """Confirms the seed is actually threaded into the resampling."""
    other = probe_module.bootstrap_crossover_shift(
        probe_results, 0.35, n_boot=N_BOOT, seed=SEED + 1)
    assert other["crossover_regional_ci95"] != boot["crossover_regional_ci95"]
