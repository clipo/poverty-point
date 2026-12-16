#!/usr/bin/env python3
"""Footprints of the seven Macon Ridge axis mounds for Test C.

Design: docs/superpowers/specs/2026-11-19-macon-ridge-locality-design.md,
section 6, build amendment 12.

Method (one rule for every mound):
  1. Seed. The summit: the highest DEM cell within SNAP_M of the mound's
     position (a DEM peak for A, B, E, Motley, Lower Jackson; an
     author-supplied coordinate for C and D).
  2. Base. The constant natural-ground level around the mound: the trimmed
     constant estimator of mound_volumes.py (iterated median of the ring's
     upper population, drop 0.4 m) on the ring between r_in and r_out from the
     summit. On a bluff edge this converges on the terrace surface, not the
     floodplain.
  3. Footprint. The connected region containing the summit where the DEM
     exceeds base + t (8-connectivity), with t = T_DEFAULT unless the region
     reaches beyond r_in, which means it has merged with neighboring relief
     (ridges, the terrace margin). In that case t is raised in 0.25 m steps
     until the region lies within r_in (the cut at the ridge toe, design
     section 6). The region is then dilated by DILATE_M to
     recover low flanks, as in mound_volumes.py.
  4. Every footprint is drawn for visual acceptance. Acceptance is recorded in
     data/lidar/macon_ridge_axis/accepted_components.json, which this script
     reads; footprints.geojson carries only accepted mounds.

Run: .venv/bin/python scripts/lidar/macon_ridge_footprints.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
import shapely
from rasterio.features import shapes
from scipy.ndimage import binary_dilation, label

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "lidar"))
import mound_volumes as mv  # noqa: E402

DEM = ROOT / "data/lidar/macon_ridge_axis/macon_ridge_axis_dem.tif"
ACCEPT = ROOT / "data/lidar/macon_ridge_axis/accepted_components.json"
OUT_GEO = ROOT / "data/lidar/macon_ridge_axis/footprints.geojson"
OUT_PROPOSED = ROOT / "data/lidar/macon_ridge_axis/footprints_proposed.geojson"
OUT_JSON = ROOT / "results/lidar/macon_ridge_axis_footprints.json"
FIG = ROOT / "figures/lidar/macon_ridge_axis_footprints.png"

SNAP_M = 60.0
T_DEFAULT = 0.5
T_STEP = 0.25
T_MAX = 4.0
DILATE_M = 8
DROP_BELOW = 0.4

# name: (easting, northing, source, r_in, r_out). NAD83 UTM 15N.
MOUNDS = {
    "Motley": (649632, 3614376, "DEM peak, 2.25 km N of the site coordinate; Ortmann 2010:659 gives ~2.3 km", 150, 250),
    "B": (649082, 3612616, "DEM peak, conical mound north of the ridges", 60, 120),
    "C": (649675, 3612240, "author-supplied 32.637633 N, 91.404333 W and 32 38 17.82 N, 91 24 13.71 W (649723, 3612313), 55 m SW and 61 m N of the only raised feature; Ortmann 2010:668 (bluff edge, ~60 m N-S, a couple of meters high)", 50, 100),
    "A": (649034, 3611968, "DEM peak, 22 m residual relief", 150, 250),
    "D": (649986, 3611829, "author-supplied 32 38 01.98 N, 91 24 03.92 W (an earlier author coordinate, 32 38.049 N, 91 24.118 W, lay 91 m WNW on flat ground); Ortmann 2010:666-667 (~40 x 35 m, flat-topped, at the end of Ridge 1 south)", 50, 100),
    "E": (649112, 3611564, "DEM peak, low platform south of Mound A", 100, 180),
    "Lower Jackson": (649115, 3609220, "data/site_coordinates.csv (16WC10)", 50, 100),
}


GEOM_PRECISION_M = 0.01


def geometry_digest(poly, crs):
    """SHA-256 of the normalized polygon (vertices snapped to 1 cm) and its
    CRS. The acceptance record stores it so that export requires the same
    shape, not only the same area and summit (repair check 2026-11-19, F3)."""
    import hashlib
    g = shapely.normalize(shapely.set_precision(poly, GEOM_PRECISION_M))
    return hashlib.sha256(str(crs).encode() + b"|" + shapely.to_wkb(g, hex=False)).hexdigest()


def matches_acceptance(v, a, crs):
    """True if a regenerated footprint v equals the accepted record a."""
    if a.get("accepted") is not True or v.get("poly") is None:
        return False
    return (a.get("crs") == str(crs)
            and a.get("geometry_sha256") == geometry_digest(v["poly"], crs)
            and abs(v["area_m2"] - a["area_m2"]) <= 1.0
            and [round(x) for x in v["summit"]] == a["summit_utm15n"]
            and abs(v["t_m"] - a["threshold_m"]) < 1e-9)


def delineate(dem, tr, e, n, r_in, r_out):
    rows, cols = dem.shape
    col = int(e - tr.c)
    row = int(tr.f - n)
    w = int(r_out + 20)
    r0, r1, c0, c1 = max(0, row - w), min(rows, row + w), max(0, col - w), min(cols, col + w)
    z = dem[r0:r1, c0:c1]
    yy, xx = np.mgrid[r0:r1, c0:c1]
    d0 = np.hypot(xx - col, yy - row)
    near = d0 <= SNAP_M
    k = np.argmax(np.where(near, z, -np.inf))
    sr, sc = np.unravel_index(k, z.shape)
    d = np.hypot(xx - (c0 + sc), yy - (r0 + sr))
    ring = (d >= r_in) & (d <= r_out) & np.isfinite(z)
    base, _ = mv.trimmed_constant(z[ring], DROP_BELOW)
    t, history = T_DEFAULT, []
    status = "resolved"
    while True:
        lab, _ = label(z > base + t, structure=np.ones((3, 3), int))
        if lab[sr, sc] == 0:
            # the summit itself is below base + t: label 0 is the background,
            # not a footprint (build audit F8)
            status = "unresolved: summit below threshold"
            break
        comp = lab == lab[sr, sc]
        # The ring is taken as natural ground, so a footprint reaching past r_in
        # has merged with neighboring relief.
        outside = bool((comp & (d > r_in)).any())
        area = float(comp.sum())
        history.append((t, area, outside))
        if not outside:
            break
        if t >= T_MAX:
            status = "unresolved: merges with neighboring relief at the maximum threshold"
            break
        t += T_STEP
    summit = (tr.c + (c0 + sc + 0.5) * tr.a, tr.f + (r0 + sr + 0.5) * tr.e)
    if status != "resolved":
        return {"poly": None, "status": status, "base_m": base, "t_m": t, "summit": summit,
                "summit_elev_m": float(z[sr, sc]), "height_above_base_m": float(z[sr, sc] - base),
                "area_m2": None, "leaked": None, "threshold_history": history}
    fp = binary_dilation(comp, structure=mv.disk(DILATE_M))
    sub_tr = rasterio.Affine(tr.a, 0, tr.c + c0 * tr.a, 0, tr.e, tr.f + r0 * tr.e)
    polys = [shapely.geometry.shape(g) for g, v in shapes(fp.astype(np.uint8), mask=fp, transform=sub_tr) if v == 1]
    poly = max(polys, key=lambda p: p.area)
    return {"poly": poly, "status": status, "base_m": base, "t_m": t, "summit": summit,
            "summit_elev_m": float(z[sr, sc]), "height_above_base_m": float(z[sr, sc] - base),
            "area_m2": float(poly.area), "leaked": bool(history[-1][2]),
            "threshold_history": history}


def main():
    with rasterio.open(DEM) as src:
        dem = src.read(1).astype(np.float64)
        tr = src.transform
        crs = src.crs
    accept = json.loads(ACCEPT.read_text()) if ACCEPT.exists() else {}
    res = {}
    for name, (e, n, source, r_in, r_out) in MOUNDS.items():
        r = delineate(dem, tr, e, n, r_in, r_out)
        r["source"] = source
        res[name] = r
        if r["status"] != "resolved":
            print(f"{name:14s} MISSING ({r['status']})")
            continue
        print(f"{name:14s} summit {r['summit'][0]:.0f},{r['summit'][1]:.0f} "
              f"h={r['height_above_base_m']:.2f} m base={r['base_m']:.2f} t={r['t_m']:.2f} "
              f"area={r['area_m2']:.0f} m2")

    import geopandas as gpd
    rows = [{"mound": k, "source": v["source"], "t_m": v["t_m"], "base_m": v["base_m"],
             "height_m": v["height_above_base_m"], "geometry": v["poly"]}
            for k, v in res.items() if v["status"] == "resolved"]
    gpd.GeoDataFrame(rows, crs=crs).to_file(OUT_PROPOSED, driver="GeoJSON")
    # Export only footprints whose regenerated geometry matches the accepted
    # record; any change requires renewed acceptance (build audit F8).
    acc_rows, stale = [], []
    for r in rows:
        a = accept.get(r["mound"], {})
        if a.get("accepted") is not True:
            continue
        same = matches_acceptance(res[r["mound"]], a, crs)
        (acc_rows if same else stale).append(r if same else r["mound"])
    if stale:
        raise SystemExit(f"footprints changed since acceptance: {stale}; inspect {FIG} and renew the acceptance record")
    if acc_rows:
        gpd.GeoDataFrame(acc_rows, crs=crs).to_file(OUT_GEO, driver="GeoJSON")
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "poly"} for k, v in res.items()},
                                   indent=2, default=float))

    # figure: one panel per mound, hillshade, 0.5 m contours, footprint outline
    plt.rcParams["font.family"] = "sans-serif"
    fig, axs = plt.subplots(2, 4, figsize=(7, 4.2))
    for ax, (name, r) in zip(axs.flat, [(k, v) for k, v in res.items() if v["status"] == "resolved"]):
        e, n = r["summit"]
        h = 160 if name in ("A", "Motley", "E") else 90
        c0, c1, r0, r1 = int(e - h - tr.c), int(e + h - tr.c), int(tr.f - (n + h)), int(tr.f - (n - h))
        z = dem[r0:r1, c0:c1]
        gy, gx = np.gradient(z)
        sl, asp = np.arctan(np.hypot(gx, gy)), np.arctan2(-gx, gy)
        hs = np.sin(np.radians(45)) * np.cos(sl) + np.cos(np.radians(45)) * np.sin(sl) * np.cos(np.radians(315) - asp)
        ext = (e - h, e + h, n - h, n + h)
        ax.imshow(hs, cmap="gray", extent=ext)
        ax.contour(np.flipud(z), levels=np.arange(np.floor(z.min()), z.max(), 0.5), extent=ext,
                   origin="lower", linewidths=0.2, colors="k", alpha=0.6)
        x, y = r["poly"].exterior.xy
        ax.plot(x, y, color="#D55E00", lw=1.0)
        ax.plot(e, n, "+", color="#0072B2", ms=5)
        ax.set_title(f"{name}: {r['height_above_base_m']:.1f} m, {r['area_m2']:.0f} m²", fontsize=6)
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_xlim(ext[0], ext[1]); ax.set_ylim(ext[2], ext[3])
    for ax in axs.flat[len(res):]:
        ax.axis("off")
    fig.tight_layout()
    FIG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG, dpi=300)
    print("wrote", FIG)


if __name__ == "__main__":
    main()
