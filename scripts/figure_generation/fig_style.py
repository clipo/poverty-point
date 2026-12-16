"""Shared figure style for every manuscript and supplemental figure.

Each figure script calls ``apply_style()`` once after importing matplotlib and
uses ``panel_label()`` for panel letters, so that typeface, sizes, palette,
gridlines, and panel lettering are the same in all figures.

Conventions (project CLAUDE.md, Figure Style):
  - Arial text; math symbols in DejaVu Sans (see apply_style)
  - Okabe-Ito colors
  - no figure titles; panel letters are bold "(A)", "(B)", ...
  - top and right spines off on data axes; gridlines off unless a script
    turns them on with ``light_grid(ax)``
  - 300 dpi PNG, 7 in wide (3.5 in for single column)
"""
from __future__ import annotations

import matplotlib as mpl

# Okabe-Ito palette (Okabe and Ito 2008), plus neutral grays.
OI = {
    "black": "#000000",
    "orange": "#E69F00",
    "sky": "#56B4E9",
    "green": "#009E73",
    "yellow": "#F0E442",
    "blue": "#0072B2",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
    "gray": "#666666",
    "lightgray": "#BBBBBB",
}

# Strategy colors used wherever aggregators and independents are compared.
C_AGG = OI["vermillion"]
C_IND = "#5B3A9B"  # dark violet; distinguishable from vermillion under CVD
C_PP = OI["orange"]  # Poverty Point highlight in site comparisons

FULL_WIDTH = 7.0
SINGLE_WIDTH = 3.5
DPI = 300


def apply_style(base: float = 9.0) -> None:
    """Set rcParams. ``base`` is the body font size in points."""
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        # DejaVu Sans math text: the Arial custom set places a superscript
        # asterisk too high and too far from its letter (sigma*, phi*).
        "mathtext.fontset": "dejavusans",
        "font.size": base,
        "axes.labelsize": base,
        "axes.titlesize": base,
        "xtick.labelsize": base - 1,
        "ytick.labelsize": base - 1,
        "legend.fontsize": base - 1,
        "legend.frameon": True,
        "legend.framealpha": 0.9,
        "legend.edgecolor": "#CCCCCC",
        "legend.fancybox": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.8,
        "axes.grid": False,
        "grid.color": "#DDDDDD",
        "grid.linewidth": 0.5,
        "xtick.major.width": 0.8,
        "ytick.major.width": 0.8,
        "lines.linewidth": 1.6,
        "figure.dpi": 100,
        "savefig.dpi": DPI,
        "savefig.facecolor": "white",
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
    })


def panel_label(ax, letter: str, x: float = -0.02, y: float = 1.03,
                size: float | None = None, inside: bool = False, **kw):
    """Bold panel letter "(A)".

    By default the letter sits just above the top-left corner of the axes,
    where it cannot collide with data, legends, or axis labels. With
    ``inside=True`` it sits inside the top-left corner (use only where the
    corner is empty).
    """
    if inside:
        x, y = 0.02, 0.97
        ha, va = "left", "top"
    else:
        ha, va = "right" if x < 0 else "left", "bottom"
    size = size or mpl.rcParams["font.size"] + 2
    return ax.text(x, y, f"({letter})", transform=ax.transAxes, ha=ha, va=va,
                   fontsize=size, fontweight="bold", **kw)


def light_grid(ax, axis: str = "y") -> None:
    """Subtle gridlines behind the data on one axis."""
    ax.grid(True, axis=axis, color="#E3E3E3", linewidth=0.5, zorder=0)
    ax.set_axisbelow(True)
