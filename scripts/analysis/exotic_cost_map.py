"""Evaluate the exotic-goods cost map from saved replicate records.

C_exotic is meant to equal what an attending band spends on exotic goods in a
year. The cost itself affects attendance, so the value is a fixed point: the
cost charged should equal the spend that results. One evaluation F(x) runs
the Poverty Point scenario with C_exotic = x and divides each run's spend by
that run's own attending band-years. Spend is the stock held by surviving
bands at the end of the run, priced at what Band.acquire_exotic deducts.
Goods held by bands that died out are not counted, so it is a lower bound.

Four costs, 24 replicates of 200 years each, the same 24 seeds at each cost.
Every replicate's counts, spend and attendance are saved. The fixed point is
taken from a least-squares line through the four means, and its uncertainty
from resampling the 24 seeds jointly across the four costs.

Output: results/analysis/exotic_cost_map.json
"""
from __future__ import annotations
import json, subprocess, sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from poverty_point.agents import EXOTIC_SOURCES  # noqa: E402
from poverty_point.environmental_scenarios import ShortfallParams  # noqa: E402
from poverty_point.integrated_simulation import IntegratedSimulation  # noqa: E402
from poverty_point.parameters import default_parameters  # noqa: E402
from poverty_point.signaling_core import critical_threshold, exotic_signaling_cost  # noqa: E402

COSTS = (0.0465, 0.048, 0.049, 0.050)
N_REP, DURATION, SEED0, CARRIED = 24, 200, 1008, 0.048


def run(job):
    x, seed = job
    p = default_parameters(epsilon=0.35, seed=seed)
    p.duration = DURATION
    p.aggregation = replace(p.aggregation, C_exotic=x)
    sim = IntegratedSimulation(
        params=p, seed=seed, signal_conditional_partners=True,
        shortfall_params=ShortfallParams(mean_interval=10.0, magnitude_mean=0.45, magnitude_std=0.10))
    r = sim.run(verbose=False)
    assert sim.params.aggregation.C_exotic == x
    counts = {k: int(v) for k, v in r.yearly_states[-1].exotic_counts_by_material.items()}
    band_years = float(sum(y.aggregation_size for y in r.yearly_states))
    spend = float(sum(exotic_signaling_cost(EXOTIC_SOURCES[m]) * n for m, n in counts.items()))
    return dict(C_exotic=x, seed=seed, counts=counts, spend=spend,
                attending_band_years=band_years, spend_per_band_year=spend / band_years)


def fixed_point(means):
    slope, icpt = np.polyfit(COSTS, means, 1)
    return icpt / (1 - slope), slope


def main():
    jobs = [(x, SEED0 + k) for x in COSTS for k in range(N_REP)]
    with Pool(12) as pool:
        rows = pool.map(run, jobs, chunksize=1)
    Y = np.array([[r["spend_per_band_year"] for r in rows if r["C_exotic"] == x] for x in COSTS])
    star, slope = fixed_point(Y.mean(1))
    rng = np.random.default_rng(20261215)
    b = np.array([fixed_point(Y[:, rng.integers(0, N_REP, N_REP)].mean(1)) for _ in range(10000)])
    q = lambda v: [float(t) for t in np.percentile(v, [2.5, 97.5])]  # noqa: E731
    agg = default_parameters().aggregation
    sig = {str(v): float(critical_threshold(agg_params=replace(agg, C_exotic=v))["sigma_star"])
           for v in (CARRIED, float(star), *q(b[:, 0]))}
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    out = dict(git_head=head, n_replicates=N_REP, duration=DURATION, epsilon_applied=0.35,
               carried_value=CARRIED,
               evaluations=[dict(C_exotic=x, mean=float(y.mean()), se=float(y.std(ddof=1) / np.sqrt(N_REP)))
                            for x, y in zip(COSTS, Y)],
               slope=float(slope), slope_interval_95=q(b[:, 1]),
               fixed_point=float(star), fixed_point_interval_95=q(b[:, 0]),
               sigma_star_at=sig, rows=rows)
    (ROOT / "results/analysis/exotic_cost_map.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
