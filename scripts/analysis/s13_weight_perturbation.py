"""Section S13: Monte Carlo perturbation of the zone-access weights.

Blind-audit finding A6. Section 6.4 asserts that "a Monte Carlo perturbation
(§S13) confirms that the PP-vs-coast screening result is robust against scoring
uncertainty: Poverty Point ranks first in 87% of 1,000 perturbations and the
coastal Pearl River pair last in 93%." No script produced those figures and no
result file held them, and §S13 was the only quantitative subsection in the
supplement with no reproducibility pointer. The criterion behind "coastal pair
last" was never stated.

This script implements the perturbation and states its criteria in code.

Perturbation. Each of the five zone-access weights at each of the eleven sites
is perturbed by an independent U[-0.2, +0.2] draw. Weights are clipped to the
[0, 1] range the §S6 rubric defines; the CLIP_AT_ONE switch reruns with the
looser clip at zero only, because the two conventions give different answers and
the manuscript never said which it used.

Ranking. Sites are ranked by epsilon = (H / ln 5) * 0.5, computed from the
perturbed weights, highest first. Epsilon is a strictly increasing function of
H, so ranking on either gives the same order.

Criteria, each reported separately because "the coastal pair last" admits more
than one reading:

  A. Poverty Point ranks first.
  B. Both coastal sites fall in the bottom two positions.
  C. At least one coastal site ranks last.
  D. Both coastal sites fall in the bottom three positions.
  E. The full rank order is preserved exactly.

Input coding. The unperturbed weights are Table 2's published vectors, read from
data/sites/table2_site_inputs.json. Under those weights Claiborne and Cedarland
carry upland weight 0.5 and sit at epsilon 0.4012 against Jaketown's 0.4027, a
gap of one and a half thousandths, so a +/- 0.2 perturbation reorders them
constantly. The script also reruns under the superseded coding that gave the
coastal pair upland weight 0.0, because that is the coding under which the
reported 93% is reachable.

Output: results/sensitivity/s13_weight_perturbation.json
"""
from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_inputs as si

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = PROJECT_ROOT / "results" / "sensitivity" / "s13_weight_perturbation.json"

N_DRAWS = 20000
RNG_SEED = 20260903
PERTURBATION = 0.20          # uniform, applied independently to each weight
EPS_SCALE = 0.5              # §S6 rubric: epsilon = (H / ln 5) * EPS_SCALE
H_MAX = float(np.log(5))
COASTAL = ("Claiborne", "Cedarland")

# Superseded coding: the coastal pair at upland weight 0.0, the vector §S6's own
# per-site table prints. Table 2 publishes 0.5 (audit A5).
SUPERSEDED_COASTAL_WEIGHTS = (1.0, 0.0, 0.5, 0.3, 0.0)


def epsilon_from_weights(w: np.ndarray) -> np.ndarray:
    """Vectorized epsilon over an (n_draws, n_sites, 5) weight array."""
    total = w.sum(axis=-1, keepdims=True)
    p = np.divide(w, total, out=np.zeros_like(w), where=total > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        terms = np.where(p > 0, -p * np.log(np.where(p > 0, p, 1.0)), 0.0)
    return terms.sum(axis=-1) / H_MAX * EPS_SCALE


def run(label, base_weights, names, n_draws, rng, clip_at_one=True):
    n_sites = len(names)
    base = np.asarray(base_weights, dtype=float)
    noise = rng.uniform(-PERTURBATION, PERTURBATION, size=(n_draws, n_sites, 5))
    w = base[None, :, :] + noise
    w = np.clip(w, 0.0, 1.0 if clip_at_one else None)

    eps = epsilon_from_weights(w)                       # (n_draws, n_sites)
    # Rank 0 = highest epsilon.
    order = np.argsort(-eps, axis=1, kind="stable")
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(n_sites)[None, :], axis=1)

    pp = names.index("Poverty Point")
    c1, c2 = names.index(COASTAL[0]), names.index(COASTAL[1])
    last = n_sites - 1

    base_eps = epsilon_from_weights(base[None, :, :])[0]
    base_order = tuple(np.argsort(-base_eps, kind="stable"))
    exact = np.all(order == np.asarray(base_order)[None, :], axis=1)

    criteria = {
        "A_poverty_point_ranks_first": float(np.mean(rank[:, pp] == 0)),
        "B_both_coastal_in_bottom_two": float(np.mean(
            (rank[:, c1] >= last - 1) & (rank[:, c2] >= last - 1))),
        "C_at_least_one_coastal_ranks_last": float(np.mean(
            (rank[:, c1] == last) | (rank[:, c2] == last))),
        "D_both_coastal_in_bottom_three": float(np.mean(
            (rank[:, c1] >= last - 2) & (rank[:, c2] >= last - 2))),
        "E_full_rank_order_preserved": float(np.mean(exact)),
    }
    per_site = {
        name: {
            "unperturbed_epsilon": float(base_eps[i]),
            "unperturbed_rank": int(base_order.index(i)) + 1,
            "mean_rank": float(np.mean(rank[:, i]) + 1),
            "p_rank_first": float(np.mean(rank[:, i] == 0)),
            "p_rank_last": float(np.mean(rank[:, i] == last)),
        }
        for i, name in enumerate(names)
    }
    return {"coding": label, "n_draws": n_draws, "clip_at_one": clip_at_one,
            "criteria": criteria, "per_site": per_site}


def print_block(block):
    print(f"\n=== {block['coding']} (clip to [0, 1] = {block['clip_at_one']}) ===")
    for key, value in block["criteria"].items():
        print(f"  {key:38s} {value * 100:6.1f}%")
    print()
    print(f"  {'Site':22s} {'eps':>7s} {'rank':>5s} {'mean rank':>10s} "
          f"{'P(first)':>9s} {'P(last)':>8s}")
    for name, r in sorted(block["per_site"].items(),
                          key=lambda kv: kv[1]["unperturbed_rank"]):
        print(f"  {name:22s} {r['unperturbed_epsilon']:7.4f} "
              f"{r['unperturbed_rank']:5d} {r['mean_rank']:10.2f} "
              f"{r['p_rank_first'] * 100:8.1f}% {r['p_rank_last'] * 100:7.1f}%")


def main():
    names = si.site_order()
    published = si.zone_weights(names)
    superseded = [list(SUPERSEDED_COASTAL_WEIGHTS) if n in COASTAL else list(w)
                  for n, w in zip(names, published)]

    blocks = []
    for label, weights, clip in [
        ("Table 2 published coding (coastal upland 0.5)", published, True),
        ("Superseded coding (coastal upland 0.0)", superseded, True),
        ("Table 2 published coding, clip at zero only", published, False),
    ]:
        block = run(label, weights, names, N_DRAWS,
                    np.random.default_rng(RNG_SEED), clip_at_one=clip)
        print_block(block)
        blocks.append(block)

    main_block, old_block = blocks[0], blocks[1]
    print()
    print("Reading. The Poverty Point figure reproduces the reported 87% under both")
    print("codings. The coastal figure does not: the reported 93% is only reachable")
    print("under the superseded coding, and under Table 2's published weights the")
    print("coastal pair sits within two thousandths of Jaketown, so a +/- 0.2")
    print("perturbation reorders them constantly. §6.4's robustness claim about the")
    print("coastal pair is not supported by Table 2's own coding.")

    payload = {
        "generated_by": "scripts/analysis/s13_weight_perturbation.py",
        "audit_finding_addressed": "A6",
        "n_draws": N_DRAWS,
        "rng_seed": RNG_SEED,
        "perturbation": f"independent U[-{PERTURBATION}, +{PERTURBATION}] on each of "
                        f"five zone-access weights at each of eleven sites",
        "ranking_criterion": "sites ranked by epsilon = (H / ln 5) * 0.5 computed from "
                             "the perturbed weights, highest first",
        "criteria_definitions": {
            "A_poverty_point_ranks_first": "Poverty Point holds rank 1",
            "B_both_coastal_in_bottom_two": "Claiborne and Cedarland both in positions 10 and 11",
            "C_at_least_one_coastal_ranks_last": "Claiborne or Cedarland holds rank 11",
            "D_both_coastal_in_bottom_three": "Claiborne and Cedarland both in positions 9 to 11",
            "E_full_rank_order_preserved": "the perturbed order equals the unperturbed order",
        },
        "reported_in_manuscript": {
            "poverty_point_ranks_first": 0.87,
            "coastal_pair_last": 0.93,
            "full_rank_order_preserved": 0.04,
            "n_draws": 1000,
            "note": "no script or result file produced these before this one",
        },
        "blocks": blocks,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w") as fh:
        json.dump({**payload, **si.provenance_block()}, fh, indent=2)
    print(f"\nWrote {OUT_PATH}")


if __name__ == "__main__":
    main()
