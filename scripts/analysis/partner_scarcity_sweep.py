"""Compare the simulation with and without partner scarcity.

Part A: the ten regional-sigma cells of the regime-shift sweep, twenty
replicates, default decision temperature, scarcity on and off.
Part B: starting fraction (0.1, 0.5, 0.9) by decision temperature (0.1, 0.02,
0.01) by memory adjustment (on, off) by scarcity, at six regional sigma
values that include the Poverty Point scenario value, ten replicates.
Runs last 200 years. Starting state is primed (supplemental S5.6).
Output: results/ablation/partner_scarcity_sweep.json
"""
from __future__ import annotations
import itertools, json, subprocess, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from poverty_point.environmental_scenarios import ShortfallParams  # noqa: E402
from poverty_point.integrated_simulation import IntegratedSimulation  # noqa: E402
from poverty_point.parameters import default_parameters  # noqa: E402

A_SIGMA = [s / 0.65 for s in (0.16, 0.20, 0.24, 0.28, 0.32, 0.36, 0.40, 0.44, 0.50, 0.55)]
B_SIGMA = [0.45, 0.49, 0.55, 0.60, 0.64, 0.70]


def run(job):
    part, s, phi0, tau, scarcity, memory, rep = job
    seed = 42 + rep + int(round(s * 1000))
    p = default_parameters(sigma=0.5, epsilon=0.35, seed=seed)
    p.duration, p.burn_in = 200, 50
    p.population.initial_aggregator_fraction = phi0
    p.decision_temperature = tau
    p.partner_scarcity_in_decision = scarcity
    if not memory:
        p.memory_adjustment = 0.0
    sim = IntegratedSimulation(
        params=p, seed=seed, signal_conditional_partners=True,
        shortfall_params=ShortfallParams(mean_interval=20 * (0.5 / s) ** 2,
                                         magnitude_mean=0.5, magnitude_std=0.15))
    sim.prime_initial_attendance()
    r = sim.run(verbose=False)
    att = np.array([y.aggregation_size for y in r.yearly_states], float)
    return dict(part=part, sigma=s, phi0=phi0, tau=tau, scarcity=scarcity, memory=memory,
                rep=rep, adoption=(float(r.final_strategy_dominance) + 1) / 2,
                adoption_last50=float(att[-50:].mean() / len(sim.bands)),
                investment=float(r.yearly_states[-1].monument_level))


def main():
    jobs = [("A", s, 0.4, 0.1, sc, True, k) for s in A_SIGMA for sc in (False, True) for k in range(20)]
    jobs += [("B", *c) for c in itertools.product(B_SIGMA, (0.1, 0.5, 0.9), (0.1, 0.02, 0.01),
                                                  (False, True), (True, False), range(10))]
    with Pool(5) as pool:
        rows = pool.map(run, jobs, chunksize=4)
    cells = {}
    for r in rows:
        key = (r["part"], r["scarcity"], r["memory"], r["tau"], r["sigma"], r["phi0"])
        cells.setdefault(key, []).append(r)
    summary = []
    for key, v in cells.items():
        a = np.array([x["adoption_last50"] for x in v]); b = np.array([x["adoption"] for x in v])
        i = np.array([x["investment"] for x in v])
        summary.append(dict(zip(("part", "scarcity", "memory", "tau", "sigma", "phi0"), key),
                            n=len(v), last50_mean=a.mean(), last50_sd=a.std(ddof=1),
                            adoption_mean=b.mean(), adoption_sd=b.std(ddof=1),
                            investment_mean=i.mean(), investment_sd=i.std(ddof=1)))
    cross = {}
    for sc in (False, True):
        m = [next(c["adoption_mean"] for c in summary if c["part"] == "A" and c["scarcity"] == sc
                  and c["sigma"] == s) for s in A_SIGMA]
        k = next((j for j in range(len(m) - 1) if m[j] < 0.5 <= m[j + 1]), None)
        cross["scarcity" if sc else "no_scarcity"] = None if k is None else float(
            A_SIGMA[k] + (0.5 - m[k]) * (A_SIGMA[k + 1] - A_SIGMA[k]) / (m[k + 1] - m[k]))
    ranges = []
    for sc, me, t, s in itertools.product((False, True), (True, False), (0.1, 0.02, 0.01), B_SIGMA):
        m = [c["last50_mean"] for c in summary if c["part"] == "B" and
             (c["scarcity"], c["memory"], c["tau"], c["sigma"]) == (sc, me, t, s)]
        ranges.append(dict(scarcity=sc, memory=me, tau=t, sigma=s, range=float(max(m) - min(m))))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    (ROOT / "results/ablation/partner_scarcity_sweep.json").write_text(json.dumps(
        {"git_head": head, "crossover_regional": cross, "start_dependence": ranges,
         "summary": summary, "rows": rows}, indent=1))
    print(cross)
    for c in summary:
        if c["part"] == "A":
            print(c["scarcity"], round(c["sigma"], 3), round(c["adoption_mean"], 3), round(c["investment_mean"]))
    print("largest start dependence:", sorted(ranges, key=lambda r: -r["range"])[:6])


if __name__ == "__main__":
    main()
