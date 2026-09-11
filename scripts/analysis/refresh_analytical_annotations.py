#!/usr/bin/env python3
"""Recompute the analytical threshold annotations carried in ABM result files.

Several simulation outputs record the analytical maintenance threshold
alongside the run: ``sigma_star_regional``, ``sigma_site_star`` and, in the
grid files, a per-row ``above_threshold`` flag. Those are not simulation
output. They are a pure function of the analytical parameters, stamped in at
write time so a reader can compare the run against the reference line
without recomputing it.

That makes them go stale whenever an analytical parameter moves after a run.
It happened in the blind-audit remediation: the rerun batch stamped
``sigma_star_regional = 0.4886`` from the interim C_exotic anchor of 0.0485,
and Task 5 then re-derived the anchor from the batch's own calibration cache
to 0.0467, which moves the threshold to 0.4866. C_exotic does not enter the
agent-based model at all (nothing outside signaling_core.py and the
parameters validator reads it), so the simulation output is unaffected and
only the stamped annotation is wrong.

This script recomputes the annotation in place from each file's own recorded
run parameters, never from a constant, and records what it did under
``analytical_annotation_refreshed``. It refuses to touch anything else: the
simulation fields are read but never written. Re-running it when nothing has
moved is a no-op that reports zero changes.

Usage
-----
    .venv/bin/python scripts/analysis/refresh_analytical_annotations.py
    .venv/bin/python scripts/analysis/refresh_analytical_annotations.py --check

``--check`` reports what would change and exits 1 if anything would, so it
can gate a manifest build.
"""
from __future__ import annotations

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from poverty_point.signaling_core import critical_threshold  # noqa: E402

# Files carrying a top-level annotation, and the file whose rows carry one.
TOP_LEVEL = [
    ROOT / "results" / "ablation" / "phase_transition_sweep.json",
    ROOT / "results" / "ablation" / "phase_transition_summary.json",
    ROOT / "results" / "ablation" / "memory_probe.json",
]
ROW_LEVEL = [
    (ROOT / "results" / "analysis" / "phase_space_fine.json", "results"),
]

N_AGG_DEFAULT = 25          # every one of these runs gathers 25 bands
TOLERANCE = 5e-7            # below this the stamped value is already current


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def _threshold(epsilon: float, n_agg: int) -> Tuple[float, float]:
    res = critical_threshold(epsilon=float(epsilon), n_agg=int(n_agg))
    return float(res["sigma_star"]), float(res["sigma_site_star"])


def _refresh_mapping(obj: Dict[str, Any], epsilon: float, n_agg: int,
                     sigma_key: str = "mean_sigma_regional") -> List[Dict[str, Any]]:
    """Restamp one dict's annotation, returning a record of each change."""
    regional, site = _threshold(epsilon, n_agg)
    changes: List[Dict[str, Any]] = []
    for key, new in (("sigma_star_regional", regional), ("sigma_site_star", site)):
        old = obj.get(key)
        if isinstance(old, (int, float)) and abs(float(old) - new) > TOLERANCE:
            changes.append({"key": key, "old": float(old), "new": new})
            obj[key] = new
    # The grid rows' above_threshold flag is derived from the same line.
    if "above_threshold" in obj and sigma_key in obj:
        new_flag = bool(float(obj[sigma_key]) > regional)
        if bool(obj["above_threshold"]) != new_flag:
            changes.append({"key": "above_threshold",
                            "old": bool(obj["above_threshold"]), "new": new_flag})
            obj["above_threshold"] = new_flag
    return changes


def refresh_file(path: Path, rows_key: str | None) -> Dict[str, Any]:
    """Refresh one file; returns a summary without writing if nothing moved."""
    if not path.exists():
        return {"file": str(path.relative_to(ROOT)), "status": "absent", "changes": []}
    with open(path) as f:
        data = json.load(f)

    changes: List[Dict[str, Any]] = []
    if rows_key is None:
        eps = data.get("epsilon")
        if eps is None:
            raise SystemExit(f"{path.name} records no epsilon; cannot recompute its threshold")
        n_agg = int(data.get("n_agg") or N_AGG_DEFAULT)
        changes = _refresh_mapping(data, float(eps), n_agg)
    else:
        rows = data[rows_key]
        n_agg = int(data.get("n_agg") or N_AGG_DEFAULT)
        n_rows_changed = 0
        detail: Dict[str, int] = {}
        for row in rows:
            row_changes = _refresh_mapping(row, float(row["epsilon"]), n_agg)
            if row_changes:
                n_rows_changed += 1
                for c in row_changes:
                    detail[c["key"]] = detail.get(c["key"], 0) + 1
        if n_rows_changed:
            changes = [{"key": k, "rows_changed": v} for k, v in sorted(detail.items())]
            changes.insert(0, {"key": "_rows", "rows_changed": n_rows_changed,
                               "rows_total": len(rows)})

    if not changes:
        return {"file": str(path.relative_to(ROOT)), "status": "current", "changes": []}

    data["analytical_annotation_refreshed"] = {
        "when": datetime.date.today().isoformat(),
        "git_head": _git_head(),
        "by": "scripts/analysis/refresh_analytical_annotations.py",
        "why": (
            "the analytical threshold stamped into this file was computed at an "
            "earlier value of an analytical parameter; it is recomputed here from "
            "this file's own recorded epsilon and n_agg. No simulation output was "
            "modified: the analytical cost parameters do not enter the ABM."
        ),
        "changes": changes,
    }
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return {"file": str(path.relative_to(ROOT)), "status": "refreshed", "changes": changes}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="report what would change and exit 1 if anything would")
    args = ap.parse_args()

    if args.check:
        stale = []
        for path in TOP_LEVEL + [p for p, _ in ROW_LEVEL]:
            if not path.exists():
                continue
            with open(path) as f:
                data = json.load(f)
            rows_key = dict((p, k) for p, k in ROW_LEVEL).get(path)
            n_agg = int(data.get("n_agg") or N_AGG_DEFAULT)
            targets = data[rows_key] if rows_key else [data]
            for obj in targets:
                eps = obj.get("epsilon", data.get("epsilon"))
                regional, site = _threshold(float(eps), n_agg)
                for key, new in (("sigma_star_regional", regional),
                                 ("sigma_site_star", site)):
                    old = obj.get(key)
                    if isinstance(old, (int, float)) and abs(float(old) - new) > TOLERANCE:
                        stale.append((str(path.relative_to(ROOT)), key, float(old), new))
                        break
        for f_, k, o, n in stale:
            print(f"STALE {f_}: {k} {o:.6f} -> {n:.6f}")
        print(f"\n{len(stale)} stale annotation(s)."
              if stale else "\nAll analytical annotations are current.")
        raise SystemExit(1 if stale else 0)

    summaries = [refresh_file(p, None) for p in TOP_LEVEL]
    summaries += [refresh_file(p, k) for p, k in ROW_LEVEL]
    for s in summaries:
        print(f"{s['status']:>9}  {s['file']}")
        for c in s["changes"]:
            if "rows_changed" in c:
                print(f"           {c['key']}: {c['rows_changed']} row(s)"
                      + (f" of {c['rows_total']}" if "rows_total" in c else ""))
            else:
                print(f"           {c['key']}: {c['old']} -> {c['new']}")
    n = sum(1 for s in summaries if s["status"] == "refreshed")
    print(f"\n{n} file(s) refreshed, "
          f"{sum(1 for s in summaries if s['status'] == 'current')} already current, "
          f"{sum(1 for s in summaries if s['status'] == 'absent')} absent.")


if __name__ == "__main__":
    main()
