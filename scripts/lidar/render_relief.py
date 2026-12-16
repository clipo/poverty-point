#!/usr/bin/env python3
"""Render hillshade and local-relief images from the fetched 1 m DEM windows.

Two products per site, written to ``figures/lidar/``:

  ``<slug>_hillshade.png``  multidirectional hillshade over the raw DEM
  ``<slug>_lrm.png``        local relief model: DEM minus a uniform-filter
                            trend surface of radius ``--lrm-radius`` metres,
                            which suppresses regional slope and isolates the
                            metre-scale positive relief of earthworks

Both carry a UTM grid so features can be located and digitized.  The images
are diagnostic aids for footprint delineation, not manuscript figures.

Usage:
    python scripts/lidar/render_relief.py [--site "Watson Brake"] [--lrm-radius 60]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from scipy.ndimage import uniform_filter

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LIDAR_ROOT = PROJECT_ROOT / "data" / "lidar"
FIG_ROOT = PROJECT_ROOT / "figures" / "lidar"

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Arial", "Helvetica", "DejaVu Sans"]


def hillshade(dem: np.ndarray, azimuth: float, altitude: float,
              cellsize: float = 1.0, z_factor: float = 3.0) -> np.ndarray:
    dy, dx = np.gradient(dem * z_factor, cellsize)
    slope = np.pi / 2.0 - np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    az = np.radians(360.0 - azimuth + 90.0)
    alt = np.radians(altitude)
    shaded = (np.sin(alt) * np.sin(slope)
              + np.cos(alt) * np.cos(slope) * np.cos(az - aspect))
    return np.clip(shaded, 0, 1)


def multi_hillshade(dem: np.ndarray) -> np.ndarray:
    filled = np.where(np.isnan(dem), np.nanmedian(dem), dem)
    stack = [hillshade(filled, az, 35.0) for az in (315, 45, 135, 225)]
    return np.mean(stack, axis=0)


def local_relief(dem: np.ndarray, radius_px: int) -> np.ndarray:
    filled = np.where(np.isnan(dem), np.nanmedian(dem), dem)
    trend = uniform_filter(filled, size=2 * radius_px + 1, mode="nearest")
    return np.where(np.isnan(dem), np.nan, filled - trend)


def render(slug: str, lrm_radius: int) -> None:
    tif = LIDAR_ROOT / slug / f"{slug}_dem.tif"
    if not tif.exists():
        print(f"{slug}: no DEM window")
        return
    meta = json.loads((LIDAR_ROOT / slug / f"{slug}_dem.json").read_text())
    with rasterio.open(tif) as src:
        dem = src.read(1).astype(np.float64)
        left, bottom, right, top = src.bounds

    FIG_ROOT.mkdir(parents=True, exist_ok=True)
    extent = (left, right, bottom, top)

    hs = multi_hillshade(dem)
    fig, ax = plt.subplots(figsize=(10, 10), dpi=110)
    ax.imshow(hs, cmap="gray", extent=extent, origin="upper")
    ax.contour(np.linspace(left, right, dem.shape[1]),
               np.linspace(top, bottom, dem.shape[0]),
               dem, levels=12, colors="tab:orange", linewidths=0.4, alpha=0.7)
    ax.plot(meta["center_easting"], meta["center_northing"], "r+", ms=14, mew=1.5)
    ax.set_xlabel("UTM easting (m)")
    ax.set_ylabel("UTM northing (m)")
    ax.grid(alpha=0.25, lw=0.4, color="cyan")
    ax.ticklabel_format(style="plain", useOffset=False)
    fig.tight_layout()
    fig.savefig(FIG_ROOT / f"{slug}_hillshade.png")
    plt.close(fig)

    lrm = local_relief(dem, lrm_radius)
    vmax = float(np.nanpercentile(np.abs(lrm), 99.5))
    fig, ax = plt.subplots(figsize=(10, 10), dpi=110)
    im = ax.imshow(lrm, cmap="RdBu_r", vmin=-vmax, vmax=vmax,
                   extent=extent, origin="upper")
    ax.plot(meta["center_easting"], meta["center_northing"], "k+", ms=14, mew=1.5)
    ax.set_xlabel("UTM easting (m)")
    ax.set_ylabel("UTM northing (m)")
    ax.grid(alpha=0.25, lw=0.4, color="0.4")
    ax.ticklabel_format(style="plain", useOffset=False)
    fig.colorbar(im, ax=ax, shrink=0.7, label=f"relief above {lrm_radius} m trend (m)")
    fig.tight_layout()
    fig.savefig(FIG_ROOT / f"{slug}_lrm.png")
    plt.close(fig)
    print(f"{slug}: rendered (LRM range +/-{vmax:.2f} m)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", action="append", default=None)
    parser.add_argument("--lrm-radius", type=int, default=60)
    args = parser.parse_args()

    slugs = ([s.lower().replace("'", "").replace(".", "").replace(" ", "_")
              for s in args.site] if args.site
             else sorted(p.name for p in LIDAR_ROOT.iterdir() if p.is_dir()))
    for slug in slugs:
        render(slug, args.lrm_radius)


if __name__ == "__main__":
    main()
