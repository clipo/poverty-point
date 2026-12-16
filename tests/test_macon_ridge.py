"""Synthetic tests with known answers for Macon Ridge Test A (design section 7)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "analysis"))
import macon_ridge_prepare as prep  # noqa: E402
import macon_ridge_location as loc  # noqa: E402


def test_disk_kernel_area():
    for r in (5000.0, 10000.0, 25000.0):
        k = prep.disk_kernel(r)
        area = k.sum() * prep.RES ** 2
        assert abs(area - np.pi * r ** 2) / (np.pi * r ** 2) < 0.002


def test_edge_chord_length_and_no_perimeter():
    """A straight terrace edge through the centre of a 10 km circle: E1 equals
    the 20 km chord; the circle's own perimeter is never counted."""
    shape = (200, 200)
    tr = from_origin(-20000.0, 20000.0, prep.RES, prep.RES)
    line = shapely.LineString([(0.0, -19000.0), (0.0, 19000.0)])
    cells = prep.bin_lines(line, tr, shape)
    k = prep.disk_kernel(10000.0)
    from scipy.signal import fftconvolve
    c = fftconvolve(cells, k, mode="same")
    row = int(round((20000.0 - prep.RES / 2) / prep.RES))
    col = int(round((0.0 - (-20000.0 + prep.RES / 2)) / prep.RES))
    assert abs(c[row, col] / 1000.0 - 20.0) < 0.3


def test_shannon_two_equal_classes():
    class Fake:
        pass
    inp = Fake()
    inp.radii = np.array([10.0])
    inp.alay = ["U", "B", "C", "P", "S", "RT", "O"]
    inp.elay = ["E_int", "E_margin"]
    area = np.zeros((1, 7, 1), np.float32)
    area[0, 0, 0] = 50.0   # U
    area[0, 1, 0] = 50.0   # B
    inp.area = area
    inp.edge = np.zeros((1, 2, 1), np.float32)
    inp.e3_pt = np.array([], np.int32)
    inp.e3_bb = np.array([], np.int32)
    inp.e3_dist = np.array([], np.float32)
    inp.e3_dis = np.array([], np.float32)
    inp.nall, inp.nbb = 1, 1
    inp.ri = lambda r: 0
    M = loc.measures(inp, 10.0, False, 1.0, "upland")[0]
    assert abs(M[1, 0] - np.log(2)) < 1e-9


def test_o_treatment_changes_e1_e2():
    class Fake:
        pass
    inp = Fake()
    inp.radii = np.array([10.0])
    inp.alay = ["U", "B", "C", "P", "S", "RT", "O"]
    inp.elay = ["E_int", "E_margin"]
    area = np.zeros((1, 7, 1), np.float32)
    area[0, 1, 0] = 50.0   # B
    area[0, 6, 0] = 50.0   # O
    inp.area = area
    edge = np.zeros((1, 2, 1), np.float32)
    edge[0, 1, 0] = 12.0   # margin edge only
    inp.edge = edge
    inp.e3_pt = np.array([], np.int32)
    inp.e3_bb = np.array([], np.int32)
    inp.e3_dist = np.array([], np.float32)
    inp.e3_dis = np.array([], np.float32)
    inp.nall, inp.nbb = 1, 1
    inp.ri = lambda r: 0
    up = loc.measures(inp, 10.0, False, 1.0, "upland")[0]
    unk = loc.measures(inp, 10.0, False, 1.0, "unknown")[0]
    assert up[0, 0] == 12.0 and unk[0, 0] == 0.0
    assert abs(up[1, 0] - np.log(2)) < 1e-9 and unk[1, 0] == 0.0


def test_e3_counts_backbones_by_radius_and_threshold():
    class Fake:
        pass
    inp = Fake()
    # point 0: backbone 0 at 3 km (2 m3/s); backbone 1 at 8 km (0.6 m3/s) and 12 km (10 m3/s)
    inp.e3_pt = np.array([0, 0, 0], np.int32)
    inp.e3_bb = np.array([0, 1, 1], np.int32)
    inp.e3_dist = np.array([3000, 8000, 12000], np.float32)
    inp.e3_dis = np.array([2.0, 0.6, 10.0], np.float32)
    inp.nall, inp.nbb = 1, 2
    assert loc.e3_count(inp, 5000, 1.0)[0] == 1
    assert loc.e3_count(inp, 10000, 0.5)[0] == 2
    assert loc.e3_count(inp, 10000, 1.0)[0] == 1
    assert loc.e3_count(inp, 15000, 5.0)[0] == 1


def test_backbone_chain():
    df = pd.DataFrame({"HYRIV_ID": [1, 2, 3, 4, 5], "NEXT_DOWN": [0, 1, 2, 2, 4],
                       "ORD_CLAS": [1, 1, 1, 2, 2]})
    bb = prep.backbone_ids(df)
    assert list(bb) == [1, 1, 1, 4, 4]


def test_percentile_midpoint_ties():
    v = np.array([1.0, 2.0, 2.0, 3.0, 2.0])   # last entry is a site
    p = loc.percentiles(v, np.ones(4, bool), 4)
    assert np.allclose(p[:4], [12.5, 50.0, 50.0, 87.5])
    assert np.isclose(p[4], 50.0)


def test_component_groups_merge_redundant_pair():
    rng = np.random.default_rng(0)
    a = rng.normal(size=500)
    M = np.vstack([a, a + rng.normal(scale=0.01, size=500), rng.normal(size=500)])
    rho, groups = loc.component_groups(M, 500)
    assert [0, 1] in groups and [2] in groups


# ------------------------------------------------------------------ Test C
import macon_ridge_alignment as al  # noqa: E402


def _sq(name, x, y, half):
    return al.Footprint.from_polygon(name, shapely.box(x - half, y - half, x + half, y + half))


def _obs(fps):
    return np.array([f.centroid for f in fps])[None], np.zeros((1, len(fps)))


def test_collinear_footprints_d_zero_and_k_count():
    fps = [_sq(n, x, 0.0, 20.0) for n, x in
           zip(["Lower Jackson", "A", "B", "C", "D"], [0, 800, 1600, 2400, 3200])]
    c, a = _obs(fps)
    assert al.dstar(fps, c, a, al.set_index([f.name for f in fps]))[0] < 1e-6
    assert al.k_statistic(fps)[0] == 5


def test_known_minimax_value():
    """Squares of half-size 1 m at y = 0, 10, 0, 10: best line y = 5, d = 4."""
    fps = [_sq(n, x, y, 1.0) for n, x, y in
           zip(["Lower Jackson", "A", "B", "C"], [0, 1000, 2000, 3000], [0, 10, 0, 10])]
    c, a = _obs(fps)
    d = al.dstar(fps, c, a, al.set_index([f.name for f in fps]))[0]
    assert abs(d - 4.0) < 0.05


def test_tangent_line_distance_zero():
    """A line tangent to one footprint and through the others: d = 0."""
    fps = [_sq("Lower Jackson", 0, 0, 10.0), _sq("A", 1000, 0, 10.0),
           _sq("B", 2000, 20, 10.0), _sq("C", 3000, 0, 10.0)]
    c, a = _obs(fps)
    d = al.dstar(fps, c, a, al.set_index([f.name for f in fps]))[0]
    assert d < 1e-6


def test_dstar_matches_brute_force():
    rng = np.random.default_rng(3)
    names = ["Lower Jackson", "A", "B", "C", "D"]
    for _ in range(3):
        fps = []
        for n in names:
            x, y = rng.uniform(0, 3000), rng.uniform(-150, 150)
            r = rng.uniform(15, 40)
            ang = np.linspace(0, 2 * np.pi, 9)[:-1] + rng.uniform(0, 1)
            pts = np.column_stack([x + r * rng.uniform(0.6, 1, 8) * np.cos(ang),
                                   y + r * rng.uniform(0.6, 1, 8) * np.sin(ang)])
            fps.append(al.Footprint.from_polygon(n, shapely.Polygon(pts).buffer(0)))
        c, a = _obs(fps)
        sets = al.set_index(names)
        d = al.dstar(fps, c, a, sets)[0]
        # brute force: lines on a fine angle grid; best offset by shapely distances
        best = np.inf
        polys = [f.poly for f in fps]
        for st in sets:
            for th in np.radians(np.arange(0, 180, 0.02)):
                u = np.array([np.cos(th), np.sin(th)])
                nrm = np.array([-u[1], u[0]])
                proj = [np.asarray(polys[j].exterior.coords) @ nrm for j in st]
                lo = max(p.min() for p in proj)
                hi = min(p.max() for p in proj)
                cc = (lo + hi) / 2
                p0 = cc * nrm
                line = shapely.LineString([p0 - 1e5 * u, p0 + 1e5 * u])
                best = min(best, max(shapely.distance(line, polys[j]) for j in st))
        assert d <= best + 1e-6
        assert best - d < 0.6


def test_model_E_straight_escarpment_equal_h_gives_zero():
    line = shapely.LineString([(0, -6000), (0, 6000)])
    ridge = shapely.box(0, -7000, 3000, 7000)
    esc = al.Escarpment(line, ridge)
    names = ["Lower Jackson", "A", "B", "C", "D", "E", "Motley"]
    ys = [-3000, -1500, -500, 500, 1500, 2500, 3500]
    fps = [_sq(n, 200.0, y, 25.0) for n, y in zip(names, ys)]
    mods = al.Models(fps, esc, (1500.0, 10500.0))
    cent, alpha, rej = mods.sample("E", 300, np.random.default_rng(0))
    d = al.dstar(fps, cent, alpha, al.set_index(names))
    assert np.all(d < 1e-6)


def _powered_geometry():
    """Curved escarpment, varied h, 8 m footprints: d* varies under Model E."""
    th = np.linspace(-1.0, 1.0, 600)
    line = shapely.LineString(np.column_stack([2500 * np.cos(2 * th), 4000 * th]))
    ridge = line.buffer(4000, single_sided=True)
    probe = np.add(line.interpolate(0.5, normalized=True).coords[0], (-300, 0))
    if not ridge.contains(shapely.Point(*probe)):
        ridge = line.buffer(-4000, single_sided=True)
    esc = al.Escarpment(line, ridge)
    names = ["Lower Jackson", "A", "B", "C", "D", "E", "Motley"]
    fps = []
    for n, h, f in zip(names, [150, 60, 400, 250, 900, 120, 600], [0.2, 0.3, 0.42, 0.5, 0.6, 0.7, 0.85]):
        P, T, N, _ = esc.at(np.array([esc.length * f]))
        fps.append(_sq(n, *(P[0] + h * N[0]), 8.0))
    mods = al.Models(fps, esc, (0.1 * esc.length, 0.95 * esc.length))
    rng = np.random.default_rng(1)
    sets = al.set_index(names)
    cE, aE, _ = mods.sample("E", 4000, rng)
    cD, aD, _ = mods.sample("D", 4000, rng, sigma_tau=10.0)
    return al.dstar(fps, cE, aE, sets), al.dstar(fps, cD, aD, sets)


import pytest  # noqa: E402


def test_model_validation_window_coarsening():
    """Amendment 11: with the window coarsening, Model D configurations mostly
    give BF > 1 and Model E configurations mostly BF < 1."""
    dE, dD = _powered_geometry()
    vE, vD, refE, refD = dE[:400], dD[:400], dE[400:], dD[400:]
    sD, sE = np.sort(refD), np.sort(refE)
    assert np.mean(al.bf_many(sD, sE, vD)[4] > 0) > 0.8
    assert np.mean(al.bf_many(sD, sE, vE)[4] < 0) > 0.8


def test_tail_coarsening_cannot_favor_model_E():
    """The design's original tail event {d* <= delta} gives BF >= 1 for every
    delta when Model D is tighter (reason for amendment 11)."""
    dE, dD = _powered_geometry()
    for delta in (5, 20, 80, 300):
        assert np.mean(dD <= delta) >= np.mean(dE <= delta)


# ------------------------------------------------- build audit 2026-11-19 repairs
def _fake_inputs(area, edge):
    class Fake:
        pass
    inp = Fake()
    inp.radii = np.array([10.0])
    inp.alay = ["U", "B", "C", "P", "S", "RT", "O"]
    inp.elay = ["E_int", "E_margin"]
    inp.area, inp.edge = area, edge
    inp.e3_pt = np.array([], np.int32)
    inp.e3_bb = np.array([], np.int32)
    inp.e3_dist = np.array([], np.float32)
    inp.e3_dis = np.array([], np.float32)
    inp.nall, inp.nbb = area.shape[2], 1
    inp.ri = lambda r: 0
    return inp


def test_F1_zero_known_area_excluded_under_unknown():
    area = np.zeros((1, 7, 3))
    area[0, 6, 0] = 80.0              # point 0: only land outside the valley
    area[0, 0, 1] = 40.0; area[0, 1, 1] = 40.0
    area[0, 0, 2] = 60.0
    inp = _fake_inputs(area, np.zeros((1, 2, 3)))
    M, known, _, _ = loc.measures(inp, 10.0, False, 1.0, "unknown")
    m = loc.population_mask(known, 3, "unknown")
    assert list(m) == [False, True, True]
    assert loc.population_mask(known, 3, "upland").all()
    pct = loc.percentiles(M[1], m, 3)
    assert np.isnan(pct[0]) and np.isfinite(pct[1:]).all()


def test_F1_convolution_roundoff_zeroed():
    """The production disk-sum function returns exact zeros where the layer
    has no area within the disk (roundoff removed) and the true sum where it
    does."""
    lay = np.zeros((300, 300)); lay[:20, :20] = 1.0
    k = prep.disk_kernel(5000.0)
    vals, ro = prep.circle_sums(lay, k, np.array([250, 10]), np.array([250, 10]),
                                (prep.RES / 1000) ** 2, prep.AREA_TOL_KM2)
    assert vals[0] == 0.0
    assert vals[1] > 1.0
    assert ro < prep.AREA_TOL_KM2


def test_F7_edge_lines_exact_shared_boundaries():
    U = shapely.box(0, 0, 1000, 1000)
    B = shapely.box(1000, 0, 3000, 1000)
    polys = {"U": U, "B": B, "C": shapely.Polygon(), "P": shapely.Polygon(), "S": shapely.Polygon(),
             "RT": shapely.Polygon()}
    valley = shapely.union_all([U, B])
    land = shapely.box(-5000, -5000, 10000, 10000)
    _, e_int, e_margin = prep.edge_lines(polys, valley, land)
    assert abs(e_int.length - 1000.0) < 1e-6           # only the shared side
    assert abs(e_margin.length - (2000 + 1000 + 2000)) < 1e-6   # B's three outer sides
    # land that excludes B's east side removes it from the margin
    _, _, e2 = prep.edge_lines(polys, valley, shapely.box(-5000, -5000, 2999, 10000))
    assert e2.length < e_margin.length


def test_F9_merged_component_is_repercentiled():
    rng = np.random.default_rng(2)
    a = rng.normal(size=400)
    M = np.vstack([a, a + rng.normal(scale=0.01, size=400), rng.normal(size=400)])
    member = np.ones(400, bool)
    comp, pct, cmin = loc.composite(M, [[0, 1], [2]], member, 400)
    merged = loc.percentiles(pct[[0, 1]].mean(axis=0), member, 400)
    expect = loc.percentiles(np.vstack([merged, pct[2]]).mean(axis=0), member, 400)
    assert np.allclose(comp, expect)
    assert np.allclose(cmin, np.minimum(merged, pct[2]))


def test_F2_zero_hits_are_never_infinite():
    # zero hits under both models: unresolved, decision undetermined
    bf, pD, pE, se, lo, hi = al.bayes_factor(np.array([0.0, 1.0]), np.array([0.0, 1.0]), 100.0)
    assert np.isnan(bf) and np.isnan(se) and np.isnan(lo) and np.isnan(hi)
    assert al.decide([(lo, hi)] * 3) == "undetermined (Monte Carlo)"
    # zero hits under D only, with few simulations: the rule-of-three upper
    # bound is not below 1/3, so the scale is undetermined, not 'not supported'
    bf, pD, pE, se, lo, hi = al.bayes_factor(np.array([500.0] * 10), np.array([100.0] * 10), 100.0)
    assert np.isnan(bf) and lo == 0.0 and hi > al.AGAINST
    assert al.classify_scale(lo, hi) == "undetermined (Monte Carlo)"
    # zero hits under D with many simulations: bounded below 1/3
    dD = np.full(100_000, 500.0); dE = np.full(100_000, 100.0)
    *_, lo, hi = al.bayes_factor(dD, dE, 100.0)
    assert al.classify_scale(lo, hi) == "not supported"
    assert al._clean({"x": float("inf"), "y": [np.nan, 1.0]}) == {"x": None, "y": [None, 1.0]}


def test_F2_decision_needs_monte_carlo_precision():
    iv = lambda b, s: (b * np.exp(-2 * s), b * np.exp(2 * s))
    assert al.decide([iv(20.0, 0.1)] * 3) == "supported"
    assert al.decide([iv(12.0, 0.2)] * 3) == "undetermined (Monte Carlo)"   # lower end below 10
    assert al.decide([iv(0.1, 0.1)] * 3) == "not supported"
    assert al.decide([iv(2.0, 0.1)] * 3) == "inconclusive"


def test_F2_vectorized_matches_scalar():
    rng = np.random.default_rng(5)
    dD, dE = rng.exponential(10, 3000), rng.exponential(60, 3000)
    v = np.array([0.0, 3.0, 12.0, 80.0, 1e4])
    bf, se, lo, hi, _ = al.bf_many(np.sort(dD), np.sort(dE), v)
    for i, x in enumerate(v):
        b, _, _, s, l, h = al.bayes_factor(dD, dE, x)
        assert (np.isnan(b) and np.isnan(bf[i])) or (abs(b - bf[i]) < 1e-12 and abs(s - se[i]) < 1e-12)
        assert (np.isnan(l) and np.isnan(lo[i])) or abs(l - lo[i]) < 1e-12


def test_F5_failed_validation_withholds_decision():
    assert al.decide([(40.0, 60.0)] * 3, validation_ok=False) == "withheld (validation failed)"


def test_F3_prior_center_ignores_geometry_outside_window():
    a = shapely.LineString([(0, 0), (0, 5000)])
    b = shapely.LineString([(0, 0), (0, 5000), (5000, 10000)])
    ridge = shapely.box(-10000, -10000, 0, 20000)
    w = (-100, -100, 100, 5000)
    m_a = al.Escarpment(a, ridge).mean_angle(w)
    m_b = al.Escarpment(b, ridge).mean_angle(w)
    assert abs(m_a - m_b) < 1e-3
    assert abs(al.Escarpment(b, ridge).mean_angle() - m_b) > 0.05


def test_F8_background_seed_is_unresolved():
    import rasterio
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "lidar"))
    import macon_ridge_footprints as mf
    dem = np.full((600, 600), 30.0)
    dem[:, 300:] = 25.0                         # a scarp, no mound
    tr = rasterio.Affine(1, 0, 0, 0, -1, 600)
    r = mf.delineate(dem, tr, 450.0, 300.0, 50, 100)   # seed on the low side
    assert r["status"] != "resolved" and r["poly"] is None


def test_F4_second_stage_joint_top_decile():
    npop = 20
    comp = np.concatenate([np.linspace(2.5, 97.5, npop), [95.0, 50.0]])   # two sites
    member = np.ones(npop, bool)
    elig = np.ones(npop, bool); elig[:5] = False
    m3 = np.linspace(100.0, 2000.0, npop)[::-1]       # last points have the lowest cost
    m3[5] = np.inf                                    # eligible but unreachable: ranks last
    m3[0] = np.nan                                    # not eligible
    n, share, site = loc.second_stage(comp, member, elig, m3, [50.0, 5000.0], [True, True], npop)
    assert n == 15
    # among the 15 eligible points, points 18 and 19 are at or above the 90th
    # percentile on both (composite re-ranked: 90.0, 96.7; M3_max: 90.0, 96.7)
    assert abs(share - 2 / 15) < 1e-12
    assert list(site) == [True, False]


# ------------------------------------------------- repair check 2026-11-19
def test_RC_F2_primary_score_reranked_among_eligible_points():
    """Codex fixture: 100 points, 20 eligible. Valley-wide composite
    percentiles of the eligible points are all below 90, but within the
    eligible set the top two are in the top decile on both measures."""
    npop = 100
    comp = np.linspace(0.5, 99.5, npop)
    elig = np.zeros(npop, bool); elig[20:40] = True        # composites 20.5 ... 39.5
    m3 = np.full(npop, np.nan); m3[20:40] = np.linspace(2000.0, 100.0, 20)
    n, share, _ = loc.second_stage(comp, np.ones(npop, bool), elig, m3, [], [], npop)
    assert n == 20 and abs(share - 2 / 20) < 1e-12


def test_RC_F2_ineligible_site_cannot_be_joint():
    npop = 20
    comp = np.concatenate([np.linspace(2.5, 97.5, npop), [99.0]])
    m3 = np.linspace(2000.0, 100.0, npop)
    n, share, site = loc.second_stage(comp, np.ones(npop, bool), np.ones(npop, bool), m3,
                                      [1.0], [False], npop)
    assert list(site) == [False]
    _, _, site = loc.second_stage(comp, np.ones(npop, bool), np.ones(npop, bool), m3, [1.0], [True], npop)
    assert list(site) == [True]


def test_RC_F4_zero_known_area_site_has_no_percentile():
    area = np.zeros((1, 7, 4))
    area[0, 0, 0] = 40.0; area[0, 1, 0] = 40.0
    area[0, 0, 1] = 60.0
    area[0, 0, 2] = 30.0; area[0, 3, 2] = 30.0
    area[0, 6, 3] = 80.0                         # the site: only land outside the valley
    edge = np.zeros((1, 2, 4)); edge[0, 1, 3] = 50.0
    inp = _fake_inputs(area, edge)
    inp.e3_pt = np.array([3], np.int32); inp.e3_bb = np.array([0], np.int32)
    inp.e3_dist = np.array([10.0], np.float32); inp.e3_dis = np.array([5.0], np.float32)
    M, known, _, _ = loc.measures(inp, 10.0, False, 1.0, "unknown")
    valid = loc.population_mask(known, 3, "unknown")
    comp, pct, cmin = loc.composite(M, [[0], [1], [2]], valid[:3], 3, valid[3:])
    assert np.isnan(comp[3]) and np.isnan(pct[:, 3]).all() and np.isnan(cmin[3])
    out = loc.outcome(np.array([comp[3]] * 10), np.array([95.0] * 10))
    assert out["outcome"] != "met" and out["pp_valid_draws"] == 0


def test_RC_F5_population_uses_exact_distance():
    """A grid node 9,990 m from the valley corner, at an angle where the
    polygonal buffer's chord falls about 48 m short of 10 km, is in the
    population, and the population equals the five-condition predicate on
    every candidate node."""
    from pyproj import Transformer
    tr_fwd = Transformer.from_crs("EPSG:4326", prep.ALBERS, always_xy=True)
    tr_inv = Transformer.from_crs(prep.ALBERS, "EPSG:4326", always_xy=True)
    x0, y0 = tr_fwd.transform(-91.4, 32.6)
    P = np.array([np.round(x0 / prep.GRID) * prep.GRID, np.round(y0 / prep.GRID) * prep.GRID])
    # find a corner angle at which the polygonal buffer falls short at 9,990 m
    for deg in np.arange(0.25, 90.0, 0.25):
        th = np.radians(deg)
        C = P - 9990.0 * np.array([np.cos(th), np.sin(th)])
        valley = shapely.box(C[0] - 3000, C[1] - 3000, C[0], C[1])
        if not shapely.contains_xy(valley.buffer(prep.MARGIN_M), *P):
            break
    assert not shapely.contains_xy(valley.buffer(prep.MARGIN_M), *P)   # the old rule misses it
    assert abs(shapely.distance(shapely.Point(P), valley) - 9990.0) < 1e-6
    big = shapely.box(P[0] - 60000, P[1] - 60000, P[0] + 60000, P[1] + 60000)
    polys = {"U": big.difference(valley), "X": shapely.box(P[0] + 5e5, P[1], P[0] + 5e5 + 10, P[1] + 10)}
    x, y, *_ = prep.population(polys, valley, big, tr_fwd, tr_inv)
    assert ((x == P[0]) & (y == P[1])).any()
    pre = valley.buffer(prep.MARGIN_M + prep.PREFILTER_PAD_M)
    gx = np.arange(np.floor(pre.bounds[0] / prep.GRID) * prep.GRID, pre.bounds[2] + prep.GRID, prep.GRID)
    gy = np.arange(np.floor(pre.bounds[1] / prep.GRID) * prep.GRID, pre.bounds[3] + prep.GRID, prep.GRID)
    GX, GY = np.meshgrid(gx, gy)
    sc = prep.site_conditions(GX.ravel(), GY.ravel(), polys, valley, big, tr_inv).all(axis=0)
    assert int(sc.sum()) == x.size


def test_RC_F6_unreachable_count():
    m3 = np.array([[np.inf, 1.0, np.nan], [2.0, np.inf, np.inf]])
    elig = np.array([[True, True, False], [True, True, False]])
    import macon_ridge_connectivity as mc
    assert list(mc.unreachable_counts(m3, elig)) == [1, 1]


def test_RC_F3_changed_shape_with_equal_area_is_rejected():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "lidar"))
    import macon_ridge_footprints as mf
    a_poly = shapely.box(0, 0, 40, 50)                 # 2000 m2
    b_poly = shapely.box(0, 0, 50, 40)                 # same area, summit, threshold
    crs = "EPSG:26915"
    rec = {"accepted": True, "area_m2": 2000.0, "summit_utm15n": [20, 20], "threshold_m": 0.5,
           "crs": crs, "geometry_sha256": mf.geometry_digest(a_poly, crs)}
    v = lambda p: {"poly": p, "area_m2": p.area, "summit": (20.2, 19.8), "t_m": 0.5}
    assert mf.matches_acceptance(v(a_poly), rec, crs)
    assert not mf.matches_acceptance(v(b_poly), rec, crs)
    assert not mf.matches_acceptance(v(a_poly), rec, "EPSG:32615")


def test_RC_F1_window_scan_finds_later_supported_window():
    """Codex counterexample: P_E([0, 10]) = 0.17 caps the BF at d* = 0, but a
    later window where E has little mass and D has much gives BF >> 10."""
    rng = np.random.default_rng(11)
    n = 100_000
    dE = np.concatenate([rng.uniform(0, 10, int(0.17 * n)), rng.uniform(40, 3000, n - int(0.17 * n))])
    dD = np.concatenate([rng.uniform(0, 10, int(0.5 * n)), rng.uniform(15, 25, n - int(0.5 * n))])
    res = al.window_scan({10.0: np.sort(dD)}, np.sort(dE))
    s = res["by_sigma_tau"]["10"]
    assert s["BF_at_dstar_0"] < 10
    assert res["supported_attainable_all_scales"]
    assert s["max_interval_lower_bound"] > 10


def test_RC_worker_receives_window():
    """The bearing window reaches the simulation workers: the mean bearing
    computed in a worker-built Escarpment equals the main-process one."""
    line = shapely.LineString([(0, 0), (0, 5000), (5000, 10000)])
    ridge = shapely.box(-10000, -10000, 0, 20000)
    esc = al.Escarpment(line, ridge); esc.window = (-100, -100, 100, 5000)
    esc.ridge_wkb = shapely.to_wkb(ridge)
    payload = (shapely.to_wkb(esc.line), esc.ridge_wkb, esc.window)
    w = al.Escarpment(shapely.from_wkb(payload[0]), shapely.from_wkb(payload[1])); w.window = payload[2]
    assert abs(w.mean_angle(w.window) - esc.mean_angle(esc.window)) < 1e-12
    assert payload[2] == esc.window
