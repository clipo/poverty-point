"""Does monument building stop before exotic acquisition during a decline?

Main 7.3 argued verbally that maintenance of the monument stock lapses before
the exotic network contracts. Codex audit 2026-12-15 (F3) found that no run
demonstrated it. This script measures the order in the integrated simulation.

Design, fixed before any run was inspected:
  * Poverty Point scenario (sigma 0.64, epsilon 0.35) for 200 years, of which
    years 100-199 are the baseline.
  * From year 200 a linear decline over RAMP years (0, 50 or 100), then 200
    more years at the end state. Pathways: sigma falls to 0.20; epsilon falls
    to 0; both fall together.
  * Annual series: monument investment, exotic items acquired, attending
    bands, realized monument stock M(t+1) = (1 - delta) M(t) + I(t), and
    obligation ties held.
  * A series has ceased in the first year at or after year 200 in which its
    trailing 10-year mean is below a stated share (50%, 25% or 10%) of its
    baseline mean and from which the next 20 years' mean also stays below it.
  * Lag = cessation year of the second series minus cessation year of
    investment. Positive means investment ceased first.
40 replicates per cell. Output: results/analysis/collapse_ordering.json
"""
from __future__ import annotations
import json, subprocess, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from poverty_point.environmental_scenarios import get_scenario  # noqa: E402
from poverty_point.integrated_simulation import IntegratedSimulation  # noqa: E402
from poverty_point.parameters import default_parameters  # noqa: E402

T0, TAIL, N_REP = 200, 200, 40
RAMPS = (0, 50, 100)
PATHWAYS = {"sigma": (0.20, 0.35), "epsilon": (None, 0.0), "both": (0.20, 0.0)}
SHARES = (0.50, 0.25, 0.10)
SERIES = ("exotic_items", "attendance", "stock", "ties")


def run(job):
    path, ramp, rep = job
    seed = 7000 + rep
    sp = get_scenario("poverty_point").shortfall_params
    mag = sp.magnitude_mean
    s0 = mag * np.sqrt(20.0 / sp.mean_interval)
    s1, e1 = PATHWAYS[path]
    s1 = s0 if s1 is None else s1
    import copy
    sp = copy.copy(sp)
    p = default_parameters(epsilon=0.35, seed=seed)
    p.duration = T0 + ramp + TAIL
    sim = IntegratedSimulation(params=p, shortfall_params=sp, seed=seed,
                               signal_conditional_partners=True)
    delta = p.signaling.delta
    inv, exo, att, stock, ties = [], [], [], [], []
    last, M = 0, 0.0
    for y in range(p.duration):
        f = 0.0 if y < T0 else (1.0 if ramp == 0 else min(1.0, (y - T0 + 1) / ramp))
        s = s0 + f * (s1 - s0)
        sim.shortfall_params.mean_interval = 20.0 * (mag / s) ** 2
        sim.aggregation_site.ecotone_advantage = 0.35 + f * (e1 - 0.35)
        st = sim.step_year()
        inv.append(float(st.annual_construction))
        exo.append(float(st.total_exotics - last)); last = st.total_exotics
        att.append(float(st.aggregation_size)); ties.append(float(st.network_edge_count))
        M = (1 - delta) * M + inv[-1]; stock.append(M)
    X = dict(investment=inv, exotic_items=exo, attendance=att, stock=stock, ties=ties)
    out = {"pathway": path, "ramp": ramp, "rep": rep, "cease": {}, "end_share": {}}
    for k, v in X.items():
        v = np.array(v); base = v[100:T0].mean()
        out["end_share"][k] = float(v[-50:].mean() / base)
        for q in SHARES:
            year = None
            for t in range(T0, len(v) - 20):
                if v[t - 9:t + 1].mean() < q * base and v[t + 1:t + 21].mean() < q * base:
                    year = t - T0; break
            out["cease"][f"{k}|{q}"] = year
    return out


def main():
    jobs = [(p, r, k) for p in PATHWAYS for r in RAMPS for k in range(N_REP)]
    with Pool(5) as pool:
        rows = pool.map(run, jobs, chunksize=2)
    summary = []
    for p in PATHWAYS:
        for r in RAMPS:
            R = [x for x in rows if x["pathway"] == p and x["ramp"] == r]
            cell = {"pathway": p, "ramp": r,
                    "end_share_mean": {k: float(np.mean([x["end_share"][k] for x in R]))
                                       for k in R[0]["end_share"]}, "order": {}}
            for q in SHARES:
                for k in SERIES:
                    a = [(x["cease"][f"investment|{q}"], x["cease"][f"{k}|{q}"]) for x in R]
                    lag = [b - i for i, b in a if i is not None and b is not None]
                    cell["order"][f"{k}|{q}"] = {
                        "n_both_cease": len(lag),
                        "n_investment_only": sum(i is not None and b is None for i, b in a),
                        "n_other_only": sum(i is None and b is not None for i, b in a),
                        "n_investment_first": sum(l > 0 for l in lag),
                        "n_same_year": sum(l == 0 for l in lag),
                        "n_investment_last": sum(l < 0 for l in lag),
                        "lag_median": float(np.median(lag)) if lag else None,
                        "lag_5_95": [float(v) for v in np.percentile(lag, [5, 95])] if lag else None,
                    }
            summary.append(cell)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    (ROOT / "results/analysis/collapse_ordering.json").write_text(json.dumps(
        {"git_head": head, "n_rep": N_REP, "shares": SHARES, "summary": summary, "rows": rows}, indent=1))
    for c in summary:
        print(c["pathway"], c["ramp"], {k: round(v, 2) for k, v in c["end_share_mean"].items()})
        for k, v in c["order"].items():
            print("   ", k, v)


if __name__ == "__main__":
    main()
