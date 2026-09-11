"""Figure 7: Regime-shift validation at the calibrated PP scenario.

Signal-conditional vs random-partner ablation across the canonical
regime-shift sweep (10 site-axis targets x 2 modes x 20 replicates;
scripts/analysis/signal_conditional_ablation_sweep.py). The sweep is
specified on the site axis but every threshold comparison here is on the
REGIONAL axis (sigma vs sigma_star_regional), per axis_convention.py: the
x-axis is realized regional sigma (mean_sigma_regional_signal/random), with
a secondary top axis showing the corresponding site-axis value
sigma_site = sigma*(1-epsilon) for readers used to that scale. sigma* =
0.487 (regional; epsilon=0.35, with the ruling-R4 exotic cost in C_total)
is marked, and the bistable band up to the phi->0 invasion-threshold limit
(~0.653) is shaded. Both are computed at render time, not pinned.

Panels:
  A. Strategy dominance vs realized regional sigma, both modes, replicate
     spread shaded.
  B. Mean aggregation size vs realized regional sigma, both modes.
  C. Monument investment vs realized regional sigma, both modes.
  D. Joint regime-shift signature: monument investment vs strategy
     dominance, colored by pre-/post-threshold.

Panels B, C, and D use the per-cell agg_size_signal/agg_size_random
(res.mean_aggregation_size) and monument_signal/monument_random
(res.final_monument_level, the cumulative monument stock) fields added to
scripts/analysis/signal_conditional_ablation_sweep.py 2026-09-02 (commit
ec11334) specifically for this figure. If an older sweep JSON predating
that change is loaded, this script still renders Panel A from real data
and prints a clear warning for B/C/D rather than fabricating values or
crashing, so the Makefile target still completes.

Input: results/ablation/phase_transition_sweep.json (stable path)
Output: figures/manuscript/figure_07_phase_transition.{png,pdf}
        results/ablation/phase_transition_summary.json (crossovers, both axes, both modes)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "scripts" / "analysis"))

# Project-wide zero-crossing rule (Ruling P2-11): one definition, shared
# with build_results_manifest.py, Figure S05 and the memory probe. This
# script previously carried a non-strict copy (y[i] <= 0 <= y[i+1]) that
# disagreed with the manifest's strict copy whenever a cell mean was
# exactly zero.
from axis_convention import crossover  # noqa: E402

INPUT_PATH = PROJECT / "results" / "ablation" / "phase_transition_sweep.json"
OUTPUT_DIR = PROJECT / "figures" / "manuscript"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
SUMMARY_PATH = PROJECT / "results" / "ablation" / "phase_transition_summary.json"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "font.size": 9,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

C_SIGNAL = "#D55E00"   # orange
C_RANDOM = "#5E3C99"   # purple
C_THRESH = "#666666"


def load_sweep():
    if not INPUT_PATH.exists():
        raise SystemExit(f"{INPUT_PATH} not found; run "
                          f"scripts/analysis/signal_conditional_ablation_sweep.py first.")
    with open(INPUT_PATH) as f:
        return json.load(f)


def main() -> None:
    d = load_sweep()
    site_targets = d["sigma_site_targets"]
    epsilon = d["epsilon"]
    sigma_star_regional = float(d["sigma_star_regional"])
    sigma_site_star = float(d["sigma_site_star"])
    n_reps = d["n_replicates"]

    # Bistable band upper edge: phi -> 0 limit of the invasion threshold.
    # Computed from the canonical core directly rather than hardcoded, so
    # this figure tracks the analytical value if parameters change.
    import sys
    sys.path.insert(0, str(PROJECT / "src"))
    from poverty_point.signaling_core import invasion_threshold
    sigma_band_upper = float(invasion_threshold(0.001, epsilon=epsilon, n_agg=25))

    def stats(dom_key, sigma_key):
        means, sds, sigmas = [], [], []
        for t in site_targets:
            doms = d[dom_key][str(t)]
            sig = d[sigma_key][str(t)]
            if doms:
                means.append(float(np.mean(doms)))
                sds.append(float(np.std(doms, ddof=1)) if len(doms) > 1 else 0.0)
            else:
                means.append(np.nan)
                sds.append(np.nan)
            sigmas.append(float(np.mean(sig)) if sig else np.nan)
        return np.array(means), np.array(sds), np.array(sigmas)

    sig_mean, sig_sd, sig_sigma = stats("dominance_signal", "mean_sigma_regional_signal")
    rnd_mean, rnd_sd, rnd_sigma = stats("dominance_random", "mean_sigma_regional_random")

    cross_sig_regional = crossover(sig_sigma, sig_mean)
    cross_rnd_regional = crossover(rnd_sigma, rnd_mean)
    cross_sig_site = (cross_sig_regional * (1.0 - epsilon)) if cross_sig_regional is not None else None
    cross_rnd_site = (cross_rnd_regional * (1.0 - epsilon)) if cross_rnd_regional is not None else None

    print(f"sigma_star_regional = {sigma_star_regional:.4f}, sigma_site_star = {sigma_site_star:.4f}")
    print(f"Signal-conditional crossover: regional = {cross_sig_regional}, site = {cross_sig_site}")
    print(f"Random-partner crossover:     regional = {cross_rnd_regional}, site = {cross_rnd_site}")

    # Guarded in case an older sweep JSON (predating commit ec11334) is
    # loaded; the figure still renders Panel A from real data in that case.
    has_agg_size = "agg_size_signal" in d and "agg_size_random" in d
    has_monument = "monument_signal" in d and "monument_random" in d

    # constrained_layout, not a tight savefig bbox, so the saved canvas is
    # exactly the declared 7 in (2100 px at 300 dpi).
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 6.4), constrained_layout=True)
    (ax_a, ax_b), (ax_c, ax_d) = axes

    def add_threshold_band(ax):
        ax.axvline(sigma_star_regional, color=C_THRESH, linewidth=1.0, linestyle="--", zorder=1)
        ax.axvspan(sigma_star_regional, sigma_band_upper, color="gray", alpha=0.12, zorder=0)

    def add_site_axis(ax):
        ax_top = ax.secondary_xaxis(
            "top", functions=(lambda s: s * (1.0 - epsilon), lambda s: s / (1.0 - epsilon))
        )
        ax_top.set_xlabel(r"$\sigma_{site}$", fontsize=8)
        ax_top.tick_params(labelsize=7)

    # --- Panel A: strategy dominance ---
    order_s = np.argsort(sig_sigma)
    order_r = np.argsort(rnd_sigma)
    ax_a.fill_between(sig_sigma[order_s], (sig_mean - sig_sd)[order_s], (sig_mean + sig_sd)[order_s],
                       color=C_SIGNAL, alpha=0.18)
    ax_a.plot(sig_sigma[order_s], sig_mean[order_s], "o-", color=C_SIGNAL, linewidth=1.8,
              markersize=5, label="Signal-conditional")
    valid_r = ~np.isnan(rnd_mean[order_r])
    if valid_r.any():
        ax_a.fill_between(rnd_sigma[order_r][valid_r], (rnd_mean - rnd_sd)[order_r][valid_r],
                           (rnd_mean + rnd_sd)[order_r][valid_r], color=C_RANDOM, alpha=0.18)
        ax_a.plot(rnd_sigma[order_r][valid_r], rnd_mean[order_r][valid_r], "s-", color=C_RANDOM,
                  linewidth=1.8, markersize=5, label="Random-partner")
    ax_a.axhline(0, color="black", linewidth=0.6)
    add_threshold_band(ax_a)
    ax_a.set_xlabel(r"$\sigma$ (regional)")
    ax_a.set_ylabel("Strategy dominance")
    ax_a.text(0.02, 0.95, "(A)", transform=ax_a.transAxes, fontsize=9,
              fontweight="bold", va="top")
    ax_a.legend(loc="lower right", fontsize=7, framealpha=0.9)
    add_site_axis(ax_a)

    # --- Panel B: aggregation size ---
    if has_agg_size:
        sig_agg = np.array([np.mean(d["agg_size_signal"][str(t)]) if d["agg_size_signal"][str(t)] else np.nan for t in site_targets])
        rnd_agg = np.array([np.mean(d["agg_size_random"][str(t)]) if d["agg_size_random"][str(t)] else np.nan for t in site_targets])
        ax_b.plot(sig_sigma[order_s], sig_agg[order_s], "o-", color=C_SIGNAL, linewidth=1.8, markersize=5)
        ax_b.plot(rnd_sigma[order_r], rnd_agg[order_r], "s-", color=C_RANDOM, linewidth=1.8, markersize=5)
        add_threshold_band(ax_b)
        ax_b.set_ylabel("Mean aggregation size\n(bands per gathering)")
    else:
        ax_b.text(0.5, 0.5, "aggregation size not recorded\nby this sweep JSON (stale, pre-ec11334)",
                   ha="center", va="center", fontsize=8, color=C_THRESH, transform=ax_b.transAxes)
        print("WARNING: Panel B (aggregation size) has no data; sweep JSON lacks "
              "agg_size_signal/agg_size_random (re-run the sweep script).")
    ax_b.set_xlabel(r"$\sigma$ (regional)")
    ax_b.text(0.02, 0.95, "(B)", transform=ax_b.transAxes, fontsize=9,
              fontweight="bold", va="top")
    add_site_axis(ax_b)

    # --- Panel C: monument investment ---
    if has_monument:
        sig_mon = np.array([np.mean(d["monument_signal"][str(t)]) if d["monument_signal"][str(t)] else np.nan for t in site_targets])
        rnd_mon = np.array([np.mean(d["monument_random"][str(t)]) if d["monument_random"][str(t)] else np.nan for t in site_targets])
        ax_c.plot(sig_sigma[order_s], sig_mon[order_s], "o-", color=C_SIGNAL, linewidth=1.8, markersize=5)
        ax_c.plot(rnd_sigma[order_r], rnd_mon[order_r], "s-", color=C_RANDOM, linewidth=1.8, markersize=5)
        add_threshold_band(ax_c)
        ax_c.set_ylabel("Monument investment\n(cumulative units)")
    else:
        ax_c.text(0.5, 0.5, "monument investment not recorded\nby this sweep JSON (stale, pre-ec11334)",
                   ha="center", va="center", fontsize=8, color=C_THRESH, transform=ax_c.transAxes)
        print("WARNING: Panel C (monument investment) has no data; sweep JSON lacks "
              "monument_signal/monument_random (re-run the sweep script).")
    ax_c.set_xlabel(r"$\sigma$ (regional)")
    ax_c.text(0.02, 0.95, "(C)", transform=ax_c.transAxes, fontsize=9,
              fontweight="bold", va="top")
    add_site_axis(ax_c)

    # --- Panel D: joint signature (monument vs dominance) ---
    if has_monument:
        above = sig_sigma[order_s] > sigma_star_regional
        ax_d.scatter(sig_mon[order_s][~above], sig_mean[order_s][~above], c=C_THRESH, s=20,
                     alpha=0.6, label="pre-threshold")
        ax_d.scatter(sig_mon[order_s][above], sig_mean[order_s][above], c=C_SIGNAL, s=28,
                     alpha=0.85, label="post-threshold")
        ax_d.set_xlabel("Monument investment (cumulative units)")
        ax_d.set_ylabel("Strategy dominance")
        ax_d.legend(loc="lower right", fontsize=7, framealpha=0.9)
    else:
        ax_d.text(0.5, 0.5, "requires monument investment,\nnot recorded by the current sweep script",
                   ha="center", va="center", fontsize=8, color=C_THRESH, transform=ax_d.transAxes)
        print("WARNING: Panel D (joint signature) has no data; requires the monument field.")
    ax_d.text(0.02, 0.95, "(D)", transform=ax_d.transAxes, fontsize=9,
              fontweight="bold", va="top")

    out_png = OUTPUT_DIR / "figure_07_phase_transition.png"
    out_pdf = OUTPUT_DIR / "figure_07_phase_transition.pdf"
    fig.savefig(out_png)
    fig.savefig(out_pdf)
    print(f"\nWrote {out_png}")
    print(f"Wrote {out_pdf}")

    summary = {
        "epsilon": epsilon,
        "epsilon_applied": d.get("epsilon_applied"),
        "core": d.get("core"),
        "sweep_git_head": d.get("git_head"),
        "n_replicates_per_cell": n_reps,
        "sigma_star_regional": sigma_star_regional,
        "sigma_site_star": sigma_site_star,
        "bistable_band_regional": [sigma_star_regional, sigma_band_upper],
        "crossover_signal_regional": cross_sig_regional,
        "crossover_random_regional": cross_rnd_regional,
        "crossover_signal_site": cross_sig_site,
        "crossover_random_site": cross_rnd_site,
        "threshold_shift_regional": (
            cross_rnd_regional - cross_sig_regional
            if (cross_rnd_regional is not None and cross_sig_regional is not None) else None
        ),
        "threshold_shift_site": (
            cross_rnd_site - cross_sig_site
            if (cross_rnd_site is not None and cross_sig_site is not None) else None
        ),
        "has_aggregation_size": has_agg_size,
        "has_monument": has_monument,
    }
    with open(SUMMARY_PATH, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Wrote {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
