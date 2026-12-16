"""
Multilevel signaling framework (DiNapoli and Lipo, submitted, Evolution and
Human Behavior) applied to Poverty Point aggregation dynamics.

Lineage: this module began as a fork of the monument-mls code
(2026-03-22) and was realigned to the framework's canonical form on
2026-09 (see docs/superpowers/specs/2026-09-02-canonical-mls-alignment-design.md).

Canonical elements (match the theory paper exactly):
    x*(q) = sqrt(lambda_W (q^2 - q_min^2)); only lambda_W prices the schedule
    lambda_W derived from the labor anchor by inverting C_model
    k(M_g) saturating; S = 1 - sigma/(1 + gamma k); K = 1 - w0 sigma (1 - phi r)
    W_agg = (1 - C) S K, no additive reward; W_ind = S(sigma, k_0) K_non
    sigma* by multi-root scan; sigma*_inv(phi) from k(M_g, phi)

Poverty Point extensions (declared in the manuscript):
    Layer 0 aggregation costs (travel, opportunity, signal labor, exotics)
    ecotone buffering sigma_site = sigma (1 - epsilon)
    seasonal effective degree k_eff
    sigma = m sqrt(20/T) operationalization (parameters.py)
    exotic-goods channel
    xi_X / M_quality_scale restructured-saturation term on lambda_X
        (diagnostic extension to the marginal network-cooperation value;
        see compute_lambda_X)

Superseded elements removed: composite lambda in the schedule (kept only
as composite_lambda_fixed_point, a diagnostic), additive B(lambda) in
group fitness, mortality-form conflict factor, P_base clip on conflict
probability, free lambda_W.

Mathematical functions only; no simulation state.
"""

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.stats import norm


# ═══════════════════════════════════════════════════════════════════════
# Parameter Dataclasses
# ═══════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class SignalingParams:
    """Layer 1 parameters (DiNapoli and Lipo, submitted, Table 1).

    For Poverty Point, capacity q maps to band productive capacity: the
    ability to mobilize labor for construction and exotic procurement.

    The within-group reward lambda_W is not a free field. It is derived
    from the empirical labor anchor C_signal (AggregationParams) by
    inverting the equilibrium cost model, exactly as the theory paper
    derives lambda_W = 0.68 from C_emp = 0.35. Use lambda_W_for().
    """
    q_min: float = 0.2          # ASSUMED: forager return-rate floor (Hadza, Ju/'hoansi)
    q_max: float = 2.0          # framework value
    delta: float = 0.08         # informational signal depreciation per year (not weathering)


@dataclass(frozen=True)
class NetworkParams:
    """Parameters for cooperation network (Layer 3).

    Lower than monument-mls defaults because aggregation is seasonal:
    networks form during aggregation and partially decay during dispersal.
    """
    gamma: float = 0.05         # Buffering efficiency per partner
    k_0: float = 0.3            # Baseline network degree (kinship only)
    k_max: float = 6.0          # Max additional signal-based partners
    M_half: float = 2.5         # Half-saturation monument stock
    # Extension 5 (restructured network-saturation): the saturation in
    # k(M_g) means the marginal contribution dk/dM_g collapses at large
    # M_g, which makes lambda_X negligible at equilibrium. The xi_X
    # parameter adds a non-marginal "network-density value" term so that
    # lambda_X retains a non-trivial component proportional to the
    # equilibrium survival benefit S(k_eq, sigma). Default xi_X = 0.0
    # preserves the canonical (marginal-only) form; setting xi_X > 0
    # enables the restructured formulation as a diagnostic extension.
    xi_X: float = 0.0
    # Quality-mediated cooperation reward: a band's monument display
    # increases the value of each partnership it forms (Bliege Bird and
    # Smith 2005). Setting this > 0 adds a saturating M_g multiplier
    # to lambda_X so that signal quality, not just network degree,
    # contributes to the cooperation reward at equilibrium.
    M_quality_scale: float = 50.0  # half-saturation of the quality multiplier


@dataclass(frozen=True)
class ConflictParams:
    """Layer 2 parameters (DiNapoli and Lipo, submitted, Table 1).

    Lower baseline conflict than the framework anchor (P_base 0.01) because
    mobile hunter-gatherers have less territorial fixity. The war cost is
    the framework's scarcity-scaled form W(sigma) = w0 * sigma.
    """
    sigma_0: float = 1.0        # Baseline assessment noise (framework value)
    kappa: float = 0.08         # Information gain rate from monuments (framework 0.1)
    beta_conflict: float = 0.08 # Absolute deterrence coefficient (framework 0.1)
    P_base: float = 0.008       # Baseline annual conflict probability (framework 0.01)
    w0: float = 0.30            # War-cost scale, W(sigma) = w0*sigma (framework value; ASSUMED there)
    V: float = 1.0              # Contested resource value
    D: float = 2.0              # Resource divisibility
    T_0: float = 0.5            # Escalation threshold scaling


@dataclass(frozen=True)
class AggregationParams:
    """Parameters for Layer 0: aggregation decision.

    Unique to the Poverty Point model. Captures the costs and benefits
    of seasonal aggregation for otherwise mobile bands.

    C_signal is the empirical labor anchor from which lambda_W is
    derived by inverting the equilibrium cost model (SignalingParams,
    lambda_W_for()): by construction, C_signal = C_model(lambda_W).
    The (1 - C_total) factor in W_agg therefore carries the framework's
    C_model term, priced entirely by lambda_W; there is no separate
    additive individual-reward term B(lambda) in the canonical form.

    C_exotic is the second signaling medium's acquisition cost, kept
    separate from C_signal for exactly that reason: C_signal is anchored
    to earthwork person-hours and inverting C_model on a labor anchor
    that also contained exotics would mis-derive lambda_W, which prices
    the monument schedule alone (blind audit 2026-09-03, findings A2/C3;
    remediation ruling R4). Carrying exotics as a separate cost term
    leaves the theory paper's cost-reward consistency condition
    C = C_model(lambda_W) covering the monument channel, which is what
    it is derived for, while still charging the exotic channel for the
    display weight and partner recruitment it delivers.

    C_exotic is charged without a matching analytical benefit term, and
    that asymmetry is deliberate. Exotic display is treated as positional
    within the gathering, so its return cancels from group-mean fitness in
    the same way the within-group status differential s_W does in the
    framework, leaving the cost. Two consequences to keep in view. The
    agent-based model's exotic channel is not purely positional under
    signal_conditional_partners, where exotic counts enter the display
    that recruits partners and so raise k and survival, which this layer
    does not credit; sigma* is biased up by that omission. And the theory
    paper's next-best-channel caveat raises the threshold by netting the
    alternative channel's return out of the monument return, which is a
    different operation from adding a second channel's cost. The two move
    sigma* the same way and are not the same argument.

    The C_exotic default is anchored to the agent-based model's own mean
    exotic acquisition spend per attending band-year at the calibrated
    Poverty Point equilibrium, derived in
    scripts/analysis/exotic_cost_anchor.py and recorded with its full
    derivation in results/analysis/exotic_cost_anchor.json, from a
    calibration cache that runs one aggregation phase per simulated year
    (ruling R2, commit b9bc115) with bands a mean 100 km from the site
    (ruling R1).

    The anchor is a fixed point rather than a constant: C_total is charged
    in parameters.W_aggregator, which the agent-based model calls for its
    own strategy decision, so C_exotic changes the very runs the anchor is
    read off. Evaluating that map means regenerating both the calibration
    cache and the Figure 8 ensemble at a candidate value. Under the
    simulation as corrected on 2026-11-17 (Codex audit findings F1 and F2)
    three full evaluations were made before the default was set:

        F(0.0485) = 0.046667
        F(0.0469) = 0.046328
        F(0.0462) = 0.046539

    Each is a mean over eight calibration replicates with a standard error
    near 0.00016, which is the size of the differences among them: the map
    is flat to within its noise, at about 0.0465. A least-squares line
    through the three has slope +0.08 and a fixed point of 0.04645. The
    default was re-anchored from 0.0469 on 2026-11-17 at the author's
    direction, first to 0.0462 (a two-point secant estimate that the third
    evaluation did not support) and then to 0.0465, and every simulation
    and analytical result was regenerated at it by
    scripts/run_exotic_reanchor_rerun.sh. The evaluation of the map at
    0.0465 itself, which is the check that the default sits on the fixed
    point, is recorded in results/analysis/exotic_cost_anchor.json. The
    fixed point is known to about 0.0002.

    On 2026-12-15 partner scarcity entered the fitness comparison and the
    source distances were corrected to the published values, which changes
    both the acquisition costs and attendance, and the default moved to
    0.048. The values above describe the model before that change. The
    evaluations of the map that support 0.048 are computed, with their
    standard errors, from saved replicate records by
    scripts/analysis/exotic_cost_map.py (results/analysis/exotic_cost_map.json).

    Values under earlier code (0.0469 carried from 2026-09-10; an iterate
    table 0.0485 -> 0.046745 -> 0.046962 -> 0.046896 that iterated a
    partial map) are withdrawn. Re-deriving after any change to the
    simulation means iterating the full map, not running the anchor script
    once.
    """
    C_travel_per_km: float = 0.0004   # Travel cost per km
    C_opportunity: float = 0.12        # Opportunity cost of aggregation
    C_signal: float = 0.18            # Macroscopic signaling cost (earthwork labor diversion)
    C_exotic: float = 0.048           # Exotic-goods acquisition cost; fixed point, see above
    f_agg: float = 0.25               # Fraction of year in aggregation
    delta_net: float = 0.40           # Network decay during dispersal


# ═══════════════════════════════════════════════════════════════════════
# Layer 1: Individual/Band Signaling Equilibrium
# ═══════════════════════════════════════════════════════════════════════

def equilibrium_investment(
    q: float | NDArray, q_min: float, lam: float
) -> float | NDArray:
    """Optimal investment at signaling equilibrium.

    x*(q) = sqrt(lam * (q^2 - q_min^2))

    Derived from the first-order condition of the signaling game
    with quadratic cost c(x,q) = x^2/(2q) and linear benefit b = lam*q_hat.

    Parameters
    ----------
    q : float or array
        Band quality (productive capacity).
    q_min : float
        Minimum quality in the population.
    lam : float
        Within-group reward lambda_W. Only lambda_W prices the first-order
        condition (DiNapoli and Lipo, submitted, §2.1.2); the between-group
        returns lambda_C and lambda_X are marginal returns on the physical
        stock M_g realized through the conflict and survival factors, not
        informational rewards.

    Returns
    -------
    float or array
        Equilibrium investment level.
    """
    q = np.asarray(q, dtype=float)
    arg = lam * (q**2 - q_min**2)
    return np.sqrt(np.maximum(arg, 0.0))


def equilibrium_fitness(
    q: float | NDArray, q_min: float, lam: float
) -> float | NDArray:
    """Fitness at signaling equilibrium.

    w*(q) = q * (1 + lam/2) + lam * q_min^2 / (2*q)
    """
    q = np.asarray(q, dtype=float)
    return q * (1.0 + lam / 2.0) + lam * q_min**2 / (2.0 * q)


def fitness_gain(
    q: float | NDArray, q_min: float, lam: float
) -> float | NDArray:
    """Fitness gain from signaling relative to no-signal baseline.

    Delta_w(q) = lam*q/2 + lam*q_min^2/(2*q)

    Layer-1 DIAGNOSTIC only. It is not the within-group result: the
    positional reward nets to zero across an all-signaling group, so the
    group cannot gain Delta_w while paying the aggregate cost. The
    within-group result is free_rider_deterrent().
    """
    q = np.asarray(q, dtype=float)
    return lam * q / 2.0 + lam * q_min**2 / (2.0 * q)


def signaling_cost(
    q: float | NDArray, q_min: float, lam: float
) -> float | NDArray:
    """Cost of signaling at equilibrium.

    c(x*(q), q) = lam * (q^2 - q_min^2) / (2*q)

    This is the fraction of productive capacity diverted to signaling.
    """
    q = np.asarray(q, dtype=float)
    return lam * (q**2 - q_min**2) / (2.0 * q)


def free_rider_deterrent(
    q: float | NDArray, q_min: float, lam_W: float
) -> float | NDArray:
    """Free-rider deterrent Delta_fr(q) = lam_W (q - q_min)^2 / (2q) >= 0.

    The theory paper's central within-group result (DiNapoli and Lipo,
    submitted, SI eq. freerider_deterrent): a type-q member's payoff at
    the separating equilibrium exceeds what it would earn by contributing
    nothing and being taken for q_min. Contribution is each type's best
    response, so within-group selection favors building (beta_0 > 0).
    Diagnostic here; the ABM has no attend-without-contributing strategy
    and this quantity is why that omission is safe.
    """
    q = np.asarray(q, dtype=float)
    return lam_W * (q - q_min) ** 2 / (2.0 * q)


def equilibrium_cost_model(lam_W: float, q_min: float, q_max: float) -> float:
    """Average equilibrium signaling cost C_model(lam_W) = E[c(x*(q), q)].

    Uniform q on [q_min, q_max]:
        C_model = lam_W/(q_max - q_min) * [(q_max^2 - q_min^2)/4
                  - (q_min^2/2) ln(q_max/q_min)]
    (DiNapoli and Lipo, submitted, SI eq. Cmodel). Linear in lam_W.
    """
    if q_max <= q_min or lam_W <= 0:
        return 0.0
    bracket = (q_max**2 - q_min**2) / 4.0 - (q_min**2 / 2.0) * np.log(q_max / q_min)
    return float(lam_W / (q_max - q_min) * bracket)


def lambda_W_from_cost(C_signal: float, q_min: float, q_max: float) -> float:
    """Invert C_model: the lam_W at which the schedule's average cost equals
    the empirical labor-diversion anchor C_signal.

    Poverty Point anchor: C_signal = 0.18 (Sherwood and Kidder 2011 labor
    estimates) with q in [0.2, 2.0] gives lam_W ~ 0.343. The theory paper's
    anchor is C_emp = 0.35 -> lam_W = 0.68 with q in [0.1, 2.0].
    """
    unit = equilibrium_cost_model(1.0, q_min, q_max)
    if unit <= 0:
        return 0.0
    return float(C_signal / unit)


def lambda_W_for(sig_params: "SignalingParams", agg_params: "AggregationParams") -> float:
    """Derived within-group reward for a parameter set (single source of truth)."""
    return lambda_W_from_cost(agg_params.C_signal, sig_params.q_min, sig_params.q_max)


def receiver_inference(
    x: float | NDArray, q_min: float, lam: float
) -> float | NDArray:
    """Receiver's inference of quality from observed investment.

    q_hat(x) = sqrt(x^2/lam + q_min^2)

    Inverts equilibrium_investment.
    """
    x = np.asarray(x, dtype=float)
    if lam <= 0:
        return np.full_like(x, q_min)
    return np.sqrt(x**2 / lam + q_min**2)


def expected_signaling_benefit(
    lam: float, q_min: float = 0.2, q_max: float = 2.0
) -> float:
    """Expected within-group signaling benefit B(lambda).

    B(lam) = E[Delta_w(q)] over uniform(q_min, q_max)
           = lam/2 * (q_min + q_max)/2
             + lam*q_min^2 / (2*(q_max - q_min)) * ln(q_max/q_min)

    DIAGNOSTIC. B(lam) never enters group fitness or the threshold: a
    positional reward cannot be delivered groupwide (DiNapoli and Lipo,
    submitted, SI). Retained for the Layer-1 diagnostic figure only.
    """
    if lam <= 0 or q_max <= q_min:
        return 0.0

    term1 = (lam / 2.0) * (q_min + q_max) / 2.0
    term2 = (lam * q_min**2) / (2.0 * (q_max - q_min)) * np.log(q_max / q_min)
    return float(term1 + term2)


def expected_signaling_benefit_numerical(
    lam: float, q_min: float = 0.2, q_max: float = 2.0
) -> float:
    """Numerical verification of B(lambda) via quadrature."""
    if lam <= 0 or q_max <= q_min:
        return 0.0

    def integrand(q):
        return fitness_gain(q, q_min, lam)

    result, _ = quad(integrand, q_min, q_max, limit=100)
    return float(result / (q_max - q_min))


def expected_monument_stock(
    n: int, q_min: float, q_max: float, lam: float
) -> float:
    """Expected total monument investment flow from n bands.

    E[M_g] = n * E[x*(q)] integrated over the quality distribution.
    """
    if lam <= 0 or n <= 0:
        return 0.0

    def integrand(q):
        return float(equilibrium_investment(q, q_min, lam))

    result_val, _ = quad(integrand, q_min, q_max, limit=100)
    mean_x = result_val / (q_max - q_min)
    return float(n * mean_x)


def effective_monument_stock(I_g: float, delta: float) -> float:
    """Steady-state monument stock under depreciation.

    M_g* = I_g / delta

    For earthen mounds with delta=0.08, annual flow of 10 units
    gives steady-state stock of 125.
    """
    if delta <= 0:
        return I_g
    return I_g / delta


def monument_stock_step(
    M_g: float, I_g: float, delta: float
) -> float:
    """One-step monument stock update with depreciation.

    M_g(t+1) = (1 - delta) * M_g(t) + I_g(t)
    """
    return (1.0 - delta) * M_g + I_g


def maintenance_to_new_ratio(
    M_g: float | NDArray, I_g: float, delta: float
) -> float | NDArray:
    """Ratio of maintenance/signal-renewal labor to net-new-construction labor.

    Decomposing each period's investment flow under the geometric depreciation
    recurrence M_g(t+1) = (1 - delta) * M_g(t) + I_g:
        maintenance      = delta * M_g           (offset of depreciation)
        new construction = I_g - delta * M_g     (net stock growth)
        R(M_g) = maintenance / new = delta * M_g / (I_g - delta * M_g)

    R rises monotonically with accumulated stock M_g and diverges as M_g
    approaches the steady state M_g* = I_g / delta (at saturation, all
    investment is maintenance and net new construction vanishes). Defined
    on the growth regime 0 <= delta * M_g < I_g; at or beyond steady state
    np.inf is returned.

    The framework reading: under the signal-half-life argument (manuscript
    §2.2), the value of a completed earthwork as an honest signal of
    *current* cooperative capacity decays at the social timescale of band
    turnover, so a system that depends on continuous re-signaling must
    devote a rising share of its labor to maintenance/renewal as
    accumulated stock approaches saturation. Mapping the model's
    maintenance flow to archaeologically observed renovation labor (and
    net stock growth to initial construction) is an interpretive
    assumption, not part of the derivation; see §6.8.

    Parameters
    ----------
    M_g : float or array
        Accumulated effective monument stock. Must be >= 0.
    I_g : float
        Per-period investment flow. Must be > 0.
    delta : float
        Signal depreciation rate in (0, 1].

    Returns
    -------
    float or array
        R(M_g) >= 0; np.inf at or beyond steady state.
    """
    if delta <= 0 or delta > 1:
        raise ValueError(f"delta must be in (0, 1], got {delta}")
    if I_g <= 0:
        raise ValueError(f"I_g must be > 0, got {I_g}")
    M_g_arr = np.asarray(M_g, dtype=float)
    if np.any(M_g_arr < 0):
        raise ValueError("M_g must be >= 0")
    maintenance = delta * M_g_arr
    new_construction = I_g - maintenance
    with np.errstate(divide="ignore", invalid="ignore"):
        R = np.where(new_construction > 0, maintenance / new_construction, np.inf)
    return float(R) if R.ndim == 0 else R


# ═══════════════════════════════════════════════════════════════════════
# Layer 2: Intergroup Assessment and Conflict
# ═══════════════════════════════════════════════════════════════════════

def effective_noise(
    M_g: float, M_h: float,
    sigma_0: float = 1.0, kappa: float = 0.08
) -> float:
    """Assessment noise reduced by monument investment.

    sigma_eff = sigma_0 / sqrt(1 + kappa*(M_g + M_h))

    Higher monument stocks improve information quality,
    reducing assessment error and hence conflict probability.
    """
    return sigma_0 / np.sqrt(1.0 + kappa * (M_g + M_h))


def conflict_probability(
    M_g: float, M_h: float,
    params: ConflictParams = ConflictParams()
) -> float:
    """Mutual assessment conflict probability (Enquist-Leimar 1983).

    P = P_raw * normalization / (1 + beta*(M_g + M_h))

    where P_raw is the probability that both groups misestimate
    the asymmetry to be within the escalation threshold T.

    Normalized so P(0, 0) = P_base.
    """
    sigma_eff = effective_noise(M_g, M_h, params.sigma_0, params.kappa)
    T = params.T_0 * params.V / params.D
    delta_M = abs(M_g - M_h)
    scale = np.sqrt(2.0) * sigma_eff

    if scale < 1e-12:
        P_raw = 0.0
    else:
        P_raw = float(
            norm.cdf((T - delta_M) / scale)
            - norm.cdf((-T - delta_M) / scale)
        )

    # Deterrence from absolute investment
    deterrence = 1.0 / (1.0 + params.beta_conflict * (M_g + M_h))

    # Normalize so P(0, 0) = P_base
    sigma_eff_0 = effective_noise(0, 0, params.sigma_0, params.kappa)
    scale_0 = np.sqrt(2.0) * sigma_eff_0
    if scale_0 < 1e-12:
        P_raw_0 = 1.0
    else:
        P_raw_0 = float(norm.cdf(T / scale_0) - norm.cdf(-T / scale_0))

    if P_raw_0 < 1e-12:
        return 0.0

    P = params.P_base * (P_raw * deterrence) / P_raw_0
    # Bounded only as a probability. The framework removed the clip at
    # P_base so that parity amplification (P > P_base at symmetric, weakly
    # deterred dyads) can appear; at PP stock levels deterrence dominates
    # and P << P_base regardless.
    return float(np.clip(P, 0.0, 1.0))


def conflict_reduction(
    M_g: float, M_h: float,
    params: ConflictParams = ConflictParams()
) -> float:
    """Conflict reduction factor r from monument investment.

    r = 1 - P_conflict / P_base

    Replaces the assumed r=0.75 in the initial model with a
    value derived from the mutual assessment framework.
    """
    P = conflict_probability(M_g, M_h, params)
    if params.P_base <= 0:
        return 0.0
    return float(1.0 - P / params.P_base)


def war_avoidance_factor(
    sigma: float, w0: float, r: float = 0.0, phi: float = 1.0
) -> float:
    """War-avoidance fitness factor K (DiNapoli and Lipo, submitted, SI eq. K-waravoidance).

    K = 1 - W(sigma) * (1 - phi * r),  W(sigma) = w0 * sigma.

    A building group among fully building neighbors (phi = 1) has
    K_build = 1 - w0*sigma*(1 - r); a non-building group has K_non = 1 - w0*sigma
    (call with r = 0). The builder advantage K_build - K_non = w0*sigma*phi*r
    grows with environmental uncertainty.
    """
    K = 1.0 - w0 * sigma * (1.0 - phi * r)
    return float(np.clip(K, 0.0, 1.0))


def compute_lambda_C(
    M_g: float,
    params: ConflictParams = ConflictParams(),
    n_neighbors: int = 3,
    dispute_freq: float = 0.03,
    dx: float = 0.01,
) -> float:
    """Marginal conflict deterrence value per unit monument investment.

    lambda_C = -d(expected_loss)/dM_g

    Computed via central finite differences.

    DIAGNOSTIC under the canonical lambda_W-only schedule: evaluated once
    at M_g(lambda_W); does not feed the investment decision or the
    threshold. n_neighbors = 3 and dispute_freq = 0.03 (default
    arguments here) are diagnostic-only choices specific to this
    module; the framework anchor uses n_neighbors = 4, dispute_freq =
    0.05. The per-conflict cost is taken as the war-cost scale w0
    (ConflictParams.w0 = 0.30 here; framework DEFAULT_CONFLICT_COST =
    0.5), likewise diagnostic-only.
    """
    M_h_mean = M_g  # Symmetric case: neighbors have similar M

    def expected_loss(M):
        P = conflict_probability(M, M_h_mean, params)
        return n_neighbors * dispute_freq * P * params.w0

    loss_plus = expected_loss(M_g + dx)
    loss_minus = expected_loss(max(0, M_g - dx))
    lam_C = -(loss_plus - loss_minus) / (2.0 * dx)
    return float(max(lam_C, 0.0))


# ═══════════════════════════════════════════════════════════════════════
# Layer 3: Cooperation Networks and Crisis Buffering
# ═══════════════════════════════════════════════════════════════════════

def network_degree(
    M_g: float,
    k_0: float = 0.3, k_max: float = 6.0, M_half: float = 2.5
) -> float:
    """Network degree as saturating function of monument stock.

    k(M_g) = k_0 + k_max * M_g / (M_half + M_g)

    Michaelis-Menten form: k(0) = k_0, k(inf) -> k_0 + k_max.
    """
    M_g = max(M_g, 0.0)
    return k_0 + k_max * M_g / (M_half + M_g)


def network_degree_derivative(
    M_g: float,
    k_max: float = 6.0, M_half: float = 2.5
) -> float:
    """Derivative of network degree with respect to monument stock.

    dk/dM_g = k_max * M_half / (M_half + M_g)^2
    """
    M_g = max(M_g, 0.0)
    return k_max * M_half / (M_half + M_g) ** 2


def partner_availability_degree(
    M_g: float, phi: float, params: NetworkParams = NetworkParams()
) -> float:
    """Partner availability when a fraction phi of bands aggregate.

    k(M_g, phi) = k_0 + phi * [k(M_g) - k_0]
    (DiNapoli and Lipo, submitted, eq. krare). At phi = 1 this is the
    full within-aggregation degree; at phi -> 0 a would-be aggregator
    finds only kin partners. The frequency dependence this creates is
    what makes regional adoption bistable (invasion_threshold()).
    """
    phi = float(np.clip(phi, 0.0, 1.0))
    k_full = network_degree(M_g, params.k_0, params.k_max, params.M_half)
    return float(params.k_0 + phi * (k_full - params.k_0))


def seasonal_effective_degree(
    k_agg: float, k_0: float, delta_net: float, f_agg: float
) -> float:
    """Effective annual network degree with seasonal dynamics.

    During aggregation (f_agg of year): full network at k_agg.
    During dispersal (1-f_agg): ties decay, k_disp = k_0 + (k_agg - k_0)*(1 - delta_net).
    Effective annual: k_eff = f_agg*k_agg + (1-f_agg)*k_disp.

    This captures the transience of hunter-gatherer social networks:
    ties formed during aggregation weaken during dispersal without
    reinforcement.
    """
    k_disp = k_0 + (k_agg - k_0) * (1.0 - delta_net)
    k_eff = f_agg * k_agg + (1.0 - f_agg) * k_disp
    return max(k_eff, k_0)


def survival_probability(
    sigma: float, k: float, gamma: float = 0.05
) -> float:
    """Crisis survival probability.

    S(sigma, k) = 1 - sigma / (1 + gamma*k)

    Each exchange partner provides gamma units of buffering.
    """
    S = 1.0 - sigma / (1.0 + gamma * k)
    return float(np.clip(S, 0.0, 1.0))


def vulnerability_coefficient(
    k: float, gamma: float = 0.05
) -> float:
    """Vulnerability to environmental uncertainty.

    alpha(k) = 1 / (1 + gamma*k)

    Replaces assumed alpha_agg and beta_ind with values
    derived from network degree. Signalers (high k) have
    lower vulnerability than non-signalers (low k).
    """
    return 1.0 / (1.0 + gamma * k)


def compute_lambda_X(
    M_g: float, sigma: float,
    params: NetworkParams = NetworkParams(),
) -> float:
    """Cooperative between-group lambda.

    Original (saturating) form (xi_X = 0.0, default):
        lambda_X = (dk/dM_g) * (dS/dk)
        where dS/dk = sigma * gamma / (1 + gamma*k)^2.
        At equilibrium with M_g >> M_half, dk/dM_g -> 0 and lambda_X
        collapses to ~0. lambda_X is a diagnostic only; it does not
        feed the investment schedule or the threshold, which are
        priced by lambda_W alone.

    Extension 5 (restructured, xi_X > 0): adds a non-marginal
    network-density value term proportional to the equilibrium
    survival benefit S(k, sigma) = sigma * (1 - 1/(1 + gamma*k)),
    weighted by xi_X and a saturating monument-quality multiplier
    M_g / (M_g + M_quality_scale). This captures the Bliege Bird and
    Smith (2005) intuition that signal quality enhances per-partnership
    value independent of the marginal partner-formation rate. This is
    a Poverty-Point-only restructured-saturation extension: it is
    evaluated as a diagnostic alongside the canonical lambda_X above,
    not part of the framework's own formulation.

        lambda_X = (dk/dM_g) * (dS/dk)                          # original marginal term
                 + xi_X * S(k, sigma) * Q(M_g)                   # restructured non-marginal term

        where Q(M_g) = M_g / (M_g + M_quality_scale).

    At equilibrium (large M_g), the first term -> 0 and lambda_X is
    dominated by xi_X * S(k_eq, sigma) * Q(M_g_eq).
    """
    k = network_degree(M_g, params.k_0, params.k_max, params.M_half)
    dk_dM = network_degree_derivative(M_g, params.k_max, params.M_half)
    dS_dk = sigma * params.gamma / (1.0 + params.gamma * k) ** 2
    marginal = max(dk_dM * dS_dk, 0.0)

    if params.xi_X <= 0.0:
        return float(marginal)

    # Extension 5: non-marginal network-density value
    S = sigma * (1.0 - 1.0 / (1.0 + params.gamma * k))
    Q = M_g / (M_g + params.M_quality_scale) if (M_g + params.M_quality_scale) > 0 else 0.0
    non_marginal = params.xi_X * S * Q
    return float(marginal + non_marginal)


# ═══════════════════════════════════════════════════════════════════════
# Equilibrium state (canonical, no iteration) and composite-loop diagnostic
# ═══════════════════════════════════════════════════════════════════════

def equilibrium_state(
    sigma: float,
    sig_params: SignalingParams = SignalingParams(),
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
    agg_params: AggregationParams = AggregationParams(),
    n_bands: int = 25,
    phi: float = 1.0,
) -> Dict[str, float]:
    """Equilibrium quantities under the canonical lambda_W-only schedule.

    No fixed-point iteration: lambda_W is derived from the labor anchor,
    the investment flow and stock follow from it, and lambda_C, lambda_X
    are evaluated once at that stock as diagnostics (DiNapoli and Lipo,
    submitted, §2.1.2 and SI). sigma enters only the survival and war
    factors downstream, never the stock.

    phi is the fraction of bands aggregating (partner availability);
    phi = 1 is the fully established practice.
    """
    lam_W = lambda_W_for(sig_params, agg_params)
    I_g = expected_monument_stock(n_bands, sig_params.q_min, sig_params.q_max, lam_W)
    M_g = effective_monument_stock(I_g, sig_params.delta) if sig_params.delta > 0 else I_g

    k_agg = partner_availability_degree(M_g, phi, net_params)
    k_eff = seasonal_effective_degree(
        k_agg, net_params.k_0, agg_params.delta_net, agg_params.f_agg
    )
    alpha_eff = vulnerability_coefficient(k_eff, net_params.gamma)
    beta_eff = vulnerability_coefficient(net_params.k_0, net_params.gamma)
    r = conflict_reduction(M_g, M_g, conf_params)

    return {
        'lambda_W': lam_W,
        'C_model': equilibrium_cost_model(lam_W, sig_params.q_min, sig_params.q_max),
        'I_g': I_g,
        'M_g': M_g,
        'k_agg': k_agg,
        'k_eff': k_eff,
        'alpha_eff': alpha_eff,
        'beta_eff': beta_eff,
        'r': r,
        'lambda_C': compute_lambda_C(M_g, conf_params),
        'lambda_X': compute_lambda_X(M_g, sigma, net_params),
        'B_lambda': expected_signaling_benefit(lam_W, sig_params.q_min, sig_params.q_max),
    }


def composite_lambda_fixed_point(
    sigma: float,
    sig_params: SignalingParams = SignalingParams(),
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
    agg_params: AggregationParams = AggregationParams(),
    n_bands: int = 25,
    tol: float = 1e-6,
    max_iter: int = 100,
    damping: float = 0.5,
) -> Dict[str, float]:
    """SUPERSEDED composite-lambda fixed point, retained as a robustness check.

    The March-2026 formulation priced the investment schedule with
    lambda = lambda_W + lambda_C + lambda_X and iterated
    lam -> I_g -> M_g -> lambda_C, lambda_X -> lam. The theory paper
    (DiNapoli and Lipo, submitted, SI Banach section) shows the fixed point
    lies within 0.5% of lambda_W and moves the threshold by ~0.001, and
    that lambda_C, lambda_X never belonged in the schedule. This function
    exists so that claim can be tested here; nothing else should call it.
    """
    lam_W = lambda_W_for(sig_params, agg_params)
    lam = lam_W
    converged = False
    iterations = 0
    for i in range(max_iter):
        I_g = expected_monument_stock(n_bands, sig_params.q_min, sig_params.q_max, lam)
        M_g = effective_monument_stock(I_g, sig_params.delta) if sig_params.delta > 0 else I_g
        lam_new = lam_W + compute_lambda_C(M_g, conf_params) + compute_lambda_X(M_g, sigma, net_params)
        lam_updated = damping * lam + (1.0 - damping) * lam_new
        iterations = i + 1
        if abs(lam_updated - lam) < tol:
            converged = True
            lam = lam_updated
            break
        lam = lam_updated

    I_g = expected_monument_stock(n_bands, sig_params.q_min, sig_params.q_max, lam)
    M_g = effective_monument_stock(I_g, sig_params.delta) if sig_params.delta > 0 else I_g
    k_agg = network_degree(M_g, net_params.k_0, net_params.k_max, net_params.M_half)
    k_eff = seasonal_effective_degree(k_agg, net_params.k_0, agg_params.delta_net, agg_params.f_agg)
    return {
        'lambda_composite': lam,
        'lambda_total': lam,          # legacy key
        'lambda_W': lam_W,
        'lambda_C': compute_lambda_C(M_g, conf_params),
        'lambda_X': compute_lambda_X(M_g, sigma, net_params),
        'M_g': M_g,
        'I_g': I_g,
        'k_agg': k_agg,
        'k_eff': k_eff,
        'alpha_eff': vulnerability_coefficient(k_eff, net_params.gamma),
        'beta_eff': vulnerability_coefficient(net_params.k_0, net_params.gamma),
        'converged': converged,
        'iterations': iterations,
    }


def lambda_total_at_sigma(*args, **kwargs) -> Dict[str, float]:
    """Deprecated alias for composite_lambda_fixed_point (removed in Plan 2)."""
    import warnings
    warnings.warn(
        "lambda_total_at_sigma is the superseded composite loop; use "
        "equilibrium_state (canonical) or composite_lambda_fixed_point (diagnostic).",
        DeprecationWarning, stacklevel=2,
    )
    return composite_lambda_fixed_point(*args, **kwargs)


# ═══════════════════════════════════════════════════════════════════════
# Layer 0: Aggregation Decision (Assembled Fitness)
# ═══════════════════════════════════════════════════════════════════════

def aggregation_cost_components(
    travel_distance: float,
    agg_params: AggregationParams = AggregationParams(),
) -> Dict[str, float]:
    """The four components of the Layer 0 aggregation cost, and their sum.

    C_total = C_travel(d) + C_opportunity + C_signal + C_exotic

    Every analytical quantity that charges a band for aggregating builds
    its cost here, so the threshold, the invasion threshold, the critical
    adoption fraction, the phase space and any channel decomposition
    cannot drift apart on what an aggregator pays (remediation ruling R4).
    C_signal covers earthwork labor only and C_exotic the second signaling
    medium; see AggregationParams for why they are not merged.
    """
    C_travel = agg_params.C_travel_per_km * travel_distance
    components = {
        'C_travel': float(C_travel),
        'C_opportunity': float(agg_params.C_opportunity),
        'C_signal': float(agg_params.C_signal),
        'C_exotic': float(agg_params.C_exotic),
    }
    components['C_total'] = float(sum(components.values()))
    return components


def total_aggregation_cost(
    travel_distance: float,
    agg_params: AggregationParams = AggregationParams(),
) -> float:
    """C_total for a band that aggregates at travel_distance km."""
    return aggregation_cost_components(travel_distance, agg_params)['C_total']


def aggregation_expected_fitness(
    sigma: float,
    epsilon: float,
    n_agg: int,
    travel_distance: float,
    M_g: float,
    phi: float = 1.0,
    sig_params: SignalingParams = SignalingParams(),
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
    agg_params: AggregationParams = AggregationParams(),
) -> float:
    """Expected fitness of a band that aggregates (canonical form).

    W_agg = (1 - C_total) * S(sigma_site, k_eff) * K_build
        C_total    = C_travel(d) + C_opportunity + C_signal + C_exotic
        sigma_site = sigma * (1 - epsilon)                    (PP extension)
        S          = 1 - alpha(k_eff) * sigma_site
        k_eff      = seasonal average of k(M_g, phi)          (PP extension)
        K_build    = 1 - w0*sigma*(1 - phi*r)

    This is the theory paper's group-mean fitness of a building group,
    w_MB = (1 - C) * S * K (DiNapoli and Lipo, submitted, eq. wMB), with
    the two Poverty Point extensions marked. There is no additive
    signaling reward: the within-group positional return nets to zero
    across attending bands and never enters the between-strategy
    comparison. n_agg is accepted for API symmetry with the stock
    computation and is unused here (M_g already encodes it).

    The cost carries the exotic-acquisition term alongside the earthwork
    labor term (ruling R4), so the exotic channel no longer delivers
    display weight and partner recruitment free of charge in the
    comparison that fixes sigma*. Setting AggregationParams.C_exotic = 0
    recovers the monument-only cost the earlier canonical form used.
    """
    C_total = total_aggregation_cost(travel_distance, agg_params)

    sigma_site = sigma * (1.0 - epsilon)

    k_agg = partner_availability_degree(M_g, phi, net_params)
    k_eff = seasonal_effective_degree(
        k_agg, net_params.k_0, agg_params.delta_net, agg_params.f_agg
    )
    alpha_eff = vulnerability_coefficient(k_eff, net_params.gamma)
    r = conflict_reduction(M_g, M_g, conf_params)

    reproduction = 1.0 - C_total
    survival = 1.0 - alpha_eff * sigma_site
    K_build = war_avoidance_factor(sigma, conf_params.w0, r=r, phi=phi)
    return float(max(reproduction * survival * K_build, 0.0))


def independent_expected_fitness(
    sigma: float,
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
) -> float:
    """Expected fitness of a band that stays dispersed (canonical form).

    W_ind = S(sigma, k_0) * K_non = (1 - beta(k_0)*sigma) * (1 - w0*sigma)
    (DiNapoli and Lipo, submitted, eq. wNB). Full regional uncertainty,
    kin network only, no ecotone buffering, no war avoidance.
    """
    beta_eff = vulnerability_coefficient(net_params.k_0, net_params.gamma)
    survival = 1.0 - beta_eff * sigma
    K_non = war_avoidance_factor(sigma, conf_params.w0)
    return float(max(survival * K_non, 0.0))


def fitness_advantage(
    sigma: float,
    epsilon: float,
    n_agg: int,
    travel_distance: float,
    phi: float = 1.0,
    sig_params: SignalingParams = SignalingParams(),
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
    agg_params: AggregationParams = AggregationParams(),
) -> float:
    """W_agg - W_ind at the canonical equilibrium stock M_g(lambda_W)."""
    eq = equilibrium_state(sigma, sig_params, net_params, conf_params, agg_params, n_agg, phi)
    W_agg = aggregation_expected_fitness(
        sigma, epsilon, n_agg, travel_distance, eq['M_g'], phi,
        sig_params, net_params, conf_params, agg_params,
    )
    W_ind = independent_expected_fitness(sigma, net_params, conf_params)
    return W_agg - W_ind


def _threshold_roots(objective, sigma_bounds, n_scan):
    """All sign changes of objective on sigma_bounds, refined by brentq."""
    grid = np.linspace(sigma_bounds[0], sigma_bounds[1], n_scan)
    vals = np.array([objective(s) for s in grid])
    roots = []
    for i in range(len(grid) - 1):
        if vals[i] == 0.0:
            roots.append(float(grid[i]))
        elif vals[i] * vals[i + 1] < 0:
            roots.append(float(brentq(objective, grid[i], grid[i + 1], xtol=1e-6)))
    return roots, vals


def critical_threshold(
    epsilon: float = 0.35,
    n_agg: int = 25,
    travel_distance: float = 100.0,
    phi: float = 1.0,
    sig_params: SignalingParams = SignalingParams(),
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
    agg_params: AggregationParams = AggregationParams(),
    sigma_bounds: Tuple[float, float] = (0.01, 0.99),
    n_scan: int = 201,
) -> Dict[str, float]:
    """Maintenance threshold sigma*: root of W_agg - W_ind on the regional axis.

    Located by a sign scan over n_scan points followed by Brent's method on
    every bracket; the lowest root is reported and n_roots records how many
    were found (the framework's solver does the same, price_equation.py).
    sigma* is on the regional sigma axis for the given epsilon; the
    site-axis value sigma_site* = sigma*(1 - epsilon) is returned alongside
    so comparisons with realized site-axis quantities (ABM crossover,
    paleoclimate posterior) use one axis. With phi < 1 the same root is the
    invasion threshold sigma*_inv(phi).
    """
    def objective(sigma):
        return fitness_advantage(
            sigma, epsilon, n_agg, travel_distance, phi,
            sig_params, net_params, conf_params, agg_params,
        )

    roots, vals = _threshold_roots(objective, sigma_bounds, n_scan)
    if roots:
        sigma_star = roots[0]
    elif vals[0] >= 0:
        sigma_star = 0.0
    else:
        sigma_star = 1.0

    eq = equilibrium_state(sigma_star, sig_params, net_params, conf_params, agg_params, n_agg, phi)
    return {
        'sigma_star': sigma_star,
        'sigma_site_star': sigma_star * (1.0 - epsilon),
        'n_roots': len(roots),
        'converged': bool(roots),
        **eq,
    }


def invasion_threshold(
    phi: float,
    epsilon: float = 0.35,
    n_agg: int = 25,
    travel_distance: float = 100.0,
    sig_params: SignalingParams = SignalingParams(),
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
    agg_params: AggregationParams = AggregationParams(),
) -> float:
    """sigma*_inv(phi): uncertainty above which aggregation invades when a
    fraction phi of bands already aggregate. Decreasing in phi; equals the
    maintenance threshold at phi = 1 (DiNapoli and Lipo, submitted, §3.3).
    """
    return critical_threshold(
        epsilon, n_agg, travel_distance, phi,
        sig_params, net_params, conf_params, agg_params,
    )['sigma_star']


def critical_adoption_fraction(
    sigma: float,
    epsilon: float = 0.35,
    n_agg: int = 25,
    travel_distance: float = 100.0,
    sig_params: SignalingParams = SignalingParams(),
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
    agg_params: AggregationParams = AggregationParams(),
) -> float:
    """phi*(sigma): the unstable saddle in adoption fraction inside the
    bistable band. Below phi* aggregation fails to establish, above it it
    spreads. Returns 0.0 if aggregation invades from rare, nan if it is
    never favored at this sigma.
    """
    def g(phi):
        return fitness_advantage(
            sigma, epsilon, n_agg, travel_distance, phi,
            sig_params, net_params, conf_params, agg_params,
        )
    if g(1.0) <= 0:
        return float('nan')
    if g(0.0) >= 0:
        return 0.0
    return float(brentq(g, 0.0, 1.0, xtol=1e-6))


def initial_model_sigma_star(
    C: float = 0.35, alpha: float = 0.30, beta: float = 0.90
) -> float:
    """Standard multilevel-selection baseline with stipulated coefficients,
    sigma*_base = C / [beta - (1 - C) alpha] ~ 0.50 (DiNapoli and Lipo,
    submitted, §3.1). Comparison only.
    """
    denom = beta - (1.0 - C) * alpha
    if denom <= 0:
        return 1.0
    return C / denom


# ═══════════════════════════════════════════════════════════════════════
# Exotic Signal Functions
# ═══════════════════════════════════════════════════════════════════════

def exotic_signaling_cost(
    distance_km: float, base_cost: float = 0.05
) -> float:
    """Cost of acquiring an exotic good as a signal.

    c_exotic = base_cost * sqrt(distance_km / 250)

    Sublinear in distance because exchange networks reduce
    marginal procurement cost for more distant materials.
    """
    return base_cost * np.sqrt(max(distance_km, 0.0) / 250.0)


def exotic_signal_value(
    distance_km: float, rho_exotic: float = 0.70
) -> float:
    """Signal value of an exotic good.

    v_exotic = rho_exotic * ln(1 + distance_km / 100)

    More distant exotics carry higher signal value because they
    are harder to obtain (and hence harder to fake).
    """
    return rho_exotic * np.log(1.0 + max(distance_km, 0.0) / 100.0)


# ═══════════════════════════════════════════════════════════════════════
# Phase Space Analysis
# ═══════════════════════════════════════════════════════════════════════

def phase_space(
    sigma_range: NDArray,
    C_opportunity_range: NDArray,
    epsilon: float = 0.35,
    n_agg: int = 25,
    travel_distance: float = 100.0,
    sig_params: SignalingParams = SignalingParams(),
    net_params: NetworkParams = NetworkParams(),
    conf_params: ConflictParams = ConflictParams(),
) -> Dict[str, NDArray]:
    """Evaluate fitness advantage over (sigma, C) grid.

    Returns dict with sigma_grid, C_grid, fitness_advantage, lambda_W.
    """
    n_sigma = len(sigma_range)
    n_C = len(C_opportunity_range)
    advantage = np.zeros((n_sigma, n_C))
    lam_W_grid = np.zeros((n_sigma, n_C))

    for i, sigma in enumerate(sigma_range):
        for j, C_opp in enumerate(C_opportunity_range):
            agg_p = AggregationParams(C_opportunity=C_opp)
            advantage[i, j] = fitness_advantage(
                sigma, epsilon, n_agg, travel_distance, 1.0,
                sig_params, net_params, conf_params, agg_p,
            )
            lam_W_grid[i, j] = lambda_W_for(sig_params, agg_p)

    S, C = np.meshgrid(sigma_range, C_opportunity_range, indexing='ij')
    return {
        'sigma_grid': S,
        'C_grid': C,
        'fitness_advantage': advantage,
        'lambda_W': lam_W_grid,
    }
