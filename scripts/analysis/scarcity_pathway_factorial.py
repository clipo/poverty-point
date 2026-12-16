"""Separate the two pathways of partner scarcity, and count use of the floor.

Partner scarcity enters a band's decision (last year's attending share) and
the fitness it realizes each winter (this year's share), which feeds the
memory adjustment and reproduction. The published comparison switches both
together. This script switches them separately: 2 x 2, the ten regional-sigma
cells of the regime-shift sweep, twenty replicates, the seeds of Part A of
partner_scarcity_sweep.py. The two matched cells therefore reproduce that
sweep.

It also records how often last year's attendance fell below five, the floor
used when the decision calculates the monument stock. The floor applies to
the stock only. The partner-availability term is not floored.

Output: results/ablation/scarcity_pathway_factorial.json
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

SIGMA = [s / 0.65 for s in (0.16, 0.20, 0.24, 0.28, 0.32, 0.36, 0.40, 0.44, 0.50, 0.55)]
N_REP, DURATION, BURN, N_BOOT = 20, 200, 50, 10000


def run(job):
    s, decision, fitness, rep = job
    seed = 42 + rep + int(round(s * 1000))
    p = default_parameters(sigma=0.5, epsilon=0.35, seed=seed)
    p.duration, p.burn_in = DURATION, BURN
    p.population.initial_aggregator_fraction = 0.4
    p.decision_temperature = 0.1
    p.partner_scarcity_in_decision = decision
    p.partner_scarcity_in_fitness = fitness
    sim = IntegratedSimulation(
        params=p, seed=seed, signal_conditional_partners=True,
        shortfall_params=ShortfallParams(mean_interval=20 * (0.5 / s) ** 2,
                                         magnitude_mean=0.5, magnitude_std=0.15))
    first = sim.prime_initial_attendance()
    r = sim.run(verbose=False)
    att = np.array([y.aggregation_size for y in r.yearly_states], float)
    prev = np.concatenate([[first], att[:-1]])[BURN:]
    return dict(sigma=s, decision=decision, fitness=fitness, rep=rep, seed=seed,
                adoption=(float(r.final_strategy_dominance) + 1) / 2,
                attendance_mean=float(att[BURN:].mean()),
                years_below_floor=int((prev < 5).sum()), years_counted=int(prev.size))


def crossing(m):
    k = next((j for j in range(len(m) - 1) if m[j] < 0.5 <= m[j + 1]), None)
    if k is None:
        return float("nan")
    return float(SIGMA[k] + (0.5 - m[k]) * (SIGMA[k + 1] - SIGMA[k]) / (m[k + 1] - m[k]))


def main():
    jobs = [(s, d, f, k) for d, f in itertools.product((True, False), repeat=2)
            for s in SIGMA for k in range(N_REP)]
    with Pool(12) as pool:
        rows = pool.map(run, jobs, chunksize=2)
    rng = np.random.default_rng(20261215)
    out, boots = {}, {}
    for d, f in itertools.product((True, False), repeat=2):
        A = np.array([[next(r["adoption"] for r in rows if (r["sigma"], r["decision"], r["fitness"], r["rep"])
                            == (s, d, f, k)) for k in range(N_REP)] for s in SIGMA])
        # replicates are independent across sigma cells, so each is resampled alone
        idx = rng.integers(0, N_REP, (N_BOOT, len(SIGMA), N_REP))
        b = np.array([crossing(np.take_along_axis(A, i, 1).mean(1)) for i in idx])
        key = f"decision_{'on' if d else 'off'}__fitness_{'on' if f else 'off'}"
        boots[key] = b
        out[key] = dict(crossover_regional=crossing(A.mean(1)),
                        interval_95=[float(x) for x in np.nanpercentile(b, [2.5, 97.5])],
                        boot_undefined=int(np.isnan(b).sum()),
                        adoption_by_sigma=[float(x) for x in A.mean(1)])
    floor = []
    for s in SIGMA:
        v = [r for r in rows if r["sigma"] == s and r["decision"] and r["fitness"]]
        floor.append(dict(sigma=s, attendance_mean=float(np.mean([r["attendance_mean"] for r in v])),
                          share_of_years_floor_used=sum(r["years_below_floor"] for r in v)
                          / sum(r["years_counted"] for r in v)))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    (ROOT / "results/ablation/scarcity_pathway_factorial.json").write_text(json.dumps(
        dict(git_head=head, sigma_regional=SIGMA, n_replicates=N_REP, duration=DURATION, burn_in=BURN,
             epsilon_applied=0.35, interval_note="95% percentile interval from resampling replicates "
             "within each sigma cell; it carries replicate noise only",
             crossings=out, floor_use=floor, rows=rows), indent=1))
    for k, v in out.items():
        print(k, round(v["crossover_regional"], 4), [round(x, 4) for x in v["interval_95"]])
    for f in floor:
        print({k: round(v, 4) for k, v in f.items()})


if __name__ == "__main__":
    main()
