"""Provenance guarantees on the agent-based outputs.

Two defects on this branch came from a result file that looked complete and
current while being neither, and neither had a test.

The first: `run_factorial_channel_ablation.py` resumed a checkpoint written by
an earlier batch at a different exotic cost, finished in 0.0 minutes, and wrote
the earlier parameter set's 128 cells under the new commit's `git_head`
(commit 12f7d3f). Nothing in the output distinguished it from a genuine run.

The second: `results/ablation/phase_transition_sweep.json` stamps a `git_head`
whose tree carries a different `C_exotic` than the run used, because the batch
was launched from a working tree holding an uncommitted value
(final-branch-review BL-8). A commit hash names a tree, not a parameter set.

These tests hold the two fixes: every simulation output records the exotic cost
it was produced at, and the scripts that write checkpoints delete them on a
successful run so a later batch cannot resume one.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))

from poverty_point.signaling_core import AggregationParams  # noqa: E402

ABM_OUTPUTS = [
    "results/ablation/phase_transition_sweep.json",
    "results/ablation/memory_probe.json",
    "results/ablation/initial_adoption_experiment.json",
    "results/ablation/factorial_channel_ablation.json",
    "results/analysis/figure_8_ensemble.json",
    "results/analysis/price_decomposition.json",
    "results/analysis/phase_space_replicated.json",
    "results/analysis/phase_space_fine.json",
    "results/calibration_replicates/calibration_replicates.json",
]

# Scripts that emit a simulation output and must record the cost they ran at.
EMITTING_SCRIPTS = [
    "scripts/analysis/signal_conditional_ablation_sweep.py",
    "scripts/analysis/run_memory_probe.py",
    "scripts/analysis/run_initial_adoption_experiment.py",
    "scripts/analysis/run_figure_8_ensemble.py",
    "scripts/analysis/run_price_decomposition.py",
    "scripts/analysis/run_factorial_channel_ablation.py",
    "scripts/analysis/run_phase_space_replicated.py",
    "scripts/run_fine_phase_space.py",
    "scripts/figure_generation/create_figure_12_calibration.py",
]

# The two scripts that checkpoint, and the batch runners that clear them.
CHECKPOINTING_SCRIPTS = [
    "scripts/analysis/run_factorial_channel_ablation.py",
    "scripts/analysis/run_phase_space_replicated.py",
]
BATCH_SCRIPTS = [
    "scripts/run_remediation_rerun.sh",
    "scripts/run_exotic_fixedpoint_rerun.sh",
]


def _load(rel):
    path = ROOT / rel
    if not path.exists():
        pytest.skip(f"{rel} not present in this working tree")
    return json.loads(path.read_text())


class TestCExoticIsRecorded:
    @pytest.mark.parametrize("rel", ABM_OUTPUTS)
    def test_output_records_the_cost_it_ran_at(self, rel):
        """git_head names a tree; this names the parameter."""
        data = _load(rel)
        assert "C_exotic_applied" in data, (
            f"{rel} has no C_exotic_applied, so nothing in version control says "
            f"which exotic cost produced it")

    @pytest.mark.parametrize("rel", ABM_OUTPUTS)
    def test_output_matches_the_analytical_default(self, rel):
        """The simulations and the thresholds must be at one parameter set."""
        data = _load(rel)
        assert data["C_exotic_applied"] == AggregationParams().C_exotic

    @pytest.mark.parametrize("script", EMITTING_SCRIPTS)
    def test_script_writes_the_field_from_the_live_parameter(self, script):
        """Not a literal: a pinned number would go stale exactly as git_head did."""
        text = (ROOT / script).read_text()
        assert "C_exotic_applied" in text, f"{script} does not record the cost"
        assert re.search(
            r'["\']C_exotic_applied["\']\s*:\s*float\(AggregationParams\(\)\.C_exotic\)',
            text), (f"{script} must write C_exotic_applied from the live "
                    f"AggregationParams, not from a literal")

    def test_the_sweep_is_the_file_that_needed_this(self):
        """The BL-8 case, kept explicit so the fix is not silently reverted.

        The sweep once stamped a git_head whose tree carried a different
        C_exotic than the run used. Its own recorded threshold is the witness:
        that number is a function of the cost, and it agrees with the stamped
        one. Until 2026-11-17 the file also carried a hand-written
        code_state_note, because that run had been launched from a dirty
        tree. The current file was produced by
        scripts/run_shock_correlation_rerun.sh, which refuses to start with
        uncommitted changes under src/ or scripts/, so its stamped head is
        the tree it ran from and no note is needed.
        """
        from poverty_point.signaling_core import critical_threshold

        data = _load("results/ablation/phase_transition_sweep.json")
        expected = critical_threshold(
            epsilon=float(data["epsilon"]), n_agg=int(data["n_agg"]),
            agg_params=AggregationParams(C_exotic=data["C_exotic_applied"]),
        )["sigma_star"]
        assert data["sigma_star_regional"] == pytest.approx(expected, abs=1e-9)


class TestCheckpointsCannotOutliveTheirRun:
    @pytest.mark.parametrize("script", CHECKPOINTING_SCRIPTS)
    def test_script_deletes_its_own_checkpoint_on_success(self, script):
        """The defect that corrupted a committed result had no test at all."""
        text = (ROOT / script).read_text()
        assert "partial_file.unlink()" in text, (
            f"{script} writes a checkpoint but never removes it, so a later "
            f"batch can resume a run made at different parameters")

    @pytest.mark.parametrize("script", CHECKPOINTING_SCRIPTS)
    def test_the_smoke_path_keeps_its_checkpoint(self, script):
        """--smoke is documented as leaving both files for its caller."""
        text = (ROOT / script).read_text()
        assert re.search(r"if args\.smoke:.*\n.*caller should delete both",
                         text), f"{script} changed its --smoke contract"

    @pytest.mark.parametrize("script", BATCH_SCRIPTS)
    def test_batch_clears_checkpoints_before_running(self, script):
        text = (ROOT / script).read_text()
        assert "-name '*_partial*.json'" in text, (
            f"{script} must clear checkpoints by a pattern that allows a suffix "
            f"after '_partial'; a '_partial.json'-anchored glob misses "
            f"phase_space_replicated_partial_randompartner.json")

    @pytest.mark.parametrize("script", BATCH_SCRIPTS)
    def test_the_pattern_does_not_swallow_analysis_outputs(self, script):
        """It must not match a file whose name merely starts with 'partial'."""
        text = (ROOT / script).read_text()
        assert "-name '*partial*.json'" not in text, (
            f"{script} uses a pattern without the leading underscore, which "
            f"would delete results/sensitivity/partial_correlation_eps_nagg.json")

    def test_no_checkpoint_is_live_in_the_tree(self):
        """A checkpoint under results/ outside an archive is a stale run."""
        live = [p for p in ROOT.glob("results/**/*_partial*.json")
                if not p.relative_to(ROOT).parts[1].startswith("_pre")]
        assert live == [], f"stale checkpoint(s): {[str(p) for p in live]}"


class TestManifestGuard:
    def test_manifest_asserts_the_cost_on_every_input(self):
        manifest = _load("results/analysis/canonical_results_manifest.json")
        entries = manifest.get("entries", manifest)
        cov = entries["c_exotic_guard_coverage"]
        cov = cov.get("value", cov)
        assert cov["expected_C_exotic"] == AggregationParams().C_exotic
        assert cov["pending_inputs"] == {}, cov["pending_inputs"]
        assert cov["absent_inputs"] == {}, cov["absent_inputs"]
        assert len(cov["checked_inputs"]) == 9
        for name, value in cov["checked_inputs"].items():
            assert value == AggregationParams().C_exotic, name

    def test_the_guard_aborts_on_a_mismatch(self, tmp_path):
        """Proved by running the builder against a tampered input."""
        import build_results_manifest as brm

        target = ROOT / "results/ablation/memory_probe.json"
        original = target.read_bytes()
        data = json.loads(original)
        data["C_exotic_applied"] = 0.0485
        target.write_text(json.dumps(data, indent=2))
        try:
            with pytest.raises(SystemExit) as exc:
                brm.audit_c_exotic_applied()
            assert "C_exotic guard" in str(exc.value)
        finally:
            target.write_bytes(original)
