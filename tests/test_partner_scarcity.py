"""Partner scarcity in the integrated simulation (2026-12-15)."""
import numpy as np
import pytest

from src.poverty_point.agents import Strategy
from src.poverty_point.integrated_simulation import IntegratedSimulation
from src.poverty_point.parameters import W_aggregator, default_parameters


def _run(scarcity, seed=3, phi0=0.1):
    p = default_parameters(epsilon=0.35, seed=seed)
    p.duration, p.burn_in = 60, 20
    p.population.initial_aggregator_fraction = phi0
    p.partner_scarcity_in_decision = scarcity
    return IntegratedSimulation(params=p, seed=seed)


def test_scarcity_is_the_default():
    assert default_parameters().partner_scarcity_in_decision is True


def test_fitness_rises_with_partner_availability():
    p = default_parameters()
    w = [W_aggregator(0.6, 0.35, 25, p, phi=f) for f in (0.1, 0.5, 1.0)]
    assert w[0] < w[1] < w[2]
    assert W_aggregator(0.6, 0.35, 25, p) == pytest.approx(w[2])


@pytest.mark.parametrize("scarcity", [True, False])
def test_decision_receives_last_years_attending_share(monkeypatch, scarcity):
    sim = _run(scarcity)
    sim.prime_initial_attendance()
    seen = []

    monkeypatch.setattr(type(sim.bands[0]), "decide_strategy",
                        lambda self, *a, **k: (seen.append(k["phi"]), Strategy.AGGREGATOR)[1])
    expected = sim.aggregation_site.n_attending / len(sim.bands) if scarcity else 1.0
    sim.step_year()
    assert len(seen) == len(sim.bands)
    assert np.allclose(seen, expected)


def test_scarcity_lowers_adoption():
    on, off = _run(True).run(verbose=False), _run(False).run(verbose=False)
    assert on.final_strategy_dominance < off.final_strategy_dominance


@pytest.mark.parametrize("decision,fitness,expected_one", [
    (True, None, False), (False, None, True), (True, False, True), (False, True, False)])
def test_realized_fitness_switch_is_separate(monkeypatch, decision, fitness, expected_one):
    """None follows the decision switch; True or False overrides it."""
    import src.poverty_point.integrated_simulation as m

    sim = _run(decision)
    sim.params.partner_scarcity_in_fitness = fitness
    sim.prime_initial_attendance()
    seen, real = [], m.W_aggregator
    monkeypatch.setattr(m, "W_aggregator",
                        lambda *a, **k: (seen.append(k["phi"]), real(*a, **k))[1])
    sim.step_year()
    share = sim.aggregation_site.n_attending / len(sim.bands)
    assert seen and 0 < share < 1
    assert np.allclose(seen, 1.0 if expected_one else share, atol=0.1)
    assert (min(seen) == 1.0) is expected_one
