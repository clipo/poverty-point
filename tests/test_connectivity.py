"""Tests of the connectivity graph and measures on synthetic networks with
known answers. Each test named after an audit finding checks the repair of
that finding (docs/audits/codex_audit_2026-11-18_spec_ledger.md)."""
import numpy as np
import pytest

from src.poverty_point import connectivity as cn

KM_PER_DEG = np.pi * cn.R_EARTH_KM / 180.0


def planar(lon, lat):
    """Planar meters for small synthetic networks near the equator."""
    return np.column_stack([np.asarray(lon, float) * KM_PER_DEG * 1000.0,
                            np.asarray(lat, float) * KM_PER_DEG * 1000.0])


def make(reach, special=(), land=(), m=10.0, w=2.0, lake=None, coast=None):
    """reach: list of (id, next_down, length_km, lon, lat)."""
    rid = np.array([r[0] for r in reach])
    nd = np.array([r[1] for r in reach])
    ln = np.array([r[2] for r in reach], float)
    rlon = np.array([r[3] for r in reach], float)
    rlat = np.array([r[4] for r in reach], float)
    sp = np.array(special, float).reshape(-1, 2)
    la = np.array(land, float).reshape(-1, 2)
    return cn.build_graph(
        reach_id=rid, next_down=nd, length_km=ln, reach_lon=rlon, reach_lat=rlat,
        reach_xy=planar(rlon, rlat),
        lake=np.zeros(len(rid), int) if lake is None else np.array(lake),
        coast_km=np.full(len(rid), 999.0) if coast is None else np.array(coast, float),
        land_lon=la[:, 0], land_lat=la[:, 1], land_xy=planar(la[:, 0], la[:, 1]),
        special_lon=sp[:, 0], special_lat=sp[:, 1], special_xy=planar(sp[:, 0], sp[:, 1]),
        m=m, w=w)


def test_haversine_one_degree_of_latitude():
    assert cn.haversine_km(0, 0, 0, 1) == pytest.approx(KM_PER_DEG, rel=1e-9)
    assert cn.haversine_km(10, 20, 10, 20) == 0.0


def test_chord_arc_round_trip():
    for km in (1.0, 400.0, 2500.0):
        assert cn.chord_to_arc(cn.arc_to_chord(km)) == pytest.approx(km, rel=1e-9)


def test_river_edge_cost_is_downstream_reach_length():
    # A chain 1 -> 2 -> 3 (mouth). The downstream end of reach 1 is the
    # upstream end of reach 2, so it is length(2) from the end of reach 2.
    g = make([(1, 2, 5.0, 0.0, 0.0), (2, 3, 7.0, 0.5, 0.0), (3, 0, 11.0, 1.0, 0.0)], m=1000.0)
    d = cn.distances_from(g, [0])[0]
    assert d[1] == pytest.approx(7.0)
    assert d[2] == pytest.approx(18.0)


def test_graph_is_symmetric():
    g = make([(1, 2, 5.0, 0.0, 0.0), (2, 3, 7.0, 0.5, 0.0), (3, 0, 11.0, 1.0, 0.0),
              (4, 3, 4.0, 0.9, 0.3)], special=[(0.4, 0.2)])
    assert abs(g.matrix - g.matrix.T).max() == 0
    d = cn.distances_from(g, np.arange(g.matrix.shape[0]))
    assert np.allclose(d, d.T)


def test_colocated_tributary_ends_are_joined():
    # Reaches 1 and 2 both end at the confluence and flow into reach 3.
    g = make([(1, 3, 5.0, 0.0, 0.0), (2, 3, 6.0, 0.0, 0.0), (3, 0, 9.0, 0.5, 0.0)], m=1000.0)
    d = cn.distances_from(g, [0])[0]
    assert d[1] < 1e-3
    assert d[2] == pytest.approx(9.0, abs=1e-3)


def test_cheapest_entry_is_not_forced_through_nearest_node_F3():
    # A long trunk 1 -> 2 -> 3 and a separate headwater stream 9 whose end is
    # the node nearest the site but which drains away from the target.
    trunk = [(1, 2, 1.0, 0.00, 0.0), (2, 3, 100.0 * 1.0, 0.00, -0.9), (3, 0, 1.0, 0.00, -0.91)]
    far = [(9, 0, 1.0, 0.30, 0.02)]
    site = (0.28, 0.02)            # about 2 km from reach 9, about 31 km from reach 1
    g = make(trunk + far, special=[site], m=3.0)
    d = cn.distances_from(g, [g.special_nodes[0]])[0]
    walk_to_trunk = 3.0 * cn.haversine_km(site[0], site[1], 0.0, 0.0)
    assert d[0] == pytest.approx(walk_to_trunk, rel=1e-6)
    # Routing through the nearest node (reach 9) would cost more.
    via_nearest = 3.0 * (cn.haversine_km(site[0], site[1], 0.30, 0.02) + cn.haversine_km(0.30, 0.02, 0.0, 0.0))
    assert d[0] < via_nearest


def test_overland_edge_dropped_when_midpoint_in_water():
    reach = [(1, 0, 1.0, 0.0, 0.0), (2, 0, 1.0, 0.5, 0.0), (3, 0, 1.0, 0.25, 0.4)]
    rid = np.array([1, 2, 3]); z = np.zeros(3, int)
    lon = np.array([0.0, 0.5, 0.25]); lat = np.array([0.0, 0.0, 0.4])
    kw = dict(reach_id=rid, next_down=z, length_km=np.ones(3), reach_lon=lon, reach_lat=lat,
              reach_xy=planar(lon, lat), lake=z, coast_km=np.full(3, 999.0),
              land_lon=[], land_lat=[], land_xy=np.empty((0, 2)),
              special_lon=[], special_lat=[], special_xy=np.empty((0, 2)), m=2.0, w=1.0)
    full = cn.build_graph(**kw)
    # Water lies between nodes 0 and 1 (y below 5 km).
    cut = cn.build_graph(**kw, on_land=lambda x, y: y > 5000.0)
    assert full.n_edges["overland"] == 3 and cut.n_edges["overland"] == 2
    direct = 2.0 * cn.haversine_km(0, 0, 0.5, 0)
    assert cn.distances_from(full, [0])[0][1] == pytest.approx(direct)
    assert cn.distances_from(cut, [0])[0][1] > direct


def test_lake_and_coast_edges_use_open_water_cost():
    reach = [(1, 0, 1.0, 0.0, 0.0), (2, 0, 1.0, 1.0, 0.0), (3, 0, 1.0, 0.5, 0.8)]
    g = make(reach, m=50.0, w=2.0, lake=[1, 1, 1])
    d = cn.distances_from(g, [0])[0]
    assert d[1] == pytest.approx(2.0 * cn.haversine_km(0, 0, 1, 0))
    # Gulf mouths: terminal reaches within 10 km of the coast in the Gulf
    # longitude range are joined at 1.3 * w per km.
    rid = np.array([1, 2]); z = np.zeros(2, int)
    lon = np.array([-90.0, -89.0]); lat = np.array([29.0, 29.0])
    tr = np.column_stack([lon * 1e5, lat * 1e5])
    gg = cn.build_graph(reach_id=rid, next_down=z, length_km=np.ones(2), reach_lon=lon, reach_lat=lat,
                        reach_xy=tr, lake=z, coast_km=np.array([1.0, 2.0]),
                        land_lon=[], land_lat=[], land_xy=np.empty((0, 2)),
                        special_lon=[], special_lat=[], special_xy=np.empty((0, 2)), m=50.0, w=2.0)
    assert gg.gulf_mouth.all()
    assert cn.distances_from(gg, [0])[0][1] == pytest.approx(1.3 * 2.0 * cn.haversine_km(-90, 29, -89, 29))


def test_upstream_basin_codes():
    # 1 -> 2 -> 5 ; 3 -> 4 -> 5 ; 5 -> 0. Outlets: 2 (code 1), 4 (code 2).
    ids = np.array([1, 2, 3, 4, 5])
    nd = np.array([2, 5, 4, 5, 0])
    code = cn.upstream_basin_codes(ids, nd, {2: 1, 4: 2})
    assert code.tolist() == [1, 1, 2, 2, 0]


def _y_network():
    """A north-south trunk with the 'Gulf' at the south end and two
    'interior basins' at the north end. Node order follows the list."""
    reach = []
    # trunk reaches 1..10 flowing south, each 50 km; ends at lat 4.5 .. 0
    for k in range(1, 11):
        reach.append((k, k + 1 if k < 10 else 0, 50.0, 0.0, 5.0 - 0.5 * k))
    # basin A (ids 101, 102) and basin B (ids 201, 202) enter reach 1
    # (their downstream ends are the one confluence point at the head of reach 1)
    reach += [(101, 1, 50.0, 0.0, 5.0), (102, 101, 50.0, -0.4, 5.5),
              (201, 1, 50.0, 0.0, 5.0), (202, 201, 50.0, 0.4, 5.5)]
    return reach


def test_north_only_location_scores_poorly_on_m3_F1():
    reach = _y_network()
    g = make(reach, m=1000.0)
    ids = np.array([r[0] for r in reach]); nd = np.array([r[1] for r in reach])
    basin = cn.upstream_basin_codes(ids, nd, {101: 1, 201: 2})
    gulf = np.flatnonzero(ids == 10)
    d = np.vstack([cn.distance_to_set(g, s) for s in (gulf, np.flatnonzero(basin == 1), np.flatnonzero(basin == 2))])
    north = int(np.flatnonzero(ids == 102)[0])      # inside basin A, far from the Gulf
    middle = int(np.flatnonzero(ids == 5)[0])
    assert d[1, north] == 0.0
    assert d[0, north] > d[0, middle]
    # The plain mean over all regions credits the northern location, because
    # interior basins outnumber the Gulf. This is why it is not the primary
    # form of M3.
    plain = d.mean(axis=0)
    assert plain[north] < plain[middle]
    # The primary form weights the Gulf and the interior equally, and ranks
    # the northern location below the mid-trunk node.
    m3 = cn.north_south_cost(d[0], d[1:])
    assert m3[north] == pytest.approx(0.5 * 550.0 + 0.5 * 25.0, abs=1e-3)
    assert m3[middle] == pytest.approx(250.0, abs=1e-3)
    assert m3[north] > m3[middle]


def test_percentile_weighted_midpoint_and_ties_F9():
    v = np.array([1.0, 2.0, 3.0, 4.0])
    w = np.array([1.0, 1.0, 1.0, 1.0])
    assert cn.weighted_midpoint_percentile(v, w, 2.0, True) == (pytest.approx(62.5), pytest.approx(0.25))
    assert cn.weighted_midpoint_percentile(v, w, 2.0, False)[0] == pytest.approx(37.5)
    # All tied: the midpoint convention gives 50, never 0 or 100.
    pct, tie = cn.weighted_midpoint_percentile(np.full(100, 9.0), np.ones(100), 9.0, False)
    assert pct == pytest.approx(50.0) and tie == pytest.approx(1.0)
    # Weights: a long reach counts for more than a short one.
    pct, _ = cn.weighted_midpoint_percentile(np.array([1.0, 3.0]), np.array([9.0, 1.0]), 2.0, True)
    assert pct == pytest.approx(10.0)
    # An unreachable candidate is beaten by any finite score.
    pct, _ = cn.weighted_midpoint_percentile(np.array([np.inf, 1.0]), np.ones(2), 5.0, True)
    assert pct == pytest.approx(50.0)


def test_reach_area_matches_brute_force_and_rescaling_F6():
    reach = _y_network()
    land = [(x, y) for x in (-0.6, -0.3, 0.3, 0.6) for y in np.arange(0.25, 5.6, 0.5)]
    g = make(reach, land=land, m=4.0)
    targets = np.arange(g.n_reach)
    full = cn.distances_from(g, g.land_nodes)[:, targets]
    for B in (100.0, 250.0, 600.0):
        got = cn.reach_area(g, g.land_nodes, targets, B, 625.0, chunk=7)
        assert np.array_equal(got, (full <= B).sum(axis=0) * 625.0)
    # Multiplying every cost and the budget by one constant leaves the
    # measure unchanged.
    g2 = cn.Graph(g.matrix * 3.0, g.n_reach, g.n_land, g.n_special, g.downstream, g.gulf_mouth, g.n_edges)
    a = cn.reach_area(g, g.land_nodes, targets, 250.0, 625.0)
    b = cn.reach_area(g2, g2.land_nodes, targets, 750.0, 625.0)
    assert np.array_equal(a, b)
    # Holding the budget fixed while costs change does change it.
    c = cn.reach_area(g2, g2.land_nodes, targets, 250.0, 625.0)
    assert not np.array_equal(a, c)


def test_straight_line_helpers():
    lon = np.array([0.0, 0.0]); lat = np.array([0.0, 2.0])
    d = cn.straight_line_to_set(lon, lat, np.array([0.0, 5.0]), np.array([1.0, 5.0]))
    assert d == pytest.approx([KM_PER_DEG, KM_PER_DEG], rel=1e-6)
    land_lon = np.zeros(5); land_lat = np.array([0.0, 0.5, 1.0, 1.5, 2.0])
    a = cn.straight_line_area(np.array([0.0]), np.array([0.0]), land_lon, land_lat, 1.01 * KM_PER_DEG, 10.0)
    assert a.tolist() == [30.0]


# --- Fixtures added after the build audit (2026-11-18_build) ---------------

def test_gulf_mouth_requires_own_next_down_zero_build_F1():
    # Reach 1 flows into reach 2, which is absent (dropped by the discharge
    # threshold). Reach 1 is near the coast but is not a mouth.
    rid = np.array([1, 3]); nd = np.array([2, 0])
    lon = np.array([-90.0, -89.0]); lat = np.array([29.0, 29.0])
    g = cn.build_graph(reach_id=rid, next_down=nd, length_km=np.ones(2), reach_lon=lon, reach_lat=lat,
                       reach_xy=np.column_stack([lon * 1e5, lat * 1e5]), lake=np.zeros(2, int),
                       coast_km=np.array([1.0, 1.0]), land_lon=[], land_lat=[], land_xy=np.empty((0, 2)),
                       special_lon=[], special_lat=[], special_xy=np.empty((0, 2)), m=5.0, w=2.0)
    assert g.gulf_mouth.tolist() == [False, True]
    assert g.downstream.tolist() == [-1, -1]


def _special_kw(reach_lonlat, special, **over):
    lon = np.array([p[0] for p in reach_lonlat], float); lat = np.array([p[1] for p in reach_lonlat], float)
    n = len(lon); sp = np.array(special, float).reshape(-1, 2)
    kw = dict(reach_id=np.arange(1, n + 1), next_down=np.zeros(n, int), length_km=np.ones(n),
              reach_lon=lon, reach_lat=lat, reach_xy=planar(lon, lat), lake=np.zeros(n, int),
              coast_km=np.full(n, 999.0), land_lon=[], land_lat=[], land_xy=np.empty((0, 2)),
              special_lon=sp[:, 0], special_lat=sp[:, 1], special_xy=planar(sp[:, 0], sp[:, 1]), m=3.0, w=2.0)
    kw.update(over)
    return kw


def test_special_point_linked_to_all_reaches_within_60_km_build_F2():
    # Reaches at 10, 20, 30, 59, and 61 km east of the site on one line. The
    # triangulation of points on a line would be the complete graph, so add
    # off-line reaches to make a proper triangulation in which the site is
    # not a Delaunay neighbor of the farther reaches.
    deg = lambda km: km / KM_PER_DEG
    reach = [(deg(k), 0.0) for k in (10, 20, 30, 59, 61)] + [(deg(15), deg(4)), (deg(15), -deg(4))]
    g = cn.build_graph(**_special_kw(reach, [(0.0, 0.0)]))
    s = g.special_nodes[0]
    row = g.matrix[s].toarray().ravel()
    for k, km in enumerate((10, 20, 30, 59)):
        assert row[k] == pytest.approx(3.0 * km, rel=1e-6)
    assert row[4] == 0.0                         # 61 km: no direct link
    assert g.n_edges["special"] == 6
    # The cutoff is great-circle distance even when the planar coordinates
    # used for the triangulation are stretched.
    kw = _special_kw(reach, [(0.0, 0.0)])
    kw["reach_xy"] = kw["reach_xy"] * 1.05; kw["special_xy"] = kw["special_xy"] * 1.05
    assert cn.build_graph(**kw).matrix[s, 3] == pytest.approx(3.0 * 59, rel=1e-6)


def test_special_link_over_water_is_dropped_build_F2():
    deg = lambda km: km / KM_PER_DEG
    reach = [(deg(20), 0.0), (0.0, deg(20)), (deg(20), deg(20))]
    kw = _special_kw(reach, [(0.0, 0.0)])
    dry = cn.build_graph(**kw)
    # Water east of x = 5 km: the link to the reach due east has its midpoint
    # in water, the link to the reach due north does not.
    wet = cn.build_graph(**kw, on_land=lambda x, y: x < 5000.0)
    s = dry.special_nodes[0]
    assert dry.matrix[s, 0] > 0 and dry.matrix[s, 1] > 0
    assert wet.matrix[s, 0] == 0 and wet.matrix[s, 1] > 0


def test_overland_cap_and_coast_cap():
    deg = lambda km: km / KM_PER_DEG
    # Three reaches: 0-1 are 100 km apart, 2 is 200 km from both.
    reach = [(0.0, 0.0), (deg(100), 0.0), (deg(50), deg(194))]
    g = cn.build_graph(**_special_kw(reach, []))
    assert g.n_edges["overland"] == 1
    assert not np.isfinite(cn.distances_from(g, [0])[0][2])
    # Gulf mouths 300 km apart are joined, 500 km apart are not.
    lon = np.array([-95.0, -95.0 + 300 / (KM_PER_DEG * np.cos(np.radians(29))), -89.5])
    lat = np.array([29.0, 29.0, 29.0])
    gg = cn.build_graph(reach_id=np.array([1, 2, 3]), next_down=np.zeros(3, int), length_km=np.ones(3),
                        reach_lon=lon, reach_lat=lat, reach_xy=np.column_stack([lon * 1e7, lat * 1e7]),
                        lake=np.zeros(3, int), coast_km=np.ones(3), land_lon=[], land_lat=[],
                        land_xy=np.empty((0, 2)), special_lon=[], special_lat=[],
                        special_xy=np.empty((0, 2)), m=5.0, w=2.0)
    assert gg.n_edges["coast"] == 2          # 0-1 (300 km) and 1-2 (about 233 km); 0-2 is over 400 km
    assert gg.matrix[0, 2] == 0


def test_lakes_are_not_merged():
    deg = lambda km: km / KM_PER_DEG
    reach = [(0.0, 0.0), (deg(200), 0.0), (0.0, deg(200)), (deg(200), deg(200))]
    kw = _special_kw(reach, [])
    two = cn.build_graph(**dict(kw, lake=np.array([1, 1, 2, 2])))
    one = cn.build_graph(**dict(kw, lake=np.array([1, 1, 1, 1])))
    assert two.n_edges["lake"] == 2 and one.n_edges["lake"] > 2
    assert two.matrix[0, 1] == pytest.approx(2.0 * 200, rel=1e-6)
    assert two.matrix[0, 2] == 0


def test_reach_area_budget_is_inclusive():
    g = make([(1, 2, 5.0, 0.0, 0.0), (2, 0, 7.0, 0.5, 0.0)], land=[(0.0, 0.1)], m=2.0)
    cost = 2.0 * cn.haversine_km(0.0, 0.1, 0.0, 0.0)
    d = cn.distances_from(g, g.land_nodes)[0][0]
    assert d == pytest.approx(cost)
    assert cn.reach_area(g, g.land_nodes, [0], d, 625.0).tolist() == [625.0]
    assert cn.reach_area(g, g.land_nodes, [0], d * (1 - 1e-9), 625.0).tolist() == [0.0]


def test_percentile_non_finite_scores_build_F7():
    v = np.array([1.0, 3.0, np.nan, np.inf, -np.inf]); w = np.ones(5)
    for lower in (True, False):
        pct, tie = cn.weighted_midpoint_percentile(v, w, 2.0, lower)
        assert pct == pytest.approx(80.0) and tie == 0.0
    for bad in (np.nan, np.inf, -np.inf):
        assert cn.weighted_midpoint_percentile(v, w, bad, True) == (0.0, 0.0)
