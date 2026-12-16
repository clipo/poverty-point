"""
Maintenance-to-new-construction ratio R(M_g) under signal depreciation.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 1.

The framework's signal-half-life argument (manuscript §2.2) implies that a
mature signaling system must devote a rising share of its labor to
maintenance and signal-renewal events as accumulated stock approaches the
saturation level M_g* = I_g / delta. Decomposing each period's flow under
the geometric depreciation recurrence M_g(t+1) = (1-delta) * M_g(t) + I_g
gives:

    maintenance      = delta * M_g           (offset of depreciation)
    new construction = I_g - delta * M_g     (net stock growth)
    R(M_g)           = maintenance / new = delta * M_g / (I_g - delta * M_g)

R rises monotonically with accumulated stock and diverges at saturation.

This script:
  1. Computes the R(t) trajectory under PP-scenario and WB-scenario
     parameters starting from M_g(0) = 0.
  2. Reports the cumulative maintenance vs cumulative net-new labor
     over each site's documented active interval (PP: 75 yr; WB: 700 yr
     episodic, treated here as continuous for the structural prediction
     and as 4 disjoint episodes for the episodic interpretation).
  3. Operationalizes the prediction archaeologically as event density
     per unit time: a maintenance-dominated regime should produce many
     small renewal events per year, while a growth-dominated regime
     should produce fewer larger initial-construction events with long
     gaps. PP and WB sit on opposite sides of this prediction in the
     existing record (Hargrave et al. 2021; Clay 2023; Saunders et al.
     2005).

Output: results/sensitivity/renovation_ratio.json
"""
from pathlib import Path
import json
import sys

# Add repo root for src import, and this directory for the shared
# Poverty Point construction-window range defined in event_density.py
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from event_density import PP_CONSTRUCTION_WINDOW  # noqa: E402

from src.poverty_point.signaling_core import (  # noqa: E402
    SignalingParams,
    NetworkParams,
    ConflictParams,
    AggregationParams,
    equilibrium_state,
    monument_stock_step,
)


def equilibrium_I_g(sigma: float, n_bands: int) -> tuple[float, float, float]:
    """Return (M_g*, I_g, delta) at the canonical equilibrium for the scenario."""
    sig_params = SignalingParams()
    eq = equilibrium_state(
        sigma=sigma,
        sig_params=sig_params,
        net_params=NetworkParams(),
        conf_params=ConflictParams(),
        agg_params=AggregationParams(),
        n_bands=n_bands,
    )
    return float(eq["M_g"]), float(eq["I_g"]), float(sig_params.delta)


def trajectory_R(I_g: float, delta: float, T_years: int) -> dict:
    """Simulate M_g(t) and R(t) for T_years starting from M_g(0) = 0.

    Returns a dict with year-by-year M_g, maintenance flow, new flow,
    R, plus cumulative totals.
    """
    M = 0.0
    M_series = []
    maintenance_series = []
    new_series = []
    R_series = []
    for _ in range(T_years):
        M_series.append(M)
        # Maintenance and new at the START of the year (before this year's flow)
        maintenance = delta * M
        new = I_g - maintenance
        maintenance_series.append(maintenance)
        new_series.append(new)
        # R(M_g) at this year's stock
        if new > 0:
            R_series.append(maintenance / new)
        else:
            R_series.append(float("inf"))
        # Advance stock
        M = monument_stock_step(M, I_g, delta)
    cumulative_maintenance = float(sum(maintenance_series))
    cumulative_new = float(sum(new_series))
    cumulative_R = (
        cumulative_maintenance / cumulative_new
        if cumulative_new > 0 else float("inf")
    )
    return {
        "T_years": T_years,
        "I_g": I_g,
        "delta": delta,
        "M_g_steady_state": I_g / delta,
        "M_g_at_T": float(M),
        "M_g_series": [float(x) for x in M_series],
        "maintenance_flow_series": [float(x) for x in maintenance_series],
        "new_flow_series": [float(x) for x in new_series],
        "R_series": [float(x) for x in R_series],
        "cumulative_maintenance_units": cumulative_maintenance,
        "cumulative_new_units": cumulative_new,
        "cumulative_total_units": cumulative_maintenance + cumulative_new,
        "cumulative_R": cumulative_R,
        "maintenance_share": (
            cumulative_maintenance / (cumulative_maintenance + cumulative_new)
            if (cumulative_maintenance + cumulative_new) > 0 else 0.0
        ),
    }


def episodic_trajectory(
    I_g: float, delta: float, episodes: list[tuple[int, int]]
) -> dict:
    """Simulate stock with explicit on/off episodes.

    episodes : list of (start_year, duration_years) tuples
        I_g is applied during the episode; zero otherwise. M_g still
        depreciates each year. Used for the Watson Brake episodic
        interpretation (Saunders et al. 2005 documents 200+ year
        inter-stage gaps).

    Labor accounting. Only labor that is actually supplied is counted.
    In an active year the flow I_g first offsets that year's depreciation
    (maintenance = min(I_g, delta * M)) and the remainder is net new
    construction. In a hiatus year no labor is supplied: the stock decays,
    and that decay is recorded separately as unpaid depreciation rather
    than as maintenance. Until 2026-09-10 the hiatus-year decay was added
    to cumulative maintenance and the simultaneous negative net-new value
    was discarded, so the two components summed to more than the labor
    supplied and the Watson Brake ratio came out at 4.06 instead of 3.06
    (external audit finding 23). The trajectory ends with the last
    episode; trailing decay after the last episode involves no labor.
    """
    if not episodes:
        return {"empty": True}
    total_T = max(start + dur for start, dur in episodes)
    active_years = set()
    for start, dur in episodes:
        for t in range(start, start + dur):
            active_years.add(t)
    M = 0.0
    M_series = []
    maintenance_series = []
    new_series = []
    unpaid_decay_series = []
    R_series = []
    for t in range(total_T):
        M_series.append(M)
        I_t = I_g if t in active_years else 0.0
        depreciation = delta * M
        if I_t > 0:
            maintenance = min(I_t, depreciation)
            new = I_t - maintenance
            unpaid = 0.0
        else:
            maintenance = 0.0
            new = 0.0
            unpaid = depreciation
        maintenance_series.append(maintenance)
        new_series.append(new)
        unpaid_decay_series.append(unpaid)
        if I_t > 0 and new > 0:
            R_series.append(maintenance / new)
        else:
            R_series.append(0.0 if I_t == 0 else float("inf"))
        M = monument_stock_step(M, I_t, delta)
    cumulative_maintenance = float(sum(maintenance_series))
    cumulative_new = float(sum(new_series))
    cumulative_unpaid_decay = float(sum(unpaid_decay_series))
    cumulative_R = (
        cumulative_maintenance / cumulative_new
        if cumulative_new > 0 else float("inf")
    )
    labor_supplied = I_g * len(active_years)
    assert abs(cumulative_maintenance + cumulative_new - labor_supplied) < 1e-9
    return {
        "total_T_years": total_T,
        "I_g_active": I_g,
        "delta": delta,
        "active_year_count": len(active_years),
        "episodes": [{"start": s, "duration": d} for s, d in episodes],
        "M_g_at_T": float(M),
        "cumulative_maintenance_units": cumulative_maintenance,
        "cumulative_new_units": cumulative_new,
        "cumulative_unpaid_decay_units": cumulative_unpaid_decay,
        "labor_supplied_units": labor_supplied,
        "cumulative_R": cumulative_R,
        "maintenance_share": (
            cumulative_maintenance / (cumulative_maintenance + cumulative_new)
            if (cumulative_maintenance + cumulative_new) > 0 else 0.0
        ),
        "M_g_series_decimated": [float(M_series[t]) for t in range(0, total_T, 25)],
    }


def main() -> None:
    out_dir = Path("results/sensitivity")
    out_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("Renovation-to-new-construction ratio R(M_g) for PP and WB")
    print("=" * 70)

    # --- Scenario equilibria ---------------------------------------------
    # PP scenario: sigma = 0.64 (paleoclimate central), n_bands = 25
    pp_M_eq, pp_I_g, pp_delta = equilibrium_I_g(sigma=0.64, n_bands=25)
    print(f"\nPP equilibrium: M_g* = {pp_M_eq:.2f}, I_g = {pp_I_g:.3f}, "
          f"delta = {pp_delta:.3f}")
    print(f"  Depreciation timescale 1/delta = {1.0/pp_delta:.1f} yr")

    # WB scenario: sigma ≈ 0.56 (mid-Holocene LMV), n_bands ≈ 8
    wb_M_eq, wb_I_g, wb_delta = equilibrium_I_g(sigma=0.56, n_bands=8)
    print(f"\nWB equilibrium: M_g* = {wb_M_eq:.2f}, I_g = {wb_I_g:.3f}, "
          f"delta = {wb_delta:.3f}")

    # --- Trajectories ----------------------------------------------------
    # PP: the 75-year window is the published estimate of 3300-3225 cal BP
    # (Spivey et al. 2015, cited in Kidder and Grooms 2024:113), not a model
    # output. It is kept as the reference trajectory, and the window is varied
    # over the range the dated boundaries allow (PP_CONSTRUCTION_WINDOW,
    # 75 to 265 years) plus shorter windows, which the dates do not exclude.
    pp_traj = trajectory_R(I_g=pp_I_g, delta=pp_delta, T_years=75)
    print(f"\nPP 75-year trajectory:")
    print(f"  M_g at year 75   = {pp_traj['M_g_at_T']:.2f}")
    print(f"  fraction of M_g* = {pp_traj['M_g_at_T']/pp_traj['M_g_steady_state']:.3f}")
    print(f"  Cumulative R     = {pp_traj['cumulative_R']:.2f}")
    print(f"  Maintenance share of total labor = "
          f"{pp_traj['maintenance_share']*100:.1f}%")

    pp_windows = sorted({10, 25, 50, PP_CONSTRUCTION_WINDOW["low"],
                         PP_CONSTRUCTION_WINDOW["mid"], 150, 200,
                         PP_CONSTRUCTION_WINDOW["high"]})
    pp_window_sensitivity = {}
    print("\nPP maintenance share by construction window:")
    for T in pp_windows:
        tr = trajectory_R(I_g=pp_I_g, delta=pp_delta, T_years=T)
        pp_window_sensitivity[str(T)] = {
            "maintenance_share": tr["maintenance_share"],
            "cumulative_R": tr["cumulative_R"],
            "fraction_of_steady_state_at_T": tr["M_g_at_T"] / tr["M_g_steady_state"],
        }
        print(f"  T = {T:3d} yr: share {tr['maintenance_share']*100:5.1f}%, "
              f"cumulative R {tr['cumulative_R']:6.2f}")

    # WB continuous interpretation: 700 years constant I_g
    wb_traj_cont = trajectory_R(I_g=wb_I_g, delta=wb_delta, T_years=700)
    print(f"\nWB 700-year continuous trajectory:")
    print(f"  M_g at year 700  = {wb_traj_cont['M_g_at_T']:.2f}")
    print(f"  Cumulative R     = {wb_traj_cont['cumulative_R']:.2f}")
    print(f"  Maintenance share of total labor = "
          f"{wb_traj_cont['maintenance_share']*100:.1f}%")

    # WB episodic interpretation: 4 episodes spread over 700 years
    # Saunders et al. 2005: WB construction proceeded in episodes
    # separated by 200+ year hiatuses. We model 4 episodes of 50 yr each.
    # Four 50-year episodes separated by three 200-year hiatuses span 800
    # years (0-49, 250-299, 500-549, 750-799). The schedule used until
    # 2026-09-10, (0, 250, 450, 650), had gaps of 200, 150 and 150 years.
    wb_episodes = [(0, 50), (250, 50), (500, 50), (750, 50)]
    wb_traj_epi = episodic_trajectory(
        I_g=wb_I_g, delta=wb_delta, episodes=wb_episodes
    )
    print(f"\nWB episodic trajectory (4 episodes x 50 yr, 200 yr gaps):")
    print(f"  Total span        = {wb_traj_epi['total_T_years']} yr")
    print(f"  Active years      = {wb_traj_epi['active_year_count']}")
    print(f"  Cumulative R      = {wb_traj_epi['cumulative_R']:.2f}")
    print(f"  Maintenance share = "
          f"{wb_traj_epi['maintenance_share']*100:.1f}%")

    # --- Event-density operationalization --------------------------------
    # The framework's R prediction maps onto archaeological event density:
    # a maintenance-dominated regime produces many small renewal events
    # per unit time; a growth-dominated regime produces fewer initial-
    # construction events with long gaps.
    #
    # PP archaeology (Hargrave et al. 2021; Clay 2023):
    #   - 64 distinct ridge construction components
    #   - 16 sequential prepared surfaces beneath Mound C
    #   - Repeated build-decommission-rebuild cycles in plaza post circles
    #   - Estimated >= 100 distinct construction events in the 75-year
    #     active interval -> event density >= 1.3/yr
    #
    # WB archaeology (Saunders et al. 2005):
    #   - 11 mounds + connecting ridges over 700-year episodic interval
    #   - 200+ year inter-stage gaps
    #   - Estimated ~11-20 distinct construction events over 700 yr
    #     -> event density ~ 0.02-0.03/yr
    #
    # Ratio: PP event density / WB event density ~ 50-100x.
    # Manuscript section 6.8 reports the contrast across every pairing of
    # denominators: PP over its 75-year construction window or over the
    # 164- and 397-year occupation spans; WB over 500 or 700 years.
    pp_event_count_lower = 100
    wb_event_count_lower = 11
    wb_event_count_upper = 20
    pp_durations = [PP_CONSTRUCTION_WINDOW["low"], PP_CONSTRUCTION_WINDOW["high"], 164, 397]
    wb_durations = [500, 700]
    pp_density = pp_event_count_lower / 75.0
    wb_density_low = wb_event_count_lower / 700.0
    wb_density_high = wb_event_count_upper / 700.0
    ratio_grid = {
        f"PP/{dpp}yr vs WB{nwb}/{dwb}yr": (pp_event_count_lower / dpp) / (nwb / dwb)
        for dpp in pp_durations for nwb in (wb_event_count_lower, wb_event_count_upper)
        for dwb in wb_durations
    }
    ratio_min = min(ratio_grid.values())
    ratio_max = max(ratio_grid.values())
    print(f"\nEvent-density operationalization:")
    print(f"  PP (>=100 events / 75 yr)  = {pp_density:.3f} events/yr")
    print(f"  WB (11-20 events / 700 yr) = {wb_density_low:.4f}-"
          f"{wb_density_high:.4f} events/yr")
    print(f"  PP/WB ratio (75 vs 700 yr) = "
          f"{pp_density/wb_density_high:.1f}x to {pp_density/wb_density_low:.1f}x")
    print(f"  PP/WB ratio, all pairings  = {ratio_min:.1f}x to {ratio_max:.1f}x")

    # --- Save JSON -------------------------------------------------------
    output = {
        "description": (
            "Maintenance-to-new-construction ratio R(M_g) under signal "
            "depreciation. Derived from the geometric recurrence "
            "M_g(t+1) = (1-delta)*M_g(t) + I_g. R rises monotonically "
            "with M_g and diverges at the steady state M_g* = I_g/delta. "
            "PP operated at near-saturation for most of its construction "
            "window (75 to 265 years; see PP_construction_window); WB operated far from saturation throughout "
            "its 700-year episodic interval. The framework therefore "
            "predicts PP should show maintenance/renewal-dominated labor "
            "and high event density per unit time, while WB should show "
            "initial-construction-dominated labor and low event density."
        ),
        "PP_construction_window": PP_CONSTRUCTION_WINDOW,
        "PP_window_sensitivity": pp_window_sensitivity,
        "PP_scenario": {
            "sigma": 0.64,
            "n_bands": 25,
            "active_interval_years": 75,
            "active_interval_note": ("Reference trajectory at the published 75-year "
                                     "estimate; see PP_window_sensitivity for 10 to "
                                     "265 years."),
            "M_g_steady_state": pp_M_eq,
            "I_g_per_year": pp_I_g,
            "delta": pp_delta,
            "depreciation_timescale_years": 1.0 / pp_delta,
            "trajectory": pp_traj,
        },
        "WB_scenario_continuous": {
            "sigma": 0.56,
            "n_bands": 8,
            "active_interval_years": 700,
            "M_g_steady_state": wb_M_eq,
            "I_g_per_year": wb_I_g,
            "delta": wb_delta,
            "trajectory": wb_traj_cont,
        },
        "WB_scenario_episodic": {
            "sigma": 0.56,
            "n_bands": 8,
            "interpretation": "Saunders et al. 2005 documents episodic WB "
                              "construction with 200+ yr inter-stage gaps; "
                              "modeled as 4 episodes x 50 yr separated by "
                              "200 yr hiatuses.",
            "M_g_steady_state": wb_M_eq,
            "I_g_per_year_active": wb_I_g,
            "delta": wb_delta,
            "trajectory": wb_traj_epi,
        },
        "event_density_test": {
            "framing": (
                "R operationalized archaeologically as event density per "
                "unit time: maintenance-dominated regime -> many small "
                "renewal events; growth-dominated -> fewer initial "
                "construction events with long gaps."
            ),
            "PP": {
                "source": "Hargrave et al. 2021; Clay 2023; Ortmann & Kidder 2013",
                "evidence": "64 ridge components + 16 surfaces beneath Mound C "
                            "+ build-decommission-rebuild plaza post circles",
                "event_count_lower_bound": pp_event_count_lower,
                "active_interval_years": 75,
                "event_density_per_year_lower_bound": pp_density,
            },
            "WB": {
                "source": "Saunders et al. 2005",
                "evidence": "11 mounds + connecting ridges over 700 yr "
                            "episodic interval with 200+ yr inter-stage gaps",
                "event_count_range": [wb_event_count_lower, wb_event_count_upper],
                "active_interval_years": 700,
                "event_density_per_year_range": [
                    wb_density_low, wb_density_high
                ],
            },
            "PP_to_WB_density_ratio_range": [
                pp_density / wb_density_high,
                pp_density / wb_density_low,
            ],
            "PP_to_WB_density_ratio_all_pairings": ratio_grid,
            "PP_to_WB_density_ratio_all_pairings_range": [ratio_min, ratio_max],
            "framework_prediction": (
                "PP/WB event-density ratio should exceed 1: PP operated "
                "near saturation, where the recurrence assigns most labor "
                "to renewal, and WB far from it. The recurrence fixes an "
                "investment amount per year, not a count or size "
                "distribution of construction events, so the magnitude of "
                "the count contrast is not derived from it and the test "
                "is directional. Observed ratio: 9-85x comparing "
                "construction windows at both sites (Poverty Point 75 to "
                "265 years, Watson Brake 500 to 700 years; computed in "
                "event_density.py), 6-85x across every pairing of "
                "denominators; the lower bound is below an order of "
                "magnitude before any recoding uncertainty."
            ),
        },
        "caveats": [
            "R is derived under constant-I_g assumption; PP's active "
            "interval may have been compressed with peak labor at the "
            "start and gradual tail (Kidder et al. 2021), which the "
            "constant-I_g approximation does not capture. The cumulative "
            "maintenance/new split is not invariant to the timing of "
            "investment: for a fixed labor total, front-loaded input "
            "raises the split and back-loaded input lowers it, because "
            "older inputs are depreciated for longer.",
            "The recurrence determines an annual investment amount, not "
            "the number or size of construction events; event density "
            "is an interpretive mapping that requires an event-partition "
            "assumption the model does not supply.",
            "Archaeological event counts include both maintenance/renewal "
            "(prepared surfaces, post-circle rebuilds, re-cappings) and "
            "new-construction (initial mound stages, new ridges) events; "
            "the framework's maintenance-vs-new split is not directly "
            "separable in the published archaeology.",
            "WB episodic structure is approximated as 4 x 50 yr blocks "
            "with 200 yr gaps (800 yr span); the published WB chronology "
            "(Saunders et al. 2005) shows actual episode timing differing "
            "from this simplification. Hiatus-year depreciation is unpaid "
            "and is not counted as maintenance labor.",
            "The prediction is structural (R rises with stock; PP > WB) "
            "rather than quantitative; precise R values would require "
            "labor-resolved chronology not currently available.",
        ],
    }

    out_path = out_dir / "renovation_ratio.json"
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
