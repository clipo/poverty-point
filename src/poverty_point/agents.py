"""
Agent definitions for the Poverty Point ABM.

Agents:
- Band: Mobile hunter-gatherer group with quality-based signaling
- AggregationSite: Location where bands gather, with monument depreciation
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
import numpy as np

from .parameters import SimulationParameters, W_aggregator, W_independent
from .signaling_core import (
    AggregationParams,
    equilibrium_investment,
    exotic_signaling_cost,
    exotic_signal_value,
    monument_stock_step,
)


class Strategy(Enum):
    """Band strategy for aggregation."""
    AGGREGATOR = "aggregator"      # Participates in aggregation
    INDEPENDENT = "independent"    # Remains dispersed


# ── Archaeological exotic-goods sources ──────────────────────────────────
# Straight-line distances (km) from Poverty Point. Gibson 1999:59 gives 260
# to the Ouachita Mountains, 650 to the Ozark Rim galena quarries and 600 to
# the closest soapstone. Crystal quartz and copper are approximate. Until
# 2026-12-15 novaculite, galena and steatite were 250, 800 and 900, which no
# held source supports (Codex audit 2026-12-15, F6).
EXOTIC_SOURCES: Dict[str, float] = {
    'novaculite':    260.0,   # Ouachita Mountains, AR
    'crystal_quartz': 300.0,  # Arkansas
    'galena':        650.0,   # Missouri / Illinois
    'steatite':      600.0,   # Appalachian region
    'copper':       1600.0,   # Great Lakes
}


# Upper bound on a band's stored resources. Supplemental section S1.2
# defines resources as normalized to 0-1; this is that bound.
STORAGE_CAP: float = 1.0


def density_dependence(size: float, carrying_capacity: float) -> float:
    """Logistic density term ``1 - size/K``.

    Scales the surplus of the per-capita birth rate above replacement, so a
    band at capacity recruits only enough to replace its dead and a band
    well below capacity recruits at close to its unconstrained rate. The
    term is negative above capacity, which is what gives an overshooting
    band a restoring force rather than a driftless random walk; the birth
    rate it produces is floored at zero in ``Band.reproduce``. Returns 0
    for a non-positive capacity.
    """
    if carrying_capacity <= 0:
        return 0.0
    return 1.0 - size / carrying_capacity


def initial_quality(size: int, resources: float,
                    q_min: float = 0.2, q_max: float = 2.0) -> float:
    """Productive capacity a band is initialized with.

    q = 0.04 * size * (0.5 + resources), clipped to [q_min, q_max].

    This is the initialization rule of supplemental section S1.2: capacity
    is drawn from band size and resources and bounded to [0.2, 2.0]. It is
    held fixed for the life of a run, matching the general framework, which
    also holds q fixed. ``Band.update_quality`` recomputes capacity from
    current size, resources and network degree and is used only by the
    core simulation class.
    """
    return float(np.clip(0.04 * size * (0.5 + resources), q_min, q_max))


@dataclass
class Band:
    """
    A mobile hunter-gatherer band.

    Bands are the primary decision-making units. They choose whether
    to aggregate at the central site or remain independent. Investment
    in monuments follows the signaling equilibrium x*(q) from the MLS
    framework, where q is band productive capacity.
    """
    band_id: int
    size: int                               # Number of individuals
    home_location: Tuple[float, float]      # Base foraging location
    strategy: Strategy                       # Current strategy

    # Band quality (productive capacity for signaling)
    quality: float = 1.0                    # q in [q_min, q_max]

    # Network state
    network_degree_value: float = 0.3       # Current effective k
    seasonal_k: float = 0.3                 # After seasonal averaging

    # Cached equilibrium lambda for this band's decisions
    effective_lambda: float = 0.0

    # Resource state
    resources: float = 0.5                  # Current resource holdings (>= 0)

    # Signaling state
    prestige: float = 0.0                   # Accumulated prestige
    monument_contributions: float = 0.0     # Total monument investment
    exotic_goods: Dict[str, int] = field(default_factory=lambda: {
        k: 0 for k in EXOTIC_SOURCES
    })

    # Social network (band_id -> obligation strength)
    obligations: Dict[int, float] = field(default_factory=dict)

    # History tracking
    aggregation_history: List[bool] = field(default_factory=list)
    fitness_history: List[float] = field(default_factory=list)
    strategy_history: List[Strategy] = field(default_factory=list)

    @property
    def total_exotic_count(self) -> int:
        """Total number of exotic items across all material types."""
        return sum(self.exotic_goods.values())

    def update_quality(self, q_min: float = 0.2, q_max: float = 2.0) -> None:
        """Update band productive capacity based on current state.

        q = base_scale * size * (0.5 + resources) * (1 + 0.1 * k)

        Quality reflects the band's ability to mobilize labor for
        construction and procurement. It depends on band size,
        resource surplus, and network connections.
        """
        base_scale = 0.04
        raw_q = base_scale * self.size * (0.5 + self.resources) * (
            1.0 + 0.1 * self.seasonal_k
        )
        self.quality = float(np.clip(raw_q, q_min, q_max))

    def decide_strategy(self,
                        expected_n: float,
                        sigma: float,
                        epsilon: float,
                        params: SimulationParameters,
                        rng: np.random.Generator,
                        M_g: float = 0.0,
                        destination: Optional[Tuple[float, float]] = None,
                        phi: float = 1.0) -> Strategy:
        """
        Decide whether to aggregate from the canonical fitness comparison.

        Payoff-biased choice (logit on W_agg - W_ind, temperature tau = 0.1)
        with a small memory adjustment. M_g is the gathering site's realized
        effective stock.

        ``destination`` is the gathering site the travel cost is charged
        against. It defaults to the region centre, where the core
        simulation class places its site. The integrated class passes the
        aggregation site's own location, so the distance the decision
        charges is the distance the resource ledger deducts against.
        """
        if destination is None:
            destination = (params.environment.region_size / 2,
                           params.environment.region_size / 2)
        travel_dist = self.calculate_travel_distance(destination)
        E_W_agg = W_aggregator(
            sigma, epsilon, expected_n, params,
            travel_distance=travel_dist,
            M_g=M_g,
            phi=phi,
        )
        E_W_ind = W_independent(sigma, params)

        # Base fitness difference
        fitness_diff = E_W_agg - E_W_ind

        # Memory effect: recent experience influences decision
        adj = params.memory_adjustment
        if adj != 0.0 and len(self.fitness_history) >= 5:
            recent_fitness = np.mean(self.fitness_history[-5:])
            long_term_fitness = np.mean(self.fitness_history)

            if self.aggregation_history[-1]:
                if recent_fitness > long_term_fitness:
                    fitness_diff += adj
                else:
                    fitness_diff -= adj
            else:
                if recent_fitness > long_term_fitness:
                    fitness_diff -= adj
                else:
                    fitness_diff += adj

        # Probabilistic choice (sigmoid with temperature)
        x = np.clip(fitness_diff / params.decision_temperature, -700.0, 700.0)
        p_aggregate = 1.0 / (1.0 + np.exp(-x))

        if rng.random() < p_aggregate:
            return Strategy.AGGREGATOR
        else:
            return Strategy.INDEPENDENT

    def calculate_travel_distance(self,
                                  destination: Tuple[float, float]) -> float:
        """Euclidean distance to destination in km."""
        dx = destination[0] - self.home_location[0]
        dy = destination[1] - self.home_location[1]
        return float(np.sqrt(dx**2 + dy**2))

    def calculate_travel_cost(self,
                              destination: Tuple[float, float],
                              cost_per_km: float = AggregationParams.C_travel_per_km
                              ) -> float:
        """
        Calculate travel cost to a destination.

        The default is the analytical travel coefficient
        ``AggregationParams.C_travel_per_km``, so the resource ledger
        charges the rate the strategy comparison prices. The simulation
        classes pass the parameter explicitly in any case. The method
        default was previously 0.0005 while the analytical functions
        charged 0.0004, a 25% discrepancy that reached every reported run
        (audit finding C17).

        Args:
            destination: (x, y) coordinates
            cost_per_km: Resource cost per km traveled

        Returns:
            Travel cost as fraction of resources
        """
        return self.calculate_travel_distance(destination) * cost_per_km

    def invest_in_monument(self,
                           lam: float,
                           q_min: float,
                           rng: np.random.Generator) -> float:
        """
        Invest in monument construction at signaling equilibrium level.

        Uses x*(q) = sqrt(lam * (q^2 - q_min^2)) with stochastic noise.

        Args:
            lam: Within-group reward lambda_W (derived from the labor anchor; only lambda_W prices the schedule)
            q_min: Minimum population quality
            rng: Random number generator

        Returns:
            Amount invested
        """
        if self.resources < 0.3 or lam <= 0:
            return 0.0

        # Equilibrium investment from signaling game
        x_star = float(equilibrium_investment(self.quality, q_min, lam))

        # Stochastic variation (0.7 to 1.3 of equilibrium)
        noise = 0.7 + 0.6 * rng.random()
        investment = x_star * noise

        # Cannot invest more than available resources allow
        max_investment = self.resources * self.size * 0.5
        investment = min(investment, max_investment)

        # Update state
        self.monument_contributions += investment
        self.prestige += investment * 0.1

        return investment

    def acquire_exotic(self,
                       rng: np.random.Generator,
                       rho_exotic: float = 0.70) -> bool:
        """
        Attempt to acquire an exotic good using MLS signal cost/value.

        Probability weighted by signal value vs cost: more distant
        materials are costlier but carry higher signal value.
        """
        if self.resources < 0.2:
            return False

        acquired_any = False
        base_prob = 0.25 * (1 + self.prestige / (1 + self.prestige))

        for material, distance in EXOTIC_SOURCES.items():
            cost = exotic_signaling_cost(distance)
            value = exotic_signal_value(distance, rho_exotic)

            if self.resources < cost + 0.1:
                continue

            # Probability based on value/cost ratio with distance decay
            p = base_prob * np.exp(-distance / 500.0) * min(value / (cost + 0.01), 2.0)
            p = min(p, 0.5)

            if rng.random() < p:
                self.exotic_goods[material] += 1
                self.resources -= cost
                self.prestige += value * 0.2
                acquired_any = True
                break

        return acquired_any

    def apply_storage_decay(self) -> None:
        """Hold band resources inside the documented [0, 1] range.

        Supplemental section S1.2 defines resources as normalized to 0-1.
        The previous rule kept only 95% of the excess above 1.0 each year,
        which is not a cap: harvest ran ahead of that decay, so resources
        drifted to a median of 9.7 and a maximum of 35 over a 200-year run.
        Because the per-capita birth rate carries a factor of (0.5 + R),
        that drift silently multiplied recruitment about sevenfold and left
        the demographic equilibrium resting on a quantity the ODD says is
        bounded (remediation ruling R13).

        Surplus above the cap is a genuine loss: a mobile band cannot carry
        or store an unlimited surplus between seasons.
        """
        self.resources = float(np.clip(self.resources, 0.0, STORAGE_CAP))

    def form_obligation(self,
                        partner_id: int,
                        strength: float = 0.1) -> None:
        """Form or strengthen reciprocal obligation with another band."""
        if partner_id in self.obligations:
            self.obligations[partner_id] += strength
        else:
            self.obligations[partner_id] = strength
        self.obligations[partner_id] = min(1.0, self.obligations[partner_id])

    def call_obligation(self,
                        partner_id: int,
                        need: float) -> float:
        """Call on an obligation for help during shortfall."""
        if partner_id not in self.obligations:
            return 0.0

        help_received = min(need, self.obligations[partner_id] * 0.5)
        self.obligations[partner_id] *= 0.7

        if self.obligations[partner_id] < 0.05:
            del self.obligations[partner_id]

        return help_received

    def reproduce(self,
                  fitness: float,
                  birth_rate: float,
                  death_rate: float,
                  rng: np.random.Generator,
                  carrying_capacity: float = 25.0) -> None:
        """Update band size by one year of births and deaths.

        The unconstrained per-capita birth rate is weighted by realized
        fitness and resources, ``b_max = b * W * (0.5 + R)``. Density
        dependence then acts on the surplus above replacement,

            b_eff = max(0, d + (b_max - d) * (1 - size/K))

        so expected net growth is ``size * (b_max - d) * (1 - size/K)``,
        the discrete logistic with intrinsic rate ``b_max - d``. Births
        balance deaths exactly at ``size = K``, which makes K the
        equilibrium band size rather than a recruitment-shutoff point, and
        the term is negative above K so an overshooting band is pulled
        back rather than left to wander.
        Deaths are drawn at the baseline per-capita rate throughout, so
        Table S2's sourced rates set the intrinsic growth rate and K sets
        where it goes to zero. A band already below replacement
        (``b_max <= d``) is shrinking on its own and takes no density term.

        Shortfall mortality is applied separately and is not part of this
        balance, so a run's realized mean band size sits somewhat below K.

        Without the density term band size has no interior equilibrium and
        the size bounds of ``PopulationParameters`` act as attractors
        rather than as safety limits: runs end pinned at 5 or at 50
        (remediation ruling R8).
        """
        b_max = birth_rate * fitness * (0.5 + self.resources)
        if b_max > death_rate:
            effective_birth_rate = death_rate + (b_max - death_rate) * (
                density_dependence(self.size, carrying_capacity)
            )
        else:
            effective_birth_rate = b_max
        births = rng.binomial(self.size, min(max(effective_birth_rate, 0.0), 0.99))
        deaths = rng.binomial(self.size, death_rate)
        self.size = max(1, self.size + births - deaths)

    def suffer_shortfall(self,
                         vulnerability: float,
                         sigma: float,
                         rng: np.random.Generator,
                         mortality_scale: float = 1.0) -> int:
        """
        Suffer mortality during an environmental shortfall.

        The per-event mortality fraction is

            mu = scale * (1 - exp(-alpha(k) * sigma))

        where the vulnerability alpha(k) = 1/(1 + gamma*k) is derived from
        network degree, so a well connected aggregator loses a smaller
        fraction than an independent at the baseline degree.

        The scale is a separate parameter because the unscaled bracket
        1 - exp(-alpha(k) sigma) is an exponential-hazard form of the
        analytical vulnerability 1 - S = alpha(k) sigma (it equals that
        loss to first order in alpha sigma, and is smaller at finite
        values: 0.41 against 0.48 at the Poverty Point aggregator
        parameters). Either is a per-period fitness quantity rather than
        a literal fraction of a band killed by one event; read literally
        the bracket removes about 41% of an aggregating band and 47% of an
        independent band per shortfall year, which no source supports.
        The scale sets the expected per-capita annual shortfall mortality
        instead; see ``PopulationParameters.shortfall_mortality_scale``
        for the anchor and the value. Note that the bracket is not the
        survival factor S itself, as this docstring said until
        2026-09-10 (external audit finding 17).
        """
        mortality_rate = mortality_scale * (
            1.0 - np.exp(-vulnerability * sigma)
        )
        mortality_rate = float(np.clip(mortality_rate, 0.0, 0.99))
        deaths = rng.binomial(self.size, mortality_rate)
        self.size = max(1, self.size - deaths)
        return deaths


@dataclass
class AggregationSite:
    """
    A location where bands aggregate seasonally.

    Tracks monument stock with depreciation: M_g(t+1) = (1-delta)*M_g(t) + I_g(t).
    """
    site_id: int
    name: str
    location: Tuple[float, float]
    ecotone_advantage: float          # epsilon for this location

    # Infrastructure (cumulative and depreciated)
    monument_level: float = 0.0       # Cumulative total investment
    effective_M_g: float = 0.0        # Depreciated monument stock (signal value)
    annual_investment_flow: float = 0.0  # I_g this year
    monument_history: List[float] = field(default_factory=lambda: [0.0])

    # Current aggregation state
    attending_bands: List[int] = field(default_factory=list)
    current_population: int = 0

    # Exotic goods
    total_exotics: int = 0
    exotic_sources: Dict[str, int] = field(default_factory=dict)

    def depreciate_monument(self, delta: float) -> None:
        """Apply annual monument depreciation and add new investment.

        M_g(t+1) = (1 - delta) * M_g(t) + I_g(t)
        """
        self.effective_M_g = monument_stock_step(
            self.effective_M_g, self.annual_investment_flow, delta
        )
        self.annual_investment_flow = 0.0

    def add_attending_band(self, band: Band) -> None:
        """Record a band attending this aggregation."""
        if band.band_id not in self.attending_bands:
            self.attending_bands.append(band.band_id)
            self.current_population += band.size
            self.total_exotics += band.total_exotic_count

    def record_construction(self, investment: float) -> None:
        """Record monument construction for this year."""
        self.monument_level += investment
        self.annual_investment_flow += investment
        self.monument_history.append(self.monument_level)

    def reset_annual_state(self) -> None:
        """Reset attendance for new year."""
        self.attending_bands = []
        self.current_population = 0

    @property
    def n_attending(self) -> int:
        """Number of bands currently attending."""
        return len(self.attending_bands)


def create_bands(n_bands: int,
                 initial_size: int,
                 region_size: float,
                 rng: np.random.Generator,
                 q_min: float = 0.2,
                 q_max: float = 2.0) -> List[Band]:
    """
    Create initial population of bands with quality distribution.

    Bands are distributed across the region with random initial strategies
    and quality values proportional to band size.
    """
    bands = []
    strategy_probs = [0.4, 0.6]  # [AGGREGATOR, INDEPENDENT]

    for i in range(n_bands):
        x = rng.uniform(0, region_size)
        y = rng.uniform(0, region_size)

        strategy = (Strategy.AGGREGATOR if rng.random() < strategy_probs[0]
                    else Strategy.INDEPENDENT)

        size = initial_size + rng.integers(-5, 6)
        resources = 0.4 + 0.2 * rng.random()

        quality = initial_quality(size, resources, q_min, q_max)

        band = Band(
            band_id=i,
            size=size,
            home_location=(x, y),
            strategy=strategy,
            quality=quality,
            resources=resources,
        )
        bands.append(band)

    return bands


def create_aggregation_site(location: Tuple[float, float],
                            epsilon: float,
                            name: str = "Poverty Point") -> AggregationSite:
    """Create the main aggregation site."""
    return AggregationSite(
        site_id=0,
        name=name,
        location=location,
        ecotone_advantage=epsilon
    )
