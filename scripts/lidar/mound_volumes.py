#!/usr/bin/env python3
"""Delineate earthwork footprints and integrate monument volume from 1 m DEMs.

Method
------
For each site window fetched by ``fetch_dem_windows.py``:

1. **Background surface.**  A grey-scale morphological opening of the DEM with
   a square structuring element of half-width ``open_radius_m`` removes every
   positive feature narrower than the element while preserving the regional
   landform (terrace edge, natural levee, valley slope).  The half-width is
   set per site to exceed the widest monument at that site.

2. **Residual relief.**  ``residual = DEM - opening``.  Anthropogenic mounds
   and ridges appear as compact positive residuals; the surrounding natural
   ground is near zero.

3. **Footprint delineation.**  Residual pixels above ``height_threshold_m``
   are grouped into connected components (8-connectivity).  Components smaller
   than ``min_area_m2`` are dropped, as are components whose centroid lies
   more than ``search_radius_m`` from the recorded site coordinate.  Each
   surviving component is dilated by ``footprint_dilate_m`` to recover the
   low flanks that fall below the detection threshold.

4. **Acceptance.**  Delineation is a detector, not an interpreter: it also
   finds spoil banks, road grades, levees, and buildings.  Every component is
   rendered for visual inspection and the archaeological ones are listed in
   ``data/lidar/accepted_components.json``.  Only accepted components enter
   the site volume.  Components that are rejected are recorded with a reason.

5. **Volume.**  For each accepted footprint, a base surface is fitted through
   a ring of natural ground surrounding it: pixels between
   ``ring_inner_m`` and ``ring_outer_m`` from the footprint that are not
   themselves part of any detected component.  Volume is the integral of
   ``DEM - base`` over the footprint, counting positive residuals only.  Four
   base-surface estimators are computed:

     ``trimmed_constant``            iterated median of the ring's upper
                                     population (primary)
     ``trimmed_constant_plus_0p5``   the same, raised 0.5 m (lower bound)
     ``ring_p90``                    constant at the ring 90th percentile
     ``ring_median``                 constant at the median of the whole ring
     ``upper_plane``                 plane fitted to the ring's upper envelope
     ``full_ring_plane``             ordinary least squares through the ring

   The estimator family is deliberately two-sided.  The first three sit at or
   above the primary baseline and bound the volume from below; the last three
   sit at or beneath it and bound it from above.  Reporting only the estimators
   that happen to exceed the primary value would understate the uncertainty,
   since a terrace surface carrying 0.3 m of agricultural micro-relief admits a
   base half a metre higher just as readily as one lower.

   The trimmed constant is primary.  Every site here sits on a terrace edge, a
   natural levee or a bayou margin, so the ring samples both the surface the
   monument stands on and the lower ground beyond it.  Fitted planes tilt down
   beneath a monument built on a scarp crest and count the natural scarp as
   fill; at Watson Brake the upper-envelope plane returns 2.1 times the
   constant-baseline volume for the north mound row for that reason.  The
   constant baseline is also what the published Watson Brake per-mound
   analysis used.  The spread across the four estimators is reported as the
   baseline-choice uncertainty.

Outputs
-------
``results/lidar/<slug>_volume.json``   per-component and site totals
``data/lidar/<slug>/<slug>_footprints.geojson``  accepted footprint vectors
``figures/lidar/<slug>_components.png``  delineation overlay for inspection

Usage
-----
    python scripts/lidar/mound_volumes.py [--site "Watson Brake"] [--all-components]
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
from rasterio.features import shapes
from scipy.ndimage import (binary_dilation, distance_transform_edt,
                           label, maximum_filter, minimum_filter)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LIDAR_ROOT = PROJECT_ROOT / "data" / "lidar"
FIG_ROOT = PROJECT_ROOT / "figures" / "lidar"
RESULT_ROOT = PROJECT_ROOT / "results" / "lidar"
ACCEPTED_PATH = LIDAR_ROOT / "accepted_components.json"

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Arial", "Helvetica", "DejaVu Sans"]

# Per-site delineation parameters.  ``open_radius_m`` must exceed the widest
# monument at the site so the morphological opening erases it completely;
# ``height_threshold_m`` is set above the DEM's local noise and above the
# amplitude of agricultural micro-relief on that landform.
PARAMS: dict[str, dict] = {
    # Mound A is ~200 m across, so the background element must exceed it.  The
    # concentric ridges (1-2 m high, 30-40 m wide) sit at or below the
    # detection threshold and are not recovered; see the task report.
    "poverty_point": dict(open_radius_m=150, height_threshold_m=0.5,
                          min_area_m2=400, search_radius_m=1300,
                          footprint_dilate_m=10, ring_inner_m=10,
                          ring_outer_m=60, ring_drop_below_m=0.4),
    "watson_brake": dict(open_radius_m=60, height_threshold_m=0.5,
                         min_area_m2=200, search_radius_m=350,
                         footprint_dilate_m=8, ring_inner_m=8,
                         ring_outer_m=40, ring_drop_below_m=0.4),
    "lower_jackson": dict(open_radius_m=60, height_threshold_m=0.5,
                          min_area_m2=200, search_radius_m=350,
                          footprint_dilate_m=8, ring_inner_m=8,
                          ring_outer_m=40, ring_drop_below_m=0.4),
    # Yazoo Basin: a flat meander-belt surface crossed by aquaculture pond
    # levees and a highway grade.  A tighter element and a 1 m threshold are
    # needed to separate the two mounds from that background.
    "jaketown": dict(open_radius_m=40, height_threshold_m=1.0,
                     min_area_m2=500, search_radius_m=700,
                     footprint_dilate_m=8, ring_inner_m=8,
                     ring_outer_m=40, ring_drop_below_m=0.4),
    "frenchmans_bend": dict(open_radius_m=60, height_threshold_m=0.4,
                            min_area_m2=200, search_radius_m=450,
                            footprint_dilate_m=8, ring_inner_m=8,
                            ring_outer_m=40, ring_drop_below_m=0.4),
    "caney": dict(open_radius_m=60, height_threshold_m=0.5,
                  min_area_m2=200, search_radius_m=450,
                  footprint_dilate_m=8, ring_inner_m=8,
                  ring_outer_m=40, ring_drop_below_m=0.4),
    "insley": dict(open_radius_m=60, height_threshold_m=0.5,
                   min_area_m2=200, search_radius_m=450,
                   footprint_dilate_m=8, ring_inner_m=8,
                   ring_outer_m=40, ring_drop_below_m=0.4),
    "cowpen_slough": dict(open_radius_m=60, height_threshold_m=0.4,
                          min_area_m2=200, search_radius_m=450,
                          footprint_dilate_m=8, ring_inner_m=8,
                          ring_outer_m=40, ring_drop_below_m=0.4),
    "copes": dict(open_radius_m=60, height_threshold_m=0.3,
                  min_area_m2=200, search_radius_m=450,
                  footprint_dilate_m=8, ring_inner_m=8,
                  ring_outer_m=40, ring_drop_below_m=0.4),
}
DEFAULTS = dict(open_radius_m=60, height_threshold_m=0.5, min_area_m2=200,
                search_radius_m=450, footprint_dilate_m=8,
                ring_inner_m=8, ring_outer_m=40, ring_drop_below_m=0.4)


def crs_epsg(meta: dict) -> str:
    return str(meta["crs"]).split(":")[-1]


def disk(radius: int) -> np.ndarray:
    y, x = np.ogrid[-radius:radius + 1, -radius:radius + 1]
    return (x * x + y * y) <= radius * radius


def square_opening(dem: np.ndarray, radius: int) -> np.ndarray:
    """Grey-scale opening with a square structuring element.

    A square element makes the erosion and dilation separable, so the cost is
    linear in the element width rather than quadratic.  At the widths needed
    here (up to 150 m for Mound A at Poverty Point) a disk element is not
    tractable, and the choice of element shape has no material effect on a
    background surface whose purpose is only to be wider than the monument.
    """
    size = 2 * radius + 1
    eroded = minimum_filter(dem, size=size, mode="nearest")
    return maximum_filter(eroded, size=size, mode="nearest")


def trimmed_constant(z: np.ndarray, drop_below: float, iterations: int = 8):
    """Median of the ring restricted to the landform the monument stands on.

    Every site here sits on a terrace edge, a natural levee or a bayou margin,
    so the ring surrounding a mound samples two populations: the surface the
    mound was built on, and the lower ground beyond the scarp or channel bank.
    A plain median or a fitted plane splits the difference and passes beneath
    the monument, which counts natural relief as constructed fill.  The
    estimator here iterates a median, discarding at each pass the ring pixels
    lying more than ``drop_below`` metres beneath the current level, so it
    converges on the upper population.  On flat ground with sub-decimetre
    micro-relief nothing is discarded and it reduces to the ring median.

    This is the constant local natural-ground baseline described for the
    Watson Brake per-mound analysis in the manuscript (§5.1), made explicit
    and reproducible.
    """
    keep = np.ones(z.shape, dtype=bool)
    level = float(np.median(z))
    for _ in range(iterations):
        level = float(np.median(z[keep]))
        new_keep = z > level - drop_below
        if new_keep.sum() < 100 or np.array_equal(new_keep, keep):
            break
        keep = new_keep
    return level, keep


def robust_upper_plane(x: np.ndarray, y: np.ndarray, z: np.ndarray,
                       drop_below: float, iterations: int = 6):
    """Plane through the ring's upper envelope; reported as a sensitivity.

    Retained for comparison only.  At sites where the monument stands on a
    scarp crest the fitted plane tilts down beneath the footprint and
    overstates volume, which is why the constant baseline above is primary.
    """
    keep = np.ones(z.shape, dtype=bool)
    coef = np.array([float(np.median(z)), 0.0, 0.0])
    for _ in range(iterations):
        design = np.column_stack([np.ones(keep.sum()), x[keep], y[keep]])
        coef, *_ = np.linalg.lstsq(design, z[keep], rcond=None)
        residual = z - (coef[0] + coef[1] * x + coef[2] * y)
        new_keep = residual > -drop_below
        if new_keep.sum() < 100 or np.array_equal(new_keep, keep):
            break
        keep = new_keep
    return coef, keep


def load_accepted() -> dict:
    if ACCEPTED_PATH.exists():
        return json.loads(ACCEPTED_PATH.read_text())
    return {}


def analyse(slug: str, accepted_all: dict, keep_all: bool) -> dict | None:
    tif = LIDAR_ROOT / slug / f"{slug}_dem.tif"
    if not tif.exists():
        print(f"{slug}: no DEM window")
        return None
    meta = json.loads((LIDAR_ROOT / slug / f"{slug}_dem.json").read_text())
    par = dict(DEFAULTS, **PARAMS.get(slug, {}))

    prior = RESULT_ROOT / f"{slug}_volume.json"
    if prior.exists() and accepted_all.get(slug, {}).get("accept") is not None:
        stored = json.loads(prior.read_text()).get("parameters")
        if stored and stored != par:
            differing = {k: (stored.get(k), par.get(k))
                         for k in set(stored) | set(par)
                         if stored.get(k) != par.get(k)}
            raise SystemExit(
                f"{slug}: delineation parameters changed since the acceptance "
                f"list in accepted_components.json was written, so its component "
                f"ids no longer identify the same features: {differing}. "
                f"Rerun with --all-components, re-inspect "
                f"figures/lidar/{slug}_components.png, and rewrite the "
                f"acceptance list before trusting the volume.")

    with rasterio.open(tif) as src:
        dem = src.read(1).astype(np.float64)
        transform = src.transform
        left, bottom, right, top = src.bounds
    valid = np.isfinite(dem)
    filled = np.where(valid, dem, np.nanmedian(dem))

    # 1-2. background surface and residual relief
    background = square_opening(filled, int(par["open_radius_m"]))
    residual = filled - background

    # 3. delineation
    mask = residual > par["height_threshold_m"]
    lab, n = label(mask, structure=np.ones((3, 3), dtype=int))
    rows, cols = dem.shape
    ys, xs = np.mgrid[0:rows, 0:cols]
    east = transform.c + (xs + 0.5) * transform.a
    north = transform.f + (ys + 0.5) * transform.e
    cx, cy = meta["center_easting"], meta["center_northing"]

    detected = np.zeros_like(mask)
    candidates = []
    for cid in range(1, n + 1):
        comp = lab == cid
        area = float(comp.sum())
        if area < par["min_area_m2"]:
            continue
        e_c = float(east[comp].mean())
        n_c = float(north[comp].mean())
        dist = float(np.hypot(e_c - cx, n_c - cy))
        if dist > par["search_radius_m"]:
            continue
        detected |= comp
        candidates.append(dict(id=cid, area_m2=area, easting=e_c, northing=n_c,
                               dist_from_site_m=dist,
                               max_residual_m=float(residual[comp].max())))

    site_accept = accepted_all.get(slug, {})
    accept_ids = site_accept.get("accept")
    reasons = site_accept.get("reject_reasons", {})

    results = []
    for cand in sorted(candidates, key=lambda c: -c["area_m2"]):
        cid = cand["id"]
        comp = lab == cid
        footprint = binary_dilation(comp, structure=disk(int(par["footprint_dilate_m"])))
        # ring of natural ground: distance band outside the footprint, with all
        # detected relief anywhere in the window excluded
        dist_out = distance_transform_edt(~footprint)
        ring = ((dist_out > par["ring_inner_m"])
                & (dist_out <= par["ring_outer_m"])
                & ~binary_dilation(detected, structure=disk(int(par["footprint_dilate_m"])))
                & valid)
        cand["ring_pixels"] = int(ring.sum())
        if ring.sum() < 200:
            cand["volume_m3"] = None
            cand["note"] = "insufficient natural-ground ring"
            results.append(cand)
            continue

        rx, ry, rz = east[ring], north[ring], filled[ring]
        base_level, keep = trimmed_constant(rz, par["ring_drop_below_m"])
        plane_coef, _ = robust_upper_plane(rx - cx, ry - cy, rz,
                                           par["ring_drop_below_m"])
        plane_field = (plane_coef[0] + plane_coef[1] * (east - cx)
                       + plane_coef[2] * (north - cy))
        raw_coef, *_ = np.linalg.lstsq(
            np.column_stack([np.ones_like(rx), rx - cx, ry - cy]), rz, rcond=None)
        raw_field = (raw_coef[0] + raw_coef[1] * (east - cx)
                     + raw_coef[2] * (north - cy))

        fp = footprint & valid
        area_fp = float(fp.sum())
        vols = {}
        for name, base in (("trimmed_constant", base_level),
                           ("trimmed_constant_plus_0p5", base_level + 0.5),
                           ("ring_p90", float(np.percentile(rz, 90))),
                           ("ring_median", float(np.median(rz))),
                           ("upper_plane", plane_field),
                           ("full_ring_plane", raw_field)):
            vols[name] = float(np.maximum((filled - base)[fp], 0.0).sum())
        cand.update(
            footprint_area_m2=area_fp,
            base_elev_m=base_level,
            height_above_base_m=float(filled[fp].max() - base_level),
            ring_median_elev_m=float(np.median(rz)),
            ring_pixels_retained=int(keep.sum()),
            volume_m3=vols["trimmed_constant"],
            volume_m3_by_baseline=vols,
        )
        results.append(cand)

    if accept_ids is None:
        chosen = [r["id"] for r in results] if keep_all else []
        acceptance_state = "ALL (unreviewed)" if keep_all else "NONE (awaiting review)"
    else:
        chosen = accept_ids
        acceptance_state = "reviewed"

    accepted = [r for r in results
                if r["id"] in chosen and r.get("volume_m3") is not None]
    total = float(sum(r["volume_m3"] for r in accepted))
    totals_by_base = {
        b: float(sum(r["volume_m3_by_baseline"][b] for r in accepted))
        for b in ("trimmed_constant", "trimmed_constant_plus_0p5", "ring_p90",
                  "ring_median", "upper_plane", "full_ring_plane")
    } if accepted else {}

    RESULT_ROOT.mkdir(parents=True, exist_ok=True)
    out = dict(
        site=meta["site"], trinomial=meta["trinomial"], slug=slug,
        dem_source=meta["dem_source"], dem_project=meta["project"],
        dem_tiles=meta["tiles"], dem_resolution_m=1.0, crs=meta["crs"],
        window_bounds_utm=meta["bounds_utm"],
        parameters=par,
        acceptance_state=acceptance_state,
        accepted_component_ids=chosen,
        reject_reasons=reasons,
        components=results,
        total_volume_m3=total,
        total_volume_m3_by_baseline=totals_by_base,
    )
    (RESULT_ROOT / f"{slug}_volume.json").write_text(json.dumps(out, indent=2) + "\n")

    # archive the accepted footprints as vectors so the delineation behind each
    # volume can be inspected and re-integrated without rerunning the detector
    features = []
    for r in results:
        if r["id"] not in chosen or r.get("volume_m3") is None:
            continue
        comp = binary_dilation(lab == r["id"],
                               structure=disk(int(par["footprint_dilate_m"])))
        for geom, value in shapes(comp.astype(np.uint8), mask=comp,
                                  transform=transform):
            if value != 1:
                continue
            features.append({
                "type": "Feature",
                "geometry": geom,
                "properties": {k: r[k] for k in
                               ("id", "footprint_area_m2", "base_elev_m",
                                "height_above_base_m", "volume_m3")},
            })
    fc = {
        "type": "FeatureCollection",
        "name": f"{slug}_footprints",
        "crs": {"type": "name",
                "properties": {"name": f"urn:ogc:def:crs:EPSG::{crs_epsg(meta)}"}},
        "features": features,
    }
    (LIDAR_ROOT / slug / f"{slug}_footprints.geojson").write_text(
        json.dumps(fc, indent=1) + "\n")

    # inspection overlay
    FIG_ROOT.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(11, 11), dpi=110)
    vmax = float(np.nanpercentile(residual, 99.7)) or 1.0
    ax.imshow(residual, cmap="magma", vmin=0, vmax=vmax,
              extent=(left, right, bottom, top), origin="upper")
    for r in results:
        colour = "lime" if r["id"] in chosen else "cyan"
        ax.plot(r["easting"], r["northing"], "o", mfc="none", mec=colour, ms=9)
        vol = r.get("volume_m3")
        txt = f"{r['id']}" + (f"\n{vol:,.0f}" if vol else "")
        ax.annotate(txt, (r["easting"], r["northing"]),
                    color=colour, fontsize=7,
                    xytext=(6, 4), textcoords="offset points")
    ax.plot(cx, cy, "w+", ms=14, mew=1.5)
    ax.set_xlabel("UTM easting (m)")
    ax.set_ylabel("UTM northing (m)")
    ax.ticklabel_format(style="plain", useOffset=False)
    fig.tight_layout()
    fig.savefig(FIG_ROOT / f"{slug}_components.png")
    plt.close(fig)

    print(f"{meta['site']:18s} components={len(results):3d} "
          f"accepted={len(accepted):3d} total={total:12,.0f} m3  [{acceptance_state}]")
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", action="append", default=None)
    parser.add_argument("--all-components", action="store_true",
                        help="treat every detected component as accepted "
                             "(diagnostic only, for sites not yet reviewed)")
    args = parser.parse_args()

    accepted_all = load_accepted()
    slugs = ([s.lower().replace("'", "").replace(".", "").replace(" ", "_")
              for s in args.site] if args.site else sorted(PARAMS))
    for slug in slugs:
        analyse(slug, accepted_all, args.all_components)


if __name__ == "__main__":
    main()
