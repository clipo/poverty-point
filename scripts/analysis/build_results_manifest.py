#!/usr/bin/env python3
"""Canonical results manifest for the Plan 3 manuscript rewrite.

Reads every closed-form and simulation result file the theory-paper
realignment produced and emits one document with named entries, each of
the form ``{status, value, source_file, source_key_or_method, axis}``.
``axis`` is one of ``"regional"`` (sigma vs sigma_star), ``"site"``
(sigma_site vs sigma_site_star), ``"both"`` for entries that bundle a
regional and a site quantity together (e.g. the posterior gap intervals),
or ``"n/a"`` for quantities that are not sigma-axis comparisons (e.g.
lambda_W, renovation ratios).

Entries whose source file does not yet exist, or whose source file exists
but is a genuinely incomplete background run (checked explicitly, not
inferred from file age), get ``{"status": "pending", "source_file": ...}``
with a ``note`` explaining what is missing. The script is idempotent: run
it again after the background sweep batch finishes and the pending
entries fill in automatically, with no code change required.

Does not run any simulation itself. A handful of entries are *derived*
from the canonical core via direct calls to signaling_core (documented
inline); everything else is read verbatim from existing result JSON.

Usage
-----
    .venv/bin/python scripts/analysis/build_results_manifest.py

Writes
------
    results/analysis/canonical_results_manifest.json
    results/analysis/canonical_results_manifest.md
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

# The project's single zero-crossing rule (Ruling P2-11). Every
# abm_crossover_* entry below goes through it, as do Figure 7, Figure S05
# and the memory probe, so a series cannot yield two different crossovers
# depending on which script read it.
from axis_convention import crossover, phase_space_boundary_by_epsilon  # noqa: E402,F401

from poverty_point.signaling_core import (  # noqa: E402
    AggregationParams,
    ConflictParams,
    NetworkParams,
    composite_lambda_fixed_point,
    critical_threshold,
    equilibrium_state,
    invasion_threshold,
)

OUT_DIR = ROOT / "results" / "analysis"
OUT_DIR.mkdir(parents=True, exist_ok=True)
JSON_OUT = OUT_DIR / "canonical_results_manifest.json"
MD_OUT = OUT_DIR / "canonical_results_manifest.md"


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def load_json(path: Path) -> Optional[Any]:
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def ok(value: Any, source_file: Path, source_key: str, axis: str) -> Dict[str, Any]:
    return {
        "status": "ok",
        "value": value,
        "source_file": _rel(source_file),
        "source_key_or_method": source_key,
        "axis": axis,
    }


def pending(source_file: Path, source_key: str, axis: str, note: str) -> Dict[str, Any]:
    return {
        "status": "pending",
        "source_file": _rel(source_file),
        "source_key_or_method": source_key,
        "axis": axis,
        "note": note,
    }


# The ecotone advantage every stage-3 ABM input was actually run at.
# Ruling P2-10: the site's epsilon is set from params.epsilon, and each run
# records what the model applied in epsilon_applied. A file whose declared
# "epsilon" and applied epsilon disagreed is what P2-10 existed to catch,
# so this manifest reads the applied value and never the declared one.
REQUIRED_EPSILON_APPLIED = 0.35


def require_epsilon_applied(data: Any, path: Path) -> float:
    """Return data['epsilon_applied'], aborting the build if it is missing
    or is not the canonical 0.35.

    Failing loudly is the point. A stage-3 input that silently carries a
    different applied epsilon would propagate a wrong sigma into every
    derived key in this manifest and from there into the manuscript, and it
    would do so without changing the shape of anything. Better to refuse to
    write the manifest at all.
    """
    if not isinstance(data, dict) or "epsilon_applied" not in data:
        raise SystemExit(
            f"FATAL: {_rel(path)} has no 'epsilon_applied' field. Every stage-3 "
            f"input must record the ecotone advantage the model actually ran at "
            f"(Ruling P2-10). Re-run the producing script and commit its output "
            f"before rebuilding the manifest."
        )
    applied = data["epsilon_applied"]
    if applied is None or abs(float(applied) - REQUIRED_EPSILON_APPLIED) > 1e-12:
        raise SystemExit(
            f"FATAL: {_rel(path)} was run at epsilon_applied = {applied!r}, not "
            f"{REQUIRED_EPSILON_APPLIED}. The manifest will not be written from a "
            f"stage-3 input at the wrong ecotone advantage. Re-run the producing "
            f"script at epsilon = {REQUIRED_EPSILON_APPLIED} and commit its output."
        )
    declared = data.get("epsilon")
    if declared is not None and abs(float(declared) - float(applied)) > 1e-12:
        raise SystemExit(
            f"FATAL: {_rel(path)} declares epsilon = {declared!r} but applied "
            f"{applied!r}. These must agree; the applied value is authoritative "
            f"and the declared one is what the manuscript would quote."
        )
    return float(applied)


# ABM inputs produced before the epsilon_applied field existed (that is, before
# commit bfdff70), which therefore cannot be checked by require_epsilon_applied.
# Their epsilon is correct: each producing script assigned
# sim.aggregation_site.ecotone_advantage by hand at the recorded git_head. The
# branch review's minor 7 is that the guard built to catch exactly this class of
# error does not cover the four files most likely to have carried it.
#
# Listing them here rather than saying nothing means: the gap is on the record
# with a reason, a new input cannot join it silently, and the moment any of
# these is re-run it gains epsilon_applied and audit_epsilon_coverage() starts
# enforcing 0.35 on it like everything else. Re-running them is the real fix;
# all four are expensive batches, so it is not done for its own sake.
EPSILON_GUARD_PREDATES_FIELD = {
    "price_decomposition": "epsilon assigned directly by "
                            "scripts/analysis/run_price_decomposition.py",
    "factorial_channel_ablation": "carries epsilon_base rather than a single "
                                   "applied epsilon; the ablation varies channels, not epsilon",
    "phase_space_replicated": "sweeps epsilon across the grid; per-row 'epsilon' "
                               "is the applied value for that cell",
    "phase_space_fine": "sweeps epsilon across the grid; per-row 'epsilon' is the "
                         "applied value for that cell",
}


def audit_epsilon_coverage(guarded: Dict[str, float]) -> Dict[str, Any]:
    """Record which manifest inputs the epsilon guard covers, and which it does
    not, so the gap is visible in the manifest instead of only in a review.

    `guarded` maps a short name to the applied epsilon that
    require_epsilon_applied already accepted. Any file in
    EPSILON_GUARD_PREDATES_FIELD that has since gained a top-level
    epsilon_applied field is checked here rather than left exempt.

    An exempt input is not one without an epsilon. All three carry one per row
    since the remediation rerun; what they lack is a single top-level value,
    because the factorial switches the ecotone channel off in half its cells
    and the two grids sweep epsilon. The per-input reason says which case each
    is.
    """
    unguarded_paths = {
        "price_decomposition": F_PRICE,
        "factorial_channel_ablation": F_FACTORIAL,
        "phase_space_replicated": F_PHASE_SPACE_REPLICATED,
        "phase_space_fine": F_PHASE_SPACE_FINE,
    }
    still_exempt: Dict[str, Any] = {}
    newly_guarded: Dict[str, float] = {}
    for name, path in unguarded_paths.items():
        data = load_json(path)
        if data is None:
            continue
        if isinstance(data, dict) and data.get("epsilon_applied") is not None:
            # It was re-run; hold it to the same standard as everything else.
            newly_guarded[name] = require_epsilon_applied(data, path)
            continue
        still_exempt[name] = {
            "source_file": _rel(path),
            "git_head": data.get("git_head") if isinstance(data, dict) else None,
            "reason": EPSILON_GUARD_PREDATES_FIELD[name],
        }
    return {
        "required_epsilon_applied": REQUIRED_EPSILON_APPLIED,
        "guarded_inputs": {**guarded, **newly_guarded},
        "unguarded_inputs": still_exempt,
        "note": "guarded_inputs were checked by require_epsilon_applied and "
                "aborted the build on any mismatch. unguarded_inputs are exempt "
                "for the per-input reason recorded beside each, not because they "
                "lack the field: since the remediation rerun all three carry an "
                "epsilon per row, the factorial 0.35 and 0.0 for its "
                "ecotone-off cells and the two grids one value per cell. A "
                "single top-level epsilon_applied is what they do not have, and "
                "it is what this guard checks. Any input that gains one is "
                "checked here automatically.",
    }


# ═══════════════════════════════════════════════════════════════════════
# Input paths
# ═══════════════════════════════════════════════════════════════════════

F_CANONICAL_THRESHOLD = OUT_DIR / "canonical_threshold_summary.json"
F_AXIS_AUDIT = OUT_DIR / "axis_audit.json"
F_FIGURE8 = OUT_DIR / "figure_8_ensemble.json"
F_PRICE = OUT_DIR / "price_decomposition.json"
F_MORRIS = OUT_DIR / "morris_sa_sigma_star.json"
F_PHASE_TRANSITION = ROOT / "results" / "ablation" / "phase_transition_sweep.json"
F_MEMORY_PROBE = ROOT / "results" / "ablation" / "memory_probe.json"
F_FACTORIAL = ROOT / "results" / "ablation" / "factorial_channel_ablation.json"
F_POSTERIOR = ROOT / "results" / "bayesian" / "threshold_posterior.json"
F_JOINT = ROOT / "results" / "bayesian" / "joint_parameter_uncertainty.json"
F_OAT = ROOT / "results" / "sensitivity" / "oat_sigma_star.json"
F_COUPLING = ROOT / "results" / "sensitivity" / "coupling_sensitivity.json"
F_NEAR_THRESHOLD = ROOT / "results" / "sensitivity" / "near_threshold_ablation.json"
F_SATURATION = ROOT / "results" / "sensitivity" / "restructured_saturation_test.json"
F_REGIME_WB = ROOT / "results" / "sensitivity" / "regime_switching_wb.json"
F_RENOVATION = ROOT / "results" / "sensitivity" / "renovation_ratio.json"
F_PER_EVENT = ROOT / "results" / "sensitivity" / "per_event_labor_scaling.json"
F_TIER3 = ROOT / "results" / "tier3" / "tier3_results.json"

# Not-yet-produced by the background batch (checked at run time; absent now)
F_PHASE_SPACE_REPLICATED = OUT_DIR / "phase_space_replicated.json"
F_CALIBRATION = ROOT / "results" / "calibration_replicates" / "calibration_replicates.json"
F_PHASE_SPACE_FINE = OUT_DIR / "phase_space_fine.json"
F_INITIAL_ADOPTION = ROOT / "results" / "ablation" / "initial_adoption_experiment.json"
F_PHENOLOGY = ROOT / "results" / "phenology" / "phenology_epsilon_test.json"
F_BAND_ALLOCATION = ROOT / "results" / "sensitivity" / "regional_band_allocation.json"
F_BAND_ALLOCATION_SENS = (
    ROOT / "results" / "sensitivity" / "regional_band_allocation_sensitivity.json")

PP_EPSILON = 0.35
PP_N_AGG = 25
PP_SIGMA = 0.64
WB_EPSILON = 0.43
WB_N_AGG = 8

# ═══════════════════════════════════════════════════════════════════════
# Travel distance (ruling R1)
# ═══════════════════════════════════════════════════════════════════════
#
# Audit finding A2: every analytical threshold is computed at a 100 km
# travel distance, while the simulated bands averaged 192.7 km from the
# site, so the ABM was being judged against a reference line it never ran
# at. Ruling R1 keeps 100 km as the analytical reference, states its
# empirical basis, rescales the simulated landscape so the bands' mean
# distance to the site matches it, records the realized mean in every
# output, and reports 193 km as a sensitivity.

F_SITE_COORDS = ROOT / "data" / "site_coordinates.csv"
REFERENCE_TRAVEL_DISTANCE_KM = 100.0
SENSITIVITY_TRAVEL_DISTANCE_KM = 193.0
# How far a run's realized mean distance may sit from the reference before
# the manifest refuses to be written.
TRAVEL_DISTANCE_TOLERANCE_KM = 5.0
TRAVEL_DISTANCE_FIELD = "mean_travel_distance_km"
C_EXOTIC_FIELD = "C_exotic_applied"

REFERENCE_TRAVEL_DISTANCE_BASIS = (
    "Rounded median great-circle distance from Poverty Point to the other ten "
    "Table 2 monument sites (data/site_coordinates.csv). The mean is pulled up "
    "by the two Gulf coastal sites, Claiborne and Cedarland, both about 320 km "
    "away, so the median is the reference and the mean is reported alongside it."
)


def great_circle_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km on a sphere of radius 6371.0088 km."""
    from math import asin, cos, radians, sin, sqrt
    p1, l1, p2, l2 = map(radians, (lat1, lon1, lat2, lon2))
    h = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin((l2 - l1) / 2) ** 2
    return 2 * 6371.0088 * asin(sqrt(h))


def site_distances_from_pp() -> Dict[str, Any]:
    """Distance from Poverty Point to each other Table 2 site, and their
    median and mean. The empirical basis for the 100 km reference."""
    import csv

    with open(F_SITE_COORDS) as f:
        rows = list(csv.DictReader(f))
    pp = next(r for r in rows if r["site"] == "Poverty Point")
    per_site = {
        r["site"]: great_circle_km(
            float(pp["lat"]), float(pp["lon"]), float(r["lat"]), float(r["lon"]))
        for r in rows if r["site"] != "Poverty Point"
    }
    values = np.array(sorted(per_site.values()))
    return {
        "per_site_km": {k: round(v, 2) for k, v in sorted(per_site.items(), key=lambda kv: kv[1])},
        "n_sites": int(values.size),
        "median_km": float(np.median(values)),
        "mean_km": float(np.mean(values)),
    }


# The ABM-produced inputs this manifest reads. Ruling R1 requires each to
# record the realized mean band-to-site distance of the run that produced
# it, so a threshold can never again be compared against a reference line
# the run did not use. Files written before the rerun carry no such field;
# they are reported pending rather than failing the build, so the manifest
# still builds today.
def abm_run_inputs() -> Dict[str, Path]:
    return {
        "phase_transition_sweep": F_PHASE_TRANSITION,
        "memory_probe": F_MEMORY_PROBE,
        "figure_8_ensemble": F_FIGURE8,
        "calibration_replicates": F_CALIBRATION,
        "initial_adoption_experiment": F_INITIAL_ADOPTION,
        "price_decomposition": F_PRICE,
        "factorial_channel_ablation": F_FACTORIAL,
        "phase_space_replicated": F_PHASE_SPACE_REPLICATED,
        "phase_space_fine": F_PHASE_SPACE_FINE,
    }


def _realized_travel_distance(data: Any) -> Optional[Dict[str, Any]]:
    """The run's realized mean band-to-site distance, or None if absent.

    Returns the mean, the extremes and the row counts rather than a single
    number. A grid file carries one entry per cell, and a mean over cells
    would let a file mixing runs at 50 km and 150 km average to the
    reference and pass, so the guard checks the worst row, not the mean. The
    missing-row count is returned for the same reason: a partially written
    grid file must report pending rather than pass on the rows it has.
    """
    if not isinstance(data, dict):
        return None
    if data.get(TRAVEL_DISTANCE_FIELD) is not None:
        value = float(data[TRAVEL_DISTANCE_FIELD])
        return {"mean": value, "min": value, "max": value,
                "n_rows_with_field": 1, "n_rows_missing_field": 0, "scope": "top level"}
    # Two row shapes. The grid and sweep files carry a flat "results" list;
    # the calibration cache carries "rows" keyed by scenario, each a list of
    # replicates. Without the second shape the cache reported pending forever
    # even though every one of its replicates records the field.
    for key, scope in (("results", "per row of results"),
                       ("rows", "per replicate of rows")):
        container = data.get(key)
        rows: List[Any] = []
        if isinstance(container, list):
            rows = container
        elif isinstance(container, dict):
            for group in container.values():
                if isinstance(group, list):
                    rows.extend(group)
        if not rows:
            continue
        per_row = [float(r[TRAVEL_DISTANCE_FIELD]) for r in rows
                   if isinstance(r, dict) and r.get(TRAVEL_DISTANCE_FIELD) is not None]
        if per_row:
            return {
                "mean": float(np.mean(per_row)),
                "min": float(np.min(per_row)),
                "max": float(np.max(per_row)),
                "n_rows_with_field": len(per_row),
                "n_rows_missing_field": len(rows) - len(per_row),
                "scope": scope,
            }
    return None


def audit_c_exotic_applied() -> Dict[str, Any]:
    """Hold every ABM input to the analytical layer's own exotic cost.

    Final-branch-review finding BL-8: git_head names a tree, not a parameter
    set. A run launched from a dirty working tree stamps a commit whose tree
    would not reproduce it, which is what happened to the phase-transition
    sweep, and nothing inside version control recorded the cost the batch
    actually used. Every run script now writes C_exotic_applied from the live
    parameter, and this guard aborts the build if any input disagrees with
    AggregationParams.C_exotic, so the agent-based outputs and the analytical
    thresholds cannot drift apart again without the manifest failing.

    An input that predates the field is reported pending rather than failing,
    the same discipline the epsilon and travel-distance guards use.
    """
    from poverty_point.signaling_core import AggregationParams

    expected = float(AggregationParams().C_exotic)
    checked: Dict[str, float] = {}
    pending_inputs: Dict[str, Any] = {}
    absent: Dict[str, Any] = {}
    for name, path in abm_run_inputs().items():
        data = load_json(path)
        if data is None:
            absent[name] = {"source_file": _rel(path), "reason": "not present"}
            continue
        value = data.get(C_EXOTIC_FIELD) if isinstance(data, dict) else None
        if value is None:
            pending_inputs[name] = {
                "source_file": _rel(path),
                "git_head": data.get("git_head") if isinstance(data, dict) else None,
                "note": ("predates the C_exotic_applied field; re-running the "
                         "producing script adds it, after which it is checked here"),
            }
            continue
        if abs(float(value) - expected) > 1e-12:
            raise SystemExit(
                f"C_exotic guard: {_rel(path)} was produced at C_exotic "
                f"{float(value)!r}, but the analytical default is {expected!r}. "
                f"The agent-based outputs and the thresholds are at different "
                f"parameter settings; rerun the batch or restore the default.")
        checked[name] = float(value)
    return {
        "expected_C_exotic": expected,
        "field": C_EXOTIC_FIELD,
        "checked_inputs": checked,
        "pending_inputs": pending_inputs,
        "absent_inputs": absent,
        "note": ("every ABM input's recorded C_exotic_applied must equal "
                 "AggregationParams.C_exotic exactly; the build aborts on any "
                 "mismatch. Coverage is complete when pending_inputs is empty."),
    }


def audit_travel_distance() -> Dict[str, Any]:
    """Hold every stage-3-class ABM input to the R1 reference distance.

    A run whose realized mean band-to-site distance sits more than
    TRAVEL_DISTANCE_TOLERANCE_KM from the reference aborts the build, for
    the same reason the epsilon guard aborts it: the mismatch would
    propagate into every derived key without changing the shape of
    anything. The check is on the furthest row, not the mean over rows, so a
    grid file whose cells straddle the reference cannot average its way
    through. An input that carries no such field, or carries it on only some
    of its rows, is reported pending, so the manifest still builds from the
    pre-rerun files; the moment the rerun writes the field everywhere, it is
    checked here like everything else.
    """
    checked: Dict[str, Any] = {}
    pending_inputs: Dict[str, Any] = {}
    absent: Dict[str, str] = {}
    for name, path in abm_run_inputs().items():
        data = load_json(path)
        if data is None:
            absent[name] = _rel(path)
            continue
        realized = _realized_travel_distance(data)
        head = data.get("git_head") if isinstance(data, dict) else None
        if realized is None:
            pending_inputs[name] = {
                "source_file": _rel(path),
                "git_head": head,
                "note": f"no '{TRAVEL_DISTANCE_FIELD}' field; predates the ruling-R1 "
                        f"landscape rescale and rerun",
            }
            continue
        if realized["n_rows_missing_field"]:
            pending_inputs[name] = {
                "source_file": _rel(path),
                "git_head": head,
                "note": f"only {realized['n_rows_with_field']} of "
                        f"{realized['n_rows_with_field'] + realized['n_rows_missing_field']} "
                        f"rows carry '{TRAVEL_DISTANCE_FIELD}'; a partially written file is "
                        f"not checked on the rows it happens to have",
            }
            continue
        worst = max(abs(realized["min"] - REFERENCE_TRAVEL_DISTANCE_KM),
                    abs(realized["max"] - REFERENCE_TRAVEL_DISTANCE_KM))
        if worst > TRAVEL_DISTANCE_TOLERANCE_KM:
            raise SystemExit(
                f"FATAL: {_rel(path)} records a mean band-to-site distance ranging over "
                f"{realized['min']:.1f} to {realized['max']:.1f} km ({realized['scope']}), "
                f"more than {TRAVEL_DISTANCE_TOLERANCE_KM:g} km from the analytical reference "
                f"of {REFERENCE_TRAVEL_DISTANCE_KM:g} km (ruling R1). Every threshold in this "
                f"manifest is computed at the reference distance, so a run at a different "
                f"distance would be compared against a line it never used (audit finding A2). "
                f"Re-run the producing script on the rescaled landscape."
            )
        checked[name] = realized
    return {
        "reference_km": REFERENCE_TRAVEL_DISTANCE_KM,
        "tolerance_km": TRAVEL_DISTANCE_TOLERANCE_KM,
        "field": TRAVEL_DISTANCE_FIELD,
        "checked_inputs": checked,
        "pending_inputs": pending_inputs,
        "absent_inputs": absent,
        "note": "checked_inputs recorded a realized mean band-to-site distance within "
                "tolerance of the reference on every row and would have aborted the build "
                "otherwise; the check is on the furthest row, not the mean over rows. "
                "pending_inputs either predate the ruling-R1 rerun and carry no such field, "
                "or carry it on only some rows; neither is yet enforced. The guard becomes "
                "complete when pending_inputs is empty.",
    }


def build() -> Dict[str, Any]:
    manifest: Dict[str, Any] = {}
    # Applied epsilon of each input the guard checks, collected as we go and
    # reported at the end under epsilon_guard_coverage.
    guarded_epsilons: Dict[str, float] = {}

    # ── sigma*(eps), sigma_site*(eps), sigma*_inv(phi), phi*(sigma), lambda_W,
    # C_model, PP equilibrium diagnostics: all copied verbatim from the
    # canonical closed-form summary (scripts/analysis/canonical_threshold_table.py).
    ct = load_json(F_CANONICAL_THRESHOLD)
    if ct is None:
        note = "canonical_threshold_table.py has not been run"
        for key in ("sigma_star_by_epsilon", "sigma_site_star_by_epsilon",
                    "invasion_threshold_by_phi", "critical_adoption_fraction_by_sigma",
                    "lambda_W_pp", "C_model_pp", "pp_equilibrium_M_g",
                    "pp_equilibrium_k_agg", "pp_equilibrium_k_eff",
                    "pp_equilibrium_alpha_eff", "pp_equilibrium_beta_eff",
                    "pp_equilibrium_r"):
            manifest[key] = pending(F_CANONICAL_THRESHOLD, key, "n/a", note)
    else:
        manifest["sigma_star_by_epsilon"] = ok(
            ct["sigma_star_by_epsilon"], F_CANONICAL_THRESHOLD, "sigma_star_by_epsilon", "regional")
        manifest["sigma_site_star_by_epsilon"] = ok(
            ct["sigma_site_star_by_epsilon"], F_CANONICAL_THRESHOLD, "sigma_site_star_by_epsilon", "site")
        manifest["sigma_star_inv_by_phi"] = ok(
            ct["invasion_threshold_by_phi"], F_CANONICAL_THRESHOLD, "invasion_threshold_by_phi", "regional")
        manifest["phi_star_by_sigma"] = ok(
            ct["critical_adoption_fraction_by_sigma"], F_CANONICAL_THRESHOLD,
            "critical_adoption_fraction_by_sigma", "n/a")
        eq = ct["pp_scenario_equilibrium"]
        manifest["lambda_W_pp"] = ok(eq["lambda_W"], F_CANONICAL_THRESHOLD,
                                      "pp_scenario_equilibrium.lambda_W", "n/a")
        manifest["C_model_pp"] = ok(eq["C_model"], F_CANONICAL_THRESHOLD,
                                     "pp_scenario_equilibrium.C_model", "n/a")
        for k in ("M_g", "k_agg", "k_eff", "alpha_eff", "beta_eff", "r"):
            manifest[f"pp_equilibrium_{k}"] = ok(
                eq[k], F_CANONICAL_THRESHOLD, f"pp_scenario_equilibrium.{k}", "n/a")

    # ── Derived (computed at run time via signaling_core), per task brief ──
    ct_w0_zero = critical_threshold(epsilon=PP_EPSILON, n_agg=PP_N_AGG,
                                     conf_params=ConflictParams(w0=0.0))
    manifest["sigma_star_w0_zero"] = ok(
        ct_w0_zero["sigma_star"], Path("computed"),
        "critical_threshold(epsilon=0.35, n_agg=25, conf_params=ConflictParams(w0=0.0))['sigma_star']",
        "regional")

    eq_pp = equilibrium_state(PP_SIGMA, n_bands=PP_N_AGG)
    r_pp = eq_pp["r"]
    w0_default = ConflictParams().w0
    war_avoidance_advantage_pp = w0_default * PP_SIGMA * r_pp
    manifest["war_avoidance_advantage_pp"] = ok(
        war_avoidance_advantage_pp, Path("computed"),
        "w0 * sigma * r, sigma=0.64, w0=ConflictParams().w0=0.30, "
        "r=equilibrium_state(0.64, n_bands=25)['r']", "n/a")

    comp = composite_lambda_fixed_point(PP_SIGMA)
    lam_W = comp["lambda_W"]
    lam_composite = comp["lambda_composite"]
    manifest["composite_vs_lambda_W"] = ok(
        {
            "lambda_W": lam_W,
            "lambda_composite": lam_composite,
            "relative_difference": (lam_composite - lam_W) / lam_W,
            "converged": comp["converged"],
            "iterations": comp["iterations"],
        },
        Path("computed"),
        "composite_lambda_fixed_point(0.64); relative_difference = "
        "(lambda_composite - lambda_W) / lambda_W", "n/a")

    # ── PP / WB ratio_regional (already computed, from axis_audit.py) ──
    aa = load_json(F_AXIS_AUDIT)
    if aa is None:
        manifest["pp_ratio_regional"] = pending(F_AXIS_AUDIT, "pp.ratio_regional", "regional",
                                                 "axis_audit.py has not been run")
        manifest["wb_sigma_star_eps043_n8"] = pending(F_AXIS_AUDIT, "wb.sigma_star", "regional",
                                                        "axis_audit.py has not been run")
        manifest["wb_ratio_regional"] = pending(F_AXIS_AUDIT, "wb.ratio_regional", "regional",
                                                 "axis_audit.py has not been run")
    else:
        manifest["pp_ratio_regional"] = ok(aa["pp"]["ratio_regional"], F_AXIS_AUDIT,
                                            "pp.ratio_regional", "regional")
        manifest["wb_sigma_star_eps043_n8"] = ok(aa["wb"]["sigma_star"], F_AXIS_AUDIT,
                                                  "wb.sigma_star", "regional")
        manifest["wb_sigma_site_star_eps043_n8"] = ok(aa["wb"]["sigma_site_star"], F_AXIS_AUDIT,
                                                        "wb.sigma_site_star", "site")
        manifest["wb_ratio_regional"] = ok(aa["wb"]["ratio_regional"], F_AXIS_AUDIT,
                                            "wb.ratio_regional", "regional")

    # ── ABM phase-transition crossovers (both modes, both axes) and
    # saturation dominance, from the n=20 signal-conditional sweep. Requires
    # the sweep to be complete for BOTH modes across ALL targets; the sweep
    # is a live background run, so completeness is checked explicitly. ──
    pts = load_json(F_PHASE_TRANSITION)
    abm_keys = [
        "abm_crossover_regional_signal", "abm_crossover_regional_random",
        "abm_crossover_site_signal", "abm_crossover_site_random",
        "abm_saturation_dominance_signal", "abm_saturation_dominance_random",
    ]
    if pts is None:
        note = "signal_conditional_ablation_sweep.py has not been run"
        for key in abm_keys:
            axis = "regional" if "regional" in key else ("site" if "site" in key else "n/a")
            manifest[key] = pending(F_PHASE_TRANSITION, key, axis, note)
    else:
        targets = pts["sigma_site_targets"]
        n_reps = pts["n_replicates"]
        signal_complete = all(len(pts["dominance_signal"].get(str(t), [])) >= n_reps for t in targets)
        random_complete = all(len(pts["dominance_random"].get(str(t), [])) >= n_reps for t in targets)
        completion_note = (
            f"signal mode: {sum(len(pts['dominance_signal'].get(str(t), [])) >= n_reps for t in targets)}"
            f"/{len(targets)} targets at n={n_reps} reps; "
            f"random mode: {sum(len(pts['dominance_random'].get(str(t), [])) >= n_reps for t in targets)}"
            f"/{len(targets)} targets at n={n_reps} reps "
            f"(mid-run background batch; rerun this script once it finishes)"
        )

        sigma_star_regional = float(pts["sigma_star_regional"])
        # Applied, not declared (Ruling P2-10); aborts the build on a mismatch.
        sweep_epsilon = require_epsilon_applied(pts, F_PHASE_TRANSITION)
        guarded_epsilons["phase_transition_sweep"] = sweep_epsilon

        if signal_complete:
            sig_means = np.array([np.mean(pts["dominance_signal"][str(t)]) for t in targets])
            sig_sigma_regional = np.array(
                [np.mean(pts["mean_sigma_regional_signal"][str(t)]) for t in targets])
            sig_sigma_site_nominal = np.array(targets, dtype=float)
            cross_sig_regional = crossover(sig_sigma_regional, sig_means)
            manifest["abm_crossover_regional_signal"] = ok(
                cross_sig_regional, F_PHASE_TRANSITION,
                "crossover(mean(mean_sigma_regional_signal[t]), mean(dominance_signal[t]))",
                "regional")
            # Site-axis crossover = regional crossover * (1 - epsilon), matching
            # create_figure_07_phase_transition.py (cross_sig_site =
            # cross_sig_regional * (1 - epsilon)) and the sigma_site* = sigma*(1-eps)
            # convention: realized regional sigma differs from the nominal
            # sigma_site target because of the ABM's CV adjustment, so
            # interpolating dominance against the nominal target directly is a
            # different (less defensible) number than scaling the regional
            # crossover.
            manifest["abm_crossover_site_signal"] = ok(
                (cross_sig_regional * (1.0 - sweep_epsilon)) if cross_sig_regional is not None else None,
                F_PHASE_TRANSITION,
                "regional crossover on realized mean_sigma_regional × (1 - epsilon)", "site")
            manifest["abm_crossover_site_nominal_signal"] = ok(
                crossover(sig_sigma_site_nominal, sig_means), F_PHASE_TRANSITION,
                "DIAGNOSTIC ONLY: crossover(sigma_site_targets, mean(dominance_signal[t])); "
                "interpolates against the nominal sweep target rather than realized "
                "regional sigma * (1-eps); prefer abm_crossover_site_signal", "site")
            manifest["abm_saturation_dominance_signal"] = ok(
                float(sig_means[np.argmax(targets)]), F_PHASE_TRANSITION,
                f"mean(dominance_signal[{max(targets)}])", "site")
        else:
            for key in ("abm_crossover_regional_signal", "abm_crossover_site_signal",
                        "abm_crossover_site_nominal_signal", "abm_saturation_dominance_signal"):
                axis = "regional" if "regional" in key else "site"
                manifest[key] = pending(F_PHASE_TRANSITION, key, axis, completion_note)

        if random_complete:
            rand_means = np.array([np.mean(pts["dominance_random"][str(t)]) for t in targets])
            rand_sigma_regional = np.array(
                [np.mean(pts["mean_sigma_regional_random"][str(t)]) for t in targets])
            rand_sigma_site_nominal = np.array(targets, dtype=float)
            cross_rnd_regional = crossover(rand_sigma_regional, rand_means)
            manifest["abm_crossover_regional_random"] = ok(
                cross_rnd_regional, F_PHASE_TRANSITION,
                "crossover(mean(mean_sigma_regional_random[t]), mean(dominance_random[t]))",
                "regional")
            manifest["abm_crossover_site_random"] = ok(
                (cross_rnd_regional * (1.0 - sweep_epsilon)) if cross_rnd_regional is not None else None,
                F_PHASE_TRANSITION,
                "regional crossover on realized mean_sigma_regional × (1 - epsilon)", "site")
            manifest["abm_crossover_site_nominal_random"] = ok(
                crossover(rand_sigma_site_nominal, rand_means), F_PHASE_TRANSITION,
                "DIAGNOSTIC ONLY: crossover(sigma_site_targets, mean(dominance_random[t])); "
                "interpolates against the nominal sweep target rather than realized "
                "regional sigma * (1-eps); prefer abm_crossover_site_random", "site")
            manifest["abm_saturation_dominance_random"] = ok(
                float(rand_means[np.argmax(targets)]), F_PHASE_TRANSITION,
                f"mean(dominance_random[{max(targets)}])", "site")
        else:
            for key in ("abm_crossover_regional_random", "abm_crossover_site_random",
                        "abm_crossover_site_nominal_random", "abm_saturation_dominance_random"):
                axis = "regional" if "regional" in key else "site"
                manifest[key] = pending(F_PHASE_TRANSITION, key, axis, completion_note)

        manifest["abm_sigma_star_regional_reference"] = ok(
            sigma_star_regional, F_PHASE_TRANSITION, "sigma_star_regional", "regional")

    # ── Memory-adjustment probe (Task 9, Ruling P3-8): crossover with
    # Band.decide_strategy's +/-0.05 memory-history nudge switched off
    # (SimulationParameters.memory_adjustment = 0.0). Signal-conditional
    # partner formation only, n=10 reps/target vs the memory-on sweep's
    # n=20 reps/target (scripts/analysis/run_memory_probe.py). Per
    # task-9-review.md (commit 259d3bb review): the point shift between
    # memory-off and memory-on crossovers is NOT resolved from sampling
    # noise at n=10, so this entry carries the bootstrap 95% CIs computed
    # by run_memory_probe.py (20,000 resamples of the two targets, 0.28
    # and 0.32, that bracket the sign change) alongside the point values,
    # rather than reporting the shift as a bare, apparently-precise
    # number. The point crossovers themselves are recomputed here from the
    # probe's raw per-cell dominance/mean_sigma_regional arrays using this
    # module's own crossover(), rather than trusting the probe's stored
    # crossover_regional/crossover_site verbatim. Since Ruling P2-11 both
    # import the one shared rule (axis_convention.crossover), so the two
    # necessarily agree; recomputing here still keeps the manifest's value
    # traceable to the probe's raw per-cell arrays. The bootstrap CI/shift
    # fields are NOT recomputed here -- they require the seeded 20,000-
    # resample procedure documented in run_memory_probe.py's
    # bootstrap_crossover_shift(), and are read through verbatim from
    # memory_probe.json to avoid a second, potentially drifting
    # implementation of that procedure. ──
    memory_on_regional_crossover = None
    memory_on_site_crossover = None
    _abm_sig_entry = manifest.get("abm_crossover_regional_signal")
    if _abm_sig_entry is not None and _abm_sig_entry.get("status") == "ok":
        memory_on_regional_crossover = _abm_sig_entry.get("value")
    _abm_sig_site_entry = manifest.get("abm_crossover_site_signal")
    if _abm_sig_site_entry is not None and _abm_sig_site_entry.get("status") == "ok":
        memory_on_site_crossover = _abm_sig_site_entry.get("value")

    mp = load_json(F_MEMORY_PROBE)
    if mp is None:
        note = "run_memory_probe.py has not been run"
        manifest["abm_memory_probe"] = pending(F_MEMORY_PROBE, "abm_memory_probe", "regional", note)
    else:
        mp_targets = mp["sigma_site_targets"]
        mp_n_reps = mp["n_replicates"]
        mp_complete = all(len(mp["dominance"].get(str(t), [])) >= mp_n_reps for t in mp_targets)
        if not mp_complete:
            note = (
                f"memory probe incomplete: "
                f"{sum(len(mp['dominance'].get(str(t), [])) >= mp_n_reps for t in mp_targets)}"
                f"/{len(mp_targets)} targets at n={mp_n_reps} reps "
                f"(rerun this script once run_memory_probe.py finishes)"
            )
            manifest["abm_memory_probe"] = pending(F_MEMORY_PROBE, "abm_memory_probe", "regional", note)
        else:
            mp_means = np.array([np.mean(mp["dominance"][str(t)]) for t in mp_targets])
            mp_sigma_regional = np.array([np.mean(mp["mean_sigma_regional"][str(t)]) for t in mp_targets])
            cross_regional_off = crossover(mp_sigma_regional, mp_means)
            mp_epsilon = require_epsilon_applied(mp, F_MEMORY_PROBE)
            guarded_epsilons["memory_probe"] = mp_epsilon
            cross_site_off = (cross_regional_off * (1.0 - mp_epsilon)) if cross_regional_off is not None else None
            sigma_star_regional_mp = float(mp["sigma_star_regional"])
            sigma_site_star_mp = float(mp["sigma_site_star"])

            shift_vs_memory_on = (
                (cross_regional_off - memory_on_regional_crossover)
                if (cross_regional_off is not None and memory_on_regional_crossover is not None)
                else None
            )
            shift_site_vs_memory_on = (
                (cross_site_off - memory_on_site_crossover)
                if (cross_site_off is not None and memory_on_site_crossover is not None)
                else None
            )
            shift_vs_analytical = (
                (cross_regional_off - sigma_star_regional_mp)
                if cross_regional_off is not None else None
            )
            shift_site_vs_analytical = (
                (cross_site_off - sigma_site_star_mp)
                if cross_site_off is not None else None
            )

            # M7 (task-9-review.md Re-review 1): read the memory-on sweep's
            # own n_replicates rather than hard-coding 20, so this stays
            # correct if the sweep's replicate count ever changes. `pts` is
            # the same phase_transition_sweep.json dict loaded earlier in
            # this build() call for the abm_crossover_* entries.
            n_reps_memory_on = pts.get("n_replicates") if pts is not None else None

            has_bootstrap = "crossover_regional_ci95" in mp
            if not has_bootstrap:
                note = (
                    "run_memory_probe.py has not computed the bootstrap CI yet "
                    "(crossover_regional_ci95 absent from memory_probe.json); "
                    "point crossovers/shifts below are NOT yet accompanied by an "
                    "uncertainty interval and should not be quoted as resolved "
                    "(see task-9-review.md B1)"
                )
            else:
                off_sd = mp.get("crossover_regional_sd_bootstrap")
                on_sd = mp.get("crossover_regional_memory_on_sd_bootstrap")
                sd_ratio_note = (
                    f"the memory-off crossover's bootstrap sd ({off_sd:.5f}) is "
                    f"about {off_sd / on_sd:.2g}x the memory-on sweep's ({on_sd:.5f})"
                    if (off_sd is not None and on_sd) else
                    "the memory-off crossover's bootstrap sd is not directly comparable "
                    "to a memory-on sd (not recorded)"
                )
                note = (
                    f"bootstrap ({mp.get('bootstrap_method', 'n/a')}): "
                    f"{mp.get('bootstrap_n_resamples', 'n/a')} resamples, "
                    f"seed {mp.get('bootstrap_seed', 'n/a')}; every one of the ten "
                    f"cells is resampled and the crossover is located by scanning the "
                    f"whole resampled series (not a fixed bracket pair; see Ruling "
                    f"P2-9, task-9-review.md Re-review 1); memory-off n={mp_n_reps} "
                    f"reps/cell vs memory-on n={n_reps_memory_on if n_reps_memory_on is not None else 'unknown'} "
                    f"reps/cell (M4) -- {sd_ratio_note}, so the shift's CI is "
                    f"dominated by the smaller-n probe, not by any real effect. "
                    f"{mp.get('bootstrap_note', '')}"
                ).strip()

            manifest["abm_memory_probe"] = ok(
                {
                    "crossover_regional_memory_off": cross_regional_off,
                    "crossover_site_memory_off": cross_site_off,
                    "crossover_regional_memory_on": memory_on_regional_crossover,
                    "crossover_site_memory_on": memory_on_site_crossover,
                    "sigma_star_regional": sigma_star_regional_mp,
                    "sigma_site_star": sigma_site_star_mp,
                    "shift_vs_memory_on": shift_vs_memory_on,
                    "shift_site_vs_memory_on": shift_site_vs_memory_on,
                    "shift_vs_analytical": shift_vs_analytical,
                    "shift_site_vs_analytical": shift_site_vs_analytical,
                    "crossover_regional_ci95": mp.get("crossover_regional_ci95"),
                    "crossover_site_ci95": mp.get("crossover_site_ci95"),
                    "shift_regional_ci95": mp.get("shift_regional_vs_memory_on_ci95"),
                    "p_shift_le_0": mp.get("p_shift_regional_le_0"),
                    "n_replicates_memory_off": mp_n_reps,
                    "n_replicates_memory_on": n_reps_memory_on,
                    "note": note,
                },
                F_MEMORY_PROBE,
                "crossover(mean(mean_sigma_regional[t]), mean(dominance[t])) recomputed from "
                "memory_probe.json's raw per-cell arrays; CI/shift fields read verbatim from "
                "memory_probe.json's bootstrap_crossover_shift() output; comparators are "
                "abm_crossover_regional_signal/abm_crossover_site_signal (memory-on, computed "
                "above in this same build()) and sigma_star_regional/sigma_site_star",
                "regional",
            )

    # ── Ablation shift (S-channel / no-stock ablation) ──
    nt = load_json(F_NEAR_THRESHOLD)
    sat = load_json(F_SATURATION)
    if nt is None:
        manifest["ablation_shift_abs"] = pending(F_NEAR_THRESHOLD, "threshold_shift", "regional",
                                                  "near_threshold_ablation.py has not been run")
    else:
        manifest["ablation_shift_abs"] = ok(nt["threshold_shift"], F_NEAR_THRESHOLD,
                                             "threshold_shift", "regional")
        manifest["ablation_sigma_star_full"] = ok(nt["sigma_star_full"], F_NEAR_THRESHOLD,
                                                    "sigma_star_full", "regional")
        manifest["ablation_sigma_star_nostock"] = ok(nt["sigma_star_nostock"], F_NEAR_THRESHOLD,
                                                       "sigma_star_nostock", "regional")
    if sat is None:
        manifest["ablation_shift_pct"] = pending(F_SATURATION, "rows[0].threshold_shift_pct", "regional",
                                                  "restructured_saturation_test.py has not been run")
    else:
        manifest["ablation_shift_pct"] = ok(sat["rows"][0]["threshold_shift_pct"], F_SATURATION,
                                             "rows[0].threshold_shift_pct", "regional")

    # ── Phase-space boundary summary: needs the replicated and fine grids,
    # neither of which exists yet (background batch). ──
    ps_rep = load_json(F_PHASE_SPACE_REPLICATED)
    if ps_rep is None:
        manifest["phase_space_boundary_by_epsilon"] = pending(
            F_PHASE_SPACE_REPLICATED, "results (per-cell target_sigma, epsilon, rep, dominance)",
            "regional", "run_phase_space_replicated.py has not produced this file yet")
    else:
        # Realized regional axis, via the shared implementation that
        # create_figure_09_phase_space_replicated.py::boundary_by_epsilon also
        # calls. This key previously crossed dominance against the nominal
        # target_sigma, which put it 0.015-0.017 above the boundary Figure 9
        # plots under the same name and inflated the ABM's offset from
        # sigma* from about +0.039 to about +0.055 (branch review B2).
        manifest["phase_space_boundary_by_epsilon"] = ok(
            phase_space_boundary_by_epsilon(ps_rep["results"]),
            F_PHASE_SPACE_REPLICATED,
            "axis_convention.phase_space_boundary_by_epsilon(results): per-epsilon "
            "crossover of mean(dominance) against the realized regional sigma of "
            "each target_sigma column (mean of mean_sigma_regional over all epsilon "
            "rows and replicates), identical to Figure 9's plotted boundary",
            "regional")

    ps_fine = load_json(F_PHASE_SPACE_FINE)
    if ps_fine is None:
        manifest["phase_space_fine_boundary_by_epsilon"] = pending(
            F_PHASE_SPACE_FINE, "results (per-cell target_sigma, epsilon, dominance)",
            "regional", "run_fine_phase_space.py has not produced this file yet")
    else:
        # Same realized axis as the replicated grid above. The fine grid has a
        # single replicate per cell, which the shared function handles: a cell
        # mean over one value is that value.
        boundary_by_eps = phase_space_boundary_by_epsilon(ps_fine["results"])
        manifest["phase_space_fine_boundary_by_epsilon"] = ok(
            boundary_by_eps, F_PHASE_SPACE_FINE,
            "axis_convention.phase_space_boundary_by_epsilon(results): per-epsilon "
            "crossover of dominance against the realized regional sigma of each "
            "target_sigma column (single replicate per cell)", "regional")

    # ── Figure 8 ensemble medians and envelopes ──
    fig8 = load_json(F_FIGURE8)
    if fig8 is None:
        manifest["fig8_ensemble_summary"] = pending(F_FIGURE8, "results", "n/a",
                                                      "run_figure_8_ensemble.py has not been run")
    else:
        fig8_epsilon = require_epsilon_applied(fig8, F_FIGURE8)
        guarded_epsilons["figure_8_ensemble"] = fig8_epsilon
        reps = fig8["results"]
        years = np.array(reps[0]["years"])
        dom = np.array([r["dominance"] for r in reps])
        mon = np.array([r["monument"] for r in reps])
        agg = np.array([r["agg_size"] for r in reps])
        post = years >= 100
        manifest["fig8_ensemble_summary"] = ok(
            {
                "n_reps": fig8["n_reps"],
                "dominance_median_postburn": float(np.median(dom[:, post])),
                "dominance_p10_postburn": float(np.percentile(dom[:, post], 10)),
                "dominance_p90_postburn": float(np.percentile(dom[:, post], 90)),
                "dominance_median_final_year": float(np.median(dom[:, -1])),
                "dominance_p10_final_year": float(np.percentile(dom[:, -1], 10)),
                "dominance_p90_final_year": float(np.percentile(dom[:, -1], 90)),
                "monument_median_final_year": float(np.median(mon[:, -1])),
                "monument_p10_final_year": float(np.percentile(mon[:, -1], 10)),
                "monument_p90_final_year": float(np.percentile(mon[:, -1], 90)),
                "agg_size_median_final_year": float(np.median(agg[:, -1])),
                "agg_size_p10_final_year": float(np.percentile(agg[:, -1], 10)),
                "agg_size_p90_final_year": float(np.percentile(agg[:, -1], 90)),
                # The three quantities create_figure_08_temporal_dynamics_
                # ensemble.py prints and the caption quotes, on that script's
                # convention: the worst single replicate-year after burn-in,
                # and the min-to-max span of the final year across replicates
                # (a span, not a percentile interval).
                "dominance_min_postburn": float(dom[:, post].min()),
                "monument_final_year_min": float(mon[:, -1].min()),
                "monument_final_year_max": float(mon[:, -1].max()),
                "agg_size_final_year_min": float(agg[:, -1].min()),
                "agg_size_final_year_max": float(agg[:, -1].max()),
                "epsilon_applied": fig8_epsilon,
            },
            F_FIGURE8,
            "median/10th/90th percentile across reps of results[*].dominance, "
            ".monument, .agg_size at year>=100 (post-burn) and at the final year; "
            "dominance_min_postburn = min single replicate-year at year>=100; "
            "monument/agg_size _final_year_min/_max = min-to-max across reps at "
            "the final year, matching the Figure 8 script's printout",
            "n/a")

    # ── Factorial channel-ablation main effects ──
    fac = load_json(F_FACTORIAL)
    if fac is None:
        manifest["factorial_main_effects"] = pending(F_FACTORIAL, "results", "n/a",
                                                       "factorial channel ablation has not been run")
    else:
        channels = fac["channels"]
        rows = fac["results"]
        effects = {}
        for ch in channels:
            on_vals = [row["dominance"] for row in rows if row[ch]]
            off_vals = [row["dominance"] for row in rows if not row[ch]]
            effects[ch] = {
                "mean_dominance_on": float(np.mean(on_vals)),
                "mean_dominance_off": float(np.mean(off_vals)),
                "main_effect": float(np.mean(on_vals) - np.mean(off_vals)),
                "meaning": fac["channel_meaning"].get(ch),
            }
        manifest["factorial_main_effects"] = ok(
            effects, F_FACTORIAL,
            "mean(dominance | channel on) - mean(dominance | channel off), "
            "averaged over the other three channels (full 2^4 design)", "n/a")

    # ── Price equation S(t) means per scenario ──
    price = load_json(F_PRICE)
    if price is None:
        manifest["price_S_by_scenario"] = pending(F_PRICE, "scenarios", "n/a",
                                                    "price decomposition has not been run")
    else:
        s_means = {}
        for name, sc in price["scenarios"].items():
            vals = [rep["mean_selection_post_burn"] for rep in sc["reps"]]
            # Person-weighted Price terms (added 2026-09-10; audit finding 1).
            # Older result files predate them and simply omit the keys.
            sp = [rep.get("mean_selection_person_post_burn") for rep in sc["reps"]]
            tp = [rep.get("mean_transmission_person_post_burn") for rep in sc["reps"]]
            sums = [rep.get("sum_selection_person_post_burn") for rep in sc["reps"]]
            s_means[name] = {
                "sigma_target": sc["sigma_target"],
                "mean_sigma_regional": sc["mean_sigma_regional"],
                "mean_S_person": float(np.mean(sp)) if all(v is not None for v in sp) else None,
                "sd_S_person": float(np.std(sp, ddof=1)) if all(v is not None for v in sp) and len(sp) > 1 else None,
                "mean_T_person": float(np.mean(tp)) if all(v is not None for v in tp) else None,
                "median_cum_S_person": float(np.median(sums)) if all(v is not None for v in sums) else None,
                "mean_selection_post_burn": float(np.mean(vals)),
                "sd_selection_post_burn": float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0,
                "n_reps": len(vals),
            }
        manifest["price_S_by_scenario"] = ok(
            s_means, F_PRICE,
            "mean over reps of scenarios[name].reps[*].mean_selection_post_burn", "n/a")

    # ── OAT top swings (top four) ──
    oat = load_json(F_OAT)
    if oat is None:
        manifest["oat_top_swings"] = pending(F_OAT, "rows", "regional",
                                              "oat_sensitivity_table.py has not been run")
    else:
        rows = sorted(oat["rows"], key=lambda r: r["swing"], reverse=True)[:4]
        manifest["oat_top_swings"] = ok(
            {
                "baseline_sigma_star": oat["baseline_sigma_star"],
                "baseline_sigma_site_star": oat["baseline_sigma_site_star"],
                "top_four": rows,
            },
            F_OAT, "rows sorted by swing descending, top 4", "regional")

    # ── Morris mu* ranking (top three) ──
    morris = load_json(F_MORRIS)
    if morris is None:
        manifest["morris_top"] = pending(F_MORRIS, "summary", "regional",
                                          "run_morris_sa.py has not been run")
    else:
        summary = morris["summary"]
        top = sorted(summary.items(), key=lambda kv: kv[1]["mu_star"], reverse=True)[:3]
        manifest["morris_top"] = ok(
            {name: stats for name, stats in top},
            F_MORRIS, "summary items sorted by mu_star descending, top 3", "regional")

    # ── Coupling-form thresholds ──
    coup = load_json(F_COUPLING)
    if coup is None:
        manifest["coupling_thresholds"] = pending(F_COUPLING, "(multiplicative, additive, hazard)",
                                                    "regional", "coupling_sensitivity.py has not been run")
    else:
        manifest["coupling_thresholds"] = ok(coup, F_COUPLING,
                                              "multiplicative / additive / hazard sigma_star", "regional")

    # ── Posterior P(above) under each prior (regional axis) + gap intervals
    # on both axes; axis label is "both" since each entry carries regional
    # and site quantities together ──
    post = load_json(F_POSTERIOR)
    if post is None:
        manifest["threshold_posterior_by_prior"] = pending(
            F_POSTERIOR, "rubric / flat / gis_mixture", "both",
            "bayesian_threshold_posterior.py has not been run")
    else:
        by_prior = {}
        for prior in ("rubric", "flat", "gis_mixture"):
            p = post[prior]
            by_prior[prior] = {
                "P_above_threshold_regional": p["P_above_threshold"],
                "gap_regional_mean": p["gap_regional"]["mean"],
                "gap_regional_ci95": p["gap_regional"]["ci95"],
                "gap_site_mean": p["gap_site"]["mean"],
                "gap_site_ci95": p["gap_site"]["ci95"],
            }
        manifest["threshold_posterior_by_prior"] = ok(
            by_prior, F_POSTERIOR,
            "{prior}.P_above_threshold (regional), {prior}.gap_regional, {prior}.gap_site",
            "both")

    joint = load_json(F_JOINT)
    if joint is None:
        manifest["joint_parameter_uncertainty"] = pending(
            F_JOINT, "P_baseline_sigma_epsilon_only / P_joint_with_5_parameters / gaps", "both",
            "joint_parameter_uncertainty.py has not been run")
    else:
        manifest["joint_parameter_uncertainty"] = ok(
            {
                "P_baseline_sigma_epsilon_only": joint["P_baseline_sigma_epsilon_only"],
                "P_joint_with_5_parameters": joint["P_joint_with_5_parameters"],
                "gap_regional": joint["gap_regional_sigma_minus_sigma_star"],
                "gap_site": joint["gap_site_sigma_site_minus_sigma_site_star"],
            },
            F_JOINT,
            "P_baseline_sigma_epsilon_only, P_joint_with_5_parameters, "
            "gap_regional_sigma_minus_sigma_star, gap_site_sigma_site_minus_sigma_site_star",
            "both")

    # ── WB numbers: regime fraction (range across the sd x persistence
    # sweep; no single cell is canonical, see script docstring) and
    # per-event scaling closure ──
    regime = load_json(F_REGIME_WB)
    if regime is None:
        manifest["wb_regime_fraction_range"] = pending(
            F_REGIME_WB, "sweep[*].fraction_above_mean", "regional",
            "regime_switching_simulation.py has not been run")
        manifest["wb_regime_overpred_factor_range"] = pending(
            F_REGIME_WB, "sweep[*].overpred_factor_mean", "n/a",
            "regime_switching_simulation.py has not been run")
    else:
        fa = [v["fraction_above_mean"] for v in regime["sweep"].values()]
        op = [v["overpred_factor_mean"] for v in regime["sweep"].values()]
        manifest["wb_regime_fraction_range"] = ok(
            {"min": min(fa), "max": max(fa),
             "n_cells": len(fa), "sd_persistence_grid": list(regime["sweep"].keys())},
            F_REGIME_WB,
            "min/max of sweep[*].fraction_above_mean across the sd x min_persistence grid",
            "regional")
        manifest["wb_regime_overpred_factor_range"] = ok(
            {"min": min(op), "max": max(op)}, F_REGIME_WB,
            "min/max of sweep[*].overpred_factor_mean across the sd x min_persistence grid",
            "n/a")

    per_event = load_json(F_PER_EVENT)
    if per_event is None:
        manifest["wb_per_event_scaling_closure"] = pending(
            F_PER_EVENT, "best_alpha", "n/a", "per_event_labor_scaling.py has not been run")
    else:
        best_alpha = per_event["best_alpha"]
        best_row = next(r for r in per_event["sweep"] if r["alpha"] == best_alpha)
        manifest["wb_per_event_scaling_closure"] = ok(
            {
                "best_alpha": best_alpha,
                "mean_log_overpred_at_best_alpha": best_row["mean_log_overpred"],
                "N_AGG_REF": per_event["N_AGG_REF"],
            },
            F_PER_EVENT,
            "best_alpha = alpha minimizing |mean_log_overpred| across the sweep", "n/a")

    # ── Renovation ratio (PP vs WB) ──
    renov = load_json(F_RENOVATION)
    if renov is None:
        manifest["renovation_ratio"] = pending(F_RENOVATION, "PP_scenario / WB_scenario_*", "n/a",
                                                "renovation_ratio.py has not been run")
    else:
        out = {}
        for scen_key, label in (("PP_scenario", "pp"),
                                 ("WB_scenario_continuous", "wb_continuous"),
                                 ("WB_scenario_episodic", "wb_episodic")):
            traj = renov[scen_key]["trajectory"]
            out[label] = {
                "cumulative_R": traj["cumulative_R"],
                "maintenance_share": traj["maintenance_share"],
            }
        manifest["renovation_ratio"] = ok(
            out, F_RENOVATION,
            "{scenario}.trajectory.cumulative_R, {scenario}.trajectory.maintenance_share",
            "n/a")

        # ── Section 6.8 traceable values (steady stock, timescale, PP 75-yr
        # maintenance share/ratio, WB episodic summary) ──
        pp = renov["PP_scenario"]
        pp_traj = pp["trajectory"]
        pp_series = pp_traj["M_g_series"]
        pp_target = 0.95 * pp["M_g_steady_state"]
        years_to_95pct = next(
            (i for i, v in enumerate(pp_series) if v >= pp_target), None
        )

        manifest["renovation_steady_stock"] = ok(
            pp["M_g_steady_state"], F_RENOVATION,
            "PP_scenario.M_g_steady_state (= I_g / delta)", "n/a")

        manifest["renovation_I_g"] = ok(
            pp["I_g_per_year"], F_RENOVATION,
            "PP_scenario.I_g_per_year", "n/a")

        manifest["renovation_years_to_95pct"] = ok(
            years_to_95pct, F_RENOVATION,
            "first index t in PP_scenario.trajectory.M_g_series where "
            "M_g_series[t] >= 0.95 * M_g_steady_state "
            "(analytic check: ln(0.05)/ln(1-delta) = 35.93 yr continuous)",
            "n/a")

        manifest["renovation_maintenance_share_75yr"] = ok(
            pp_traj["maintenance_share"], F_RENOVATION,
            "PP_scenario.trajectory.maintenance_share "
            "(cumulative_maintenance_units / cumulative_total_units over T_years=75)",
            "n/a")

        manifest["renovation_ratio_75yr"] = ok(
            pp_traj["cumulative_R"], F_RENOVATION,
            "PP_scenario.trajectory.cumulative_R "
            "(cumulative_maintenance_units / cumulative_new_units over T_years=75)",
            "n/a")

        wb_cont = renov["WB_scenario_continuous"]["trajectory"]
        wb_epi = renov["WB_scenario_episodic"]["trajectory"]
        manifest["renovation_wb_summary"] = ok(
            {
                "continuous_cumulative_R": wb_cont["cumulative_R"],
                "continuous_maintenance_share": wb_cont["maintenance_share"],
                "episodic_cumulative_R": wb_epi["cumulative_R"],
                "episodic_maintenance_share": wb_epi["maintenance_share"],
                "episodic_active_year_count": wb_epi["active_year_count"],
                "episodic_total_T_years": wb_epi["total_T_years"],
            },
            F_RENOVATION,
            "WB_scenario_continuous.trajectory.{cumulative_R,maintenance_share}; "
            "WB_scenario_episodic.trajectory.{cumulative_R,maintenance_share,"
            "active_year_count,total_T_years} (4 x 50yr episodes, 200yr gaps)",
            "n/a")

    # ── Calibration scaling factor and exotic totals (Figure 12) ──
    calib = load_json(F_CALIBRATION)
    if calib is None:
        manifest["calibration_scaling_factor_m3_per_unit"] = pending(
            F_CALIBRATION, "scaling_factor_m3_per_unit", "n/a",
            "create_figure_12_calibration.py has not produced this file yet "
            "(part of the background batch)")
        manifest["calibration_exotic_totals"] = pending(
            F_CALIBRATION, "pp_exotics_total_mean / pp_exotics_total_sd", "n/a",
            "create_figure_12_calibration.py has not produced this file yet "
            "(part of the background batch)")
    else:
        calib_epsilon = require_epsilon_applied(calib, F_CALIBRATION)
        guarded_epsilons["calibration_replicates"] = calib_epsilon
        manifest["calibration_scaling_factor_m3_per_unit"] = ok(
            calib["scaling_factor_m3_per_unit"], F_CALIBRATION,
            "scaling_factor_m3_per_unit", "n/a")
        pp_reps = calib["rows"]["poverty_point"]
        pp_units = np.array([r["monument_units"] for r in pp_reps], dtype=float)
        manifest["calibration_exotic_totals"] = ok(
            {
                "pp_exotics_total_mean": calib["pp_exotics_total_mean"],
                "pp_exotics_total_sd": calib["pp_exotics_total_sd"],
                "pp_monument_units_mean": calib["pp_monument_units_mean"],
                # The monument-unit spread was not previously carried, so the
                # manuscript had a mean with no dispersion beside it.
                "pp_monument_units_sd": float(pp_units.std(ddof=1)),
                "n_replicates": int(calib["n_replicates"]),
                "epsilon_applied": calib_epsilon,
                "archaeological_volume_m3": calib["archaeological_volume_m3"],
                "archaeological_exotics": calib["archaeological_exotics"],
            },
            F_CALIBRATION,
            "pp_exotics_total_mean, pp_exotics_total_sd, pp_monument_units_mean, "
            "sd over rows.poverty_point[*].monument_units, n_replicates, "
            "epsilon_applied, archaeological_volume_m3, archaeological_exotics", "n/a")
        # Per-material simulated counts at the PP scenario, mean and sd across
        # replicates. Internal model output: these are not compared with published
        # counts (comparison withdrawn 2026-12-01; Supplemental section S14).
        materials = sorted(pp_reps[0]["exotics_by_material"])
        manifest["calibration_exotics_by_material"] = ok(
            {
                m: {
                    "mean": float(np.mean([r["exotics_by_material"][m] for r in pp_reps])),
                    "sd": float(np.std([r["exotics_by_material"][m] for r in pp_reps], ddof=1)),
                }
                for m in materials
            },
            F_CALIBRATION,
            "mean/sd across rows.poverty_point[*].exotics_by_material[material]", "n/a")

    # ── Initial-adoption bistability test (Plan 2 Task 8): per-sigma mean
    # final adoption by phi0, dependence range, and mean-field phi*(sigma) ──
    init_adopt = load_json(F_INITIAL_ADOPTION)
    if init_adopt is None or "summary_by_sigma" not in init_adopt:
        manifest["abm_bistability_test"] = pending(
            F_INITIAL_ADOPTION, "summary_by_sigma", "regional",
            "run_initial_adoption_experiment.py has not been run to completion")
    else:
        init_adopt_epsilon = require_epsilon_applied(init_adopt, F_INITIAL_ADOPTION)
        guarded_epsilons["initial_adoption_experiment"] = init_adopt_epsilon
        manifest["abm_bistability_test"] = ok(
            init_adopt["summary_by_sigma"], F_INITIAL_ADOPTION,
            "summary_by_sigma.{sigma}.mean_final_adoption_by_phi0, "
            ".dependence_range, .mean_field_phi_star, "
            ".mean_realized_sigma_regional, .mean_field_phi_star_at_realized_sigma",
            "regional")

    # ── Channel-removal comparisons for the manuscript rewrite (Plan 2 Task
    # 5b-i): sigma* with epsilon = 0 (ecotone channel removed), sigma* with
    # the network-recruitment channel removed (k_max = 0), and the deltas
    # of each against the canonical sigma* = critical_threshold(epsilon=0.35,
    # n_agg=25)['sigma_star'] (also used by the w0=0 ablation above). ──
    sigma_star_canonical = critical_threshold(epsilon=PP_EPSILON, n_agg=PP_N_AGG)["sigma_star"]

    ct_eps_zero = critical_threshold(epsilon=0.0, n_agg=PP_N_AGG)
    manifest["sigma_star_eps_zero"] = ok(
        ct_eps_zero["sigma_star"], Path("computed"),
        "critical_threshold(epsilon=0.0, n_agg=25)['sigma_star']", "regional")

    ct_no_network = critical_threshold(epsilon=PP_EPSILON, n_agg=PP_N_AGG,
                                        net_params=NetworkParams(k_max=0.0))
    manifest["sigma_star_no_network"] = ok(
        ct_no_network["sigma_star"], Path("computed"),
        "critical_threshold(epsilon=0.35, n_agg=25, "
        "net_params=NetworkParams(k_max=0.0))['sigma_star']", "regional")

    manifest["channel_removal_effects"] = ok(
        {
            "sigma_star_canonical": sigma_star_canonical,
            "ecotone_delta": ct_eps_zero["sigma_star"] - sigma_star_canonical,
            "war_avoidance_delta": ct_w0_zero["sigma_star"] - sigma_star_canonical,
            "network_recruitment_delta": ct_no_network["sigma_star"] - sigma_star_canonical,
        },
        Path("computed"),
        "delta = channel-removed sigma_star - critical_threshold(epsilon=0.35, "
        "n_agg=25)['sigma_star']; ecotone removes epsilon (set to 0), war "
        "avoidance removes ConflictParams(w0=0.0) (see sigma_star_w0_zero "
        "above), network recruitment removes NetworkParams(k_max=0.0)",
        "regional")

    # ── sigma* for a small aggregation (n_agg = 5): the scale a dispersed
    # band-sized gathering reaches, as against the PP-scale n_agg = 25. Both
    # the canonical epsilon = 0.35 and the ecotone-free epsilon = 0 versions
    # are reported, so the pair shows how much of a small site's disadvantage
    # the ecotone position offsets. ──
    ct_n5 = critical_threshold(epsilon=PP_EPSILON, n_agg=5)
    ct_eps0_n5 = critical_threshold(epsilon=0.0, n_agg=5)
    manifest["sigma_star_n5"] = ok(
        ct_n5["sigma_star"], Path("computed"),
        "critical_threshold(epsilon=0.35, n_agg=5)['sigma_star']", "regional")
    manifest["sigma_star_eps0_n5"] = ok(
        ct_eps0_n5["sigma_star"], Path("computed"),
        "critical_threshold(epsilon=0.0, n_agg=5)['sigma_star']", "regional")

    # ── Bistable-band upper edge: invasion_threshold at phi -> 0 upper-bounds
    # the band [sigma_star, bistable_band_upper] within which aggregation is
    # stable once established but cannot invade from near-zero adoption. ──
    bistable_band_upper = invasion_threshold(0.001, epsilon=PP_EPSILON, n_agg=PP_N_AGG)
    bistable_band_upper_at_phi_002 = invasion_threshold(0.02, epsilon=PP_EPSILON, n_agg=PP_N_AGG)
    manifest["bistable_band_upper"] = ok(
        {
            "sigma_star": sigma_star_canonical,
            "bistable_band_upper_phi_0.001": bistable_band_upper,
            "bistable_band_upper_phi_0.02": bistable_band_upper_at_phi_002,
        },
        Path("computed"),
        "invasion_threshold(phi, epsilon=0.35, n_agg=25) at phi=0.001 (upper "
        "edge, phi -> 0 limit) and phi=0.02; the bistable band is "
        "[sigma_star, bistable_band_upper]: below sigma_star aggregation "
        "cannot persist even at phi=1; between sigma_star and the band "
        "upper edge aggregation is stable once phi is high enough but "
        "cannot invade from near-zero adoption; above the band upper edge "
        "aggregation invades from any phi > 0", "regional")

    # ── sigma* invariance to xi_X (restructured network-saturation
    # extension): sigma_star is identical across xi_X in {0, 0.25, 0.5}
    # because xi_X only rescales lambda_X, which is negligible at
    # equilibrium under the canonical (marginal-only, xi_X=0) form; the
    # root of the fitness-advantage equation that defines sigma_star does
    # not depend on xi_X. ──
    sat = load_json(F_SATURATION)
    if sat is None:
        manifest["sigma_star_xi_X_invariance"] = pending(
            F_SATURATION, "rows[*].xi_X / .sigma_star / .lambda_X_at_equilibrium",
            "regional", "restructured_saturation_test.py has not been run")
    else:
        rows = sat["rows"]
        sigma_stars = {row["xi_X"]: row["sigma_star"] for row in rows}
        lambda_Xs = {row["xi_X"]: row["lambda_X_at_equilibrium"] for row in rows}
        manifest["sigma_star_xi_X_invariance"] = ok(
            {
                "sigma_star_by_xi_X": sigma_stars,
                "lambda_X_at_equilibrium_by_xi_X": lambda_Xs,
                "note": "sigma_star is identical across xi_X in {0, 0.25, 0.5}; "
                        "xi_X only rescales lambda_X (which grows with xi_X but "
                        "remains negligible relative to lambda_W at equilibrium), "
                        "so it does not shift the fitness-advantage root",
            },
            F_SATURATION,
            "rows[*].xi_X, rows[*].sigma_star, rows[*].lambda_X_at_equilibrium",
            "regional")

    # ── Phase-space cell with the highest mean monument investment across
    # replicates (needs phase_space_replicated.json from the live background
    # batch; pending until that file exists). ──
    ps_rep_monument = load_json(F_PHASE_SPACE_REPLICATED)
    if ps_rep_monument is None:
        manifest["phase_space_monument_max_cell"] = pending(
            F_PHASE_SPACE_REPLICATED, "results[*].epsilon, .target_sigma, .monument",
            "regional", "run_phase_space_replicated.py has not produced this file yet")
    else:
        rows_all = ps_rep_monument["results"]
        # The field is monument_level, which is what run_phase_space_replicated.py
        # writes and what create_figure_09_phase_space_replicated.py reads. This
        # block previously looked for a "monument" field that no version of the
        # file has ever carried, so the key reported "pending" indefinitely while
        # blaming the background batch.
        by_cell: Dict[tuple, List[float]] = {}
        for row in rows_all:
            if "monument_level" not in row:
                continue
            by_cell.setdefault((row["epsilon"], row["target_sigma"]), []).append(
                row["monument_level"])
        if not by_cell:
            manifest["phase_space_monument_max_cell"] = pending(
                F_PHASE_SPACE_REPLICATED, "results[*].monument_level", "regional",
                "phase_space_replicated.json exists but no row carries a "
                "'monument_level' field")
        else:
            means = {cell: float(np.mean(vals)) for cell, vals in by_cell.items()}
            best_cell = max(means, key=means.get)
            best_eps, best_target = best_cell
            # Sigma reported on the Figure 9 convention. That figure plots each
            # grid column at the mean realized regional sigma of the column,
            # pooled over every epsilon row and replicate, because realized
            # sigma is effectively independent of epsilon. The column
            # coordinate is what a reader measures off the figure, so it is the
            # value the manuscript quotes. The cell's own realized mean is
            # carried alongside it, since the two differ in the third decimal
            # and a later reader should not have to guess which was meant.
            col_realized = float(np.mean([
                r["mean_sigma_regional"] for r in rows_all
                if r["target_sigma"] == best_target]))
            cell_realized = float(np.mean([
                r["mean_sigma_regional"] for r in rows_all
                if r["target_sigma"] == best_target and r["epsilon"] == best_eps]))
            manifest["phase_space_monument_max_cell"] = ok(
                {
                    "epsilon": best_eps,
                    "plotted_regional_sigma": col_realized,
                    "cell_realized_regional_sigma": cell_realized,
                    "target_sigma": best_target,
                    "mean_monument": means[best_cell],
                    "n_replicates": len(by_cell[best_cell]),
                },
                F_PHASE_SPACE_REPLICATED,
                "argmax over (epsilon, target_sigma) cells of mean(results[*].monument_level); "
                "plotted_regional_sigma = mean(mean_sigma_regional) over the whole "
                "target_sigma column, the coordinate create_figure_09_phase_space_"
                "replicated.py plots the cell at; cell_realized_regional_sigma is the "
                "same mean restricted to this epsilon row",
                "regional")

    # ── S16 Test A: does a static ecotone-count epsilon rank sites the way
    # their observed scale does, and does a phenology-adjusted epsilon do
    # better or worse? Both Spearman rho values are reported because the sign
    # flip between them is the finding. ──
    phen = load_json(F_PHENOLOGY)
    if phen is None:
        manifest["s16_test_a_rho"] = pending(
            F_PHENOLOGY, "spearman.eps_static_vs_scale.rho / .eps_phen_vs_scale.rho",
            "n/a", "phenology epsilon test has not been run")
    else:
        sp = phen["spearman"]
        manifest["s16_test_a_rho"] = ok(
            {
                "rho_static_vs_scale": sp["eps_static_vs_scale"]["rho"],
                "p_static_vs_scale": sp["eps_static_vs_scale"]["p"],
                "rho_phenology_adjusted_vs_scale": sp["eps_phen_vs_scale"]["rho"],
                "p_phenology_adjusted_vs_scale": sp["eps_phen_vs_scale"]["p"],
                "n_sites": sp["eps_static_vs_scale"]["n"],
                "sigma_regional": phen["sigma_regional"],
                "n_agg": phen["n_agg"],
            },
            F_PHENOLOGY,
            "spearman.eps_static_vs_scale.{rho,p,n}, spearman.eps_phen_vs_scale.{rho,p}",
            "n/a")

    # ── S17.3 endogenized regional band allocation: how many of the 50 bands
    # the allocation model sends to each site, and how well the resulting
    # n_agg ranks the sites against observed scale and against the
    # literature's own n_agg estimates. ──
    band = load_json(F_BAND_ALLOCATION)
    if band is None:
        note = "regional band allocation has not been run"
        for key in ("s17_3_pp_n", "s17_3_jaketown_n", "s17_3_rho_scale", "s17_3_rho_lit_nagg"):
            manifest[key] = pending(F_BAND_ALLOCATION, key, "n/a", note)
    else:
        n_by_site = {row["site"]: row["endogenized_n_agg"] for row in band["sites"]}
        manifest["s17_3_pp_n"] = ok(
            n_by_site["Poverty Point"], F_BAND_ALLOCATION,
            "sites[site='Poverty Point'].endogenized_n_agg", "n/a")
        manifest["s17_3_jaketown_n"] = ok(
            n_by_site["Jaketown"], F_BAND_ALLOCATION,
            "sites[site='Jaketown'].endogenized_n_agg", "n/a")
        manifest["s17_3_rho_scale"] = ok(
            band["spearman"]["endog_vs_observed_scale"]["rho"], F_BAND_ALLOCATION,
            "spearman.endog_vs_observed_scale.rho", "n/a")
        manifest["s17_3_rho_lit_nagg"] = ok(
            band["spearman"]["endog_vs_literature_nagg"]["rho"], F_BAND_ALLOCATION,
            "spearman.endog_vs_literature_nagg.rho", "n/a")
        # The allocation is a winner-take-all outcome, so it is worth
        # recording that it does not move across the robustness sweep.
        band_sens = load_json(F_BAND_ALLOCATION_SENS)
        if band_sens is not None:
            manifest["s17_3_rho_scale_sweep_range"] = ok(
                {
                    "rho_min": band_sens["summary"]["rho_min"],
                    "rho_median": band_sens["summary"]["rho_median"],
                    "rho_max": band_sens["summary"]["rho_max"],
                    "n_cells": band_sens["summary"]["n_cells"],
                },
                F_BAND_ALLOCATION_SENS,
                "summary.{rho_min,rho_median,rho_max,n_cells} over the "
                "n_agg_threshold x network_bonus sweep", "n/a")

    # ── Ruling R1: the analytical reference travel distance, its empirical
    # basis, the 193 km sensitivity, and the guard over ABM inputs. ──
    distances = site_distances_from_pp()
    manifest["reference_travel_distance_km"] = ok(
        {
            "value_km": REFERENCE_TRAVEL_DISTANCE_KM,
            "basis": REFERENCE_TRAVEL_DISTANCE_BASIS,
            "median_km": distances["median_km"],
            "mean_km": distances["mean_km"],
            "n_sites": distances["n_sites"],
            "per_site_km": distances["per_site_km"],
        },
        F_SITE_COORDS,
        "great-circle distance from Poverty Point to each other Table 2 site; "
        "median rounded to 100 km is the analytical reference", "n/a")

    sens = critical_threshold(epsilon=PP_EPSILON, n_agg=PP_N_AGG,
                              travel_distance=SENSITIVITY_TRAVEL_DISTANCE_KM)
    ref = critical_threshold(epsilon=PP_EPSILON, n_agg=PP_N_AGG,
                             travel_distance=REFERENCE_TRAVEL_DISTANCE_KM)
    sens_pre_r4 = critical_threshold(
        epsilon=PP_EPSILON, n_agg=PP_N_AGG,
        travel_distance=SENSITIVITY_TRAVEL_DISTANCE_KM,
        agg_params=AggregationParams(C_exotic=0.0))
    manifest["sigma_star_at_193km"] = ok(
        {
            "sigma_star": sens["sigma_star"],
            "sigma_site_star": sens["sigma_site_star"],
            "sigma_star_at_reference_distance": ref["sigma_star"],
            "shift_from_reference": sens["sigma_star"] - ref["sigma_star"],
            "sigma_star_without_C_exotic": sens_pre_r4["sigma_star"],
            "note": "Sensitivity of the maintenance threshold to the travel distance, "
                    "at the ABM's pre-rescale mean band-to-site distance of about 193 km "
                    "(audit finding A2). sigma_star_without_C_exotic is the same "
                    "quantity on the pre-R4 monument-only cost, which is the 0.476 the "
                    "audit reported.",
        },
        Path("computed"),
        "critical_threshold(epsilon=0.35, n_agg=25, travel_distance=193.0)", "regional")

    manifest["c_exotic_guard_coverage"] = ok(
        audit_c_exotic_applied(), Path("computed"),
        "audit_c_exotic_applied(): every ABM input's "
        f"'{C_EXOTIC_FIELD}' held equal to AggregationParams.C_exotic", "n/a")

    manifest["travel_distance_guard_coverage"] = ok(
        audit_travel_distance(), Path("computed"),
        f"audit_travel_distance(): every ABM input's '{TRAVEL_DISTANCE_FIELD}' held "
        f"within {TRAVEL_DISTANCE_TOLERANCE_KM:g} km of the "
        f"{REFERENCE_TRAVEL_DISTANCE_KM:g} km reference", "n/a")

    # ── Which inputs the epsilon guard covers, and which it cannot (branch
    # review minor 7). Emitted last so it reflects every guard call above. ──
    manifest["epsilon_guard_coverage"] = ok(
        audit_epsilon_coverage(guarded_epsilons), Path("computed"),
        "require_epsilon_applied() results for the guarded inputs, plus the "
        "inputs that predate the epsilon_applied field and the reason each "
        "cannot be checked", "n/a")

    return manifest


def to_markdown(manifest: Dict[str, Any]) -> str:
    lines = [
        "# Canonical results manifest",
        "",
        f"Generated from git HEAD `{_git_head()}`.",
        "",
        "| key | status | axis | source | value |",
        "|---|---|---|---|---|",
    ]
    for key, entry in manifest.items():
        status = entry["status"]
        axis = entry.get("axis", "n/a")
        source = entry.get("source_file", "")
        if status == "ok":
            val = entry["value"]
            val_str = json.dumps(val, default=str)
            if len(val_str) > 200:
                val_str = val_str[:200] + "…"
        else:
            val_str = f"PENDING — {entry.get('note', '')}"
        val_str = val_str.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| `{key}` | {status} | {axis} | `{source}` | {val_str} |")
    return "\n".join(lines) + "\n"


def _json_safe(value: Any) -> Any:
    """Replace non-finite floats with None, recursively.

    json.dump writes nan and inf as the bare tokens NaN and Infinity, which
    are not valid JSON. Anything strict reading this manifest (a JavaScript
    consumer, jq, a schema validator) rejects the whole file over one such
    token. A quantity that is genuinely undefined, such as the mean-field
    phi* below sigma*, is null here.
    """
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if isinstance(value, np.floating):
        f = float(value)
        return f if np.isfinite(f) else None
    return value


def main() -> None:
    manifest = _json_safe(build())

    doc = {
        "generated_by": "scripts/analysis/build_results_manifest.py",
        "git_head": _git_head(),
        "entries": manifest,
    }
    with open(JSON_OUT, "w") as f:
        json.dump(doc, f, indent=2, default=str)
    with open(MD_OUT, "w") as f:
        f.write(to_markdown(manifest))

    n_ok = sum(1 for e in manifest.values() if e["status"] == "ok")
    n_pending = sum(1 for e in manifest.values() if e["status"] == "pending")
    print(f"Wrote {JSON_OUT} and {MD_OUT}")
    print(f"{n_ok} ok, {n_pending} pending, {len(manifest)} total keys\n")
    for key, entry in manifest.items():
        if entry["status"] == "ok":
            val = entry["value"]
            val_str = json.dumps(val, default=str)
            if len(val_str) > 100:
                val_str = val_str[:100] + "…"
            print(f"  ok       {key} = {val_str}")
        else:
            print(f"  pending  {key} ({entry.get('note', '')})")


if __name__ == "__main__":
    main()
