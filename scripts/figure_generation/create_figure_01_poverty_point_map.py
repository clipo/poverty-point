#!/usr/bin/env python3
"""
Create Figure 1: Regional Map of Poverty Point and Exchange Network

Shows:
- Main panel: Lower Mississippi Valley with Holocene vs. Wisconsin
  Stage Pleistocene surficial deposits (after Saucier 1981, 1994)
- Inset: Southeastern US context
- Poverty Point and ten other Late Archaic / Middle Archaic
  monument-building sites (the eleven LMV sites in Table 1)
- Arrows for exotic material source directions
- Scale bar and north arrow

Uses Natural Earth shapefiles via cartopy.
"""
from pathlib import Path as _Path
_REPO_ROOT = _Path(__file__).resolve().parents[2]  # repository root, machine-independent

import sys
import csv
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Rectangle
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import geopandas as gpd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig_style import apply_style, OI  # noqa: E402

OUTPUT_DIR = (_REPO_ROOT / 'figures/manuscript')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SAUCIER_SHP = (_REPO_ROOT / 'data/geology/Saucier_Geomorph_shapefile/Saucier_Geomorph.shp')

apply_style(8)
plt.rcParams['hatch.linewidth'] = 0.4

# Poverty Point coordinates
PP_LAT = 32.6362
PP_LON = -91.4089

# Okabe-Ito colors for the map symbols
C_PP_STAR = OI['vermillion']
C_SITE = OI['orange']
C_COPPER = '#B35900'      # dark orange, readable as text on white
C_GALENA = OI['gray']
C_STEATITE = OI['blue']
C_NOVACULITE = OI['purple']
C_SOURCE = '#444444'


def add_scale_bar(ax, lon, lat, length_km, transform):
    """Add a scale bar to the map."""
    km_per_deg = 111.32 * np.cos(np.radians(lat))
    length_deg = length_km / km_per_deg
    ax.plot([lon, lon + length_deg], [lat, lat], 'k-', linewidth=2.4,
            transform=transform, zorder=12, solid_capstyle='butt')
    ax.plot([lon, lon + length_deg], [lat, lat], 'w-', linewidth=1.0,
            transform=transform, zorder=12, solid_capstyle='butt')
    ax.text(lon + length_deg / 2, lat - 0.07, f'{length_km} km',
            ha='center', va='top', fontsize=7, fontweight='bold',
            transform=transform, zorder=12)


def add_north_arrow(ax, x, y, transform):
    """Add a north arrow."""
    ax.annotate('', xy=(x, y + 0.45), xytext=(x, y),
                arrowprops=dict(arrowstyle='->', lw=1.4, color='black'),
                transform=transform, zorder=12)
    ax.text(x, y - 0.03, 'N', ha='center', va='top', fontsize=9,
            fontweight='bold', transform=transform, zorder=12)


def create_regional_map():
    """Create the regional map figure."""
    proj = ccrs.PlateCarree()

    # 7 in wide. The map axes is narrower than tall for a 6 x 6 degree
    # extent, so the figure height is set to fit it; the inset is placed
    # from the drawn axes position.
    fig = plt.figure(figsize=(7.0, 8.15))
    main_box = [0.065, 0.035, 0.92, 0.955]
    ax_main = fig.add_axes(main_box, projection=proj)
    main_extent = [-94, -88, 29.5, 35.5]
    ax_main.set_extent(main_extent, crs=proj)

    # Base features
    ax_main.add_feature(cfeature.LAND, facecolor='#f5f0e1', edgecolor='none')
    ax_main.add_feature(cfeature.OCEAN, facecolor='#d4e6f1')
    ax_main.add_feature(cfeature.LAKES, facecolor='#d4e6f1', edgecolor='#6699cc', linewidth=0.4)
    ax_main.add_feature(cfeature.RIVERS, edgecolor='#6699cc', linewidth=0.6)
    ax_main.add_feature(cfeature.STATES, edgecolor='gray', linewidth=0.4, linestyle='--')

    # =====================================================================
    # Surficial geology from USGS digitization of Saucier (1994)
    # ScienceBase item 59b7ddd6e4b08b1644df5cf6 (doi:10.5066/F7N878QN).
    # The Geo_Age field classifies polygons as Holocene (alluvial valley
    # and deltaic-chenier plains) vs. Pleistocene (Wisconsin Stage valley
    # trains, Prairie Complex including Macon Ridge, Deweyville Complex,
    # etc.). The classification is the source's, not ours.
    # =====================================================================
    saucier = gpd.read_file(SAUCIER_SHP).to_crs('EPSG:4326')
    saucier = saucier.cx[main_extent[0]:main_extent[1],
                         main_extent[2]:main_extent[3]]

    holocene = saucier[saucier['Geo_Age'].str.startswith('Holocene')]
    pleistocene = saucier[saucier['Geo_Age'] == 'Pleistocene']

    pleistocene.plot(
        ax=ax_main, transform=proj,
        facecolor='#e8d6b8', edgecolor='#8c6f3a',
        hatch='....', linewidth=0.3, alpha=0.85, zorder=1,
    )
    holocene.plot(
        ax=ax_main, transform=proj,
        facecolor='#cfe2cf', edgecolor='#5a8a5a',
        hatch='///', linewidth=0.3, alpha=0.85, zorder=2,
    )

    white_box = dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.8,
                     edgecolor='none')

    # Zone labels
    ax_main.text(-89.95, 33.62, 'Yazoo Basin\n(Holocene)',
                 fontsize=7, fontstyle='italic', color='#2f5d2f', ha='center',
                 transform=proj, fontweight='bold', zorder=5, bbox=white_box)
    ax_main.text(-91.9, 33.15, 'Macon Ridge\n(Pleistocene)',
                 fontsize=7, fontstyle='italic', color='#6f4d1f', ha='center',
                 transform=proj, fontweight='bold', zorder=5, bbox=white_box)

    # =====================================================================
    # Exotic material source arrows (drawn below the site symbols)
    # =====================================================================
    def source_arrow(tip, color):
        ax_main.annotate('', xy=tip, xytext=(PP_LON, PP_LAT),
                         arrowprops=dict(arrowstyle='->', lw=1.8, color=color,
                                         shrinkA=6, shrinkB=0),
                         transform=proj, zorder=6)

    def source_label(x, y, text, color, ha):
        ax_main.text(x, y, text, fontsize=7, fontweight='bold', color=color,
                     ha=ha, va='center', transform=proj, zorder=7,
                     bbox=dict(boxstyle='round,pad=0.25', facecolor='white',
                               alpha=0.9, edgecolor=color, linewidth=0.6))

    source_arrow((-90.5, 35.3), C_COPPER)
    source_label(-90.3, 35.05, 'Copper\n(Great Lakes,\n~1600 km)', C_COPPER, 'left')
    source_arrow((-88.1, 33.5), C_STEATITE)
    source_label(-88.12, 34.0, 'Steatite\n(S. Appalachians,\n~600 km to nearest)', C_STEATITE, 'right')
    source_arrow((-91.8, 35.3), C_GALENA)
    source_label(-92.0, 35.05, 'Galena\n(Missouri,\n~650 km)', C_GALENA, 'right')
    source_arrow((-93.8, 33.5), C_NOVACULITE)
    source_label(-93.88, 34.0, 'Novaculite\n(Ouachita,\n~260 km)', C_NOVACULITE, 'left')

    # =====================================================================
    # Sites
    # =====================================================================
    ax_main.plot(PP_LON, PP_LAT, marker='*', color=C_PP_STAR, markersize=17,
                 markeredgecolor='black', markeredgewidth=1.0, transform=proj, zorder=10)
    ax_main.text(-91.12, 32.47, 'Poverty Point\n(16WC5)',
                 fontsize=8.5, fontweight='bold', color=C_PP_STAR,
                 ha='left', va='center', transform=proj, zorder=10,
                 bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                           alpha=0.92, edgecolor=C_PP_STAR, linewidth=0.8))

    # Coordinates and trinomials are loaded from the canonical site table so the
    # map cannot drift from it: data/sites/late_archaic_sites.csv (see
    # data/sites/README.md for trinomial corrections and source notes).
    sites_csv = (_REPO_ROOT / 'data/sites/late_archaic_sites.csv')
    site_coords = {}
    with open(sites_csv, newline='') as f:
        for row in csv.DictReader(f):
            site_coords[row['name']] = (
                float(row['longitude']), float(row['latitude']), row['trinomial'])

    # Label position (absolute lon, lat of the label anchor), horizontal
    # anchor, and whether the label is on one line. Every label has a leader
    # to its site. Lower Jackson lies about 3 km south of Poverty Point and
    # Cedarland about 0.7 km from Claiborne, so at this scale their symbols
    # touch the neighboring symbol; they are drawn smaller and on top.
    labels = {
        'Jaketown':         (-90.25, 33.24, 'left',  False),
        "Frenchman's Bend": (-92.25, 32.78, 'right', False),
        'Lower Jackson':    (-91.66, 32.50, 'right', True),
        'Watson Brake':     (-92.33, 32.22, 'right', False),
        'Insley':           (-91.66, 32.10, 'right', False),
        'J.W. Copes':       (-91.12, 32.10, 'left',  False),
        'Caney':            (-92.22, 31.55, 'right', False),
        'Cowpen Slough':    (-91.70, 31.25, 'left',  False),
        'Claiborne':        (-89.40, 30.47, 'left',  False),
        'Cedarland':        (-89.90, 29.95, 'right', False),
    }
    small = {'Lower Jackson', 'Cedarland'}
    for name, (lx, ly, anchor, one_line) in labels.items():
        lon, lat, smith = site_coords[name]
        ms = 3.6 if name in small else 6
        ax_main.plot(lon, lat, marker='o', color=C_SITE, markersize=ms,
                     markeredgecolor='black', markeredgewidth=0.7,
                     transform=proj, zorder=11 if name in small else 9)
        sep = ' ' if one_line else '\n'
        ax_main.annotate(f'{name}{sep}({smith})', xy=(lon, lat), xytext=(lx, ly),
                         fontsize=6.5, fontstyle='italic', ha=anchor, va='center',
                         xycoords=proj._as_mpl_transform(ax_main),
                         textcoords=proj._as_mpl_transform(ax_main),
                         zorder=8,
                         arrowprops=dict(arrowstyle='-', lw=0.5, color='#333333',
                                         shrinkA=1, shrinkB=2),
                         bbox=dict(boxstyle='round,pad=0.15', facecolor='white',
                                   alpha=0.85, edgecolor='none'))

    # Scale bar and north arrow
    add_scale_bar(ax_main, -93.8, 30.62, 100, proj)
    add_north_arrow(ax_main, -93.0, 34.75, proj)

    # State labels (Texas lies outside the frame except the far southwest corner)
    state_labels = {
        'LA': (-92.9, 31.9),
        'MS': (-89.2, 34.6),
        'AR': (-92.95, 33.75),
    }
    for state, (lon, lat) in state_labels.items():
        ax_main.text(lon, lat, state, fontsize=11, color='gray', alpha=0.6,
                     ha='center', va='center', fontweight='bold', transform=proj,
                     zorder=4)

    # Gridlines
    gl = ax_main.gridlines(draw_labels=True, linewidth=0.4, color='gray',
                           alpha=0.4, linestyle=':')
    gl.top_labels = False
    gl.right_labels = False
    gl.xlabel_style = {'size': 7}
    gl.ylabel_style = {'size': 7}

    # Legend
    legend_elements = [
        plt.Line2D([0], [0], marker='*', color='w', markerfacecolor=C_PP_STAR,
                   markeredgecolor='black', markersize=11, label='Poverty Point (type site)'),
        plt.Line2D([0], [0], marker='o', color='w', markerfacecolor=C_SITE,
                   markeredgecolor='black', markersize=6,
                   label='Other sites of Table 1'),
        plt.Line2D([0], [0], marker='D', color='w', markerfacecolor=C_SOURCE,
                   markeredgecolor='black', markersize=4.5,
                   label='Exotic-material source area (inset)'),
        mpatches.Patch(facecolor='#cfe2cf', edgecolor='#5a8a5a', hatch='///',
                       label='Holocene Mississippi alluvial valley'),
        mpatches.Patch(facecolor='#e8d6b8', edgecolor='#8c6f3a', hatch='....',
                       label='Wisconsin Stage Pleistocene terraces'),
    ]
    leg = ax_main.legend(handles=legend_elements, loc='lower left', fontsize=6.5,
                         framealpha=0.95, edgecolor='black')
    leg.set_zorder(13)

    # ===== Inset: eastern North America, inside the empty southeast corner =====
    # Extends north to the Lake Superior copper district (Keweenaw, ~47 N) so
    # the copper source is shown in place.
    inset_extent = [-100, -75, 26, 49]
    in_lon0, in_lon1, in_lat0 = -89.85, -88.06, 30.72
    in_lat1 = in_lat0 + (in_lon1 - in_lon0) * 23.0 / 25.0  # same degree scale ratio as the main map

    fig.canvas.draw()
    pos = ax_main.get_position()

    def to_fig(lon, lat):
        fx = pos.x0 + pos.width * (lon - main_extent[0]) / 6.0
        fy = pos.y0 + pos.height * (lat - main_extent[2]) / 6.0
        return fx, fy

    x0, y0 = to_fig(in_lon0, in_lat0)
    x1, y1 = to_fig(in_lon1, in_lat1)
    ax_inset = fig.add_axes([x0, y0, x1 - x0, y1 - y0], projection=proj)
    ax_inset.set_extent(inset_extent, crs=proj)
    ax_inset.set_zorder(20)

    ax_inset.add_feature(cfeature.LAND, facecolor='#f5f0e1')
    ax_inset.add_feature(cfeature.OCEAN, facecolor='#d4e6f1')
    ax_inset.add_feature(cfeature.LAKES, facecolor='#d4e6f1', edgecolor='gray', linewidth=0.3)
    ax_inset.add_feature(cfeature.STATES, edgecolor='gray', linewidth=0.3)
    ax_inset.add_feature(cfeature.COASTLINE, linewidth=0.4)

    ax_inset.plot(PP_LON, PP_LAT, marker='*', color=C_PP_STAR, markersize=9,
                  markeredgecolor='black', markeredgewidth=0.6, transform=proj, zorder=10)

    rect = Rectangle((main_extent[0], main_extent[2]),
                     main_extent[1] - main_extent[0],
                     main_extent[3] - main_extent[2],
                     linewidth=1.0, edgecolor=C_PP_STAR, facecolor='none', transform=proj)
    ax_inset.add_patch(rect)

    # Material source locations on inset: (lon, lat, label dx, dy, ha, color)
    sources = {
        'Copper':     (-88.3, 47.2,  1.0,  0.0, 'left',  C_COPPER),   # Keweenaw / Lake Superior
        'Galena':     (-90.5, 38.0,  1.0,  0.3, 'left',  C_GALENA),
        'Steatite':   (-82.5, 35.0,  0.0, -1.9, 'center', C_STEATITE),
        'Novaculite': (-93.5, 34.5, -0.6,  1.6, 'center', C_NOVACULITE),
    }
    for name, (lon, lat, dx, dy, ha, col) in sources.items():
        ax_inset.plot(lon, lat, marker='D', color=C_SOURCE, markersize=3.5,
                      markeredgecolor='black', markeredgewidth=0.5,
                      transform=proj, zorder=8)
        ax_inset.text(lon + dx, lat + dy, name, fontsize=5.5, fontweight='bold',
                      color=col, ha=ha, va='center', transform=proj, zorder=9,
                      bbox=dict(boxstyle='round,pad=0.1', facecolor='white',
                                alpha=0.75, edgecolor='none'))
    for sp in ax_inset.spines.values():
        sp.set_linewidth(0.8)

    return fig


def main():
    """Generate Figure 1."""
    print("Creating Figure 1: Regional Map")
    print("=" * 60)

    fig = create_regional_map()

    output_png = OUTPUT_DIR / 'figure_01_poverty_point_map.png'
    output_pdf = OUTPUT_DIR / 'figure_01_poverty_point_map.pdf'

    fig.savefig(output_png, dpi=300, facecolor='white')
    fig.savefig(output_pdf, facecolor='white')

    print(f"\nFigure saved to:")
    print(f"  PNG: {output_png}")
    print(f"  PDF: {output_pdf}")

    plt.close(fig)
    return fig


if __name__ == '__main__':
    main()
