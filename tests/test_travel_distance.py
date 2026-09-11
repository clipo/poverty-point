"""Tests for the realized travel distance of the simulated landscape.

Blind audit finding A2: every reported analytical threshold was computed
at a travel distance of 100 km while the simulation's bands averaged
192.7 km to the aggregation site, and that mismatch accounted for
essentially the whole reported simulated-versus-analytical offset.
Remediation ruling R1 keeps 100 km as the analytical reference and scales
band placement so the simulation realizes it.
"""

import numpy as np
import pytest

from src.poverty_point.integrated_simulation import IntegratedSimulation
from src.poverty_point.parameters import default_parameters


REFERENCE_KM = 100.0
TOLERANCE_KM = 5.0


def _sim(seed=42, radius=None):
    params = default_parameters(seed=seed)
    params.duration = 1
    if radius is not None:
        params.environment.band_placement_radius = radius
    return IntegratedSimulation(params=params, seed=seed)


class TestRealizedTravelDistance:

    def test_default_mean_is_the_reference_distance(self):
        sim = _sim()
        assert sim.mean_travel_distance_km == pytest.approx(
            REFERENCE_KM, abs=TOLERANCE_KM
        )

    def test_recorded_value_matches_the_bands(self):
        sim = _sim()
        measured = np.mean([
            b.calculate_travel_distance(sim.aggregation_site.location)
            for b in sim.bands
        ])
        assert sim.mean_travel_distance_km == pytest.approx(measured)

    @pytest.mark.parametrize("seed", [1, 7, 17, 42, 99, 2024])
    def test_holds_across_seeds(self, seed):
        sim = _sim(seed=seed)
        assert sim.mean_travel_distance_km == pytest.approx(
            REFERENCE_KM, abs=TOLERANCE_KM
        )

    def test_radius_is_a_parameter(self):
        """Mean distance tracks 2R/3 when the placement radius changes."""
        for radius in (75.0, 150.0, 225.0):
            sim = _sim(radius=radius)
            assert sim.mean_travel_distance_km == pytest.approx(
                2.0 * radius / 3.0, abs=1.0
            )

    def test_region_extent_is_unchanged(self):
        """The landscape extent stays a separate parameter at 500 km."""
        sim = _sim()
        assert sim.params.environment.region_size == 500.0
        assert sim.env_config.region_size == 500.0

    def test_home_ranges_lie_inside_the_region(self):
        sim = _sim()
        extent = sim.env_config.region_size
        for band in sim.bands:
            x, y = band.home_location
            assert 0.0 <= x <= extent
            assert 0.0 <= y <= extent

    def test_results_carry_the_distance_with_the_epsilon(self):
        sim = _sim()
        results = sim.run()
        assert results.mean_travel_distance_km == pytest.approx(
            sim.mean_travel_distance_km
        )
        assert results.epsilon_applied == pytest.approx(sim.epsilon_applied)

    def test_decision_charges_the_distance_to_the_site(self):
        """The strategy decision and the resource ledger use one distance.

        The decision previously measured to the region centre while the
        travel deduction measured to the site's own location, so the two
        differed per band by tens of km.
        """
        sim = _sim()
        recorded = {}
        original = type(sim.bands[0]).decide_strategy

        def spy(self, *args, **kwargs):
            recorded[self.band_id] = kwargs["destination"]
            return original(self, *args, **kwargs)

        type(sim.bands[0]).decide_strategy = spy
        try:
            sim.step_year()
        finally:
            type(sim.bands[0]).decide_strategy = original

        assert recorded
        for destination in recorded.values():
            assert destination == sim.aggregation_site.location
