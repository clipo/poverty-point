"""Schedule tests for the integrated simulation.

Supplemental section S1.3 specifies a once-per-year annual cycle: one
strategy decision, one monument-investment event, at most one new
obligation tie, at most one exotic acquisition, one reproduction draw and
one shortfall-mortality draw per band per simulated year. Before the
2026-09-03 audit remediation ``step_year`` called each seasonal phase once
per month of its season, so every one of those processes ran three times a
year. These tests pin the documented schedule.
"""

from collections import Counter

import pytest

from src.poverty_point.agents import Band
from src.poverty_point.environmental_scenarios import ShortfallParams
from src.poverty_point.integrated_simulation import (
    IntegratedSimulation, SEASON_MONTH, Season, month_to_season,
)
from src.poverty_point.parameters import default_parameters


YEARS = 6


@pytest.fixture
def counted(monkeypatch):
    """Run a short simulation, counting per-band calls to each process.

    Returns ``(sim, counts)`` where ``counts[process]`` is a Counter keyed
    by ``(year, band_id)``.
    """
    counts = {name: Counter() for name in (
        "decide_strategy", "invest_in_monument", "acquire_exotic",
        "form_obligation", "reproduce", "suffer_shortfall",
    )}
    holder = {}

    def wrap(name):
        original = getattr(Band, name)

        def wrapper(self, *args, **kwargs):
            sim = holder.get("sim")
            year = sim.year if sim is not None else -1
            counts[name][(year, self.band_id)] += 1
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Band, name, wrapper)

    for name in counts:
        wrap(name)

    params = default_parameters(seed=42)
    params.duration = YEARS
    params.burn_in = 1
    # A short recurrence guarantees at least one shortfall year inside the
    # smoke run, so the mortality-schedule assertions are not vacuous.
    sim = IntegratedSimulation(
        params=params,
        shortfall_params=ShortfallParams(mean_interval=3.0),
        seed=42,
    )
    holder["sim"] = sim
    sim.run()
    return sim, counts


def _per_band_per_year(counter):
    """Highest number of calls any single band made in any single year."""
    return max(counter.values()) if counter else 0


class TestOncePerYear:
    """Each documented annual process executes once per band per year."""

    def test_strategy_choice_once_per_band_per_year(self, counted):
        sim, counts = counted
        c = counts["decide_strategy"]
        assert len(c) == YEARS * len(sim.bands)
        assert set(c.values()) == {1}

    def test_reproduction_once_per_band_per_year(self, counted):
        sim, counts = counted
        c = counts["reproduce"]
        assert len(c) == YEARS * len(sim.bands)
        assert set(c.values()) == {1}

    def test_investment_at_most_once_per_band_per_year(self, counted):
        _sim, counts = counted
        assert _per_band_per_year(counts["invest_in_monument"]) == 1

    def test_exotic_acquisition_at_most_once_per_band_per_year(self, counted):
        _sim, counts = counted
        assert _per_band_per_year(counts["acquire_exotic"]) == 1

    def test_tie_formation_at_most_once_per_band_per_year(self, counted):
        _sim, counts = counted
        assert _per_band_per_year(counts["form_obligation"]) == 1

    def test_shortfall_mortality_at_most_once_per_band_per_year(self, counted):
        _sim, counts = counted
        assert _per_band_per_year(counts["suffer_shortfall"]) == 1

    def test_investment_and_exotics_actually_occur(self, counted):
        """The at-most-once bounds above are not vacuous."""
        _sim, counts = counted
        assert sum(counts["invest_in_monument"].values()) > 0
        assert sum(counts["acquire_exotic"].values()) > 0
        assert sum(counts["form_obligation"].values()) > 0

    def test_mortality_draw_covers_every_band_in_a_shortfall_year(self, counted):
        """In a shortfall year every band takes exactly one mortality draw."""
        sim, counts = counted
        shortfall_years = [s.year for s in sim.results.yearly_states
                           if s.in_shortfall]
        assert shortfall_years, "no shortfall occurred in the smoke run"
        for year in shortfall_years:
            drawn = [b_id for (y, b_id) in counts["suffer_shortfall"] if y == year]
            assert len(drawn) == len(sim.bands)


class TestPhaseSchedule:
    """Each seasonal phase is called once per ``step_year``."""

    def test_each_phase_runs_once(self, monkeypatch):
        params = default_parameters(seed=42)
        params.duration = 1
        sim = IntegratedSimulation(params=params, seed=42)

        calls = Counter()
        for name in ("_run_spring_dispersal", "_run_summer_aggregation",
                     "_run_fall_dispersal", "_run_winter_mortality"):
            original = getattr(sim, name)

            def wrapper(*args, _name=name, _original=original, **kwargs):
                calls[_name] += 1
                return _original(*args, **kwargs)

            monkeypatch.setattr(sim, name, wrapper)

        sim.step_year()
        assert calls == Counter({
            "_run_spring_dispersal": 1,
            "_run_summer_aggregation": 1,
            "_run_fall_dispersal": 1,
            "_run_winter_mortality": 1,
        })

    def test_one_history_entry_per_band_per_year(self):
        params = default_parameters(seed=42)
        params.duration = 5
        params.burn_in = 1
        sim = IntegratedSimulation(params=params, seed=42)
        sim.run()
        for band in sim.bands:
            assert len(band.strategy_history) == 5
            assert len(band.aggregation_history) == 5
            assert len(band.fitness_history) == 5

    def test_one_construction_record_per_year(self):
        params = default_parameters(seed=42)
        params.duration = 5
        params.burn_in = 1
        sim = IntegratedSimulation(params=params, seed=42)
        sim.run()
        # monument_history starts with a single 0.0 entry.
        assert len(sim.aggregation_site.monument_history) == 6

    def test_representative_months_are_in_their_seasons(self):
        for season, month in SEASON_MONTH.items():
            assert month_to_season(month) is season
        assert set(SEASON_MONTH) == set(Season)
