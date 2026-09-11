#!/usr/bin/env python3
"""Figure 5: Fitness crossover and the invasion/maintenance thresholds.

Two-panel figure, both panels closed-form (no simulation dependency):

- Panel A: Expected fitness W_agg(sigma) and W_ind(sigma) on the regional
  sigma axis at epsilon = 0.35, with the maintenance threshold sigma* marked
  by a vertical line and the corresponding site-axis threshold sigma_site*
  marked as a small tick on the same axis (sigma_site* = sigma*(1 - epsilon)
  is a distinct quantity from sigma*, shown here only for reference). The
  Poverty Point regional estimate sigma = 0.64 is marked for comparison.
- Panel B: The boundary of the bistable region in (sigma, phi) space, drawn
  two ways that must coincide: sigma*_inv(phi) (`invasion_threshold`), and
  the critical adoption fraction phi*(sigma) for sigma inside the bistable
  band (`critical_adoption_fraction`). The band runs from sigma* (phi = 1,
  the maintenance threshold) up to the phi -> 0 limit of sigma*_inv, where
  aggregation invades unconditionally. That limit is evaluated at PHI_MIN,
  the same value Figure 7 uses for the band it shades, so the two figures
  cannot disagree about where the band ends.

  The Poverty Point regional estimate sigma = 0.64 is marked at its own
  phi*, computed rather than pinned. Under the pre-R4 cost it fell above the
  band, and the marker was drawn at phi* = 0 with a label saying so; with
  the exotic acquisition cost in C_total the site sits inside the band and
  the marker moves up to the critical mass the mean field requires there.
"""

from __future__ import annotations
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from poverty_point.signaling_core import (
    AggregationParams,
    ConflictParams,
    NetworkParams,
    SignalingParams,
    critical_adoption_fraction,
    critical_threshold,
    fitness_advantage,
    independent_expected_fitness,
    invasion_threshold,
)


OUTPUT_DIR = (_REPO_ROOT / 'figures/manuscript')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Arial", "Helvetica", "DejaVu Sans"]
plt.rcParams["font.size"] = 10

# The manuscript strategy pair, as in Figures 3, 6, 7, 9 and S07. This
# script drew near-misses of both (#d4760a, #7b3294), which left Figure 5
# the one panel outside the palette the other figures cite it as sharing.
C_AGG = "#D55E00"
C_IND = "#5E3C99"

EPSILON = 0.35
N_AGG = 25
SIGMA_PP = 0.64


def main():
    sig_p = SignalingParams()
    net_p = NetworkParams()
    conf_p = ConflictParams()
    agg_p = AggregationParams()

    # --- Panel A: fitness curves on the regional sigma axis ---
    sigmas = np.linspace(0.05, 1.0, 80)
    diff = np.array([
        fitness_advantage(
            s, epsilon=EPSILON, n_agg=N_AGG, travel_distance=100.0,
            sig_params=sig_p, net_params=net_p, conf_params=conf_p, agg_params=agg_p,
        )
        for s in sigmas
    ])
    w_ind = np.array([
        independent_expected_fitness(s, net_params=net_p, conf_params=conf_p)
        for s in sigmas
    ])
    w_agg = w_ind + diff

    ct = critical_threshold(
        epsilon=EPSILON, n_agg=N_AGG,
        sig_params=sig_p, net_params=net_p, conf_params=conf_p, agg_params=agg_p,
    )
    sigma_star = ct["sigma_star"]
    sigma_site_star = ct["sigma_site_star"]

    # --- Panel B: bistable-region boundary, two independent computations ---
    # The phi -> 0 limit of the invasion threshold, matching Figure 7's
    # shaded band (create_figure_07_phase_transition.py uses the same value).
    PHI_MIN = 0.001
    phis = np.concatenate(([PHI_MIN], np.linspace(0.02, 1.0, 60)))
    sigma_inv = np.array([
        invasion_threshold(
            float(phi), epsilon=EPSILON, n_agg=N_AGG,
            sig_params=sig_p, net_params=net_p, conf_params=conf_p, agg_params=agg_p,
        )
        for phi in phis
    ])
    sigma_upper = float(sigma_inv[np.argmin(phis)])  # the phi -> PHI_MIN limit

    sigma_band = np.linspace(sigma_star, sigma_upper, 60)
    phi_star = np.array([
        critical_adoption_fraction(
            float(s), epsilon=EPSILON, n_agg=N_AGG,
            sig_params=sig_p, net_params=net_p, conf_params=conf_p, agg_params=agg_p,
        )
        for s in sigma_band
    ])

    # constrained layout with no tight savefig bbox, so the saved canvas is
    # exactly the declared 7 in (2100 px at 300 dpi).
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 3.0), layout="constrained")

    # Panel A
    ax1.plot(sigmas, w_agg, color=C_AGG, linewidth=1.8, label="$W_{agg}$ (aggregator)")
    ax1.plot(sigmas, w_ind, color=C_IND, linewidth=1.8, label="$W_{ind}$ (independent)")
    # Open a clear strip at the top of the panel and stop the two vertical
    # reference lines below it, so the legend can sit up there without
    # covering anything. The legend used to sit lower-left, directly on top
    # of the sigma_site* tick this panel exists to show.
    y_lo = float(min(w_agg.min(), w_ind.min()))
    y_hi = float(max(w_agg.max(), w_ind.max()))
    y_pad = 0.04 * (y_hi - y_lo)
    ax1.set_ylim(y_lo - y_pad, y_hi + 0.42 * (y_hi - y_lo))
    LINE_TOP = 0.72  # axes fraction; legend occupies the strip above this

    ax1.axvline(sigma_star, color="black", linestyle="--", linewidth=1.0,
                alpha=0.8, ymax=LINE_TOP, label=f"$\\sigma^* = {sigma_star:.3f}$")
    ax1.axvline(SIGMA_PP, color="#d62728", linestyle=":", linewidth=1.4,
                ymax=LINE_TOP, label=f"PP $\\sigma = {SIGMA_PP}$")
    # Site-axis threshold tick: sigma_site* is a distinct (site-axis) quantity,
    # marked here for reference only, not compared directly to the W curves.
    # Labelled in place as well as in the legend, so the reader can find it on
    # the axis without matching a legend swatch to a 6 pt marker.
    ax1.plot([sigma_site_star], [0.0], marker="^", color="#2c7fb8",
              markersize=6, clip_on=False, zorder=5,
              transform=ax1.get_xaxis_transform(),
              label=f"$\\sigma_{{site}}^* = {sigma_site_star:.3f}$")
    ax1.annotate(f"$\\sigma_{{site}}^* = {sigma_site_star:.3f}$",
                 xy=(sigma_site_star, 0.0), xycoords=ax1.get_xaxis_transform(),
                 xytext=(0, 14), textcoords="offset points",
                 ha="center", va="bottom", fontsize=6.5, color="#2c7fb8")

    ax1.set_xlabel("Environmental uncertainty $\\sigma$ (regional)", fontsize=9)
    ax1.set_ylabel("Expected fitness $W$", fontsize=9)
    ax1.text(0.02, 0.95, "(A)", transform=ax1.transAxes, fontsize=9,
              fontweight="bold", va="top")
    ax1.legend(loc="upper right", fontsize=6.5, framealpha=0.9)
    ax1.set_xlim(0.05, 1.0)
    ax1.tick_params(labelsize=8)

    # Panel B
    ax2.plot(sigma_inv, phis, color="black", linewidth=1.8,
              label="$\\sigma^*_{inv}(\\phi)$")
    ax2.plot(sigma_band, phi_star, color=C_AGG, linewidth=1.4,
              linestyle="--", label="$\\phi^*(\\sigma)$")
    ax2.axvspan(sigma_star, sigma_upper, color="gray", alpha=0.15,
                label="bistable band")
    ax2.axvline(SIGMA_PP, color="#d62728", linestyle=":", linewidth=1.4)
    phi_star_pp = float(critical_adoption_fraction(
        SIGMA_PP, epsilon=EPSILON, n_agg=N_AGG,
        sig_params=sig_p, net_params=net_p, conf_params=conf_p, agg_params=agg_p,
    ))
    ax2.plot([SIGMA_PP], [phi_star_pp], marker="o", color="#d62728", markersize=5,
              zorder=5,
              label=f"PP $\\sigma = {SIGMA_PP}$ ($\\phi^* = {phi_star_pp:.3f}$)")

    ax2.set_xlabel("Environmental uncertainty $\\sigma$ (regional)", fontsize=9)
    ax2.set_ylabel("Adoption fraction $\\phi$", fontsize=9)
    ax2.text(0.02, 0.95, "(B)", transform=ax2.transAxes, fontsize=9,
              fontweight="bold", va="top")
    ax2.legend(loc="upper right", fontsize=6.5, framealpha=0.9)
    ax2.set_xlim(sigma_star - 0.03, SIGMA_PP + 0.03)
    ax2.set_ylim(-0.05, 1.05)
    ax2.tick_params(labelsize=8)


    out_png = OUTPUT_DIR / "figure_05_fitness_crossover.png"
    out_pdf = OUTPUT_DIR / "figure_05_fitness_crossover.pdf"
    fig.savefig(out_png, dpi=300, facecolor="white")
    fig.savefig(out_pdf, facecolor="white")
    print(f"Saved {out_png}")
    print(f"Saved {out_pdf}")
    print(f"sigma_star (regional, eps={EPSILON}): {sigma_star:.4f}")
    print(f"sigma_site_star: {sigma_site_star:.4f}")
    print(f"bistable band: [{sigma_star:.4f}, {sigma_upper:.4f}] "
          f"(upper edge at phi = {PHI_MIN})")
    print(f"PP sigma={SIGMA_PP} above band: {SIGMA_PP > sigma_upper}")
    plt.close(fig)


if __name__ == "__main__":
    main()
