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
calibrated PP, critical-threshold, high) and produces a three-panel
figure:

- Panel A: Monument volume comparison between model scenarios (after
  applying the calibration factor) and archaeological estimates,
  with replicate-spread error bars on the model bars.
- Panel B: Total exotic-goods counts across all five tracked materials
  (copper, steatite, galena, novaculite, crystal quartz). Model output
  is the mean across replicates with ±1 sd error bars; archaeological
  is the fixed 3-material sum (copper + steatite + galena; see the
  ARCHAEOLOGICAL_EXOTICS comment).
- Panel C: Distance-decay prediction tested against five published
  per-material counts (Gibson and Griffing 1994; Webb 1982), reporting
  Spearman's rho (log-space R² is also computed and printed but is not
  the headline statistic here; see the NOTE below).

NOTE on Panel C novaculite count: Webb (1982) does not report a total
novaculite count at PP, and Gibson and Griffing (1994:Table 2) report
only 101 novaculite chipped-stone items at PP within a 3,046-item
sample. An earlier version of this figure used a 4,500 placeholder that
overstated novaculite abundance and inflated the log-space R²; that
placeholder has been replaced with the 101 count, crystal quartz (395,
Webb 1982:Table 17) has been added as a fifth material, and galena is
now the corrected 740 (702 raw masses + 38 finished objects, Webb 1982)
rather than the raw-only 702. The structural distance-decay claim is
robust to these corrections; see the §6.1 prose, which discusses the
novaculite issue explicitly.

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
from scipy.stats import spearmanr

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

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Arial", "Helvetica", "DejaVu Sans"]
plt.rcParams["font.size"] = 10

# Archaeological reference values
ARCHAEOLOGICAL_VOLUME_M3 = 750_000
# 3-material sum used as the fixed archaeological reference in Panel B:
# 155 copper + 2,221 steatite (both Webb 1982) + 740 galena (702 raw
# masses + 38 finished objects, Webb 1982). Matches ARCH_COUNTS below,
# which additionally corrects novaculite and adds crystal quartz for the
# 5-material Panel C distance-decay test (see the module docstring NOTE).
ARCHAEOLOGICAL_EXOTICS = 155 + 2_221 + 740  # = 3116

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
    ScenarioSpec("critical", "Critical\n($\\sigma$≈0.87)", "#e66101",
                 mean_interval=8.0, magnitude_mean=0.55, magnitude_std=0.12),
    ScenarioSpec("high", "High\n($\\sigma$≈1.00)", "#d95f02",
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


def _panel_letter(ax, letter):
    ax.text(0.012, 0.97, letter, transform=ax.transAxes, fontsize=10,
            fontweight="bold", va="top", ha="left",
            bbox=dict(boxstyle="square,pad=0.18", facecolor="white",
                      edgecolor="none", alpha=0.75))


def make_figure(rows, scaling_factor):
    # constrained_layout, not bbox_inches='tight' at savefig time, so the
    # saved canvas is exactly the declared 7 in (2100 px at 300 dpi).
    fig, axes = plt.subplots(3, 1, figsize=(7.0, 8.6), constrained_layout=True)

    # Panel A: monument volume
    ax1 = axes[0]
    scen_names = [s.name for s in SCENARIOS]
    labels = [s.label for s in SCENARIOS]
    colors = [s.color for s in SCENARIOS]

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
    all_colors = colors + ["#222222"]

    # Plotted in thousands of m3: a scientific-notation offset label would sit
    # in the same corner as the panel letter.
    ax1.bar(x, np.array(all_means) / 1000.0, yerr=np.array(all_sds) / 1000.0,
            color=all_colors, edgecolor="black", linewidth=1.0, capsize=5)
    ax1.set_xticks(x)
    ax1.set_xticklabels(all_labels, fontsize=8)
    ax1.set_ylabel("Monument volume\n(thousand m³)", fontsize=9)
    _panel_letter(ax1, "(A)")

    # Panel B: exotic counts
    ax2 = axes[1]
    exotic_means = np.array([
        np.mean([r["exotics_total"] for r in rows[s]]) for s in scen_names
    ])
    exotic_sds = np.array([
        np.std([r["exotics_total"] for r in rows[s]], ddof=1) for s in scen_names
    ])
    all_exotic_means = list(exotic_means) + [ARCHAEOLOGICAL_EXOTICS]
    all_exotic_sds = list(exotic_sds) + [0]
    ax2.bar(x, all_exotic_means, yerr=all_exotic_sds, color=all_colors,
            edgecolor="black", linewidth=1.0, capsize=5)
    ax2.set_xticks(x)
    # The last bar in this panel is the published item count, not the volume
    # target that labels the same position in panel A.
    ax2.set_xticklabels(
        labels + [f"Archaeological\n({ARCHAEOLOGICAL_EXOTICS:,} items)"],
        fontsize=8)
    ax2.set_ylabel("Exotic items (count)", fontsize=9)
    ax2.axhline(ARCHAEOLOGICAL_EXOTICS, color="#222222", linestyle=":",
                linewidth=1.0, alpha=0.6,
                label=f"Archaeological = {ARCHAEOLOGICAL_EXOTICS:,}")
    _panel_letter(ax2, "(B)")
    ax2.legend(loc="upper left", bbox_to_anchor=(0.0, 0.92), fontsize=8,
               framealpha=0.9)

    # Panel C: distance decay against five published per-material counts.
    # Sources (see the module docstring NOTE for the novaculite correction):
    #   - Novaculite: 101 chipped-stone items at PP (Gibson and Griffing
    #     1994:Table 2, within a 3,046-item sample). This is the only
    #     published total novaculite count at PP; Webb (1982) reports
    #     novaculite only as a percentage within microflint and
    #     projectile-point classes and gives no site total.
    #   - Crystal quartz: 395 raw crystals at PP (Webb 1982:Table 17).
    #   - Galena: 740 = 702 raw masses + 38 finished objects (Webb 1982).
    #   - Steatite: 2,221 fragments (Webb 1982). Webb describes these as
    #     "fragments representing several hundred vessels," so the count
    #     is on a finer unit than the model's per-acquisition events; the
    #     steatite point is therefore expected to plot above a strict
    #     count-based model curve.
    #   - Copper: 155 objects (Webb 1982).
    ax3 = axes[2]
    # Counts and distances come from data/exotic_reference_counts.json, the
    # single source of record shared with Figure S09 (ruling P2-14). They were
    # inline constants here until 2026-09-03.
    _ref = load_exotic_reference()
    ARCH_COUNTS = {
        f"{name.replace('_', ' ').capitalize()}\n(~{int(m['distance_km'])} km)":
            (float(m['distance_km']), float(m['count']))
        for name, m in _ref['materials'].items()
    }

    # Plot model vs archaeological distance decay
    d_arr = np.array([ARCH_COUNTS[k][0] for k in ARCH_COUNTS])
    arch_arr = np.array([ARCH_COUNTS[k][1] for k in ARCH_COUNTS], dtype=float)
    # Predicted relative frequencies under exp(-d/L), L=500 km
    pred_rel = np.exp(-d_arr / 500.0)
    pred_norm = pred_rel / pred_rel.max() * arch_arr.max()
    ax3.scatter(d_arr, arch_arr, color="#222222", s=45, marker="D", zorder=3)
    ax3.plot(d_arr, pred_norm, color="#d4760a", linewidth=1.8,
             marker="o", markersize=4, zorder=2)

    # R² in log space (computed and printed, but not the headline
    # statistic in the panel title -- see the module docstring NOTE).
    log_arch = np.log(arch_arr)
    log_pred = np.log(pred_norm)
    ss_res = np.sum((log_arch - log_pred) ** 2)
    ss_tot = np.sum((log_arch - log_arch.mean()) ** 2)
    r2_log = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    rho, _ = spearmanr(arch_arr, pred_norm)

    ax3.set_yscale("log")
    ax3.set_xlabel("Source distance (km)", fontsize=9)
    ax3.set_ylabel("Item count at Poverty Point\n(log scale)", fontsize=9)
    ax3.set_xlim(150, 1800)
    # Headroom above the steatite point so its label is not clipped by the
    # top spine.
    ax3.set_ylim(top=arch_arr.max() * 2.2)
    _panel_letter(ax3, "(C)")

    # The series are identified in place rather than through a legend, which
    # in a single-column panel overlaps the steatite point.
    ax3.annotate("model $\\exp(-d/500)$,\nnormalized", xy=(1600, pred_norm[-1]),
                 xytext=(-14, 26), textcoords="offset points", fontsize=7.5,
                 color="#a85c07", ha="right")
    for (label, (d, n)) in ARCH_COUNTS.items():
        material = label.split("\n")[0]
        # Steatite sits directly above the curve's own marker; place its label
        # to the left so the two do not collide.
        offset = (-8, 6) if material == "Steatite" else (8, 6)
        ha = "right" if material == "Steatite" else "left"
        ax3.annotate(material, xy=(d, n), xytext=offset,
                     textcoords="offset points", fontsize=7.5, color="#333333",
                     ha=ha)
    # Published counts are the diamonds; the two statistics are fixed
    # properties of those counts against the analytic curve and do not depend
    # on the replicate draws.
    ax3.annotate(
        f"published counts (diamonds)\nSpearman $\\rho = {rho:+.2f}$, "
        f"log-space $R^2 = {r2_log:+.2f}$",
        xy=(0.985, 0.94), xycoords="axes fraction", fontsize=7.5,
        color="#333333", ha="right", va="top",
    )

    print("\nPanel C summary (5 published counts):")
    for (label, (d, n)), p in zip(ARCH_COUNTS.items(), pred_norm):
        print(f"  {label.replace(chr(10), ' '):28s}  obs={n:>5.0f}  "
              f"pred_norm={p:>7.0f}  obs/pred={n/p:>5.2f}")
    print(f"  Log-space R^2 = {r2_log:+.3f}")
    print(f"  Spearman rho  = {rho:+.3f}")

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
    else:
        # EPS is in the filename so a cache written at a different ecotone
        # advantage (including the pre-P2-10 environment-derived one) is
        # never silently reused.
        cache_path = (RESULTS_DIR /
                      f"replicates_n{n_replicates}_d{duration}_eps{EPS:.2f}.json")
        if cache_path.exists():
            print(f"Loading cached replicates from {cache_path}")
            with open(cache_path) as f:
                rows = json.load(f)
        else:
            print(f"Running {len(SCENARIOS)} scenarios x {n_replicates} replicates "
                  f"x {duration} years each...")
            rows = run_scenarios(n_replicates=n_replicates, duration=duration)
            with open(cache_path, "w") as f:
                json.dump(rows, f, indent=2)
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
        "git_head": _git_head(),
        # The exotic cost this run used. git_head names a tree, not a
        # parameter set, and a run launched from a dirty working tree
        # parts company with it silently (final-branch-review BL-8).
        "C_exotic_applied": float(AggregationParams().C_exotic),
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
