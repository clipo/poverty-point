"""One axis for every threshold comparison.

The analytical maintenance threshold sigma* = critical_threshold(epsilon)['sigma_star']
is on the REGIONAL sigma axis: the ecotone factor (1 - epsilon) is already inside
W_agg. A regional sigma (paleoclimate composite, ABM mean_effective_sigma, sweep
target expressed regionally) is therefore compared with sigma_star directly. A
site-axis quantity sigma_site = sigma * (1 - epsilon) is compared with
sigma_site_star = sigma_star * (1 - epsilon). Comparing sigma * (1 - epsilon) with
sigma_star double-counts the ecotone benefit; several pre-2026-09 scripts did that,
and the manuscript's section 6.2 'near tie' was the result.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from poverty_point.parameters import SimulationParameters, default_parameters  # noqa: E402
from poverty_point.signaling_core import critical_threshold  # noqa: E402


def crossover(x: Sequence[float], y: Sequence[float]) -> Optional[float]:
    """The project's single zero-crossing rule (Ruling P2-11).

    Locates the value of x at which the series y changes sign from negative
    to positive. Every crossover reported anywhere in this project -- the
    results manifest, Figure 7, Figure S05, the memory probe and its
    bootstrap -- goes through this function, so the same series can never
    yield two different answers depending on which script read it.

    Rule:
      1. Sort both series by ascending x.
      2. Scan the sorted series once, from low x to high x, and return the
         FIRST crossing event, which is either of:
           a. y[i] exactly zero -> return x[i];
           b. y[i] < 0 < y[i+1] -> return the linear interpolation between
              x[i] and x[i+1].
      3. Return None only when the series contains no such event.

    Case (a) has to be an event in its own right. A cell mean can land on
    exact zero: dominance is a difference of counts over a fixed
    denominator, so its replicate mean is a rational with a small
    denominator and hits zero at a non-negligible rate near the
    transition. The memory probe's site-target 0.32 cell did exactly that.
    A strict `y[i] < 0 < y[i+1]` scan reports "no crossing" for a series
    whose crossing is sitting on a grid point, which is the wrong answer,
    not a missing one.

    The scan is sequential, not two passes, so the first event along x wins
    regardless of its kind: `crossover([0.1,0.2,0.3,0.4], [-1,1,2,0])`
    returns 0.15, the genuine crossing between the first two points, and
    not the trailing zero at 0.4. A two-pass version that looked for zeros
    across the whole series first would return 0.4 there.

    A y that touches zero from above and leaves upward (for example
    [1, 0, 2]) counts as an event under (a) and returns that x. The rule
    treats "the series reached zero" as the crossing; it does not require
    the approach to be from below.

    NaN entries never satisfy any comparison, so a series containing NaN
    simply does not cross there.
    """
    x_arr, y_arr = _sorted_series(x, y)
    n = len(y_arr)
    for i in range(n):
        if y_arr[i] == 0.0:
            return float(x_arr[i])
        if i + 1 < n and y_arr[i] < 0 < y_arr[i + 1]:
            return float(
                x_arr[i] + (0 - y_arr[i]) / (y_arr[i + 1] - y_arr[i]) * (x_arr[i + 1] - x_arr[i])
            )
    return None


def count_crossings(x: Sequence[float], y: Sequence[float]) -> int:
    """Number of crossing events in the series, under the same rule as
    crossover(). Kept next to crossover() so the two cannot drift apart.

    Used to check whether a series crosses zero once or several times, for
    example when reporting how well behaved a set of bootstrap resamples
    was. crossover() returns the first of these events, so
    ``count_crossings(x, y) == 0`` exactly when ``crossover(x, y) is None``.

    A run of consecutive exact zeros counts once per zero, since each is
    separately a point at which the series is at zero.
    """
    x_arr, y_arr = _sorted_series(x, y)
    n = len(y_arr)
    count = 0
    for i in range(n):
        if y_arr[i] == 0.0:
            count += 1
        elif i + 1 < n and y_arr[i] < 0 < y_arr[i + 1]:
            count += 1
    return count


def phase_space_grids(rows: Sequence[dict]):
    """Collapse phase-space replicate rows to the grids the boundary needs.

    Returns (sigma_real, eps_vals, mean_dom):
      sigma_real  one realized regional sigma per target_sigma COLUMN, the mean
                  of mean_sigma_regional over every epsilon row and replicate in
                  that column;
      eps_vals    the sorted epsilon values, one per row of mean_dom;
      mean_dom    mean dominance per (epsilon, target_sigma) cell.

    The column convention is the one create_figure_09_phase_space_replicated.py
    plots and its caption quotes: realized sigma is effectively independent of
    epsilon (the spread across epsilon rows is below 0.001 in every column), so
    one x coordinate per column is exact to three decimals and is what a reader
    measures off the figure.
    """
    targets = sorted({r["target_sigma"] for r in rows})
    eps_vals = sorted({r["epsilon"] for r in rows})

    dom_cells = {(i, j): [] for i in range(len(eps_vals)) for j in range(len(targets))}
    realized_cols = {j: [] for j in range(len(targets))}
    for r in rows:
        i = eps_vals.index(r["epsilon"])
        j = targets.index(r["target_sigma"])
        dom_cells[(i, j)].append(r["dominance"])
        realized_cols[j].append(r["mean_sigma_regional"])

    mean_dom = np.full((len(eps_vals), len(targets)), np.nan)
    for (i, j), vals in dom_cells.items():
        if vals:
            mean_dom[i, j] = np.mean(vals)
    sigma_real = np.array([
        np.mean(realized_cols[j]) if realized_cols[j] else np.nan
        for j in range(len(targets))
    ])
    return sigma_real, np.array(eps_vals), mean_dom


def boundary_from_grids(sigma_real, eps_vals, mean_dom) -> dict:
    """Per-epsilon zero crossing of mean dominance, on the realized sigma axis.

    The single implementation of the phase-space boundary. Both
    create_figure_09_phase_space_replicated.py and
    scripts/analysis/build_results_manifest.py call it, through this function
    or through phase_space_boundary_by_epsilon below, so the figure and the
    manifest cannot report the boundary on different axes.
    """
    return {
        float(e): crossover(sigma_real, mean_dom[i])
        for i, e in enumerate(eps_vals)
    }


def phase_space_boundary_by_epsilon(rows: Sequence[dict]) -> dict:
    """Phase-space boundary per epsilon, straight from the raw replicate rows.

    Crosses mean dominance against REALIZED regional sigma, not against the
    nominal target_sigma the grid was specified on. The two differ by 0.015 to
    0.017 at every epsilon, because the ABM's realized sigma undershoots its
    target by a few percent. Crossing against the target inflates the ABM's
    offset from the analytical sigma* from about +0.039 to about +0.055, and
    disagrees with every other crossover in the manifest, all of which are
    realized-axis. That mismatch is what the Plan 2 branch review flagged as
    blocking finding B2.
    """
    sigma_real, eps_vals, mean_dom = phase_space_grids(rows)
    return boundary_from_grids(sigma_real, eps_vals, mean_dom)


def _sorted_series(x: Sequence[float], y: Sequence[float]):
    """Validate a pair of series and return them sorted by ascending x."""
    x_arr = np.asarray(x, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    if x_arr.shape != y_arr.shape:
        raise ValueError(f"x and y must have the same shape, got {x_arr.shape} and {y_arr.shape}")
    if x_arr.ndim != 1:
        raise ValueError(f"x and y must be one-dimensional, got ndim {x_arr.ndim}")
    if x_arr.size == 0:
        return x_arr, y_arr
    order = np.argsort(x_arr, kind="stable")
    return x_arr[order], y_arr[order]


def _threshold(epsilon: float, n_agg: int, params: Optional[SimulationParameters]):
    p = params if params is not None else default_parameters()
    return critical_threshold(
        epsilon=float(epsilon), n_agg=int(n_agg),
        sig_params=p.signaling, net_params=p.network,
        conf_params=p.conflict, agg_params=p.aggregation,
    )


def regional_threshold(epsilon: float, n_agg: int = 25,
                       params: Optional[SimulationParameters] = None) -> float:
    """sigma* on the regional axis for a site with ecotone advantage epsilon."""
    return float(_threshold(epsilon, n_agg, params)["sigma_star"])


def site_threshold(epsilon: float, n_agg: int = 25,
                   params: Optional[SimulationParameters] = None) -> float:
    """sigma_site* = sigma*(epsilon) * (1 - epsilon), for site-axis comparisons."""
    return float(_threshold(epsilon, n_agg, params)["sigma_site_star"])


def above_threshold_regional(sigma_regional: float, epsilon: float, n_agg: int = 25,
                             params: Optional[SimulationParameters] = None) -> bool:
    """True when a regional sigma exceeds the maintenance threshold for this epsilon."""
    return float(sigma_regional) > regional_threshold(epsilon, n_agg, params)


def sweep_target_to_shortfall(sigma_site_target: float, epsilon: float,
                              magnitude: float = 0.5) -> dict:
    """Map a site-axis sweep target to the regional sigma and the shortfall interval
    T that produces it under sigma = magnitude * sqrt(20 / T)."""
    sigma_regional = float(sigma_site_target) / (1.0 - float(epsilon))
    mean_interval = 20.0 * (magnitude / sigma_regional) ** 2
    return {"sigma_regional": sigma_regional, "mean_interval": mean_interval}
