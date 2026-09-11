"""Axis-convention audit: regional sigma vs sigma_star(eps), site sigma_site
vs sigma_site_star(eps).

Standalone version of the one-off check from Task 0b
(docs/superpowers/plans/2026-09-02-canonical-mls-regeneration.md, Step 5),
promoted to a runnable script so `make analyses` can regenerate
results/analysis/axis_audit.json without a hand-typed heredoc. Reports the
PP and Watson Brake regional-vs-site threshold comparison and, for
traceability, what the pre-canonical site-axis sweep targets used to map to
on the regional axis (axis_convention.sweep_target_to_shortfall).

Output: results/analysis/axis_audit.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
sys.path.insert(0, str(ROOT / "src"))

from axis_convention import regional_threshold, site_threshold, sweep_target_to_shortfall  # noqa: E402


def main() -> None:
    out = {
        "convention": "regional sigma vs sigma_star(eps); site sigma_site vs sigma_site_star(eps)",
        "pp": {
            "sigma": 0.64, "epsilon": 0.35, "sigma_site": 0.64 * 0.65,
            "sigma_star": regional_threshold(0.35), "sigma_site_star": site_threshold(0.35),
            "ratio_regional": 0.64 / regional_threshold(0.35),
        },
        "wb": {
            "sigma": 0.56, "epsilon": 0.43, "sigma_site": 0.56 * 0.57,
            "sigma_star": regional_threshold(0.43, 8), "sigma_site_star": site_threshold(0.43, 8),
            "ratio_regional": 0.56 / regional_threshold(0.43, 8),
        },
        "old_sweep_targets": {
            str(t): sweep_target_to_shortfall(t, 0.35)
            for t in [0.20, 0.28, 0.36, 0.40, 0.44, 0.50, 0.55]
        },
    }
    out_path = ROOT / "results" / "analysis" / "axis_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=1))
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
