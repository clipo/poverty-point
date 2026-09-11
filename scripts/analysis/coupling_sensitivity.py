"""Coupling-form sensitivity for the W_agg shortfall term.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.

Computes sigma* under three alternative couplings of vulnerability alpha(k_eff)
and effective shortfall severity sigma_site (sigma * (1 - epsilon)):

    Multiplicative (default, canonical): factor = 1 - alpha * sigma_site
    Additive:                            factor = 1 - alpha - sigma_site
    Hazard composition:                  factor = (1 - alpha) * (1 - sigma_site)

Brent-method root finding on W_agg(sigma) - W_ind(sigma) over sigma in
[0.05, 1.5], at PP-scenario parameters (epsilon=0.35, n_agg=25, defaults
otherwise). Documents §S3.6 of the supplemental.

The substitution is applied to the aggregator's shortfall factor only.
W_ind keeps its canonical form (1 - beta sigma)(1 - w0 sigma), because the
alternatives are ways of composing the aggregator's vulnerability with the
buffered site severity; applying them to the independent as well would
put its survival at 1 - beta = 0.015 at sigma = 0, which is not a
comparison of coupling forms but a different independent strategy.

Result: only the multiplicative form returns a well-defined sigma* in the
empirically relevant range. The additive form's aggregator survival term
(1 - alpha_eff - sigma_site) reaches zero at sigma = (1 - alpha_eff)/(1 -
epsilon) = 0.280, and W_ind reaches zero at sigma = 1/beta = 1.015; between
those points the difference is -W_ind < 0 and above 1.015 it is identically
zero. The difference therefore rises to a zero plateau from below with no
sign change anywhere, and there is no crossing to report. The informative
reading is that the additive coupling produces no positive fitness
advantage anywhere in [0, 1.5]. The
hazard-composition form returns a genuine but implausibly high sigma*
(~0.95), still far above plausible LMV sigma. The reason is that alpha is
a vulnerability *coefficient* on (0, 1] that modulates the magnitude of a
shortfall-induced loss; it is neither a fractional loss in its own right
(which the additive form requires) nor an independent survival
probability (which the hazard form requires).
"""
from __future__ import annotations

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from scipy.optimize import brentq

from poverty_point.signaling_core import (  # noqa: E402
    AggregationParams,
    ConflictParams,
    NetworkParams,
    SignalingParams,
    aggregation_expected_fitness,
    conflict_reduction,
    equilibrium_state,
    independent_expected_fitness,
    partner_availability_degree,
    seasonal_effective_degree,
    total_aggregation_cost,
    vulnerability_coefficient,
    war_avoidance_factor,
)


def W_agg_alt(sigma, epsilon, n_agg, travel_distance, coupling,
              sig=SignalingParams(), net=NetworkParams(), conf=ConflictParams(), agg=AggregationParams()):
    eq = equilibrium_state(sigma, sig, net, conf, agg, n_agg)
    if coupling == "multiplicative":
        return aggregation_expected_fitness(
            sigma, epsilon, n_agg, travel_distance, eq["M_g"], 1.0,
            sig_params=sig, net_params=net, conf_params=conf, agg_params=agg)
    C_total = total_aggregation_cost(travel_distance, agg)
    sigma_site = sigma * (1.0 - epsilon)
    k_eff = seasonal_effective_degree(partner_availability_degree(eq["M_g"], 1.0, net), net.k_0, agg.delta_net, agg.f_agg)
    alpha_eff = vulnerability_coefficient(k_eff, net.gamma)
    K = war_avoidance_factor(sigma, conf.w0, r=conflict_reduction(eq["M_g"], eq["M_g"], conf), phi=1.0)
    if coupling == "additive":
        survival = 1.0 - alpha_eff - sigma_site
    elif coupling == "hazard":
        survival = (1.0 - alpha_eff) * (1.0 - sigma_site)
    else:
        raise ValueError(coupling)
    return max((1.0 - C_total) * survival * K, 0.0)


def fitness_diff(sigma: float, coupling: str, epsilon: float = 0.35, n_agg: int = 25) -> float:
    sig = SignalingParams()
    net = NetworkParams()
    conf = ConflictParams()
    agg = AggregationParams()
    W_agg = W_agg_alt(sigma, epsilon, n_agg, 100.0, coupling, sig, net, conf, agg)
    W_ind = independent_expected_fitness(sigma, net, conf)
    return W_agg - W_ind


def find_sigma_star(coupling: str, epsilon: float = 0.35, n_agg: int = 25,
                    lo: float = 0.05, hi: float = 1.5, n_scan: int = 2901):
    """Lowest strict sign change of W_agg - W_ind on [lo, hi], or None.

    A strict sign change (negative to positive across adjacent grid points)
    is required. Both fitness functions are floored at zero, so a
    difference that rises from below to an exactly-zero plateau, as the
    additive coupling does once W_ind is clipped at sigma = 1/beta, is not
    a crossing. Until 2026-09-10 the bracket test used f(lo) * f(hi) > 0
    and passed a zero endpoint to Brent's method, which then reported the
    bracket end (1.5) as a threshold (external audit finding 10).
    """
    import numpy as np
    grid = np.linspace(lo, hi, n_scan)
    vals = np.array([fitness_diff(float(s), coupling, epsilon, n_agg) for s in grid])
    for i in range(len(grid) - 1):
        if vals[i] < 0.0 < vals[i + 1]:
            return float(brentq(fitness_diff, float(grid[i]), float(grid[i + 1]),
                                args=(coupling, epsilon, n_agg)))
    return None


def plateau_start(coupling: str, epsilon: float = 0.35, n_agg: int = 25,
                  lo: float = 0.05, hi: float = 1.5, n_scan: int = 2901):
    """First sigma at which W_agg and W_ind are both floored at zero."""
    import numpy as np
    for s in np.linspace(lo, hi, n_scan):
        if fitness_diff(float(s), coupling, epsilon, n_agg) == 0.0:
            return float(s)
    return None


def main():
    # Self-check: the multiplicative branch of W_agg_alt must reproduce
    # aggregation_expected_fitness exactly.
    sig, net, conf, agg = SignalingParams(), NetworkParams(), ConflictParams(), AggregationParams()
    sigma_check, epsilon_check, n_agg_check = 0.55, 0.35, 25
    eq_check = equilibrium_state(sigma_check, sig, net, conf, agg, n_agg_check)
    direct = aggregation_expected_fitness(
        sigma_check, epsilon_check, n_agg_check, 100.0, eq_check["M_g"], 1.0,
        sig_params=sig, net_params=net, conf_params=conf, agg_params=agg)
    via_alt = W_agg_alt(sigma_check, epsilon_check, n_agg_check, 100.0, "multiplicative", sig, net, conf, agg)
    assert abs(direct - via_alt) < 1e-12, (direct, via_alt)

    results = {}
    notes = {}
    for coupling in ("multiplicative", "additive", "hazard"):
        sigma_star = find_sigma_star(coupling)
        results[coupling] = sigma_star
        if sigma_star is None:
            plateau = plateau_start(coupling)
            notes[coupling] = (
                "no strict sign change of W_agg - W_ind on [0.05, 1.5]; the "
                "difference is negative below sigma = "
                f"{plateau:.4f} and identically zero above it because both "
                "fitness functions are floored at zero there"
            )
            print(f"  {coupling:18s} sigma* = none (zero plateau from {plateau:.4f})")
        else:
            print(f"  {coupling:18s} sigma* = {sigma_star:.4f}")
    results["substitution"] = (
        "aggregator shortfall factor only; W_ind keeps the canonical "
        "(1 - beta sigma)(1 - w0 sigma) form"
    )
    results["notes"] = notes

    out_dir = Path(__file__).resolve().parents[2] / "results" / "sensitivity"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "coupling_sensitivity.json"
    with open(out_path, "w") as fh:
        json.dump(results, fh, indent=2)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
