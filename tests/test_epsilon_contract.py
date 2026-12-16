"""
Tests for the epsilon (ecotone advantage) contract of IntegratedSimulation.

Ruling P2-10: ``params.epsilon`` is authoritative. Before the fix the
constructor derived ``aggregation_site.ecotone_advantage`` from the
environment (``best_val / 3.0``, ~0.49 +- 0.11) and silently ignored
``params.epsilon``, so every script that did not assign the site value
explicitly ran at the wrong epsilon.
"""

import numpy as np
import pytest

from src.poverty_point.integrated_simulation import IntegratedSimulation
from src.poverty_point.parameters import default_parameters, W_aggregator


class TestEpsilonIsAuthoritative:
    """params.epsilon controls the site's ecotone advantage."""

    def test_default_epsilon_applied_to_site(self):
        params = default_parameters(sigma=0.5, epsilon=0.35, seed=7)
        sim = IntegratedSimulation(params=params, seed=7)
        assert sim.aggregation_site.ecotone_advantage == pytest.approx(0.35)
        assert sim.epsilon_applied == pytest.approx(0.35)

    @pytest.mark.parametrize("epsilon", [0.05, 0.20, 0.35, 0.50, 0.75])
    def test_arbitrary_epsilon_applied_to_site(self, epsilon):
        params = default_parameters(sigma=0.5, epsilon=epsilon, seed=11)
        sim = IntegratedSimulation(params=params, seed=11)
        assert sim.aggregation_site.ecotone_advantage == pytest.approx(epsilon)

    def test_epsilon_independent_of_seed(self):
        """The applied epsilon must not vary with the environment draw."""
        values = []
        for seed in range(6):
            params = default_parameters(sigma=0.5, epsilon=0.35, seed=seed)
            sim = IntegratedSimulation(params=params, seed=seed)
            values.append(sim.aggregation_site.ecotone_advantage)
        assert np.std(values) == pytest.approx(0.0, abs=1e-12)
        assert all(v == pytest.approx(0.35) for v in values)

    def test_results_record_epsilon_applied(self):
        params = default_parameters(sigma=0.5, epsilon=0.42, seed=3)
        sim = IntegratedSimulation(params=params, seed=3)
        assert sim.results.epsilon_applied == pytest.approx(0.42)
        assert sim.results.epsilon_source == "parameter"


class TestEnvironmentDerivedOptIn:
    """The environment-derived value stays available behind an explicit flag."""

    def test_opt_in_derives_from_environment(self):
        params = default_parameters(sigma=0.5, epsilon=0.35, seed=5)
        sim = IntegratedSimulation(
            params=params, seed=5, derive_epsilon_from_environment=True
        )
        derived = sim.environment_derived_epsilon
        assert 0.0 <= derived <= 1.0
        assert sim.aggregation_site.ecotone_advantage == pytest.approx(derived)
        assert sim.epsilon_applied == pytest.approx(derived)
        assert sim.results.epsilon_source == "environment"

    def test_derived_value_is_reported_even_when_not_used(self):
        """The diagnostic value is computed and logged in the default mode."""
        params = default_parameters(sigma=0.5, epsilon=0.35, seed=5)
        sim = IntegratedSimulation(params=params, seed=5)
        assert sim.environment_derived_epsilon > 0.0
        assert sim.results.environment_derived_epsilon == pytest.approx(
            sim.environment_derived_epsilon
        )
        # The derived value is genuinely different from the parameter, so
        # this test would pass vacuously only if the fix were absent.
        assert sim.environment_derived_epsilon != pytest.approx(0.35, abs=1e-6)
        assert sim.aggregation_site.ecotone_advantage == pytest.approx(0.35)

    def test_derived_value_matches_environment_formula(self):
        """The derived value is min(1, best_val/3) at the optimal site."""
        from src.poverty_point.environment import Environment

        params = default_parameters(sigma=0.5, epsilon=0.35, seed=9)
        sim = IntegratedSimulation(
            params=params, seed=9, derive_epsilon_from_environment=True
        )
        # Reproduce the constructor's first (and only) site search on a
        # freshly seeded environment; find_optimal_aggregation_site draws
        # from the environment RNG, so it cannot be replayed in place.
        env = Environment(sim.env_config, seed=9)
        _, best_val = env.find_optimal_aggregation_site(
            n_candidates=200,
            access_radius=sim.env_config.region_size * 0.1,
        )
        assert sim.environment_derived_epsilon == pytest.approx(
            min(1.0, best_val / 3.0)
        )


class TestEpsilonConsistencyAcrossUseSites:
    """Strategy decision and fitness evaluation use the same epsilon."""

    def test_strategy_decision_epsilon_equals_site_value(self, monkeypatch):
        """The epsilon passed to Band.decide_strategy is the site value."""
        from src.poverty_point.agents import Band

        params = default_parameters(sigma=0.5, epsilon=0.28, seed=13)
        params.duration = 3
        params.burn_in = 0
        sim = IntegratedSimulation(params=params, seed=13)

        seen = []
        original = Band.decide_strategy

        def spy(self, *args, **kwargs):
            seen.append(kwargs["epsilon"])
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Band, "decide_strategy", spy)
        sim.run(verbose=False)

        assert seen, "decide_strategy was never called"
        assert all(e == pytest.approx(0.28) for e in seen)
        assert all(
            e == pytest.approx(sim.aggregation_site.ecotone_advantage)
            for e in seen
        )

    def test_aggregator_fitness_epsilon_equals_site_value(self, monkeypatch):
        """W_aggregator is called with the site epsilon (or its network-augmented form)."""
        import src.poverty_point.integrated_simulation as integ

        params = default_parameters(sigma=0.5, epsilon=0.30, seed=17)
        params.duration = 5
        params.burn_in = 0
        sim = IntegratedSimulation(
            params=params, seed=17, signal_conditional_partners=False
        )

        seen = []
        original = integ.W_aggregator

        def spy(sigma, epsilon, n, p, **kw):
            seen.append(epsilon)
            return original(sigma, epsilon, n, p, **kw)

        monkeypatch.setattr(integ, "W_aggregator", spy)
        sim.run(verbose=False)

        assert seen, "W_aggregator was never called"
        eps_site = sim.aggregation_site.ecotone_advantage
        assert eps_site == pytest.approx(0.30)
        # Signal-blind mode applies no network augmentation, so the fitness
        # epsilon is exactly the site value.
        assert all(e == pytest.approx(eps_site) for e in seen)

    def test_signal_conditional_augments_but_never_below_site_epsilon(self):
        """epsilon_eff = eps + (1-eps)*0.5*rho >= eps, and starts from the site value."""
        import src.poverty_point.integrated_simulation as integ

        params = default_parameters(sigma=0.6, epsilon=0.25, seed=19)
        params.duration = 5
        params.burn_in = 0
        sim = IntegratedSimulation(
            params=params, seed=19, signal_conditional_partners=True
        )

        seen = []
        original = integ.W_aggregator

        def spy(sigma, epsilon, n, p, **kw):
            seen.append(epsilon)
            return original(sigma, epsilon, n, p, **kw)

        integ.W_aggregator = spy
        try:
            sim.run(verbose=False)
        finally:
            integ.W_aggregator = original

        assert seen
        assert min(seen) == pytest.approx(0.25)
        assert all(0.25 - 1e-9 <= e <= 0.95 + 1e-9 for e in seen)
