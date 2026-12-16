"""Inputs for Macon Ridge Test A (location score).

Design: docs/superpowers/specs/2026-11-19-macon-ridge-locality-design.md,
section 4 and its build amendments. This script computes no score. It builds:

  * the reference population of 1,000 m grid points (conditions 1 to 5);
  * class areas and terrace-edge lengths summed within circles of radius
    5.0, 5.5, ..., 25.0 km around every population point and site, by
    convolving 200 m fractional-cover rasters with disk kernels;
  * for E3, the Pareto front of (distance, discharge) per point and river
    backbone, from exact point-to-line distances;
  * an accuracy check of the raster sums against exact polygon geometry.

Output: results/macon_ridge/cache/test_a_inputs.npz (not tracked) and
results/macon_ridge/test_a_prepare.json (tracked: counts and accuracy).

Run: .venv/bin/python scripts/analysis/macon_ridge_prepare.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio.features
import shapely
from pyproj import Transformer
from rasterio.transform import from_origin
from scipy.signal import fftconvolve

ROOT = Path(__file__).resolve().parents[2]
SAUCIER = ROOT / "data/geology/Saucier_Geomorph_shapefile/Saucier_Geomorph.shp"
RIVERS = ROOT / "data/hydrography/hydrorivers/HydroRIVERS_v10_na_shp/HydroRIVERS_v10_na.shp"
LAND = ROOT / "data/hydrography/connectivity_land.wkb"
SITES = ROOT / "data/sites/late_archaic_sites.csv"
CACHE = ROOT / "results/macon_ridge/cache"
OUT_JSON = ROOT / "results/macon_ridge/test_a_prepare.json"

ALBERS = "EPSG:5070"
RES = 200.0                      # analysis raster cell (m)
SUB = 2                          # rasterize at RES / SUB, then average
GRID = 1000.0                    # population grid spacing (m)
RADII_KM = np.round(np.arange(5.0, 25.0 + 1e-9, 0.5), 1)
R_MAX = 25_000.0
LAT_MIN, LAT_MAX = 30.5, 36.8
MARGIN_M = 10_000.0              # population: inside the valley or within 10 km
PREFILTER_PAD_M = 500.0          # candidate filter only; exceeds the buffer's chord error
EXTENT = (-93.005, 29.000, -88.810, 37.260)   # mapped extent (lon/lat)
DIS_MIN = 0.5                    # lowest E3 threshold in the draws (m3/s)
SEED_CHECK = 20261119
AREA_TOL_KM2 = 1e-4              # 100 m2 (build audit F1)
EDGE_TOL_KM = 1e-5               # 1 cm

# Design section 4 class table. RiverTrack is kept as its own layer so that
# its assignment (P or C) can vary by draw.
CLASSES = {
    "U": ["Pve", "Pvl", "Pvcl", "Ppu", "Ppp", "Ppch", "Ptc", "Ptu", "Pi", "Ps",
          "Pdu", "Pdp", "Pdch", "Plm"],
    "B": ["Hb", "Hds", "Hpu"],
    "C": ["Hchm", "Hcom"],
    "P": ["Hp", "Hnl"],
    "S": ["Hal", "Hcom-Projected"],
    "RT": ["RiverTrack"],
    "X": ["Hdi", "Hcp", "Hc", "Hdlp", "Had"],
}
AREA_LAYERS = ["U", "B", "C", "P", "S", "RT", "O"]
EDGE_LAYERS = ["E_int", "E_margin"]


def load_classes():
    g = gpd.read_file(SAUCIER).to_crs(ALBERS)
    assigned = sum(CLASSES.values(), [])
    missing = sorted(set(g.Formation) - set(assigned))
    extra = sorted(set(assigned) - set(g.Formation))
    if missing or extra or len(assigned) != len(set(assigned)):
        raise SystemExit(f"class table mismatch: missing {missing}, extra {extra}")
    polys = {k: shapely.union_all(g.loc[g.Formation.isin(v), "geometry"].to_numpy())
             for k, v in CLASSES.items()}
    valley = shapely.union_all(g.geometry.to_numpy())
    return polys, valley


def check_extent_edges(valley_ll):
    """Build amendment 5: the valley meets the east and west extent edges only
    south of 30.0 degrees."""
    xmin, ymin, xmax, ymax = EXTENT
    out = {}
    for name, x in (("west", xmin), ("east", xmax)):
        strip = shapely.box(x - 0.01, ymin, x + 0.01, ymax)
        inter = valley_ll.intersection(strip)
        top = None if inter.is_empty else inter.bounds[3]
        out[name] = top
        if top is not None and top >= 30.0:
            raise SystemExit(f"valley meets the {name} extent edge at latitude {top:.3f}")
    return out


def population(polys, valley, land, tr_fwd, tr_inv):
    """Grid points meeting the five population conditions. The conditions are
    evaluated by site_conditions(), the same predicate applied to the named
    sites (repair check 2026-11-19, F5): condition 2 is exact distance to the
    full mapped valley (build audit F6), not containment in a polygonal
    buffer, whose chords fall up to about 50 m short of 10 km. A buffer 500 m
    wider is used only to limit the candidates."""
    pre = valley.buffer(MARGIN_M + PREFILTER_PAD_M)
    x0, y0, x1, y1 = pre.bounds
    xs = np.arange(np.floor(x0 / GRID) * GRID, x1 + GRID, GRID)
    ys = np.arange(np.floor(y0 / GRID) * GRID, y1 + GRID, GRID)
    X, Y = np.meshgrid(xs, ys)
    x, y = X.ravel(), Y.ravel()
    counts = {"grid": int(x.size)}
    shapely.prepare(pre)
    keep = shapely.contains_xy(pre, x, y)
    x, y = x[keep], y[keep]
    sc = site_conditions(x, y, polys, valley, land, tr_inv)
    # cumulative counts in the order the conditions are listed in the design
    order = [(1, "within_10km_of_valley"), (0, "on_U_or_O"), (2, "latitude_30.5_36.8"),
             (3, "no_class_X_in_circle"), (4, "circle_inside_extent")]
    ok = np.ones(x.size, bool)
    for i, name in order:
        ok &= sc[i]
        counts[name] = int(ok.sum())
    x, y = x[ok], y[ok]
    on_u = shapely.contains_xy(polys["U"], x, y)
    lon, lat = tr_inv.transform(x, y)
    return x, y, on_u, lon, lat, counts


def circle_sums(layer, kernel, row, col, scale, tol):
    """Disk sums of a raster layer at (row, col) by float64 FFT convolution.
    Values below tol are FFT roundoff and are set to exactly zero (build audit
    F1). Returns the sums and the largest magnitude that was zeroed."""
    c = fftconvolve(np.asarray(layer, np.float64), kernel, mode="same")[row, col] * scale
    small = np.abs(c) < tol
    return np.where(small, 0.0, np.maximum(c, 0.0)), float(np.abs(c[small]).max(initial=0))


def site_conditions(x, y, polys, valley, land, tr_inv):
    """The five population conditions evaluated at arbitrary points (build
    audit F9): sites outside the population are reported as labeled external
    comparisons, not ranked as members."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    for g in (polys["U"], polys["X"], valley, land):
        shapely.prepare(g)
    pts = shapely.points(x, y)
    in_valley = shapely.contains_xy(valley, x, y)
    c1 = shapely.contains_xy(polys["U"], x, y) | (shapely.contains_xy(land, x, y) & ~in_valley)
    c2 = shapely.distance(pts, valley) <= MARGIN_M
    lon, lat = tr_inv.transform(x, y)
    c3 = (lat >= LAT_MIN) & (lat <= LAT_MAX)
    c4 = shapely.distance(pts, polys["X"]) > R_MAX
    c5 = np.ones(x.size, bool)
    for th in np.linspace(0, 2 * np.pi, 72, endpoint=False):
        clon, clat = tr_inv.transform(x + R_MAX * np.cos(th), y + R_MAX * np.sin(th))
        c5 &= (clat < EXTENT[3]) & (clon > EXTENT[0]) & (clon < EXTENT[2])
    return np.vstack([c1, c2, c3, c4, c5])


def edge_lines(polys, valley, land):
    """E_int: shared boundary of class U and the non-deltaic Holocene classes.
    E_margin: the part of the valley boundary that belongs to a Holocene class
    and faces land outside the valley.

    Build audit 2026-11-19, F7: boundaries are intersected exactly, without
    buffers. The Saucier polygons share vertices, so the shared boundary of
    two classes is the line part of the intersection of their boundaries, and
    the valley boundary (the boundary of the union of all units) is made of
    unit-boundary segments. A U segment on the valley margin is never in the
    Holocene boundary, so nothing needs to be removed."""
    H = shapely.union_all([polys[k] for k in ("B", "C", "P", "S", "RT")])
    e_int = line_part(shapely.intersection(shapely.boundary(polys["U"]), shapely.boundary(H)))
    e_margin = line_part(shapely.intersection(shapely.boundary(H), shapely.boundary(valley)))
    e_margin = line_part(shapely.intersection(e_margin, land))
    return H, e_int, e_margin


def line_part(g):
    parts = [p for p in flat_lines(g) if p.length > 0]
    return shapely.MultiLineString(parts) if parts else shapely.MultiLineString()


def flat_lines(g):
    out = []
    for p in shapely.get_parts(g):
        if p.geom_type == "LineString":
            out.append(p)
        elif p.geom_type in ("MultiLineString", "GeometryCollection"):
            out.extend(flat_lines(p))
    return out


def bin_lines(geom, transform, shape):
    """Length of line geometry (m) in each analysis cell."""
    out = np.zeros(shape, np.float64)
    if geom.is_empty:
        return out
    x0, y0 = transform.c, transform.f
    for ls in flat_lines(geom):
        c = shapely.get_coordinates(shapely.segmentize(ls, 20.0))
        if len(c) < 2:
            continue
        mid = (c[:-1] + c[1:]) / 2
        ln = np.hypot(*(c[1:] - c[:-1]).T)
        col = np.floor((mid[:, 0] - x0) / RES).astype(int)
        row = np.floor((y0 - mid[:, 1]) / RES).astype(int)
        ok = (row >= 0) & (row < shape[0]) & (col >= 0) & (col < shape[1])
        np.add.at(out, (row[ok], col[ok]), ln[ok])
    return out


def rasterize_fraction(geom, transform_sub, shape_sub, shape):
    if geom.is_empty:
        return np.zeros(shape, np.float32)
    a = rasterio.features.rasterize([(geom, 1)], out_shape=shape_sub, transform=transform_sub,
                                    fill=0, dtype="uint8")
    a = a[: shape[0] * SUB, : shape[1] * SUB].astype(np.float32)
    return a.reshape(shape[0], SUB, shape[1], SUB).mean(axis=(1, 3))


def disk_kernel(r_m):
    n = int(np.ceil(r_m / RES))
    ss = 4
    off = (np.arange(ss) + 0.5) / ss - 0.5
    idx = np.arange(-n, n + 1)
    k = np.zeros((idx.size, idx.size))
    for oy in off:
        for ox in off:
            Xk, Yk = np.meshgrid((idx + ox) * RES, (idx + oy) * RES)
            k += (Xk ** 2 + Yk ** 2) <= r_m ** 2
    return k / ss ** 2


def backbone_ids(df):
    """Build amendment 1: river = maximal chain of equal ORD_CLAS through
    NEXT_DOWN, keyed by its most downstream reach."""
    nxt = dict(zip(df.HYRIV_ID, df.NEXT_DOWN))
    ordc = dict(zip(df.HYRIV_ID, df.ORD_CLAS))
    memo = {}
    out = np.empty(len(df), np.int64)
    for i, rid in enumerate(df.HYRIV_ID.to_numpy()):
        path = []
        cur = rid
        while True:
            if cur in memo:
                end = memo[cur]
                break
            path.append(cur)
            nd = nxt.get(cur, 0)
            if nd == 0 or nd not in ordc or ordc[nd] != ordc[cur]:
                end = cur
                break
            cur = nd
        for p in path:
            memo[p] = end
        out[i] = end
    return out


def e3_table(pts_x, pts_y):
    df = pyogrio.read_dataframe(RIVERS, bbox=(-96.0, 28.5, -86.0, 39.0),
                                columns=["HYRIV_ID", "NEXT_DOWN", "ORD_CLAS", "DIS_AV_CMS"])
    df["backbone"] = backbone_ids(df)
    q = df[df.DIS_AV_CMS >= DIS_MIN].to_crs(ALBERS)
    lines = q.geometry.to_numpy()
    tree = shapely.STRtree(lines)
    pts = shapely.points(pts_x, pts_y)
    pi, li = tree.query(pts, predicate="dwithin", distance=R_MAX)
    d = shapely.distance(pts[pi], lines[li])
    t = pd.DataFrame({"pt": pi, "bb": q.backbone.to_numpy()[li], "dist": d,
                      "dis": q.DIS_AV_CMS.to_numpy()[li]})
    # Pareto front per (point, backbone): sorted by distance, keep a row only
    # if its discharge exceeds every nearer row's discharge.
    t = t.sort_values(["pt", "bb", "dist", "dis"], ascending=[True, True, True, False])
    prev = t.groupby(["pt", "bb"])["dis"].cummax().groupby([t.pt, t.bb]).shift(1)
    t = t[prev.isna() | (t.dis > prev)]
    bb_codes, bb_idx = np.unique(t.bb.to_numpy(), return_inverse=True)
    info = {"reaches_in_bbox": int(len(df)), "reaches_dis_ge_0.5": int(len(q)),
            "backbones_dis_ge_0.5": int(q.backbone.nunique()),
            "pareto_rows": int(len(t))}
    return (t.pt.to_numpy(np.int32), bb_idx.astype(np.int32), t.dist.to_numpy(np.float32),
            t.dis.to_numpy(np.float32), info)


def accuracy_check(polys, e_int, e_margin, px, py, vals, rng):
    """Raster sums against exact geometry at 200 population points."""
    sel = rng.choice(px.size, size=min(200, px.size), replace=False)
    out = {}
    zero_bad = {}
    zero_disc = {}
    for r in (5.0, 10.0, 25.0):
        ri = int(np.flatnonzero(RADII_KM == r)[0])
        circ = shapely.buffer(shapely.points(px[sel], py[sel]), r * 1000, quad_segs=64)
        rel = {}
        for k in ("U", "B", "P"):
            exact = shapely.area(shapely.intersection(circ, polys[k])) / 1e6
            ras = vals["area"][ri, AREA_LAYERS.index(k), sel]
            m = exact > 1.0
            rel[k] = np.abs(ras[m] - exact[m]) / exact[m]
            # Zero-area cases (build audit F1). Where the class lies farther than
            # r + 300 m from the point, no 200 m boundary cell (with its 100 m
            # subcells) can reach it, so the raster sum must be exactly 0.
            # Closer than that, a nonzero value is boundary-cell discretization,
            # reported as its largest value.
            dist = shapely.distance(shapely.points(px[sel], py[sel]), polys[k])
            far = dist > r * 1000 + 300.0
            zero_bad[f"r{r:g}_{k}"] = int((far & (ras != 0)).sum())
            near0 = (exact == 0) & ~far
            zero_disc[f"r{r:g}_{k}"] = float(ras[near0].max(initial=0.0))
        exact_e = shapely.length(shapely.intersection(circ, e_int)) / 1e3
        ras_e = vals["edge"][ri, 0, sel]
        m = exact_e > 1.0
        rel["E_int"] = np.abs(ras_e[m] - exact_e[m]) / exact_e[m]
        out[f"r{r:g}"] = {k: {"n": int(v.size), "median": float(np.median(v)) if v.size else None,
                             "max": float(v.max()) if v.size else None} for k, v in rel.items()}
    area_med = max(v["median"] for rr in out.values() for k, v in rr.items() if k != "E_int" and v["median"] is not None)
    edge_med = max(rr["E_int"]["median"] for rr in out.values() if rr["E_int"]["median"] is not None)
    out["zero_area_nonzero_raster_beyond_r_plus_300m"] = zero_bad
    out["zero_area_boundary_cell_max_km2"] = zero_disc
    out["accepted"] = bool(area_med < 0.02 and edge_med < 0.05 and not any(zero_bad.values()))
    out["worst_median_area"] = area_med
    out["worst_median_edge"] = edge_med
    return out


def main():
    t0 = time.time()
    CACHE.mkdir(parents=True, exist_ok=True)
    tr_fwd = Transformer.from_crs("EPSG:4326", ALBERS, always_xy=True)
    tr_inv = Transformer.from_crs(ALBERS, "EPSG:4326", always_xy=True)
    polys, valley = load_classes()
    land = shapely.from_wkb(LAND.read_bytes())
    valley_ll = gpd.GeoSeries([valley], crs=ALBERS).to_crs("EPSG:4326").iloc[0]
    edges_check = check_extent_edges(valley_ll)

    px, py, on_u, plon, plat, counts = population(polys, valley, land, tr_fwd, tr_inv)
    print("population:", counts, f"{time.time() - t0:.0f}s")

    sites = pd.read_csv(SITES)
    sx, sy = tr_fwd.transform(sites.longitude.to_numpy(), sites.latitude.to_numpy())
    allx = np.concatenate([px, sx])
    ally = np.concatenate([py, sy])

    # Analysis raster: cell centers at multiples of RES, so 1,000 m grid points
    # are cell centers. Domain covers every circle of radius R_MAX.
    pad = R_MAX + 2 * RES
    xmin = np.floor((allx.min() - pad) / GRID) * GRID - RES / 2
    ymax = np.ceil((ally.max() + pad) / GRID) * GRID + RES / 2
    ncol = int(np.ceil((allx.max() + pad - xmin) / RES))
    nrow = int(np.ceil((ymax - (ally.min() - pad)) / RES))
    shape = (nrow, ncol)
    transform = from_origin(xmin, ymax, RES, RES)
    transform_sub = from_origin(xmin, ymax, RES / SUB, RES / SUB)
    shape_sub = (nrow * SUB, ncol * SUB)
    print("raster", shape)

    dom = shapely.box(xmin, ymax - nrow * RES, xmin + ncol * RES, ymax)
    clip = {k: shapely.intersection(v, dom) for k, v in polys.items()}
    valley_c = shapely.intersection(valley, dom)
    land_c = shapely.intersection(land, dom)
    layers = {k: rasterize_fraction(clip[k], transform_sub, shape_sub, shape)
              for k in ("U", "B", "C", "P", "S", "RT", "X")}
    land_r = rasterize_fraction(land_c, transform_sub, shape_sub, shape)
    valley_r = rasterize_fraction(valley_c, transform_sub, shape_sub, shape)
    layers["O"] = np.clip(land_r - valley_r, 0, 1)
    print("rasters", f"{time.time() - t0:.0f}s")

    H, e_int, e_margin = edge_lines(clip, valley_c, land_c)
    edge_r = {"E_int": bin_lines(e_int, transform, shape), "E_margin": bin_lines(e_margin, transform, shape)}
    print("edges km: int", round(shapely.length(e_int) / 1e3), "margin", round(shapely.length(e_margin) / 1e3),
          f"{time.time() - t0:.0f}s")

    col = np.round((allx - (xmin + RES / 2)) / RES).astype(int)
    row = np.round(((ymax - RES / 2) - ally) / RES).astype(int)
    cell_km2 = (RES / 1000) ** 2
    # Build audit 2026-11-19, F1: convolve in float64 and set roundoff to zero.
    # The smallest genuine area contribution is one 100 m subcell at the
    # smallest supersampled kernel weight, 0.01 km2 / 16 = 6.25e-4 km2; the
    # tolerance is well below it and well above float64 roundoff.
    area = np.zeros((RADII_KM.size, len(AREA_LAYERS), allx.size), np.float64)
    edge = np.zeros((RADII_KM.size, len(EDGE_LAYERS), allx.size), np.float64)
    roundoff = {"max_area_below_tol_km2": 0.0, "max_edge_below_tol_km": 0.0}
    for ri, r in enumerate(RADII_KM):
        k = disk_kernel(r * 1000)
        for li, name in enumerate(AREA_LAYERS):
            area[ri, li], ro = circle_sums(layers[name], k, row, col, cell_km2, AREA_TOL_KM2)
            roundoff["max_area_below_tol_km2"] = max(roundoff["max_area_below_tol_km2"], ro)
        for li, name in enumerate(EDGE_LAYERS):
            edge[ri, li], ro = circle_sums(edge_r[name], k, row, col, 1.0 / 1000.0, EDGE_TOL_KM)
            roundoff["max_edge_below_tol_km"] = max(roundoff["max_edge_below_tol_km"], ro)
        print(f"  r={r:4.1f} km done {time.time() - t0:.0f}s", flush=True)

    npop = px.size
    acc = accuracy_check(clip, e_int, e_margin, px, py,
                         {"area": area[:, :, :npop], "edge": edge[:, :, :npop]},
                         np.random.default_rng(SEED_CHECK))
    print("accuracy:", json.dumps({k: acc[k] for k in ("accepted", "worst_median_area", "worst_median_edge")}))

    e3_pt, e3_bb, e3_dist, e3_dis, e3_info = e3_table(allx, ally)
    print("E3:", e3_info, f"{time.time() - t0:.0f}s")

    site_class = {}
    for name, x, y in zip(sites.name, sx, sy):
        p = shapely.Point(x, y)
        cls = next((k for k, g in polys.items() if g.contains(p)), "O" if land.contains(p) else "water")
        site_class[name] = cls

    sc = site_conditions(sx, sy, polys, valley, land, tr_inv)
    site_eligible = sc.all(axis=0)
    np.savez_compressed(CACHE / "test_a_inputs.npz", site_eligible=site_eligible, site_conditions=sc, px=px, py=py, plon=plon, plat=plat, on_u=on_u,
                        site_names=sites.name.to_numpy(), sx=np.asarray(sx), sy=np.asarray(sy),
                        radii_km=RADII_KM, area_layers=np.array(AREA_LAYERS), edge_layers=np.array(EDGE_LAYERS),
                        area=area, edge=edge, e3_pt=e3_pt, e3_bb=e3_bb, e3_dist=e3_dist, e3_dis=e3_dis)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({
        "generated_by": "scripts/analysis/macon_ridge_prepare.py",
        "design": "docs/superpowers/specs/2026-11-19-macon-ridge-locality-design.md (v2 with build amendments)",
        "population_counts": counts,
        "valley_extent_edge_contact_max_lat": edges_check,
        "raster": {"res_m": RES, "shape": list(shape), "radii_km": RADII_KM.tolist()},
        "edge_length_km": {"E_int": shapely.length(e_int) / 1e3, "E_margin": shapely.length(e_margin) / 1e3},
        "accuracy_check": acc,
        "convolution_roundoff_zeroed": roundoff,
        "area_tolerance_km2": AREA_TOL_KM2, "edge_tolerance_km": EDGE_TOL_KM,
        "e3": e3_info,
        "site_surface_class": site_class,
        "site_population_conditions": {nm: {"conditions_1_to_5": [bool(v) for v in sc[:, i]],
                                            "eligible": bool(site_eligible[i])}
                                       for i, nm in enumerate(sites.name)},
        "seconds": time.time() - t0,
    }, indent=2))
    print(f"wrote {OUT_JSON} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
