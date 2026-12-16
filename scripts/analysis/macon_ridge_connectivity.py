"""Macon Ridge Test A, second stage (exploratory): habitat score with M3_max.

Design: docs/superpowers/specs/2026-11-19-macon-ridge-locality-design.md,
section 4, "Second stage", with build amendment 8.

For connectivity draw i (inputs read from results/connectivity/draws.npz),
the graph is assembled exactly as in connectivity_analysis.py. Distances
from the seven target sets (Gulf mouths and six basins) are computed by
multi-source Dijkstra. A population point within 2 km of a reach with mean
discharge >= q is attached by overland edges to every reach node within 60 km
whose edge midpoint is on land, at cost m * great-circle distance. Its M3_max
is the largest of its seven distances (connectivity_analysis.py:340).

Amendment 8 check: the same attachment applied to Poverty Point and Lower
Jackson is compared with their graph values of M3_max saved in draws.npz.

Output: results/macon_ridge/cache/test_a_connectivity.npz (M3_max per draw
and point, eligibility, graph M3_max of the named sites) and a summary in
results/macon_ridge/test_a_connectivity.json. The combination with Test A
(draw i with connectivity draw i) is made in macon_ridge_location.py.

Run: .venv/bin/python scripts/analysis/macon_ridge_connectivity.py [--workers 8]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import shapely
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
sys.path.insert(0, str(ROOT))
import connectivity_analysis as ca  # noqa: E402
import macon_ridge_prepare as prep  # noqa: E402
from src.poverty_point import connectivity as cn  # noqa: E402

CACHE = ROOT / "results/macon_ridge/cache/test_a_inputs.npz"
DRAWS = ROOT / "results/connectivity/draws.npz"
OUT = ROOT / "results/macon_ridge"
NEAR_KM = 2.0
ATTACH_KM = 60.0
CHECK_SITES = ("Poverty Point", "Lower Jackson")
CHECK_RTOL = 1e-9          # attachment must reproduce the graph's M3_max (build audit F4)

_P = None


def _init():
    global _P
    ca._init()
    z = np.load(CACHE, allow_pickle=True)
    npop = z["px"].size
    # Largest discharge of any reach within 2 km of each population point,
    # from the E3 Pareto table (the largest discharge within a distance is
    # always on the front).
    m = (z["e3_dist"] <= NEAR_KM * 1000) & (z["e3_pt"] < npop)
    maxdis = np.zeros(npop)
    np.maximum.at(maxdis, z["e3_pt"][m], z["e3_dis"][m])
    _P = {"px": z["px"], "py": z["py"], "plon": z["plon"], "plat": z["plat"], "maxdis2": maxdis}


def unreachable_counts(m3, elig):
    """Per draw: eligible points with infinite M3_max (cut off from a target
    set). Ineligible points are NaN and never counted."""
    return (np.asarray(elig, bool) & np.isposinf(m3)).sum(axis=1)


def attach_cost(qx, qy, qlon, qlat, rxy, rlon, rlat, D, m, poly):
    """Seven distances for query points attached to reach nodes within 60 km."""
    tree = cKDTree(rxy)
    nb = tree.query_ball_point(np.column_stack([qx, qy]), r=ATTACH_KM * 1000 * 1.01)
    pi = np.repeat(np.arange(len(qx)), [len(v) for v in nb])
    ni = np.concatenate([np.asarray(v, int) for v in nb]) if len(pi) else np.zeros(0, int)
    geo = cn.haversine_km(qlon[pi], qlat[pi], rlon[ni], rlat[ni])
    mx, my = (qx[pi] + rxy[ni, 0]) / 2, (qy[pi] + rxy[ni, 1]) / 2
    ok = (geo <= ATTACH_KM) & np.asarray(shapely.contains_xy(poly, mx, my), bool)
    pi, ni, geo = pi[ok], ni[ok], geo[ok]
    out = np.full((D.shape[0], len(qx)), np.inf)
    for k in range(D.shape[0]):
        np.minimum.at(out[k], pi, m * geo + D[k, ni])
    return out


def run(i):
    z = np.load(DRAWS, allow_pickle=True)
    inp = ca._INPUTS
    p = {"m": float(z["m"][i]), "q": float(z["q"][i]), "w": float(z["w"][i]), "B": float(z["B"][i]),
         "sources": z["sources"][i].tolist(), "sites": z["sites"][i].tolist(), "label": f"draw_{i:04d}"}
    a = ca.assemble(p)
    g, r = a["g"], a["r"]
    n_r = len(r)
    basin = r["basin"].to_numpy()
    sets = [np.flatnonzero(g.gulf_mouth)] + [np.flatnonzero(basin == k) for k in range(1, 7)]
    D = np.vstack([cn.distance_to_set(g, s)[:n_r] for s in sets])
    # assemble() filters reaches by discharge and routing domain; its reach
    # table keeps the original index, which aligns with reach_xy.
    keep = r.index.to_numpy()
    rxy = inp["reach_xy"][keep]
    rlon, rlat = a["rlon"], a["rlat"]
    poly = inp["poly"]

    P = _P
    elig = P["maxdis2"] >= p["q"]
    cost = attach_cost(P["px"][elig], P["py"][elig], P["plon"][elig], P["plat"][elig],
                       rxy, rlon, rlat, D, p["m"], poly)
    # NaN: not eligible (no reach with DIS >= q within 2 km). inf: eligible but
    # cut off from at least one target set (build audit F4 keeps the two apart).
    m3max = np.full(P["px"].size, np.nan)
    m3max[elig] = cost.max(axis=0)

    # Amendment 8 check on the named sites (their displaced draw coordinates).
    names = list(z["points"])
    sites = np.asarray(p["sites"])
    chk = {}
    for s in CHECK_SITES:
        j = names.index(s)
        slon, slat = sites[j]
        sx, sy = inp["tr"].transform([slon], [slat])
        c = attach_cost(np.asarray(sx), np.asarray(sy), np.array([slon]), np.array([slat]),
                        rxy, rlon, rlat, D, p["m"], poly)
        graph_val = float(z["val"][i, j, list(z["measures"]).index("M3_max")])   # draws x points x measures
        chk[s] = (float(c.max()), graph_val)
    return i, m3max, elig, chk


def site_reach_eligibility(z, n):
    """Reach rule for the named sites at their coordinates in each
    connectivity draw (the displaced coordinates that produce the draw's
    M3_max; author decision 2026-11-19, repair check F2): eligible if a
    HydroRIVERS reach with DIS_AV_CMS >= q of the draw lies within 2 km. This
    is the rule applied to grid points through the E3 table (the largest
    discharge within a distance is always on its Pareto front)."""
    import pyogrio
    from pyproj import Transformer
    df = pyogrio.read_dataframe(prep.RIVERS, bbox=(-96.0, 28.5, -86.0, 39.0), columns=["DIS_AV_CMS"])
    df = df[df.DIS_AV_CMS >= prep.DIS_MIN].to_crs(prep.ALBERS)
    lines = df.geometry.to_numpy()
    dis = df.DIS_AV_CMS.to_numpy()
    tree = shapely.STRtree(lines)
    tr = Transformer.from_crs("EPSG:4326", prep.ALBERS, always_xy=True)
    sites = z["sites"][:n]                               # draws x sites x (lon, lat)
    out = np.zeros((n, len(z["points"])), bool)          # non-site points stay False
    for i in range(n):
        x, y = tr.transform(sites[i, :, 0], sites[i, :, 1])
        pi, li = tree.query(shapely.points(x, y), predicate="dwithin", distance=NEAR_KM * 1000)
        maxdis = np.zeros(sites.shape[1])
        np.maximum.at(maxdis, pi, dis[li])
        out[i, :sites.shape[1]] = maxdis >= float(z["q"][i])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--draws", type=int, default=None)
    args = ap.parse_args()
    z = np.load(DRAWS, allow_pickle=True)
    n = len(z["m"]) if args.draws is None else args.draws
    t0 = time.time()
    with get_context("spawn").Pool(args.workers, initializer=_init) as pool:
        res = pool.map(run, range(n), chunksize=1)
    res.sort(key=lambda t: t[0])
    m3 = np.stack([t[1] for t in res])
    elig = np.stack([t[2] for t in res])
    chk = {s: np.array([t[3][s] for t in res]) for s in CHECK_SITES}
    rel = {s: (np.abs(v[:, 0] - v[:, 1]) / v[:, 1]) for s, v in chk.items()}
    worst = max(float(v.max()) for v in rel.values())
    if worst > CHECK_RTOL:
        raise SystemExit(f"attachment does not reproduce the graph M3_max (max relative difference {worst:.3g})")
    names = list(z["points"])
    j_m3 = list(z["measures"]).index("M3_max")
    site_m3 = z["val"][:n, :, j_m3]                    # graph values for every named point
    site_elig = site_reach_eligibility(z, n)
    if np.isnan(m3[elig]).any():
        raise SystemExit("an eligible point has no M3_max value (NaN)")
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "cache" / "test_a_connectivity.npz", m3max=m3, eligible=elig,
                        site_eligible=site_elig,
                        site_m3max=site_m3, site_names=np.array(names),
                        **{f"check_{s.replace(' ', '_')}": v for s, v in chk.items()})
    summary = {
        "generated_by": "scripts/analysis/macon_ridge_connectivity.py",
        "n_draws": int(n),
        "eligible_points_per_draw": {"min": int(elig.sum(axis=1).min()),
                                     "median": float(np.median(elig.sum(axis=1))),
                                     "max": int(elig.sum(axis=1).max())},
        # np.nan_to_num would turn inf into a finite number; count inf directly
        # under the eligibility mask (repair check F6).
        "eligible_but_unreachable_points_max_per_draw": int(unreachable_counts(m3, elig).max()),
        "named_sites_share_of_draws_meeting_reach_rule": {
            str(names[j]): float(site_elig[:, j].mean()) for j in range(z["sites"].shape[1])},
        "attachment_check_rtol": CHECK_RTOL,
        "amendment_8_check_relative_difference": {s: {"median": float(np.median(v)), "max": float(v.max()),
                                                      "share_attach_higher": float(np.mean(chk[s][:, 0] > chk[s][:, 1] + 1e-6))}
                                                  for s, v in rel.items()},
        "seconds": time.time() - t0,
    }
    (OUT / "test_a_connectivity.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
