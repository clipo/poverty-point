#!/usr/bin/env python3
"""Prepare the inputs of the connectivity analysis from public data.

Design: docs/superpowers/specs/2026-11-18-connectivity-analysis-design.md.

Reads the HydroRIVERS v1.0 North America shapefile (not committed; see
data/hydrography/hydrorivers/README.md for the URL and checksum) and the
Natural Earth 10 m land and lakes layers, and writes four small files that
the analysis reads:

  data/hydrography/connectivity_reaches.csv.gz
      one row per reach in the routing domain with average discharge of at
      least Q_MIN: identifiers, length, discharge, the coordinates of the
      downstream end, the Great Lake within 5 km (0 if none), the distance
      to the sea coast, and the interior basin (0 if none).
  data/hydrography/connectivity_land_grid.csv
      points of a 25 km equal-area grid on land in the routing domain.
  data/hydrography/connectivity_land.wkb
      the land polygon without the Great Lakes, in EPSG:5070.
  data/hydrography/basin_outlets.json
      the outlet reach that defines each interior basin, with the
      coordinates and discharge that identify it.

No connectivity score is computed here.
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from poverty_point.connectivity import haversine_km, upstream_basin_codes  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HYDRO = ROOT / "data/hydrography/hydrorivers/HydroRIVERS_v10_na_shp/HydroRIVERS_v10_na.shp"
NE_DIR = Path.home() / ".local/share/cartopy/shapefiles/natural_earth/physical"
OUT = ROOT / "data/hydrography"

DOMAIN = (-105.0, 25.0, -70.0, 52.0)  # lon_min, lat_min, lon_max, lat_max
Q_MIN = 5.0
LAKE_BUFFER_KM = 5.0
GRID_KM = 25.0
ALBERS = "EPSG:5070"
GREAT_LAKES = ["Lake Superior", "Lake Michigan", "Lake Huron", "Lake Erie", "Lake Ontario"]

# Outlet reach of each interior basin (design section 5). Identified on
# 2026-11-18 by listing, at each confluence, the reaches that share a
# NEXT_DOWN value, with their discharge and upstream area. The coordinates
# are the downstream end of the outlet reach and are checked below.
BASIN_OUTLETS = {
    "upper_mississippi": {"hyriv_id": 70599209, "lon": -90.12, "lat": 38.81,
                          "note": "Mississippi above the Missouri confluence"},
    "missouri": {"hyriv_id": 70599208, "lon": -90.12, "lat": 38.81,
                 "note": "Missouri at its mouth"},
    "ohio": {"hyriv_id": 70641426, "lon": -88.56, "lat": 37.07,
             "note": "Ohio above the Tennessee confluence (includes the Cumberland)"},
    "tennessee": {"hyriv_id": 70641722, "lon": -88.56, "lat": 37.07,
                  "note": "Tennessee at its mouth"},
    "arkansas": {"hyriv_id": 70725521, "lon": -91.11, "lat": 33.77,
                 "note": "Arkansas at its mouth (the White River is not included)"},
    "red": {"hyriv_id": 70778686, "lon": -91.83, "lat": 31.26,
            "note": "Red above the Black River confluence (excludes the "
                    "Ouachita-Black-Tensas drainage)"},
}
BASIN_ORDER = list(BASIN_OUTLETS)


def main() -> None:
    lon0, lat0, lon1, lat1 = DOMAIN
    d = gpd.read_file(HYDRO, bbox=DOMAIN, where=f"DIS_AV_CMS >= {Q_MIN}")
    end = np.array([geom.coords[-1][:2] for geom in d.geometry])
    keep = (end[:, 0] >= lon0) & (end[:, 0] <= lon1) & (end[:, 1] >= lat0) & (end[:, 1] <= lat1)
    d = d.loc[keep].reset_index(drop=True)
    end = end[keep]

    tr = Transformer.from_crs("EPSG:4326", ALBERS, always_xy=True)
    x, y = tr.transform(end[:, 0], end[:, 1])
    pts = shapely.points(x, y)

    # Great Lakes
    lakes = gpd.read_file(NE_DIR / "ne_10m_lakes.shp")
    lakes = lakes[lakes["name"].isin(GREAT_LAKES)].to_crs(ALBERS)
    if sorted(lakes["name"]) != sorted(GREAT_LAKES):
        raise SystemExit(f"Great Lakes not all found: {sorted(lakes['name'])}")
    lake_code = np.zeros(len(d), dtype=int)
    lake_geoms = {}
    for k, name in enumerate(GREAT_LAKES, start=1):
        geom = lakes.loc[lakes["name"] == name, "geometry"].union_all()
        lake_geoms[name] = geom
        buf = shapely.buffer(geom, LAKE_BUFFER_KM * 1000.0)
        shapely.prepare(buf)
        near = shapely.contains_xy(buf, x, y)
        lake_code[near & (lake_code == 0)] = k

    # Sea coast: boundary of the land polygon clipped to a box larger than
    # the domain, with the box edges themselves removed.
    land = gpd.read_file(NE_DIR / "ne_10m_land.shp")
    box = shapely.box(lon0 - 5, lat0 - 5, lon1 + 5, lat1 + 5)
    land_ll = land.clip(box).geometry.union_all()
    coast_ll = shapely.difference(shapely.boundary(land_ll), shapely.buffer(shapely.boundary(box), 1e-6))
    land_a = gpd.GeoSeries([land_ll], crs="EPSG:4326").to_crs(ALBERS).iloc[0]
    coast_a = gpd.GeoSeries([coast_ll], crs="EPSG:4326").to_crs(ALBERS).iloc[0]
    # Distance from every reach end to the nearest coast segment, through a
    # spatial index over the coast's component lines cut into short pieces.
    pieces = shapely.get_parts(shapely.segmentize(coast_a, 5000.0))
    segs = []
    for line in pieces:
        c = shapely.get_coordinates(line)
        for s in range(0, len(c) - 1, 20):
            segs.append(shapely.linestrings(c[s:s + 21]))
    tree = shapely.STRtree(segs)
    q_idx, q_dist = tree.query_nearest(pts, return_distance=True, all_matches=False)
    coast_km = np.full(len(pts), np.nan)
    coast_km[q_idx[0]] = q_dist / 1000.0

    # Basins
    ids = d["HYRIV_ID"].to_numpy()
    nd = d["NEXT_DOWN"].to_numpy()
    outlet_codes = {v["hyriv_id"]: k for k, v in enumerate(BASIN_OUTLETS.values(), start=1)}
    rec = {}
    for name, v in BASIN_OUTLETS.items():
        row = np.flatnonzero(ids == v["hyriv_id"])
        if len(row) != 1:
            raise SystemExit(f"outlet reach for {name} not found")
        i = int(row[0])
        if abs(end[i, 0] - v["lon"]) > 0.02 or abs(end[i, 1] - v["lat"]) > 0.02:
            raise SystemExit(f"outlet reach for {name} is not at the recorded coordinates")
        rec[name] = dict(v, code=outlet_codes[v["hyriv_id"]],
                         dis_av_cms=float(d["DIS_AV_CMS"].iloc[i]),
                         upland_skm=float(d["UPLAND_SKM"].iloc[i]),
                         end_lon=float(end[i, 0]), end_lat=float(end[i, 1]))
    basin = upstream_basin_codes(ids, nd, outlet_codes)
    for name in BASIN_ORDER:
        rec[name]["n_reaches_q5"] = int((basin == rec[name]["code"]).sum())

    out = pd.DataFrame({
        "hyriv_id": ids, "next_down": nd,
        "length_km": d["LENGTH_KM"].to_numpy(),
        "dis_av_cms": d["DIS_AV_CMS"].to_numpy(),
        "lon": np.round(end[:, 0], 5), "lat": np.round(end[:, 1], 5),
        "lake": lake_code, "coast_km": np.round(coast_km, 2), "basin": basin,
    })
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / "connectivity_reaches.csv.gz", index=False)

    # Land grid
    gx0, gy0 = tr.transform(lon0, lat0)
    xs_all, ys_all = tr.transform(
        np.array([lon0, lon0, lon1, lon1, (lon0 + lon1) / 2, (lon0 + lon1) / 2]),
        np.array([lat0, lat1, lat0, lat1, lat0, lat1]))
    step = GRID_KM * 1000.0
    gx = np.arange(np.floor(xs_all.min() / step) * step, xs_all.max() + step, step)
    gy = np.arange(np.floor(ys_all.min() / step) * step, ys_all.max() + step, step)
    XX, YY = np.meshgrid(gx, gy)
    XX, YY = XX.ravel(), YY.ravel()
    glon, glat = Transformer.from_crs(ALBERS, "EPSG:4326", always_xy=True).transform(XX, YY)
    inside = (glon >= lon0) & (glon <= lon1) & (glat >= lat0) & (glat <= lat1)
    shapely.prepare(land_a)
    on_land = shapely.contains_xy(land_a, XX, YY)
    in_lake = np.zeros(len(XX), dtype=bool)
    for geom in lake_geoms.values():
        in_lake |= shapely.contains_xy(geom, XX, YY)
    sel = inside & on_land & ~in_lake
    grid = pd.DataFrame({"lon": np.round(glon[sel], 5), "lat": np.round(glat[sel], 5)})
    grid.to_csv(OUT / "connectivity_land_grid.csv", index=False)

    # Land polygon without the Great Lakes, in the Albers projection, for the
    # test that an overland edge does not cross water.
    dry = land_a
    for geom in lake_geoms.values():
        dry = shapely.difference(dry, geom)
    (OUT / "connectivity_land.wkb").write_bytes(shapely.to_wkb(dry))

    meta = {
        "domain": DOMAIN, "q_min": Q_MIN, "lake_buffer_km": LAKE_BUFFER_KM,
        "grid_km": GRID_KM, "cell_area_km2": GRID_KM ** 2,
        "great_lakes": GREAT_LAKES, "basin_order": BASIN_ORDER, "outlets": rec,
        "n_reaches": int(len(out)), "n_land_points": int(len(grid)),
        "n_lake_nodes": {n: int((lake_code == k).sum()) for k, n in enumerate(GREAT_LAKES, start=1)},
    }
    (OUT / "basin_outlets.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps({k: meta[k] for k in ("n_reaches", "n_land_points", "n_lake_nodes")}, indent=1))
    for name in BASIN_ORDER:
        print(name, rec[name]["n_reaches_q5"], rec[name]["dis_av_cms"], rec[name]["upland_skm"])
    term = nd == 0
    gulf = term & (coast_km <= 10) & (end[:, 0] >= -97.5) & (end[:, 0] <= -82)
    print("terminal reaches", int(term.sum()), "Gulf mouths at Q_MIN", int(gulf.sum()))


BARTHOLOMEW_MOUTH = 70748930       # Bayou Bartholomew reach entering the Ouachita near Sterlington, Louisiana
ARKANSAS_OUTLET = BASIN_OUTLETS["arkansas"]["hyriv_id"]


def arkansas_stage2() -> None:
    """Write the inputs of the Stage 2 Arkansas River scenario (design
    section 9; Saucier 1994:273-274): the Bayou Bartholomew main stem from
    its head near Pine Bluff to the Ouachita, the Arkansas River reach
    nearest that head, and the modern Arkansas reaches below it."""
    d = gpd.read_file(HYDRO, bbox=(-93.2, 31.0, -90.8, 34.8))
    end = np.array([geom.coords[-1][:2] for geom in d.geometry])
    start = np.array([geom.coords[0][:2] for geom in d.geometry])
    d["ex"], d["ey"], d["sx"], d["sy"] = end[:, 0], end[:, 1], start[:, 0], start[:, 1]
    by_id = d.set_index("HYRIV_ID")
    ups = d.groupby("NEXT_DOWN")
    # Main stem: at each confluence going upstream, the reach with the
    # larger upstream area.
    chain, cur = [], BARTHOLOMEW_MOUTH
    while True:
        chain.append(cur)
        if cur not in ups.groups:
            break
        u = ups.get_group(cur)
        cur = int(u.loc[u["UPLAND_SKM"].idxmax(), "HYRIV_ID"])
    head = by_id.loc[chain[-1]]
    big = d[d["DIS_AV_CMS"] > 800.0]
    km = haversine_km(big["ex"].to_numpy(), big["ey"].to_numpy(), head["sx"], head["sy"])
    link = big.iloc[int(np.argmin(km))]
    lower, cur = [], int(link["NEXT_DOWN"])
    while True:
        lower.append(cur)
        if cur == ARKANSAS_OUTLET:
            break
        cur = int(by_id.loc[cur, "NEXT_DOWN"])
    out = {
        "source": "Saucier 1994, Vol. I, pp. 273-274 (see docs/references/claims/saucier_1994_claims.md)",
        "bartholomew_chain": [
            {"hyriv_id": int(h), "next_down": int(by_id.loc[h, "NEXT_DOWN"]),
             "length_km": float(by_id.loc[h, "LENGTH_KM"]), "dis_av_cms": float(by_id.loc[h, "DIS_AV_CMS"]),
             "lon": round(float(by_id.loc[h, "ex"]), 5), "lat": round(float(by_id.loc[h, "ey"]), 5)}
            for h in chain],
        "bartholomew_length_km": float(by_id.loc[chain, "LENGTH_KM"].sum()),
        "bartholomew_head": {"hyriv_id": int(chain[-1]), "lon": round(float(head["sx"]), 5),
                             "lat": round(float(head["sy"]), 5)},
        "arkansas_link_reach": {"hyriv_id": int(link["HYRIV_ID"]), "lon": round(float(link["ex"]), 5),
                                "lat": round(float(link["ey"]), 5), "dis_av_cms": float(link["DIS_AV_CMS"]),
                                "upland_skm": float(link["UPLAND_SKM"]), "km_to_head": float(km.min())},
        "modern_lower_arkansas": [int(h) for h in lower],
        "modern_lower_arkansas_km": float(by_id.loc[lower, "LENGTH_KM"].sum()),
    }
    (OUT / "arkansas_stage2.json").write_text(json.dumps(out, indent=1) + "\n")
    print("Bartholomew chain", len(chain), "reaches,", round(out["bartholomew_length_km"]), "km; head",
          out["bartholomew_head"], "; link", out["arkansas_link_reach"],
          "; modern lower Arkansas", len(lower), "reaches,", round(out["modern_lower_arkansas_km"]), "km")


SAUCIER = ROOT / "data" / "geology" / "Saucier_Geomorph_shapefile"


def floodfree() -> None:
    """Write, for every prepared reach, whether its node is in the mapped
    alluvial valley, whether it is on a Holocene unit, and its distance to
    flood-free ground (design section 13). Flood-free ground is land that
    is not a Holocene unit of the Saucier (1994) map."""
    geo = gpd.read_file(SAUCIER).to_crs(ALBERS)
    geo["geometry"] = geo.geometry.make_valid()
    holocene = geo[geo["Geo_Age"].str.startswith("Holocene")].geometry.union_all()
    valley = geo.geometry.union_all()
    land = shapely.from_wkb((OUT / "connectivity_land.wkb").read_bytes())
    dry = shapely.difference(land, holocene)
    R = pd.read_csv(OUT / "connectivity_reaches.csv.gz")
    tr = Transformer.from_crs("EPSG:4326", ALBERS, always_xy=True)
    x, y = tr.transform(R["lon"].to_numpy(), R["lat"].to_numpy())
    shapely.prepare(valley)
    shapely.prepare(holocene)
    in_valley = shapely.contains_xy(valley, x, y)
    on_holocene = shapely.contains_xy(holocene, x, y)
    # Distances are needed only for nodes in the valley. The flood-free
    # geometry is clipped to the valley's surroundings to keep this fast.
    near = shapely.intersection(dry, shapely.buffer(shapely.envelope(valley), 50000.0))
    shapely.prepare(near)
    km = np.full(len(R), np.nan)
    idx = np.flatnonzero(in_valley)
    km[idx] = shapely.distance(shapely.points(x[idx], y[idx]), near) / 1000.0
    pd.DataFrame({"hyriv_id": R["hyriv_id"], "in_valley": in_valley.astype(int),
                  "on_holocene": on_holocene.astype(int), "floodfree_km": np.round(km, 3)}
                 ).to_csv(OUT / "connectivity_floodfree.csv", index=False)
    print("reaches in mapped valley", int(in_valley.sum()), "on Holocene units", int(on_holocene.sum()),
          "| within 1, 2, 5 km of flood-free ground:",
          [int(np.nansum(km <= d)) for d in (1.0, 2.0, 5.0)])


if __name__ == "__main__":
    main()
    arkansas_stage2()
    floodfree()
