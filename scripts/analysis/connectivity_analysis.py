#!/usr/bin/env python3
"""Connectivity of the Poverty Point location on the river network.

Design and decision rules (fixed before any score was computed):
docs/superpowers/specs/2026-11-18-connectivity-analysis-design.md.

Inputs are the files written by connectivity_prepare.py. Every candidate
location (the downstream end of a navigable river reach in the evaluation
region) is scored on three primary measures:

  M1  mean least-cost distance to the four exotic-material source points
      (lower is better connected)
  M2  land area within least-cost distance B (higher is better connected)
  M3  half the least-cost distance to the Gulf coast plus half the mean
      least-cost distance to six interior basins (lower is better connected)

and the percentile of each site and comparator among the candidates,
weighted by reach length, is recorded. The unmeasured inputs (land cost m,
navigability threshold Q, open-water cost w, budget B, source positions,
site positions) are drawn from the stipulated ranges of design section 7.
This is forward propagation of input ranges, not a posterior.

Usage:
  connectivity_analysis.py --timing     one reference draw, timings only
  connectivity_analysis.py              full run, writes results/connectivity/
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))

from poverty_point import connectivity as cn  # noqa: E402
import site_inputs  # noqa: E402

DATA = ROOT / "data" / "hydrography"
OUT = ROOT / "results" / "connectivity"
ALBERS = "EPSG:5070"

EVAL = (-98.0, 29.0, -80.0, 45.0)        # candidates: lon_min, lat_min, lon_max, lat_max
SOURCES = {                               # design section 3 [UNVERIFIED coordinates]
    "copper": (-88.3, 47.2),
    "galena": (-90.5, 38.0),
    "steatite": (-82.5, 35.0),
    "ouachita": (-93.5, 34.5),
}
COMPARATORS = {                           # design section 6
    "Ohio River mouth (Cairo)": (-89.18, 37.00),
    "Memphis": (-90.05, 35.15),
    "Arkansas River mouth": (-91.07, 33.78),
    "Yazoo River mouth (Vicksburg)": (-90.88, 32.35),
    "Natchez": (-91.40, 31.56),
    "Red River mouth": (-91.75, 31.02),
    "Baton Rouge": (-91.19, 30.45),
}
REFERENCE = {"m": 7.0, "q": 15.0, "w": 2.0, "B": 400.0}
RANGES = {"m": (3.0, 15.0), "q": (5.0, 50.0), "w": (1.0, 3.0), "B": (150.0, 900.0)}
SOURCE_SD_KM = 75.0
N_DRAWS = 400
SEED = 20261118
FIXED_GRID = {"m": (3.0, 7.0, 15.0), "q": (5.0, 15.0, 50.0), "B": (150.0, 400.0, 900.0)}

# name, lower_is_better
MEASURES = [
    ("M1_mean", True), ("M1_max", True), ("M2", False),
    ("M3", True), ("M3_mean7", True), ("M3_max", True),
    ("M1_mean_straight", True), ("M1_max_straight", True), ("M2_straight", False),
    ("M3_straight", True), ("M3_mean7_straight", True), ("M3_max_straight", True),
]
PRIMARY = ["M1_mean", "M2", "M3"]
PCT_PASS, P_PASS, MEDIAN_FAIL = 90.0, 0.85, 75.0
LOCALITY_MIN_BEATEN, SATURATION = 5, 0.25
# Exploratory flood-free restriction (design section 13): candidates in the
# mapped alluvial valley within D km of flood-free ground. The first value
# is the main one.
FLOODFREE_KM = (2.0, 1.0, 5.0)
# Exploratory test 2 (design section 14): cost to the farthest destination
# among persistent (flood-free) locations.
EA_MEASURE = "M3_max"
EA_CHECK_MEASURES = ("M1_max", "M3_mean7")
EA_TRUNK = ("Memphis", "Natchez", "Baton Rouge")
EA_NEIGHBORS = ("Lower Jackson", "Insley")
EA_NEIGHBOR_MARGIN = 2.0
FOCAL = "Poverty Point"

_INPUTS = None


def load_inputs():
    reaches = pd.read_csv(DATA / "connectivity_reaches.csv.gz")
    ff = pd.read_csv(DATA / "connectivity_floodfree.csv")
    reaches = reaches.merge(ff[["hyriv_id", "in_valley", "floodfree_km"]], on="hyriv_id", how="left",
                            validate="one_to_one")
    if reaches["in_valley"].isna().any():
        raise RuntimeError("connectivity_floodfree.csv does not cover every reach; rerun connectivity_prepare.py")
    land = pd.read_csv(DATA / "connectivity_land_grid.csv")
    meta = json.loads((DATA / "basin_outlets.json").read_text())
    poly = shapely.from_wkb((DATA / "connectivity_land.wkb").read_bytes())
    shapely.prepare(poly)
    parts = shapely.get_parts(poly)
    mainland = parts[int(np.argmax(shapely.area(parts)))]   # excludes islands
    shapely.prepare(mainland)
    tr = Transformer.from_crs("EPSG:4326", ALBERS, always_xy=True)
    rx, ry = tr.transform(reaches["lon"].to_numpy(), reaches["lat"].to_numpy())
    lx, ly = tr.transform(land["lon"].to_numpy(), land["lat"].to_numpy())
    names = site_inputs.site_order()
    coords = np.array(site_inputs.coordinates(names), dtype=float)
    sites_csv = pd.read_csv(ROOT / "data" / "sites" / "late_archaic_sites.csv").set_index("name")
    precision = sites_csv.loc[names, "coord_precision_km"].to_numpy(dtype=float)
    return {
        "reaches": reaches, "reach_xy": np.column_stack([rx, ry]),
        "land": land, "land_xy": np.column_stack([lx, ly]),
        "cell_area": float(meta["cell_area_km2"]), "meta": meta,
        "poly": poly, "mainland": mainland, "tr": tr,
        "site_names": names, "site_coords": coords, "site_precision": precision,
    }


SCENARIOS = ("arkansas_control", "arkansas_stage2_added", "arkansas_stage2_replaced")
LINK_SINUOSITY = 1.3
ARKANSAS_CODE = 5


def apply_scenario(inp, name):
    """Modify the reach table for a Stage 2 Arkansas River scenario (design
    section 9). Returns the modified inputs."""
    if name not in SCENARIOS:
        raise ValueError(f"unknown scenario {name}")
    spec = json.loads((DATA / "arkansas_stage2.json").read_text())
    R = inp["reaches"].copy()
    # Modern discharge, kept apart from the discharge used for routing. The
    # persistent set of design sections 13 and 14 is defined on the modern
    # network, so a reach whose discharge a scenario raises must still meet
    # the navigability cutoff at its modern discharge to be a candidate
    # there (build audit 2026-11-19, F1).
    R["dis_modern"] = R["dis_av_cms"]
    link = spec["arkansas_link_reach"]
    if name != "arkansas_control":
        chain = pd.DataFrame(spec["bartholomew_chain"])
        new = chain[~chain["hyriv_id"].isin(R["hyriv_id"])].assign(lake=0, coast_km=999.0, basin=0)
        head = spec["bartholomew_head"]
        gap = float(cn.haversine_km(link["lon"], link["lat"], head["lon"], head["lat"]))
        # Two synthetic reaches join the Pine Bluff reach to the head of the
        # bayou: one at the Pine Bluff node, flowing into one that ends at
        # the head and has the length of the gap.
        syn = pd.DataFrame([
            dict(hyriv_id=99000001, next_down=99000002, length_km=0.01, dis_av_cms=link["dis_av_cms"],
                 lon=link["lon"], lat=link["lat"], lake=0, coast_km=999.0, basin=0),
            dict(hyriv_id=99000002, next_down=head["hyriv_id"], length_km=LINK_SINUOSITY * gap,
                 dis_av_cms=link["dis_av_cms"], lon=head["lon"], lat=head["lat"], lake=0, coast_km=999.0, basin=0),
        ])
        R = pd.concat([R, new, syn], ignore_index=True)
        # Reaches a scenario adds have no geological classification. They
        # are marked explicitly as outside the persistent set (design
        # section 14, checks) so that a missing flag never decides membership.
        added = R["hyriv_id"].isin(list(new["hyriv_id"]) + list(syn["hyriv_id"]))
        R.loc[added, "dis_modern"] = 0.0
        if "in_valley" in R.columns:
            R.loc[added, "in_valley"] = 0
            if R["in_valley"].isna().any():
                raise RuntimeError("a reach has no flood-free classification")
        R.loc[R["hyriv_id"].isin(chain["hyriv_id"]), "dis_av_cms"] = link["dis_av_cms"]
    if name == "arkansas_stage2_replaced":
        R = R[~R["hyriv_id"].isin(spec["modern_lower_arkansas"])].reset_index(drop=True)
    code = cn.upstream_basin_codes(R["hyriv_id"].to_numpy(), R["next_down"].to_numpy(),
                                   {int(link["hyriv_id"]): ARKANSAS_CODE})
    basin = R["basin"].to_numpy().copy()
    basin[basin == ARKANSAS_CODE] = 0
    basin[code == ARKANSAS_CODE] = ARKANSAS_CODE
    R["basin"] = basin
    rx, ry = inp["tr"].transform(R["lon"].to_numpy(), R["lat"].to_numpy())
    return dict(inp, reaches=R, reach_xy=np.column_stack([rx, ry]))


_SCENARIO = None


def _init(scenario=None):
    global _INPUTS, _SCENARIO
    _SCENARIO = scenario
    _INPUTS = load_inputs()
    if scenario:
        _INPUTS = apply_scenario(_INPUTS, scenario)


def point_names(inp):
    return list(inp["site_names"]) + list(COMPARATORS)


def displace(lon, lat, sd_km, rng):
    """Displace points by an isotropic bivariate normal with the given
    standard deviation in km (per axis)."""
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    sd = np.broadcast_to(np.asarray(sd_km, float), lon.shape)
    dx, dy = rng.normal(0, 1, lon.shape) * sd, rng.normal(0, 1, lon.shape) * sd
    km_per_deg = np.pi * cn.R_EARTH_KM / 180.0
    return lon + dx / (km_per_deg * np.cos(np.radians(lat))), lat + dy / km_per_deg


def draw_parameters(inp, n, seed):
    """Joint draws of the uncertain inputs (design section 7).

    A displaced source point must be on the mainland (the largest land
    polygon, so not in water and not on an island such as Isle Royale). A
    source that falls elsewhere is redrawn, from a second random stream so that every other input of
    every draw is unchanged by the redraws. Without this rule the copper
    point on the Keweenaw Peninsula falls in Lake Superior in most draws
    and can be cut off from the graph, which makes M1 infinite everywhere.
    """
    rng = np.random.default_rng(seed)
    rng_redraw = np.random.default_rng(seed + 1)
    n_redrawn = 0
    src = np.array(list(SOURCES.values()), dtype=float)
    out = []
    for k in range(n):
        p = {
            "m": float(np.exp(rng.uniform(*np.log(RANGES["m"])))),
            "q": float(np.exp(rng.uniform(*np.log(RANGES["q"])))),
            "w": float(rng.uniform(*RANGES["w"])),
            "B": float(np.exp(rng.uniform(*np.log(RANGES["B"])))),
        }
        slon, slat = displace(src[:, 0], src[:, 1], SOURCE_SD_KM, rng)
        for _ in range(1000):
            sx, sy = inp["tr"].transform(slon, slat)
            wet = ~np.asarray(shapely.contains_xy(inp["mainland"], sx, sy), dtype=bool)
            if not wet.any():
                break
            n_redrawn += int(wet.sum())
            rlon, rlat = displace(src[wet, 0], src[wet, 1], SOURCE_SD_KM, rng_redraw)
            slon, slat = slon.copy(), slat.copy()
            slon[wet], slat[wet] = rlon, rlat
        else:
            raise RuntimeError("a source point could not be placed on land")
        tlon, tlat = displace(inp["site_coords"][:, 0], inp["site_coords"][:, 1], inp["site_precision"], rng)
        p["sources"] = np.column_stack([slon, slat]).tolist()
        p["sites"] = np.column_stack([tlon, tlat]).tolist()
        p["label"] = f"draw_{k:04d}"
        out.append(p)
    return out


def fixed_parameters(inp, m, q, w, B, label):
    return {"m": m, "q": q, "w": w, "B": B, "label": label,
            "sources": [list(v) for v in SOURCES.values()],
            "sites": inp["site_coords"].tolist()}


def assemble(p, shrink_deg=0.0):
    """Select the reaches and land points for one set of inputs and build
    the graph. Special nodes are ordered sites, comparators, sources."""
    inp = _INPUTS
    R = inp["reaches"]
    lon0, lat0, lon1, lat1 = inp["meta"]["domain"]
    lon0, lat0, lon1, lat1 = lon0 + shrink_deg, lat0 + shrink_deg, lon1 - shrink_deg, lat1 - shrink_deg
    rlon, rlat = R["lon"].to_numpy(), R["lat"].to_numpy()
    keep = (R["dis_av_cms"].to_numpy() >= p["q"]) & (rlon >= lon0) & (rlon <= lon1) & (rlat >= lat0) & (rlat <= lat1)
    r = R.loc[keep]
    rlon, rlat = rlon[keep], rlat[keep]
    L = inp["land"]
    llon, llat = L["lon"].to_numpy(), L["lat"].to_numpy()
    lkeep = (llon >= lon0) & (llon <= lon1) & (llat >= lat0) & (llat <= lat1)
    llon, llat = llon[lkeep], llat[lkeep]

    sites = np.asarray(p["sites"], float)
    comps = np.array(list(COMPARATORS.values()), float)
    srcs = np.asarray(p["sources"], float)
    special = np.vstack([sites, comps, srcs])
    sx, sy = inp["tr"].transform(special[:, 0], special[:, 1])
    poly = inp["poly"]

    g = cn.build_graph(
        reach_id=r["hyriv_id"].to_numpy(), next_down=r["next_down"].to_numpy(),
        length_km=r["length_km"].to_numpy(), reach_lon=rlon, reach_lat=rlat,
        reach_xy=inp["reach_xy"][keep], lake=r["lake"].to_numpy(), coast_km=r["coast_km"].to_numpy(),
        land_lon=llon, land_lat=llat, land_xy=inp["land_xy"][lkeep],
        special_lon=special[:, 0], special_lat=special[:, 1], special_xy=np.column_stack([sx, sy]),
        m=p["m"], w=p["w"], on_land=lambda x, y: shapely.contains_xy(poly, x, y))
    return {"g": g, "r": r, "rlon": rlon, "rlat": rlat, "llon": llon, "llat": llat,
            "special": special, "n_pts": len(sites) + len(comps), "srcs": srcs}


def extent_at_or_below(values, weights, sel, x):
    """Design section 14, rule 3: the length of selected candidates whose
    score is at or below x (a tie counts), and its share of the selected
    length. For a lower-is-better measure."""
    good = sel & (np.asarray(values) <= x)
    km = float(weights[good].sum())
    return km, km / float(weights[sel].sum())


def run_draw(p, shrink_deg=0.0, fields=False, timing=None):
    """Score all candidates and the named points for one set of inputs."""
    inp = _INPUTS
    t0 = time.time()
    a = assemble(p, shrink_deg)
    g, r, rlon, rlat, llon, llat = a["g"], a["r"], a["rlon"], a["rlat"], a["llon"], a["llat"]
    special, srcs = a["special"], a["srcs"]
    t1 = time.time()

    n_pts = a["n_pts"]
    pt_nodes = g.special_nodes[:n_pts]
    src_nodes = g.special_nodes[n_pts:]
    cand = np.flatnonzero((rlon >= EVAL[0]) & (rlon <= EVAL[2]) & (rlat >= EVAL[1]) & (rlat <= EVAL[3]))
    weights = r["length_km"].to_numpy()[cand]
    targets = np.concatenate([cand, pt_nodes])
    tlon = np.concatenate([rlon[cand], special[:n_pts, 0]])
    tlat = np.concatenate([rlat[cand], special[:n_pts, 1]])

    # M1
    d_src = cn.distances_from(g, src_nodes)[:, targets]
    # M3
    basin = r["basin"].to_numpy()
    sets = [np.flatnonzero(g.gulf_mouth)] + [np.flatnonzero(basin == k) for k in range(1, 7)]
    d_set = np.vstack([cn.distance_to_set(g, s)[targets] for s in sets])
    t2 = time.time()
    # M2
    m2 = cn.reach_area(g, g.land_nodes, targets, p["B"], inp["cell_area"])
    t3 = time.time()

    # Straight-line baselines
    sl_src = np.vstack([cn.haversine_km(tlon, tlat, s[0], s[1]) for s in srcs])
    sl_set = np.vstack([cn.straight_line_to_set(tlon, tlat, rlon[s], rlat[s]) for s in sets])
    sl_m2 = cn.straight_line_area(tlon, tlat, llon, llat, p["B"], inp["cell_area"])

    scores = {
        "M1_mean": d_src.mean(axis=0), "M1_max": d_src.max(axis=0), "M2": m2,
        "M3": cn.north_south_cost(d_set[0], d_set[1:]),
        "M3_mean7": d_set.mean(axis=0), "M3_max": d_set.max(axis=0),
        "M1_mean_straight": sl_src.mean(axis=0), "M1_max_straight": sl_src.max(axis=0),
        "M2_straight": sl_m2,
        "M3_straight": cn.north_south_cost(sl_set[0], sl_set[1:]),
        "M3_mean7_straight": sl_set.mean(axis=0), "M3_max_straight": sl_set.max(axis=0),
    }
    nc = len(cand)
    pct = np.zeros((n_pts, len(MEASURES)))
    tie = np.zeros((n_pts, len(MEASURES)))
    val = np.zeros((n_pts, len(MEASURES)))
    for j, (name, lower) in enumerate(MEASURES):
        v = scores[name]
        for i in range(n_pts):
            val[i, j] = v[nc + i]
            pct[i, j], tie[i, j] = cn.weighted_midpoint_percentile(v[:nc], weights, v[nc + i], lower)
    # Exploratory: the same scores ranked among flood-free candidates only.
    # Reaches a scenario adds have no flag and are not restricted candidates.
    n_d = len(FLOODFREE_KM)
    pct_ff = np.full((n_d, n_pts, len(MEASURES)), np.nan)
    tie_ff = np.full((n_d, n_pts, len(MEASURES)), np.nan)
    n_ff, len_ff = np.zeros(n_d, int), np.zeros(n_d)
    ext_km, ext_share = np.nan, np.nan       # design section 14, rule 3
    f_idx = point_names(inp).index(FOCAL)
    if "floodfree_km" in r.columns:
        in_valley = r["in_valley"].to_numpy(dtype=float)[cand] == 1
        if "dis_modern" in r.columns:
            in_valley &= r["dis_modern"].to_numpy(dtype=float)[cand] >= p["q"]
        ff_km = r["floodfree_km"].to_numpy(dtype=float)[cand]
        for k, dist in enumerate(FLOODFREE_KM):
            sel = in_valley & (ff_km <= dist)
            n_ff[k], len_ff[k] = int(sel.sum()), float(weights[sel].sum())
            if n_ff[k] == 0:
                continue
            if k == 0:
                v = scores[EA_MEASURE]
                ext_km, ext_share = extent_at_or_below(v[:nc], weights, sel, v[nc + f_idx])
            for j, (name, lower) in enumerate(MEASURES):
                v = scores[name]
                for i in range(n_pts):
                    pct_ff[k, i, j], tie_ff[k, i, j] = cn.weighted_midpoint_percentile(
                        v[:nc][sel], weights[sel], v[nc + i], lower)
    out = {
        "pct_ff": pct_ff, "tie_ff": tie_ff, "n_ff": n_ff, "len_ff": len_ff,
        "ext_km": ext_km, "ext_share": ext_share,
        "label": p["label"], "m": p["m"], "q": p["q"], "w": p["w"], "B": p["B"],
        "n_candidates": int(nc), "candidate_length_km": float(weights.sum()),
        "n_unreachable": int(np.sum(~np.isfinite(scores["M1_mean"][:nc]))),
        "n_gulf_mouths": int(len(sets[0])), "n_nodes": int(g.matrix.shape[0]),
        "edges": g.n_edges, "pct": pct, "tie": tie, "val": val,
    }
    if timing is not None:
        timing.update(graph=t1 - t0, m1_m3=t2 - t1, m2=t3 - t2, rest=time.time() - t3,
                      n_land_sources=int(g.n_land))
    if fields:
        f = {"lon": rlon[cand], "lat": rlat[cand], "weight": weights}
        if "floodfree_km" in r.columns:
            f["in_valley"] = r["in_valley"].to_numpy(dtype=float)[cand]
            f["floodfree_km"] = r["floodfree_km"].to_numpy(dtype=float)[cand]
        for name, lower in MEASURES:
            f[name] = scores[name][:nc]
        out["fields"] = f
    return out


def _run(args):
    p, shrink = args
    return run_draw(p, shrink_deg=shrink)


def summarize(results, names):
    """Apply the decision rules of design section 8 to a list of draws."""
    pct = np.stack([r["pct"] for r in results])      # draws x points x measures
    tie = np.stack([r["tie"] for r in results])
    val = np.stack([r["val"] for r in results])
    mi = {name: j for j, (name, _) in enumerate(MEASURES)}
    lower = dict(MEASURES)
    f = names.index(FOCAL)
    comp = [names.index(c) for c in COMPARATORS]
    n = len(results)
    out = {"n_draws": n, "measures": {}, "points": {}}
    met_both = 0
    for name, _ in MEASURES:
        j = mi[name]
        x = pct[:, f, j]
        v_f = val[:, f, j][:, None]
        v_c = val[:, comp, j]
        beaten = (v_c > v_f).sum(axis=1) if lower[name] else (v_c < v_f).sum(axis=1)
        # A draw in which more than SATURATION of candidate length ties with
        # the focal location cannot count toward the pass share (author
        # decision 2026-11-18). The median is over all draws.
        sat = tie[:, f, j] > SATURATION
        p90 = float(np.mean((x >= PCT_PASS) & ~sat))
        med = float(np.median(x))
        saturated = float(np.mean(sat))
        if p90 >= P_PASS:
            pc = "met"
        elif med < MEDIAN_FAIL:
            pc = "failed"
        else:
            pc = "inconclusive"
        loc_share = float(np.mean(beaten >= LOCALITY_MIN_BEATEN))
        lc = "met" if loc_share >= P_PASS else "not met"
        out["measures"][name] = {
            "focal_percentile_median": med,
            "focal_percentile_5": float(np.quantile(x, 0.05)),
            "focal_percentile_95": float(np.quantile(x, 0.95)),
            "share_draws_percentile_ge_90_unsaturated": p90,
            "share_draws_percentile_ge_90_any": float(np.mean(x >= PCT_PASS)),
            "monte_carlo_se": float(np.sqrt(max(p90 * (1 - p90), 1e-12) / n)),
            "share_draws_saturated": saturated,
            "percentile_criterion": pc,
            "comparators_beaten_median": float(np.median(beaten)),
            "share_draws_beating_5_of_7": loc_share,
            "locality_criterion": lc,
            "comparators_beaten_share": {c: float(np.mean((v_c[:, k] > v_f[:, 0]) if lower[name] else (v_c[:, k] < v_f[:, 0])))
                                         for k, c in enumerate(COMPARATORS)},
        }
        if name in PRIMARY and pc == "met" and lc == "met":
            met_both += 1
    for i, nm in enumerate(names):
        out["points"][nm] = {name: {"median": float(np.median(pct[:, i, mi[name]])),
                                    "p5": float(np.quantile(pct[:, i, mi[name]], 0.05)),
                                    "p95": float(np.quantile(pct[:, i, mi[name]], 0.95))}
                             for name, _ in MEASURES}
    out["primary_measures_meeting_both_criteria"] = met_both
    out["connectivity_distinguishes_location"] = bool(met_both >= 2)
    return out


def summarize_floodfree(results, names):
    """Exploratory summary (design section 13): percentiles among candidates
    in the mapped valley within D km of flood-free ground. Only the
    percentile criterion of section 8 is applied."""
    pct = np.stack([r["pct_ff"] for r in results])   # draws x D x points x measures
    tie = np.stack([r["tie_ff"] for r in results])
    n_ff = np.stack([r["n_ff"] for r in results])
    len_ff = np.stack([r["len_ff"] for r in results])
    mi = {name: j for j, (name, _) in enumerate(MEASURES)}
    f = names.index(FOCAL)
    out = {"status": "exploratory; designed after the primary result was known",
           "distances_km": list(FLOODFREE_KM), "main_distance_km": FLOODFREE_KM[0], "by_distance": {}}
    for k, dist in enumerate(FLOODFREE_KM):
        block = {"n_candidates_min": int(n_ff[:, k].min()), "n_candidates_median": float(np.median(n_ff[:, k])),
                 "n_candidates_max": int(n_ff[:, k].max()),
                 "candidate_length_km_min": float(len_ff[:, k].min()),
                 "candidate_length_km_median": float(np.median(len_ff[:, k])),
                 "candidate_length_km_max": float(len_ff[:, k].max()),
                 "measures": {}, "points": {}}
        for name in PRIMARY:
            j = mi[name]
            x = pct[:, k, f, j]
            sat = tie[:, k, f, j] > SATURATION
            p90 = float(np.mean((x >= PCT_PASS) & ~sat))
            med = float(np.median(x))
            pc = "met" if p90 >= P_PASS else ("failed" if med < MEDIAN_FAIL else "inconclusive")
            block["measures"][name] = {
                "focal_percentile_median": med, "focal_percentile_5": float(np.quantile(x, 0.05)),
                "focal_percentile_95": float(np.quantile(x, 0.95)),
                "share_draws_percentile_ge_90_unsaturated": p90,
                "share_draws_saturated": float(np.mean(sat)), "percentile_criterion": pc}
        for i, nm in enumerate(names):
            block["points"][nm] = {name: {"median": float(np.median(pct[:, k, i, mi[name]])),
                                          "p5": float(np.quantile(pct[:, k, i, mi[name]], 0.05)),
                                          "p95": float(np.quantile(pct[:, k, i, mi[name]], 0.95))}
                                   for name in PRIMARY}
        out["by_distance"][f"{dist:g}"] = block
    return out


def percentile_outcome(pct, tie):
    """Design section 14, rule 1, for one measure at one restriction
    distance. The pass share is over all draws; a saturated draw cannot
    pass. Outcomes in order of precedence."""
    pct, tie = np.asarray(pct, float), np.asarray(tie, float)
    sat = tie > SATURATION
    share = float(np.mean((pct >= PCT_PASS) & ~sat))
    med = float(np.median(pct))
    sat_share = float(np.mean(sat))
    if sat_share > SATURATION:
        outcome = "cannot discriminate"
    elif share >= P_PASS:
        outcome = "met"
    elif med < MEDIAN_FAIL:
        outcome = "failed"
    else:
        outcome = "inconclusive"
    return {"outcome": outcome, "pass_share": share, "median": med,
            "p5": float(np.quantile(pct, 0.05)), "p95": float(np.quantile(pct, 0.95)),
            "share_draws_saturated": sat_share,
            "monte_carlo_se": float(np.sqrt(max(share * (1 - share), 1e-12) / len(pct)))}


def equal_access_conclusion(c1_main, c2, c1_sensitivity):
    """Design section 14, rule 4: the first row of the table that applies."""
    if c1_main == "cannot discriminate":
        return "cannot discriminate"
    if c1_main == "failed":
        return "not supported"
    if c1_main == "inconclusive":
        return "inconclusive"
    if c1_main != "met":
        raise ValueError(c1_main)
    if c2 != "met":
        return "not supported: flood-free trunk locations do as well"
    if any(c == "failed" for c in c1_sensitivity):
        return "not supported: the result depends on the restriction distance"
    return "supported as an exploratory lead"


def summarize_equal_access(results, names):
    """Exploratory test 2 (design section 14)."""
    pct = np.stack([r["pct_ff"] for r in results])   # draws x D x points x measures
    tie = np.stack([r["tie_ff"] for r in results])
    val = np.stack([r["val"] for r in results])      # draws x points x measures
    n_ff = np.stack([r["n_ff"] for r in results])
    mi = {name: j for j, (name, _) in enumerate(MEASURES)}
    if dict(MEASURES)[EA_MEASURE] is not True:
        raise ValueError("the equal-access measure must be lower-is-better")
    j = mi[EA_MEASURE]
    f = names.index(FOCAL)
    c1 = {f"{d:g}": percentile_outcome(pct[:, k, f, j], tie[:, k, f, j]) for k, d in enumerate(FLOODFREE_KM)}
    main = f"{FLOODFREE_KM[0]:g}"
    # Rule 2: strictly lower than every flood-free trunk point; ties do not pass.
    v_f = val[:, f, j]
    v_t = val[:, [names.index(n) for n in EA_TRUNK], j]
    passes = (v_f[:, None] < v_t).all(axis=1)
    trunk_share = float(np.mean(passes))
    c2 = "met" if trunk_share >= P_PASS else "not met"
    # Rule 3
    ext_km = np.array([r["ext_km"] for r in results], float)
    ext_share = np.array([r["ext_share"] for r in results], float)
    q = lambda x: {"median": float(np.median(x)), "p5": float(np.quantile(x, 0.05)),
                   "p95": float(np.quantile(x, 0.95))}
    at_or_below = {nm: float(np.mean(val[:, i, j] <= v_f)) for i, nm in enumerate(names) if i != f}
    # Rule 5
    neighbors = {}
    for nm in EA_NEIGHBORS:
        if nm not in names:
            continue
        diff = pct[:, 0, f, j] - pct[:, 0, names.index(nm), j]
        m = float(np.median(diff))
        neighbors[nm] = {"median_paired_difference": m,
                         "not_distinguishable": bool(abs(m) <= EA_NEIGHBOR_MARGIN)}
    conclusion = equal_access_conclusion(c1[main]["outcome"], c2,
                                         [c1[f"{d:g}"]["outcome"] for d in FLOODFREE_KM[1:]])
    return {
        "status": "exploratory test 2; designed after two negative results (design section 14)",
        "measure": EA_MEASURE, "main_distance_km": FLOODFREE_KM[0],
        "percentile_criterion": c1,
        "trunk_criterion": {"points": list(EA_TRUNK), "share_draws_strictly_lower_than_all": trunk_share,
                            "share_lower_than_each": {n: float(np.mean(v_f < v_t[:, k]))
                                                      for k, n in enumerate(EA_TRUNK)},
                            "outcome": c2},
        "extent": {"km_at_or_below_focal": q(ext_km), "share_of_persistent_length": q(ext_share),
                   "named_points_share_draws_at_or_below_focal": at_or_below},
        "neighbors": neighbors,
        "locality_statement": bool(neighbors.get("Lower Jackson", {}).get("not_distinguishable", False)),
        "conclusion": conclusion,
        "checks": {m: percentile_outcome(pct[:, 0, f, mi[m]], tie[:, 0, f, mi[m]]) for m in EA_CHECK_MEASURES},
        "points_median_percentile": {nm: float(np.median(pct[:, 0, i, j])) for i, nm in enumerate(names)},
        "n_persistent_candidates": {f"{d:g}": {"min": int(n_ff[:, k].min()), "median": float(np.median(n_ff[:, k])),
                                               "max": int(n_ff[:, k].max())} for k, d in enumerate(FLOODFREE_KM)},
    }


def nearest_reach_setting(inp, names, coords, q):
    """For each named point, the flood-free flags of the nearest reach with
    discharge at least q: a check on which points stand beside flood-free
    ground."""
    R = inp["reaches"]
    R = R[R["dis_av_cms"] >= q]
    out = {}
    for nm, (lon, lat) in zip(names, coords):
        km = cn.haversine_km(R["lon"].to_numpy(), R["lat"].to_numpy(), lon, lat)
        i = int(np.argmin(km))
        row = R.iloc[i]
        ffk = float(row["floodfree_km"]) if np.isfinite(row["floodfree_km"]) else None
        out[nm] = {"nearest_reach": int(row["hyriv_id"]), "km_to_reach": float(km[i]),
                   "dis_av_cms": float(row["dis_av_cms"]), "in_valley": bool(row["in_valley"] == 1),
                   "floodfree_km": ffk,
                   "restricted_candidate_at_main_distance": bool(row["in_valley"] == 1 and ffk is not None
                                                                 and ffk <= FLOODFREE_KM[0])}
    return out


DOMAIN_TOLERANCE = 1.0


def domain_check(ref_row, shr_row, names):
    """Design section 4: with the routing domain reduced, no percentile of
    any site or comparator on any reported measure may move by more than
    DOMAIN_TOLERANCE points. If it does, the conclusion is withheld."""
    shift = {nm: {name: shr_row["percentile"][nm][name] - ref_row["percentile"][nm][name]
                  for name, _ in MEASURES} for nm in names}
    max_shift = max(abs(v) for d in shift.values() for v in d.values())
    return {"shrink_deg": 2.0, "percentile_shift": shift, "max_abs_shift": float(max_shift),
            "passes": bool(max_shift <= DOMAIN_TOLERANCE), "tolerance": DOMAIN_TOLERANCE}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timing", action="store_true", help="one reference draw; print timings only")
    ap.add_argument("--draws", type=int, default=N_DRAWS)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--scenario", choices=SCENARIOS, default=None,
                    help="Stage 2 Arkansas River scenario (design section 9)")
    args = ap.parse_args()

    global OUT
    if args.scenario:
        OUT = OUT / f"scenario_{args.scenario}"
    _init(args.scenario)
    inp = _INPUTS
    names = point_names(inp)
    ref = fixed_parameters(inp, **REFERENCE, label="reference")

    if args.timing:
        timing = {}
        r = run_draw(ref, timing=timing)
        print(json.dumps({"timing_s": timing, "n_nodes": r["n_nodes"], "n_candidates": r["n_candidates"],
                          "edges": r["edges"], "n_unreachable": r["n_unreachable"],
                          "n_gulf_mouths": r["n_gulf_mouths"]}, indent=1))
        return

    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    reference = run_draw(ref, fields=True)
    np.savez_compressed(OUT / "reference_fields.npz", **reference.pop("fields"))
    shrunk = run_draw(dict(ref, label="reference_domain_minus_2deg"), shrink_deg=2.0)

    fixed = [fixed_parameters(inp, m, q, REFERENCE["w"], B, f"fixed_m{m:g}_q{q:g}_B{B:g}")
             for m in FIXED_GRID["m"] for q in FIXED_GRID["q"] for B in FIXED_GRID["B"]]
    draws = draw_parameters(inp, args.draws, SEED)
    jobs = [(p, 0.0) for p in fixed + draws]
    with get_context("spawn").Pool(args.workers, initializer=_init, initargs=(args.scenario,)) as pool:
        res = pool.map(_run, jobs, chunksize=1)
    res_fixed, res_draws = res[:len(fixed)], res[len(fixed):]
    for r in [reference, shrunk] + res:
        if not np.isfinite(r["val"]).all():
            raise RuntimeError(f"non-finite score for a named point in {r['label']}; "
                               "a point is cut off from the graph")

    np.savez_compressed(
        OUT / "draws.npz",
        pct=np.stack([r["pct"] for r in res_draws]), tie=np.stack([r["tie"] for r in res_draws]),
        val=np.stack([r["val"] for r in res_draws]),
        pct_floodfree=np.stack([r["pct_ff"] for r in res_draws]),
        tie_floodfree=np.stack([r["tie_ff"] for r in res_draws]),
        n_floodfree=np.stack([r["n_ff"] for r in res_draws]),
        length_floodfree_km=np.stack([r["len_ff"] for r in res_draws]), floodfree_km=np.array(FLOODFREE_KM),
        extent_km=[r["ext_km"] for r in res_draws], extent_share=[r["ext_share"] for r in res_draws],
        m=[r["m"] for r in res_draws], q=[r["q"] for r in res_draws], w=[r["w"] for r in res_draws],
        B=[r["B"] for r in res_draws], n_candidates=[r["n_candidates"] for r in res_draws],
        candidate_length_km=[r["candidate_length_km"] for r in res_draws],
        sources=np.array([p["sources"] for p in draws]), sites=np.array([p["sites"] for p in draws]),
        points=np.array(names), measures=np.array([m for m, _ in MEASURES]))

    mi = {name: j for j, (name, _) in enumerate(MEASURES)}
    f = names.index(FOCAL)

    def row(r):
        return {"label": r["label"], "m": r["m"], "q": r["q"], "w": r["w"], "B": r["B"],
                "n_candidates": r["n_candidates"], "candidate_length_km": r["candidate_length_km"],
                "n_unreachable": r["n_unreachable"],
                "percentile": {nm: {name: float(r["pct"][i, mi[name]]) for name, _ in MEASURES}
                               for i, nm in enumerate(names)},
                "focal_tie_share": {name: float(r["tie"][f, mi[name]]) for name, _ in MEASURES}}

    ref_row, shr_row = row(reference), row(shrunk)
    check = domain_check(ref_row, shr_row, names)
    summ = summarize(res_draws, names)
    summ["conclusion_accepted"] = bool(check["passes"])
    if not check["passes"]:
        summ["connectivity_distinguishes_location"] = None
    summary = {
        "design": "docs/superpowers/specs/2026-11-18-connectivity-analysis-design.md",
        "scenario": args.scenario or "primary (modern network)",
        "seed": SEED, "ranges": RANGES, "source_sd_km": SOURCE_SD_KM, "evaluation_region": EVAL,
        "sources": SOURCES, "comparators": COMPARATORS, "focal": FOCAL,
        "rules": {"percentile_pass": PCT_PASS, "share_pass": P_PASS, "median_fail": MEDIAN_FAIL,
                  "locality_min_beaten": LOCALITY_MIN_BEATEN, "saturation": SATURATION,
                  "saturated_draws": "do not count toward the pass share",
                  "domain_check_failure": "conclusion withheld"},
        "site_provenance": site_inputs.provenance_block(),
        "summary": summ,
        "floodfree": dict(summarize_floodfree(res_draws, names),
                          reference={f"{d:g}": {nm: {name: float(reference["pct_ff"][k, i, mi[name]])
                                                     for name in PRIMARY} for i, nm in enumerate(names)}
                                     for k, d in enumerate(FLOODFREE_KM)},
                          nearest_reach_setting=nearest_reach_setting(
                              inp, names, list(inp["site_coords"]) + list(COMPARATORS.values()), REFERENCE["q"])),
        "equal_access": summarize_equal_access(res_draws, names),
        "reference": ref_row,
        "domain_check": check,
        "fixed_combinations": [row(r) for r in res_fixed],
        "runtime_s": time.time() - t0,
    }
    (OUT / "connectivity.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"wrote {OUT / 'connectivity.json'} in {summary['runtime_s']:.0f} s")


if __name__ == "__main__":
    main()
