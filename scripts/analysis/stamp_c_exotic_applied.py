#!/usr/bin/env python3
"""Record the exotic cost each simulation output was actually produced at.

Final-branch-review finding BL-8. `results/ablation/phase_transition_sweep.json`
stamps `git_head = bc969d8`, whose committed tree carries
`C_exotic: float = 0.0467`. The fixed-point batch started at 10:12:45 against a
working tree that already held 0.0469, and `cc52fc7` committed that value at
10:24:49, twelve minutes later. So the stamp names a tree that would not
reproduce the run.

The data are not contaminated. The sweep's own stamped
`sigma_star_regional = 0.48681440118976277` is the threshold at 0.0469; at
0.0467 it is 0.486594. Every other output of that batch stamps `24a9041` or
`b1ec704`, both of which descend from `cc52fc7` and do carry 0.0469. The sweep
is the single exception, and it is the source for the ABM crossovers the
abstract and section 4.1 quote.

The deeper problem BL-8 names is that `git_head` was the only provenance any
simulation output carried, and a commit hash identifies a tree rather than the
parameters a run used. When a run is launched from a dirty working tree the two
part company silently. Nothing inside version control recorded that the batch
ran at 0.0469: the only witness was the batch log, which `.gitignore` excludes.

This script closes that by stamping the parameter itself. It adds:

  * ``C_exotic_applied`` -- the exotic cost the run used, and
  * ``code_state_note`` -- the commit whose tree matches, plus why the recorded
    ``git_head`` may differ.

It does not touch a single simulation number, and it refuses to stamp a file
whose own recorded threshold is inconsistent with the value being stamped,
so a mistake here cannot quietly relabel a run.

Going forward the run scripts write ``C_exotic_applied`` themselves from the
live parameter, and the manifest asserts it equals the analytical default, so
this script is a one-time backfill rather than part of the pipeline.

Usage
-----
    .venv/bin/python scripts/analysis/stamp_c_exotic_applied.py
    .venv/bin/python scripts/analysis/stamp_c_exotic_applied.py --check
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from poverty_point.signaling_core import (  # noqa: E402
    AggregationParams,
    critical_threshold,
)

# The fixed-point batch's value, and the commit whose tree carries it.
BATCH_C_EXOTIC = 0.0469
MATCHING_COMMIT = "cc52fc7"
BATCH_LOG = "results/analysis/sweep_batch_fixedpoint.log"

NOTE = (
    "Produced by scripts/run_exotic_fixedpoint_rerun.sh at "
    f"C_exotic = {BATCH_C_EXOTIC}. The recorded git_head is HEAD at write time, "
    f"which for the earliest steps of the batch predates {MATCHING_COMMIT}, the "
    "commit that carries this value; the batch was launched from a working tree "
    f"that already held it. {MATCHING_COMMIT} is the commit whose tree "
    "reproduces this run. Recorded under final-branch-review finding BL-8, which "
    "noted that git_head alone identifies a tree and not the parameters a run "
    f"used, and that the only prior witness was {BATCH_LOG}, which .gitignore "
    "excludes."
)

TARGETS = [
    "results/ablation/phase_transition_sweep.json",
    "results/ablation/phase_transition_summary.json",
    "results/ablation/memory_probe.json",
    "results/ablation/initial_adoption_experiment.json",
    "results/ablation/factorial_channel_ablation.json",
    "results/analysis/figure_8_ensemble.json",
    "results/analysis/price_decomposition.json",
    "results/analysis/phase_space_replicated.json",
    "results/analysis/phase_space_fine.json",
    "results/calibration_replicates/calibration_replicates.json",
    "figures/supplemental/figure_S10_obligation_network.provenance.json",
    "figures/supplemental/figure_S11_exotic_distance_decay.provenance.json",
]


def _consistency_check(data: Dict[str, Any], path: Path) -> str | None:
    """Refuse to stamp a file whose own threshold contradicts the value.

    Several outputs stamp ``sigma_star_regional`` for their own epsilon. That
    number is a function of C_exotic, so it is an independent witness to the
    cost the run used. Where one is present it must agree with what is being
    stamped, to about 1e-6.
    """
    eps = data.get("epsilon")
    stamped = data.get("sigma_star_regional")
    if eps is None or not isinstance(stamped, (int, float)):
        return None
    n_agg = int(data.get("n_agg") or 25)
    expected = critical_threshold(
        epsilon=float(eps), n_agg=n_agg,
        agg_params=AggregationParams(C_exotic=BATCH_C_EXOTIC))["sigma_star"]
    if abs(float(stamped) - expected) > 1e-6:
        return (f"{path.name} records sigma_star_regional {stamped!r}, but at "
                f"C_exotic {BATCH_C_EXOTIC} and epsilon {eps} it should be "
                f"{expected:.9f}. Refusing to stamp: this file may not be from "
                f"the fixed-point batch.")
    return f"sigma_star_regional {float(stamped):.9f} agrees at 1e-6"


def process(path: Path, check_only: bool) -> Dict[str, Any]:
    if not path.exists():
        return {"file": str(path.relative_to(ROOT)), "status": "absent"}
    with open(path) as f:
        data = json.load(f)

    witness = _consistency_check(data, path)
    if witness and witness.startswith(path.name):
        raise SystemExit(witness)

    current = data.get("C_exotic_applied")
    if current is not None:
        if float(current) != BATCH_C_EXOTIC:
            raise SystemExit(
                f"{path.name} already records C_exotic_applied {current!r}, "
                f"which is not {BATCH_C_EXOTIC}. Refusing to overwrite.")
        return {"file": str(path.relative_to(ROOT)), "status": "already stamped",
                "witness": witness}

    if check_only:
        return {"file": str(path.relative_to(ROOT)), "status": "would stamp",
                "witness": witness}

    data["C_exotic_applied"] = BATCH_C_EXOTIC
    data["code_state_note"] = NOTE
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return {"file": str(path.relative_to(ROOT)), "status": "stamped",
            "witness": witness}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="report what would change; exit 1 if anything would")
    args = ap.parse_args()

    results = [process(ROOT / t, args.check) for t in TARGETS]
    width = max(len(r["file"]) for r in results)
    for r in results:
        print(f"{r['status']:>15}  {r['file']:<{width}}  {r.get('witness') or ''}")
    pending = [r for r in results if r["status"] == "would stamp"]
    counts: Dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("\n" + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    if args.check and pending:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
