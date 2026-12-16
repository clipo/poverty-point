#!/usr/bin/env python3
"""Figure 12: Archaeological calibration with replicate-spread error bars.

Migrated to the canonical core 2026-09; see
docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md Task 2 Step 6.
Renamed from create_figure_11_calibration.py (stale filename stem; this is
CLAUDE.md's Figure 12 per the 2026-05-25 renumbering). This rename replaces
a since-orphaned create_figure_12_calibration.py (added 2026-05-26) that
only re-rendered the figure from a cached replicate file without running
simulations; that lightweight script is superseded because it targeted a
now-stale pre-canonical cache and duplicated this script's figure output
under the current figure number.

Runs the integrated simulation across multiple replicates for each
of the four parametric scenarios spanning the threshold (low,
calibrated PP, critical-threshold, high) and draws one panel: monument
volume by scenario (after applying the calibration factor) beside the
archaeological estimate, with replicate-spread error bars on the model
bars.

Until 2026-12-01 the figure had two more panels. Panel B compared the
simulated exotic total with a published three-material sum, and panel C
compared five published per-material counts with the rule's distance
weight (Spearman rho -0.40). Both comparisons were withdrawn: the
published counts are in mixed units and depend on unrecorded collection
effort, so neither a match nor a mismatch bears on the acquisition rule
(design: docs/superpowers/specs/2026-11-30-exotic-goods-generalization-design.md;
the arithmetic is kept in Supplemental section S14). The script still
records the simulated exotic totals in the replicate manifest, because
they are internal model output that other steps read, and it still runs
the distance guard between data/exotic_reference_counts.json and the
model's EXOTIC_SOURCES.

Addresses the Methods reviewer W9 concern: figures previously lacked
uncertainty visualizations on point-estimate comparisons.

Writes replicate rows to results/calibration_replicates/calibration_replicates.json
(stable path, with core/git_head metadata, the scaling factor, and exotic
totals) in addition to the per-(N_REPLICATES, DURATION) cache file and the
figure, so Plan 3's manifest step can cite these numbers directly.

Default (no flag): runs the 32 simulations, writes calibration_replicates.json,
then renders the figure. --from-cache: skips the simulations entirely and
re-renders the figure from the existing calibration_replicates.json, so
`make figures` (Task 4's Makefile target) never re-runs the 32 simulations.
This preserves the behavior of the lightweight create_figure_12_calibration.py
this rename overwrote (team-lead ruling, 2026-09-02).
"""

from __future__ import annotations

import sys
import json
import subprocess
import argparse
from pathlib import Path
from dataclasses import dataclass

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from poverty_point.integrated_simulation import IntegratedSimulation
from poverty_point.environmental_scenarios import ShortfallParams
from poverty_point.parameters import default_parameters
from poverty_point.signaling_core import AggregationParams

CORE_TAG = "canonical-2026-09"


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


EXOTIC_REFERENCE_PATH = ROOT / "data" / "exotic_reference_counts.json"


def load_exotic_reference():
    """Published exotic counts and source distances (rulings P2-14, P2-15).

    Also checks the file's distances against the model's own acquisition
    distances. The two disagreed on steatite (850 against 900 km) until
    ruling P2-15 set both to 900; this guard is what stops them drifting
    apart again unnoticed.
    """
    from poverty_point.agents import EXOTIC_SOURCES
    with open(EXOTIC_REFERENCE_PATH) as f:
        ref = json.load(f)
    mismatched = {
        name: (float(m["distance_km"]), float(EXOTIC_SOURCES[name]))
        for name, m in ref["materials"].items()
        if name in EXOTIC_SOURCES
        and abs(float(m["distance_km"]) - float(EXOTIC_SOURCES[name])) > 1e-9
    }
    if mismatched:
        raise SystemExit(
            f"{EXOTIC_REFERENCE_PATH.name} disagrees with the model's "
            f"EXOTIC_SOURCES (material: file km, model km): {mismatched}. "
            "Ruling P2-15 requires one distance per material."
        )
    return ref


OUTPUT_DIR = ROOT / "figures" / "manuscript"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR = ROOT / "results" / "calibration_replicates"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig_style import apply_style, panel_label, OI  # noqa: E402

apply_style(9)

# Bar colors for the figure (Okabe-Ito). These are kept apart from
# ScenarioSpec.color because repr(SCENARIOS) enters the replicate-cache
# hash, so editing the dataclass values would invalidate the cache. The
# calibrated Poverty Point scenario takes the saturated orange, and the
# archaeological reference is a neutral dark gray.
BAR_COLORS = {
    "low": OI["sky"],
    "poverty_point": OI["orange"],
    "critical": OI["green"],
    "high": OI["blue"],
}
ARCH_COLOR = "#444444"

# Archaeological reference values
ARCHAEOLOGICAL_VOLUME_M3 = 750_000
# 3-material published sum, recorded in the replicate manifest (not drawn):
# 155 copper + 4,945 steatite fragments (2,221 midden + 2,724 cache, Webb
# 1982:45) + 740 galena (702 raw masses + 38 finished objects, Webb 1982).
# The steatite cache was added on 2026-11-17; the sum was 3,116 before.
# The per-material values live in data/exotic_reference_counts.json, and
# main() asserts that this constant equals the total recorded there.
ARCHAEOLOGICAL_EXOTICS = 155 + 4_945 + 740  # = 5840

DURATION = 200  # years per replicate (>burn_in=100, adequate analysis window)
N_REPLICATES = 8  # per scenario; total 32 simulation runs (~90-120 min)

# Ecotone advantage. Passed through params.epsilon, which is authoritative
# for the aggregation site (Ruling P2-10); before that fix this script ran
# at an environment-derived epsilon near 0.49. EPS is part of the replicate
# cache filename so pre-fix caches are never silently reused.
EPS = 0.35


@dataclass
class ScenarioSpec:
    name: str
    label: str
    color: str
    mean_interval: float
    magnitude_mean: float
    magnitude_std: float


SCENARIOS = [
    ScenarioSpec("low", "Low\n($\\sigma$≈0.32)", "#7b3294",
                 mean_interval=20.0, magnitude_mean=0.30, magnitude_std=0.05),
    ScenarioSpec("poverty_point", "Calibrated PP\n($\\sigma$≈0.64)", "#1b7837",
                 mean_interval=10.0, magnitude_mean=0.45, magnitude_std=0.10),
    ScenarioSpec("critical", "High\n($\\sigma$≈0.87)", "#e66101",
                 mean_interval=8.0, magnitude_mean=0.55, magnitude_std=0.12),
    ScenarioSpec("high", "Maximum\n($\\sigma$≈1.00)", "#d95f02",
                 mean_interval=6.0, magnitude_mean=0.60, magnitude_std=0.15),
]


def run_replicate(scenario: ScenarioSpec, seed: int, duration: int = DURATION):
    sf = ShortfallParams(
        mean_interval=scenario.mean_interval,
        magnitude_mean=scenario.magnitude_mean,
        magnitude_std=scenario.magnitude_std,
    )
    params = default_parameters(epsilon=EPS, seed=seed)
    params.duration = duration
    sim = IntegratedSimulation(
        params=params, shortfall_params=sf, seed=seed,
        signal_conditional_partners=True,
    )
    assert abs(sim.aggregation_site.ecotone_advantage - EPS) < 1e-12, (
        f"site epsilon {sim.aggregation_site.ecotone_advantage} != EPS {EPS}"
    )
    res = sim.run(verbose=False)
    # Read exotic_counts_by_material from the final yearly state
    last_state = res.yearly_states[-1] if res.yearly_states else None
    exotics_by_material = (
        dict(last_state.exotic_counts_by_material) if last_state else {}
    )
    return {
        "monument_units": float(res.final_monument_level),
        "exotics_total": int(res.total_exotics),
        "exotics_by_material": exotics_by_material,
        "epsilon_applied": float(sim.epsilon_applied),
        "mean_travel_distance_km": float(sim.mean_travel_distance_km),
    }


def _model_fingerprint() -> str:
    """SHA-256 over the model source files and the scenario definitions.

    Two runs with the same fingerprint used the same model code and the
    same scenarios. A change to either changes the fingerprint, and a cache
    written under the old one is refused.
    """
    import hashlib
    h = hashlib.sha256()
    src = Path(__file__).resolve().parents[2] / "src" / "poverty_point"
    for f in sorted(src.glob("*.py")):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    h.update(repr(SCENARIOS).encode())
    h.update(repr((EPS,)).encode())
    return h.hexdigest()


def run_scenarios(n_replicates: int = N_REPLICATES, duration: int = DURATION):
    rows = {}
    for scen in SCENARIOS:
        print(f"  {scen.name}: {n_replicates} replicates, {duration} years each...")
        reps = []
        for r in range(n_replicates):
            seed = 1000 + n_replicates * SCENARIOS.index(scen) + r
            try:
                rep = run_replicate(scen, seed=seed, duration=duration)
                reps.append(rep)
            except Exception as e:
                print(f"    replicate {r} failed: {e}")
        rows[scen.name] = reps
        if reps:
            mu_e = float(np.mean([r["exotics_total"] for r in reps]))
            sd_e = float(np.std([r["exotics_total"] for r in reps], ddof=1))
            mu_m = float(np.mean([r["monument_units"] for r in reps]))
            sd_m = float(np.std([r["monument_units"] for r in reps], ddof=1))
            print(f"    monument units: {mu_m:.0f} ± {sd_m:.0f}")
            print(f"    exotics: {mu_e:.0f} ± {sd_e:.0f}")
    return rows


def make_figure(rows, scaling_factor):
    # constrained_layout, not bbox_inches='tight' at savefig time, so the
    # saved canvas is exactly the declared 7 in (2100 px at 300 dpi).
    fig, ax1 = plt.subplots(1, 1, figsize=(7.0, 3.2), constrained_layout=True)

    # Panel A: monument volume
    scen_names = [s.name for s in SCENARIOS]
    labels = [s.label for s in SCENARIOS]
    colors = [BAR_COLORS[s.name] for s in SCENARIOS]

    monument_means_units = np.array([
        np.mean([r["monument_units"] for r in rows[s]]) for s in scen_names
    ])
    monument_sds_units = np.array([
        np.std([r["monument_units"] for r in rows[s]], ddof=1) for s in scen_names
    ])
    monument_means_m3 = monument_means_units * scaling_factor
    monument_sds_m3 = monument_sds_units * scaling_factor

    x = np.arange(len(SCENARIOS) + 1)  # +1 for the archaeological
    all_labels = labels + ["Archaeological\n(750k m³)"]
    all_means = list(monument_means_m3) + [ARCHAEOLOGICAL_VOLUME_M3]
    all_sds = list(monument_sds_m3) + [0]
    all_colors = colors + [ARCH_COLOR]

    # Plotted in thousands of m3: a scientific-notation offset label would sit
    # in the same corner as the panel letter.
    ax1.bar(x, np.array(all_means) / 1000.0, yerr=np.array(all_sds) / 1000.0,
            color=all_colors, edgecolor="black", linewidth=0.6, capsize=4,
            error_kw=dict(elinewidth=0.9, capthick=0.9))
    ax1.set_xticks(x)
    ax1.set_xticklabels(all_labels, fontsize=8)
    ax1.set_ylabel("Monument volume\n(thousand m³)", fontsize=9)

    # The published inventory is no longer drawn (see the module docstring).
    # Loading it keeps the distance guard and the consistency check on the
    # three-material total that the replicate manifest records.
    _ref = load_exotic_reference()
    assert _ref['three_material_published_total'] == ARCHAEOLOGICAL_EXOTICS, (
        'ARCHAEOLOGICAL_EXOTICS disagrees with data/exotic_reference_counts.json')

    return fig


def _save_figure(rows, scaling_factor, smoke: bool):
    fig = make_figure(rows, scaling_factor)
    out_png = OUTPUT_DIR / ("figure_12_calibration_smoke.png" if smoke else "figure_12_calibration.png")
    out_pdf = OUTPUT_DIR / ("figure_12_calibration_smoke.pdf" if smoke else "figure_12_calibration.pdf")
    fig.savefig(out_png, dpi=300, facecolor="white")
    fig.savefig(out_pdf, facecolor="white")
    print(f"Saved {out_png}")
    print(f"Saved {out_pdf}")
    plt.close(fig)
    return out_png, out_pdf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                     help="Tiny run (1 replicate, 20 yr duration) to smoke-test the script; "
                          "bypasses the cache and writes to *_smoke files.")
    ap.add_argument("--from-cache", action="store_true",
                     help="Skip the simulations entirely and re-render the figure from the "
                          "existing results/calibration_replicates/calibration_replicates.json "
                          "(written by a prior default run). Used by `make figures` so it never "
                          "re-runs the 32 simulations.")
    ap.add_argument("--rerun", action="store_true",
                     help="Ignore any replicate cache and run the simulations again.")
    args = ap.parse_args()

    if args.from_cache and args.smoke:
        raise SystemExit("--from-cache and --smoke are mutually exclusive.")

    if args.from_cache:
        manifest_path = RESULTS_DIR / "calibration_replicates.json"
        if not manifest_path.exists():
            raise SystemExit(
                f"--from-cache requested but {manifest_path} does not exist. "
                "Run this script once without --from-cache first (32 sims, ~15 min)."
            )
        print(f"[from-cache] Loading {manifest_path}")
        with open(manifest_path) as f:
            manifest = json.load(f)
        rows = manifest["rows"]
        scaling_factor = manifest["scaling_factor_m3_per_unit"]
        print(f"  core={manifest.get('core')} git_head={manifest.get('git_head')}")
        print(f"  PP mean monument units: {manifest.get('pp_monument_units_mean', float('nan')):.0f}")
        print(f"  Scaling factor: {scaling_factor:.2f} m³/unit")
        _save_figure(rows, scaling_factor, smoke=False)
        return

    n_replicates = 1 if args.smoke else N_REPLICATES
    duration = 20 if args.smoke else DURATION

    if args.smoke:
        print(f"[smoke] Running {len(SCENARIOS)} scenarios x {n_replicates} replicate "
              f"x {duration} years each (cache bypassed)...")
        rows = run_scenarios(n_replicates=n_replicates, duration=duration)
        run_provenance = {
            "git_head": _git_head(),
            "C_exotic_applied": float(AggregationParams().C_exotic),
            "model_fingerprint": _model_fingerprint(),
        }
    else:
        # EPS is in the filename so a cache written at a different ecotone
        # advantage (including the pre-P2-10 environment-derived one) is
        # never silently reused.
        cache_path = (RESULTS_DIR /
                      f"replicates_n{n_replicates}_d{duration}_eps{EPS:.2f}.json")
        # The cache carries the provenance of the run that wrote it, and is
        # reused only when the model source and scenario definitions are the
        # ones in force now. Until 2026-11-17 the cache held bare rows, was
        # reused whenever the file existed, and the manifest stamped the
        # current git head and exotic cost on rows that an earlier tree had
        # produced (Codex audit 2026-11-16, finding F15).
        fingerprint = _model_fingerprint()
        cached = None
        if cache_path.exists() and not args.rerun:
            with open(cache_path) as f:
                cached = json.load(f)
            prov = cached.get("provenance") if isinstance(cached, dict) else None
            if not prov or prov.get("model_fingerprint") != fingerprint:
                raise SystemExit(
                    f"{cache_path} was written by different model source or scenario "
                    "definitions (or carries no provenance). Refusing to reuse it. "
                    "Rerun with --rerun to regenerate the replicates.")
        if cached is not None:
            print(f"Loading cached replicates from {cache_path}")
            rows = cached["rows"]
            run_provenance = cached["provenance"]
        else:
            print(f"Running {len(SCENARIOS)} scenarios x {n_replicates} replicates "
                  f"x {duration} years each...")
            rows = run_scenarios(n_replicates=n_replicates, duration=duration)
            run_provenance = {
                "git_head": _git_head(),
                "C_exotic_applied": float(AggregationParams().C_exotic),
                "model_fingerprint": fingerprint,
            }
            with open(cache_path, "w") as f:
                json.dump({"provenance": run_provenance, "rows": rows}, f, indent=2)
            print(f"Saved replicates to {cache_path}")

    # Compute calibration factor from PP scenario mean monument units
    pp_units_mean = float(np.mean([r["monument_units"] for r in rows["poverty_point"]]))
    scaling_factor = ARCHAEOLOGICAL_VOLUME_M3 / pp_units_mean if pp_units_mean > 0 else 127.0
    print(f"\nPP mean monument units: {pp_units_mean:.0f}")
    print(f"Scaling factor: {scaling_factor:.2f} m³/unit")
    print()

    pp_exotics_mean = float(np.mean([r["exotics_total"] for r in rows["poverty_point"]]))
    pp_exotics_sd = (float(np.std([r["exotics_total"] for r in rows["poverty_point"]], ddof=1))
                      if len(rows["poverty_point"]) > 1 else 0.0)

    manifest = {
        "core": CORE_TAG,
        # Provenance of the run that produced the rows, not of this
        # invocation: the two differ when the rows come from the cache.
        "git_head": run_provenance["git_head"],
        "C_exotic_applied": run_provenance["C_exotic_applied"],
        "model_fingerprint": run_provenance["model_fingerprint"],
        "signal_conditional_partners": True,
        "n_replicates": n_replicates,
        "duration": duration,
        "epsilon": EPS,
        "epsilon_applied": next(
            (r["epsilon_applied"] for reps in rows.values() for r in reps
             if "epsilon_applied" in r), None),
        "archaeological_volume_m3": ARCHAEOLOGICAL_VOLUME_M3,
        "archaeological_exotics": ARCHAEOLOGICAL_EXOTICS,
        "scaling_factor_m3_per_unit": scaling_factor,
        "pp_monument_units_mean": pp_units_mean,
        "pp_exotics_total_mean": pp_exotics_mean,
        "pp_exotics_total_sd": pp_exotics_sd,
        "rows": rows,
    }
    manifest_path = RESULTS_DIR / ("calibration_replicates_smoke.json" if args.smoke
                                    else "calibration_replicates.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"Saved manifest to {manifest_path}")

    out_png, out_pdf = _save_figure(rows, scaling_factor, smoke=args.smoke)
    if args.smoke:
        print(f"[smoke] wrote {manifest_path}, {out_png}, {out_pdf}; caller should delete all three.")


if __name__ == "__main__":
    main()
