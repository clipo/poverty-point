"""Least-cost connectivity of locations on a river-reach graph.

Design: docs/superpowers/specs/2026-11-18-connectivity-analysis-design.md.

The graph has one node at the downstream end of every river reach, one node
per land-grid point, and one node per special point (site, comparator, or
exotic-material source). All edges are undirected. Costs are in
river-kilometer equivalents: one kilometer along a river costs 1, one
kilometer of open water costs ``w``, and one kilometer overland costs ``m``.

Nothing in this module reads files. The script
``scripts/analysis/connectivity_analysis.py`` supplies the arrays.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import Delaunay, cKDTree

R_EARTH_KM = 6371.0088
COLOCATED_COST = 1e-6          # cost of the edge joining nodes at one point
MAX_OVERLAND_EDGE_KM = 150.0
SPECIAL_LINK_KM = 60.0
COAST_LINK_KM = 400.0
COAST_SINUOSITY = 1.3
COAST_MOUTH_KM = 10.0
GULF_LON = (-97.5, -82.0)


def haversine_km(lon1, lat1, lon2, lat2):
    """Great-circle distance in kilometers on a sphere of mean Earth radius."""
    lon1, lat1, lon2, lat2 = (np.radians(np.asarray(a, dtype=float)) for a in (lon1, lat1, lon2, lat2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * R_EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def unit_xyz(lon, lat):
    lon, lat = np.radians(np.asarray(lon, dtype=float)), np.radians(np.asarray(lat, dtype=float))
    return np.column_stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])


def arc_to_chord(km):
    """Chord length on the unit sphere for a great-circle distance in km."""
    return 2 * np.sin(np.minimum(np.asarray(km, dtype=float) / R_EARTH_KM, np.pi) / 2)


def chord_to_arc(chord):
    return 2 * R_EARTH_KM * np.arcsin(np.clip(np.asarray(chord, dtype=float) / 2, 0.0, 1.0))


def weighted_midpoint_percentile(cand_values, cand_weights, x, lower_is_better):
    """Percentile of score ``x`` among weighted candidates, 100 = best.

    The percentile is the weight share of candidates that ``x`` beats plus
    half the weight share that it ties. Returns (percentile, tie share).
    A candidate whose score is not finite (NaN or either infinity) is
    unreachable or undefined and is beaten by any finite ``x``. If ``x``
    itself is not finite the result is (0.0, 0.0).
    """
    v = np.asarray(cand_values, dtype=float)
    w = np.asarray(cand_weights, dtype=float)
    total = w.sum()
    if total <= 0:
        raise ValueError("candidate weights sum to zero")
    if not np.isfinite(x):
        return 0.0, 0.0
    bad = ~np.isfinite(v)
    if lower_is_better:
        beaten = w[bad | (v > x)].sum()
    else:
        beaten = w[bad | (v < x)].sum()
    tied = w[~bad & (v == x)].sum()
    return 100.0 * (beaten + 0.5 * tied) / total, tied / total


def delaunay_edges(xy):
    """Unique undirected edges (i < j) of the Delaunay triangulation of the
    points ``xy``. Fewer than three points, or points on one line, give the
    complete graph on the points."""
    xy = np.asarray(xy, dtype=float)
    n = len(xy)
    if n < 2:
        return np.empty((0, 2), dtype=np.int64)
    try:
        if n < 3:
            raise ValueError
        tri = Delaunay(xy)
        s = tri.simplices
        e = np.vstack([s[:, [0, 1]], s[:, [1, 2]], s[:, [0, 2]]])
    except Exception:
        i, j = np.triu_indices(n, k=1)
        e = np.column_stack([i, j])
    e = np.sort(e, axis=1)
    return np.unique(e, axis=0).astype(np.int64)


def upstream_basin_codes(ids, next_down, outlets):
    """Basin code of every reach: the code of the first outlet reach met by
    following ``next_down`` from the reach (the reach itself included), else
    0. ``outlets`` maps reach id to a positive code."""
    ids = np.asarray(ids)
    next_down = np.asarray(next_down)
    pos = {int(h): i for i, h in enumerate(ids)}
    code = np.full(len(ids), -1, dtype=int)
    for i in range(len(ids)):
        path = []
        j = i
        while True:
            if code[j] >= 0:
                c = code[j]
                break
            if int(ids[j]) in outlets:
                c = outlets[int(ids[j])]
                code[j] = c
                break
            path.append(j)
            nxt = pos.get(int(next_down[j]))
            if nxt is None or nxt in path:
                c = 0
                break
            j = nxt
        for j in path:
            code[j] = c
    return code


@dataclass
class Graph:
    matrix: csr_matrix          # symmetric cost matrix
    n_reach: int
    n_land: int
    n_special: int
    downstream: np.ndarray      # index of the downstream reach node, -1 if none
    gulf_mouth: np.ndarray      # boolean over reach nodes
    n_edges: dict

    @property
    def land_nodes(self):
        return np.arange(self.n_reach, self.n_reach + self.n_land)

    @property
    def special_nodes(self):
        return np.arange(self.n_reach + self.n_land, self.n_reach + self.n_land + self.n_special)


def build_graph(*, reach_id, next_down, length_km, reach_lon, reach_lat, reach_xy,
                lake, coast_km, land_lon, land_lat, land_xy,
                special_lon, special_lat, special_xy, m, w, on_land=None):
    """Assemble the cost graph. See the module docstring for the node order.

    reach_xy, land_xy, special_xy are planar coordinates in meters, used only
    to find neighbors. ``on_land(x, y)`` returns a boolean array and is used
    to drop overland edges whose midpoint is in water; None keeps all.
    """
    reach_id = np.asarray(reach_id)
    n_r, n_l, n_s = len(reach_id), len(land_lon), len(special_lon)
    n = n_r + n_l + n_s
    lon = np.concatenate([reach_lon, land_lon, special_lon]).astype(float)
    lat = np.concatenate([reach_lat, land_lat, special_lat]).astype(float)
    xy = np.vstack([np.asarray(reach_xy, float).reshape(-1, 2),
                    np.asarray(land_xy, float).reshape(-1, 2),
                    np.asarray(special_xy, float).reshape(-1, 2)])
    ei, ej, ec = [], [], []
    counts = {}

    def add(i, j, c, label):
        i, j, c = np.asarray(i, dtype=np.int64), np.asarray(j, dtype=np.int64), np.asarray(c, dtype=float)
        ei.append(i); ej.append(j); ec.append(c)
        counts[label] = counts.get(label, 0) + int(len(i))

    # River edges: the downstream end of reach i to the downstream end of the
    # reach it flows into is the length of that downstream reach.
    order = np.argsort(reach_id)
    loc = np.searchsorted(reach_id[order], next_down)
    loc = np.clip(loc, 0, max(n_r - 1, 0))
    found = (reach_id[order][loc] == next_down) if n_r else np.zeros(0, bool)
    downstream = np.where(found, order[loc], -1)
    has = downstream >= 0
    add(np.flatnonzero(has), downstream[has], np.asarray(length_km, float)[downstream[has]], "river")

    # Nodes at one point are joined at negligible cost, and one of them
    # represents the point in the triangulation.
    key = np.round(xy).astype(np.int64)
    _, rep_of, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inverse = np.asarray(inverse).ravel()
    rep = rep_of[inverse]
    dup = np.flatnonzero(rep != np.arange(n))
    add(dup, rep[dup], np.full(len(dup), COLOCATED_COST), "colocated")

    # Overland edges: Delaunay triangulation of all distinct points.
    e = delaunay_edges(xy[rep_of])
    if len(e):
        a, b = rep_of[e[:, 0]], rep_of[e[:, 1]]
        d = haversine_km(lon[a], lat[a], lon[b], lat[b])
        keep = d <= MAX_OVERLAND_EDGE_KM
        if on_land is not None:
            mid = (xy[a] + xy[b]) / 2
            keep &= np.asarray(on_land(mid[:, 0], mid[:, 1]), dtype=bool)
        add(a[keep], b[keep], m * d[keep], "overland")

    # Special points: also joined to every reach node within SPECIAL_LINK_KM
    # (great-circle), subject to the same land-midpoint test as other
    # overland edges. Neighbors are found on the sphere, not in the plane.
    if n_s and n_r:
        tree = cKDTree(unit_xyz(lon[:n_r], lat[:n_r]))
        radius = float(arc_to_chord(SPECIAL_LINK_KM)) * (1 + 1e-9)
        for k in range(n_s):
            node = n_r + n_l + k
            near = np.asarray(tree.query_ball_point(unit_xyz(lon[node], lat[node])[0], radius), dtype=np.int64)
            if len(near):
                d = haversine_km(lon[node], lat[node], lon[near], lat[near])
                ok = d <= SPECIAL_LINK_KM
                if on_land is not None:
                    mid = (xy[node] + xy[near]) / 2
                    ok &= np.asarray(on_land(mid[:, 0], mid[:, 1]), dtype=bool)
                add(np.full(ok.sum(), node), near[ok], m * d[ok], "special")

    # Great Lakes: triangulation among the reach nodes on each lake.
    lake = np.asarray(lake)
    for code in np.unique(lake[lake > 0]):
        nodes = np.flatnonzero(lake == code)
        uniq = np.unique(rep[nodes])
        e = delaunay_edges(xy[uniq])
        if len(e):
            a, b = uniq[e[:, 0]], uniq[e[:, 1]]
            add(a, b, w * haversine_km(lon[a], lat[a], lon[b], lat[b]), "lake")

    # Gulf coast: river mouths joined along the coast.
    # A mouth is a reach whose own NEXT_DOWN is 0. A reach whose downstream
    # reach was dropped by the discharge threshold is not a mouth.
    gulf = (np.asarray(next_down) == 0) & (np.asarray(coast_km, float) <= COAST_MOUTH_KM) \
        & (np.asarray(reach_lon) >= GULF_LON[0]) & (np.asarray(reach_lon) <= GULF_LON[1])
    g = np.flatnonzero(gulf)
    if len(g) > 1:
        i, j = np.triu_indices(len(g), k=1)
        d = haversine_km(lon[g[i]], lat[g[i]], lon[g[j]], lat[g[j]])
        ok = d < COAST_LINK_KM
        add(g[i][ok], g[j][ok], COAST_SINUOSITY * w * d[ok], "coast")

    i = np.concatenate(ei); j = np.concatenate(ej); c = np.concatenate(ec)
    lo, hi = np.minimum(i, j), np.maximum(i, j)
    ok = lo != hi
    lo, hi, c = lo[ok], hi[ok], c[ok]
    order = np.lexsort((c, hi, lo))            # cheapest first within a pair
    lo, hi, c = lo[order], hi[order], c[order]
    first = np.ones(len(lo), dtype=bool)
    first[1:] = (lo[1:] != lo[:-1]) | (hi[1:] != hi[:-1])
    lo, hi, c = lo[first], hi[first], c[first]
    mat = csr_matrix((np.concatenate([c, c]), (np.concatenate([lo, hi]), np.concatenate([hi, lo]))), shape=(n, n))
    return Graph(mat, n_r, n_l, n_s, downstream, gulf, counts)


def distances_from(graph, nodes):
    """Least-cost distance from each node in ``nodes`` to all nodes: (k, n)."""
    return dijkstra(graph.matrix, directed=False, indices=np.asarray(nodes, dtype=np.int64))


def distance_to_set(graph, nodes):
    """Least-cost distance from every node to the nearest node of a set."""
    nodes = np.asarray(nodes, dtype=np.int64)
    if len(nodes) == 0:
        return np.full(graph.matrix.shape[0], np.inf)
    return dijkstra(graph.matrix, directed=False, indices=nodes, min_only=True)


def north_south_cost(d_gulf, d_basins):
    """Primary north-south measure: half the distance to the Gulf coast plus
    half the mean distance to the interior basins. ``d_basins`` has one row
    per basin. The Gulf and the interior carry equal weight, so a location
    close to several interior basins and far from the Gulf does not score
    well."""
    return 0.5 * np.asarray(d_gulf, float) + 0.5 * np.asarray(d_basins, float).mean(axis=0)


def reach_area(graph, land_sources, targets, budget, cell_area, chunk=256):
    """Land area within ``budget`` of each target node: the number of land
    nodes in ``land_sources`` whose least-cost distance to the target is at
    most ``budget``, times ``cell_area``. Uses the symmetry of the graph."""
    targets = np.asarray(targets, dtype=np.int64)
    land_sources = np.asarray(land_sources, dtype=np.int64)
    count = np.zeros(len(targets), dtype=np.int64)
    for s in range(0, len(land_sources), chunk):
        d = dijkstra(graph.matrix, directed=False, indices=land_sources[s:s + chunk], limit=budget)
        count += (d[:, targets] <= budget).sum(axis=0)
    return count * float(cell_area)


def straight_line_to_set(lon, lat, set_lon, set_lat):
    """Great-circle distance from each point to the nearest point of a set."""
    if len(set_lon) == 0:
        return np.full(len(lon), np.inf)
    tree = cKDTree(unit_xyz(set_lon, set_lat))
    chord, _ = tree.query(unit_xyz(lon, lat))
    return chord_to_arc(chord)


def straight_line_area(lon, lat, land_lon, land_lat, budget, cell_area):
    """Land area within great-circle distance ``budget`` of each point."""
    tree = cKDTree(unit_xyz(land_lon, land_lat))
    n = tree.query_ball_point(unit_xyz(lon, lat), float(arc_to_chord(budget)), return_length=True)
    return np.asarray(n) * float(cell_area)
