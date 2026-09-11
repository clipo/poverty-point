"""Diagnostic figure for the joint Monte Carlo posterior on threshold proximity
(site axis).

Three-panel figure, all built from the per-sample arrays in
results/bayesian/joint_parameter_uncertainty_samples.json (written by
scripts/analysis/joint_parameter_uncertainty.py; team-lead ruling
2026-09-02: one source of truth, this script runs no MC of its own):

A. Joint posterior on (sigma_site, sigma_site_star) with a y = x reference line;
   sigma_site = sigma*(1-epsilon) is compared with sigma_site_star =
   sigma_star*(1-epsilon), the site-axis pair (axis_convention.py).
B. Marginal posterior on (sigma_site - sigma_site_star) (gap_site), with the
   fixed-parameters-only baseline P(sigma > sigma_star) marked as a
   reference line (read from results/bayesian/joint_parameter_uncertainty.json's
   P_baseline_sigma_epsilon_only summary statistic; no separate MC is run
   to reconstruct that baseline's full distribution).
C. Per-parameter posterior marginals for the five joint-MC parameters
   (C_signal, C_opportunity, k_max, M_half, gamma; lambda_W is no longer a
   free parameter in the canonical core), conditional on the
   above-threshold subset within the same sample set, showing how much the
   joint posterior moves the marginal of each from its prior.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "figures" / "supplemental"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
SAMPLES_PATH = ROOT / "results" / "bayesian" / "joint_parameter_uncertainty_samples.json"
SUMMARY_PATH = ROOT / "results" / "bayesian" / "joint_parameter_uncertainty.json"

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

C_POST = "#2166AC"
C_PRIOR = "#999999"
C_THRESH = "#B2182B"


def load_samples():
    if not SAMPLES_PATH.exists():
        raise SystemExit(
            f"{SAMPLES_PATH} not found. Run "
            f"scripts/analysis/joint_parameter_uncertainty.py first; it writes "
            f"this samples file as part of its normal output (no flag needed)."
        )
    with open(SAMPLES_PATH) as f:
        return json.load(f)


def load_baseline_p():
    """Fixed-parameters-only baseline P(above), a scalar already computed by
    joint_parameter_uncertainty.py -- no MC re-run needed for this reference
    line."""
    if not SUMMARY_PATH.exists():
        return None
    with open(SUMMARY_PATH) as f:
        summary = json.load(f)
    return summary.get("P_baseline_sigma_epsilon_only")


def main() -> None:
    d = load_samples()
    sigma_site = np.array(d["sigma_site"])
    sigma_site_star = np.array(d["sigma_site_star"])
    gap_site = np.array(d["gap_site"])
    above = np.array(d["above"], dtype=bool)
    params = d["params"]
    n = d["N"]
    print(f"Loaded {SAMPLES_PATH}: N={n} samples (seed={d.get('seed')}, "
          f"git_head={d.get('git_head')})")

    P_joint_site = float(above.mean())
    print(f"P(sigma_site > sigma_site_star) = {P_joint_site:.3f}")

    P_baseline = load_baseline_p()
    if P_baseline is not None:
        print(f"Fixed-parameters-only baseline P(sigma > sigma_star) = {P_baseline:.3f} "
              f"(from {SUMMARY_PATH.name}, not re-computed here)")

    # Build figure
    # Three panels abreast at the 7 in page width leave about 2.3 in each,
    # which the axis labels do not survive. Panels A and B share the top row
    # and the wider per-parameter panel C takes the bottom. constrained
    # layout with no tight savefig bbox keeps the canvas at exactly 7 in.
    fig = plt.figure(figsize=(7.0, 6.6), layout="constrained")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.15])

    # Panel A: joint posterior scatter, site axis
    ax_a = fig.add_subplot(gs[0, 0])
    ax_a.scatter(sigma_site[~above], sigma_site_star[~above],
                 s=4, c=C_PRIOR, alpha=0.4,
                 label=f"$\\sigma_{{site}} \\leq \\sigma_{{site}}^*$ ({(~above).sum()})")
    ax_a.scatter(sigma_site[above], sigma_site_star[above],
                 s=4, c=C_POST, alpha=0.55,
                 label=f"$\\sigma_{{site}} > \\sigma_{{site}}^*$ ({above.sum()})")
    lim = (0.0, max(sigma_site.max(), sigma_site_star.max()) * 1.05)
    ax_a.plot(lim, lim, color=C_THRESH, linewidth=1.2, linestyle="--", zorder=5)
    ax_a.set_xlim(lim)
    ax_a.set_ylim(lim)
    ax_a.set_xlabel(r"$\sigma_{site}$ (prior MC sample, site axis)")
    ax_a.set_ylabel(r"$\sigma_{site}^*$ (model-derived, site axis)")
    ax_a.set_aspect("equal")
    # Lower right: the sample cloud sits between about 0.15 and 0.30 on the
    # y axis, so this corner is empty. An upper-left legend sat on the
    # y = x reference line.
    ax_a.legend(loc="lower right", framealpha=0.92)
    ax_a.text(0.97, 0.98, "(A)", transform=ax_a.transAxes, fontsize=12, fontweight="bold",
              va="top", ha="right")

    # Panel B: marginal posterior on sigma_site - sigma_site_star (gap_site)
    ax_b = fig.add_subplot(gs[0, 1])
    ax_b.hist(gap_site, bins=36, density=True, alpha=0.55, color=C_POST,
              label=f"Joint posterior ($P = {P_joint_site:.2f}$)", edgecolor="white", linewidth=0.4)
    ax_b.axvline(0, color=C_THRESH, linewidth=1.0, linestyle="--", zorder=5)
    if P_baseline is not None:
        ax_b.axvline(gap_site.mean(), color=C_POST, linewidth=0.9, linestyle=":",
                     alpha=0.9,
                     label=f"posterior mean = {gap_site.mean():+.3f}")
        # Right-hand side, where the distribution's tail is low. At (0.02, 0.85)
        # this sat on top of the tallest bars.
        ax_b.text(0.98, 0.72,
                   f"Fixed-parameters-only baseline\n$P(\\sigma>\\sigma^*)$ = {P_baseline:.2f}",
                   transform=ax_b.transAxes, fontsize=7, color=C_THRESH,
                   va="top", ha="right")
    # Headroom so the upper-left legend clears the tallest bar. Adding the
    # posterior-mean entry made the box taller and it reached the peak.
    ax_b.set_ylim(0, ax_b.get_ylim()[1] * 1.32)
    ax_b.set_xlabel(r"$\sigma_{site} - \sigma_{site}^*$")
    ax_b.set_ylabel("Posterior density")
    ax_b.legend(loc="upper left", framealpha=0.92)
    ax_b.text(0.97, 0.98, "(B)", transform=ax_b.transAxes, fontsize=12, fontweight="bold",
              va="top", ha="right")

    # Panel C: per-parameter posterior marginals (5 canonical-core parameters)
    ax_c = fig.add_subplot(gs[1, :])
    bounds = d.get("parameter_bounds_used", {})
    param_order = ["C_signal", "C_opportunity", "k_max", "M_half", "gamma"]
    param_labels = [
        r"$C_{signal}$", r"$C_{opp}$",
        r"$k_{max}$", r"$M_{half}$", r"$\gamma$",
    ]
    n_p = len(param_order)
    y = np.arange(n_p)[::-1]
    # Each row is rescaled to its own prior support, so 0 is that parameter's
    # lower bound and 1 its upper bound. Drawn in raw parameter units on one
    # shared axis, k_max (3 to 9) and M_half set the scale and the other three
    # rows collapse to slivers at the origin, which makes the panel's claim
    # (no parameter is confined to a sub-region of its prior) unreadable for
    # exactly the parameters it matters most for. The raw bounds are printed
    # at the end of each row so the units are recoverable.
    for i, p in enumerate(param_order):
        lo, hi = bounds.get(p, (np.nan, np.nan))
        width = hi - lo
        if not np.isfinite(width) or width <= 0:
            continue
        ax_c.barh(y[i], 1.0, left=0.0, height=0.6, color=C_PRIOR, alpha=0.35,
                  edgecolor="none", zorder=1)
        post = np.array(params[p])[above]
        if len(post) > 0:
            q_lo, q_hi = np.percentile(post, [2.5, 97.5])
            med = np.median(post)
            f_lo, f_hi = (q_lo - lo) / width, (q_hi - lo) / width
            ax_c.barh(y[i], f_hi - f_lo, left=f_lo, height=0.4, color=C_POST,
                      alpha=0.85, edgecolor="white", linewidth=0.5, zorder=2)
            ax_c.scatter((med - lo) / width, y[i], s=22, c="white",
                         edgecolors="black", linewidths=0.7, zorder=3)
        ax_c.text(1.02, y[i], f"[{lo:g}, {hi:g}]", va="center", ha="left",
                  fontsize=7, color=C_THRESH)

    ax_c.set_yticks(y)
    ax_c.set_yticklabels(param_labels)
    ax_c.set_xlim(-0.02, 1.18)
    # Clear band above the top row to hold the legend. Placed lower-right it
    # covered the gamma row's printed bounds.
    ax_c.set_ylim(-0.55, float(n_p) + 0.45)
    ax_c.set_xticks([0.0, 0.25, 0.5, 0.75, 1.0])
    ax_c.set_xlabel("Position within prior support "
                    "(0 = lower bound, 1 = upper bound; raw bounds at right)")
    ax_c.text(0.01, 0.98, "(C)", transform=ax_c.transAxes, fontsize=12, fontweight="bold",
              va="top")

    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor=C_PRIOR, alpha=0.35, label="Prior support (Table S2 bounds)"),
        Patch(facecolor=C_POST, alpha=0.85, label="95% posterior CI (above-threshold subset)"),
    ]
    ax_c.legend(handles=legend_elements, loc="upper right", framealpha=0.92,
                fontsize=7.5, ncol=2)

    out_png = OUTPUT_DIR / "figure_S02_joint_mc_diagnostic.png"
    out_pdf = OUTPUT_DIR / "figure_S02_joint_mc_diagnostic.pdf"
    fig.savefig(out_png)
    fig.savefig(out_pdf)
    print(f"\nWrote {out_png}")
    print(f"Wrote {out_pdf}")


if __name__ == "__main__":
    main()
