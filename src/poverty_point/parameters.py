"""
Parameter definitions for the Poverty Point ABM.

Uses the multilevel signaling framework (signaling_core.py) for fitness
calculations. Vulnerability and cooperation benefits are derived from
network degree rather than assumed.

All parameters derive from the theoretical derivation in:
docs/THEORETICAL_DERIVATION.md
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
import numpy as np

from .signaling_core import (
    AggregationParams,
    ConflictParams,
    NetworkParams,
    SignalingParams,
    aggregation_expected_fitness,
    critical_threshold as mls_critical_threshold,
    equilibrium_state,
    independent_expected_fitness,
    lambda_W_for,
    total_aggregation_cost,
)


# ── Archaeological constants ─────────────────────────────────────────────
# Total monument volume at Poverty Point from Ortmann & Kidder 2013.
# Used only for normalizing model output; the simulation tracks
# dimensionless cumulative investment units.
ARCHAEOLOGICAL_MONUMENT_VOLUME_M3 = 750_000


# ── Canonical sigma formula ──────────────────────────────────────────────

def calculate_sigma_from_shortfall(frequency: float, magnitude: float) -> float:
    """
    Canonical formula: sigma = magnitude * sqrt(20 / frequency), clipped to [0, 1].

    This is the single source of truth for converting shortfall parameters
    (frequency = mean interval in years, magnitude = proportional productivity
    reduction 0-1) into the abstract environmental-uncertainty scalar sigma.

    All other files must import this function rather than re-derive sigma.

    Parameters
    ----------
    frequency : float
        Mean interval between shortfall events (years).  Must be > 0.
    magnitude : float
        Proportional reduction in productivity during shortfalls (0 to 1).

    Returns
    -------
    float
        Environmental uncertainty parameter sigma in [0, 1].

    Examples
    --------
    >>> calculate_sigma_from_shortfall(10, 0.45)   # Poverty Point  -> ~0.636
    >>> calculate_sigma_from_shortfall(6, 0.60)    # Rapa Nui       -> ~1.095 -> clipped 0.95
    >>> calculate_sigma_from_shortfall(18, 0.30)   # Rapa Iti       -> ~0.316
    """
    if frequency <= 0:
        raise ValueError(f"frequency must be > 0, got {frequency}")
    sigma = magnitude * np.sqrt(20.0 / frequency)
    return float(np.clip(sigma, 0.0, 1.0))


def calculate_sigma_from_cv(timeseries: np.ndarray) -> float:
    """
    Independent sigma estimate from the coefficient of variation of a
    productivity proxy timeseries.

    Useful for cross-checking the formula-based sigma against observed data.

    Parameters
    ----------
    timeseries : array-like
        Proxy productivity values (e.g., water-balance reconstruction).

    Returns
    -------
    float
        sigma estimate in [0, 1].
    """
    ts = np.asarray(timeseries, dtype=float)
    ts = ts[np.isfinite(ts)]
    if len(ts) < 3 or np.mean(ts) == 0:
        return 0.0
    cv = np.std(ts) / np.abs(np.mean(ts))
    return float(np.clip(cv, 0.0, 1.0))


# ── Parameter dataclasses ────────────────────────────────────────────────


@dataclass
class EnvironmentParameters:
    """Environmental parameters."""

    # Region size (km). The extent of the modeled landscape, which fixes
    # where resource patches lie. Band home ranges are placed inside it by
    # band_placement_radius below, not across the whole extent.
    region_size: float = 500.0

    # Radius (km) of the disc about the aggregation site inside which band
    # home ranges are placed. For home ranges uniform on a disc of radius R
    # the mean distance to its centre is 2R/3, so R = 150 km gives the
    # 100 km mean travel distance that the analytical threshold is
    # evaluated at (remediation ruling R1). Before that ruling bands were
    # placed uniformly over the whole 500 km square and their mean distance
    # to the site was 192.7 km, so every reported threshold was computed at
    # a travel cost the simulation did not charge.
    band_placement_radius: float = 150.0

    # Zone accessibility radius (km)
    access_radius: float = 50.0

    # Number of patches per zone
    n_aquatic_patches: int = 10
    n_terrestrial_patches: int = 12
    n_mast_patches: int = 8
    n_wetland_patches: int = 5

    # Base productivity by zone (relative units)
    base_productivity: Dict[str, float] = field(default_factory=lambda: {
        'aquatic': 0.70,
        'terrestrial': 0.60,
        'mast': 0.50,
        'wetland': 0.65
    })

    # Inter-annual variability by zone
    variability: Dict[str, float] = field(default_factory=lambda: {
        'aquatic': 0.15,
        'terrestrial': 0.10,
        'mast': 0.30,  # Mast highly variable
        'wetland': 0.12
    })

    # Zone covariance (negative = buffering effect)
    # Format: (zone1, zone2) -> covariance
    zone_covariance: Dict[tuple, float] = field(default_factory=lambda: {
        ('aquatic', 'terrestrial'): -0.3,   # Good buffering
        ('aquatic', 'mast'): 0.1,           # Slight positive
        ('terrestrial', 'mast'): 0.2,       # Moderate positive
        ('aquatic', 'wetland'): 0.3,        # Both water-dependent
        ('terrestrial', 'wetland'): -0.2,   # Some buffering
        ('mast', 'wetland'): 0.0            # Independent
    })


def derive_carrying_capacity(target_mean_size: float,
                             crude_birth_rate: float,
                             death_rate: float,
                             shortfall_mortality: float) -> float:
    """Carrying capacity that puts the logistic equilibrium at a target size.

    Recruitment is density dependent on the surplus above replacement, so
    births balance baseline deaths at ``size = K``. Shortfall mortality
    falls outside that balance, which pulls the realized equilibrium below
    K by the ratio of that mortality to the intrinsic growth rate:

        n* = K [1 - mu / (b - d)]

    Inverting for the K that puts n* at the documented mean band size,

        K = target / (1 - mu / (b - d))

    with b the crude birth rate, d the baseline death rate and mu the
    expected per-capita annual excess mortality from shortfalls. At
    b = 0.04, d = 0.02, mu = 0.012 and a target of 25 this gives K = 62.5
    (remediation ruling R13).

    Raises ValueError if the rates leave no positive equilibrium, which
    happens when mortality equals or exceeds the intrinsic growth rate.
    """
    intrinsic = crude_birth_rate - death_rate
    if intrinsic <= 0:
        raise ValueError(
            f"crude birth rate {crude_birth_rate} must exceed the death rate "
            f"{death_rate}; there is no positive equilibrium otherwise"
        )
    denominator = 1.0 - shortfall_mortality / intrinsic
    if denominator <= 0:
        raise ValueError(
            f"expected shortfall mortality {shortfall_mortality} equals or "
            f"exceeds the intrinsic growth rate {intrinsic}; band size has no "
            f"positive equilibrium at any carrying capacity"
        )
    return target_mean_size / denominator


@dataclass
class PopulationParameters:
    """Population dynamics parameters."""

    # Initial number of bands
    n_bands: int = 50

    # Initial band size (individuals)
    initial_band_size: int = 25

    # ── Demography (remediation ruling R13) ──────────────────────────
    # birth_rate is the coefficient b in the per-capita rate
    # b_max = b * W * (0.5 + R), not itself a crude birth rate. It is
    # anchored so that at the long-run mean fitness and the long-run mean
    # resource level of a default run (W = 0.410, R = 0.740, both measured
    # over five seeds and 200 years with resources held in [0, 1]),
    # b_max equals crude_birth_rate below. Solved by iterating the
    # coefficient against the realized means, since R itself responds to
    # the birth rate through consumption; the fixed point gives a realized
    # b_max of 0.0398.
    birth_rate: float = 0.07827   # = 0.04 / (0.410 * (0.5 + 0.740))
    death_rate: float = 0.02      # Per capita annual (non-shortfall)

    # Anchors the birth-rate coefficient above. A crude birth rate of 0.04
    # per year is a modeling assumption with no source for the value
    # itself; the ODD demography paragraph compares it with Gurven and
    # Kaplan (2007).
    crude_birth_rate: float = 0.04

    # Expected per-capita annual excess mortality from shortfalls, the
    # anchor shortfall_mortality_scale is set against. This is an annual
    # expectation averaged over shortfall and non-shortfall years. In a
    # shortfall year itself the per-event fraction is about 0.055 for an
    # aggregator and 0.064 for an independent, so a shortfall year roughly
    # triples that year's deaths against the 0.020 baseline (not doubles,
    # as this comment said until 2026-09-10). The ratio is a modeling
    # assumption with no source.
    expected_shortfall_mortality: float = 0.012

    # The interior equilibrium the carrying capacity is derived to produce,
    # which is the documented mean band size.
    target_mean_band_size: float = 25.0

    # Density-dependent recruitment. Without it band size has no interior
    # equilibrium and the size bounds below act as attractors: runs end
    # with bands pinned at 5 or at 50 (remediation ruling R8). The capacity
    # is derived, not set: it is the K at which the logistic equilibrium
    # equals the documented mean band size once shortfall mortality, which
    # falls outside the birth-death balance, is accounted for. See
    # derive_carrying_capacity below. Assigning to this field overrides the
    # derivation.
    carrying_capacity: float = 0.0

    # Scale on the per-event shortfall mortality fraction. The unscaled
    # expression 1 - exp(-alpha(k) sigma) is an exponential-hazard form of
    # the analytical vulnerability alpha(k) sigma = 1 - S read as a literal
    # fraction of a band killed by one event, which puts it at 41-47% per
    # shortfall year at Poverty Point parameters and has no source. This scale sets expected per-capita annual excess mortality to
    # expected_shortfall_mortality above. Multiplying the fraction preserves both the
    # alpha(k) dependence and the tie-strength ordering of help, so
    # aggregators still lose fewer members than independents. The anchor
    # is a modeling assumption with no source.
    shortfall_mortality_scale: float = 0.13575

    # Band size constraints. Safety limits on the demographic draw, not
    # targets: with density-dependent recruitment in force these bind in a
    # small minority of band-years rather than determining the outcome.
    min_band_size: int = 5        # Below this, band dissolves
    max_band_size: int = 50       # Above this, band fissions

    # Fraction of bands initialized as AGGREGATOR at year 0 (the rest start
    # INDEPENDENT). Default preserves the model's original hardcoded 0.4
    # split; used by the initial-adoption bistability experiment (Plan 2
    # Task 8) to test whether the ABM reproduces the mean-field critical
    # adoption fraction phi*(sigma) inside the bistable band.
    initial_aggregator_fraction: float = 0.4

    def __post_init__(self) -> None:
        if self.carrying_capacity <= 0:
            self.carrying_capacity = derive_carrying_capacity(
                self.target_mean_band_size,
                self.crude_birth_rate,
                self.death_rate,
                self.expected_shortfall_mortality,
            )


@dataclass
class SimulationParameters:
    """Complete parameter set for simulation.

    Uses the multilevel signaling framework. Vulnerability (alpha, beta)
    and cooperation benefits are derived from network degree rather than
    assumed as fixed parameters.
    """

    # MLS framework parameters
    signaling: SignalingParams = field(default_factory=SignalingParams)
    network: NetworkParams = field(default_factory=NetworkParams)
    conflict: ConflictParams = field(default_factory=ConflictParams)
    aggregation: AggregationParams = field(default_factory=AggregationParams)

    # Environment and population
    environment: EnvironmentParameters = field(default_factory=EnvironmentParameters)
    population: PopulationParameters = field(default_factory=PopulationParameters)

    # Simulation control
    duration: int = 600           # Years (1700-1100 BCE)
    burn_in: int = 100            # Years before recording
    seed: int = 42                # Random seed

    # Decision-rule parameters
    memory_adjustment: float = 0.05  # Band.decide_strategy fitness-diff nudge
                                      # from recent-vs-long-term fitness history;
                                      # 0.0 disables the memory effect entirely.
    # tau of the logit choice rule, in fitness units.
    decision_temperature: float = 0.1
    # Partner scarcity (framework eq. krare). True: the integrated simulation
    # evaluates aggregator fitness at phi = attending bands / all bands, last
    # year's share in the decision and this year's in realized fitness. False:
    # phi = 1, the form used for every result reported before 2026-12-15 and
    # kept as the comparison case.
    partner_scarcity_in_decision: bool = True
    # Partner scarcity in the fitness a band realizes each winter, which feeds
    # the memory adjustment and reproduction. None follows
    # partner_scarcity_in_decision, so the published runs set both together.
    # The factorial in scripts/analysis/scarcity_pathway_factorial.py sets
    # them separately (Codex repair check 2026-12-15, F4).
    partner_scarcity_in_fitness: Optional[bool] = None

    # Phase space parameters (set per run)
    sigma: float = 0.5            # Environmental uncertainty
    epsilon: float = 0.35         # Ecotone advantage at aggregation site

    def validate(self) -> List[str]:
        """
        Check parameter bounds. Raises ValueError for impossible values,
        returns a list of warning strings for suspicious ones.
        """
        warnings_list: List[str] = []

        # ── Hard errors ──
        if self.aggregation.C_opportunity < 0:
            raise ValueError(
                f"C_opportunity must be >= 0, got {self.aggregation.C_opportunity}"
            )
        if self.aggregation.C_signal < 0:
            raise ValueError(
                f"C_signal must be >= 0, got {self.aggregation.C_signal}"
            )
        if self.aggregation.C_exotic < 0:
            raise ValueError(
                f"C_exotic must be >= 0, got {self.aggregation.C_exotic}"
            )

        # C_total at the 100 km reference distance, taken from the analytical
        # core rather than re-summed here so the two cannot drift. This
        # previously summed three components by hand and so missed C_exotic
        # when ruling R4 made the aggregation cost four-component.
        C_total = total_aggregation_cost(100.0, self.aggregation)
        if C_total >= 1.0:
            raise ValueError(f"C_total must be < 1.0, got {C_total}")

        if not (0 <= self.sigma <= 1):
            raise ValueError(f"sigma must be in [0,1], got {self.sigma}")

        if not (0 <= self.epsilon <= 1):
            raise ValueError(f"epsilon must be in [0,1], got {self.epsilon}")

        if self.signaling.q_min >= self.signaling.q_max:
            raise ValueError(
                f"q_min ({self.signaling.q_min}) must be < q_max ({self.signaling.q_max})"
            )

        # ── Soft warnings ──
        if C_total > 0.6:
            warnings_list.append(
                f"C_total ({C_total:.2f}) is very high; "
                f"aggregation may never be adaptive"
            )

        if self.network.gamma <= 0:
            warnings_list.append(
                "gamma <= 0: network partners provide no buffering"
            )

        return warnings_list


# ── Fitness functions (delegating to MLS framework) ──────────────────────


def lambda_W(params: SimulationParameters) -> float:
    """Derived within-group reward for this parameter set (see signaling_core.lambda_W_for)."""
    return lambda_W_for(params.signaling, params.aggregation)


def W_aggregator(sigma: float, epsilon: float, n: float,
                 params: SimulationParameters,
                 travel_distance: float = 100.0,
                 M_g: float = -1.0,
                 phi: float = 1.0) -> float:
    """
    Fitness for the aggregator strategy (canonical MLS form).

    W_agg = (1 - C_total) * S(sigma_site, k_eff) * K_build

    If M_g < 0 the canonical equilibrium stock M_g(lambda_W) is used.
    The two ABM classes pass M_g differently:
      - core_simulation passes the gathering site's realized effective
        stock (AggregationSite.effective_M_g), so partner availability
        tracks the simulation's own depreciated monument history.
      - integrated_simulation's decision step passes the analytical
        stock M_g(lambda_W, expected_n) computed from last year's
        attendance, and its winter fitness call passes no M_g at all
        (so it also falls through to the analytical stock at
        n_attending). The realized monument stock never enters the
        integrated ABM's fitness comparison directly; monument
        feedback reaches it only through n_attending -> M_g(n) and the
        epsilon-network coupling.
    phi is partner availability. The core class leaves it at 1. The
    integrated class passes the attending share of all bands when
    ``partner_scarcity_in_decision`` is True (the default since
    2026-12-15) and 1 otherwise.
    """
    if M_g < 0:
        M_g = equilibrium_state(
            sigma, params.signaling, params.network,
            params.conflict, params.aggregation, int(n),
        )['M_g']
    return aggregation_expected_fitness(
        sigma, epsilon, int(n), travel_distance, M_g, phi,
        params.signaling, params.network, params.conflict, params.aggregation,
    )


def W_independent(sigma: float, params: SimulationParameters) -> float:
    """
    Calculate fitness for independent strategy using MLS framework.

    W_ind = (1 - beta_eff * sigma)(1 - w0 * sigma)

    Args:
        sigma: Environmental uncertainty
        params: Full parameter set

    Returns:
        Fitness value (always >= 0)
    """
    return independent_expected_fitness(
        sigma, params.network, params.conflict,
    )


def critical_threshold(epsilon: float, n: float,
                       params: SimulationParameters) -> float:
    """
    Canonical maintenance threshold on the regional sigma axis; see
    signaling_core.critical_threshold for the site-axis value.

    Args:
        epsilon: Ecotone advantage
        n: Expected aggregation size
        params: Full parameter set

    Returns:
        Critical threshold sigma* in [0, 1].
    """
    result = mls_critical_threshold(
        epsilon=epsilon,
        n_agg=int(n),
        sig_params=params.signaling,
        net_params=params.network,
        conf_params=params.conflict,
        agg_params=params.aggregation,
    )
    return result['sigma_star']


# ── Convenience function ─────────────────────────────────────────────

def default_parameters(sigma: float = 0.5, epsilon: float = 0.35,
                       seed: int = 42) -> SimulationParameters:
    """Create parameter set with specified phase space position."""
    params = SimulationParameters(seed=seed)
    params.sigma = sigma
    params.epsilon = epsilon
    return params
