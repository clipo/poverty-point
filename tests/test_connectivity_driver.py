"""Tests of the connectivity driver script on a synthetic river network,
added after the build audit (finding F6): the driver's measures, indexing,
weights, decision rules, and domain acceptance are checked against
independent calculations."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import shapely
from pyproj import Transformer
from scipy.sparse.csgraph import floyd_warshall

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
import connectivity_analysis as ca  # noqa: E402
from src.poverty_point import connectivity as cn  # noqa: E402


@pytest.fixture()
def synthetic(monkeypatch):
    rows = []
    # Trunk down longitude -91 from latitude 37 to 29.5; unequal lengths.
    lats = np.arange(37.0, 29.4, -0.5)
    for k, lat in enumerate(lats):
        rid = 1 + k
        rows.append(dict(hyriv_id=rid, next_down=rid + 1 if k < len(lats) - 1 else 0,
                         length_km=55.0 + 3.0 * k, dis_av_cms=100.0, lon=-91.0, lat=lat,
                         lake=0, coast_km=1.0 if k == len(lats) - 1 else 500.0, basin=0))
    # Six tributaries, one per interior basin, entering trunk reaches.
    for b, (enter, lon, lat) in enumerate([(2, -92.0, 37.2), (2, -90.0, 37.2), (4, -89.8, 36.0),
                                            (6, -92.2, 35.0), (9, -92.5, 33.4), (12, -92.4, 31.9)], start=1):
        rows.append(dict(hyriv_id=100 + b, next_down=enter, length_km=80.0 + b, dis_av_cms=20.0,
                         lon=-91.0, lat=float(lats[enter - 2]), lake=0, coast_km=500.0, basin=b))
        rows.append(dict(hyriv_id=200 + b, next_down=100 + b, length_km=70.0, dis_av_cms=20.0,
                         lon=lon, lat=lat, lake=0, coast_km=500.0, basin=b))
    # A small stream dropped at q = 15.
    rows.append(dict(hyriv_id=900, next_down=8, length_km=40.0, dis_av_cms=6.0, lon=-91.6, lat=33.9,
                     lake=0, coast_km=500.0, basin=0))
    reaches = pd.DataFrame(rows)
    # Land grid wide enough to connect the four source points to the network.
    land = pd.DataFrame([(x, y) for x in np.arange(-95.0, -80.9, 1.0) for y in np.arange(30.25, 48.3, 1.0)],
                        columns=["lon", "lat"])
    tr = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    rx, ry = tr.transform(reaches["lon"].to_numpy(), reaches["lat"].to_numpy())
    lx, ly = tr.transform(land["lon"].to_numpy(), land["lat"].to_numpy())
    poly = shapely.box(-5e6, -5e6, 5e6, 5e6)
    inp = {"reaches": reaches, "reach_xy": np.column_stack([rx, ry]), "land": land,
           "land_xy": np.column_stack([lx, ly]), "cell_area": 625.0,
           "meta": {"domain": [-105.0, 25.0, -70.0, 52.0]}, "poly": poly, "mainland": poly, "tr": tr,
           "site_names": ["Poverty Point", "Other"],
           "site_coords": np.array([[-91.4, 32.6], [-92.5, 35.0]]),
           "site_precision": np.array([0.05, 2.0])}
    monkeypatch.setattr(ca, "_INPUTS", inp)
    return inp


def test_run_draw_matches_independent_calculation(synthetic):
    inp = synthetic
    p = ca.fixed_parameters(inp, 5.0, 15.0, 2.0, 400.0, "t")
    out = ca.run_draw(p, fields=True)
    a = ca.assemble(p)
    g, r = a["g"], a["r"]
    D = floyd_warshall(g.matrix, directed=False)
    n_r = g.n_reach
    assert 900 not in set(r["hyriv_id"])                    # dropped by q
    assert out["n_candidates"] == n_r == len(inp["reaches"]) - 1
    w = r["length_km"].to_numpy()
    assert out["candidate_length_km"] == pytest.approx(w.sum())
    assert out["n_unreachable"] == 0 and np.isfinite(D).all()
    names = ca.point_names(inp)
    assert len(names) == 2 + len(ca.COMPARATORS)
    pts = g.special_nodes[:len(names)]
    src = g.special_nodes[len(names):]
    assert len(src) == 4
    basin = r["basin"].to_numpy()
    gulf = np.flatnonzero((r["next_down"].to_numpy() == 0))
    assert g.gulf_mouth.sum() == 1 and g.gulf_mouth[gulf[0]]
    mi = {name: j for j, (name, _) in enumerate(ca.MEASURES)}

    def measures(node):
        ds = D[node, src]
        dg = D[node, gulf].min()
        db = np.array([D[node, np.flatnonzero(basin == k)].min() for k in range(1, 7)])
        area = 625.0 * np.sum(D[node, g.land_nodes] <= 400.0)
        return {"M1_mean": ds.mean(), "M1_max": ds.max(), "M2": area,
                "M3": 0.5 * dg + 0.5 * db.mean(), "M3_mean7": (dg + db.sum()) / 7.0,
                "M3_max": max(dg, db.max())}

    cand = [measures(i) for i in range(n_r)]
    for i, node in enumerate(pts):
        mine = measures(node)
        for name, lower in ca.MEASURES:
            if name.endswith("_straight"):
                continue
            assert out["val"][i, mi[name]] == pytest.approx(mine[name], rel=1e-9), (names[i], name)
            cv = np.array([c[name] for c in cand])
            beat = w[cv > mine[name]].sum() if lower else w[cv < mine[name]].sum()
            tied = w[cv == mine[name]].sum()
            assert out["pct"][i, mi[name]] == pytest.approx(100 * (beat + 0.5 * tied) / w.sum()), (names[i], name)
    # The two forms of M3 differ on this network, so a swap would be caught.
    assert not np.allclose(out["val"][:, mi["M3"]], out["val"][:, mi["M3_mean7"]])
    # Candidate fields are in reach order.
    assert np.allclose(out["fields"]["M1_mean"], [c["M1_mean"] for c in cand])
    # Straight-line baselines against direct great-circle calculation.
    sp = a["special"]
    i = names.index("Poverty Point")
    d_src = cn.haversine_km(sp[i, 0], sp[i, 1], a["srcs"][:, 0], a["srcs"][:, 1])
    assert out["val"][i, mi["M1_mean_straight"]] == pytest.approx(d_src.mean())
    assert out["val"][i, mi["M1_max_straight"]] == pytest.approx(d_src.max())
    dg = cn.haversine_km(sp[i, 0], sp[i, 1], a["rlon"][gulf], a["rlat"][gulf]).min()
    db = np.array([cn.haversine_km(sp[i, 0], sp[i, 1], a["rlon"][basin == k], a["rlat"][basin == k]).min()
                   for k in range(1, 7)])
    assert out["val"][i, mi["M3_straight"]] == pytest.approx(0.5 * dg + 0.5 * db.mean(), rel=1e-6)
    assert out["val"][i, mi["M3_mean7_straight"]] == pytest.approx((dg + db.sum()) / 7, rel=1e-6)
    assert out["val"][i, mi["M3_max_straight"]] == pytest.approx(max(dg, db.max()), rel=1e-6)
    n_in = np.sum(cn.haversine_km(sp[i, 0], sp[i, 1], a["llon"], a["llat"]) <= 400.0)
    assert out["val"][i, mi["M2_straight"]] == 625.0 * n_in


def test_candidate_window_excludes_reaches_outside_evaluation_region(synthetic):
    inp = synthetic
    extra = dict(hyriv_id=950, next_down=0, length_km=30.0, dis_av_cms=50.0, lon=-101.0, lat=35.0,
                 lake=0, coast_km=500.0, basin=0)
    inp["reaches"] = pd.concat([inp["reaches"], pd.DataFrame([extra])], ignore_index=True)
    rx, ry = inp["tr"].transform(inp["reaches"]["lon"].to_numpy(), inp["reaches"]["lat"].to_numpy())
    inp["reach_xy"] = np.column_stack([rx, ry])
    out = ca.run_draw(ca.fixed_parameters(inp, 5.0, 15.0, 2.0, 400.0, "t"))
    assert out["n_nodes"] - out["n_candidates"] > len(inp["land"]) + 13 - 1   # reach 950 is a node
    assert out["n_candidates"] == len(inp["reaches"]) - 2
    # Shrinking the domain by 4.5 degrees removes reach 950 (longitude -101) from the graph.
    shr = ca.run_draw(ca.fixed_parameters(inp, 5.0, 15.0, 2.0, 400.0, "t"), shrink_deg=4.5)
    land_cut = int((inp["land"]["lat"] > 52.0 - 4.5).sum())
    assert land_cut > 0
    assert shr["n_nodes"] == out["n_nodes"] - 1 - land_cut
    assert shr["n_candidates"] == out["n_candidates"]


def test_draw_parameters_reproducible_and_in_range(synthetic):
    a = ca.draw_parameters(synthetic, 200, 7)
    b = ca.draw_parameters(synthetic, 200, 7)
    assert [x["m"] for x in a] == [x["m"] for x in b]
    for key, (lo, hi) in ca.RANGES.items():
        v = np.array([x[key] for x in a])
        assert v.min() >= lo and v.max() <= hi
    src = np.array([x["sources"] for x in a])
    base = np.array(list(ca.SOURCES.values()))
    dy = (src[:, :, 1] - base[:, 1]) * np.pi * cn.R_EARTH_KM / 180
    assert dy.std() == pytest.approx(ca.SOURCE_SD_KM, rel=0.1)
    sites = np.array([x["sites"] for x in a])
    dy = (sites[:, :, 1] - synthetic["site_coords"][:, 1]) * np.pi * cn.R_EARTH_KM / 180
    assert dy[:, 0].std() == pytest.approx(0.05, rel=0.2) and dy[:, 1].std() == pytest.approx(2.0, rel=0.2)


def _results(n, pct_focal, tie_focal=0.0, beaten=7):
    """n draws, one focal point and seven comparators; every measure alike."""
    names = ["Poverty Point"] + list(ca.COMPARATORS)
    k = len(ca.MEASURES)
    lower = np.array([lo for _, lo in ca.MEASURES])
    pct_focal = np.broadcast_to(np.asarray(pct_focal, float), (n,))
    tie_focal = np.broadcast_to(np.asarray(tie_focal, float), (n,))
    beaten = np.broadcast_to(np.asarray(beaten), (n,))
    out = []
    for d in range(n):
        pct = np.full((8, k), 50.0); pct[0] = pct_focal[d]
        tie = np.zeros((8, k)); tie[0] = tie_focal[d]
        val = np.zeros((8, k))
        worse = np.where(lower, 1.0, -1.0)              # a comparator that the focal point beats
        for c in range(7):
            val[1 + c] = worse if c < beaten[d] else -worse
        out.append({"pct": pct, "tie": tie, "val": val})
    return out, names


def test_summarize_percentile_thresholds():
    # 17 of 20 draws at 90 (share 0.85): met. 16 of 20: not met.
    r, names = _results(20, [90.0] * 17 + [80.0] * 3)
    s = ca.summarize(r, names)
    assert s["measures"]["M2"]["percentile_criterion"] == "met"
    assert s["connectivity_distinguishes_location"] is True
    r, names = _results(20, [90.0] * 16 + [80.0] * 4)
    assert ca.summarize(r, names)["measures"]["M2"]["percentile_criterion"] == "inconclusive"
    r, names = _results(20, [89.99] * 20)
    assert ca.summarize(r, names)["measures"]["M2"]["percentile_criterion"] == "inconclusive"
    r, names = _results(20, [74.9] * 20)
    s = ca.summarize(r, names)
    assert s["measures"]["M2"]["percentile_criterion"] == "failed"
    assert s["connectivity_distinguishes_location"] is False
    r, names = _results(20, [75.0] * 20)
    assert ca.summarize(r, names)["measures"]["M2"]["percentile_criterion"] == "inconclusive"


def test_summarize_saturated_draws_do_not_count():
    # All draws at 95, but 4 of 20 are saturated: share 0.80, not met.
    r, names = _results(20, 95.0, tie_focal=[0.26] * 4 + [0.25] * 16)
    m = ca.summarize(r, names)["measures"]["M1_mean"]
    assert m["share_draws_percentile_ge_90_unsaturated"] == pytest.approx(0.80)
    assert m["share_draws_saturated"] == pytest.approx(0.20)
    assert m["percentile_criterion"] == "inconclusive"
    # A tie share of exactly 0.25 is not saturated.
    r, names = _results(20, 95.0, tie_focal=0.25)
    assert ca.summarize(r, names)["measures"]["M1_mean"]["percentile_criterion"] == "met"


def test_summarize_locality_and_overall_rule():
    r, names = _results(20, 95.0, beaten=[5] * 17 + [4] * 3)
    s = ca.summarize(r, names)
    assert s["measures"]["M3"]["locality_criterion"] == "met"
    assert s["primary_measures_meeting_both_criteria"] == 3
    r, names = _results(20, 95.0, beaten=[5] * 16 + [4] * 4)
    s = ca.summarize(r, names)
    assert s["measures"]["M3"]["locality_criterion"] == "not met"
    assert s["connectivity_distinguishes_location"] is False
    # Two of three primary measures suffice; one does not.
    r, names = _results(20, 95.0)
    mi = {name: j for j, (name, _) in enumerate(ca.MEASURES)}
    for d in r:
        d["pct"][0, mi["M2"]] = 50.0
    assert ca.summarize(r, names)["connectivity_distinguishes_location"] is True
    for d in r:
        d["pct"][0, mi["M3"]] = 50.0
    s = ca.summarize(r, names)
    assert s["primary_measures_meeting_both_criteria"] == 1
    assert s["connectivity_distinguishes_location"] is False
    # Secondary measures never count.
    r, names = _results(20, 50.0)
    for d in r:
        for nm in ("M1_max", "M3_mean7", "M3_max", "M1_mean_straight"):
            d["pct"][0, mi[nm]] = 99.0
    assert ca.summarize(r, names)["primary_measures_meeting_both_criteria"] == 0


def test_domain_check_covers_every_measure():
    names = ["Poverty Point", "Memphis"]
    ref = {"percentile": {n: {m: 50.0 for m, _ in ca.MEASURES} for n in names}}
    import copy
    ok = copy.deepcopy(ref); ok["percentile"]["Memphis"]["M3_max"] = 51.0
    assert ca.domain_check(ref, ok, names)["passes"] is True
    bad = copy.deepcopy(ref); bad["percentile"]["Memphis"]["M3_max"] = 51.5
    c = ca.domain_check(ref, bad, names)
    assert c["passes"] is False and c["max_abs_shift"] == pytest.approx(1.5)
    bad = copy.deepcopy(ref); bad["percentile"]["Poverty Point"]["M2_straight"] = 48.0
    assert ca.domain_check(ref, bad, names)["passes"] is False


def test_displaced_sources_are_redrawn_onto_land(synthetic):
    tr = synthetic["tr"]
    world = shapely.box(-5e6, -5e6, 5e6, 5e6)
    # No land east of longitude -90 south of latitude 40: the steatite point
    # (-82.5, 35) is about nine standard deviations from land and cannot be
    # placed.
    x0, y1 = tr.transform(-90.0, 40.0)
    inp = dict(synthetic, mainland=shapely.difference(world, shapely.box(x0, -5e6, 5e6, y1)))
    with pytest.raises(RuntimeError):
        ca.draw_parameters(inp, 3, 1)
    # Water north of latitude 45 and east of a line 22 km east of the copper
    # point (-88.3, 47.2): many 75 km displacements of that point fall in
    # water and are redrawn. The other three points are far from the water.
    xc, _ = tr.transform(-88.0, 47.2)
    _, yc = tr.transform(-88.0, 45.0)
    inp = dict(synthetic, mainland=shapely.difference(world, shapely.box(xc, yc, 5e6, 5e6)))
    draws = ca.draw_parameters(inp, 100, 3)
    src = np.array([d["sources"] for d in draws])
    sx, sy = tr.transform(src[:, :, 0], src[:, :, 1])
    assert shapely.contains_xy(inp["mainland"], sx, sy).all()
    # Every other input is the same as without the rule.
    free = ca.draw_parameters(dict(synthetic, mainland=world), 100, 3)
    assert [d["m"] for d in draws] == [d["m"] for d in free]
    assert [d["sites"] for d in draws] == [d["sites"] for d in free]
    moved = (np.array([d["sources"] for d in free]) != src).any(axis=2)
    assert moved[:, 0].sum() > 10 and not moved[:, 1:].any()


def test_arkansas_scenarios_modify_the_real_reach_table():
    import json
    base = ca.load_inputs()
    spec = json.loads((ca.DATA / "arkansas_stage2.json").read_text())
    link = spec["arkansas_link_reach"]["hyriv_id"]
    chain = [r["hyriv_id"] for r in spec["bartholomew_chain"]]
    R0 = base["reaches"]
    ctl = ca.apply_scenario(base, "arkansas_control")["reaches"]
    add = ca.apply_scenario(base, "arkansas_stage2_added")["reaches"]
    rep = ca.apply_scenario(base, "arkansas_stage2_replaced")["reaches"]
    # Control: same reaches; the Arkansas basin shrinks to the reaches above
    # Pine Bluff; other basins are untouched.
    assert len(ctl) == len(R0)
    b0, b1 = R0["basin"].to_numpy(), ctl["basin"].to_numpy()
    assert ((b1 == 5) <= (b0 == 5)).all() and 0 < (b1 == 5).sum() < (b0 == 5).sum()
    assert (b1[b0 != 5] == b0[b0 != 5]).all()
    assert ctl.loc[ctl["hyriv_id"] == link, "basin"].item() == 5
    lower = ctl[ctl["hyriv_id"].isin(spec["modern_lower_arkansas"])]
    assert len(lower) == len(spec["modern_lower_arkansas"]) and (lower["basin"] == 0).all()
    # Added: the whole bayou is present at the Pine Bluff discharge, outside
    # every basin, and is joined to the Pine Bluff reach.
    a = add.set_index("hyriv_id")
    assert set(chain) <= set(a.index)
    assert (a.loc[chain, "dis_av_cms"] == spec["arkansas_link_reach"]["dis_av_cms"]).all()
    assert (a.loc[chain, "basin"] == 0).all()
    assert len(add) > len(R0) and len(add) - len(R0) == (~pd.Series(chain).isin(R0["hyriv_id"])).sum() + 2
    assert set(spec["modern_lower_arkansas"]) <= set(a.index)
    assert not set(spec["modern_lower_arkansas"]) & set(rep["hyriv_id"])
    assert (add["basin"] == 5).sum() == (b1 == 5).sum() == (rep["basin"] == 5).sum()
    # River distance from the Pine Bluff reach to the mouth of the bayou is
    # the link plus the bayou, to within the last reach's own length.
    keep = add["hyriv_id"].isin(chain + [link, 99000001, 99000002]).to_numpy()
    r = add[keep].reset_index(drop=True)
    g = cn.build_graph(reach_id=r["hyriv_id"].to_numpy(), next_down=r["next_down"].to_numpy(),
                       length_km=r["length_km"].to_numpy(), reach_lon=r["lon"].to_numpy(),
                       reach_lat=r["lat"].to_numpy(),
                       reach_xy=np.column_stack(base["tr"].transform(r["lon"].to_numpy(), r["lat"].to_numpy())),
                       lake=np.zeros(len(r), int), coast_km=np.full(len(r), 999.0),
                       land_lon=[], land_lat=[], land_xy=np.empty((0, 2)),
                       special_lon=[], special_lat=[], special_xy=np.empty((0, 2)), m=1e6, w=1.0)
    i = int(np.flatnonzero(r["hyriv_id"] == link)[0]); j = int(np.flatnonzero(r["hyriv_id"] == chain[0])[0])
    d = cn.distances_from(g, [i])[0][j]
    gap = 1.3 * spec["arkansas_link_reach"]["km_to_head"]
    assert d == pytest.approx(gap + spec["bartholomew_length_km"], abs=0.5)


def test_floodfree_restriction_ranks_among_restricted_candidates_only(synthetic):
    inp = synthetic
    R = inp["reaches"]
    # Trunk reaches (ids 1 to 16) are in the valley; even ids lie 1.5 km
    # from flood-free ground, odd ids 8 km. Tributaries are outside it.
    trunk = R["hyriv_id"] <= 16
    R["in_valley"] = trunk.astype(int)
    R["floodfree_km"] = np.where(trunk, np.where(R["hyriv_id"] % 2 == 0, 1.5, 8.0), np.nan)
    p = ca.fixed_parameters(inp, 5.0, 15.0, 2.0, 400.0, "t")
    out = ca.run_draw(p, fields=True)
    f = out["fields"]
    mi = {name: j for j, (name, _) in enumerate(ca.MEASURES)}
    a = ca.assemble(p)
    ids = a["r"]["hyriv_id"].to_numpy()
    assert ca.FLOODFREE_KM == (2.0, 1.0, 5.0)
    sel = (ids <= 16) & (ids % 2 == 0)
    assert out["n_ff"].tolist() == [int(sel.sum()), 0, int(sel.sum())]
    assert out["len_ff"][0] == pytest.approx(f["weight"][sel].sum())
    assert np.isnan(out["pct_ff"][1]).all()                 # no candidate within 1 km
    for name, lower in ca.MEASURES:
        j = mi[name]
        for i in range(out["val"].shape[0]):
            x = out["val"][i, j]
            v, w = f[name][sel], f["weight"][sel]
            worse = w[v > x].sum() if lower else w[v < x].sum()
            expect = 100.0 * (worse + 0.5 * w[v == x].sum()) / w.sum()
            assert out["pct_ff"][0, i, j] == pytest.approx(expect)
            assert out["pct_ff"][2, i, j] == pytest.approx(expect)
    # The unrestricted percentiles are not changed by the added columns.
    R2 = R.drop(columns=["in_valley", "floodfree_km"])
    inp["reaches"] = R2
    base = ca.run_draw(p)
    assert np.array_equal(base["pct"], out["pct"]) and base["n_ff"].tolist() == [0, 0, 0]
    s = ca.summarize_floodfree([out, out], ca.point_names(inp))
    m = s["by_distance"]["2"]["measures"]["M3"]
    assert m["focal_percentile_median"] == pytest.approx(out["pct_ff"][0, 0, mi["M3"]])
    assert s["by_distance"]["2"]["n_candidates_median"] == sel.sum()


# ---- Exploratory test 2 (design section 14) ----

def test_percentile_outcome_decision_table():
    n = 400
    ok = ca.percentile_outcome(np.full(n, 95.0), np.zeros(n))
    assert ok["outcome"] == "met" and ok["pass_share"] == 1.0
    # Boundary: exactly 85% of all draws pass.
    x = np.r_[np.full(340, 95.0), np.full(60, 80.0)]
    assert ca.percentile_outcome(x, np.zeros(n))["outcome"] == "met"
    x = np.r_[np.full(339, 95.0), np.full(61, 80.0)]
    assert ca.percentile_outcome(x, np.zeros(n))["outcome"] == "inconclusive"
    assert ca.percentile_outcome(np.full(n, 74.9), np.zeros(n))["outcome"] == "failed"
    assert ca.percentile_outcome(np.full(n, 75.0), np.zeros(n))["outcome"] == "inconclusive"
    # Audit example: 40 unsaturated passes and 360 saturated draws at the
    # midpoint percentile of 50. The share over all draws is 0.1, and the
    # outcome is "cannot discriminate", not "failed".
    x = np.r_[np.full(40, 95.0), np.full(360, 50.0)]
    tie = np.r_[np.zeros(40), np.ones(360)]
    r = ca.percentile_outcome(x, tie)
    assert r["pass_share"] == pytest.approx(0.1) and r["median"] == 50.0
    assert r["outcome"] == "cannot discriminate"
    assert ca.percentile_outcome(np.full(n, 50.0), np.ones(n))["outcome"] == "cannot discriminate"
    # Exactly a quarter of draws saturated is not more than a quarter: the
    # saturated draws lose and the other rules apply.
    x = np.full(n, 95.0)
    tie = np.r_[np.ones(100), np.zeros(300)]
    r = ca.percentile_outcome(x, tie)
    assert r["pass_share"] == pytest.approx(0.75) and r["outcome"] == "inconclusive"
    # A tie share exactly at the threshold does not saturate a draw.
    assert ca.percentile_outcome(x, np.full(n, ca.SATURATION))["outcome"] == "met"


def test_equal_access_conclusion_table():
    c = ca.equal_access_conclusion
    for c2 in ("met", "not met"):
        for sens in (["met", "met"], ["failed", "met"], ["inconclusive", "cannot discriminate"]):
            assert c("cannot discriminate", c2, sens) == "cannot discriminate"
            assert c("failed", c2, sens) == "not supported"
            assert c("inconclusive", c2, sens) == "inconclusive"
    assert c("met", "not met", ["met", "met"]).startswith("not supported: flood-free trunk")
    assert c("met", "not met", ["failed", "met"]).startswith("not supported: flood-free trunk")
    assert c("met", "met", ["met", "failed"]).endswith("restriction distance")
    assert c("met", "met", ["failed", "inconclusive"]).endswith("restriction distance")
    for sens in (["met", "met"], ["inconclusive", "met"], ["cannot discriminate", "inconclusive"]):
        assert c("met", "met", sens) == "supported as an exploratory lead"
    with pytest.raises(ValueError):
        c("something else", "met", ["met", "met"])


def _fake_results(names, pct_focal, pct_other, val_focal, val_trunk, n=20):
    """Draw records with chosen values on the equal-access measure only."""
    mi = {name: j for j, (name, _) in enumerate(ca.MEASURES)}
    j = mi[ca.EA_MEASURE]
    f = names.index(ca.FOCAL)
    out = []
    for d in range(n):
        pct = np.full((3, len(names), len(ca.MEASURES)), 50.0)
        tie = np.zeros_like(pct)
        val = np.full((len(names), len(ca.MEASURES)), 500.0)
        pct[:, f, j] = pct_focal[d]
        for nm, x in pct_other.items():
            pct[:, names.index(nm), j] = x[d]
        val[f, j] = val_focal[d]
        for nm, x in val_trunk.items():
            val[names.index(nm), j] = x[d]
        out.append({"pct_ff": pct, "tie_ff": tie, "val": val, "n_ff": np.array([10, 5, 20]),
                    "ext_km": 10.0 + d, "ext_share": 0.1})
    return out


def test_summarize_equal_access_rules():
    names = ["Poverty Point", "Lower Jackson", "Insley", "Other"] + list(ca.COMPARATORS)
    n = 20
    ones = np.ones(n)
    # Focal passes the percentile rule in every draw. It is strictly below
    # Memphis and Natchez in every draw, and ties Baton Rouge in 4 draws:
    # ties do not pass, so the trunk share is 16/20 = 0.8 and is not met.
    br = np.r_[np.full(4, 100.0), np.full(16, 300.0)]
    res = _fake_results(names, 95 * ones, {"Lower Jackson": 94 * ones, "Insley": 80 * ones},
                        100 * ones, {"Memphis": 200 * ones, "Natchez": 150 * ones, "Baton Rouge": br})
    s = ca.summarize_equal_access(res, names)
    assert s["percentile_criterion"]["2"]["outcome"] == "met"
    assert s["trunk_criterion"]["share_draws_strictly_lower_than_all"] == pytest.approx(0.8)
    assert s["trunk_criterion"]["outcome"] == "not met"
    assert s["trunk_criterion"]["share_lower_than_each"]["Baton Rouge"] == pytest.approx(0.8)
    assert s["conclusion"].startswith("not supported: flood-free trunk")
    # Neighbors: paired median difference of 1 point (within the margin) and
    # 15 points (outside it).
    assert s["neighbors"]["Lower Jackson"] == {"median_paired_difference": 1.0, "not_distinguishable": True}
    assert s["neighbors"]["Insley"]["not_distinguishable"] is False
    assert s["locality_statement"] is True
    # Named points at or below the focal score: Baton Rouge ties in 4 draws.
    e = s["extent"]["named_points_share_draws_at_or_below_focal"]
    assert e["Baton Rouge"] == pytest.approx(0.2) and e["Memphis"] == 0.0 and "Poverty Point" not in e
    assert s["extent"]["km_at_or_below_focal"]["median"] == pytest.approx(19.5)
    # All three trunk points beaten in 17 of 20 draws: met, and supported.
    br = np.r_[np.full(3, 90.0), np.full(17, 300.0)]
    res = _fake_results(names, 95 * ones, {"Lower Jackson": 92.9 * ones},
                        100 * ones, {"Memphis": 200 * ones, "Natchez": 150 * ones, "Baton Rouge": br})
    s = ca.summarize_equal_access(res, names)
    assert s["trunk_criterion"]["outcome"] == "met" and s["conclusion"] == "supported as an exploratory lead"
    assert s["neighbors"]["Lower Jackson"]["not_distinguishable"] is False and s["locality_statement"] is False
    # The paired statistic is not the difference of medians. Paired
    # differences here are +1 in 8 draws, -10 in 3, and +30 in 9, with a
    # median of +1, while the two medians differ by 90 - 60 = 30.
    foc = np.r_[np.full(8, 50.0), np.full(12, 90.0)]
    lj = np.r_[np.full(8, 49.0), np.full(3, 100.0), np.full(9, 60.0)]
    res = _fake_results(names, foc, {"Lower Jackson": lj}, 100 * ones,
                        {"Memphis": 200 * ones, "Natchez": 150 * ones, "Baton Rouge": 300 * ones})
    s = ca.summarize_equal_access(res, names)
    assert np.median(foc) - np.median(lj) == pytest.approx(30.0)
    assert s["neighbors"]["Lower Jackson"]["median_paired_difference"] == pytest.approx(1.0)
    assert s["neighbors"]["Lower Jackson"]["not_distinguishable"] is True


def test_extent_on_synthetic_network(synthetic):
    inp = synthetic
    R = inp["reaches"]
    trunk = R["hyriv_id"] <= 16
    R["in_valley"] = trunk.astype(int)
    R["floodfree_km"] = np.where(trunk, np.where(R["hyriv_id"] % 2 == 0, 1.5, 8.0), np.nan)
    p = ca.fixed_parameters(inp, 5.0, 15.0, 2.0, 400.0, "t")
    out = ca.run_draw(p, fields=True)
    f = out["fields"]
    mi = {name: j for j, (name, _) in enumerate(ca.MEASURES)}
    ids = ca.assemble(p)["r"]["hyriv_id"].to_numpy()
    sel = (ids <= 16) & (ids % 2 == 0)
    x = out["val"][0, mi["M3_max"]]                       # Poverty Point is point 0
    good = sel & (f["M3_max"] <= x)
    assert 0 < good.sum() < sel.sum()                      # the case is not trivial
    assert out["ext_km"] == pytest.approx(f["weight"][good].sum())
    assert out["ext_share"] == pytest.approx(f["weight"][good].sum() / f["weight"][sel].sum())
    names = ca.point_names(inp)
    s = ca.summarize_equal_access([out, out], names)
    j = mi["M3_max"]
    assert s["percentile_criterion"]["2"]["median"] == pytest.approx(out["pct_ff"][0, 0, j])
    assert s["percentile_criterion"]["1"]["median"] != s["percentile_criterion"]["1"]["median"]   # nan: empty set
    v = out["val"][:, j]
    expect = all(v[0] < v[names.index(n)] for n in ca.EA_TRUNK)
    assert s["trunk_criterion"]["share_draws_strictly_lower_than_all"] == float(expect)


def test_scenario_added_reaches_are_never_persistent_candidates():
    import json
    base = ca.load_inputs()
    assert not base["reaches"]["in_valley"].isna().any()
    spec = json.loads((ca.DATA / "arkansas_stage2.json").read_text())
    known = set(base["reaches"]["hyriv_id"])
    for name in ("arkansas_stage2_added", "arkansas_stage2_replaced"):
        R = ca.apply_scenario(base, name)["reaches"]
        assert not R["in_valley"].isna().any()
        added = ~R["hyriv_id"].isin(known)
        assert added.sum() >= 2 and (R.loc[added, "in_valley"] == 0).all()
        # Reaches of the bayou that the modern table already holds keep
        # their own classification.
        kept = R["hyriv_id"].isin([r["hyriv_id"] for r in spec["bartholomew_chain"]]) & ~added
        merged = R.loc[kept, ["hyriv_id", "in_valley"]].merge(
            base["reaches"][["hyriv_id", "in_valley"]], on="hyriv_id", suffixes=("", "_base"))
        assert (merged["in_valley"] == merged["in_valley_base"]).all()
    rep = ca.apply_scenario(base, "arkansas_stage2_replaced")["reaches"]
    assert not set(spec["modern_lower_arkansas"]) & set(rep["hyriv_id"])


def test_extent_counts_ties_and_only_selected_candidates():
    v = np.array([1.0, 2.0, 2.0, 3.0, 0.5])
    w = np.array([10.0, 20.0, 30.0, 40.0, 50.0])
    sel = np.array([True, True, True, True, False])
    km, share = ca.extent_at_or_below(v, w, sel, 2.0)
    assert km == 60.0 and share == pytest.approx(0.6)       # the two ties count; the unselected one does not
    assert ca.extent_at_or_below(v, w, sel, 0.9) == (0.0, 0.0)


# ---- Fixtures added after the build audit of 2026-11-19 (F1, F2) ----

def _records(names, n, pct=None, tie=None, val=None, ext=None, base_pct=50.0):
    """Draw records. pct and tie map (distance index, point, measure) to an
    array over draws; val maps (point, measure) to an array over draws."""
    mi = {name: j for j, (name, _) in enumerate(ca.MEASURES)}
    out = []
    for d in range(n):
        P = np.full((3, len(names), len(ca.MEASURES)), base_pct)
        T = np.zeros_like(P)
        V = np.full((len(names), len(ca.MEASURES)), 500.0)
        for (k, nm, m), x in (pct or {}).items():
            P[k, names.index(nm), mi[m]] = x[d]
        for (k, nm, m), x in (tie or {}).items():
            T[k, names.index(nm), mi[m]] = x[d]
        for (nm, m), x in (val or {}).items():
            V[names.index(nm), mi[m]] = x[d]
        e = ext[d] if ext is not None else (1.0, 0.1)
        out.append({"pct_ff": P, "tie_ff": T, "val": V, "n_ff": np.array([10, 5, 20]),
                    "ext_km": e[0], "ext_share": e[1]})
    return out


# Poverty Point is deliberately not the first name.
EA_NAMES = ["Other", "Insley", "Poverty Point", "Lower Jackson"] + list(ca.COMPARATORS)


def _trunk_ok(n):
    ones = np.ones(n)
    v = {("Poverty Point", "M3_max"): 100 * ones}
    v.update({(nm, "M3_max"): 200 * ones for nm in ca.EA_TRUNK})
    return v


def test_percentile_exactly_90_passes():
    r = ca.percentile_outcome(np.full(50, 90.0), np.zeros(50))
    assert r["pass_share"] == 1.0 and r["outcome"] == "met"
    assert ca.percentile_outcome(np.full(50, 89.999), np.zeros(50))["outcome"] == "inconclusive"


def test_summary_uses_each_distance_and_sensitivity_outcomes():
    n = 20
    ones = np.ones(n)
    assert ca.FLOODFREE_KM == (2.0, 1.0, 5.0)
    # Distinct outcomes at the three distances: met at 2 km (index 0),
    # failed at 1 km (index 1), inconclusive at 5 km (index 2).
    pct = {(0, "Poverty Point", "M3_max"): 95 * ones, (1, "Poverty Point", "M3_max"): 60 * ones,
           (2, "Poverty Point", "M3_max"): 80 * ones}
    s = ca.summarize_equal_access(_records(EA_NAMES, n, pct=pct, val=_trunk_ok(n)), EA_NAMES)
    c = s["percentile_criterion"]
    assert (c["2"]["outcome"], c["1"]["outcome"], c["5"]["outcome"]) == ("met", "failed", "inconclusive")
    assert (c["2"]["median"], c["1"]["median"], c["5"]["median"]) == (95.0, 60.0, 80.0)
    assert s["trunk_criterion"]["outcome"] == "met"
    assert s["conclusion"] == "not supported: the result depends on the restriction distance"
    # With neither sensitivity distance failed the same main result is supported.
    pct[(1, "Poverty Point", "M3_max")] = 80 * ones
    s = ca.summarize_equal_access(_records(EA_NAMES, n, pct=pct, val=_trunk_ok(n)), EA_NAMES)
    assert s["conclusion"] == "supported as an exploratory lead"
    # Saturation at the main distance only.
    tie = {(0, "Poverty Point", "M3_max"): ones}
    s = ca.summarize_equal_access(_records(EA_NAMES, n, pct=pct, tie=tie, val=_trunk_ok(n)), EA_NAMES)
    assert s["percentile_criterion"]["2"]["outcome"] == "cannot discriminate"
    assert s["percentile_criterion"]["5"]["outcome"] == "inconclusive"
    assert s["conclusion"] == "cannot discriminate"
    assert s["main_distance_km"] == 2.0
    assert s["points_median_percentile"]["Poverty Point"] == 95.0
    assert s["points_median_percentile"]["Other"] == 50.0


def test_checks_use_their_own_measures():
    n = 20
    ones = np.ones(n)
    pct = {(0, "Poverty Point", "M3_max"): 95 * ones, (0, "Poverty Point", "M1_max"): 40 * ones,
           (0, "Poverty Point", "M3_mean7"): 80 * ones,
           (2, "Poverty Point", "M1_max"): 99 * ones, (2, "Poverty Point", "M3_mean7"): 99 * ones}
    s = ca.summarize_equal_access(_records(EA_NAMES, n, pct=pct, val=_trunk_ok(n)), EA_NAMES)
    assert set(s["checks"]) == {"M1_max", "M3_mean7"}
    assert (s["checks"]["M1_max"]["median"], s["checks"]["M1_max"]["outcome"]) == (40.0, "failed")
    assert (s["checks"]["M3_mean7"]["median"], s["checks"]["M3_mean7"]["outcome"]) == (80.0, "inconclusive")


@pytest.mark.parametrize("lj_diff, ins_diff, lj_same, ins_same", [
    (2.0, -2.0, True, True),          # both exactly at the margin, either sign
    (2.01, 15.0, False, False),
    (-2.01, 0.0, False, True),        # Insley alone within the margin
    (0.5, -15.0, True, False),        # a large negative difference is distinguishable
])
def test_neighbor_margin_sign_distance_and_locality(lj_diff, ins_diff, lj_same, ins_same):
    n = 20
    ones = np.ones(n)
    pct = {(0, "Poverty Point", "M3_max"): 70 * ones,
           (0, "Lower Jackson", "M3_max"): (70 - lj_diff) * ones,
           (0, "Insley", "M3_max"): (70 - ins_diff) * ones,
           # Other distances carry values that would give a different answer.
           (1, "Poverty Point", "M3_max"): 10 * ones, (2, "Poverty Point", "M3_max"): 99 * ones,
           (1, "Lower Jackson", "M3_max"): 60 * ones, (2, "Lower Jackson", "M3_max"): 60 * ones,
           (1, "Insley", "M3_max"): 60 * ones, (2, "Insley", "M3_max"): 60 * ones}
    s = ca.summarize_equal_access(_records(EA_NAMES, n, pct=pct, val=_trunk_ok(n)), EA_NAMES)
    nb = s["neighbors"]
    assert nb["Lower Jackson"]["median_paired_difference"] == pytest.approx(lj_diff)
    assert nb["Insley"]["median_paired_difference"] == pytest.approx(ins_diff)
    assert nb["Lower Jackson"]["not_distinguishable"] is lj_same
    assert nb["Insley"]["not_distinguishable"] is ins_same
    assert s["locality_statement"] is lj_same           # Lower Jackson alone decides


def test_extent_quantiles_and_trunk_rows_with_reordered_names():
    n = 21
    ones = np.ones(n)
    ext = [(float(d), d / 100.0) for d in range(n)]                  # 0..20 km, shares 0..0.20
    val = _trunk_ok(n)
    # Poverty Point is lower than Memphis and Natchez throughout and lower
    # than Baton Rouge in 18 of 21 draws. "Other" is at or below it always.
    val[("Baton Rouge", "M3_max")] = np.r_[np.full(3, 50.0), np.full(18, 200.0)]
    val[("Other", "M3_max")] = 100 * ones
    val[("Insley", "M3_max")] = 101 * ones
    s = ca.summarize_equal_access(_records(EA_NAMES, n, val=val, ext=ext), EA_NAMES)
    e = s["extent"]
    assert e["km_at_or_below_focal"] == {"median": 10.0, "p5": 1.0, "p95": 19.0}
    assert e["share_of_persistent_length"]["p5"] == pytest.approx(0.01)
    assert e["share_of_persistent_length"]["p95"] == pytest.approx(0.19)
    named = e["named_points_share_draws_at_or_below_focal"]
    assert named["Other"] == 1.0 and named["Insley"] == 0.0 and named["Baton Rouge"] == pytest.approx(3 / 21)
    assert s["trunk_criterion"]["share_draws_strictly_lower_than_all"] == pytest.approx(18 / 21)
    assert s["trunk_criterion"]["outcome"] == "met"       # 0.857 >= 0.85
    assert s["trunk_criterion"]["share_lower_than_each"] == {"Memphis": 1.0, "Natchez": 1.0,
                                                              "Baton Rouge": pytest.approx(18 / 21)}


@pytest.fixture()
def synthetic_reordered(synthetic):
    """The synthetic network with Poverty Point as the second site and with
    persistent sets that differ between 2 km and 5 km."""
    inp = synthetic
    inp["site_names"] = ["Other", "Poverty Point"]
    inp["site_coords"] = inp["site_coords"][::-1].copy()
    inp["site_precision"] = inp["site_precision"][::-1].copy()
    R = inp["reaches"]
    trunk = R["hyriv_id"] <= 16
    R["in_valley"] = trunk.astype(int)
    R["floodfree_km"] = np.where(trunk, np.where(R["hyriv_id"] % 2 == 0, 1.5, 4.0), np.nan)
    return inp


def test_extent_uses_main_distance_and_focal_row(synthetic_reordered):
    inp = synthetic_reordered
    p = ca.fixed_parameters(inp, 5.0, 15.0, 2.0, 400.0, "t")
    out = ca.run_draw(p, fields=True)
    f = out["fields"]
    names = ca.point_names(inp)
    assert names.index("Poverty Point") == 1
    mi = {name: j for j, (name, _) in enumerate(ca.MEASURES)}
    ids = ca.assemble(p)["r"]["hyriv_id"].to_numpy()
    sel2 = (ids <= 16) & (ids % 2 == 0)
    sel5 = ids <= 16
    assert out["n_ff"].tolist() == [int(sel2.sum()), 0, int(sel5.sum())]
    x_pp = out["val"][1, mi["M3_max"]]
    x_other = out["val"][0, mi["M3_max"]]
    assert x_pp != x_other
    w = f["weight"]
    want = w[sel2 & (f["M3_max"] <= x_pp)].sum()
    assert out["ext_km"] == pytest.approx(want)
    # The same quantity at 5 km, or for the other site, is a different number.
    assert want != pytest.approx(w[sel5 & (f["M3_max"] <= x_pp)].sum())
    assert want != pytest.approx(w[sel2 & (f["M3_max"] <= x_other)].sum())
    assert out["ext_share"] == pytest.approx(want / w[sel2].sum())


def test_scenario_candidates_require_modern_discharge(synthetic, tmp_path, monkeypatch):
    """Build audit F1: a reach whose discharge a scenario raises for routing
    is not a persistent candidate unless its modern discharge meets the
    navigability cutoff."""
    import json
    inp = synthetic
    R = inp["reaches"]
    R["in_valley"] = 1
    R["floodfree_km"] = 0.5
    # Reach 900 (modern discharge 6) and tributary reach 105 (discharge 20)
    # form the scenario chain with one reach not in the modern table.
    spec = {"bartholomew_chain": [
                {"hyriv_id": 105, "next_down": 9, "length_km": 85.0, "dis_av_cms": 20.0, "lon": -91.0, "lat": 33.5},
                {"hyriv_id": 900, "next_down": 105, "length_km": 40.0, "dis_av_cms": 6.0, "lon": -91.6, "lat": 33.9},
                {"hyriv_id": 901, "next_down": 900, "length_km": 30.0, "dis_av_cms": 2.0, "lon": -91.8, "lat": 34.2}],
            "bartholomew_head": {"hyriv_id": 901, "lon": -92.0, "lat": 34.5},
            "arkansas_link_reach": {"hyriv_id": 204, "lon": -92.2, "lat": 35.0, "dis_av_cms": 100.0},
            "modern_lower_arkansas": [104]}
    (tmp_path / "arkansas_stage2.json").write_text(json.dumps(spec))
    monkeypatch.setattr(ca, "DATA", tmp_path)
    base_ids = set(R["hyriv_id"])

    def persistent(name, q):
        mod = ca.apply_scenario(inp, name) if name else inp
        monkeypatch.setattr(ca, "_INPUTS", mod)
        p = ca.fixed_parameters(mod, 5.0, q, 2.0, 400.0, "t")
        out = ca.run_draw(p)
        routed = set(ca.assemble(p)["r"]["hyriv_id"])
        monkeypatch.setattr(ca, "_INPUTS", inp)
        return int(out["n_ff"][0]), routed

    n_modern, routed_modern = persistent(None, 15.0)
    assert 900 not in routed_modern and n_modern == len(R) - 1          # 900 is below the cutoff
    n_ctl, _ = persistent("arkansas_control", 15.0)
    n_add, routed_add = persistent("arkansas_stage2_added", 15.0)
    n_rep, routed_rep = persistent("arkansas_stage2_replaced", 15.0)
    # The promoted and appended reaches are routed but are not candidates.
    assert {900, 901, 99000001, 99000002} <= routed_add
    assert n_ctl == n_modern and n_add == n_modern
    assert 104 not in routed_rep and n_rep == n_modern - 1
    # At a cutoff the reach meets on its modern discharge it is a candidate
    # with or without the scenario; the appended reaches never are.
    n_modern5, _ = persistent(None, 5.0)
    n_add5, routed_add5 = persistent("arkansas_stage2_added", 5.0)
    assert n_modern5 == len(R) and n_add5 == n_modern5
    assert len(routed_add5 - base_ids) == 3
