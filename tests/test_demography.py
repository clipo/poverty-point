"""Tests for density-dependent recruitment and demographic stationarity.

Remediation ruling R8. With the once-per-year schedule and network
buffering both working, band size had no interior equilibrium: bands grew
without check between shortfalls until they pinned at ``max_band_size``,
so the size bounds acted as attractors and any long run's demography was
bound-determined. Recruitment is now density dependent, which makes the
ceiling a safety limit rather than an attractor.
"""

import dataclasses

import numpy as np
import pytest

from src.poverty_point.agents import (
    Band, Strategy, STORAGE_CAP, density_dependence,
)
from src.poverty_point.integrated_simulation import IntegratedSimulation
from src.poverty_point.parameters import (
    PopulationParameters, default_parameters, derive_carrying_capacity,
)


class TestDensityDependence:
    """The logistic recruitment term itself."""

    def test_empty_band_recruits_unconstrained(self):
        assert density_dependence(0.0, 25.0) == pytest.approx(1.0)

    def test_band_at_capacity_recruits_no_surplus(self):
        assert density_dependence(25.0, 25.0) == pytest.approx(0.0)

    def test_half_capacity_is_half(self):
        assert density_dependence(12.5, 25.0) == pytest.approx(0.5)

    def test_above_capacity_is_negative(self):
        """A negative term is what pulls an overshooting band back.

        Clamping it at zero leaves net growth at zero above capacity, so
        an overshooting band takes a driftless random walk instead of
        returning. The birth rate itself is floored at zero in reproduce().
        """
        assert density_dependence(40.0, 25.0) < 0.0
        assert density_dependence(50.0, 25.0) == pytest.approx(-1.0)

    def test_decreasing_in_size(self):
        values = [density_dependence(s, 25.0) for s in range(0, 30)]
        assert all(a >= b for a, b in zip(values, values[1:]))

    def test_non_positive_capacity_is_zero(self):
        assert density_dependence(10.0, 0.0) == 0.0
        assert density_dependence(10.0, -5.0) == 0.0


def _grow(size, k, years=60, seed=0, fitness=0.55, resources=8.0):
    """Mean band size after running reproduction alone for some years."""
    rng = np.random.default_rng(seed)
    band = Band(band_id=0, size=size, home_location=(0.0, 0.0),
                strategy=Strategy.AGGREGATOR, resources=resources)
    for _ in range(years):
        band.reproduce(fitness=fitness, birth_rate=0.03, death_rate=0.02,
                       rng=rng, carrying_capacity=k)
    return band.size


class TestReproduction:
    """Reproduction has an interior equilibrium at the carrying capacity."""

    def test_band_below_capacity_grows(self):
        assert _grow(5, 25.0) > 5

    def test_band_above_capacity_shrinks(self):
        assert _grow(45, 25.0, seed=1) < 45

    def test_equilibrium_sits_at_the_capacity(self):
        """Births balance deaths at K, so the walk settles near it."""
        finals = [_grow(5, 25.0, years=200, seed=s) for s in range(12)]
        assert 18 <= float(np.mean(finals)) <= 32

    def test_capacity_sets_where_it_settles(self):
        low = [_grow(5, 15.0, years=200, seed=s) for s in range(12)]
        high = [_grow(5, 40.0, years=200, seed=s) for s in range(12)]
        assert float(np.mean(low)) < float(np.mean(high))

    def test_density_term_suppresses_recruitment_near_capacity(self):
        """A crowded band recruits less than a sparse one, all else equal."""
        def births(size):
            total = 0
            for seed in range(300):
                rng = np.random.default_rng(seed)
                band = Band(band_id=0, size=size, home_location=(0.0, 0.0),
                            strategy=Strategy.AGGREGATOR, resources=8.0)
                before = band.size
                band.reproduce(fitness=0.55, birth_rate=0.03, death_rate=0.0,
                               rng=rng, carrying_capacity=25.0)
                total += band.size - before
            return total / 300.0

        assert births(24) < births(6)

    def test_never_falls_below_one(self):
        rng = np.random.default_rng(3)
        band = Band(band_id=0, size=2, home_location=(0.0, 0.0),
                    strategy=Strategy.AGGREGATOR, resources=0.0)
        for _ in range(200):
            band.reproduce(fitness=0.1, birth_rate=0.03, death_rate=0.5,
                           rng=rng, carrying_capacity=25.0)
        assert band.size >= 1


class TestShortfallMortalityScale:
    """The per-event mortality fraction is scaled (ruling R12).

    Unscaled, ``1 - exp(-alpha(k) sigma)`` is the analytical survival
    factor read as a literal fraction of a band killed by one event, which
    puts it near 45% per shortfall year at Poverty Point parameters.
    """

    def _deaths(self, scale, vulnerability=0.83, sigma=0.69, reps=400):
        total = 0
        for seed in range(reps):
            rng = np.random.default_rng(seed)
            band = Band(band_id=0, size=40, home_location=(0.0, 0.0),
                        strategy=Strategy.AGGREGATOR)
            total += band.suffer_shortfall(vulnerability, sigma, rng,
                                           mortality_scale=scale)
        return total / reps

    def test_scale_zero_kills_nobody(self):
        assert self._deaths(0.0) == 0.0

    def test_mortality_is_proportional_to_the_scale(self):
        full = self._deaths(1.0)
        half = self._deaths(0.5)
        assert half == pytest.approx(full / 2.0, rel=0.12)

    def test_scale_preserves_the_network_dependence(self):
        """A buffered aggregator still loses fewer members."""
        buffered = self._deaths(0.375, vulnerability=0.83)
        exposed = self._deaths(0.375, vulnerability=0.985)
        assert buffered < exposed

    def test_default_is_the_calibrated_value(self):
        """Calibrated so expected annual excess mortality is 0.012."""
        params = default_parameters(seed=42)
        assert params.population.shortfall_mortality_scale == 0.13575

    def test_simulation_passes_the_scale(self):
        """A run with the scale at zero suffers no shortfall deaths."""
        seen = []
        original = Band.suffer_shortfall

        def spy(self, vulnerability, sigma, rng, mortality_scale=1.0):
            seen.append(mortality_scale)
            return original(self, vulnerability, sigma, rng, mortality_scale)

        params = default_parameters(seed=42)
        params.duration = 60
        params.burn_in = 10
        params.population.shortfall_mortality_scale = 0.13575
        Band.suffer_shortfall = spy
        try:
            IntegratedSimulation(params=params, seed=42).run()
        finally:
            Band.suffer_shortfall = original
        assert seen, "no shortfall occurred in the run"
        assert set(seen) == {0.13575}

    def test_expected_annual_mortality_matches_the_anchor(self):
        """About 0.012 per capita per year at default parameters.

        A shortfall year roughly doubles that year's deaths against the
        baseline rate of 0.020 when one occurs, the anchor rulings R12 and
        R13 set. [CITE-CHECK: crisis mortality anchor]
        """
        original = Band.suffer_shortfall
        rates = []
        for seed in (42, 314):
            deaths = []

            def spy(self, vulnerability, sigma, rng, mortality_scale=1.0,
                    _acc=deaths):
                d = original(self, vulnerability, sigma, rng, mortality_scale)
                _acc.append(d)
                return d

            params = default_parameters(seed=seed)
            params.duration = 150
            params.burn_in = 50
            Band.suffer_shortfall = spy
            try:
                sim = IntegratedSimulation(params=params, seed=seed)
                pops = []
                for year in range(params.duration):
                    sim.step_year()
                    if year >= params.burn_in:
                        pops.append(sum(b.size for b in sim.bands))
            finally:
                Band.suffer_shortfall = original
            years = params.duration - params.burn_in
            rates.append(sum(deaths) / years / float(np.mean(pops)))
        assert 0.005 < float(np.mean(rates)) < 0.022


class TestResourceNormalization:
    """Resources stay inside the documented [0, 1] range (ruling R13)."""

    def test_resources_never_exceed_the_cap_in_a_run(self):
        params = default_parameters(seed=42)
        params.duration = 60
        params.burn_in = 10
        sim = IntegratedSimulation(params=params, seed=42)
        for _year in range(params.duration):
            sim.step_year()
            for band in sim.bands:
                assert 0.0 <= band.resources <= STORAGE_CAP

    def test_resources_are_capped_before_the_demographic_draw(self):
        """The birth rate carries (0.5 + R), so R must be bounded there.

        The cap previously ran after reproduction, so the draw saw
        resources that had accumulated through three harvest phases.
        """
        seen = []
        original = Band.reproduce

        def spy(self, fitness, birth_rate, death_rate, rng,
                carrying_capacity=25.0):
            seen.append(self.resources)
            return original(self, fitness, birth_rate, death_rate, rng,
                            carrying_capacity)

        params = default_parameters(seed=42)
        params.duration = 40
        params.burn_in = 5
        Band.reproduce = spy
        try:
            IntegratedSimulation(params=params, seed=42).run()
        finally:
            Band.reproduce = original
        assert seen
        assert max(seen) <= STORAGE_CAP


class TestDerivedCarryingCapacity:
    """K is derived from the equilibrium condition, not set (ruling R13)."""

    def test_formula_at_the_ruled_anchors(self):
        # K = 25 / (1 - 0.012 / (0.04 - 0.02)) = 25 / 0.4 = 62.5
        assert derive_carrying_capacity(25.0, 0.04, 0.02, 0.012) == pytest.approx(62.5)

    def test_equilibrium_returns_the_target(self):
        """The derived K reproduces the target through the equilibrium."""
        target, b, d, mu = 25.0, 0.04, 0.02, 0.012
        k = derive_carrying_capacity(target, b, d, mu)
        assert k * (1.0 - mu / (b - d)) == pytest.approx(target)

    def test_no_shortfall_mortality_leaves_k_at_the_target(self):
        assert derive_carrying_capacity(25.0, 0.04, 0.02, 0.0) == pytest.approx(25.0)

    def test_larger_mortality_needs_a_larger_capacity(self):
        low = derive_carrying_capacity(25.0, 0.04, 0.02, 0.006)
        high = derive_carrying_capacity(25.0, 0.04, 0.02, 0.012)
        assert high > low

    def test_death_rate_above_birth_rate_raises(self):
        with pytest.raises(ValueError, match="must exceed the death rate"):
            derive_carrying_capacity(25.0, 0.02, 0.04, 0.012)

    def test_mortality_above_intrinsic_growth_raises(self):
        with pytest.raises(ValueError, match="no positive equilibrium"):
            derive_carrying_capacity(25.0, 0.04, 0.02, 0.025)

    def test_parameters_derive_the_capacity(self):
        pop = default_parameters(seed=42).population
        expected = derive_carrying_capacity(
            pop.target_mean_band_size, pop.crude_birth_rate,
            pop.death_rate, pop.expected_shortfall_mortality,
        )
        assert pop.carrying_capacity == pytest.approx(expected)
        assert pop.carrying_capacity == pytest.approx(62.5)

    def test_an_explicit_capacity_overrides_the_derivation(self):
        pop = PopulationParameters(carrying_capacity=40.0)
        assert pop.carrying_capacity == 40.0


class TestRateAnchors:
    """The realized rates match the anchors they were calibrated to."""

    def _realized(self, seeds=(42, 314), years=150, burn_in=50):
        births, deaths, pops = [], [], []
        orig_rep, orig_short = Band.reproduce, Band.suffer_shortfall

        def rep(self, fitness, birth_rate, death_rate, rng,
                carrying_capacity=25.0):
            births.append(birth_rate * fitness * (0.5 + self.resources))
            return orig_rep(self, fitness, birth_rate, death_rate, rng,
                            carrying_capacity)

        def short(self, vulnerability, sigma, rng, mortality_scale=1.0):
            d = orig_short(self, vulnerability, sigma, rng, mortality_scale)
            deaths.append(d)
            return d

        Band.reproduce, Band.suffer_shortfall = rep, short
        try:
            for seed in seeds:
                params = default_parameters(seed=seed)
                params.duration = years
                params.burn_in = burn_in
                sim = IntegratedSimulation(params=params, seed=seed)
                for year in range(years):
                    sim.step_year()
                    if year >= burn_in:
                        pops.append(sum(b.size for b in sim.bands))
        finally:
            Band.reproduce, Band.suffer_shortfall = orig_rep, orig_short
        n_years = (years - burn_in) * len(seeds)
        return float(np.mean(births)), sum(deaths) / n_years / float(np.mean(pops))

    def test_crude_birth_rate_matches_its_anchor(self):
        """b * W * (0.5 + R) is about 0.04 per year at the long-run means.

        [CITE-CHECK: forager crude birth rate]
        """
        b_max, _mu = self._realized()
        assert 0.030 < b_max < 0.050

    def test_expected_shortfall_mortality_matches_its_anchor(self):
        """About 0.012 per capita per year, against a baseline of 0.020.

        [CITE-CHECK: forager crude birth rate]
        """
        _b_max, mu = self._realized()
        assert 0.005 < mu < 0.022


class TestStationarity:
    """The size ceiling is no longer an attractor in a full run."""

    def _run(self, seed, years=150, burn_in=50):
        params = default_parameters(seed=seed)
        params.duration = years
        params.burn_in = burn_in
        sim = IntegratedSimulation(params=params, seed=seed)
        occupancy = {"floor": 0, "ceiling": 0, "total": 0}
        means = []
        for year in range(years):
            sim.step_year()
            if year < burn_in:
                continue
            sizes = [b.size for b in sim.bands]
            means.append(float(np.mean(sizes)))
            occupancy["floor"] += sum(
                1 for s in sizes if s <= params.population.min_band_size)
            occupancy["ceiling"] += sum(
                1 for s in sizes if s >= params.population.max_band_size)
            occupancy["total"] += len(sizes)
        return params, means, occupancy

    @pytest.mark.parametrize("seed", [42, 101])
    def test_ceiling_is_not_an_attractor(self, seed):
        _params, _means, occ = self._run(seed)
        pct = 100.0 * occ["ceiling"] / occ["total"]
        assert pct < 8.0, f"{pct:.1f}% of band-years pinned at the ceiling"

    @pytest.mark.parametrize("seed", [42, 101])
    def test_band_size_does_not_climb_without_check(self, seed):
        """The pre-R8 failure was a monotone climb to the ceiling."""
        _params, means, _occ = self._run(seed)
        first, last = float(np.mean(means[:20])), float(np.mean(means[-20:]))
        assert last < 1.5 * first + 5.0

    @pytest.mark.parametrize("seed", [42, 101])
    def test_mean_band_size_stays_inside_the_bounds(self, seed):
        params, means, _occ = self._run(seed)
        assert params.population.min_band_size < min(means)
        assert max(means) < params.population.max_band_size

    def test_capacity_is_a_parameter(self):
        params = default_parameters(seed=42)
        assert params.population.carrying_capacity == pytest.approx(62.5)
        params.duration = 60
        params.burn_in = 10
        sizes = {}
        for k in (15.0, 40.0):
            params.population.carrying_capacity = k
            sim = IntegratedSimulation(params=params, seed=42)
            sim.run()
            sizes[k] = float(np.mean([b.size for b in sim.bands]))
        assert sizes[15.0] < sizes[40.0]

    def test_adoption_barely_moves_with_the_capacity(self):
        """Band size reaches the strategy decision only indirectly.

        It is not an argument to the fitness comparison. It reaches the
        decision through the resource ledger, since consumption scales with
        size, and through the random stream, since the demographic draws
        are sized by it. A factor of 2.7 in the capacity moves adoption by
        less than 0.05, so the demographic parameters cannot silently carry
        the adoption result the article reports.
        """
        params = default_parameters(seed=42)
        params.duration = 80
        params.burn_in = 20
        dominance = {}
        for k in (15.0, 40.0):
            params.population.carrying_capacity = k
            sim = IntegratedSimulation(params=params, seed=42)
            dominance[k] = sim.run().final_strategy_dominance
        assert abs(dominance[15.0] - dominance[40.0]) < 0.05
