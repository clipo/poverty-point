"""Realized band size, birth rate and bound occupancy in default runs.

Five seeds, 200 years each, statistics from year 50 except the first-ten and
last-ten columns. The realized crude birth rate is the mean of
b * W * (0.5 + R) over band-years, the quantity PopulationParameters anchors
to 0.04. Excess mortality is shortfall deaths per person per year, which is
anchored to 0.012. A second set of runs varies the carrying capacity K over a
2.7-fold range and records adoption. Supplement S1.6 reports the results.

Output: results/analysis/band_size_demography.json
"""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from poverty_point.agents import Band, Strategy  # noqa: E402
from poverty_point.integrated_simulation import IntegratedSimulation  # noqa: E402
from poverty_point.parameters import default_parameters  # noqa: E402

SEEDS, DURATION, BURN = (42, 101, 7, 2024, 314), 200, 50
CAPACITIES = (37.5, 62.5, 101.25)


def run(seed, capacity=None):
    params = default_parameters(seed=seed)
    params.duration = DURATION
    if capacity is not None:
        params.population.carrying_capacity = capacity
    original, draws = Band.reproduce, []
    original_loss, lost = Band.suffer_shortfall, []

    def spy(self, *a, **k):
        fit = k["fitness"]
        draws.append((fit, self.resources, k["birth_rate"] * fit * (0.5 + self.resources)))
        return original(self, *a, **k)

    def spy_loss(self, *a, **k):
        deaths = original_loss(self, *a, **k)
        lost.append((sim.year, deaths))
        return deaths

    Band.reproduce, Band.suffer_shortfall = spy, spy_loss
    sizes, marks, adoption, years = [], [], [], []
    try:
        sim = IntegratedSimulation(params=params, seed=seed)
        for _ in range(DURATION):
            sim.step_year()
            sizes.append([b.size for b in sim.bands])
            marks.append(len(draws))
            years.append(sum(d for _, d in lost))
            adoption.append(np.mean([b.strategy == Strategy.AGGREGATOR for b in sim.bands]))
    finally:
        Band.reproduce, Band.suffer_shortfall = original, original_loss
    s = np.array(sizes, float)
    post, d = s[BURN:], np.array(draws[marks[BURN - 1]:])
    pop = params.population
    return dict(seed=seed, mean_size=post.mean(), first_10=s[:10].mean(), last_10=s[-10:].mean(),
                pct_floor=100 * (post <= pop.min_band_size).mean(),
                pct_ceiling=100 * (post >= pop.max_band_size).mean(),
                mean_fitness=d[:, 0].mean(), mean_resources=d[:, 1].mean(),
                crude_birth_rate=d[:, 2].mean(),
                excess_mortality=(years[-1] - years[BURN - 1]) / (DURATION - BURN) / post.sum(1).mean(),
                adoption=np.mean(adoption[BURN:]))


def main():
    rows = [{k: (v if k == "seed" else float(v)) for k, v in run(s).items()} for s in SEEDS]
    mean = {k: float(np.mean([r[k] for r in rows])) for k in rows[0] if k != "seed"}
    sweep = [dict(K=k, adoption=float(np.mean([run(s, k)["adoption"] for s in SEEDS])),
                  mean_size=float(np.mean([run(s, k)["mean_size"] for s in SEEDS]))) for k in CAPACITIES]
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    out = dict(git_head=head, duration=DURATION, burn_in=BURN, mean=mean, capacity_sweep=sweep, rows=rows)
    (ROOT / "results/analysis/band_size_demography.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
