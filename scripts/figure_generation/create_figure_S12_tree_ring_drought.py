#!/usr/bin/env python3
"""Figure S12: the Poverty Point white oak chronology and the regional drought record.

  A. Residual ring-width index, 1855-2010 (Stahle, Edmondson, and Stahle 2013),
     with the summers of severe drought in the instrumental record marked.
  B. Residual index against June-August PMDI, 1895-2010, with the posterior
     regression line and its 95% interval.
  C. Reconstructed June-August PMDI for Louisiana Climate Division 2, 997-1978
     (Living Blended Drought Atlas), and the number of severe-drought summers
     in each century.

Reads the workbook in pdfs/ (not tracked) and data/raw/noaa_louisiana_division_2/.
Output: figures/supplemental/figure_S12_tree_ring_drought.png + .pdf
"""
from pathlib import Path
import sys

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tree_ring_climate as trc  # noqa: E402
from fig_style import apply_style, panel_label, OI  # noqa: E402

OUT = ROOT / "figures" / "supplemental"


def main():
    apply_style()
    rng = np.random.default_rng(trc.SEED)
    ch = trc.load_chronology()
    pmdi = trc.load_monthly("pmdidv")
    lbda = trc.load_lbda()

    fig = plt.figure(figsize=(7, 7.2))
    gs = fig.add_gridspec(3, 3, height_ratios=[1, 1.25, 1.1], hspace=0.5, wspace=0.5)
    ax_a = fig.add_subplot(gs[0, :])
    ax_b = fig.add_subplot(gs[1, 0:2])
    ax_d = fig.add_subplot(gs[1, 2])
    ax_c = fig.add_subplot(gs[2, :])

    # A
    yrs = np.array(sorted(ch))
    res = np.array([ch[y]["res"] for y in yrs])
    ax_a.axhline(1.0, color="0.6", lw=0.6)
    ax_a.plot(yrs, res, color="0.25", lw=0.9)
    inst = [y for y in yrs if y in pmdi]
    sev = [y for y in inst if np.mean(pmdi[y][5:8]) <= -3]
    ax_a.plot(sev, [ch[y]["res"] for y in sev], "o", ms=4.5, color=OI["vermillion"],
              label="summer of severe drought (June-August PMDI at or below -3)")
    ax_a.axvspan(1855, 1894.5, color="0.92", lw=0)
    ax_a.text(1857, 1.52, "no instrumental record", fontsize=7, color="0.35")
    ax_a.set_xlim(1855, 2010)
    ax_a.set_ylabel("ring-width index\n(residual)")
    ax_a.set_xlabel("year")
    ax_a.legend(frameon=False, fontsize=7, loc="lower right", bbox_to_anchor=(1.0, 1.0))
    panel_label(ax_a, "A")

    # B
    years = [y for y in range(1895, 2011)]
    x = np.array([np.mean(pmdi[y][5:8]) for y in years])
    y = np.array([ch[v]["res"] for v in years])
    beta, s2 = trc.conjugate_regression(x, y, 1.0, rng)
    grid = np.linspace(-6, 6, 61)
    lines = beta[:, [0]] + beta[:, [1]] * grid[None, :]
    lo, med, hi = np.percentile(lines, [2.5, 50, 97.5], axis=0)
    ax_b.fill_between(grid, lo, hi, color=OI["sky"], alpha=0.35, lw=0)
    ax_b.plot(grid, med, color=OI["blue"], lw=1.3)
    ax_b.plot(x, y, "o", ms=3, color="0.25", alpha=0.75, mew=0)
    for yr in (1925, 1955, 1918):
        i = years.index(yr)
        ax_b.annotate(str(yr), (x[i], y[i]), textcoords="offset points", xytext=(5, -3), fontsize=7)
    ax_b.set_xlim(-6, 6)
    ax_b.set_xlabel("June-August PMDI, Louisiana Climate Division 2")
    ax_b.set_ylabel("ring-width index (residual)")
    panel_label(ax_b, "B")

    # D: century counts
    cents = list(range(1000, 1900, 100))
    ly = np.array(sorted(k for k in lbda if k <= 1978))
    lv = np.array([lbda[k] for k in ly])
    counts = [int(((ly >= c) & (ly < c + 100) & (lv <= -3)).sum()) for c in cents]
    ax_d.barh([c + 50 for c in cents], counts, height=80, color=OI["orange"])
    ax_d.axvline(10, color="0.4", lw=0.8, ls="--")
    ax_d.set_ylim(1900, 1000)
    ax_d.set_yticks(cents)
    ax_d.set_yticklabels([f"{c}s" for c in cents], fontsize=7)
    ax_d.set_xlabel("severe-drought\nsummers per century")
    panel_label(ax_d, "C", x=-0.25)

    # C: reconstruction
    ax_c.axhline(0, color="0.6", lw=0.6)
    ax_c.plot(ly, lv, color="0.6", lw=0.35)
    k = 21
    sm = np.convolve(lv, np.ones(k) / k, mode="valid")
    ax_c.plot(ly[k // 2: -(k // 2)], sm, color=OI["blue"], lw=1.2, label="21-year mean")
    ax_c.axhline(-3, color=OI["vermillion"], lw=0.8, ls="--", label="severe drought (PMDI -3)")
    ax_c.set_xlim(997, 1978)
    ax_c.set_ylim(-7, 7)
    ax_c.set_xlabel("year CE")
    ax_c.set_ylabel("reconstructed\nJune-August PMDI")
    ax_c.legend(frameon=False, fontsize=7, ncol=2, loc="upper right")
    panel_label(ax_c, "D")

    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"figure_S12_tree_ring_drought.{ext}", dpi=300, bbox_inches="tight")
    print("wrote", OUT / "figure_S12_tree_ring_drought.png")


if __name__ == "__main__":
    main()
