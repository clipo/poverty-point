#!/usr/bin/env python3
"""Labor and gathering size implied by Mound A (main §6.3, Supplemental §S23).

Forward propagation of stated input ranges. No data are fitted, so the output
ranges are consequences of the inputs and not posterior distributions.
Writes results/analysis/mound_a_labor.json.
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from poverty_point.signaling_core import critical_threshold  # noqa: E402

SEED, N = 20261215, 200_000
VOLUME = 238_500.0                 # m3, Ortmann and Kidder 2013:67
DIG = 1 / 2.6                      # person-days per m3, Erasmus 1965:285
KG_PER_M3 = 4716 / 3.62            # carried earth, Erasmus 1965:Table 1
TRIAL_M = [50, 100, 250, 500]      # carrying trials, five-hour day
TRIAL_PD = [1 / 3.17, 1 / 1.76, KG_PER_M3 / 950, KG_PER_M3 / 500]  # 1965:Tables 2, 3
BAND = 25                          # people per band in the model
REFERENCE_PEOPLE = 25 * BAND


def carry(distance_m, weight_on_curve):
    """Person-days per m3 carried. 0 = measured trials joined by straight lines,
    1 = general curve: 21 km walked in five hours with 25 kg loads (1965:287)."""
    d = np.asarray(distance_m, float)
    trials = np.interp(d, TRIAL_M, TRIAL_PD)
    curve = KG_PER_M3 / (21_000 / (2 * d) * 25)
    return (1 - weight_on_curve) * trials + weight_on_curve * curve


def q(x):
    return [float(v) for v in np.percentile(x, [5, 50, 95])]


def main():
    rng = np.random.default_rng(SEED)
    distance = rng.uniform(50, 500, N)   # range Kidder 2010:41; uniform shape assumed
    weight = rng.uniform(0, 1, N)        # assumed
    share = rng.uniform(0.75, 1.0, N)    # share of days worked, assumed
    per_laborer = rng.uniform(2, 5, N)   # total people per laborer, Ortmann and Kidder 2013:Table II
    labor = VOLUME * (DIG + carry(distance, weight))
    out = {"seed": SEED, "draws": N, "quantiles": [5, 50, 95],
           "person_days": q(labor), "by_duration": {}}
    for days in (30, 60, 90, 365):
        workers = labor / (days * share)
        out["by_duration"][days] = {
            "laborers": q(workers), "people": q(workers * per_laborer),
            "bands_all_work": q(workers / BAND),
            "bands_with_dependents": q(workers * per_laborer / BAND)}
    out["days_for_reference_gathering_all_working_daily"] = q(labor / REFERENCE_PEOPLE)
    out["labor_by_distance"] = {
        d: sorted(float(VOLUME * (DIG + carry(d, w))) for w in (0, 1))
        for d in (50, 75, 100, 150, 250, 500)}
    short = VOLUME * (DIG + carry(rng.uniform(50, 100, N), weight)) / (90 * share)
    out["short_carry_90d"] = {"laborers": q(short), "people": q(short * per_laborer)}
    out["sigma_star_by_bands"] = {
        n: critical_threshold(0.35, n_agg=n)["sigma_star"]
        for n in (25, 70, 220, 720, 1450)}
    path = ROOT / "results/analysis/mound_a_labor.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
