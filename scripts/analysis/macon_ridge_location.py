"""Macon Ridge Test A: location score (first stage).

Design: docs/superpowers/specs/2026-11-19-macon-ridge-locality-design.md,
section 4, version 2 with build amendments. Reads the cache written by
macon_ridge_prepare.py.

Measures (higher is better), within a circle of radius r:
  E1  terrace edge length (km): U/Holocene boundary, plus the valley margin
      facing Holocene units when land outside the valley (O) counts as U;
  E2  Shannon index of the areas of U, B, C, P, S (known area only);
  E3  number of river backbones (build amendment 1) with a reach of mean
      discharge >= t within r.

Decision rule (applied under each O treatment): met if in at least 85% of
draws Poverty Point and Lower Jackson are both at or above the 90th
percentile in the same draw; failed if Poverty Point's median percentile is
below 75; otherwise inconclusive. High-scoring only if met under both.

Under the unknown treatment, circles with no known mapped area are left out
of that draw's population (build audit F1). Sites outside the population are
reported as labeled external comparisons (F9). If the connectivity cache
from macon_ridge_connectivity.py exists, the exploratory second stage is
computed for each draw (F4).

Output: results/macon_ridge/test_a.json and results/macon_ridge/test_a_draws.npz

Run: .venv/bin/python scripts/analysis/macon_ridge_location.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.stats import rankdata, spearmanr

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "results/macon_ridge/cache/test_a_inputs.npz"
CONN = ROOT / "results/macon_ridge/cache/test_a_connectivity.npz"
OUT = ROOT / "results/macon_ridge"
SEED = 20261119
N_DRAWS = 400
R_RANGE = (5.0, 25.0)
T_RANGE = (0.5, 5.0)
T_DEFAULT = float(np.sqrt(T_RANGE[0] * T_RANGE[1]))   # build amendment 4
R_DEFAULT = 10.0
RHO_MAX = 0.8
TREATMENTS = ("upland", "unknown")
FOCAL = ("Poverty Point", "Lower Jackson")


class Inputs:
    def __init__(self, path=CACHE):
        z = np.load(path, allow_pickle=True)
        self.px, self.py = z["px"], z["py"]
        self.plon, self.plat = z["plon"], z["plat"]
        self.npop = self.px.size
        self.sites = [str(s) for s in z["site_names"]]
        self.radii = z["radii_km"]
        self.alay = [str(s) for s in z["area_layers"]]
        self.elay = [str(s) for s in z["edge_layers"]]
        self.area, self.edge = z["area"], z["edge"]
        self.e3_pt, self.e3_bb = z["e3_pt"], z["e3_bb"]
        self.e3_dist, self.e3_dis = z["e3_dist"], z["e3_dis"]
        self.nall = self.area.shape[2]
        self.nbb = int(self.e3_bb.max()) + 1 if self.e3_bb.size else 1

    def ri(self, r_km):
        i = int(np.flatnonzero(np.isclose(self.radii, r_km))[0])
        return i


def measures(inp: Inputs, r_km: float, rt_to_c: bool, t: float, treatment: str):
    """E1, E2, E3 for every population point and site (arrays of length nall),
    the known area, and the secondary areas (B + C, and U)."""
    ri = inp.ri(r_km)
    A = {k: inp.area[ri, i].astype(np.float64) for i, k in enumerate(inp.alay)}
    U = A["U"] + (A["O"] if treatment == "upland" else 0.0)
    C = A["C"] + (A["RT"] if rt_to_c else 0.0)
    P = A["P"] + (0.0 if rt_to_c else A["RT"])
    parts = np.vstack([U, A["B"], C, P, A["S"]])
    tot = parts.sum(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(tot > 0, parts / tot, 0.0)
        e2 = -np.where(p > 0, p * np.log(p), 0.0).sum(axis=0)
    E = {k: inp.edge[ri, i].astype(np.float64) for i, k in enumerate(inp.elay)}
    e1 = E["E_int"] + (E["E_margin"] if treatment == "upland" else 0.0)
    e3 = e3_count(inp, r_km * 1000.0, t)
    return np.vstack([e1, e2, e3]), tot, A["B"] + C, U


def population_mask(known, npop, treatment):
    """Build audit F1 (author decision 2026-11-19): under the unknown
    treatment a circle with no known mapped area carries no information.
    Returns a mask over every entry (population points, then sites): a
    population point outside it leaves that draw's population, and a site
    outside it receives no percentile (repair check 2026-11-19, F4)."""
    m = np.ones(known.size, bool)
    if treatment == "unknown":
        m &= known > 0
    return m


def e3_count(inp: Inputs, r_m: float, t: float):
    m = (inp.e3_dist <= r_m) & (inp.e3_dis >= t)
    key = inp.e3_pt[m].astype(np.int64) * inp.nbb + inp.e3_bb[m]
    pts = np.unique(key) // inp.nbb
    return np.bincount(pts, minlength=inp.nall).astype(np.float64)


def percentiles(values, member, npop, site_valid=None):
    """Midpoint-convention percentile of every entry against the population
    members (member: boolean mask over the first npop entries). Non-members
    of the population get NaN; sites (entries after npop) are ranked against
    the members unless site_valid marks them invalid or their value is NaN,
    in which case they get NaN. 100 is best (higher values are better)."""
    pop = values[:npop][member]
    n = pop.size
    out = np.full(values.size, np.nan)
    s = np.sort(pop)
    lo = np.searchsorted(s, values, side="left")
    hi = np.searchsorted(s, values, side="right")
    pct = 100.0 * (lo + 0.5 * (hi - lo)) / n
    out[:npop][member] = pct[:npop][member]
    out[npop:] = pct[npop:]
    if site_valid is not None:
        out[npop:][~np.asarray(site_valid, bool)] = np.nan
    out[np.isnan(values)] = np.nan
    return out


def component_groups(M, npop):
    """Redundancy check: Spearman among E1, E2, E3 over the population; pairs
    with |rho| >= 0.8 are merged (union-find)."""
    rho = spearmanr(M[:, :npop], axis=1).statistic
    parent = list(range(3))

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i

    for i in range(3):
        for j in range(i + 1, 3):
            if abs(rho[i, j]) >= RHO_MAX:
                parent[find(j)] = find(i)
    groups = {}
    for i in range(3):
        groups.setdefault(find(i), []).append(i)
    return np.asarray(rho), sorted(groups.values())


def composite(M, groups, member, npop, site_valid=None):
    """Measure percentiles; each component is the mean of its measures'
    percentiles, re-percentiled so that every component is on the same scale
    (build audit F9, author decision); the composite is the mean of the
    component percentiles, re-percentiled. Also returns the minimum component
    percentile (secondary form)."""
    pct = np.vstack([percentiles(M[i], member, npop, site_valid) for i in range(3)])
    comps = np.vstack([percentiles(pct[g].mean(axis=0), member, npop, site_valid) for g in groups])
    return percentiles(comps.mean(axis=0), member, npop, site_valid), pct, comps.min(axis=0)


def draw_inputs(n=N_DRAWS, seed=SEED):
    rng = np.random.default_rng(seed)
    r = np.exp(rng.uniform(np.log(R_RANGE[0]), np.log(R_RANGE[1]), n))
    r_q = np.clip(np.round(r * 2) / 2, R_RANGE[0], R_RANGE[1])        # amendment 3
    rt_to_c = rng.integers(0, 2, n).astype(bool)
    t = np.exp(rng.uniform(np.log(T_RANGE[0]), np.log(T_RANGE[1]), n))
    return r, r_q, rt_to_c, t


def outcome(pp, lj):
    """Decision rule (design section 4). A draw in which a focal site has no
    percentile (no known mapped area, unknown treatment) counts as not at or
    above 90; if Poverty Point has no percentile in any draw the outcome is
    undetermined (repair check F4)."""
    both = float(np.mean((pp >= 90) & (lj >= 90)))
    valid_pp = np.isfinite(pp)
    med = float(np.median(pp[valid_pp])) if valid_pp.any() else float("nan")
    if both >= 0.85:
        res = "met"
    elif not valid_pp.any():
        res = "undetermined (no known mapped area at Poverty Point)"
    elif med < 75:
        res = "failed"
    else:
        res = "inconclusive"
    return {"share_both_ge_90_same_draw": both, "pp_median": med,
            "pp_valid_draws": int(valid_pp.sum()), "lj_valid_draws": int(np.isfinite(lj).sum()),
            "lj_median": float(np.nanmedian(lj)) if np.isfinite(lj).any() else float("nan"),
            "pp_share_ge_90": float(np.mean(pp >= 90)), "lj_share_ge_90": float(np.mean(lj >= 90)),
            "median_paired_difference_lj_minus_pp": (float(np.nanmedian(lj - pp))
                                                     if np.isfinite(lj - pp).any() else float("nan")),
            "outcome": res}


def high_areas(inp, share, min_share=0.85):
    """Connected clusters (8-neighbour on the 1 km grid) of population points
    at or above the 90th percentile in at least min_share of draws."""
    gx = np.round(inp.px / 1000).astype(int)
    gy = np.round(inp.py / 1000).astype(int)
    gx0, gy0 = gx.min(), gy.min()
    grid = np.zeros((gy.max() - gy0 + 1, gx.max() - gx0 + 1), bool)
    sel = share >= min_share
    grid[gy[sel] - gy0, gx[sel] - gx0] = True
    lab, n = ndimage.label(grid, structure=np.ones((3, 3)))
    out = []
    pl = lab[gy - gy0, gx - gx0]
    for k in range(1, n + 1):
        m = pl == k
        if m.sum() < 5:
            continue
        out.append({"n_points_km2": int(m.sum()), "lon": float(inp.plon[m].mean()),
                    "lat": float(inp.plat[m].mean()),
                    "lon_range": [float(inp.plon[m].min()), float(inp.plon[m].max())],
                    "lat_range": [float(inp.plat[m].min()), float(inp.plat[m].max())]})
    return sorted(out, key=lambda d: -d["n_points_km2"])


def second_stage(comp, member, eligible, m3, site_m3, site_eligible, npop):
    """Exploratory combination with connectivity for one draw (design section
    4, second stage; build audit F4, repair check F2). The points of the draw
    are population members eligible in the paired connectivity draw, and BOTH
    the primary score and M3_max are re-ranked against those points, as the
    design specifies. M3_max is lower is better; eligible but unreachable
    points (inf) rank last. A site counts only if it meets the reach rule at
    its coordinates in that connectivity draw (site_eligible) and has a
    primary score. Returns the number of points, the share of them at or
    above the 90th percentile on both, and that membership for each site."""
    E = member & eligible
    cpct = percentiles(np.asarray(comp, float), E, npop)
    m3 = np.where(np.isnan(m3), np.inf, m3)
    vals = np.concatenate([-m3, -np.asarray(site_m3, float)])
    m3pct = percentiles(vals, E, npop)
    joint = (cpct[:npop] >= 90) & (m3pct[:npop] >= 90) & E
    share = joint.sum() / max(1, E.sum())
    site = (cpct[npop:] >= 90) & (m3pct[npop:] >= 90) & np.asarray(site_eligible, bool)
    return int(E.sum()), float(share), site


def _clean(o):
    """Replace non-finite floats so the JSON is standard (allow_nan=False)."""
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


def nanq(x, q):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(np.quantile(x, q)) if x.size else None


def main():
    inp = Inputs()
    npop = inp.npop
    z = np.load(CACHE, allow_pickle=True)
    eligible = dict(zip(inp.sites, z["site_eligible"].tolist()))
    site_idx = {s: npop + i for i, s in enumerate(inp.sites)}
    names = ["E1", "E2", "E3"]

    # Redundancy check at defaults under the primary treatment (amendment 7).
    M0, known0, _, _ = measures(inp, R_DEFAULT, False, T_DEFAULT, "upland")
    rho, groups = component_groups(M0, npop)
    group_names = ["+".join(names[i] for i in g) for g in groups]
    print("Spearman:", np.round(rho, 3).tolist(), "components:", group_names)

    conn = None
    if CONN.exists():
        cz = np.load(CONN, allow_pickle=True)
        conn = {"m3": cz["m3max"], "elig": cz["eligible"], "site_m3": cz["site_m3max"],
                "site_elig": cz["site_eligible"],
                "site_names": [str(s) for s in cz["site_names"]]}
        if conn["m3"].shape != (N_DRAWS, npop):
            raise SystemExit(f"connectivity cache shape {conn['m3'].shape} does not match ({N_DRAWS}, {npop})")

    r, r_q, rt_to_c, t = draw_inputs()
    res = {}
    store = {}
    for tr in TREATMENTS:
        ns = len(inp.sites)
        site_pct = np.zeros((N_DRAWS, ns))
        site_meas_pct = np.zeros((N_DRAWS, 3, ns))
        site_min_comp = np.zeros((N_DRAWS, ns))
        site_bc = np.zeros((N_DRAWS, ns))
        site_u = np.zeros((N_DRAWS, ns))
        sum_pct = np.zeros(npop)
        n_in = np.zeros(npop)
        n90 = np.zeros(npop)
        n_excluded = np.zeros(N_DRAWS, int)
        joint_share = np.full(N_DRAWS, np.nan)
        n_conn = np.zeros(N_DRAWS, int)
        site_joint = np.zeros((N_DRAWS, ns), bool)
        site_reach = np.zeros((N_DRAWS, ns), bool)
        for d in range(N_DRAWS):
            M, known, bc, u = measures(inp, float(r_q[d]), bool(rt_to_c[d]), float(t[d]), tr)
            valid = population_mask(known, npop, tr)
            member = valid[:npop]
            n_excluded[d] = npop - int(member.sum())
            comp, pct, cmin = composite(M, groups, member, npop, valid[npop:])
            site_pct[d] = comp[npop:]
            site_meas_pct[d] = pct[:, npop:]
            site_min_comp[d] = cmin[npop:]
            site_bc[d], site_u[d] = bc[npop:], u[npop:]
            ok = np.isfinite(comp[:npop])
            sum_pct[ok] += comp[:npop][ok]
            n_in += ok
            n90 += comp[:npop] >= 90
            if conn is not None:
                # Second stage (exploratory): points of this draw = population
                # members eligible in connectivity draw d; M3_max is lower is
                # better, unreachable points (inf) rank last.
                jj = [conn["site_names"].index(s) for s in inp.sites]
                sm3 = conn["site_m3"][d, jj]
                site_reach[d] = conn["site_elig"][d, jj]
                n_conn[d], joint_share[d], site_joint[d] = second_stage(
                    comp, member, conn["elig"][d], conn["m3"][d], sm3, site_reach[d], npop)
        pp = site_pct[:, inp.sites.index(FOCAL[0])]
        lj = site_pct[:, inp.sites.index(FOCAL[1])]
        share90 = n90 / np.maximum(n_in, 1)
        mean_pct = np.where(n_in > 0, sum_pct / np.maximum(n_in, 1), np.nan)
        res[tr] = {
            "decision": outcome(pp, lj),
            "population_points_excluded_no_known_area": {"min": int(n_excluded.min()),
                                                         "median": float(np.median(n_excluded)),
                                                         "max": int(n_excluded.max())},
            "sites": {s: {"in_population": bool(eligible[s]),
                          "role": ("focal" if s in FOCAL else
                                   "scored site" if eligible[s] else "external comparison (outside population)"),
                          "valid_draws": int(np.isfinite(site_pct[:, i]).sum()),
                          "median": nanq(site_pct[:, i], 0.5),
                          "share_ge_90": float(np.mean(site_pct[:, i] >= 90)),
                          "q05_q95": [nanq(site_pct[:, i], q) for q in (0.05, 0.95)],
                          "median_by_measure": {names[k]: nanq(site_meas_pct[:, k, i], 0.5) for k in range(3)},
                          "median_min_component_pct": nanq(site_min_comp[:, i], 0.5),
                          "median_area_B_plus_C_km2": float(np.median(site_bc[:, i])),
                          "median_area_U_km2": float(np.median(site_u[:, i]))}
                      for i, s in enumerate(inp.sites)},
            "share_of_population_ge_90_in_85pct_of_draws": float(np.mean(share90 >= 0.85)),
            "high_areas": high_areas(inp, share90),
        }
        if conn is not None:
            res[tr]["second_stage_exploratory"] = {
                "points_per_draw": {"min": int(n_conn.min()), "median": float(np.median(n_conn)),
                                    "max": int(n_conn.max())},
                "share_joint_top_decile": {"median": nanq(joint_share, 0.5), "q05": nanq(joint_share, 0.05),
                                           "q95": nanq(joint_share, 0.95)},
                "sites_share_of_draws_in_joint_top_decile": {s: float(site_joint[:, i].mean())
                                                             for i, s in enumerate(inp.sites)},
                "sites_share_of_draws_meeting_reach_rule": {s: float(site_reach[:, i].mean())
                                                            for i, s in enumerate(inp.sites)},
            }
        store[f"{tr}_site_pct"] = site_pct
        store[f"{tr}_mean_pct"] = mean_pct
        store[f"{tr}_share90"] = share90
        store[f"{tr}_n_excluded"] = n_excluded
        print(tr, json.dumps(res[tr]["decision"]))

    fixed = {}
    for tr in TREATMENTS:
        for rk in (5.0, 10.0, 25.0):
            M, known, bc, u = measures(inp, rk, False, T_DEFAULT, tr)
            valid = population_mask(known, npop, tr)
            member = valid[:npop]
            comp, pct, cmin = composite(M, groups, member, npop, valid[npop:])
            fixed[f"{tr}_r{rk:g}"] = {s: {"composite": float(comp[site_idx[s]]),
                                          **{names[k]: float(pct[k, site_idx[s]]) for k in range(3)},
                                          "min_component": float(cmin[site_idx[s]]),
                                          "raw": {names[k]: float(M[k, site_idx[s]]) for k in range(3)},
                                          "area_B_plus_C_km2": float(bc[site_idx[s]]),
                                          "area_U_km2": float(u[site_idx[s]])}
                                      for s in inp.sites}

    both_met = all(res[tr]["decision"]["outcome"] == "met" for tr in TREATMENTS)
    payload = {
        "generated_by": "scripts/analysis/macon_ridge_location.py",
        "design": "docs/superpowers/specs/2026-11-19-macon-ridge-locality-design.md (v2, build amendments 1-8, build audit 2026-11-19 repairs)",
        "seed": SEED, "n_draws": N_DRAWS, "population_size": int(npop),
        "redundancy_check": {"r_km": R_DEFAULT, "t_cms": T_DEFAULT, "riverTrack": "P", "treatment": "upland",
                             "spearman": np.round(rho, 4).tolist(), "measures": names,
                             "components": group_names},
        "draw_inputs_summary": {"r_quantized_km_quantiles": np.quantile(r_q, [0, 0.25, 0.5, 0.75, 1]).tolist(),
                                "share_riverTrack_to_C": float(rt_to_c.mean()),
                                "t_quantiles": np.quantile(t, [0, 0.5, 1]).tolist()},
        "second_stage_run": conn is not None,
        "results": res,
        "locality_high_scoring_under_both_treatments": both_met,
        "fixed_radius_table": fixed,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "test_a.json").write_text(json.dumps(_clean(payload), indent=2, allow_nan=False))
    np.savez_compressed(OUT / "test_a_draws.npz", r=r, r_q=r_q, rt_to_c=rt_to_c, t=t,
                        site_names=np.array(inp.sites), px=inp.px, py=inp.py, **store)
    print("high-scoring under both treatments:", both_met)


if __name__ == "__main__":
    main()
