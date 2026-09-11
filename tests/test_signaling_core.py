"""Tests for the multilevel signaling framework (signaling_core.py)."""

import json
from pathlib import Path

import numpy as np
import pytest

from src.poverty_point.signaling_core import (
    AggregationParams,
    ConflictParams,
    NetworkParams,
    SignalingParams,
    aggregation_expected_fitness,
    compute_lambda_C,
    compute_lambda_X,
    conflict_probability,
    conflict_reduction,
    critical_threshold,
    effective_monument_stock,
    effective_noise,
    equilibrium_fitness,
    equilibrium_investment,
    equilibrium_state,
    exotic_signal_value,
    exotic_signaling_cost,
    expected_monument_stock,
    expected_signaling_benefit,
    expected_signaling_benefit_numerical,
    fitness_advantage,
    fitness_gain,
    independent_expected_fitness,
    initial_model_sigma_star,
    lambda_total_at_sigma,
    maintenance_to_new_ratio,
    monument_stock_step,
    network_degree,
    network_degree_derivative,
    partner_availability_degree,
    phase_space,
    receiver_inference,
    seasonal_effective_degree,
    signaling_cost,
    survival_probability,
    aggregation_cost_components,
    total_aggregation_cost,
    vulnerability_coefficient,
    war_avoidance_factor,
)


# ── Layer 1: Signaling Equilibrium ─────────────────────────────────────


class TestEquilibriumInvestment:
    def test_zero_at_q_min(self):
        assert equilibrium_investment(0.2, 0.2, 0.5) == pytest.approx(0.0)

    def test_positive_above_q_min(self):
        assert equilibrium_investment(1.0, 0.2, 0.5) > 0

    def test_increases_with_q(self):
        x_low = equilibrium_investment(0.5, 0.2, 0.5)
        x_high = equilibrium_investment(1.5, 0.2, 0.5)
        assert x_high > x_low

    def test_increases_with_lambda(self):
        x_low = equilibrium_investment(1.0, 0.2, 0.3)
        x_high = equilibrium_investment(1.0, 0.2, 0.8)
        assert x_high > x_low

    def test_vectorized(self):
        q = np.array([0.2, 0.5, 1.0, 1.5, 2.0])
        result = equilibrium_investment(q, 0.2, 0.5)
        assert result.shape == (5,)
        assert result[0] == pytest.approx(0.0, abs=1e-10)
        assert np.all(np.diff(result) >= 0)

    def test_formula(self):
        q, q_min, lam = 1.0, 0.2, 0.5
        expected = np.sqrt(lam * (q**2 - q_min**2))
        assert equilibrium_investment(q, q_min, lam) == pytest.approx(expected)


class TestFitnessGain:
    def test_always_positive(self):
        for q in [0.2, 0.5, 1.0, 1.5, 2.0]:
            assert fitness_gain(q, 0.2, 0.5) > 0

    def test_zero_lambda_gives_zero(self):
        assert fitness_gain(1.0, 0.2, 0.0) == pytest.approx(0.0)

    def test_equals_w_star_minus_q(self):
        q, q_min, lam = 1.0, 0.2, 0.5
        w_star = equilibrium_fitness(q, q_min, lam)
        dw = fitness_gain(q, q_min, lam)
        assert dw == pytest.approx(w_star - q)


class TestSignalingCost:
    def test_zero_at_q_min(self):
        assert signaling_cost(0.2, 0.2, 0.5) == pytest.approx(0.0)

    def test_positive_above_q_min(self):
        assert signaling_cost(1.0, 0.2, 0.5) > 0

    def test_less_than_fitness_gain(self):
        """Cost is less than benefit at equilibrium (B(lambda) > 0)."""
        q, q_min, lam = 1.0, 0.2, 0.5
        c = signaling_cost(q, q_min, lam)
        dw = fitness_gain(q, q_min, lam)
        assert dw > c


class TestReceiverInference:
    def test_inverts_investment(self):
        q, q_min, lam = 1.0, 0.2, 0.5
        x = equilibrium_investment(q, q_min, lam)
        q_hat = receiver_inference(x, q_min, lam)
        assert q_hat == pytest.approx(q, abs=1e-8)

    def test_zero_investment_gives_q_min(self):
        assert receiver_inference(0.0, 0.2, 0.5) == pytest.approx(0.2)


class TestExpectedSignalingBenefit:
    def test_positive(self):
        B = expected_signaling_benefit(0.5, 0.2, 2.0)
        assert B > 0

    def test_zero_for_zero_lambda(self):
        assert expected_signaling_benefit(0.0, 0.2, 2.0) == 0.0

    def test_increases_with_lambda(self):
        B_low = expected_signaling_benefit(0.3, 0.2, 2.0)
        B_high = expected_signaling_benefit(0.8, 0.2, 2.0)
        assert B_high > B_low

    def test_analytical_matches_numerical(self):
        lam = 0.5
        B_analytical = expected_signaling_benefit(lam, 0.2, 2.0)
        B_numerical = expected_signaling_benefit_numerical(lam, 0.2, 2.0)
        assert B_analytical == pytest.approx(B_numerical, rel=1e-6)


class TestMonumentStock:
    def test_expected_stock_positive(self):
        M = expected_monument_stock(25, 0.2, 2.0, 0.5)
        assert M > 0

    def test_effective_stock_scales_with_delta(self):
        M_slow = effective_monument_stock(10.0, 0.05)
        M_fast = effective_monument_stock(10.0, 0.20)
        assert M_slow > M_fast

    def test_step_converges_to_steady_state(self):
        delta = 0.08
        I_g = 10.0
        M = 0.0
        for _ in range(500):
            M = monument_stock_step(M, I_g, delta)
        expected = effective_monument_stock(I_g, delta)
        assert M == pytest.approx(expected, rel=0.01)


class TestMaintenanceToNewRatio:
    def test_zero_at_M_g_zero(self):
        assert maintenance_to_new_ratio(0.0, 10.0, 0.08) == pytest.approx(0.0)

    def test_diverges_at_steady_state(self):
        # M_g* = I_g / delta = 10 / 0.08 = 125
        assert np.isinf(maintenance_to_new_ratio(125.0, 10.0, 0.08))
        assert np.isinf(maintenance_to_new_ratio(200.0, 10.0, 0.08))

    def test_monotonic_increase_with_M_g(self):
        # R rises monotonically with accumulated stock
        M_grid = np.linspace(0.0, 100.0, 11)  # 0..100, well below M_g* = 125
        R = maintenance_to_new_ratio(M_grid, 10.0, 0.08)
        assert np.all(np.diff(R) > 0)

    def test_formula_at_half_saturation(self):
        # At M_g = M_g*/2, maintenance = delta*M_g*/2, new = delta*M_g*/2, R = 1
        delta = 0.08
        I_g = 10.0
        M_half_sat = I_g / delta / 2.0  # 62.5
        assert maintenance_to_new_ratio(M_half_sat, I_g, delta) == pytest.approx(1.0)

    def test_vectorized(self):
        R = maintenance_to_new_ratio(np.array([0.0, 31.25, 62.5, 100.0]), 10.0, 0.08)
        # M_g*/4 -> R = 1/3 ; M_g*/2 -> R = 1 ; deeper -> larger
        assert R[0] == pytest.approx(0.0)
        assert R[1] == pytest.approx(1.0 / 3.0)
        assert R[2] == pytest.approx(1.0)
        assert R[3] > R[2]

    def test_raises_on_invalid_delta(self):
        with pytest.raises(ValueError):
            maintenance_to_new_ratio(50.0, 10.0, 0.0)
        with pytest.raises(ValueError):
            maintenance_to_new_ratio(50.0, 10.0, -0.1)
        with pytest.raises(ValueError):
            maintenance_to_new_ratio(50.0, 10.0, 1.5)

    def test_raises_on_invalid_I_g(self):
        with pytest.raises(ValueError):
            maintenance_to_new_ratio(50.0, 0.0, 0.08)
        with pytest.raises(ValueError):
            maintenance_to_new_ratio(50.0, -1.0, 0.08)

    def test_raises_on_negative_M_g(self):
        with pytest.raises(ValueError):
            maintenance_to_new_ratio(-1.0, 10.0, 0.08)


# ── Layer 2: Intergroup Assessment ─────────────────────────────────────


class TestEffectiveNoise:
    def test_decreases_with_M(self):
        n_low = effective_noise(0.0, 0.0)
        n_high = effective_noise(10.0, 10.0)
        assert n_high < n_low

    def test_baseline_equals_sigma_0(self):
        assert effective_noise(0.0, 0.0, sigma_0=1.0) == pytest.approx(1.0)


class TestConflictProbability:
    def test_baseline_equals_P_base(self):
        params = ConflictParams()
        P = conflict_probability(0.0, 0.0, params)
        assert P == pytest.approx(params.P_base, rel=0.01)

    def test_decreases_with_investment(self):
        params = ConflictParams()
        P_zero = conflict_probability(0.0, 0.0, params)
        P_high = conflict_probability(10.0, 10.0, params)
        assert P_high < P_zero

    def test_bounded_by_P_base(self):
        params = ConflictParams()
        for M in [0, 1, 5, 10, 50]:
            P = conflict_probability(float(M), float(M), params)
            assert 0 <= P <= params.P_base

    def test_asymmetry_reduces_conflict(self):
        params = ConflictParams()
        P_sym = conflict_probability(5.0, 5.0, params)
        P_asym = conflict_probability(10.0, 1.0, params)
        assert P_asym < P_sym


class TestConflictReduction:
    def test_zero_at_no_investment(self):
        r = conflict_reduction(0.0, 0.0)
        assert r == pytest.approx(0.0, abs=0.05)

    def test_positive_at_high_investment(self):
        r = conflict_reduction(10.0, 10.0)
        assert r > 0

    def test_in_unit_interval(self):
        for M in [0, 1, 5, 10, 50]:
            r = conflict_reduction(float(M), float(M))
            assert 0 <= r <= 1


class TestLambdaC:
    def test_nonnegative(self):
        lam_C = compute_lambda_C(5.0)
        assert lam_C >= 0

    def test_zero_at_very_high_M(self):
        """At very high M, conflict is already near zero; marginal value is small."""
        lam_C = compute_lambda_C(1000.0)
        assert lam_C < 0.01


# ── Layer 3: Cooperation Networks ──────────────────────────────────────


class TestNetworkDegree:
    def test_baseline_at_zero(self):
        assert network_degree(0.0) == pytest.approx(0.3)

    def test_half_saturation(self):
        k = network_degree(2.5, k_0=0.3, k_max=6.0, M_half=2.5)
        assert k == pytest.approx(0.3 + 6.0 / 2.0)

    def test_saturates(self):
        k = network_degree(1000.0)
        assert k == pytest.approx(0.3 + 6.0, rel=0.01)

    def test_monotonically_increasing(self):
        M_values = np.linspace(0, 50, 100)
        k_values = [network_degree(M) for M in M_values]
        assert all(k_values[i + 1] >= k_values[i] for i in range(len(k_values) - 1))


class TestNetworkDegreeDerivative:
    def test_positive(self):
        assert network_degree_derivative(5.0) > 0

    def test_decreasing(self):
        dk_low = network_degree_derivative(1.0)
        dk_high = network_degree_derivative(10.0)
        assert dk_high < dk_low

    def test_consistency_with_finite_difference(self):
        M = 3.0
        dx = 1e-5
        numerical = (network_degree(M + dx) - network_degree(M - dx)) / (2 * dx)
        analytical = network_degree_derivative(M)
        assert analytical == pytest.approx(numerical, rel=1e-4)


class TestSeasonalNetwork:
    def test_between_k0_and_k_agg(self):
        k_eff = seasonal_effective_degree(5.0, 0.3, 0.4, 0.25)
        assert 0.3 <= k_eff <= 5.0

    def test_full_decay_approaches_k0(self):
        k_eff = seasonal_effective_degree(5.0, 0.3, 1.0, 0.25)
        # With full decay: k_disp = k_0, k_eff = f_agg*k_agg + (1-f_agg)*k_0
        expected = 0.25 * 5.0 + 0.75 * 0.3
        assert k_eff == pytest.approx(expected)

    def test_zero_decay_gives_k_agg(self):
        k_eff = seasonal_effective_degree(5.0, 0.3, 0.0, 0.25)
        # No decay: k_disp = k_agg, k_eff = k_agg
        assert k_eff == pytest.approx(5.0)

    def test_full_aggregation_gives_k_agg(self):
        k_eff = seasonal_effective_degree(5.0, 0.3, 0.4, 1.0)
        assert k_eff == pytest.approx(5.0)

    def test_lower_than_permanent_network(self):
        """Seasonal networks are weaker than permanent ones."""
        k_agg = 5.0
        k_eff = seasonal_effective_degree(k_agg, 0.3, 0.4, 0.25)
        assert k_eff < k_agg


class TestSurvivalProbability:
    def test_certain_at_zero_sigma(self):
        assert survival_probability(0.0, 3.0) == pytest.approx(1.0)

    def test_max_vulnerability_at_zero_k(self):
        S = survival_probability(0.5, 0.0)
        assert S == pytest.approx(1.0 - 0.5)

    def test_in_unit_interval(self):
        for sigma in [0, 0.3, 0.5, 0.8]:
            for k in [0, 1, 5, 10]:
                S = survival_probability(sigma, float(k))
                assert 0 <= S <= 1

    def test_increases_with_k(self):
        S_low = survival_probability(0.5, 1.0)
        S_high = survival_probability(0.5, 5.0)
        assert S_high > S_low

    def test_decreases_with_sigma(self):
        S_low = survival_probability(0.3, 3.0)
        S_high = survival_probability(0.7, 3.0)
        assert S_low > S_high


class TestVulnerabilityCoefficient:
    def test_one_at_zero_k(self):
        assert vulnerability_coefficient(0.0) == pytest.approx(1.0)

    def test_decreases_with_k(self):
        a_low = vulnerability_coefficient(1.0)
        a_high = vulnerability_coefficient(5.0)
        assert a_high < a_low

    def test_consistency_with_survival(self):
        sigma, k, gamma = 0.5, 3.0, 0.25
        alpha = vulnerability_coefficient(k, gamma)
        S = survival_probability(sigma, k, gamma)
        assert S == pytest.approx(1.0 - alpha * sigma)

    def test_derived_values_produce_modest_vulnerability_ratio(self):
        """Verify framework produces a modest vulnerability ratio (1.1-1.5)."""
        net = NetworkParams()
        # Aggregator: k_eff from seasonal_effective_degree with M_g ~ 100
        k_agg = network_degree(100.0, net.k_0, net.k_max, net.M_half)
        k_eff = seasonal_effective_degree(k_agg, net.k_0, 0.4, 0.25)
        alpha = vulnerability_coefficient(k_eff, net.gamma)
        # Independent: k_0 only
        beta = vulnerability_coefficient(net.k_0, net.gamma)
        # With gamma=0.05, expect modest ratio ~1.2
        assert alpha < beta  # Aggregators less vulnerable
        ratio = beta / alpha
        assert 1.05 < ratio < 1.50  # Modest, ethnographically realistic ratio


class TestLambdaX:
    def test_positive(self):
        lam_X = compute_lambda_X(5.0, 0.5)
        assert lam_X > 0

    def test_zero_without_crisis(self):
        lam_X = compute_lambda_X(5.0, 0.0)
        assert lam_X == pytest.approx(0.0)

    def test_increases_with_sigma(self):
        lam_X_low = compute_lambda_X(5.0, 0.3)
        lam_X_high = compute_lambda_X(5.0, 0.7)
        assert lam_X_high > lam_X_low


# ── Lambda-Sigma Feedback ──────────────────────────────────────────────


# ── Canonical equilibrium state and composite-loop robustness ──────────

from src.poverty_point.signaling_core import composite_lambda_fixed_point, equilibrium_state


class TestEquilibriumState:
    def test_keys(self):
        eq = equilibrium_state(0.5)
        for key in ('lambda_W', 'C_model', 'I_g', 'M_g', 'k_agg', 'k_eff',
                    'alpha_eff', 'beta_eff', 'r', 'lambda_C', 'lambda_X', 'B_lambda'):
            assert key in eq

    def test_stock_is_sigma_independent(self):
        """x*(q) and M_g do not depend on sigma under the lambda_W-only schedule."""
        assert equilibrium_state(0.2)['M_g'] == pytest.approx(equilibrium_state(0.8)['M_g'])

    def test_cost_model_equals_anchor(self):
        eq = equilibrium_state(0.5)
        assert eq['C_model'] == pytest.approx(AggregationParams().C_signal, abs=1e-9)

    def test_between_group_returns_small(self):
        eq = equilibrium_state(0.64)
        assert eq['lambda_C'] + eq['lambda_X'] < 0.01 * eq['lambda_W']

    def test_alpha_less_than_beta(self):
        eq = equilibrium_state(0.5)
        assert eq['alpha_eff'] < eq['beta_eff']

    def test_partial_adoption_raises_vulnerability(self):
        assert equilibrium_state(0.5, phi=0.2)['alpha_eff'] > equilibrium_state(0.5, phi=1.0)['alpha_eff']


class TestCompositeLoopRobustness:
    def test_converges(self):
        assert composite_lambda_fixed_point(0.5)['converged']

    def test_within_half_percent_of_lambda_W(self):
        """Framework SI: the superseded composite loop moves lambda by < 0.5%."""
        res = composite_lambda_fixed_point(0.64)
        assert abs(res['lambda_composite'] - res['lambda_W']) / res['lambda_W'] < 0.005

    def test_old_name_is_deprecated_alias(self):
        with pytest.warns(DeprecationWarning):
            lambda_total_at_sigma(0.5)


# ── Layer 0: Aggregation Decision ──────────────────────────────────────


class TestAggregationFitness:
    def test_matches_canonical_product_form(self):
        """W_agg = (1 - C_total) * S(sigma_site, k_eff) * K_build, no additive reward."""
        sigma, eps, n, d = 0.5, 0.35, 25, 100.0
        net, conf, agg = NetworkParams(), ConflictParams(), AggregationParams()
        eq = equilibrium_state(sigma, n_bands=n)
        C_total = agg.C_travel_per_km * d + agg.C_opportunity + agg.C_signal + agg.C_exotic
        S = 1 - eq['alpha_eff'] * sigma * (1 - eps)
        K = war_avoidance_factor(sigma, conf.w0, r=eq['r'], phi=1.0)
        expected = (1 - C_total) * S * K
        W = aggregation_expected_fitness(sigma, eps, n, d, eq['M_g'])
        assert W == pytest.approx(expected, rel=1e-9)

    def test_no_additive_reward(self):
        """With M_g = 0 the aggregator fitness must equal the bare
        (1 - C) * S * K_non product; any additive reward would break
        the equality."""
        sigma, eps, n, d = 0.5, 0.0, 25, 100.0
        net, conf, agg = NetworkParams(), ConflictParams(), AggregationParams()
        C_total = agg.C_travel_per_km * d + agg.C_opportunity + agg.C_signal + agg.C_exotic
        k_eff = seasonal_effective_degree(net.k_0, net.k_0, agg.delta_net, agg.f_agg)
        S = 1 - vulnerability_coefficient(k_eff, net.gamma) * sigma
        r0 = conflict_reduction(0.0, 0.0, conf)
        K = war_avoidance_factor(sigma, conf.w0, r=r0)
        assert aggregation_expected_fitness(sigma, eps, n, d, 0.0) == pytest.approx((1 - C_total) * S * K)

    def test_independent_form(self):
        net, conf = NetworkParams(), ConflictParams()
        sigma = 0.5
        expected = (1 - vulnerability_coefficient(net.k_0, net.gamma) * sigma) * (1 - conf.w0 * sigma)
        assert independent_expected_fitness(sigma) == pytest.approx(expected)

    def test_aggregation_wins_at_high_sigma(self):
        assert fitness_advantage(0.8, 0.35, 25, 100.0) > 0

    def test_independent_wins_at_low_sigma(self):
        assert fitness_advantage(0.1, 0.35, 25, 100.0) < 0

    def test_ecotone_helps_aggregators(self):
        assert fitness_advantage(0.5, 0.35, 25, 100.0) > fitness_advantage(0.5, 0.0, 25, 100.0)

    def test_partial_adoption_lowers_advantage(self):
        assert fitness_advantage(0.5, 0.35, 25, 100.0, phi=0.3) < fitness_advantage(0.5, 0.35, 25, 100.0, phi=1.0)


from src.poverty_point.signaling_core import critical_adoption_fraction, invasion_threshold


class TestCriticalThreshold:
    def test_regression_pp_scenario(self):
        """Canonical form at eps=0.35, n=25, 100 km, with the R4 exotic cost."""
        res = critical_threshold(epsilon=0.35)
        assert res['sigma_star'] == pytest.approx(0.487, abs=0.003)

    def test_regression_pp_scenario_without_exotic_cost(self):
        """The pre-R4 monument-only cost still gives the design-spike 0.434,
        so the whole shift is attributable to C_exotic and nothing else moved."""
        res = critical_threshold(epsilon=0.35, agg_params=AggregationParams(C_exotic=0.0))
        assert res['sigma_star'] == pytest.approx(0.434, abs=0.003)

    def test_regression_no_ecotone(self):
        assert critical_threshold(epsilon=0.0)['sigma_star'] == pytest.approx(0.677, abs=0.003)

    def test_regression_no_ecotone_without_exotic_cost(self):
        assert critical_threshold(
            epsilon=0.0, agg_params=AggregationParams(C_exotic=0.0)
        )['sigma_star'] == pytest.approx(0.622, abs=0.003)

    def test_site_axis_value(self):
        res = critical_threshold(epsilon=0.35)
        assert res['sigma_site_star'] == pytest.approx(res['sigma_star'] * 0.65)

    def test_single_root(self):
        assert critical_threshold()['n_roots'] == 1

    def test_ecotone_lowers_threshold(self):
        assert critical_threshold(epsilon=0.35)['sigma_star'] < critical_threshold(epsilon=0.0)['sigma_star']

    def test_rises_with_cost_anchor(self):
        """Framework comparative static: sigma* rises with the reward/cost anchor."""
        s = [critical_threshold(agg_params=AggregationParams(C_signal=c))['sigma_star']
             for c in (0.05, 0.10, 0.18)]
        assert s[0] < s[1] < s[2]

    def test_mortality_form_is_gone(self):
        """War cost contributes: switching w0 off raises the threshold."""
        s_on = critical_threshold()['sigma_star']
        s_off = critical_threshold(conf_params=ConflictParams(w0=0.0))['sigma_star']
        assert s_off > s_on

    def test_alpha_less_than_beta(self):
        res = critical_threshold()
        assert res['alpha_eff'] < res['beta_eff']


class TestInvasionThreshold:
    def test_equals_maintenance_threshold_at_full_adoption(self):
        assert invasion_threshold(1.0) == pytest.approx(critical_threshold()['sigma_star'], abs=1e-6)

    def test_decreasing_in_phi(self):
        s = [invasion_threshold(p) for p in (0.1, 0.25, 0.5, 0.75, 1.0)]
        assert all(a > b for a, b in zip(s, s[1:]))

    def test_regression_half_adoption(self):
        assert invasion_threshold(0.5) == pytest.approx(0.559, abs=0.003)

    def test_regression_half_adoption_without_exotic_cost(self):
        assert invasion_threshold(
            0.5, agg_params=AggregationParams(C_exotic=0.0)
        ) == pytest.approx(0.506, abs=0.003)


class TestCriticalAdoptionFraction:
    def test_inside_bistable_band(self):
        s_star = critical_threshold()['sigma_star']
        s_inv = invasion_threshold(0.1)
        sigma = 0.5 * (s_star + s_inv)
        phi_star = critical_adoption_fraction(sigma)
        assert 0.0 < phi_star < 1.0
        assert fitness_advantage(sigma, 0.35, 25, 100.0, phi=phi_star) == pytest.approx(0.0, abs=1e-6)

    def test_nan_below_threshold(self):
        assert np.isnan(critical_adoption_fraction(0.2))

    def test_zero_above_rare_invasion(self):
        assert critical_adoption_fraction(0.95) == pytest.approx(0.0)


class TestInitialModelSigmaStar:
    def test_framework_baseline(self):
        """Framework baseline C/[beta - (1-C)alpha] with C=0.35, alpha=0.30, beta=0.90:
        0.35 / (0.90 - 0.65*0.30) = 0.35/0.705 = 0.49645..."""
        assert initial_model_sigma_star() == pytest.approx(0.4965, abs=5e-4)

    def test_increases_with_C(self):
        assert initial_model_sigma_star(C=0.50) > initial_model_sigma_star(C=0.30)


# ── Exotic Signals ─────────────────────────────────────────────────────


class TestExoticSignals:
    def test_cost_increases_with_distance(self):
        c_near = exotic_signaling_cost(250.0)
        c_far = exotic_signaling_cost(1600.0)
        assert c_far > c_near

    def test_value_increases_with_distance(self):
        v_near = exotic_signal_value(250.0)
        v_far = exotic_signal_value(1600.0)
        assert v_far > v_near

    def test_cost_at_reference_distance(self):
        c = exotic_signaling_cost(250.0)
        assert c == pytest.approx(0.05)  # base_cost * sqrt(1)

    def test_value_positive(self):
        for d in [250, 500, 800, 1600]:
            assert exotic_signal_value(float(d)) > 0


# ── Layer 0 cost: the four components, including the R4 exotic term ────


class TestAggregationCost:
    """Ruling R4: C_total = C_travel + C_opportunity + C_signal + C_exotic.

    Before R4 the exotic channel delivered display weight and partner
    recruitment at no cost in the comparison that fixes sigma* (blind-audit
    findings A2 and C3).
    """

    def test_four_components_and_their_sum(self):
        agg = AggregationParams()
        comp = aggregation_cost_components(100.0, agg)
        assert set(comp) == {'C_travel', 'C_opportunity', 'C_signal', 'C_exotic', 'C_total'}
        assert comp['C_travel'] == pytest.approx(agg.C_travel_per_km * 100.0)
        assert comp['C_exotic'] == pytest.approx(agg.C_exotic)
        assert comp['C_total'] == pytest.approx(
            comp['C_travel'] + comp['C_opportunity'] + comp['C_signal'] + comp['C_exotic'])

    def test_total_matches_components(self):
        assert total_aggregation_cost(193.0) == pytest.approx(
            aggregation_cost_components(193.0)['C_total'])

    def test_default_exotic_cost_is_nonzero(self):
        """The default must carry the ABM-anchored value; a zero default would
        silently restore the pre-R4 free exotic channel."""
        assert AggregationParams().C_exotic > 0.0

    def _anchor_file(self):
        path = (Path(__file__).resolve().parents[1] / 'results' / 'analysis'
                / 'exotic_cost_anchor.json')
        if not path.exists():
            pytest.skip('anchor file not built; run scripts/analysis/exotic_cost_anchor.py')
        return json.loads(path.read_text())

    def test_default_is_the_value_the_anchor_file_says_is_carried(self):
        """The dataclass default and the anchor file must name the same value.

        The file records three numbers that are deliberately different: the
        single pass this script computes, the fixed point of the full map, and
        the default actually carried. Only the last is the dataclass's
        contract. An earlier version of this test compared the default against
        a single `recommended_value`, which let the file and the code disagree
        by the residual without anything failing.
        """
        anchor = self._anchor_file()
        assert AggregationParams().C_exotic == anchor['value_used']['C_exotic']

    def test_the_anchor_file_states_the_residual_it_carries(self):
        """The gap between the carried default and the map must be recorded.

        C_exotic is a fixed point of a map whose evaluation is a four-hour
        batch, so the default sits a little off it. That gap has to be on the
        record rather than discoverable only by rerunning the script.
        """
        anchor = self._anchor_file()
        used = anchor['value_used']
        assert used['residual_from_single_pass'] == pytest.approx(
            anchor['single_pass_value'] - used['C_exotic'], abs=1e-9)
        assert used['residual_from_fixed_point'] == pytest.approx(
            anchor['fixed_point']['fixed_point'] - used['C_exotic'], abs=1e-9)
        # Small enough that no reported threshold moves at three decimals.
        assert abs(used['residual_from_fixed_point']) < 5e-4
        assert used['why']

    def test_the_withdrawn_iterate_table_is_recorded_as_withdrawn(self):
        """The partial-map iteration must not read as the live derivation.

        It is quoted in the report and in two docstrings, so the file has to
        say why it was withdrawn rather than leaving a reader to reconcile two
        different sequences.
        """
        w = self._anchor_file()['supersedes']['withdrawn_iterate_table']
        assert w['sequence'][0] == 0.0485
        assert 'attendance' in w['why_withdrawn']

    def test_exotic_cost_enters_aggregator_fitness(self):
        """W_agg falls by exactly the (1 - C) factor's change when C_exotic
        is switched on, at a fixed stock."""
        sigma, eps, n, d, M_g = 0.5, 0.35, 25, 100.0, 196.3
        on, off = AggregationParams(), AggregationParams(C_exotic=0.0)
        W_on = aggregation_expected_fitness(sigma, eps, n, d, M_g, agg_params=on)
        W_off = aggregation_expected_fitness(sigma, eps, n, d, M_g, agg_params=off)
        ratio = (1 - total_aggregation_cost(d, on)) / (1 - total_aggregation_cost(d, off))
        assert W_on == pytest.approx(W_off * ratio, rel=1e-12)
        assert W_on < W_off

    def test_exotic_cost_leaves_independent_fitness_alone(self):
        """Only aggregating bands acquire exotics, so W_ind cannot move.

        Asserted structurally, by the absence of any cost parameter from the
        signature, and behaviorally, by the whole fitness advantage moving by
        exactly the change in W_agg.
        """
        import inspect
        assert 'agg_params' not in inspect.signature(
            independent_expected_fitness).parameters

        sigma, eps, n, d = 0.5, 0.35, 25, 100.0
        on, off = AggregationParams(), AggregationParams(C_exotic=0.0)
        M_g = equilibrium_state(sigma, n_bands=n)['M_g']
        delta_W_agg = (
            aggregation_expected_fitness(sigma, eps, n, d, M_g, agg_params=on)
            - aggregation_expected_fitness(sigma, eps, n, d, M_g, agg_params=off))
        delta_advantage = (
            fitness_advantage(sigma, eps, n, d, agg_params=on)
            - fitness_advantage(sigma, eps, n, d, agg_params=off))
        assert delta_advantage == pytest.approx(delta_W_agg, rel=1e-12)
        assert delta_W_agg < 0

    def test_threshold_rises_with_exotic_cost(self):
        s = [critical_threshold(epsilon=0.35, agg_params=AggregationParams(C_exotic=c))['sigma_star']
             for c in (0.0, 0.02, 0.0485, 0.10)]
        assert all(a < b for a, b in zip(s, s[1:]))

    def test_exotic_cost_reaches_every_threshold_function(self):
        """Threshold, invasion threshold and critical adoption fraction all
        build the cost through the same helper, so none can miss the term."""
        on, off = AggregationParams(), AggregationParams(C_exotic=0.0)
        assert (critical_threshold(epsilon=0.35, agg_params=on)['sigma_star']
                > critical_threshold(epsilon=0.35, agg_params=off)['sigma_star'])
        assert (invasion_threshold(0.25, agg_params=on)
                > invasion_threshold(0.25, agg_params=off))
        assert (critical_adoption_fraction(0.60, agg_params=on)
                > critical_adoption_fraction(0.60, agg_params=off))

    def test_exotic_cost_reaches_the_phase_space(self):
        sigma_r = np.array([0.5])
        C_r = np.array([0.12])
        adv_on = phase_space(sigma_r, C_r)['fitness_advantage'][0, 0]
        # phase_space rebuilds AggregationParams per cell, so the default
        # C_exotic must survive that rebuild.
        agg = AggregationParams(C_opportunity=0.12)
        assert agg.C_exotic == AggregationParams().C_exotic
        assert adv_on == pytest.approx(fitness_advantage(0.5, 0.35, 25, 100.0), rel=1e-12)

    def test_c_exotic_is_separate_from_the_labor_anchor(self):
        """C_signal alone prices lambda_W. Folding exotics into the labor
        anchor would mis-derive it (theory paper's cost-reward consistency
        condition), so lambda_W must not move when C_exotic does."""
        base = lambda_W_for(SignalingParams(), AggregationParams(C_exotic=0.0))
        with_exotic = lambda_W_for(SignalingParams(), AggregationParams(C_exotic=0.20))
        assert base == pytest.approx(with_exotic, rel=0)


# ── Phase Space ────────────────────────────────────────────────────────


class TestPhaseSpace:
    def test_returns_correct_shape(self):
        sigma_r = np.linspace(0.1, 0.9, 5)
        C_r = np.linspace(0.05, 0.20, 4)
        result = phase_space(sigma_r, C_r)
        assert result['fitness_advantage'].shape == (5, 4)
        assert result['lambda_W'].shape == (5, 4)

    def test_high_sigma_low_C_favors_aggregation(self):
        sigma_r = np.array([0.8])
        C_r = np.array([0.05])
        result = phase_space(sigma_r, C_r)
        assert result['fitness_advantage'][0, 0] > 0


# ── Canonical Layer 1: cost model and derived lambda_W ─────────────────

from src.poverty_point.signaling_core import (
    equilibrium_cost_model,
    free_rider_deterrent,
    lambda_W_for,
    lambda_W_from_cost,
)


class TestCostModel:
    def test_cost_model_matches_quadrature(self):
        """C_model(lam_W) = E[c(x*(q), q)] over uniform q."""
        from scipy.integrate import quad
        lam, q_min, q_max = 0.5, 0.2, 2.0
        numeric, _ = quad(lambda q: float(signaling_cost(q, q_min, lam)), q_min, q_max)
        numeric /= (q_max - q_min)
        assert equilibrium_cost_model(lam, q_min, q_max) == pytest.approx(numeric, rel=1e-8)

    def test_cost_model_linear_in_lambda(self):
        assert equilibrium_cost_model(1.0, 0.2, 2.0) == pytest.approx(
            2 * equilibrium_cost_model(0.5, 0.2, 2.0))

    def test_lambda_W_from_cost_inverts_cost_model(self):
        lam = lambda_W_from_cost(0.18, 0.2, 2.0)
        assert equilibrium_cost_model(lam, 0.2, 2.0) == pytest.approx(0.18, abs=1e-9)

    def test_lambda_W_default_anchor(self):
        """C_signal = 0.18 with q in [0.2, 2.0] gives lambda_W ~ 0.343 (design spike)."""
        lam = lambda_W_for(SignalingParams(), AggregationParams())
        assert lam == pytest.approx(0.3432, abs=2e-4)

    def test_signaling_params_has_no_free_lambda(self):
        assert not hasattr(SignalingParams(), 'lambda_W')
        assert not hasattr(SignalingParams(), 'lambda_C')
        assert not hasattr(SignalingParams(), 'lambda_X')


class TestFreeRiderDeterrent:
    def test_zero_at_q_min(self):
        assert free_rider_deterrent(0.2, 0.2, 0.5) == pytest.approx(0.0)

    def test_nonnegative_everywhere(self):
        q = np.linspace(0.2, 2.0, 50)
        assert np.all(free_rider_deterrent(q, 0.2, 0.5) >= 0)

    def test_closed_form(self):
        q, q_min, lam = 1.0, 0.2, 0.5
        expected = lam * (q - q_min) ** 2 / (2 * q)
        assert free_rider_deterrent(q, q_min, lam) == pytest.approx(expected)


# ── Canonical Layer 2: war-cost factor ─────────────────────────────────

from src.poverty_point.signaling_core import war_avoidance_factor


class TestWarAvoidance:
    def test_non_builder_form(self):
        assert war_avoidance_factor(0.5, 0.30) == pytest.approx(1 - 0.30 * 0.5)

    def test_builder_advantage_equals_w0_sigma_phi_r(self):
        sigma, w0, r, phi = 0.5, 0.30, 0.8, 0.6
        K_b = war_avoidance_factor(sigma, w0, r=r, phi=phi)
        K_n = war_avoidance_factor(sigma, w0)
        assert K_b - K_n == pytest.approx(w0 * sigma * phi * r)

    def test_advantage_grows_with_sigma(self):
        adv = lambda s: war_avoidance_factor(s, 0.30, r=0.8) - war_avoidance_factor(s, 0.30)
        assert adv(0.7) > adv(0.3)

    def test_conflict_params_has_w0_not_mortality(self):
        p = ConflictParams()
        assert p.w0 == pytest.approx(0.30)
        assert not hasattr(p, 'conflict_mortality')


class TestConflictProbabilityUnclipped:
    def test_can_exceed_p_base_at_low_stock_when_parity_amplifies(self):
        """Framework removed the P_base clip so parity amplification can appear.
        With deterrence switched off (beta_conflict=0) and sharper assessment
        (kappa>0) at a symmetric low-stock dyad, P must not be clipped to P_base.
        """
        p = ConflictParams(beta_conflict=0.0, kappa=0.5)
        P0 = conflict_probability(0.0, 0.0, p)
        P1 = conflict_probability(1.0, 1.0, p)
        assert P0 == pytest.approx(p.P_base)
        assert P1 > p.P_base

    def test_bounded_in_unit_interval(self):
        p = ConflictParams(beta_conflict=0.0, kappa=5.0, P_base=0.9)
        for M in (0.0, 1.0, 10.0):
            assert 0.0 <= conflict_probability(M, M, p) <= 1.0


# ── Canonical Layer 3: partner availability at partial adoption ─────────

class TestPartnerAvailability:
    def test_full_adoption_recovers_network_degree(self):
        net = NetworkParams()
        assert partner_availability_degree(50.0, 1.0, net) == pytest.approx(
            network_degree(50.0, net.k_0, net.k_max, net.M_half))

    def test_zero_adoption_is_baseline(self):
        net = NetworkParams()
        assert partner_availability_degree(50.0, 0.0, net) == pytest.approx(net.k_0)

    def test_linear_in_phi(self):
        net = NetworkParams()
        k = lambda phi: partner_availability_degree(50.0, phi, net)
        assert k(0.5) == pytest.approx(0.5 * (k(0.0) + k(1.0)))
