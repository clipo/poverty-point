"""The manifest's travel-distance reference and its guard (ruling R1).

Audit finding A2: every analytical threshold is computed at a 100 km travel
distance, while the simulated bands averaged 192.7 km from the site, so the
agent-based model was judged against a reference line no run had used, and
the resulting offset was narrated as a dynamic friction. R1 keeps 100 km as
the reference, states its empirical basis, rescales the landscape so the
bands' realized mean distance matches it, and requires every run to record
that realized mean. These tests hold the reference, its basis, the 193 km
sensitivity and the guard that enforces the field once the reruns land.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "analysis" / "build_results_manifest.py"


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_results_manifest", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def brm():
    return _load_builder()


@pytest.fixture(scope="module")
def distances(brm):
    return brm.site_distances_from_pp()


@pytest.fixture(scope="module")
def manifest(brm):
    return brm.build()


class TestReferenceDistance:
    def test_reference_is_100_km(self, brm):
        assert brm.REFERENCE_TRAVEL_DISTANCE_KM == 100.0

    def test_ten_other_table_2_sites(self, distances):
        assert distances["n_sites"] == 10

    def test_median_and_mean_match_the_ruling(self, distances):
        """The ruling states median 91 km and mean 121 km."""
        assert distances["median_km"] == pytest.approx(91.4, abs=0.5)
        assert distances["mean_km"] == pytest.approx(121.9, abs=0.5)

    def test_reference_is_the_median_rounded_to_the_nearest_hundred(self, distances):
        """Ruling R1 rounds the 91.4 km median to 100 km. The 8.6 km gap is
        the whole of the rounding, and it is smaller than the tolerance the
        guard applies to a run's realized distance."""
        assert round(distances["median_km"], -2) == pytest.approx(100.0)
        assert abs(distances["median_km"] - 100.0) < 10.0

    def test_coastal_sites_are_what_pulls_the_mean_up(self, distances):
        """The basis text says so, so the data has to."""
        per_site = distances["per_site_km"]
        assert per_site["Claiborne"] > 300 and per_site["Cedarland"] > 300
        assert distances["mean_km"] > distances["median_km"]

    def test_distance_to_a_known_site(self, brm):
        """Poverty Point to Jaketown, a distance the manuscript quotes."""
        d = brm.great_circle_km(32.636628, -91.407391, 33.234864, -90.487165)
        assert d == pytest.approx(108.6, abs=1.0)


class TestManifestEntries:
    def test_reference_entry_carries_both_numbers(self, manifest):
        entry = manifest["reference_travel_distance_km"]
        assert entry["status"] == "ok"
        value = entry["value"]
        assert value["value_km"] == 100.0
        assert value["median_km"] == pytest.approx(91.4, abs=0.5)
        assert value["mean_km"] == pytest.approx(121.9, abs=0.5)
        assert "median" in value["basis"] and "Table 2" in value["basis"]
        assert entry["source_file"] == "data/site_coordinates.csv"

    def test_sensitivity_entry(self, manifest):
        entry = manifest["sigma_star_at_193km"]
        assert entry["status"] == "ok"
        value = entry["value"]
        # The audit's 0.476 is the pre-R4 monument-only cost at 193 km.
        assert value["sigma_star_without_C_exotic"] == pytest.approx(0.476, abs=0.003)
        # Further from the site is a larger travel cost, so a higher threshold.
        assert value["sigma_star"] > value["sigma_star_at_reference_distance"]
        assert value["shift_from_reference"] == pytest.approx(
            value["sigma_star"] - value["sigma_star_at_reference_distance"])

    def test_guard_entry_lists_every_abm_input(self, brm, manifest):
        cov = manifest["travel_distance_guard_coverage"]["value"]
        assert cov["reference_km"] == 100.0
        assert cov["tolerance_km"] == 5.0
        accounted = set(cov["checked_inputs"]) | set(cov["pending_inputs"]) | set(cov["absent_inputs"])
        assert accounted == set(brm.abm_run_inputs())

    def test_every_present_input_is_checked_not_reported_pending(self, manifest):
        """Any input on disk must carry the field and be held to the reference.

        This test read the other way round while every input predated the
        ruling-R1 rerun: it asserted that something was pending, so that the
        guard could not turn a stale file into a build failure. The reruns
        have landed and the goal is now the opposite, no pending input. An
        input still absent from the working tree is reported absent rather
        than pending, so it does not reach this assertion.
        """
        cov = manifest["travel_distance_guard_coverage"]["value"]
        assert cov["pending_inputs"] == {}, (
            "an input on disk is missing mean_travel_distance_km: "
            f"{sorted(cov['pending_inputs'])}")
        assert cov["checked_inputs"], "no input was checked at all"
        for name, info in cov["checked_inputs"].items():
            assert abs(info["max"] - cov["reference_km"]) <= cov["tolerance_km"], name
            assert abs(info["min"] - cov["reference_km"]) <= cov["tolerance_km"], name
            assert info["n_rows_missing_field"] == 0, name

    def test_a_pending_input_would_still_explain_itself(self, brm):
        """A file with no such field is reported pending with the reason."""
        assert brm._realized_travel_distance({"results": [{"dominance": 1.0}]}) is None


class TestGuard:
    def test_reads_the_calibration_cache_row_shape(self, brm):
        """rows keyed by scenario, each a list of replicates.

        The calibration cache uses this shape rather than a flat results
        list, and the guard read only the flat one, so the cache reported
        pending forever even though every replicate records the field.
        """
        got = brm._realized_travel_distance({"rows": {
            "poverty_point": [{"mean_travel_distance_km": 100.0},
                              {"mean_travel_distance_km": 100.1}],
            "low": [{"mean_travel_distance_km": 99.9}],
        }})
        assert got["n_rows_with_field"] == 3
        assert got["n_rows_missing_field"] == 0
        assert got["min"] == pytest.approx(99.9)
        assert got["max"] == pytest.approx(100.1)
        assert got["scope"] == "per replicate of rows"

    def test_the_row_shape_still_reports_a_missing_field(self, brm):
        """A replicate without the field is counted, not silently dropped."""
        got = brm._realized_travel_distance({"rows": {
            "poverty_point": [{"mean_travel_distance_km": 100.0}, {"exotics_total": 5}],
        }})
        assert got["n_rows_with_field"] == 1
        assert got["n_rows_missing_field"] == 1

    def test_reads_a_top_level_field(self, brm):
        got = brm._realized_travel_distance({"mean_travel_distance_km": 99.4})
        assert got["mean"] == pytest.approx(99.4)
        assert got["min"] == got["max"] == pytest.approx(99.4)
        assert got["n_rows_missing_field"] == 0

    def test_summarizes_per_row_fields(self, brm):
        data = {"results": [{"mean_travel_distance_km": 98.0},
                            {"mean_travel_distance_km": 102.0}]}
        got = brm._realized_travel_distance(data)
        assert got["mean"] == pytest.approx(100.0)
        assert (got["min"], got["max"]) == (pytest.approx(98.0), pytest.approx(102.0))
        assert got["n_rows_with_field"] == 2

    def test_absent_field_is_none(self, brm):
        assert brm._realized_travel_distance({"epsilon_applied": 0.35}) is None
        assert brm._realized_travel_distance({"results": [{"dominance": 1.0}]}) is None

    def test_rows_straddling_the_reference_cannot_average_through(self, brm, tmp_path, monkeypatch):
        """A grid file mixing 50 km and 150 km rows means to 100 km. The guard
        checks the furthest row, so it aborts anyway."""
        straddle = tmp_path / "straddle.json"
        straddle.write_text(json.dumps({"results": [
            {"mean_travel_distance_km": 50.0}, {"mean_travel_distance_km": 150.0}]}))
        monkeypatch.setattr(brm, "abm_run_inputs", lambda: {"straddle": straddle})
        with pytest.raises(SystemExit) as exc:
            brm.audit_travel_distance()
        assert "50.0" in str(exc.value) and "150.0" in str(exc.value)

    def test_partially_written_file_is_pending_not_checked(self, brm, tmp_path, monkeypatch):
        partial = tmp_path / "partial.json"
        partial.write_text(json.dumps({"results": [
            {"mean_travel_distance_km": 99.0}, {"dominance": 1.0}]}))
        monkeypatch.setattr(brm, "abm_run_inputs", lambda: {"partial": partial})
        cov = brm.audit_travel_distance()
        assert cov["checked_inputs"] == {}
        assert "1 of 2 rows" in cov["pending_inputs"]["partial"]["note"]

    def test_out_of_tolerance_input_aborts_the_build(self, brm, tmp_path, monkeypatch):
        """A run at the ABM's old 193 km must stop the manifest, not slip
        through: that mismatch is audit finding A2 itself."""
        bad = tmp_path / "bad_run.json"
        bad.write_text(json.dumps({"git_head": "deadbeef", "mean_travel_distance_km": 192.7}))
        monkeypatch.setattr(brm, "abm_run_inputs", lambda: {"bad_run": bad})
        with pytest.raises(SystemExit) as exc:
            brm.audit_travel_distance()
        message = str(exc.value)
        assert "192.7" in message and "100" in message

    def test_within_tolerance_input_is_checked_not_pending(self, brm, tmp_path, monkeypatch):
        good = tmp_path / "good_run.json"
        good.write_text(json.dumps({"git_head": "cafe", "mean_travel_distance_km": 97.5}))
        monkeypatch.setattr(brm, "abm_run_inputs", lambda: {"good_run": good})
        cov = brm.audit_travel_distance()
        assert cov["checked_inputs"]["good_run"]["mean"] == pytest.approx(97.5)
        assert cov["pending_inputs"] == {}

    def test_edge_of_tolerance_passes(self, brm, tmp_path, monkeypatch):
        edge = tmp_path / "edge_run.json"
        edge.write_text(json.dumps({"mean_travel_distance_km": 105.0}))
        monkeypatch.setattr(brm, "abm_run_inputs", lambda: {"edge_run": edge})
        cov = brm.audit_travel_distance()
        assert cov["checked_inputs"]["edge_run"]["mean"] == pytest.approx(105.0)
