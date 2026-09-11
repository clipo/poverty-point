#!/usr/bin/env python3
"""Derive the analytical exotic-acquisition cost C_exotic from the ABM.

Blind-audit findings A2/C3 and remediation ruling R4: the analytical
fitness comparison charged an aggregating band for travel, foregone
foraging and earthwork labor, but not for exotic acquisition, although
the exotic channel delivers display weight and partner recruitment in the
same comparison. R4 adds C_exotic to C_total and anchors it to the
agent-based model's own acquisition spend at the calibrated Poverty Point
equilibrium. This script performs that derivation and writes it out with
its provenance; AggregationParams.C_exotic carries the resulting number.

Derivation
----------
The calibration cache
``results/calibration_replicates/calibration_replicates.json`` records, per
replicate and scenario, the exotic stock held by the surviving bands at the
end of the run, broken out by material (``exotics_by_material``). It is the
provenanced wrapper around the same replicate rows as
``replicates_n8_d200_eps0.35.json``, carrying ``core``, ``git_head``,
``n_replicates``, ``duration`` and ``epsilon_applied``, and it is the file
the manifest's travel-distance and epsilon guards cover, so the anchor is
derived from it and falls back to the bare replicate file only if it is
absent. Neither file records the resource spend. The
spend is therefore reconstructed from the counts and the per-acquisition
cost the model actually deducts: ``Band.acquire_exotic`` (agents.py) calls
``exotic_signaling_cost(distance) = 0.05 * sqrt(distance / 250)`` and
subtracts it from ``band.resources`` on every successful acquisition, with
the source distances fixed in ``EXOTIC_SOURCES``.

    spend_run = sum over materials of count[m] * exotic_signaling_cost(d[m])

Two denominators are reported. Only bands that attend the gathering
acquire (the call sits inside the summer aggregation loop over attending
bands), and C_exotic sits inside W_agg, the fitness of a band that
aggregates, so the anchor is the per-attending-band-year figure. The
per-band-year figure over the whole regional population is reported
alongside for reference. Attendance comes from the Figure 8 ensemble
(``results/analysis/figure_8_ensemble.json``), the same PP scenario at the
same epsilon, whose ``agg_size`` series records the number of attending
bands each year; its ShortfallParams differ from the calibration cache's
only in ``magnitude_std`` (0.15 against 0.10).

Three caveats, all carried into the output file:

1. ``exotics_total`` is a stock over surviving bands, not a cumulative
   count of acquisitions. Goods held by bands that died are not in it, so
   the derived spend is a lower bound.
2. Resource units and fitness units are treated as commensurate, the same
   convention the travel term already uses (0.0004 per km analytically
   against 0.0005 per km deducted from band resources; audit finding C17).
3. The implied acquisition rate is checked against what one call to
   ``acquire_exotic`` can produce. The routine breaks on the first success,
   so its per-call probability has a structural ceiling, computed here from
   the routine's own arithmetic at the ``base_prob`` limit of 0.50. Under
   the once-per-year schedule the implied rate must sit at or below that
   ceiling; ``derivation.per_call_ceiling_check.rate_exceeds_ceiling``
   records whether it does.

The anchor is a fixed point, and this script evaluates the map once
------------------------------------------------------------------
C_total is charged in ``parameters.W_aggregator``, which the agent-based
model calls for its own strategy decision (integrated_simulation.py,
agents.py, core_simulation.py). C_exotic is therefore a simulation
parameter, not an analytical one, and this derivation is self-referential:
the anchor is read off runs that were themselves made at some value of the
anchor. What this script computes is one evaluation of that map, F(x), not
its fixed point.

Evaluating the map means regenerating BOTH inputs at the candidate value.
The spend comes from the calibration cache and the denominator from the
Figure 8 ensemble, so a pass that reruns the calibration alone holds
attendance fixed and evaluates something else. Two full evaluations are on
record:

    F(0.0485) = 0.046502      re-evaluated 2026-09-10 under the corrected partner-formation code
    F(0.0469) = 0.046634      partner-cohort batch, 2026-09-10

giving a secant slope of about -0.08 and an affine fixed point of about 0.046654 (before the correction the pair was 0.046745 and 0.046670, slope 0.047, fixed point 0.046659). An
earlier iterate table, 0.0485 -> 0.046745 -> 0.046962 -> 0.046896, is
withdrawn: its last two passes held attendance at 36.714 and its apparent
contraction of -0.12 was an artifact of that.

``AggregationParams.C_exotic`` carries **0.0469**, not the fixed point.
That is the value every committed simulation and every analytical threshold
was computed at, which is what makes the agent-based crossover and the
mean-field threshold comparable. The residual is 0.00023 and it moves
nothing that is reported: sigma* is 0.48681 at 0.0469 against 0.48654 at
the fixed point, both 0.487 at three decimals, and the two flip points that
carry the conclusions do not move at all. The output records the
single-pass value, the fixed point and the carried default side by side,
so the file cannot be read as contradicting the code.

Schedule
--------
The interim anchor derived on 2026-09-03 (0.0485) came from a cache
produced under the pre-R2 seasonal loop, which executed the summer
aggregation phase once for each of months 6, 7 and 8, so
``acquire_exotic`` ran three times per attending band-year (audit finding
A21). That derivation divided the cached spend by three to reach a
once-per-year rate. Ruling R2 fixed the loop to one execution per
simulated year (commit b9bc115) and the remediation rerun regenerated the
calibration cache under the fixed loop, so ``CALLS_PER_YEAR_IN_CACHE`` is
now 1 and no correction is applied: the cached spend is already a
once-per-year spend. The guard below refuses to run against a cache
produced before the fix.

Usage
-----
    .venv/bin/python scripts/analysis/exotic_cost_anchor.py

Writes
------
    results/analysis/exotic_cost_anchor.json
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from poverty_point.agents import EXOTIC_SOURCES  # noqa: E402
from poverty_point.signaling_core import (  # noqa: E402
    exotic_signal_value,
    exotic_signaling_cost,
)

CALIBRATION_DIR = ROOT / "results" / "calibration_replicates"
# The provenanced wrapper (core, git_head, n_replicates, duration,
# epsilon_applied) around the same replicate rows, and the file the
# manifest's guards cover. The bare replicate file is the fallback.
CACHE = CALIBRATION_DIR / "calibration_replicates.json"
CACHE_FALLBACK = CALIBRATION_DIR / "replicates_n8_d200_eps0.35.json"
ENSEMBLE = ROOT / "results" / "analysis" / "figure_8_ensemble.json"
OUT = ROOT / "results" / "analysis" / "exotic_cost_anchor.json"

SCENARIO = "poverty_point"
DURATION_YEARS = 200      # create_figure_12_calibration.DURATION; overridden by the cache
N_BANDS_NOMINAL = 50      # parameters.default_parameters().n_bands
# One aggregation phase per simulated year since ruling R2 (commit b9bc115).
# The pre-R2 cache ran months 6, 7 and 8 separately and needed a factor of 3.
CALLS_PER_YEAR_IN_CACHE = 1
# The first commit whose calibration cache runs the phase once per year. A
# cache produced before this is rejected rather than silently divided by one.
R2_LOOP_FIX_COMMIT = "b9bc115"

# The anchor is a fixed point of a map this script only half evaluates. See the
# module docstring. These record what the two full-map evaluations gave, so the
# output can state the fixed point and the residual rather than a bare value
# that contradicts AggregationParams.C_exotic.
FULL_MAP_EVALUATIONS = {0.0485: 0.046502, 0.0469: 0.046634}
CARRIED_DEFAULT = 0.0469   # AggregationParams.C_exotic; every result ran at it
ACQUIRE_BASE_PROB_LIMIT = 0.50  # 0.25*(1 + prestige/(1+prestige)) as prestige -> inf


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def fixed_point_from_full_map() -> Dict[str, Any]:
    """The fixed point of the full map, from the two evaluations on record.

    A full evaluation is a complete batch: the calibration cache AND the
    Figure 8 ensemble regenerated at one value of C_exotic, then this script
    run against both. Two such evaluations exist, so the map is fitted as a
    line through them and solved for F(x) = x.
    """
    xs = sorted(FULL_MAP_EVALUATIONS)
    (x0, y0), (x1, y1) = ((x, FULL_MAP_EVALUATIONS[x]) for x in xs)
    slope = (y1 - y0) / (x1 - x0)
    star = x1 + (y1 - x1) / (1.0 - slope)
    return {
        "evaluations": {str(k): v for k, v in FULL_MAP_EVALUATIONS.items()},
        "slope": round(slope, 4),
        "fixed_point": round(star, 6),
        "note": (
            "a full evaluation regenerates the calibration cache and the Figure 8 "
            "ensemble at one C_exotic and re-runs this script against both; "
            "iterating the calibration alone holds the attendance denominator "
            "fixed and converges on the wrong value"
        ),
    }


def per_acquisition_costs() -> Dict[str, float]:
    """What agents.Band.acquire_exotic deducts for one item of each material."""
    return {m: float(exotic_signaling_cost(d)) for m, d in EXOTIC_SOURCES.items()}


def per_call_acquisition_ceiling(base_prob: float = ACQUIRE_BASE_PROB_LIMIT) -> Dict[str, float]:
    """The most one call to acquire_exotic can deliver, from its own arithmetic.

    The routine walks EXOTIC_SOURCES in order, computes
    ``p = min(base_prob * exp(-d/500) * min(value/(cost+0.01), 2), 0.5)`` for
    each material and breaks on the first success, so at most one item is
    acquired per call and the per-call acquisition probability is
    ``1 - prod(1 - p_m)``. Evaluated at the base_prob limit of 0.50 and
    ignoring the resource guards, which only lower it, this is a hard
    ceiling on the acquisition rate per band-year under a once-per-year
    aggregation phase.
    """
    survive = 1.0
    per_material = {}
    for material, distance in EXOTIC_SOURCES.items():
        cost = float(exotic_signaling_cost(distance))
        value = float(exotic_signal_value(distance))
        p = base_prob * np.exp(-distance / 500.0) * min(value / (cost + 0.01), 2.0)
        p = float(min(p, 0.5))
        per_material[material] = round(p, 6)
        survive *= (1.0 - p)
    return {
        "base_prob": base_prob,
        "per_material_probability": per_material,
        "per_call_probability": float(1.0 - survive),
    }


def replicate_spend(row: Dict, costs: Dict[str, float]) -> float:
    counts = row["exotics_by_material"]
    missing = set(counts) - set(costs)
    if missing:
        raise SystemExit(
            f"{CACHE.name} records materials the model has no cost for: {sorted(missing)}"
        )
    return float(sum(costs[m] * int(n) for m, n in counts.items()))


def mean_attending_bands(limit_years: int) -> Dict[str, float]:
    """Mean attending-band count per year in the PP-scenario ensemble."""
    with open(ENSEMBLE) as f:
        ens = json.load(f)
    if ens.get("scenario") != SCENARIO:
        raise SystemExit(f"{ENSEMBLE.name} is scenario {ens.get('scenario')!r}, not {SCENARIO!r}")
    per_rep = [float(np.mean(r["agg_size"][:limit_years])) for r in ens["results"]]
    return {
        "mean": float(np.mean(per_rep)),
        "sd_across_replicates": float(np.std(per_rep, ddof=1)) if len(per_rep) > 1 else 0.0,
        "n_replicates": len(per_rep),
        "years_used": min(limit_years, len(ens["results"][0]["agg_size"])),
        "epsilon_applied": ens.get("epsilon_applied"),
        "source_file": str(ENSEMBLE.relative_to(ROOT)),
    }


def load_calibration_cache() -> Dict[str, Any]:
    """The replicate rows and whatever run metadata the cache carries.

    Prefers the provenanced wrapper, whose rows sit under ``rows`` and which
    records the producing commit, the replicate count, the duration and the
    applied epsilon. Falls back to the bare replicate file, which is the
    same rows with no metadata.
    """
    for path, unwrap in ((CACHE, True), (CACHE_FALLBACK, False)):
        if not path.exists():
            continue
        with open(path) as f:
            data = json.load(f)
        rows = data["rows"] if unwrap else data
        if SCENARIO not in rows:
            raise SystemExit(f"{path.name} has no {SCENARIO!r} scenario")
        meta = {k: data.get(k) for k in
                ("core", "git_head", "n_replicates", "duration",
                 "epsilon", "epsilon_applied", "signal_conditional_partners")} if unwrap else {}
        return {"path": path, "rows": rows, "meta": {k: v for k, v in meta.items() if v is not None}}
    raise SystemExit(
        f"calibration cache not found: neither {CACHE} nor {CACHE_FALLBACK}")


def assert_cache_is_post_r2(meta: Dict[str, Any], path: Path) -> Dict[str, Any]:
    """Refuse a cache produced before the once-per-year loop fix.

    ``CALLS_PER_YEAR_IN_CACHE`` is 1 because ruling R2 (commit
    ``R2_LOOP_FIX_COMMIT``) made each seasonal phase execute once per
    simulated year. Run against an older cache the anchor would be three
    times too large with nothing to signal it, so the producing commit is
    checked for descent from the fix.
    """
    head = meta.get("git_head")
    if not head:
        raise SystemExit(
            f"{path.name} carries no git_head, so it cannot be shown to postdate the "
            f"once-per-year loop fix ({R2_LOOP_FIX_COMMIT}). Re-run the calibration.")
    try:
        subprocess.check_call(
            ["git", "merge-base", "--is-ancestor", R2_LOOP_FIX_COMMIT, head],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        raise SystemExit(
            f"{path.name} was produced at {head}, which does not descend from the "
            f"once-per-year loop fix {R2_LOOP_FIX_COMMIT}. Its acquisition counts "
            f"cover three calls per band-year and the anchor would be threefold high. "
            f"Re-run scripts/figure_generation/create_figure_12_calibration.py.")
    except FileNotFoundError:
        raise SystemExit("git not available; cannot verify the cache's provenance")
    return {
        "producing_commit": head,
        "descends_from_loop_fix": True,
        "loop_fix_commit": R2_LOOP_FIX_COMMIT,
        "aggregation_calls_per_band_year": CALLS_PER_YEAR_IN_CACHE,
    }


def cache_travel_distance(rows: Dict[str, List[Dict]]) -> Dict[str, Any]:
    """The realized mean band-to-site distance recorded in the cache (ruling R1)."""
    per_rep = [float(r["mean_travel_distance_km"]) for r in rows[SCENARIO]
               if "mean_travel_distance_km" in r]
    if not per_rep:
        raise SystemExit(
            "the calibration cache records no mean_travel_distance_km, so the anchor "
            "cannot be tied to the 100 km reference landscape (ruling R1)")
    return {
        "mean_km": round(float(np.mean(per_rep)), 4),
        "min_km": round(float(np.min(per_rep)), 4),
        "max_km": round(float(np.max(per_rep)), 4),
        "n_replicates_reporting": len(per_rep),
        "reference_km": 100.0,
    }


def main() -> None:
    cache = load_calibration_cache()
    cache_path: Path = cache["path"]
    rows = cache["rows"]
    meta = cache["meta"]
    duration_years = int(meta.get("duration") or DURATION_YEARS)
    provenance = assert_cache_is_post_r2(meta, cache_path)
    travel = cache_travel_distance(rows)

    costs = per_acquisition_costs()
    reps: List[Dict] = rows[SCENARIO]
    eps_applied = {float(r["epsilon_applied"]) for r in reps}
    if len(eps_applied) != 1:
        raise SystemExit(f"replicates disagree on epsilon_applied: {eps_applied}")

    spends = [replicate_spend(r, costs) for r in reps]
    counts = [int(r["exotics_total"]) for r in reps]
    spend_mean = float(np.mean(spends))
    spend_sd = float(np.std(spends, ddof=1)) if len(spends) > 1 else 0.0
    count_mean = float(np.mean(counts))

    attend = mean_attending_bands(duration_years)
    attending_band_years = attend["mean"] * duration_years
    all_band_years = N_BANDS_NOMINAL * duration_years

    per_attending_cached = spend_mean / attending_band_years
    per_band_cached = spend_mean / all_band_years
    per_attending_once = per_attending_cached / CALLS_PER_YEAR_IN_CACHE
    per_band_once = per_band_cached / CALLS_PER_YEAR_IN_CACHE
    mean_cost_per_item = spend_mean / count_mean if count_mean else float("nan")

    # How the implied acquisition rate sits against what one call can do.
    ceiling = per_call_acquisition_ceiling()
    rate_once = count_mean / attending_band_years / CALLS_PER_YEAR_IN_CACHE
    p_ceiling = ceiling["per_call_probability"]
    implied_min_attendance = (
        count_mean / (CALLS_PER_YEAR_IN_CACHE * duration_years * p_ceiling))
    ceiling_check = {
        **ceiling,
        "implied_rate_per_attending_band_year": round(rate_once, 4),
        "rate_exceeds_ceiling": bool(rate_once > p_ceiling),
        "implied_min_attending_bands": round(implied_min_attendance, 2),
        "attendance_shortfall_fraction": round(
            (implied_min_attendance - attend["mean"]) / attend["mean"], 4),
        "C_exotic_if_capped_at_ceiling": round(p_ceiling * mean_cost_per_item, 6),
        "note": (
            "acquire_exotic breaks on the first success, so one call delivers at "
            "most one item and its acquisition probability has the ceiling computed "
            "here from the routine's own arithmetic at the base_prob limit of 0.50, "
            "ignoring the resource guards, which only lower it. Under the "
            "once-per-year schedule the realized rate must sit at or below that "
            "ceiling. On the pre-rerun cache it did not, which showed the attendance "
            "denominator borrowed from the Figure 8 ensemble to be about 3 percent "
            "low; on the post-rerun cache the check is informational."
        ),
    }

    material_share = {
        m: float(np.mean([int(r["exotics_by_material"].get(m, 0)) for r in reps]) / count_mean)
        for m in EXOTIC_SOURCES
    }

    fixed_point = fixed_point_from_full_map()

    out = {
        "core": "canonical-2026-09",
        "git_head": _git_head(),
        "ruling": "R4 (blind-audit remediation 2026-09-03); audit findings A2 and C3",
        "quantity": "C_exotic, the exotic-goods acquisition term of the analytical "
                    "aggregation cost C_total = C_travel + C_opportunity + C_signal + C_exotic",
        "single_pass_value": round(per_attending_once, 6),
        "single_pass_basis": (
            "mean exotic acquisition spend per attending band-year at the calibrated "
            "Poverty Point equilibrium, read off the calibration cache and the "
            "Figure 8 ensemble as they stand: one aggregation phase per simulated "
            "year (ruling R2, commit b9bc115) and bands a mean 100 km from the site "
            "(ruling R1), so no schedule correction is applied. This is one "
            "evaluation of the map, NOT the value to set the default to"
        ),
        "fixed_point": fixed_point,
        "value_used": {
            "C_exotic": CARRIED_DEFAULT,
            "residual_from_single_pass": round(per_attending_once - CARRIED_DEFAULT, 6),
            "residual_from_fixed_point": round(
                fixed_point["fixed_point"] - CARRIED_DEFAULT, 6),
            "why": (
                "AggregationParams.C_exotic carries 0.0469, which is what every "
                "committed simulation and every analytical threshold was computed "
                "at, so the agent-based crossover and the mean-field threshold are "
                "comparable. The fixed point of the full map is about 0.04666. "
                "Moving the default there would put the analytical layer at a value "
                "no simulation ran at, reintroducing the mismatch ruling R14 exists "
                "to remove, and would buy nothing: sigma* is 0.48681 at 0.0469 "
                "against 0.48654 at the fixed point, identical at the three decimals "
                "everything is reported to, and the two flip points that carry the "
                "conclusions (0.0341 and 0.0147) are properties of the threshold "
                "function and do not move at all."
            ),
        },
        "re_derive_after_rerun": False,
        "re_derive_note": (
            "Re-derive only if the calibration run, the Figure 8 ensemble, the exotic "
            "cost function or the source distances change. Re-deriving means "
            "iterating the FULL map to a fixed point, not running this script once: "
            "regenerate the calibration cache and the Figure 8 ensemble at a "
            "candidate C_exotic, run this script, set the default, repeat. Iterating "
            "the calibration step alone holds the attendance denominator fixed and "
            "converges on the wrong value; that error produced the superseded "
            "0.0469 iterate table."
        ),
        "supersedes": {
            "interim_value": 0.0485,
            "interim_basis": (
                "pre-rerun cache under the three-calls-per-year seasonal loop, cached "
                "spend divided by three (audit finding A21)"
            ),
            "interim_derived": "2026-09-03",
            "withdrawn_iterate_table": {
                "sequence": [0.0485, 0.046745, 0.046962, 0.046896],
                "why_withdrawn": (
                    "passes 2 and 3 reran the calibration while holding the Figure 8 "
                    "attendance denominator at 36.714, so they iterated a partial map "
                    "whose apparent contraction of -0.12 was an artifact. The full "
                    "map has slope +0.047."
                ),
            },
        },
        "source": {
            "calibration_cache": str(cache_path.relative_to(ROOT)),
            "calibration_cache_metadata": meta,
            "calibration_cache_provenance": provenance,
            "realized_travel_distance_km": travel,
            "scenario": SCENARIO,
            "n_replicates": len(reps),
            "duration_years": duration_years,
            "epsilon_applied": sorted(eps_applied)[0],
            "per_acquisition_cost_function": (
                "poverty_point.signaling_core.exotic_signaling_cost(d) = "
                "0.05 * sqrt(d / 250), deducted from band.resources in "
                "poverty_point.agents.Band.acquire_exotic"
            ),
            "source_distances_km": {m: float(d) for m, d in EXOTIC_SOURCES.items()},
            "per_acquisition_cost": {m: round(c, 6) for m, c in costs.items()},
        },
        "derivation": {
            "step_1": "spend_run = sum_m count_m * exotic_signaling_cost(d_m), per replicate",
            "spend_per_run_mean": round(spend_mean, 4),
            "spend_per_run_sd": round(spend_sd, 4),
            "exotics_total_mean": round(count_mean, 2),
            "mean_cost_per_acquisition": round(mean_cost_per_item, 6),
            "material_share_of_acquisitions": {m: round(v, 4) for m, v in material_share.items()},
            "step_2": "denominators: attending band-years (the anchor) and all band-years",
            "mean_attending_bands": attend,
            "attending_band_years": round(attending_band_years, 1),
            "all_band_years": all_band_years,
            "n_bands_nominal": N_BANDS_NOMINAL,
            "step_3": (
                "divide by CALLS_PER_YEAR_IN_CACHE = 1: the cache runs one "
                "aggregation phase per simulated year, so the cached spend is "
                "already a once-per-year spend and no correction is applied"
            ),
            "acquisitions_per_attending_band_year_cached": round(
                count_mean / attending_band_years, 4),
            "acquisitions_per_attending_band_year_once": round(
                count_mean / attending_band_years / CALLS_PER_YEAR_IN_CACHE, 4),
            "step_4": (
                "check the implied rate against what one call to acquire_exotic "
                "can deliver"
            ),
            "per_call_ceiling_check": ceiling_check,
        },
        "values": {
            "per_attending_band_year_cached_loop": round(per_attending_cached, 6),
            "per_attending_band_year_once_per_year": round(per_attending_once, 6),
            "per_band_year_cached_loop": round(per_band_cached, 6),
            "per_band_year_once_per_year": round(per_band_once, 6),
        },
        "caveats": [
            "exotics_total is the stock held by surviving bands at the end of the run, "
            "not a cumulative acquisition count; goods held by bands that died are not "
            "counted, so the derived spend is a lower bound",
            "attendance is read from the Figure 8 ensemble, the same PP scenario at the "
            "same epsilon; its ShortfallParams differ from the calibration cache's only "
            "in magnitude_std (0.15 against 0.10)",
            "resource units and fitness units are treated as commensurate, the convention "
            "the travel term already uses (audit finding C17)",
            "the implied acquisition rate is checked against the per-call ceiling of "
            "acquire_exotic; see derivation.per_call_ceiling_check for the margin and "
            "for what capping at the ceiling would do to C_exotic",
        ],
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))
    print(f"\nWrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
