#!/usr/bin/env python3
"""
Figure S03: schematic of the aggregation-based signaling system.

Redraws the conceptual figure that was previously a static asset. Ten bands
(B1 to B10) surround a central aggregation site. Six aggregating bands
(B1, B2, B3, B4, B6, B9) travel to the site; four independent bands
(B5, B7, B8, B10) remain in their home territories. Obligation ties link
aggregating bands, and three exotic materials flow to the site from distant
sources. The layout is schematic; positions carry no data.

Output: figures/supplemental/figure_S03_conceptual_signaling_system.{png,pdf}
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig_style import apply_style, OI, C_AGG, C_IND  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = REPO_ROOT / "figures" / "supplemental"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

apply_style(9)

C_TIE = OI["green"]
C_SITE_FILL = "#FDE8D4"
C_MONUMENT = "#7A4A12"
# Exotic-flow colors match the source arrows of Figure 1.
C_STEATITE = OI["blue"]
C_COPPER = "#B35900"
C_GALENA = OI["gray"]

SITE = (5.0, 4.9)
SITE_R = 1.45
BAND_R = 0.33

# name: (x, y, aggregating?)
BANDS = {
    "B1": (3.10, 8.30, True),
    "B2": (4.60, 9.15, True),
    "B3": (6.90, 8.30, True),
    "B4": (8.55, 6.25, True),
    "B5": (8.25, 2.60, False),
    "B6": (6.55, 1.25, True),
    "B7": (2.85, 1.75, False),
    "B8": (1.45, 3.95, False),
    "B9": (1.45, 6.25, True),
    "B10": (7.75, 4.45, False),
}

# Obligation ties among aggregating bands (schematic subset).
TIES = [("B1", "B2"), ("B1", "B3"), ("B1", "B4"), ("B2", "B3"),
        ("B2", "B4"), ("B3", "B4")]

# label, start (x, y), color, label anchor (x, y), ha
EXOTICS = [
    ("Steatite\n(600 km)", (0.55, 9.35), C_STEATITE),
    ("Copper\n(1600 km)", (9.45, 9.35), C_COPPER),
    ("Galena\n(650 km)", (0.55, 0.55), C_GALENA),
]


def toward(p, q, dist):
    """Point at distance ``dist`` from q on the segment from p to q."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    u = (p - q) / np.linalg.norm(p - q)
    return tuple(q + u * dist)


def main():
    fig, ax = plt.subplots(figsize=(7.0, 7.3))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.995, bottom=0.075)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.set_aspect("equal")
    ax.axis("off")

    # Aggregation site and monument
    ax.add_patch(plt.Circle(SITE, SITE_R, facecolor=C_SITE_FILL,
                            edgecolor=C_AGG, linewidth=1.8, alpha=0.9, zorder=2))
    tri = np.array([[SITE[0] - 0.62, SITE[1] - 0.05],
                    [SITE[0] + 0.62, SITE[1] - 0.05],
                    [SITE[0], SITE[1] + 0.85]])
    ax.add_patch(plt.Polygon(tri, closed=True, facecolor=C_MONUMENT,
                             edgecolor="black", linewidth=1.0, zorder=3))
    ax.text(SITE[0], SITE[1] - 0.32, "Monument", ha="center", va="center",
            fontsize=9, fontweight="bold", color=C_MONUMENT, zorder=4)
    ax.text(SITE[0], SITE[1] - 0.80, "Aggregation site", ha="center",
            va="center", fontsize=9.5, fontweight="bold", color=C_AGG, zorder=4)

    # Obligation ties (drawn under the bands)
    for a, b in TIES:
        xa, ya, _ = BANDS[a]
        xb, yb, _ = BANDS[b]
        ax.plot([xa, xb], [ya, yb], color=C_TIE, linestyle=(0, (4, 3)),
                linewidth=1.2, alpha=0.8, zorder=1)

    # Travel of aggregating bands to the site
    for name, (x, y, agg) in BANDS.items():
        if not agg:
            continue
        start = toward(SITE, (x, y), BAND_R + 0.06)
        end = toward((x, y), SITE, SITE_R + 0.08)
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>",
                                     mutation_scale=11, linewidth=1.3,
                                     color=C_AGG, alpha=0.75, zorder=2))

    # Bands
    for name, (x, y, agg) in BANDS.items():
        col = C_AGG if agg else C_IND
        ax.add_patch(plt.Circle((x, y), BAND_R, facecolor=col,
                                edgecolor="black", linewidth=0.8, zorder=5))
        ax.text(x, y, name, ha="center", va="center", fontsize=7.5,
                fontweight="bold", color="white", zorder=6)

    # Exotic material flows
    for label, start, col in EXOTICS:
        end = toward(start, SITE, SITE_R + 0.10)
        tail = toward(SITE, start, 0.62)
        ax.add_patch(FancyArrowPatch(tail, end, arrowstyle="-|>",
                                     mutation_scale=16, linewidth=2.6,
                                     color=col, zorder=3))
        ax.text(start[0], start[1], label, ha="center", va="center",
                fontsize=8.5, fontweight="bold", color=col, zorder=7,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white",
                          edgecolor=col, linewidth=0.8))

    handles = [
        mpatches.Patch(facecolor=C_AGG, edgecolor="black", label="Aggregating band"),
        mpatches.Patch(facecolor=C_IND, edgecolor="black", label="Independent band"),
        Line2D([0], [0], color=C_AGG, lw=1.3, label="Travel to the site"),
        Line2D([0], [0], color=C_TIE, lw=1.2, linestyle=(0, (4, 3)),
               label="Obligation tie"),
        Line2D([0], [0], color=C_GALENA, lw=2.6, label="Exotic material flow"),
        mpatches.Patch(facecolor=C_SITE_FILL, edgecolor=C_AGG,
                       label="Aggregation site"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False,
               fontsize=8.5, bbox_to_anchor=(0.5, 0.005))

    out_png = OUTPUT_DIR / "figure_S03_conceptual_signaling_system.png"
    out_pdf = OUTPUT_DIR / "figure_S03_conceptual_signaling_system.pdf"
    fig.savefig(out_png, dpi=300, facecolor="white")
    fig.savefig(out_pdf, facecolor="white")
    print(f"wrote {out_png}")
    print(f"wrote {out_pdf}")
    plt.close(fig)


if __name__ == "__main__":
    main()
