#!/usr/bin/env python3
"""Multilevel-selection (Price equation) decomposition figure for the JAMT
manuscript. Two panels:

A. Schematic of two groups: an aggregator-majority group and an
   independent-majority group. Within each group, cooperators pay a fitness
   cost relative to free-riders (within-group selection penalizes the
   aggregator strategy). Across groups, the aggregator-majority group has
   higher mean fitness when environmental uncertainty is high enough that
   network-mediated buffering matters (between-group selection rewards
   cooperator-majority groups).

B. Within-group, between-group, and net selection on the aggregator
   strategy as a function of environmental uncertainty sigma. The within
   component is a constant cost -C; the between component grows with sigma
   as shortfall risk makes cooperative buffering more valuable; the net
   crosses zero at sigma* where the two components balance.

The figure is illustrative rather than calibration-bound: parameter values
are chosen so the threshold lands on the manuscript's sigma* = 0.487
(canonical core, epsilon = 0.35, n_agg = 25; see
results/analysis/canonical_threshold_summary.json) without invoking the
full feedback-loop equilibrium machinery.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from matplotlib.patches import FancyArrowPatch


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from poverty_point.signaling_core import (  # noqa: E402
    critical_threshold as _critical_threshold,
)
OUTPUT_DIR = PROJECT_ROOT / "figures" / "manuscript"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
PRICE_DECOMP_PATH = PROJECT_ROOT / "results" / "analysis" / "price_decomposition.json"


def load_empirical_price(burn_in: int = 50):
    """Load the stable Price-decomposition output and aggregate per scenario.

    Reads results/analysis/price_decomposition.json (stable path; produced
    by scripts/analysis/run_price_decomposition.py under the canonical
    core), which carries the three regional-axis scenarios sigma_target in
    {0.20, 0.487, 0.64} under "scenarios". Returns dict
    {scenario_name: {sigma_target, S_mean, S_sd}} pooling all replicates'
    post-burn-in selection-term values. Returns empty dict if no output
    file is present.
    """
    if not PRICE_DECOMP_PATH.exists():
        return {}
    with open(PRICE_DECOMP_PATH) as f:
        data = json.load(f)
    scenarios = data.get("scenarios", data)  # tolerate either shape
    out = {}
    for scen, payload in scenarios.items():
        S_pooled = []
        for rep in payload.get("reps", []):
            d = rep.get("decomposition", {})
            for y, s in zip(d.get("year", []), d.get("selection", [])):
                if y >= burn_in and s is not None and np.isfinite(s):
                    S_pooled.append(s)
        if S_pooled:
            arr = np.array(S_pooled)
            out[scen] = {
                "sigma_target": payload["sigma_target"],
                "mean_sigma_regional": payload.get("mean_sigma_regional"),
                "S_mean": float(arr.mean()),
                "S_sd": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
                "n": int(len(arr)),
                "n_reps": len(payload.get("reps", [])),
            }
    return out


# ── Style ──────────────────────────────────────────────────────────────────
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

C_AGG = "#D55E00"   # Aggregator (orange)
C_IND = "#5E3C99"   # Independent (purple)
C_WITHIN = "#B2182B"  # within-group selection (red)
C_BETWEEN = "#2166AC"  # between-group selection (blue)
C_NET = "#1B7837"   # net selection (green)
C_THRESH = "#666666"


# ── Illustrative parameters ───────────────────────────────────────────────
# Cost of cooperation paid by aggregators (within-group penalty)
C_COOP = 0.10
# Ecotone advantage at the gathering site
EPSILON = 0.35
# Network saturation curvature (mild superlinearity in benefit)
GAMMA = 1.4

# The schematic's threshold is the canonical one, computed here rather than
# matched by a hand-tuned coefficient. B_COEF was pinned at 0.2381, which put
# the crossing at 0.4343, the threshold before ruling R4 charged the exotic
# acquisition cost; the caption meanwhile says the schematic lands near the
# calibrated sigma*, so the two drifted apart the moment the cost changed.
# Solving B_COEF * sigma^GAMMA * (1 + EPSILON) = C_COOP for the coefficient
# instead makes the crossing track the core by construction.
SIGMA_STAR = float(_critical_threshold(epsilon=EPSILON, n_agg=25)['sigma_star'])
B_COEF = C_COOP / ((1.0 + EPSILON) * SIGMA_STAR ** GAMMA)


def cost_component(_sigma: np.ndarray) -> np.ndarray:
    """Constant aggregation cost -C_total borne by the aggregator strategy.

    This is the cost side of the between-strategy comparison
    (1 - C_total) * S * K_build against S * K_non. It is not a within-group
    selection differential: inside an aggregation the positional return to
    visible contribution exceeds the contribution cost.
    """
    return np.full_like(_sigma, -C_COOP)


def benefit_component(sigma: np.ndarray) -> np.ndarray:
    """Survival and war-avoidance benefit, growing with uncertainty.

    Aggregating bands outperform independent bands by an amount that scales
    with sigma (more shortfall years mean more value to network-mediated
    buffering and to deterrence) and with ecotone advantage epsilon.
    """
    return B_COEF * np.power(np.clip(sigma, 0.0, None), GAMMA) * (1.0 + EPSILON)


def net_selection(sigma: np.ndarray) -> np.ndarray:
    return cost_component(sigma) + benefit_component(sigma)


# ── Panel A: schematic of two groups ──────────────────────────────────────
def draw_panel_a(ax) -> None:
    ax.set_xlim(0, 10)
    # Trimmed from (-1.6, 9): the panel is drawn at equal aspect, so a
    # shorter y span lets the same width map to more inches and keeps the
    # two group labels from colliding at the 7 in page width.
    ax.set_ylim(-1.0, 8.9)
    ax.set_aspect("equal")
    ax.axis("off")

    # Two group circles
    gx_agg, gy_agg, gr = 2.6, 4.5, 1.55
    gx_ind, gy_ind = 7.4, 4.5

    ax.add_patch(
        plt.Circle((gx_agg, gy_agg), gr, facecolor="#FFF1E0",
                   edgecolor=C_AGG, linewidth=2.0)
    )
    ax.add_patch(
        plt.Circle((gx_ind, gy_ind), gr, facecolor="#F2EBFB",
                   edgecolor=C_IND, linewidth=2.0)
    )

    rng = np.random.default_rng(42)

    def scatter_bands(cx, cy, n_agg, n_ind):
        thetas = rng.uniform(0, 2 * np.pi, n_agg + n_ind)
        rs = rng.uniform(0.20, gr - 0.45, n_agg + n_ind)
        xs = cx + rs * np.cos(thetas)
        ys = cy + rs * np.sin(thetas)
        ax.scatter(xs[:n_agg], ys[:n_agg], s=70, c=C_AGG,
                   edgecolors="black", linewidths=0.5, zorder=3)
        ax.scatter(xs[n_agg:], ys[n_agg:], s=70, c=C_IND,
                   edgecolors="black", linewidths=0.5, zorder=3)

    scatter_bands(gx_agg, gy_agg, n_agg=8, n_ind=2)
    scatter_bands(gx_ind, gy_ind, n_agg=2, n_ind=8)

    # Group labels just above the circles
    ax.text(gx_agg, gy_agg + gr + 0.20,
            "Aggregator-majority group\n($\\phi = 0.8$)",
            ha="center", va="bottom", fontsize=9.5, fontweight="bold",
            color=C_AGG)
    ax.text(gx_ind, gy_ind + gr + 0.20,
            "Independent-majority group\n($\\phi = 0.2$)",
            ha="center", va="bottom", fontsize=9.5, fontweight="bold",
            color=C_IND)

    # Per-group annotations under each circle
    ax.text(gx_agg, gy_agg - gr - 0.30,
            "Denser cooperation network\nat the gathering",
            ha="center", va="top", fontsize=8.5, color=C_AGG)
    ax.text(gx_ind, gy_ind - gr - 0.30,
            "Kin network only",
            ha="center", va="top", fontsize=8.5, color=C_IND)

    # Canonical within-group and between-strategy reading
    ax.text((gx_agg + gx_ind) / 2, gy_agg - gr - 1.45,
            "Within an aggregation the positional return to visible\n"
            "contribution exceeds the contribution cost.",
            ha="center", va="top", fontsize=8.5, color=C_WITHIN)
    ax.text((gx_agg + gx_ind) / 2, gy_agg - gr - 2.25,
            r"Between strategies: $(1 - C_{total})\,S\,K_{build}$"
            r" against $S\,K_{non}$",
            ha="center", va="top", fontsize=8.5, color=C_BETWEEN)

    # Between-group arrow
    arrow_y = gy_agg + gr + 1.40
    arrow = FancyArrowPatch((gx_agg + gr + 0.10, arrow_y),
                            (gx_ind - gr - 0.10, arrow_y),
                            arrowstyle="-|>", mutation_scale=18,
                            color=C_BETWEEN, linewidth=2.0)
    ax.add_patch(arrow)
    ax.text((gx_agg + gx_ind) / 2, arrow_y + 0.30,
            r"Between-group: $\overline{W}_A > \overline{W}_I$"
            r"  (when $\sigma > \sigma^*$)",
            ha="center", va="bottom", fontsize=9, color=C_BETWEEN,
            fontweight="bold")

    # Legend (bands) at bottom
    leg_handles = [
        mpatches.Patch(color=C_AGG, label="Aggregator band"),
        mpatches.Patch(color=C_IND, label="Independent band"),
    ]
    ax.legend(handles=leg_handles, loc="lower center",
              bbox_to_anchor=(0.5, 0.0), ncol=2, frameon=False, fontsize=9)

    # Panel label
    ax.text(0.0, 8.5, "(A)", fontsize=13, fontweight="bold")


# ── Panel B: decomposition vs sigma ───────────────────────────────────────
def draw_panel_b(ax) -> None:
    sigma_grid = np.linspace(0.0, 0.8, 400)
    within = cost_component(sigma_grid)
    between = benefit_component(sigma_grid)
    net = net_selection(sigma_grid)

    ax.axhline(0.0, color="black", linewidth=0.7, zorder=1)
    ax.fill_between(sigma_grid, 0.0, between, color=C_BETWEEN,
                    alpha=0.12, zorder=1)
    ax.fill_between(sigma_grid, within, 0.0, color=C_WITHIN,
                    alpha=0.12, zorder=1)

    ax.plot(sigma_grid, within, color=C_WITHIN, linewidth=2.2,
            label=r"Constant cost $-C_{total}$ (illustrative)")
    ax.plot(sigma_grid, between, color=C_BETWEEN, linewidth=2.2,
            label=r"Survival and war-avoidance benefit "
                  r"$B(\sigma)(1+\varepsilon)$ (illustrative)")
    ax.plot(sigma_grid, net, color=C_NET, linewidth=2.6,
            label=r"Net: cost + benefit (illustrative)")

    # Empirical overlay: the expected-fitness index S_W from the ABM Price
    # run (post-burn-in mean ± SD pooled across replicates). S_W contrasts
    # the two strategies' analytical expected fitness weighted by the
    # band-frequency variance, so it is the like-for-like companion of the
    # analytical net curve. The realized person-weighted selection term of
    # Figure S05 is two orders of magnitude smaller and is not drawn here.
    emp = load_empirical_price()
    if emp:
        # Order by sigma for clean plotting
        items = sorted(emp.items(), key=lambda kv: kv[1]["sigma_target"])
        sigmas = [v["sigma_target"] for _, v in items]
        S_means = [v["S_mean"] for _, v in items]
        S_sds = [v["S_sd"] for _, v in items]
        ax.errorbar(sigmas, S_means, yerr=S_sds,
                    fmt="o", color="black", markersize=8,
                    markerfacecolor="white", markeredgewidth=1.8,
                    capsize=4, capthick=1.4, elinewidth=1.4, zorder=5,
                    label=r"Expected-fitness index $S_W$ from ABM (mean ± SD, post-burn-in)")
        # Annotate each point with the sigma value. Anchored to the end of
        # the error bar rather than to the marker centre, and centred
        # horizontally, so the label clears both the 8 pt marker and the
        # error-bar caps. A fixed (8, -6) offset from the centre put every
        # label on top of its own marker.
        for sig, S, sd in zip(sigmas, S_means, S_sds):
            above = S > 0
            ax.annotate(f"σ={sig:.2f}",
                        xy=(sig, S + sd if above else S - sd),
                        xytext=(0, 9 if above else -17),
                        textcoords="offset points", ha="center",
                        va="bottom" if above else "top",
                        fontsize=8, color="black", alpha=0.85)

    # Threshold marker
    ax.axvline(SIGMA_STAR, color=C_THRESH, linewidth=1.0, linestyle="--",
               zorder=1)
    ax.text(SIGMA_STAR, 0.16,
            rf"  $\sigma^* \approx {SIGMA_STAR:.3f}$",
            ha="left", va="bottom", fontsize=9.5, color=C_THRESH,
            fontweight="bold")

    # Annotations for selection regimes
    # Placed where the pink region is wide enough to hold two lines clear of
    # the net curve. At x = 0.13 the net curve runs through this label.
    ax.annotate("Independents favored\n(net selection < 0)",
                xy=(0.365, -0.080), ha="center", va="center",
                fontsize=9, color=C_IND)
    ax.annotate("Aggregators favored\n(net selection > 0)",
                xy=(0.66, 0.105), ha="center", va="center",
                fontsize=9, color=C_AGG)

    ax.set_xlim(0.0, 0.8)
    ax.set_ylim(-0.18, 0.20)
    ax.set_xlabel(r"Environmental uncertainty $\sigma$")
    ax.set_ylabel("Selection coefficient on aggregator strategy")
    ax.legend(loc="lower right", framealpha=0.92, fontsize=8)

    # Panel label, placed in axes fraction to match panel A's inset position
    # rather than floating outside the data area on the left.
    ax.text(0.015, 0.975, "(B)", fontsize=13, fontweight="bold",
            transform=ax.transAxes, ha="left", va="top")


def main() -> None:
    # Stacked rather than side by side: at the 7 in page width two panels
    # abreast leave 3.5 in each, too narrow for panel A's text. constrained
    # layout with no tight savefig bbox keeps the canvas at exactly 7 in.
    fig = plt.figure(figsize=(7.0, 9.6), layout="constrained")
    gs = fig.add_gridspec(2, 1, height_ratios=[1.15, 1.0])
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[1, 0])

    draw_panel_a(ax_a)
    draw_panel_b(ax_b)

    out_png = OUTPUT_DIR / "figure_03_mls_decomposition.png"
    out_pdf = OUTPUT_DIR / "figure_03_mls_decomposition.pdf"
    fig.savefig(out_png, dpi=300)
    fig.savefig(out_pdf)
    print(f"wrote {out_png}")
    print(f"wrote {out_pdf}")
    print(f"sigma* (canonical, drawn in panel B) = {SIGMA_STAR:.4f}")
    print(f"B_COEF derived to place the crossing there = {B_COEF:.4f}")


if __name__ == "__main__":
    main()
