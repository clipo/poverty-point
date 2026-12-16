#!/usr/bin/env python3
"""Fetch 1 m USGS 3DEP DEM windows for the eleven Table 2 monument sites.

For each site in ``data/site_coordinates.csv`` the script queries The National
Map (TNM) product API for ``Digital Elevation Model (DEM) 1 meter`` coverage,
selects the highest-priority project for that site, and reads a square window
centred on the site coordinate directly from the public 3DEP bucket over HTTP
range requests (GDAL ``/vsicurl``).  Windows that straddle a tile boundary are
mosaicked from the neighbouring tiles of the same project.

Outputs (per site) go to ``data/lidar/<slug>/``:
  - ``<slug>_dem.tif``   clipped 1 m DEM window, native UTM CRS, float32
  - ``<slug>_dem.json``  provenance record (project, tile URLs, bounds, CRS)

The GeoTIFF windows are gitignored (``data/lidar/**/*.tif``); the provenance
JSON is committed so the download is reproducible.

Usage:
    python scripts/lidar/fetch_dem_windows.py [--site "Poverty Point"] [--half 900]
    python scripts/lidar/fetch_dem_windows.py --bbox MINX MINY MAXX MAXY --zone 15 --slug NAME

With ``--bbox`` (NAD83 UTM metres, zone ``--zone``) the TNM query covers the
whole box, the window is the box itself, and the fetch fails if any pixel in
the box lacks data (Macon Ridge design, section 6, F10). 3DEP DEMs are
hydro-flattened, so open water carries elevations and the land-pixel rule of
the design is applied to every pixel.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import from_bounds

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "5")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "3")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
COORDS = PROJECT_ROOT / "data" / "site_coordinates.csv"
OUT_ROOT = PROJECT_ROOT / "data" / "lidar"
TNM_API = "https://tnmaccess.nationalmap.gov/api/v1/products"

# Half-width (m) of the extracted window, per site.  Poverty Point needs a
# window large enough to hold the full 1.2 km ridge arc plus Mound A; the
# remaining sites are single mounds or small mound groups.
HALF_WIDTH_M = {
    "Poverty Point": 1400,
    "Lower Jackson": 500,
    "Watson Brake": 700,
    "Frenchman's Bend": 600,
    "Caney": 600,
    "Insley": 600,
    "Cowpen Slough": 600,
    "Copes": 600,
    "Jaketown": 900,
    "Claiborne": 700,
    "Cedarland": 700,
}
DEFAULT_HALF_WIDTH_M = 600

# When several 3DEP projects cover a site, prefer the one listed first.  The
# preference is by acquisition quality and date for the landform in question.
PROJECT_PRIORITY = [
    "LA_NortheastDOTD_2017_C20",
    "LA_Catahoula_Concordia_2017_D17",
    "MS_Central_Delta_2018_D18",
    "LA_2021GreaterNewOrleans_C22",
    "LA_2021FloridaParishes_C24",
    "LA_UpperDeltaPlain_2017",
]


def slugify(name: str) -> str:
    return (
        name.lower()
        .replace("'", "")
        .replace(".", "")
        .replace(" ", "_")
    )


def query_tnm(lat: float, lon: float, half_deg: float = 0.02, bbox_ll=None) -> list[dict]:
    if bbox_ll is None:
        bbox_ll = (lon - half_deg, lat - half_deg, lon + half_deg, lat + half_deg)
    query = {
        "datasets": "Digital Elevation Model (DEM) 1 meter",
        "bbox": ",".join(f"{v:.6f}" for v in bbox_ll),
        "outputFormat": "JSON",
        "max": 100,
    }
    url = TNM_API + "?" + urllib.parse.urlencode(query)
    with urllib.request.urlopen(url, timeout=120) as handle:
        payload = json.load(handle)
    return payload.get("items", [])


def project_of(item: dict) -> str:
    # e.g. .../Projects/LA_NortheastDOTD_2017_C20/TIFF/USGS_1M_...tif
    parts = item["downloadURL"].split("/")
    return parts[parts.index("Projects") + 1]


def ordered_projects(items: list[dict]) -> list[str]:
    """Projects covering the site, in preference order."""
    projects = {project_of(i) for i in items}
    ordered = [p for p in PROJECT_PRIORITY if p in projects]
    ordered += sorted(projects - set(ordered))
    return ordered


def mosaic_window(urls: list[str], bounds: tuple[float, float, float, float]):
    """Read ``bounds`` (minx, miny, maxx, maxy) from one or more 1 m tiles."""
    left, bottom, right, top = bounds
    width = int(round(right - left))
    height = int(round(top - bottom))
    out = np.full((height, width), np.nan, dtype=np.float32)
    transform = from_origin(left, top, 1.0, 1.0)
    crs = None
    used = []
    for url in urls:
        with rasterio.open(url) as src:
            crs = src.crs
            b = src.bounds
            if right <= b.left or left >= b.right or top <= b.bottom or bottom >= b.top:
                continue
            sub = (
                max(left, b.left),
                max(bottom, b.bottom),
                min(right, b.right),
                min(top, b.top),
            )
            window = from_bounds(*sub, src.transform)
            data = src.read(1, window=window, boundless=False).astype(np.float32)
            if src.nodata is not None:
                data = np.where(data == src.nodata, np.nan, data)
            col0 = int(round(sub[0] - left))
            row0 = int(round(top - sub[3]))
            rows, cols = data.shape
            target = out[row0:row0 + rows, col0:col0 + cols]
            take = np.isnan(target) & ~np.isnan(data[: target.shape[0], : target.shape[1]])
            target[take] = data[: target.shape[0], : target.shape[1]][take]
            used.append(url)
    return out, transform, crs, used


def fetch_bbox(bbox, zone: int, slug: str) -> None:
    """Fetch a whole UTM box; fail if any pixel inside the box lacks data."""
    from pyproj import Transformer
    if not slug:
        raise SystemExit("--bbox requires --slug")
    left, bottom, right, top = (float(v) for v in bbox)
    tr = Transformer.from_crs(f"EPSG:269{zone:02d}", "EPSG:4326", always_xy=True)
    lons, lats = tr.transform([left, right, left, right], [bottom, bottom, top, top])
    items = query_tnm(0, 0, bbox_ll=(min(lons), min(lats), max(lons), max(lats)))
    if not items:
        raise SystemExit("no 1 m DEM coverage reported for the box")
    best = None
    for project in ordered_projects(items):
        urls = sorted({i["downloadURL"] for i in items if project_of(i) == project})
        data, transform, crs, used = mosaic_window(urls, (left, bottom, right, top))
        if crs is not None and crs.to_epsg() != 26900 + zone:
            raise SystemExit(f"project {project} CRS {crs} is not NAD83 UTM zone {zone}")
        filled = float(np.isfinite(data).mean())
        if best is None or filled > best[0]:
            best = (filled, project, data, transform, crs, used)
        if filled == 1.0:
            break
    filled, project, data, transform, crs, used = best
    n_missing = int((~np.isfinite(data)).sum())
    out_dir = OUT_ROOT / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "slug": slug, "bounds_utm": [left, bottom, right, top], "utm_zone": zone,
        "dem_source": "USGS 3DEP 1 m DEM via The National Map", "project": project,
        "tiles": used, "crs": str(crs), "resolution_m": 1.0,
        "fraction_valid_pixels": filled, "missing_pixels": n_missing,
        "elevation_min_m": float(np.nanmin(data)) if filled else None,
        "elevation_max_m": float(np.nanmax(data)) if filled else None,
    }
    (out_dir / f"{slug}_dem.json").write_text(json.dumps(meta, indent=2) + "\n")
    if n_missing:
        raise SystemExit(f"{slug}: {n_missing} pixels in the box have no data "
                         f"(valid fraction {filled:.5f}); provenance written, DEM not written")
    profile = {"driver": "GTiff", "dtype": "float32", "count": 1, "width": data.shape[1],
               "height": data.shape[0], "crs": crs, "transform": transform, "nodata": np.nan,
               "compress": "deflate", "predictor": 3, "tiled": True}
    with rasterio.open(out_dir / f"{slug}_dem.tif", "w", **profile) as dst:
        dst.write(data, 1)
    print(f"{slug}: {project} tiles={len(used)} complete, "
          f"elev {meta['elevation_min_m']:.1f}-{meta['elevation_max_m']:.1f} m")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", action="append", default=None)
    parser.add_argument("--half", type=float, default=None,
                        help="override half-width in metres")
    parser.add_argument("--bbox", type=float, nargs=4, default=None,
                        metavar=("MINX", "MINY", "MAXX", "MAXY"),
                        help="UTM bounding box in metres (requires --zone and --slug)")
    parser.add_argument("--zone", type=int, default=15)
    parser.add_argument("--slug", default=None)
    args = parser.parse_args()
    if args.bbox:
        fetch_bbox(args.bbox, args.zone, args.slug)
        return

    rows = list(csv.DictReader(open(COORDS)))
    if args.site:
        wanted = {s.lower() for s in args.site}
        rows = [r for r in rows if r["site"].lower() in wanted]

    for row in rows:
        site = row["site"]
        slug = slugify(site)
        lat, lon = float(row["lat"]), float(row["lon"])
        easting, northing = float(row["easting"]), float(row["northing"])
        half = args.half or HALF_WIDTH_M.get(site, DEFAULT_HALF_WIDTH_M)

        out_dir = OUT_ROOT / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        tif_path = out_dir / f"{slug}_dem.tif"
        meta_path = out_dir / f"{slug}_dem.json"

        items = query_tnm(lat, lon)
        if not items:
            print(f"{site}: NO 1 m DEM COVERAGE")
            continue
        bounds = (easting - half, northing - half, easting + half, northing + half)
        # Try projects in preference order; keep the first that actually
        # returns data over the site window (project footprints do not always
        # fill the 10 km tiles TNM reports for them).
        best = None
        for project in ordered_projects(items):
            urls = sorted({i["downloadURL"] for i in items
                           if project_of(i) == project})
            data, transform, crs, used = mosaic_window(urls, bounds)
            filled = float(np.isfinite(data).mean())
            if best is None or filled > best[0]:
                best = (filled, project, data, transform, crs, used)
            if filled > 0.99:
                break
        filled, project, data, transform, crs, used = best
        if filled == 0.0:
            print(f"{site}: 1 m DEM tiles reported but window empty (no data)")
            continue

        profile = {
            "driver": "GTiff",
            "dtype": "float32",
            "count": 1,
            "width": data.shape[1],
            "height": data.shape[0],
            "crs": crs,
            "transform": transform,
            "nodata": np.nan,
            "compress": "deflate",
            "predictor": 3,
            "tiled": True,
        }
        with rasterio.open(tif_path, "w", **profile) as dst:
            dst.write(data, 1)

        meta = {
            "site": site,
            "trinomial": row["trinomial"],
            "lat": lat,
            "lon": lon,
            "utm_zone": row["utm_zone"],
            "center_easting": easting,
            "center_northing": northing,
            "half_width_m": half,
            "dem_source": "USGS 3DEP 1 m DEM via The National Map",
            "project": project,
            "tiles": used,
            "crs": str(crs),
            "bounds_utm": list(bounds),
            "resolution_m": 1.0,
            "fraction_valid_pixels": filled,
            "elevation_min_m": float(np.nanmin(data)) if filled else None,
            "elevation_max_m": float(np.nanmax(data)) if filled else None,
        }
        meta_path.write_text(json.dumps(meta, indent=2) + "\n")
        size_mb = tif_path.stat().st_size / 1e6
        print(f"{site:18s} {project:32s} tiles={len(used)} "
              f"valid={filled:.3f} {size_mb:5.1f} MB "
              f"elev {meta['elevation_min_m']:.1f}-{meta['elevation_max_m']:.1f} m")


if __name__ == "__main__":
    main()
