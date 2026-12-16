"""Stable attendance levels of the simulation's yearly decision rule.

Iterates the expected attendance share implied by the rule the agent-based
model uses (same fitness functions, same stock and partner-share inputs), with
the memory adjustment off, no chance variation, and all 50 bands at the mean
travel distance of 100 km. It shows how random choice (temperature tau) removes the
interval of history dependence. The stock grows with attendance (floor of five
bands), so as tau goes to zero the interval tends to 0.482-0.654. Its lower limit
is the threshold with all 50 bands attending, not the 25-band reference 0.488.
Output:
results/analysis/decision_map_fixed_points.json
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from poverty_point.parameters import SimulationParameters, W_aggregator, W_independent  # noqa: E402
from poverty_point.signaling_core import equilibrium_state  # noqa: E402

N, EPS, D = 50, 0.35, 100.0
P = SimulationParameters()


def make_dw(sigma):
    grid = np.linspace(0.0, 1.0, 401)
    out = []
    for s in grid:
        n = max(5.0, N * s)
        M = equilibrium_state(sigma, P.signaling, P.network, P.conflict, P.aggregation, n)["M_g"]
        out.append(W_aggregator(sigma=sigma, epsilon=EPS, n=n, params=P, M_g=M,
                                travel_distance=D, phi=s) - W_independent(sigma, P))
    return grid, np.array(out)


def stable(grid, dw, tau):
    F = 1 / (1 + np.exp(-np.clip(dw / tau, -700, 700))) - grid
    # stable where F crosses from positive to negative
    i = np.flatnonzero((F[:-1] > 0) & (F[1:] <= 0))
    return [round(float(grid[k] + F[k] * (grid[k + 1] - grid[k]) / (F[k] - F[k + 1])), 3) for k in i]


def main():
    sig = np.round(np.arange(0.45, 0.701, 0.005), 3)
    res = {}
    cache = {s: make_dw(float(s)) for s in sig}
    for tau in (0.1, 0.05, 0.04, 0.03, 0.02, 0.01, 0.005):
        res[str(tau)] = {str(s): stable(*cache[s], tau) for s in sig}
        two = [float(s) for s in sig if len(res[str(tau)][str(s)]) > 1]
        print(tau, "two outcomes:", (min(two), max(two)) if two else None,
              {s: res[str(tau)][str(s)] for s in (0.49, 0.55, 0.6, 0.64)})
    for s in (0.49, 0.55, 0.6, 0.64):
        g, w = cache[s]; print(s, "dW at share 0.1, 0.5, 1:", [round(float(np.interp(x, g, w)), 4) for x in (.1, .5, 1.)])
    (ROOT / "results/analysis/decision_map_fixed_points.json").write_text(json.dumps(
        {"epsilon": EPS, "travel_distance_km": D, "memory": False, "stable_shares": res}, indent=1))


if __name__ == "__main__":
    main()
