"""The results manifest refuses to build from a stage-3 input at the wrong
ecotone advantage (Ruling P2-10 / P2-11 review minor 1).

Every ABM input to results/analysis/canonical_results_manifest.json is
supposed to have been run at epsilon = 0.35 and to record what the model
actually applied in `epsilon_applied`. Reading the declared `epsilon`
instead is what P2-10 caught: a sweep can declare one value and apply
another, and every sigma derived from it is then wrong without anything
about the file looking wrong. build_results_manifest.require_epsilon_applied
is the guard, so it needs a test that each failure mode actually aborts
rather than passing quietly.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "analysis" / "build_results_manifest.py"


def _load_builder():
    """Import the manifest builder by path without running main().

    It is a script rather than an installed module, so there is no package
    to import it from. Executing the module runs its imports and constants
    only; main() is guarded by __name__ == "__main__" and writes nothing
    here.
    """
    spec = importlib.util.spec_from_file_location("build_results_manifest", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def brm():
    return _load_builder()


@pytest.fixture
def some_path():
    return ROOT / "results" / "ablation" / "phase_transition_sweep.json"


def test_passes_and_returns_the_applied_value(brm, some_path):
    """The one accepted case: declared and applied both the canonical 0.35."""
    value = brm.require_epsilon_applied(
        {"epsilon": 0.35, "epsilon_applied": 0.35}, some_path)
    assert value == pytest.approx(0.35)
    assert isinstance(value, float)


def test_missing_epsilon_applied_aborts(brm, some_path):
    """A file recording only the declared epsilon is not good enough."""
    with pytest.raises(SystemExit) as exc:
        brm.require_epsilon_applied({"epsilon": 0.35}, some_path)
    assert "epsilon_applied" in str(exc.value)


def test_wrong_applied_value_aborts(brm, some_path):
    """The pre-P2-10 failure: the model ran at an epsilon nobody intended."""
    with pytest.raises(SystemExit) as exc:
        brm.require_epsilon_applied(
            {"epsilon": 0.35, "epsilon_applied": 0.30}, some_path)
    message = str(exc.value)
    assert "0.3" in message
    assert "0.35" in message


def test_declared_applied_mismatch_aborts(brm, some_path):
    """Applied is canonical but the file declares something else.

    This is the case a check on epsilon_applied alone would let through,
    and it still matters: the declared value is what a reader or the
    manuscript would quote from the file.
    """
    with pytest.raises(SystemExit) as exc:
        brm.require_epsilon_applied(
            {"epsilon": 0.30, "epsilon_applied": 0.35}, some_path)
    assert "declares" in str(exc.value)


def test_null_applied_aborts(brm, some_path):
    """epsilon_applied is initialized to None before the first simulation
    writes it, so a run that produced no simulations must not pass."""
    with pytest.raises(SystemExit) as exc:
        brm.require_epsilon_applied(
            {"epsilon": 0.35, "epsilon_applied": None}, some_path)
    assert "None" in str(exc.value)


def test_non_dict_input_aborts(brm, some_path):
    with pytest.raises(SystemExit):
        brm.require_epsilon_applied([{"epsilon_applied": 0.35}], some_path)


def test_every_real_stage3_input_passes(brm):
    """The five committed stage-3 inputs that fix epsilon all satisfy the guard.

    The two phase-space files are deliberately excluded: they sweep epsilon
    across a grid, so no single applied value describes them, and they carry
    a per-row epsilon instead.
    """
    inputs = [
        brm.F_PHASE_TRANSITION,
        brm.F_MEMORY_PROBE,
        brm.F_INITIAL_ADOPTION,
        brm.F_FIGURE8,
        brm.F_CALIBRATION,
    ]
    for path in inputs:
        data = brm.load_json(path)
        if data is None:
            pytest.skip(f"{path} not present in this working tree")
        assert brm.require_epsilon_applied(data, path) == pytest.approx(0.35)


def test_required_epsilon_is_the_canonical_value(brm):
    assert brm.REQUIRED_EPSILON_APPLIED == 0.35
