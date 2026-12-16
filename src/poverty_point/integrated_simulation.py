"""
Integrated Simulation for Poverty Point ABM.

This module connects:
- environment.py: Multi-zone ecology with seasonal cycles
- core_simulation.py: Theoretical framework and agent decisions
- parameters.py: Calibrated parameter values
- agents.py: Band and AggregationSite agents

The result is a simulation where environmental conditions drive
aggregation decisions through actual productivity variations rather
than abstract σ parameters.
"""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
from enum import Enum

from .environment import Environment, EnvironmentConfig, ResourceZone
from .parameters import (
    SimulationParameters, default_parameters,
    W_aggregator, W_independent, lambda_W,
    calculate_sigma_from_shortfall,
)
from .signaling_core import (
    equilibrium_state,
    seasonal_effective_degree,
    vulnerability_coefficient,
)
from .agents import Band, AggregationSite, Strategy, initial_quality
from .environmental_scenarios import ShortfallParams


@dataclass
class IntegratedState:
    """State snapshot for integrated simulation."""
    year: int
    month: int

    # Population
    total_population: int
    n_bands: int
    mean_band_size: float

    # Strategy
    n_aggregators: int
    n_independents: int
    strategy_dominance: float

    # Aggregation
    aggregation_size: int
    aggregation_population: int

    # Investment
    monument_level: float
    annual_construction: float
    total_exotics: int

    # Environment (from actual model)
    mean_productivity: float
    productivity_by_zone: Dict[str, float]
    effective_sigma: float  # Derived from productivity variance
    ecotone_value: float    # Value at aggregation site

    # Shortfall
    in_shortfall: bool
    shortfall_severity: float

    # Fitness
    mean_fitness_aggregators: float
    mean_fitness_independents: float

    # Obligation network (Phase 2 additions)
    mean_obligations_per_aggregator: float = 0.0
    mean_obligations_per_independent: float = 0.0
    mean_obligation_strength: float = 0.0
    network_edge_count: int = 0
    exotic_counts_by_material: Dict[str, int] = field(default_factory=dict)


@dataclass
class IntegratedResults:
    """Complete results from integrated simulation."""
    # Parameters
    seed: int
    duration_years: int

    # Time series
    yearly_states: List[IntegratedState] = field(default_factory=list)
    monthly_states: List[IntegratedState] = field(default_factory=list)

    # Summary (post-burn-in)
    final_strategy_dominance: float = 0.0
    mean_aggregation_size: float = 0.0
    final_monument_level: float = 0.0
    total_exotics: int = 0
    mean_population: float = 0.0
    mean_effective_sigma: float = 0.0

    # Ecotone advantage actually used by the run (Ruling P2-10). Scripts
    # write ``epsilon_applied`` into their output JSON so the manifest can
    # assert the epsilon a result was produced at.
    epsilon_applied: float = 0.0
    environment_derived_epsilon: float = 0.0
    epsilon_source: str = "parameter"

    # Mean distance from a band's home range to the aggregation site, the
    # distance the strategy decision charges as travel cost (ruling R1).
    # Recorded alongside epsilon_applied so a result states both of the
    # parameters the analytical reference line must be evaluated at.
    mean_travel_distance_km: float = 0.0

    def compute_summary(self, burn_in: int = 100) -> None:
        """Compute summary statistics from time series."""
        analysis_states = [s for s in self.yearly_states if s.year >= burn_in]

        if not analysis_states:
            return

        self.final_strategy_dominance = np.mean([
            s.strategy_dominance for s in analysis_states
        ])
        self.mean_aggregation_size = np.mean([
            s.aggregation_size for s in analysis_states
        ])
        self.final_monument_level = analysis_states[-1].monument_level
        self.total_exotics = analysis_states[-1].total_exotics
        self.mean_population = np.mean([
            s.total_population for s in analysis_states
        ])
        self.mean_effective_sigma = np.mean([
            s.effective_sigma for s in analysis_states
        ])


class Season(Enum):
    """Season within annual cycle."""
    WINTER = "winter"       # Months 12, 1, 2 - Low activity
    SPRING = "spring"       # Months 3, 4, 5 - Resource flush
    SUMMER = "summer"       # Months 6, 7, 8 - Peak aggregation
    FALL = "fall"           # Months 9, 10, 11 - Dispersal, mast harvest


# Representative month of each season. The annual schedule runs each
# seasonal phase once, at the month named here. Productivity multipliers
# in environment.SEASONAL_PROFILES are constant within a season, so the
# choice of representative month inside a season does not change any
# harvest; it only fixes the value of ``self.month`` carried in state.
SEASON_MONTH: Dict[Season, int] = {
    Season.SPRING: 4,
    Season.SUMMER: 7,
    Season.FALL: 10,
    Season.WINTER: 1,
}


def month_to_season(month: int) -> Season:
    """Convert month to season."""
    if month in [12, 1, 2]:
        return Season.WINTER
    elif month in [3, 4, 5]:
        return Season.SPRING
    elif month in [6, 7, 8]:
        return Season.SUMMER
    else:
        return Season.FALL


class IntegratedSimulation:
    """
    Integrated simulation connecting environment and agent dynamics.

    Annual schedule
    ---------------
    ``step_year`` executes the following once, in order, per simulated
    year. Every process below therefore runs exactly once per year, which
    is the schedule the ODD of supplemental section S1.3 states.

    1. Environmental update: new correlated annual productivity shocks;
       the shortfall draw; propagation of an active shortfall into zone
       productivity; the realized-productivity record and the
       effective-sigma update.
    2. Spring dispersal (month 4): every band forages at home.
    3. Summer aggregation (month 7): one strategy decision per band; for
       each aggregator one travel-cost deduction, one monument-investment
       event, one exotic-acquisition attempt, and at most one new
       obligation tie.
    4. Network update: each band's seasonal effective degree is
       recomputed from its realized obligation ties.
    5. Fall dispersal (month 10): mast harvest.
    6. Winter (month 1): one fitness evaluation, one shortfall-mortality
       draw in a shortfall year, and one reproduction draw per band.

    Each phase is called at the representative month of its season
    (``SEASON_MONTH``). Productivity multipliers are constant within a
    season, so the representative month fixes the season, not a
    within-season position.

    Until the audit remediation of 2026-09-03 each phase was called once
    per month of its season, so every process above ran three times per
    simulated year against the ODD's once-per-year specification. The
    demographic rates of ``PopulationParameters`` were calibrated under
    that schedule and their realized per-year effect is now one third of
    what it was.

    Environmental σ is derived from actual productivity variance rather
    than being an input parameter.

    Ecotone advantage (ε) contract
    ------------------------------
    ``params.epsilon`` is authoritative. It is applied to
    ``self.aggregation_site.ecotone_advantage`` at construction and is the
    single value read by every downstream use: the strategy decision
    (``_run_summer_aggregation``), the aggregator fitness evaluation
    (``_run_winter_mortality``), and the analytical ``critical_threshold``
    comparison that scripts make against a run. The environment-derived
    value (``best_val / 3.0`` at the optimal site) is still computed and
    exposed as ``self.environment_derived_epsilon``, but it never overrides
    the parameter. Pass ``derive_epsilon_from_environment=True`` to opt in
    to the derived value instead.

    Before Ruling P2-10 the constructor silently used the environment-derived
    value (mean 0.49, SD 0.11 across seeds), so any script that did not
    assign ``aggregation_site.ecotone_advantage`` by hand ran at an epsilon
    unrelated to the one it reported.
    """

    def __init__(self,
                 params: Optional[SimulationParameters] = None,
                 env_config: Optional[EnvironmentConfig] = None,
                 shortfall_params: Optional[ShortfallParams] = None,
                 seed: int = 42,
                 signal_conditional_partners: bool = True,
                 derive_epsilon_from_environment: bool = False):
        """
        Initialize integrated simulation.

        Args:
            params: Simulation parameters (uses defaults if None)
            env_config: Environment configuration (uses defaults if None)
            shortfall_params: Shortfall generation parameters (uses defaults if None)
            seed: Random seed
            derive_epsilon_from_environment: If False (default), the
                aggregation site's ecotone advantage is ``params.epsilon``.
                If True, it is derived from the environment as
                ``min(1.0, best_val / 3.0)`` at the optimal site, which
                varies with the seed (mean 0.49, SD 0.11). The derived value
                is recorded either way as ``environment_derived_epsilon``;
                the value in force is ``epsilon_applied``.
            signal_conditional_partners: If True (default), partner formation
                depends on each band's monument and exotic display, and
                shortfall help is called in order of tie strength. This is
                the canonical model presented in the manuscript. If False,
                partner formation is signal-blind, with a uniform 30%
                probability per band per aggregation and help called from a
                random partner; this mode exists only as the ablation
                control described in section 4.3 and should not be used for
                reported results.
        """
        self.params = params or default_parameters(seed=seed)
        self.params.seed = seed
        self.signal_conditional_partners = signal_conditional_partners
        self.derive_epsilon_from_environment = derive_epsilon_from_environment

        # Set by _create_aggregation_site()
        self.environment_derived_epsilon: float = 0.0
        self.epsilon_applied: float = 0.0
        self.epsilon_source: str = ""

        # Shortfall parameters
        self.shortfall_params = shortfall_params or ShortfallParams()

        # Override environment config if provided
        if env_config:
            self.env_config = env_config
        else:
            self.env_config = EnvironmentConfig(
                region_size=self.params.environment.region_size,
                n_aquatic_patches=self.params.environment.n_aquatic_patches,
                n_terrestrial_patches=self.params.environment.n_terrestrial_patches,
                n_mast_patches=self.params.environment.n_mast_patches,
                n_ecotone_patches=self.params.environment.n_wetland_patches,
            )

        self.rng = np.random.default_rng(seed)

        # Initialize environment
        self.environment = Environment(self.env_config, seed=seed)

        # Initialize the aggregation site at the ecotone location, then the
        # bands around it. The site is placed first because band home
        # ranges are drawn relative to it (see _create_bands). Site
        # selection draws on the environment's own generator, so this
        # ordering does not disturb self.rng.
        self.aggregation_site = self._create_aggregation_site()
        self.bands = self._create_bands()

        # Mean distance from a band's home range to the aggregation site,
        # which is the distance the strategy decision charges as travel
        # cost. Recorded so every result states the travel distance it was
        # produced at (remediation ruling R1).
        self.mean_travel_distance_km = float(np.mean([
            band.calculate_travel_distance(self.aggregation_site.location)
            for band in self.bands
        ]))

        # State tracking
        self.year = 0
        self.month = 1
        self.annual_productivities: List[float] = []
        self.effective_sigma = 0.0
        self.last_expected_n = 5  # updated each summer aggregation; see _run_summer_aggregation

        # Shortfall tracking
        self.in_shortfall = False
        self.shortfall_severity = 0.0
        self.shortfall_remaining = 0  # Years remaining in current shortfall
        self.shortfall_zone: Optional[ResourceZone] = None  # Origin of the event

        # Results
        self.results = IntegratedResults(
            seed=seed,
            duration_years=self.params.duration,
            epsilon_applied=self.epsilon_applied,
            environment_derived_epsilon=self.environment_derived_epsilon,
            epsilon_source=self.epsilon_source,
            mean_travel_distance_km=self.mean_travel_distance_km,
        )

    def _create_bands(self) -> List[Band]:
        """Create the initial band population around the aggregation site.

        Home ranges are placed on a disc of radius
        ``params.environment.band_placement_radius`` centered on the
        aggregation site, inside the region extent. Radii follow the
        uniform-on-a-disc law r = R sqrt(u) but take u on a stratified grid
        rather than at random, so the realized mean distance is the
        analytic 2R/3 at every seed rather than 2R/3 plus a 5 km sampling
        error. Angles are random and the strata are shuffled, so band
        index carries no information about distance.

        The 100 km mean this produces at the default radius is the travel
        distance the analytical threshold is evaluated at. Bands were
        previously placed uniformly over the whole 500 km square, giving a
        mean of 192.7 km against a reference line computed at 100 km
        (remediation ruling R1).
        """
        bands = []
        n_bands = self.params.population.n_bands
        region_size = self.env_config.region_size
        radius = self.params.environment.band_placement_radius
        site_x, site_y = self.aggregation_site.location

        strata = (np.arange(n_bands) + 0.5) / n_bands
        self.rng.shuffle(strata)

        for i in range(n_bands):
            r = radius * float(np.sqrt(strata[i]))
            # Redraw the angle until the home range falls inside the region
            # extent. Rejecting on the angle rather than clipping the point
            # leaves the radial distribution, and so the mean distance,
            # exactly as drawn when the site sits near an edge.
            for _attempt in range(64):
                theta = float(self.rng.uniform(0.0, 2.0 * np.pi))
                x = site_x + r * np.cos(theta)
                y = site_y + r * np.sin(theta)
                if 0.0 <= x <= region_size and 0.0 <= y <= region_size:
                    break
            else:
                x = float(np.clip(x, 0.0, region_size))
                y = float(np.clip(y, 0.0, region_size))
            x, y = float(x), float(y)

            # Initial strategy based on parameters
            strategy = (Strategy.AGGREGATOR
                       if self.rng.random() < self.params.population.initial_aggregator_fraction
                       else Strategy.INDEPENDENT)

            size = int(self.params.population.initial_band_size
                       + self.rng.integers(-5, 6))
            resources = 0.4 + 0.2 * self.rng.random()

            band = Band(
                band_id=i,
                size=size,
                home_location=(x, y),
                strategy=strategy,
                resources=resources,
                # Productive capacity from band size and resources
                # (supplemental section S1.2), held fixed for the run.
                # Without this the dataclass default of 1.0 stood for
                # every band and the separating schedule x*(q) did no
                # separating work.
                quality=initial_quality(
                    size, resources,
                    self.params.signaling.q_min,
                    self.params.signaling.q_max,
                ),
            )
            bands.append(band)

        return bands

    def _create_aggregation_site(self) -> AggregationSite:
        """
        Create the aggregation site at the optimal ecotone location.

        The site's ecotone advantage (ε) comes from ``params.epsilon`` unless
        ``derive_epsilon_from_environment=True`` was passed to the
        constructor. The environment-derived value is computed in both cases
        and stored as ``self.environment_derived_epsilon`` for diagnostics;
        the value actually in force is ``self.epsilon_applied``.
        """
        # Find best location using environment model
        best_loc, best_val = self.environment.find_optimal_aggregation_site(
            n_candidates=200,
            access_radius=self.env_config.region_size * 0.1
        )

        # Environment-derived ecotone advantage, normalized to [0, 1] on the
        # expected range of site values. Diagnostic only by default: it
        # varies with the seed (mean 0.49, SD 0.11) and so cannot stand in
        # for a controlled epsilon.
        self.environment_derived_epsilon = float(min(1.0, best_val / 3.0))

        if self.derive_epsilon_from_environment:
            ecotone_advantage = self.environment_derived_epsilon
            self.epsilon_source = "environment"
        else:
            ecotone_advantage = float(self.params.epsilon)
            self.epsilon_source = "parameter"

        self.epsilon_applied = ecotone_advantage

        return AggregationSite(
            site_id=0,
            name="Poverty Point",
            location=best_loc,
            ecotone_advantage=ecotone_advantage
        )

    def _set_month(self, month: int) -> None:
        """Move the simulation and the environment to a month."""
        self.month = month
        self.environment.month = month

    def _calculate_effective_sigma(self) -> float:
        """
        Calculate effective environmental uncertainty (sigma).

        Uses the canonical formula from parameters.py:
            sigma = magnitude * sqrt(20 / frequency)

        Calibrated values:
        - Poverty Point (interval=10, magnitude=0.45) -> sigma ~ 0.636
        - High uncertainty (interval=6, magnitude=0.60) -> sigma ~ 0.95 (clipped)
        - Low uncertainty (interval=18, magnitude=0.30) -> sigma ~ 0.316
        """
        magnitude = self.shortfall_params.magnitude_mean
        frequency = self.shortfall_params.mean_interval

        # sigma depends on shortfall recurrence and magnitude alone, as the
        # supplement defines it. Until 2026-11-17 a term 0.2 * (CV - 0.15),
        # computed from the last ten annual productivities, was added here
        # (Codex audit 2026-11-16, finding F2). The bounds keep sigma inside
        # the domain on which the survival factor is a probability.
        sigma = calculate_sigma_from_shortfall(frequency, magnitude)

        return float(np.clip(sigma, 0.05, 0.95))

    def _evaluate_shortfall(self) -> Tuple[bool, float]:
        """
        Evaluate whether the current year is a shortfall year.

        Uses shortfall_params to determine frequency and magnitude. A new
        event also draws the zone it originates in, which is held for the
        event's duration and read by ``_propagate_shortfall``.

        Returns:
            (is_shortfall, severity)
        """
        # Check for continuing shortfall
        if self.shortfall_remaining > 0:
            self.shortfall_remaining -= 1
            return True, self.shortfall_severity

        # Determine if new shortfall starts (stochastic)
        # Probability = 1 / mean_interval
        p_shortfall = 1.0 / self.shortfall_params.mean_interval

        if self.rng.random() < p_shortfall:
            # Generate shortfall magnitude
            magnitude = self.shortfall_params.magnitude_mean + \
                       self.rng.normal(0, self.shortfall_params.magnitude_std)
            magnitude = float(np.clip(magnitude, 0.1, 0.9))

            # Duration scales with magnitude
            duration = max(1, int(1 + magnitude * self.shortfall_params.duration_scale))
            self.shortfall_remaining = duration - 1  # This year counts

            # The zone the event originates in. Drawn uniformly over the
            # four zones; the origin fixes which other zones share the
            # event through the correlation structure (see
            # Environment.apply_shortfall).
            zones = list(ResourceZone)
            self.shortfall_zone = zones[int(self.rng.integers(len(zones)))]

            return True, magnitude

        self.shortfall_zone = None
        return False, 0.0

    def _propagate_shortfall(self) -> None:
        """Write the current shortfall state into zone productivity.

        Supplemental section S1.3 step 1 has the shortfall draw propagate
        through zone productivities. Before the 2026-09-03 audit
        remediation nothing did so: the drawn magnitude set only the event
        duration, and band harvests, resources and the site's ecotone value
        were unaffected by shortfalls. The reduction is proportional to the
        drawn magnitude and follows the zone correlation structure, so a
        location with access to several zones loses less than a location
        confined to the zone the event originates in.
        """
        if self.in_shortfall and self.shortfall_zone is not None:
            self.environment.apply_shortfall(
                self.shortfall_zone, self.shortfall_severity
            )
        else:
            self.environment.clear_shortfall()

    def _record_annual_productivity(self) -> None:
        """Append this year's mean zone productivity to the history.

        Called after the shortfall has been propagated, so the series the
        effective-sigma coefficient of variation is computed from reflects
        realized shortfalls.
        """
        mean_prod = 0.0
        n_zones = 0
        for zone in ResourceZone:
            zone_prod = self.environment.get_zone_productivity(zone)
            if zone_prod > 0:
                mean_prod += zone_prod
                n_zones += 1

        if n_zones > 0:
            mean_prod /= n_zones

        self.annual_productivities.append(float(mean_prod))

    def _run_spring_dispersal(self) -> None:
        """
        Spring dispersal: Bands forage independently.
        Resource acquisition based on actual zone productivity.
        """
        for band in self.bands:
            # Get productivity near band's home location
            location_value = self.environment.get_location_value(
                band.home_location,
                access_radius=50.0
            )
            base_harvest = location_value['total'] * 0.3

            # Aggregators prepare for travel (reduced foraging)
            if band.strategy == Strategy.AGGREGATOR:
                harvest = base_harvest * (1 - self.params.aggregation.C_opportunity)
            else:
                harvest = base_harvest

            # Update resources
            consumption = band.size * 0.015
            band.resources += harvest - consumption
            band.apply_storage_decay()

    def prime_initial_attendance(self) -> int:
        """Start the run as if the initial aggregators attended last year.

        The strategy decision reads two things from the previous year: how
        many bands attended (``expected_n``) and, through it, the monument
        stock that attendance sustains. An unprimed run has no previous
        year, so the first decision uses the floor of five attendees
        whatever ``initial_aggregator_fraction`` is, and the starting
        fraction has no effect on the trajectory (Codex audit 2026-11-16,
        finding F10). This method registers the initial aggregators as last
        year's attendees and sets the site's stock to the steady-state stock
        for that attendance, so runs that start at different fractions make
        different first decisions. Obligation ties are not primed: they
        start empty and form from the first gathering.

        Call once, before the first step. Returns the primed attendance.
        """
        if self.year != 0 or self.aggregation_site.attending_bands:
            raise RuntimeError("prime_initial_attendance must be called once, before the run starts")
        ids = [b.band_id for b in self.bands if b.strategy == Strategy.AGGREGATOR]
        self.aggregation_site.attending_bands = list(ids)
        n0 = max(5, len(ids))
        eq = equilibrium_state(
            self._calculate_effective_sigma(),
            self.params.signaling,
            self.params.network,
            self.params.conflict,
            self.params.aggregation,
            n0,
        )
        self.aggregation_site.effective_M_g = float(eq['M_g'])
        return len(ids)

    def _run_summer_aggregation(self) -> None:
        """
        Summer aggregation season: Bands gather at Poverty Point.
        """
        # Calculate expected aggregation benefits from LAST year's attendance,
        # before the site's annual state (attending_bands) is reset. Computing
        # this after reset_annual_state() would pin expected_n at the floor of
        # 5 every year, since n_attending is a property over attending_bands
        # (see agents.py AggregationSite.n_attending), making the analytical
        # stock M_g(expected_n) insensitive to realized attendance.
        last_attendance = self.aggregation_site.n_attending
        expected_n = max(5, last_attendance)
        self.last_expected_n = expected_n

        # Reset aggregation site
        self.aggregation_site.reset_annual_state()

        # Get actual ecotone value at aggregation site
        site_value = self.environment.get_location_value(
            self.aggregation_site.location,
            access_radius=80.0  # Larger radius during aggregation
        )
        ecotone_benefit = site_value.get('diversity_bonus', 0.0)

        total_construction = 0.0

        # Compute equilibrium state for strategy decisions
        eq_decision = equilibrium_state(
            self.effective_sigma,
            self.params.signaling,
            self.params.network,
            self.params.conflict,
            self.params.aggregation,
            expected_n,
        )
        decision_M_g = eq_decision['M_g']
        decision_phi = (
            min(1.0, last_attendance / max(1, len(self.bands)))
            if self.params.partner_scarcity_in_decision else 1.0
        )

        # Pass 1: every band decides, travels, harvests, invests and
        # acquires. Partner formation waits for pass 2 so that it reads the
        # complete attending cohort. Until 2026-09-10 the tie draw sat inside
        # this loop and each band chose from the bands registered before it,
        # so every tie pointed from a higher band ID to a lower one and band
        # 0 never initiated a tie (external audit finding 3).
        attendees_this_year = []
        for band in self.bands:
            # Bands decide strategy based on current conditions
            band.strategy = band.decide_strategy(
                expected_n=expected_n,
                sigma=self.effective_sigma,
                epsilon=self.aggregation_site.ecotone_advantage,
                params=self.params,
                rng=self.rng,
                M_g=decision_M_g,
                destination=self.aggregation_site.location,
                phi=decision_phi,
            )
            band.strategy_history.append(band.strategy)

            if band.strategy == Strategy.AGGREGATOR:
                # Travel to the aggregation site, charged at the same
                # coefficient the strategy comparison prices
                # (AggregationParams.C_travel_per_km). The ledger used a
                # method default of 0.0005 against the analytical 0.0004
                # until the audit remediation of 2026-09-03.
                travel_cost = band.calculate_travel_cost(
                    self.aggregation_site.location,
                    cost_per_km=self.params.aggregation.C_travel_per_km,
                )
                # The deduction is capped at 30% of the band's resources, so
                # a distant band is not emptied by one journey. At the
                # 100 km mean distance the cap does not bind: 0.04 in
                # resource units against a cap of 0.3 times holdings.
                band.resources -= min(travel_cost, band.resources * 0.3)

                # Register attendance
                self.aggregation_site.add_attending_band(band)
                band.aggregation_history.append(True)

                # Benefit from ecotone resources during aggregation
                aggregation_harvest = site_value['total'] * 0.2
                band.resources += aggregation_harvest
                band.apply_storage_decay()

                # Monument investment (equilibrium signaling; lambda_W is
                # derived from the labor anchor and does not depend on the
                # gathering's realized stock, so no per-band lookup loop
                # is needed here)
                if band.resources > 0.3:
                    lam = lambda_W(self.params)
                    investment = band.invest_in_monument(
                        lam=lam,
                        q_min=self.params.signaling.q_min,
                        rng=self.rng,
                    )
                    total_construction += investment

                # Exotic acquisition
                band.acquire_exotic(rng=self.rng)
                attendees_this_year.append(band)

            else:
                # Independent: continue foraging at home
                band.aggregation_history.append(False)
                location_value = self.environment.get_location_value(
                    band.home_location, access_radius=50.0
                )
                harvest = location_value['total'] * 0.25
                band.resources += harvest
                band.apply_storage_decay()

        # Pass 2: partner formation over the complete cohort.
        self._form_summer_obligations(attendees_this_year)

        # Record construction
        self.aggregation_site.record_construction(total_construction)

    def _form_summer_obligations(self, attendees) -> None:
        """Form obligation ties among this year's attending bands.

        Runs after every band has attended, invested and acquired, so each
        band draws its partner from the whole co-attending cohort and the
        display normalization is over that cohort (supplemental S1.3 and
        S1.6: bands act synchronously within a phase; the partner is drawn
        from co-attending bands with weights 0.5 + d_j / max_k d_k).

        Signal-conditional rule: tie probability 0.20 + 0.20 x own
        normalized display (display = monument contributions plus exotic
        count, normalized by the cohort maximum), partner weighted by
        0.5 + partner's normalized display. Signal-blind control: uniform
        0.30 tie probability, partner uniform over co-attendees.
        """
        attending = list(self.aggregation_site.attending_bands)
        if len(attending) <= 1 or not attendees:
            return

        norm_display = {}
        if self.signal_conditional_partners:
            displays = {}
            for b_id in attending:
                b = self.bands[b_id]
                displays[b_id] = (
                    b.monument_contributions + float(b.total_exotic_count)
                )
            d_max = max(displays.values()) if displays else 0.0
            if d_max > 0:
                norm_display = {k: v / d_max for k, v in displays.items()}
            else:
                norm_display = {k: 0.0 for k in displays}

        for band in attendees:
            potential_partners = [
                b_id for b_id in attending if b_id != band.band_id
            ]
            if not potential_partners:
                continue
            if self.signal_conditional_partners:
                own_signal = norm_display.get(band.band_id, 0.0)
                tie_prob = 0.20 + 0.20 * own_signal
                if self.rng.random() < tie_prob:
                    weights = np.array([
                        0.5 + norm_display.get(p_id, 0.0)
                        for p_id in potential_partners
                    ], dtype=float)
                    weights /= weights.sum()
                    partner_id = int(self.rng.choice(
                        potential_partners, p=weights
                    ))
                    band.form_obligation(partner_id)
            else:
                if self.rng.random() < 0.3:
                    partner_id = int(self.rng.choice(potential_partners))
                    band.form_obligation(partner_id)

    def _update_network_degrees(self) -> None:
        """Recompute each band's network degree from its realized ties.

        A band's aggregation-season degree is the number of directed
        obligation ties it holds, floored at the baseline degree k_0 and
        capped at k_max. The annual effective degree then applies the
        seasonal average of supplemental section S1.6,

            k_eff = f_agg k_agg + (1 - f_agg)[k_0 + (k_agg - k_0)(1 - delta_net)]

        so ties formed at the gathering decay through the dispersed part of
        the year. Independents form no ties and hold k_0.

        This is what carries network buffering into the shortfall-mortality
        channel: ``_run_winter_mortality`` reads ``band.seasonal_k`` for
        aggregators and k_0 for independents. Before the 2026-09-03 audit
        remediation nothing in this class wrote ``seasonal_k``, so it stayed
        at its initial 0.3 = k_0 and both strategies took the same
        vulnerability coefficient.
        """
        net = self.params.network
        agg = self.params.aggregation

        for band in self.bands:
            attended = bool(band.aggregation_history and band.aggregation_history[-1])
            if attended:
                k_agg = float(np.clip(len(band.obligations), net.k_0, net.k_max))
                band.network_degree_value = k_agg
                band.seasonal_k = seasonal_effective_degree(
                    k_agg, net.k_0, agg.delta_net, agg.f_agg
                )
            else:
                band.network_degree_value = net.k_0
                band.seasonal_k = net.k_0

    def _run_fall_dispersal(self) -> None:
        """
        Fall dispersal: Mast harvest, final foraging before winter.
        """
        for band in self.bands:
            # Mast zone productivity peaks in fall
            location_value = self.environment.get_location_value(
                band.home_location,
                access_radius=60.0
            )

            # Extra benefit if mast is accessible
            mast_bonus = location_value.get('mast', 0.0) * 0.5
            harvest = location_value['total'] * 0.2 + mast_bonus

            # Consumption and storage for winter
            consumption = band.size * 0.012
            band.resources += harvest - consumption
            band.apply_storage_decay()

    def _run_winter_mortality(self) -> None:
        """
        Winter: Mortality and reproduction based on fitness.
        """
        for band in self.bands:
            # Calculate realized fitness
            if band.aggregation_history and band.aggregation_history[-1]:
                # Network-density coupling to epsilon under signal-conditional
                # mode: an aggregator's effective ecotone parameter is
                # augmented by the fraction of potential obligation ties
                # that have been realized. This implements the framework's
                # prediction that a dense, signal-conditional obligation
                # network at the gathering site reduces sigma_eff for
                # aggregators there beyond ecotone access alone.
                #
                #   epsilon_eff = epsilon + (1 - epsilon) * beta * rho
                #
                # where rho = obligation_count / (n_attending - 1) is the
                # band's realized network density and beta = 0.5 is the
                # coupling strength between network density and the local
                # buffer. Capped at 0.95 to prevent sigma_eff -> 0.
                eps = self.aggregation_site.ecotone_advantage
                if self.signal_conditional_partners:
                    n_attending = max(2, self.aggregation_site.n_attending)
                    rho = len(band.obligations) / float(n_attending - 1)
                    rho = min(1.0, rho)
                    beta_net = 0.5
                    eps = eps + (1.0 - eps) * beta_net * rho
                    eps = min(0.95, eps)
                scarcity_in_fitness = self.params.partner_scarcity_in_fitness
                if scarcity_in_fitness is None:
                    scarcity_in_fitness = self.params.partner_scarcity_in_decision
                phi_now = (
                    min(1.0, self.aggregation_site.n_attending / max(1, len(self.bands)))
                    if scarcity_in_fitness else 1.0
                )
                fitness = W_aggregator(
                    self.effective_sigma,
                    eps,
                    self.aggregation_site.n_attending,
                    self.params,
                    phi=phi_now,
                )
            else:
                fitness = W_independent(self.effective_sigma, self.params)

            band.fitness_history.append(fitness)

            # Shortfall mortality (vulnerability derived from network degree)
            if self.in_shortfall:
                gamma = self.params.network.gamma
                if band.strategy == Strategy.AGGREGATOR:
                    vuln = vulnerability_coefficient(band.seasonal_k, gamma)
                    # Aggregators can call obligations during shortfall.
                    if band.obligations:
                        if self.signal_conditional_partners:
                            # Tie-strength-weighted help: call obligations in
                            # order of strength (strongest first) until need
                            # is met or obligations exhausted. This closes
                            # the loop with signal-conditional partner
                            # formation: bands that signaled hard, attracted
                            # strong ties, and so receive more reliable help
                            # during shortfalls. The same total need (0.15)
                            # is preserved so blind/conditional modes have
                            # comparable resource budgets.
                            partners_sorted = sorted(
                                band.obligations.items(),
                                key=lambda x: x[1],
                                reverse=True,
                            )
                            remaining = 0.15
                            for partner_id, _strength in partners_sorted:
                                if remaining <= 0.001:
                                    break
                                help_received = band.call_obligation(
                                    partner_id, need=remaining,
                                )
                                band.resources += help_received
                                remaining -= help_received
                        else:
                            # Signal-blind (prior behavior): one random call.
                            partner_id = self.rng.choice(
                                list(band.obligations.keys())
                            )
                            help_received = band.call_obligation(
                                partner_id, need=0.15,
                            )
                            band.resources += help_received
                else:
                    vuln = vulnerability_coefficient(self.params.network.k_0, gamma)

                band.suffer_shortfall(
                    vuln,
                    self.effective_sigma,
                    self.rng,
                    mortality_scale=(
                        self.params.population.shortfall_mortality_scale),
                )

            # Hold resources inside [0, 1] before the demographic draw
            # reads them (ruling R13); the birth rate carries a factor of
            # (0.5 + R), so an unbounded R silently inflates recruitment.
            band.apply_storage_decay()

            # Reproduction
            band.reproduce(
                fitness=fitness,
                birth_rate=self.params.population.birth_rate,
                death_rate=self.params.population.death_rate,
                rng=self.rng,
                carrying_capacity=self.params.population.carrying_capacity,
            )

            # Storage decay on excess resources
            band.apply_storage_decay()

            # Band size constraints
            if band.size < self.params.population.min_band_size:
                band.size = self.params.population.min_band_size
            elif band.size > self.params.population.max_band_size:
                band.size = self.params.population.max_band_size

    def _record_state(self, annual: bool = False) -> IntegratedState:
        """Record current simulation state."""
        # Count strategies
        n_agg = sum(1 for b in self.bands if b.strategy == Strategy.AGGREGATOR)
        n_ind = len(self.bands) - n_agg
        n_total = len(self.bands)

        dominance = (n_agg - n_ind) / n_total if n_total > 0 else 0.0

        # Productivity by zone
        prod_by_zone = {}
        for zone in ResourceZone:
            prod_by_zone[zone.value] = self.environment.get_zone_productivity(zone)

        # Fitness by strategy
        agg_fitness = [b.fitness_history[-1] for b in self.bands
                       if b.strategy == Strategy.AGGREGATOR and b.fitness_history]
        ind_fitness = [b.fitness_history[-1] for b in self.bands
                       if b.strategy == Strategy.INDEPENDENT and b.fitness_history]

        # Ecotone value
        site_value = self.environment.get_location_value(
            self.aggregation_site.location,
            access_radius=50.0
        )

        # Obligation network metrics
        agg_bands = [b for b in self.bands if b.strategy == Strategy.AGGREGATOR]
        ind_bands = [b for b in self.bands if b.strategy == Strategy.INDEPENDENT]

        agg_obligations = [len(b.obligations) for b in agg_bands] if agg_bands else [0]
        ind_obligations = [len(b.obligations) for b in ind_bands] if ind_bands else [0]

        all_strengths = []
        total_edges = 0
        for b in self.bands:
            total_edges += len(b.obligations)
            all_strengths.extend(b.obligations.values())

        # Exotic counts by material
        exotic_totals: Dict[str, int] = {}
        for b in self.bands:
            for material, count in b.exotic_goods.items():
                exotic_totals[material] = exotic_totals.get(material, 0) + count

        state = IntegratedState(
            year=self.year,
            month=self.month,
            total_population=sum(b.size for b in self.bands),
            n_bands=len(self.bands),
            mean_band_size=np.mean([b.size for b in self.bands]),
            n_aggregators=n_agg,
            n_independents=n_ind,
            strategy_dominance=dominance,
            aggregation_size=self.aggregation_site.n_attending,
            aggregation_population=self.aggregation_site.current_population,
            monument_level=self.aggregation_site.monument_level,
            annual_construction=(
                self.aggregation_site.monument_history[-1] -
                self.aggregation_site.monument_history[-2]
                if len(self.aggregation_site.monument_history) > 1
                else self.aggregation_site.monument_level
            ),
            total_exotics=sum(b.total_exotic_count for b in self.bands),
            mean_productivity=np.mean(list(prod_by_zone.values())),
            productivity_by_zone=prod_by_zone,
            effective_sigma=self.effective_sigma,
            ecotone_value=site_value['total'],
            in_shortfall=self.in_shortfall,
            shortfall_severity=self.shortfall_severity,
            mean_fitness_aggregators=np.mean(agg_fitness) if agg_fitness else 0.0,
            mean_fitness_independents=np.mean(ind_fitness) if ind_fitness else 0.0,
            mean_obligations_per_aggregator=float(np.mean(agg_obligations)),
            mean_obligations_per_independent=float(np.mean(ind_obligations)),
            mean_obligation_strength=float(np.mean(all_strengths)) if all_strengths else 0.0,
            network_edge_count=total_edges,
            exotic_counts_by_material=exotic_totals,
        )

        if annual:
            self.results.yearly_states.append(state)
        else:
            self.results.monthly_states.append(state)

        return state

    def step_year(self) -> IntegratedState:
        """Execute one full year of simulation."""
        # Advance environment to new year
        self.environment.advance_year()

        # Evaluate the shortfall draw and write it into zone productivity
        self.in_shortfall, self.shortfall_severity = self._evaluate_shortfall()
        self._propagate_shortfall()

        # Record realized productivity, then update effective sigma from it
        self._record_annual_productivity()
        self.effective_sigma = self._calculate_effective_sigma()

        # Run the seasonal cycle. Each phase executes exactly once per
        # simulated year, at the representative month of its season (see
        # SEASON_MONTH and the scheduling note in the class docstring).
        self._set_month(SEASON_MONTH[Season.SPRING])
        self._run_spring_dispersal()

        self._set_month(SEASON_MONTH[Season.SUMMER])
        self._run_summer_aggregation()
        self._update_network_degrees()

        self._set_month(SEASON_MONTH[Season.FALL])
        self._run_fall_dispersal()

        self._set_month(SEASON_MONTH[Season.WINTER])
        self._run_winter_mortality()

        # Record annual state
        state = self._record_state(annual=True)

        self.year += 1
        return state

    def run(self, verbose: bool = False) -> IntegratedResults:
        """
        Run complete integrated simulation.

        Args:
            verbose: Print progress updates

        Returns:
            IntegratedResults object
        """
        if verbose:
            print(f"Running integrated simulation: {self.params.duration} years")
            print(f"  Aggregation site: {self.aggregation_site.name}")
            print(f"  Location: ({self.aggregation_site.location[0]:.1f}, "
                  f"{self.aggregation_site.location[1]:.1f})")
            print(f"  Ecotone advantage: {self.aggregation_site.ecotone_advantage:.3f} "
                  f"(source: {self.epsilon_source}; "
                  f"environment-derived: {self.environment_derived_epsilon:.3f})")

        for _ in range(self.params.duration):
            self.step_year()

            if verbose and self.year % 100 == 0:
                state = self.results.yearly_states[-1]
                print(f"  Year {self.year}: Pop={state.total_population}, "
                      f"Dom={state.strategy_dominance:.2f}, "
                      f"σ_eff={state.effective_sigma:.3f}, "
                      f"Monument={state.monument_level:.0f}")

        # Compute summary
        self.results.compute_summary(burn_in=self.params.burn_in)

        if verbose:
            print(f"\nSimulation complete.")
            print(f"  Final dominance: {self.results.final_strategy_dominance:.3f}")
            print(f"  Mean σ_eff: {self.results.mean_effective_sigma:.3f}")
            print(f"  Monument level: {self.results.final_monument_level:.0f}")
            print(f"  Total exotics: {self.results.total_exotics}")

        return self.results


def run_integrated_simulation(duration: int = 600,
                              seed: int = 42,
                              verbose: bool = False) -> IntegratedResults:
    """
    Convenience function to run integrated simulation.

    Args:
        duration: Simulation duration in years
        seed: Random seed
        verbose: Print progress

    Returns:
        IntegratedResults object
    """
    params = default_parameters(seed=seed)
    params.duration = duration

    sim = IntegratedSimulation(params=params, seed=seed)
    return sim.run(verbose=verbose)


if __name__ == "__main__":
    # Test integrated simulation
    results = run_integrated_simulation(
        duration=300,
        seed=42,
        verbose=True
    )

    print(f"\n--- Final Results ---")
    print(f"Strategy dominance: {results.final_strategy_dominance:.3f}")
    print(f"Mean aggregation: {results.mean_aggregation_size:.1f} bands")
    print(f"Monument level: {results.final_monument_level:.0f}")
    print(f"Total exotics: {results.total_exotics}")
    print(f"Mean effective σ: {results.mean_effective_sigma:.3f}")
