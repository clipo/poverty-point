"""Macon Ridge Test C: alignment through Lower Jackson.

Design: docs/superpowers/specs/2026-11-19-macon-ridge-locality-design.md,
section 6 (version 2 with build amendments 9-11).

Statistic. For a set of footprints, d is the smallest, over straight lines,
of the largest line-to-footprint distance (zero where the line meets the
footprint). d* is the minimum of d over the 20 four-mound sets that contain
Lower Jackson.

Computation of d (amendment 9). A footprint is connected, so its projection
on the normal n(phi) of a line at angle theta (phi = theta + 90 deg) is the
interval [p - h(phi + 180), p + h(phi)], where p = n . centroid and h is the
support function of the footprint about its centroid. For fixed theta the
best offset is exact: d(theta) = max(0, (max_j a_j - min_j b_j) / 2). Only
theta is searched: a 0.5 deg grid over 180 deg; every grid angle whose value
minus a Lipschitz bound is no larger than the grid minimum is refined on a
0.005 deg grid and then by golden-section search. The Lipschitz constant of
a set is max over pairs of (D_ij + R_i + R_j) / 2 per radian, D the centroid
distance and R the circumradius about the centroid. The procedure replaces
the two-dimensional grid of the design with an exact reduction of the offset
dimension; the angular tolerance is below 0.35 m.

Models E and D, the validation runs, and the decision rule follow design
section 6. The Bayes factor coarsens d* to a 10 m window around the observed
value (amendment 11), not to the lower tail. Placement rules on the escarpment (amendment 10): a
footprint must lie on the same side of the escarpment as the mound's observed
footprint and must not cross it, unless the observed footprint itself crosses
it, in which case the crossing test is not applied to that mound.

Run: .venv/bin/python scripts/analysis/macon_ridge_alignment.py
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/macon_ridge"
FOOTPRINTS = ROOT / "data/lidar/macon_ridge_axis/footprints.geojson"
SAUCIER = ROOT / "data/geology/Saucier_Geomorph_shapefile/Saucier_Geomorph.shp"

LJ = "Lower Jackson"
NAMED_SET = ("B", "A", "E", LJ)
DELTA_MIN = 5.0                  # half-width w of the coarsening window (m)
SIGMA_TAU = (10.0, 25.0, 50.0)
N_SIM = 100_000
N_VALID = 2_000
PHI_HALF_DEG = 30.0
S_PAD = 1000.0
SEED = 20261120
# Amendment 13 (author decision 2026-11-19): Mound D is a Late Woodland or
# later mound over a ridge segment (Ortmann 2010:667, 674), so the primary
# inventory leaves it out; the seven-mound run is the sensitivity case.
PRIMARY_EXCLUDE = ("D",)

COARSE_DEG = 0.5
FINE_DEG = 0.005
GOLDEN_ITERS = 30
TABLE_DEG = 0.05


# ---------------------------------------------------------------- footprints
@dataclass
class Footprint:
    name: str
    poly: shapely.Polygon          # observed footprint
    centroid: np.ndarray           # (2,)
    rel: np.ndarray                # exterior vertices relative to centroid (V, 2)
    R: float                       # circumradius about the centroid
    table: np.ndarray              # support function at TABLE_DEG steps over 360 deg

    @classmethod
    def from_polygon(cls, name, poly):
        if poly.geom_type == "MultiPolygon":
            poly = max(poly.geoms, key=lambda g: g.area)
        c = np.array(poly.centroid.coords[0])
        rel = np.asarray(poly.exterior.coords)[:-1] - c
        hull = np.asarray(shapely.convex_hull(poly).exterior.coords)[:-1] - c
        psi = np.radians(np.arange(0.0, 360.0, TABLE_DEG))
        table = (hull @ np.vstack([np.cos(psi), np.sin(psi)])).max(axis=0)
        return cls(name, poly, c, rel, float(np.hypot(*hull.T).max()), table)

    def support(self, psi):
        """Support function in direction psi (radians), linear interpolation
        in the table (periodic)."""
        x = np.mod(np.degrees(psi), 360.0) / TABLE_DEG
        i0 = np.floor(x).astype(np.int64)
        f = x - i0
        n = self.table.size
        return self.table[i0 % n] * (1 - f) + self.table[(i0 + 1) % n] * f


def set_index(names):
    """The 20 four-mound sets containing Lower Jackson (indices into names)."""
    lj = names.index(LJ)
    others = [i for i in range(len(names)) if i != lj]
    return np.array([(lj,) + c for c in itertools.combinations(others, 3)], np.int64)


# --------------------------------------------------------------- statistic d
def _intervals(fps, idx, cent, alpha, theta):
    """a, b for footprints idx at angles theta.

    cent (N, M, 2), alpha (N, M) rotation of each footprint from its observed
    orientation, theta (N, K) or (K,). Returns a, b of shape (N, M, K)."""
    theta = np.broadcast_to(theta, (cent.shape[0], np.shape(theta)[-1])) if np.ndim(theta) == 1 else theta
    phi = theta[:, None, :] + np.pi / 2                       # (N, 1, K)
    p = cent[:, :, 0:1] * np.cos(phi) + cent[:, :, 1:2] * np.sin(phi)   # (N, M, K)
    a = np.empty_like(p)
    b = np.empty_like(p)
    for m, j in enumerate(idx):
        al = alpha[:, m:m + 1]
        b[:, m] = p[:, m] + fps[j].support(phi[:, 0] - al)
        a[:, m] = p[:, m] - fps[j].support(phi[:, 0] + np.pi - al)
    return a, b


def _d_sets(a, b, sets):
    """d(theta) for each set: a, b (N, M, K) over all footprints; sets (S, 4)."""
    A = a[:, sets, :].max(axis=2)          # (N, S, K)
    B = b[:, sets, :].min(axis=2)
    return np.maximum((A - B) / 2.0, 0.0)


def _lipschitz(fps, cent, sets):
    R = np.array([f.R for f in fps])
    D = np.linalg.norm(cent[:, :, None, :] - cent[:, None, :, :], axis=-1)   # (N, M, M)
    L = D + R[None, :, None] + R[None, None, :]
    out = np.zeros((cent.shape[0], len(sets)))
    for s, st in enumerate(sets):
        sub = L[:, st][:, :, st]
        out[:, s] = sub.reshape(cent.shape[0], -1).max(axis=1) / 2.0
    return out


def _eval_set_at(fps, cent_rows, alpha_rows, st, theta):
    """d for one set per row at angles theta (C, K)."""
    a, b = _intervals(fps, st, cent_rows[:, st], alpha_rows[:, st], theta)
    return np.maximum((a.max(axis=1) - b.min(axis=1)) / 2.0, 0.0)


def dstar(fps, cent, alpha, sets, return_arg=False):
    """Exact d* (tolerance < 0.35 m) for N configurations.

    cent (N, M, 2), alpha (N, M). Returns d* (N,), and optionally the set
    index and line angle (radians) attaining it."""
    N = cent.shape[0]
    th = np.radians(np.arange(0.0, 180.0, COARSE_DEG))
    a, b = _intervals(fps, range(len(fps)), cent, alpha, th)
    d = _d_sets(a, b, sets)                                   # (N, S, K)
    gmin = d.reshape(N, -1).min(axis=1)
    L = _lipschitz(fps, cent, sets)
    half = np.radians(COARSE_DEG) / 2
    cand = d - L[:, :, None] * half <= gmin[:, None, None] + 1e-9
    rows, ss, ks = np.nonzero(cand)
    best = gmin.copy()
    arg_set = np.zeros(N, np.int64)
    arg_th = np.zeros(N)
    flat = d.reshape(N, -1).argmin(axis=1)
    arg_set[:] = flat // th.size
    arg_th[:] = th[flat % th.size]
    if rows.size:
        fine_off = np.radians(np.arange(-COARSE_DEG / 2, COARSE_DEG / 2 + FINE_DEG / 2, FINE_DEG))
        refined = np.empty(rows.size)
        refined_th = np.empty(rows.size)
        for s in np.unique(ss):
            m = ss == s
            r = rows[m]
            t0 = th[ks[m]]
            T = t0[:, None] + fine_off[None, :]
            v = _eval_set_at(fps, cent[r], alpha[r], sets[s], T)
            j = v.argmin(axis=1)
            tc = T[np.arange(r.size), j]
            lo = tc - np.radians(FINE_DEG)
            hi = tc + np.radians(FINE_DEG)
            g = (np.sqrt(5) - 1) / 2
            x1 = hi - g * (hi - lo)
            x2 = lo + g * (hi - lo)
            f1 = _eval_set_at(fps, cent[r], alpha[r], sets[s], x1[:, None])[:, 0]
            f2 = _eval_set_at(fps, cent[r], alpha[r], sets[s], x2[:, None])[:, 0]
            for _ in range(GOLDEN_ITERS):
                left = f1 < f2                     # minimum lies in [lo, x2]
                hi = np.where(left, x2, hi)
                lo = np.where(left, lo, x1)
                newx = np.where(left, hi - g * (hi - lo), lo + g * (hi - lo))
                fn = _eval_set_at(fps, cent[r], alpha[r], sets[s], newx[:, None])[:, 0]
                x1, f1, x2, f2 = (np.where(left, newx, x2), np.where(left, fn, f2),
                                  np.where(left, x1, newx), np.where(left, f1, fn))
            xm = (lo + hi) / 2
            fm = _eval_set_at(fps, cent[r], alpha[r], sets[s], xm[:, None])[:, 0]
            vbest = np.minimum(v.min(axis=1), fm)
            refined[m] = vbest
            refined_th[m] = np.where(fm <= v.min(axis=1), xm, tc)
        order = np.lexsort((refined, rows))
        rows_o, ref_o, th_o, ss_o = rows[order], refined[order], refined_th[order], ss[order]
        first = np.ones(rows_o.size, bool)
        first[1:] = rows_o[1:] != rows_o[:-1]
        upd = ref_o[first] < best[rows_o[first]]
        rr = rows_o[first][upd]
        best[rr] = ref_o[first][upd]
        arg_set[rr] = ss_o[first][upd]
        arg_th[rr] = th_o[first][upd]
    if return_arg:
        return best, arg_set, arg_th
    return best


def k_statistic(fps, min_span=2000.0, step_deg=0.05):
    """Largest number of footprints one line meets, counting only lines whose
    outermost intersected footprints have centroids at least min_span apart
    along the line. Observed footprints only."""
    cent = np.array([f.centroid for f in fps])[None]
    alpha = np.zeros((1, len(fps)))
    th = np.radians(np.arange(0.0, 180.0, step_deg))
    a, b = _intervals(fps, range(len(fps)), cent, alpha, th)
    a, b = a[0], b[0]                                       # (M, K)
    along = cent[0] @ np.vstack([np.cos(th), np.sin(th)])   # (M, K)
    best, best_th, best_set = 0, None, ()
    for k in range(th.size):
        for c in np.concatenate([a[:, k], b[:, k]]):
            hit = (a[:, k] <= c + 1e-9) & (b[:, k] >= c - 1e-9)
            n = int(hit.sum())
            if n <= best:
                continue
            span = along[hit, k].max() - along[hit, k].min()
            if span >= min_span:
                best, best_th, best_set = n, float(np.degrees(th[k])), tuple(f.name for f, h in zip(fps, hit) if h)
    return best, best_th, best_set


# --------------------------------------------------------------- escarpment
class Escarpment:
    def __init__(self, line: shapely.LineString, ridge: shapely.Geometry, step=5.0):
        line = shapely.segmentize(line, step)
        L = line.length
        s = np.arange(0.0, L + 1e-9, step)
        P = np.array([line.interpolate(v).coords[0] for v in s])
        dP = np.gradient(P, s, axis=0)
        T = dP / np.linalg.norm(dP, axis=1, keepdims=True)
        Nrm = np.column_stack([-T[:, 1], T[:, 0]])
        # orient the normal toward the ridge
        mid = len(s) // 2
        test = P[mid] + 50.0 * Nrm[mid]
        if not ridge.contains(shapely.Point(*test)):
            Nrm = -Nrm
        self.line, self.s, self.P, self.T, self.N = line, s, P, T, Nrm
        self.length = L
        self.ang = np.unwrap(np.arctan2(T[:, 1], T[:, 0]))
        shapely.prepare(self.line)

    def at(self, s):
        P = np.column_stack([np.interp(s, self.s, self.P[:, 0]), np.interp(s, self.s, self.P[:, 1])])
        ang = np.interp(s, self.s, self.ang)
        T = np.column_stack([np.cos(ang), np.sin(ang)])
        N = np.column_stack([-T[:, 1], T[:, 0]])
        # keep the ridge-facing orientation of the stored normal
        flip = (N[:, 0] * np.interp(s, self.s, self.N[:, 0]) + N[:, 1] * np.interp(s, self.s, self.N[:, 1])) < 0
        N[flip] *= -1
        return P, T, N, ang

    def project(self, xy):
        xy = np.atleast_2d(xy)
        s0 = shapely.line_locate_point(self.line, shapely.points(xy))
        P, T, N, ang = self.at(s0)
        h = ((xy - P) * N).sum(axis=1)
        return s0, h, ang

    def mean_angle(self, bounds=None):
        """Axial mean of the tangent direction, weighted by arc length (the
        line is sampled at equal steps). With bounds (minx, miny, maxx, maxy),
        only the part of the line inside the documented window counts (build
        audit F3); geometry outside it is kept for placement and smoothing."""
        keep = np.ones(self.ang.size, bool)
        if bounds is not None:
            x0, y0, x1, y1 = bounds
            keep = (self.P[:, 0] >= x0) & (self.P[:, 0] <= x1) & (self.P[:, 1] >= y0) & (self.P[:, 1] <= y1)
            if keep.sum() < 2:
                raise ValueError("escarpment has no length inside the window")
        a2 = 2 * self.ang[keep]
        return 0.5 * np.arctan2(np.sin(a2).mean(), np.cos(a2).mean())


def smooth_line(line: shapely.LineString, window_m: float, step=10.0):
    """Moving average of the vertices along arc length (window shrinks at the ends)."""
    line = shapely.segmentize(line, step)
    s = np.arange(0.0, line.length + 1e-9, step)
    P = np.array([line.interpolate(v).coords[0] for v in s])
    w = max(1, int(round(window_m / step / 2)))
    out = np.empty_like(P)
    for i in range(len(P)):
        lo, hi = max(0, i - w), min(len(P), i + w + 1)
        out[i] = P[lo:hi].mean(axis=0)
    return shapely.LineString(out)


# ------------------------------------------------------------------- models
class Models:
    def __init__(self, fps, esc: Escarpment, s_range):
        self.fps, self.esc = fps, esc
        self.names = [f.name for f in fps]
        self.lj = self.names.index(LJ)
        self.others = [i for i in range(len(fps)) if i != self.lj]
        cent = np.array([f.centroid for f in fps])
        self.s0, self.h, self.ang0 = esc.project(cent)
        self.side = np.sign(self.h)
        self.obs_cross = np.array([bool(shapely.intersects(f.poly, esc.line)) for f in fps])
        self.s_lo, self.s_hi = s_range
        self.R = np.array([f.R for f in fps])
        self.mean_ang = esc.mean_angle(getattr(esc, "window", None))

    def _place_E(self, n, rng, cent, alpha, which):
        for j in which:
            s = rng.uniform(self.s_lo, self.s_hi, n)
            P, T, N, ang = self.esc.at(s)
            cent[:, j] = P + self.h[j] * N
            alpha[:, j] = ang - self.ang0[j]

    def _check(self, cent, alpha):
        n, M = alpha.shape
        ok = np.ones(n, bool)
        polys = np.empty((n, M), object)
        for j, f in enumerate(self.fps):
            ca, sa = np.cos(alpha[:, j]), np.sin(alpha[:, j])
            x = f.rel[None, :, 0] * ca[:, None] - f.rel[None, :, 1] * sa[:, None] + cent[:, j, 0:1]
            y = f.rel[None, :, 0] * sa[:, None] + f.rel[None, :, 1] * ca[:, None] + cent[:, j, 1:2]
            polys[:, j] = shapely.polygons(np.stack([x, y], axis=-1))
            s0, h, _ = self.esc.project(cent[:, j])
            ok &= np.sign(h) == self.side[j]
            if not self.obs_cross[j]:
                near = np.abs(h) < self.R[j] + 1.0
                if near.any():
                    cross = shapely.intersects(polys[near, j], self.esc.line)
                    bad = np.flatnonzero(near)[cross]
                    ok[bad] = False
        for i, j in itertools.combinations(range(M), 2):
            close = np.linalg.norm(cent[:, i] - cent[:, j], axis=1) < self.R[i] + self.R[j]
            close &= ok
            if close.any():
                hit = shapely.intersects(polys[close, i], polys[close, j])
                ok[np.flatnonzero(close)[hit]] = False
        return ok

    def sample(self, model, n, rng, sigma_tau=None, batch=4000):
        M = len(self.fps)
        out_c, out_a = [], []
        tried = 0
        got = 0
        while got < n:
            m = batch
            cent = np.zeros((m, M, 2))
            alpha = np.zeros((m, M))
            cent[:, self.lj] = self.fps[self.lj].centroid
            if model == "E":
                self._place_E(m, rng, cent, alpha, self.others)
                valid = np.ones(m, bool)
            else:
                phi = self.mean_ang + np.radians(rng.uniform(-PHI_HALF_DEG, PHI_HALF_DEG, m))
                u = np.column_stack([np.cos(phi), np.sin(phi)])
                nl = np.column_stack([-u[:, 1], u[:, 0]])
                tau = np.abs(rng.normal(0.0, sigma_tau, m))
                choose = np.argsort(rng.random((m, len(self.others))), axis=1)[:, :3]
                on_line = np.zeros((m, M), bool)
                for k in range(3):
                    on_line[np.arange(m), np.asarray(self.others)[choose[:, k]]] = True
                self._place_E(m, rng, cent, alpha, self.others)   # every mound, then overwrite three
                valid = np.ones(m, bool)
                for j in self.others:
                    sel = on_line[:, j]
                    if not sel.any():
                        continue
                    s = rng.uniform(self.s_lo, self.s_hi, sel.sum())
                    P, T, N, ang = self.esc.at(s)
                    uu, cl = u[sel], self.fps[self.lj].centroid
                    den = uu[:, 0] * N[:, 1] - uu[:, 1] * N[:, 0]
                    rel = P - cl
                    num = uu[:, 0] * rel[:, 1] - uu[:, 1] * rel[:, 0]
                    good = np.abs(den) > 1e-6
                    t = np.where(good, -num / np.where(good, den, 1.0), 0.0)
                    e = rng.normal(0.0, 1.0, sel.sum()) * tau[sel]
                    cent[sel, j] = P + t[:, None] * N + e[:, None] * nl[sel]
                    alpha[sel, j] = ang - self.ang0[j]
                    idx = np.flatnonzero(sel)
                    valid[idx[~good]] = False
            ok = valid & self._check(cent, alpha)
            tried += m
            out_c.append(cent[ok])
            out_a.append(alpha[ok])
            got += int(ok.sum())
        cent = np.concatenate(out_c)[:n]
        alpha = np.concatenate(out_a)[:n]
        return cent, alpha, 1.0 - got / tried


# --------------------------------------------------------------- analysis
def _sim_worker(args):
    fps_payload, esc_payload, s_range, model, n, seed, sigma_tau = args
    fps = [Footprint.from_polygon(nm, shapely.from_wkb(w)) for nm, w in fps_payload]
    esc = Escarpment(shapely.from_wkb(esc_payload[0]), shapely.from_wkb(esc_payload[1]))
    esc.window = esc_payload[2]
    mods = Models(fps, esc, s_range)
    sets = set_index(mods.names)
    rng = np.random.default_rng(seed)
    cent, alpha, rej = mods.sample(model, n, rng, sigma_tau)
    ds = np.concatenate([dstar(fps, cent[i:i + 1000], alpha[i:i + 1000], sets) for i in range(0, n, 1000)])
    return ds, rej


def simulate(fps, esc, s_range, model, n, seed, sigma_tau=None, workers=1, chunk=5000):
    payload = [(f.name, shapely.to_wkb(f.poly)) for f in fps]
    ridge = getattr(esc, "ridge_wkb", None)
    esc_payload = (shapely.to_wkb(esc.line), ridge, getattr(esc, "window", None))
    seeds = np.random.SeedSequence(seed).spawn(int(np.ceil(n / chunk)))
    jobs = [(payload, esc_payload, s_range, model, min(chunk, n - i * chunk),
             int(sq.generate_state(1)[0]), sigma_tau) for i, sq in enumerate(seeds)]
    if workers > 1:
        with get_context("spawn").Pool(workers) as pool:
            res = pool.map(_sim_worker, jobs, chunksize=1)
    else:
        res = [_sim_worker(j) for j in jobs]
    ds = np.concatenate([r[0] for r in res])
    rej = float(np.mean([r[1] for r in res]))
    return ds, rej


def window(d_obs, w=None):
    """Amendment 11: the event A = {d* in [lo, lo + 2w]}, lo = max(0, d_obs - w)."""
    w = DELTA_MIN if w is None else w
    lo = max(0.0, d_obs - w)
    return lo, lo + 2 * w


def _wilson_low(k, n, z=2.0):
    """Wilson score lower bound for a binomial proportion."""
    p = np.asarray(k, float) / n
    den = 1 + z * z / n
    return (p + z * z / (2 * n) - z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den


def _wilson_high(k, n, z=2.0):
    """Wilson score upper bound for a binomial proportion."""
    p = np.asarray(k, float) / n
    den = 1 + z * z / n
    return (p + z * z / (2 * n) + z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den


def window_scan(sD, sE, step=0.1, w=None):
    """BF interval for every window position, from the simulations alone.
    sD: {sigma_tau: sorted d* under D}; sE: sorted d* under E. Returns, per
    scale, the largest point estimate and the largest interval lower bound
    with their d_obs, and whether any single d_obs is 'supported' at every
    scale. The maximum point estimate is biased upward (it is a maximum over
    noisy estimates) and is descriptive; attainability uses the interval."""
    w = DELTA_MIN if w is None else w
    top = max(float(sE[-1]), max(float(v[-1]) for v in sD.values())) + 2 * w
    d = np.concatenate([[0.0], w + np.arange(0.0, top + step, step)])
    per, sup = {}, np.ones(d.size, bool)
    for st, s in sD.items():
        bf, se, lo, hi, _ = bf_many(s, sE, d, w)
        cls = np.array([classify_scale(a, b) for a, b in zip(lo, hi)])
        sup &= cls == "supported"
        fin = np.isfinite(bf)
        i_bf = int(np.nanargmax(np.where(fin, bf, -np.inf))) if fin.any() else None
        lo_f = np.where(np.isfinite(lo), lo, -np.inf)
        i_lo = int(np.argmax(lo_f))
        per[f"{st:g}"] = {
            "max_BF_point_estimate": float(bf[i_bf]) if i_bf is not None else None,
            "at_dstar_m": float(d[i_bf]) if i_bf is not None else None,
            "max_interval_lower_bound": float(lo[i_lo]) if np.isfinite(lo[i_lo]) else None,
            "max_lower_bound_at_dstar_m": float(d[i_lo]),
            "share_of_scanned_dstar_supported": float(np.mean(cls == "supported")),
            "BF_at_dstar_0": float(bf[0]) if np.isfinite(bf[0]) else None,
            "interval_at_dstar_0": [float(lo[0]), float(hi[0])],
        }
    return {"scan_step_m": step, "scan_max_dstar_m": float(d[-1]), "by_sigma_tau": per,
            "supported_attainable_all_scales": bool(sup.any()),
            "dstar_supported_all_scales_m": ([float(d[sup].min()), float(d[sup].max())] if sup.any() else None)}


def _bf_core(kD, nD, kE, nE):
    """BF point estimate, MCSE of log BF, and an approximately 95% interval.

    Both counts positive: BF = pD / pE, interval exp(log BF +/- 2 MCSE)
    (delta method). A zero count is not turned into 0 or infinity (build
    audit F2). Its probability is bounded by the rule of three (p <= 3/n at
    95%), and the other probability by its Wilson score lower bound (z = 2),
    which stays valid at p = 1, giving a one-sided interval. With both counts zero the
    estimate is unresolved and the interval is (NaN, NaN)."""
    kD, kE = np.asarray(kD, float), np.asarray(kE, float)
    pD, pE = kD / nD, kE / nE
    both = (kD > 0) & (kE > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        bf = np.where(both, pD / pE, np.nan)
        se = np.where(both, np.sqrt((1 - pD) / (nD * pD) + (1 - pE) / (nE * pE)), np.nan)
        lo = np.where(both, bf * np.exp(-MC_Z * se), np.nan)
        hi = np.where(both, bf * np.exp(MC_Z * se), np.nan)
        zD = (kD == 0) & (kE > 0)        # evidence against D: BF <= (3/nD) / pE_low
        pE_low = _wilson_low(kE, nE)
        lo = np.where(zD, 0.0, lo)
        hi = np.where(zD, (3.0 / nD) / pE_low, hi)
        zE = (kE == 0) & (kD > 0)        # evidence for D: BF >= pD_low / (3/nE)
        pD_low = _wilson_low(kD, nD)
        lo = np.where(zE, pD_low / (3.0 / nE), lo)
        hi = np.where(zE, np.inf, hi)
    # direction for validation: +1 favors D, -1 favors E, 0 neither
    direction = np.where(both, np.sign(np.log(np.where(both, bf, 1.0))), np.where(zD, -1, np.where(zE, 1, 0)))
    return bf, se, lo, hi, direction


def bayes_factor(dD, dE, d_obs, w=None):
    """BF = P(A | D) / P(A | E) for the window event A. Returns
    (bf, pD, pE, se, lo, hi); see _bf_core for the zero-count rule."""
    lo_w, hi_w = window(d_obs, w)
    kD = int(np.sum((dD >= lo_w) & (dD <= hi_w)))
    kE = int(np.sum((dE >= lo_w) & (dE <= hi_w)))
    bf, se, lo, hi, _ = _bf_core(kD, dD.size, kE, dE.size)
    return float(bf), kD / dD.size, kE / dE.size, float(se), float(lo), float(hi)


def bf_many(dD_sorted, dE_sorted, d_obs_values, w=None):
    """Vectorized bayes_factor over many observed values (arrays sorted
    ascending). Returns bf, se, lo, hi, direction."""
    v = np.asarray(d_obs_values, float)
    w = DELTA_MIN if w is None else w
    lo_w = np.maximum(0.0, v - w)
    hi_w = lo_w + 2 * w
    kD = np.searchsorted(dD_sorted, hi_w, side="right") - np.searchsorted(dD_sorted, lo_w, side="left")
    kE = np.searchsorted(dE_sorted, hi_w, side="right") - np.searchsorted(dE_sorted, lo_w, side="left")
    return _bf_core(kD, dD_sorted.size, kE, dE_sorted.size)


SUPPORT, AGAINST = 10.0, 1.0 / 3.0
MC_Z = 2.0


def classify_scale(lo, hi):
    """One scale, from the approximately 95% BF interval: 'supported' if it
    lies above 10, 'not supported' if below 1/3, 'inconclusive' if inside
    (1/3, 10); otherwise, or if unresolved, 'undetermined (Monte Carlo)'."""
    if not (np.isfinite(lo) and not np.isnan(hi)):
        return "undetermined (Monte Carlo)"
    if lo > SUPPORT:
        return "supported"
    if hi < AGAINST:
        return "not supported"
    if lo > AGAINST and hi < SUPPORT:
        return "inconclusive"
    return "undetermined (Monte Carlo)"


def decide(scales, validation_ok=True):
    """Decision over the three sigma_tau scales (design section 6), withheld
    when validation fails or Monte Carlo precision does not settle a scale
    (build audit F2, F5). scales: list of (lo, hi) BF intervals."""
    if not validation_ok:
        return "withheld (validation failed)"
    cls = [classify_scale(lo, hi) for lo, hi in scales]
    if all(c == "supported" for c in cls):
        return "supported"
    if all(c == "not supported" for c in cls):
        return "not supported"
    if any(c.startswith("undetermined") for c in cls):
        return "undetermined (Monte Carlo)"
    return "inconclusive"


DEM_AXIS = ROOT / "data/lidar/macon_ridge_axis/macon_ridge_axis_dem.tif"
DEM_META = ROOT / "data/lidar/macon_ridge_axis/macon_ridge_axis_dem.json"
GULLY_CLOSE_M = 150.0


def dem_escarpment():
    """Amendment 14: the DEM sensitivity escarpment.

    The DEM is smoothed with a 10 m Gaussian. The contour level is the trough
    of the elevation histogram between the floodplain and terrace modes, which
    is the elevation of the bluff face.
    The terrace region above that level is closed with a 150 m disk, which
    fills gullies narrower than 300 m. The boundary of the closed region,
    away from the window edges, is the escarpment. Returns (line, ridge
    polygon, level)."""
    import contourpy
    import rasterio
    import rasterio.features
    from rasterio.transform import from_origin
    from scipy.ndimage import binary_closing, gaussian_filter
    with rasterio.open(DEM_AXIS) as src:
        dem = src.read(1)[::2, ::2].astype(float)
        tr = src.transform
    z = gaussian_filter(dem, 5.0)
    xs = tr.c + 1 + 2 * np.arange(z.shape[1])
    ys = tr.f - 1 - 2 * np.arange(z.shape[0])
    # Level: the least-populated 0.5 m elevation bin between the terrace mode
    # (the most populated bin) and the floodplain mode (the most populated bin
    # at least 2 m lower). A maximum-slope rule picks the Bayou Macon channel
    # banks instead of the bluff, so it is not used.
    bins = np.arange(np.floor(np.nanmin(z)), np.ceil(np.nanmax(z)) + 0.5, 0.5)
    hist, _ = np.histogram(z[np.isfinite(z)], bins=bins)
    i_t = int(np.argmax(hist))
    low = np.flatnonzero(bins[:-1] <= bins[i_t] - 2.0)
    i_f = int(low[np.argmax(hist[low])])
    i_l = i_f + int(np.argmin(hist[i_f:i_t + 1]))
    level = float(bins[i_l] + 0.25)
    k = int(GULLY_CLOSE_M / 10)
    m10 = z[::5, ::5] > level
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    closed = binary_closing(np.pad(m10, k, mode="edge"), structure=(xx ** 2 + yy ** 2) <= k * k)[k:-k, k:-k]
    xs10, ys10 = xs[::5], ys[::5]
    g2 = contourpy.contour_generator(xs10, ys10, closed.astype(float))
    line = shapely.LineString(max(g2.lines(0.5), key=len))
    inner = shapely.box(xs10[0] + 30, ys10[-1] + 30, xs10[-1] - 30, ys10[0] - 30)
    parts = [p for p in shapely.get_parts(shapely.intersection(line, inner)) if p.geom_type == "LineString"]
    line = max(parts, key=lambda p: p.length)
    tr10 = from_origin(xs10[0] - 5, ys10[0] + 5, 10, 10)
    polys = [shapely.geometry.shape(gm) for gm, v in rasterio.features.shapes(closed.astype(np.uint8), mask=closed, transform=tr10) if v == 1]
    ridge = max(polys, key=lambda p: p.area)
    return line, ridge, level


def load_inputs(smooth_m=250.0, exclude=(), escarpment="saucier"):
    import geopandas as gpd
    fp = gpd.read_file(FOOTPRINTS)
    crs = fp.crs
    fps = [Footprint.from_polygon(r.mound, r.geometry) for r in fp.itertuples() if r.mound not in exclude]
    g = gpd.read_file(SAUCIER).to_crs(crs)
    box = shapely.box(*fp.total_bounds).buffer(4000)
    window_bounds = tuple(json.loads(DEM_META.read_text())["bounds_utm"])
    pve = shapely.intersection(shapely.union_all(g[g.Formation == "Pve"].geometry.to_numpy()), box)
    hol = shapely.intersection(shapely.union_all(g[g.Formation.str.startswith("H")].geometry.to_numpy()), box)
    if escarpment == "dem":
        line, ridge, level = dem_escarpment()
        esc = Escarpment(smooth_line(line, smooth_m), ridge)
        esc.ridge_wkb = shapely.to_wkb(ridge)
        esc.window = window_bounds
        return fps, esc, {"escarpment": "dem", "dem_level_m": level,
                          "escarpment_length_m": float(esc.length), "crs": str(crs)}
    edge = shapely.line_merge(shapely.intersection(shapely.boundary(pve), shapely.buffer(hol, 1.0)))
    parts = [p for p in shapely.get_parts(edge) if p.geom_type == "LineString"]
    cent = shapely.MultiPoint([f.centroid for f in fps])
    line = min(parts, key=lambda p: (shapely.distance(p, cent), -p.length))
    esc = Escarpment(smooth_line(line, smooth_m), pve)
    esc.ridge_wkb = shapely.to_wkb(pve)
    esc.window = window_bounds
    return fps, esc, {"escarpment": "saucier", "escarpment_parts": len(parts),
                      "escarpment_length_m": float(esc.length), "crs": str(crs)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--n", type=int, default=N_SIM)
    ap.add_argument("--smooth", type=float, default=250.0)
    ap.add_argument("--escarpment", choices=("saucier", "dem"), default="saucier")
    ap.add_argument("--exclude", action="append", default=None,
                    help="mounds to leave out; default D (amendment 13)")
    ap.add_argument("--include-all", action="store_true", help="seven-mound sensitivity run")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--operating-only", action="store_true",
                    help="simulate and write operating characteristics; do not observe d*")
    ap.add_argument("--check-inputs", action="store_true",
                    help="load footprints and escarpment, report geometry, compute no statistic")
    args = ap.parse_args()
    if args.exclude is None:
        args.exclude = [] if args.include_all else list(PRIMARY_EXCLUDE)
    if args.tag is None:
        args.tag = ("seven_mounds" if args.include_all else "primary") + \
            ("" if args.escarpment == "saucier" else "_dem_escarpment") + \
            ("" if args.smooth == 250.0 else f"_smooth{args.smooth:g}")
    t0 = time.time()
    fps, esc, info = load_inputs(args.smooth, tuple(args.exclude), args.escarpment)
    names = [f.name for f in fps]
    sets = set_index(names)
    mods = Models(fps, esc, (0, 0))
    i_mot, i_lj = names.index("Motley"), names.index(LJ)
    s_lo = min(mods.s0[i_mot], mods.s0[i_lj]) - S_PAD
    s_hi = max(mods.s0[i_mot], mods.s0[i_lj]) + S_PAD
    if s_lo < 0 or s_hi > esc.length:
        raise SystemExit(f"escarpment ({esc.length:.0f} m) does not cover the s range [{s_lo:.0f}, {s_hi:.0f}]")
    s_range = (s_lo, s_hi)
    if args.check_inputs:
        print(json.dumps({"inputs": info, "mounds": names, "n_sets": int(len(sets)), "s_range_m": [s_lo, s_hi],
                          "h_m": dict(zip(names, np.round(mods.h, 1).tolist())),
                          "observed_footprint_crosses_escarpment": dict(zip(names, mods.obs_cross.tolist())),
                          "model_D_prior_center_azimuth_deg_window": float((90 - np.degrees(mods.mean_ang)) % 180),
                          "whole_line_mean_azimuth_deg": float((90 - np.degrees(esc.mean_angle())) % 180)}, indent=1))
        return

    # ---- Simulation and operating characteristics, before d* is observed
    # (build audit F5). Reference sets give the BF; independent held-out sets
    # give validation and the decision rates under each model.
    dE, rejE = simulate(fps, esc, s_range, "E", args.n, SEED, workers=args.workers)
    vE, _ = simulate(fps, esc, s_range, "E", N_VALID, SEED + 1, workers=args.workers)
    dD, vD, rejD = {}, {}, {}
    for st in SIGMA_TAU:
        dD[st], rejD[st] = simulate(fps, esc, s_range, "D", args.n, SEED + int(st) * 10, st, workers=args.workers)
        vD[st], _ = simulate(fps, esc, s_range, "D", N_VALID, SEED + int(st) * 10 + 1, st, workers=args.workers)
        print(f"simulated sigma_tau={st:g} {time.time() - t0:.0f}s", flush=True)
    sE = np.sort(dE)
    sD = {st: np.sort(dD[st]) for st in SIGMA_TAU}

    def decisions(values):
        per = [bf_many(sD[st], sE, values) for st in SIGMA_TAU]
        return [decide([(per[k][2][i], per[k][3][i]) for k in range(len(SIGMA_TAU))]) for i in range(len(values))]

    labels = ["supported", "not supported", "inconclusive", "undetermined (Monte Carlo)"]
    def rates(dec):
        """Decision rates with Wilson (z = 2) intervals, so that a rate of
        zero carries a nonzero upper bound (repair check F1)."""
        n = len(dec)
        out = {}
        for lab in labels:
            k = int(sum(d == lab for d in dec))
            out[lab] = {"rate": k / n, "count": k, "n": n,
                        "interval_95": [float(_wilson_low(k, n)), float(_wilson_high(k, n))]}
        return out
    validation, val_ok = {}, True
    for st in SIGMA_TAU:
        dirD = bf_many(sD[st], sE, vD[st])[4]
        dirE = bf_many(sD[st], sE, vE)[4]
        sh_D, sh_E = float(np.mean(dirD > 0)), float(np.mean(dirE < 0))
        validation[f"{st:g}"] = {"share_BF_gt_1_heldout_D": sh_D, "share_BF_lt_1_heldout_E": sh_E}
        val_ok &= (sh_D > 0.5) and (sh_E > 0.5)
    # Attainable decision over every possible observed value (repair check
    # 2026-11-19, F1). The BF at d* = 0 bounds nothing else: a later window can
    # have a smaller P(A | E). Every window [lo, lo + 2w] with lo >= 0 is
    # scanned on a 0.1 m grid of lo, which is equivalent to scanning d_obs.
    # "Supported" is attainable at a scale only if some window's interval
    # lies wholly above 10; it is attainable for the test only if one value of
    # d* gives that at all three scales.
    attain = window_scan(sD, sE)
    operating_attain = attain
    operating = {
        "validation": validation, "validation_passed": bool(val_ok),
        "decision_rates_heldout_E": rates(decisions(vE)),
        "decision_rates_heldout_D": {f"{st:g}": rates(decisions(vD[st])) for st in SIGMA_TAU},
        "attainable_over_all_windows": operating_attain,
        "supported_attainable": bool(operating_attain["supported_attainable_all_scales"]),
        "rejection_rate_E": rejE, "rejection_rate_D": {f"{st:g}": rejD[st] for st in SIGMA_TAU},
        "P_E_dstar_eq_0": float(np.mean(dE == 0)),
        "dstar_quantiles_E": np.quantile(dE, [0.05, 0.25, 0.5, 0.75, 0.95]).tolist(),
        "dstar_quantiles_D": {f"{st:g}": np.quantile(dD[st], [0.05, 0.25, 0.5, 0.75, 0.95]).tolist()
                              for st in SIGMA_TAU},
    }
    head = {
        "generated_by": "scripts/analysis/macon_ridge_alignment.py", "tag": args.tag,
        "design": "docs/superpowers/specs/2026-11-19-macon-ridge-locality-design.md section 6, amendments 9-15",
        "inputs": info, "smooth_m": args.smooth, "excluded": args.exclude, "mounds": names,
        "s_range_m": list(s_range), "n_sim": args.n, "n_heldout": N_VALID, "seed": SEED,
        "model_D_angle_prior": {"center_azimuth_deg": float((90 - np.degrees(mods.mean_ang)) % 180),
                                "half_width_deg": PHI_HALF_DEG,
                                "bearing_window": list(getattr(esc, "window", None) or [])},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"test_c_{args.tag}_operating.json").write_text(
        json.dumps(_clean({**head, "operating_characteristics": operating}), indent=2, allow_nan=False))
    print("operating characteristics written;", json.dumps(_clean({k: operating["attainable_over_all_windows"][k] for k in ("supported_attainable_all_scales", "dstar_supported_all_scales_m")})),
          "validation passed:", val_ok, f"{time.time() - t0:.0f}s", flush=True)
    if args.operating_only:
        return

    # ---- Observed statistic
    cent = np.array([f.centroid for f in fps])[None]
    alpha = np.zeros((1, len(fps)))
    d_obs, s_arg, th_arg = dstar(fps, cent, alpha, sets, return_arg=True)
    d_obs = float(d_obs[0])
    named = None
    if all(n in names for n in NAMED_SET):
        ns = np.array([[names.index(n) for n in NAMED_SET]])
        named = float(dstar(fps, cent, alpha, ns)[0])
    k, k_th, k_set = k_statistic(fps)
    lo, hi = window(d_obs)
    out, scales = {}, []
    for st in SIGMA_TAU:
        bf, pD, pE, se, blo, bhi = bayes_factor(dD[st], dE, d_obs)
        scales.append((blo, bhi))
        out[f"{st:g}"] = {"BF": bf, "log_BF": float(np.log(bf)) if np.isfinite(bf) else None,
                          "mcse_log_BF": se, "interval_95": [blo, bhi], "P_A_given_D": pD, "P_A_given_E": pE,
                          "class": classify_scale(blo, bhi)}
    payload = {
        **head,
        "operating_characteristics": operating,
        "observed": {"dstar_m": d_obs, "dstar_set": [names[i] for i in sets[s_arg[0]]],
                     "dstar_line_angle_deg_math": float(np.degrees(th_arg[0])),
                     "dstar_line_azimuth_deg": float((90 - np.degrees(th_arg[0])) % 180),
                     "named_set_d_m": named, "k": k, "k_line_angle_deg_math": k_th, "k_set": list(k_set),
                     "window_m": [lo, hi],
                     "h_m": dict(zip(names, mods.h.tolist())), "s0_m": dict(zip(names, mods.s0.tolist()))},
        "model_E_tail_P_dstar_le_observed": float(np.mean(dE <= d_obs)),
        "results_by_sigma_tau": out,
        "decision": decide(scales, validation_ok=val_ok),
    }
    (OUT / f"test_c_{args.tag}.json").write_text(json.dumps(_clean(payload), indent=2, allow_nan=False))
    print("decision:", payload["decision"], f"{time.time() - t0:.0f}s")


def _clean(o):
    """Non-finite floats become null so the JSON is standard (build audit F2)."""
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


if __name__ == "__main__":
    main()
