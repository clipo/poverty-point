#!/usr/bin/env python3
"""Figure 16: connectivity of navigable river locations at the reference
inputs (m = 7, Q = 15, w = 2, B = 400).

Each panel maps one primary measure as a percentile among candidate river
locations weighted by reach length (100 = best connected), with the eleven
sites, the seven trunk comparators, and (panel a) the four source points.

Inputs: results/connectivity/reference_fields.npz and connectivity.json,
written by scripts/analysis/connectivity_analysis.py.
Output: figures/manuscript/figure_16_connectivity.{png,pdf}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
import site_inputs  # noqa: E402

RES = ROOT / "results" / "connectivity"
OUT = ROOT / "figures" / "manuscript"
NE = Path.home() / ".local/share/cartopy/shapefiles/natural_earth/cultural"
ALBERS = "EPSG:5070"
PANELS = [("M1_mean", True, "(A)  Access to exotic sources"),
          ("M2", False, "(B)  Reach (area within travel budget)"),
          ("M3", True, "(C)  North-south integration")]

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig_style import apply_style, OI  # noqa: E402

apply_style(7)
# Map panels keep a full frame.
plt.rcParams.update({"axes.spines.top": True, "axes.spines.right": True})


def weighted_percentile(values, weights, lower_is_better):
    """Percentile of every candidate among all candidates (midpoint rule)."""
    v = np.asarray(values, float)
    key = v if lower_is_better else -v
    order = np.argsort(-key, kind="stable")           # worst first
    w = weights[order]
    k = key[order]
    cum = np.cumsum(w)
    # weight strictly worse than each value, and weight tied with it
    uniq, first, inv = np.unique(-k, return_index=True, return_inverse=True)
    grp = np.asarray(inv).ravel()
    wsum = np.bincount(grp, weights=w)
    # groups are ordered by ascending -k, that is worst key first
    worse = np.concatenate([[0.0], np.cumsum(wsum)[:-1]])
    pct_sorted = 100.0 * (worse[grp] + 0.5 * wsum[grp]) / w.sum()
    pct = np.empty_like(pct_sorted)
    pct[order] = pct_sorted
    return pct


def main():
    f = np.load(RES / "reference_fields.npz")
    summary = json.loads((RES / "connectivity.json").read_text())
    tr = Transformer.from_crs("EPSG:4326", ALBERS, always_xy=True)
    x, y = tr.transform(f["lon"], f["lat"])
    w = f["weight"]

    names = site_inputs.site_order()
    sites = np.array(site_inputs.coordinates(names))
    sx, sy = tr.transform(sites[:, 0], sites[:, 1])
    comp = np.array(list(summary["comparators"].values()))
    cx, cy = tr.transform(comp[:, 0], comp[:, 1])
    src = np.array(list(summary["sources"].values()))
    qx, qy = tr.transform(src[:, 0], src[:, 1])
    pp = names.index("Poverty Point")

    states = gpd.read_file(NE / "ne_50m_admin_1_states_provinces_lakes.shp")
    states = states[states["admin"].isin(["United States of America", "Canada", "Mexico"])].to_crs(ALBERS)

    lon0, lat0, lon1, lat1 = summary["evaluation_region"]
    bx, by = tr.transform([lon0, lon1, lon0, lon1, (lon0 + lon1) / 2, (lon0 + lon1) / 2],
                          [lat0, lat0, lat1, lat1, lat0, lat1])
    xlim = (min(bx) - 60e3, max(bx) + 60e3)
    ylim = (min(by) - 60e3, max(max(by), max(qy)) + 90e3)

    fig, axes = plt.subplots(1, 3, figsize=(7.0, 3.55), constrained_layout=True)
    sc = None
    for ax, (name, lower, label) in zip(axes, PANELS):
        pct = weighted_percentile(f[name], w, lower)
        order = np.argsort(pct)
        states.boundary.plot(ax=ax, color="0.65", linewidth=0.3, zorder=1)
        sc = ax.scatter(x[order], y[order], c=pct[order], s=0.5 + 0.12 * np.sqrt(w[order]), cmap="viridis",
                        vmin=0, vmax=100, linewidths=0, zorder=2, rasterized=True)
        ax.scatter(cx, cy, marker="^", s=13, facecolor="white", edgecolor="black", linewidth=0.6, zorder=4)
        others = np.arange(len(names)) != pp
        ax.scatter(sx[others], sy[others], marker="o", s=9, facecolor="white", edgecolor="black",
                   linewidth=0.6, zorder=5)
        ax.scatter(sx[pp], sy[pp], marker="*", s=70, facecolor=OI["vermillion"], edgecolor="black",
                   linewidth=0.5, zorder=6)
        if name == "M1_mean":
            ax.scatter(qx, qy, marker="D", s=16, facecolor=OI["orange"], edgecolor="black", linewidth=0.6, zorder=6)
        ax.set_xlim(xlim); ax.set_ylim(ylim)
        ax.set_aspect("equal")
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_linewidth(0.5)
        ax.text(0.0, 1.015, label, transform=ax.transAxes, ha="left", va="bottom", fontsize=7.5,
                fontweight="bold")
    cb = fig.colorbar(sc, ax=axes, orientation="horizontal", fraction=0.05, pad=0.02, aspect=50)
    cb.set_label("Percentile among navigable river locations (100 = best connected)")
    cb.outline.set_linewidth(0.5)
    handles = [
        Line2D([], [], marker="*", color="none", markerfacecolor=OI["vermillion"], markeredgecolor="black",
               markersize=8, label="Poverty Point"),
        Line2D([], [], marker="o", color="none", markerfacecolor="white", markeredgecolor="black",
               markersize=4, label="Other sites"),
        Line2D([], [], marker="^", color="none", markerfacecolor="white", markeredgecolor="black",
               markersize=5, label="Trunk comparators"),
        Line2D([], [], marker="D", color="none", markerfacecolor=OI["orange"], markeredgecolor="black",
               markersize=4.5, label="Exotic-material sources"),
    ]
    fig.legend(handles=handles, loc="outside upper center", ncol=4, frameon=False, fontsize=6.5,
               handletextpad=0.3, columnspacing=1.6)
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "figure_16_connectivity.png", dpi=300)
    fig.savefig(OUT / "figure_16_connectivity.pdf", dpi=300)
    # Consistency check against the analysis: the percentile of the candidate
    # nearest Poverty Point should be close to the site's own reference value.
    d2 = (x - sx[pp]) ** 2 + (y - sy[pp]) ** 2
    i = int(np.argmin(d2))
    for name, lower, _ in PANELS:
        print(name, "nearest candidate", round(float(weighted_percentile(f[name], w, lower)[i]), 1),
              "site", round(summary["reference"]["percentile"]["Poverty Point"][name], 1))


if __name__ == "__main__":
    main()
