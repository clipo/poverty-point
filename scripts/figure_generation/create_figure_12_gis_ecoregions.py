#!/usr/bin/env python3
"""Supplemental Figure: LMV sites overlaid on EPA Level IV ecoregions.

Visual support for §S8.3 (EPA Level IV ecoregion analysis). Shows the
11 LMV sites in Table 1 with their 25-km foraging buffer
circles overlaid on the EPA Level IV ecoregion polygon background,
making the cross-site differences in ecological catchment heterogeneity
visible at a glance.

Data: EPA Office of Research and Development, Level IV ecoregions
(loaded from data/ecoregions/{ar,la,ms}_eco_l4/) and site coordinates
matching scripts/analysis/gis_epsilon_eparegions.py.

Output: figures/manuscript/figure_12_gis_ecoregions.{png,pdf}
"""
from __future__ import annotations
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent

from pathlib import Path

import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely.geometry import Point

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig_style import apply_style, OI  # noqa: E402

# Poverty Point in vermillion, the other sites in orange with dark dashed
# buffers so that the buffers stay legible on the categorical polygon fills.
C_PP_SITE = OI["vermillion"]
C_OTHER_SITE = OI["orange"]
C_OTHER_BUFFER = "#333333"

DATA_DIR = (_REPO_ROOT / 'data/ecoregions')
OUTPUT_DIR = (_REPO_ROOT / 'figures/manuscript')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

STATES = ['ar', 'la', 'ms']

# Canonical source: data/sites/late_archaic_sites.csv, whose coordinates are
# canonical from data/site_coordinates.csv under ruling R11; see
# data/site_coordinates_audit.md (see
# data/sites/README.md for trinomial corrections and source notes).
SITES = [
    # (display name, smithsonian, lon, lat, dx, dy)
    # dx, dy are the label-offset in degrees from the marker position.
    # Offsets are tuned so labels do not overlap and each label sits on
    # the side of its marker away from neighbouring markers. Geographic
    # order matters: Frenchman's Bend (32.64 N) is *north* of Watson
    # Brake (32.37 N), so FB's label goes ABOVE its marker and WB's goes
    # BELOW its marker (they would otherwise visually swap).
    ('Poverty Point', '16WC5', -91.407391, 32.636628,  0.30,  0.22),
    # Lower Jackson sits 3 km from Poverty Point, so its label has to go west
    # while PP's goes east. Straight west (-0.32, -0.08) put the box across
    # Watson Brake's leader; dropping it to (-0.30, -0.28) put the box on top
    # of Watson Brake's marker instead. Measured in display pixels against
    # every marker, leader and label box, the clean window at this dx is
    # dy in [-0.10, -0.14]; -0.12 is its centre.
    ('Lower Jackson', '16WC10', -91.410785, 32.610470, -0.32, -0.12),
    ('Watson Brake', '16OU175', -92.131142, 32.368369, -0.22, -0.22),
    ("Frenchman's Bend", '16OU259', -92.043708, 32.635737, -0.22,  0.22),
    ('Caney', '16CT5', -92.000365, 31.482183, -0.22,  0.00),
    # Insley and J.W. Copes both fan east; separating them in latitude keeps
    # their leaders from converging on the same band beside Poverty Point.
    ('Insley', '16FR3', -91.479145, 32.389250,  0.36, -0.17),
    ('J.W. Copes', '16MA47', -91.389402, 32.533938,  0.36,  0.02),
    ('Cowpen Slough', '16CT147', -91.934612, 31.329317,  0.22,  0.00),
    ('Jaketown', '22HU505', -90.487165, 33.234864,  0.22,  0.00),
    ('Claiborne', '22HA501', -89.575839, 30.214136,  0.22,  0.22),
    ('Cedarland', '22HA506', -89.580423, 30.218646,  0.22, -0.22),
]

BUFFER_KM = 25.0


def load_ecoregions():
    """Load and concat the three state ecoregion shapefiles."""
    parts = []
    for st in STATES:
        p = DATA_DIR / f'{st}_eco_l4'
        gdf = gpd.read_file(p)
        parts.append(gdf)
    combined = pd.concat(parts, ignore_index=True)
    return gpd.GeoDataFrame(combined, crs=parts[0].crs)


def main():
    print('Loading EPA Level IV ecoregions for AR, LA, MS...')
    eco = load_ecoregions()
    print(f'  Loaded {len(eco)} polygons; CRS = {eco.crs}')

    # Project to a planar CRS for accurate buffers (USA Contiguous Albers)
    albers = 'EPSG:5070'
    eco_a = eco.to_crs(albers)

    # Build site-buffer GeoDataFrame in same CRS
    sites_records = []
    for name, smith, lon, lat, dx, dy in SITES:
        pt = gpd.GeoSeries([Point(lon, lat)], crs='EPSG:4326').to_crs(albers).iloc[0]
        sites_records.append({
            'name': name, 'smithsonian': smith,
            'geometry': pt, 'buffer': pt.buffer(BUFFER_KM * 1000.0),
            'lon': lon, 'lat': lat, 'dx': dx, 'dy': dy,
        })
    sites_df = gpd.GeoDataFrame(sites_records, crs=albers)

    # Bounding box covers all site buffers + a bit of context
    bufs = list(sites_df['buffer'])
    union = bufs[0]
    for b in bufs[1:]:
        union = union.union(b)
    minx, miny, maxx, maxy = union.bounds
    pad = 60_000  # 60 km padding
    bbox = (minx - pad, miny - pad, maxx + pad, maxy + pad)

    # Clip ecoregions to bbox to reduce rendering load
    eco_clip = eco_a.cx[bbox[0]:bbox[2], bbox[1]:bbox[3]]
    print(f'  After clip: {len(eco_clip)} polygons in bbox')

    # Color assignment per Level IV class within the clipped area
    # Use a discrete categorical colormap
    classes = sorted(eco_clip['US_L4CODE'].dropna().unique())
    n_classes = len(classes)
    print(f'  Distinct Level IV classes in bbox: {n_classes}')
    cmap = plt.colormaps['tab20']
    colors = {cls: cmap((i % 20) / 20.0) for i, cls in enumerate(classes)}

    apply_style(9)
    # A map panel keeps its full frame.
    plt.rcParams.update({'axes.spines.top': True, 'axes.spines.right': True})
    fig, ax = plt.subplots(figsize=(7.0, 8.0), constrained_layout=True)

    # Plot ecoregions colored by L4 class
    for cls in classes:
        sub = eco_clip[eco_clip['US_L4CODE'] == cls]
        sub.plot(ax=ax, color=colors[cls], edgecolor='gray',
                 linewidth=0.2, alpha=0.40)

    # Plot 25-km buffer circles for each site
    for _, row in sites_df.iterrows():
        is_pp = row['name'] == 'Poverty Point'
        edge_color = C_PP_SITE if is_pp else C_OTHER_BUFFER
        gpd.GeoSeries([row['buffer']], crs=albers).plot(
            ax=ax, facecolor='none', edgecolor=edge_color,
            linewidth=2.0 if is_pp else 1.0, linestyle='-' if is_pp else (0, (4, 2)),
            alpha=0.95,
        )

    # Plot site markers
    for _, row in sites_df.iterrows():
        is_pp = row['name'] == 'Poverty Point'
        marker = '*' if is_pp else 'o'
        size = 300 if is_pp else 60
        ax.scatter([row['geometry'].x], [row['geometry'].y],
                   marker=marker, s=size,
                   color=C_PP_SITE if is_pp else C_OTHER_SITE,
                   edgecolor='black', linewidth=0.9, zorder=10)

    # Site labels (project the offset back from EPSG:4326 dx/dy degrees).
    # Draws a thin leader line from the marker to the label so the
    # attribution stays clear even after offsetting labels to avoid overlap.
    for _, row in sites_df.iterrows():
        # Offset in degrees, convert to Albers
        offset_pt = gpd.GeoSeries(
            [Point(row['lon'] + row['dx'], row['lat'] + row['dy'])],
            crs='EPSG:4326'
        ).to_crs(albers).iloc[0]
        marker_x, marker_y = row['geometry'].x, row['geometry'].y
        is_pp = row['name'] == 'Poverty Point'
        weight = 'bold' if is_pp else 'normal'
        size_ = 10 if is_pp else 7.5
        color_ = C_PP_SITE if is_pp else 'black'
        ax.annotate(
            f"{row['name']}\n({row['smithsonian']})",
            xy=(marker_x, marker_y),
            xytext=(offset_pt.x, offset_pt.y),
            ha='left' if row['dx'] > 0 else 'right',
            va='center', fontsize=size_, fontweight=weight, color=color_,
            bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.92,
                      edgecolor='gray', linewidth=0.5),
            arrowprops=dict(arrowstyle='-', color='#555555', lw=0.6,
                            alpha=0.8, shrinkA=0, shrinkB=4),
            zorder=11,
        )

    ax.set_xlim(bbox[0], bbox[2])
    ax.set_ylim(bbox[1], bbox[3])
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_aspect('equal')

    # Scale bar (100 km in Albers meters)
    sb_x = bbox[0] + 50_000
    sb_y = bbox[1] + 30_000
    sb_len = 100_000
    ax.plot([sb_x, sb_x + sb_len], [sb_y, sb_y], 'k-', linewidth=2)
    ax.text(sb_x + sb_len / 2, sb_y - 12_000, '100 km',
            ha='center', va='top', fontsize=8)

    # No embedded title (per project CLAUDE.md figure-style convention:
    # descriptive information goes in the caption, not on the figure).

    # Legend explanation (sites + buffer)
    legend_handles = [
        plt.Line2D([0], [0], marker='*', color='w',
                   markerfacecolor=C_PP_SITE, markeredgecolor='black',
                   markersize=12, label='Poverty Point (16WC5)'),
        plt.Line2D([0], [0], marker='o', color='w',
                   markerfacecolor=C_OTHER_SITE, markeredgecolor='black',
                   markersize=7, label='Other sites of Table 1'),
        plt.Line2D([0], [0], color=C_PP_SITE, linewidth=2.0,
                   label='25 km buffer (Poverty Point)'),
        plt.Line2D([0], [0], color=C_OTHER_BUFFER, linewidth=1.0, linestyle=(0, (4, 2)),
                   label='25 km buffer (other sites)'),
        mpatches.Patch(facecolor='lightgray', edgecolor='gray', alpha=0.40,
                       label=f'EPA Level IV ecoregion polygons\n'
                             f'({n_classes} distinct classes shown)'),
    ]
    ax.legend(handles=legend_handles, loc='upper left', fontsize=7.5,
              framealpha=0.95)

    # constrained_layout handles spacing; no tight bbox so the saved width is exactly 7 in

    # Output filenames match the current Figure 13 numbering (filename of
    # the generator script is retained for backward compatibility).
    out_png = OUTPUT_DIR / 'figure_13_gis_ecoregions.png'
    out_pdf = OUTPUT_DIR / 'figure_13_gis_ecoregions.pdf'
    fig.savefig(out_png, dpi=300, facecolor='white')
    fig.savefig(out_pdf, facecolor='white')
    print(f'\nSaved:\n  {out_png}\n  {out_pdf}')


if __name__ == '__main__':
    main()
