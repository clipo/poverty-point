"""Probability that Poverty Point's sigma exceeds the SIMULATED even split.

The maintenance threshold assumes full attendance. With partner scarcity in
the decision, half the bands gather at a higher sigma. This script locates that
even split for each epsilon in the replicated phase space, interpolates it, and
evaluates the same sigma and epsilon draws that main section 6.2 uses. The
replicate uncertainty of the boundary is propagated by bootstrap. The analytical
counterpart is invasion_threshold(phi = 0.5).
Output: results/bayesian/threshold_probability_simulated.json
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts/analysis")]
import bayesian_threshold_posterior as btp  # noqa: E402
from poverty_point.signaling_core import critical_threshold, invasion_threshold  # noqa: E402


def boundary(D, sig):
    """First upward zero crossing of mean dominance along sigma."""
    i = np.flatnonzero((D[:-1] < 0) & (D[1:] >= 0))
    i = int(i[0])
    return sig[i] - D[i] * (sig[i + 1] - sig[i]) / (D[i + 1] - D[i])


def draws(prior):
    """The same draws main section 6.2 uses (same seed rule and sampler)."""
    i = ["rubric", "flat", "gis_mixture"].index(prior)
    s, e, _, _ = btp.draw_prior(prior, np.random.default_rng(btp.RNG_SEED + i), btp.N_SAMPLES)
    return s, e


def main():
    rows = json.loads((ROOT / "results/analysis/phase_space_replicated.json").read_text())["results"]
    sig = np.array(sorted({r["target_sigma"] for r in rows}))
    eps = np.array(sorted({r["epsilon"] for r in rows}))
    nrep = max(r["rep"] for r in rows) + 1
    X = np.full((len(eps), len(sig), nrep), np.nan); R = X.copy()
    for r in rows:
        a, b = np.searchsorted(eps, r["epsilon"]), np.searchsorted(sig, r["target_sigma"])
        X[a, b, r["rep"]] = r["dominance"]; R[a, b, r["rep"]] = r["mean_sigma_regional"]
    xs = np.nanmean(R, axis=2)
    sim = np.array([boundary(X[a].mean(1), xs[a]) for a in range(len(eps))])
    ana = np.array([critical_threshold(epsilon=e)["sigma_star"] for e in eps])
    half = np.array([invasion_threshold(0.5, epsilon=e) for e in eps])
    rng = np.random.default_rng(20261215)
    boot = np.array([[boundary(X[a][:, rng.integers(0, nrep, nrep)].mean(1), xs[a])
                      for a in range(len(eps))] for _ in range(400)])
    out = {"epsilon": eps.tolist(), "simulated_even_split": sim.tolist(),
           "simulated_even_split_sd": boot.std(0).tolist(),
           "analytical_sigma_star": ana.tolist(), "analytical_half_attendance": half.tolist(),
           "note": "draws with epsilon above 0.50 use the 0.50 boundary", "P": {}}
    for prior in ("rubric", "flat", "gis_mixture"):
        s, e = draws(prior)
        P = np.array([(s > np.interp(e, eps, b)).mean() for b in boot])
        out["P"][prior] = {
            "simulated": float((s > np.interp(e, eps, sim)).mean()),
            "simulated_boundary_sd": float(P.std()),
            "analytical_half": float((s > np.interp(e, eps, half)).mean()),
            "sigma_star_check": float((s > np.interp(e, eps, ana)).mean()),
            "share_epsilon_above_0.50": float((e > 0.5).mean())}
    for a in range(len(eps)):
        print(f"eps {eps[a]:.2f} sim {sim[a]:.4f} sd {boot.std(0)[a]:.4f} sigma* {ana[a]:.4f} half {half[a]:.4f}")
    print(json.dumps(out["P"], indent=1))
    (ROOT / "results/bayesian/threshold_probability_simulated.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
