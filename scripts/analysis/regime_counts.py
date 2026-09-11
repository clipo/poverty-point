"""Apply the stated regime-counting rule to the stored correlation matrix.

Blind-audit finding A10. Section 6.5 gives two incompatible regime counts four
lines apart, Figure 14's caption states the rule as "rho >= 0.6 clustering at
access >= 0.5", and the figure's bars came from an ``independent_regimes`` field
in ``results/sensitivity/water_route_epsilon.json`` that had been edited by hand
away from what the rule produces. Section S17.4's table gave a third set.

This script is the single place the rule is applied. It reads the access vectors
and the drainage correlation matrix from the water-route result file, applies
the rule as stated, and writes the per-site counts to
``results/sensitivity/regime_counts.json``. Figure 14 and the §S17.4 table both
read that file.

The rule, stated precisely so that it can be checked:

  1. A site's accessible regimes are the drainages whose access weight is at
     least ACCESS_THRESHOLD (0.5).
  2. Two accessible drainages belong to the same shortfall regime when their
     correlation is at least RHO_THRESHOLD (0.6). Regimes are the connected
     components under that relation, so grouping is single-linkage: a chain
     A-B-C at rho >= 0.6 on each link is one regime even if A and C are below
     the threshold.
  3. The regime count is the number of connected components. A site with one
     accessible drainage has one regime. A site with none has zero.

Correlation caveat. The off-diagonal entries of the matrix are not all measured.
The Mississippi, Yazoo, Tensas and Bayou Macon pairs come from the §S15 USGS
gauge analysis. The Upland, OuachitaSystem and PearlGulf rows are stipulated in
``water_route_catchment_epsilon.py``, whose own comment calls them interpolated.
There is no upland gauge in the repository (audit A11). The counts below inherit
that, and the Upland row is what raises Poverty Point and Lower Jackson from
three regimes to four.
"""
from pathlib import Path
import json

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WATER_ROUTE_JSON = PROJECT_ROOT / "results" / "sensitivity" / "water_route_epsilon.json"
OUT_PATH = PROJECT_ROOT / "results" / "sensitivity" / "regime_counts.json"

ACCESS_THRESHOLD = 0.5
RHO_THRESHOLD = 0.6

# What the three places in the manuscript carried before this script existed.
PUBLISHED_FIGURE_14B = {
    "Poverty Point": 4, "Lower Jackson": 4, "Watson Brake": 2,
    "Frenchman's Bend": 2, "Caney": 2, "Insley": 2, "Cowpen Slough": 1,
    "J.W. Copes": 2, "Jaketown": 3, "Claiborne": 2, "Cedarland": 2,
}
PUBLISHED_S17_4 = {
    "Poverty Point": 4, "Lower Jackson": 4, "Watson Brake": 2,
    "Frenchman's Bend": 2, "Caney": 2, "Insley": 2, "Cowpen Slough": 2,
    "J.W. Copes": 2, "Jaketown": 3, "Claiborne": 1, "Cedarland": 1,
}
S17_4_LABELS = {
    "Poverty Point": "BMacon + Tensas clustered, Mississippi, Yazoo, Upland",
    "Lower Jackson": "BMacon + Tensas clustered, Mississippi, Yazoo, Upland (partial access)",
    "Jaketown": "Mississippi, Yazoo, Upland",
    "Watson Brake": "OuachitaSystem, Upland",
    "Frenchman's Bend": "OuachitaSystem, Upland",
    "Insley": "BMacon + Tensas clustered, Upland",
    "Caney": "Tensas, Upland",
    "J.W. Copes": "Tensas, Upland",
    "Cowpen Slough": "OuachitaSystem, Upland",
    "Claiborne": "PearlGulf only",
    "Cedarland": "PearlGulf only",
}


def count_regimes(access, rho, names):
    """Connected components among accessible drainages at rho >= RHO_THRESHOLD."""
    idx = [i for i, a in enumerate(access) if a >= ACCESS_THRESHOLD]
    parent = {i: i for i in idx}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, i in enumerate(idx):
        for j in idx[a + 1:]:
            if rho[i, j] >= RHO_THRESHOLD:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[ri] = rj

    clusters: dict[int, list[str]] = {}
    for i in idx:
        clusters.setdefault(find(i), []).append(names[i])
    return len(clusters), sorted(clusters.values(), key=lambda c: names.index(c[0]))


def main():
    with WATER_ROUTE_JSON.open() as fh:
        data = json.load(fh)
    names = data["drainage_names"]
    rho = np.array(data["correlation_matrix"], dtype=float)

    rows = []
    print(f"{'Site':22s} {'rule':>5s} {'Fig 14B':>8s} {'§S17.4':>7s}  regimes")
    print("-" * 96)
    changed = []
    for site in data["sites"]:
        name = site["site"]
        access = site["access_vector"]
        n, clusters = count_regimes(access, rho, names)
        stored = site.get("independent_regimes")
        fig = PUBLISHED_FIGURE_14B.get(name)
        s17 = PUBLISHED_S17_4.get(name)
        label = "; ".join("+".join(c) for c in clusters) or "none"
        flag = ""
        if fig is not None and fig != n:
            changed.append((name, "Figure 14B and §6.5", fig, n))
            flag = " *"
        if s17 is not None and s17 != n:
            changed.append((name, "§S17.4 table", s17, n))
            flag = " *"
        print(f"{name:22s} {n:5d} {fig if fig is not None else '-':>8} "
              f"{s17 if s17 is not None else '-':>7}  {label}{flag}")
        rows.append({
            "site": name,
            "access_vector": access,
            "accessible_drainages": [d for d, a in zip(names, access)
                                     if a >= ACCESS_THRESHOLD],
            "independent_regimes": n,
            "regime_clusters": clusters,
            "regime_label": label,
            "eps_water_route": site.get("eps_water_route"),
            "stored_independent_regimes_before_rule": stored,
            "published_figure_14B": fig,
            "published_S17_4": s17,
            "s17_4_label": S17_4_LABELS.get(name),
        })

    print()
    if changed:
        print("Counts that change under the stated rule:")
        for name, where, old, new in changed:
            print(f"  {name:20s} {where:22s} {old} -> {new}")
    else:
        print("No site changes.")

    print()
    print("§S17.4 table as it should now read:")
    print()
    print("| Site | Independent regimes | eps_wr |")
    print("|---|---|---|")
    for r in sorted(rows, key=lambda r: (-r["independent_regimes"],
                                         -(r["eps_water_route"] or 0.0))):
        eps = r["eps_water_route"]
        print(f"| {r['site']} | {r['independent_regimes']} ({r['regime_label']}) | "
              f"{eps:.3f} |")

    payload = {
        "generated_by": "scripts/analysis/regime_counts.py",
        "audit_finding_addressed": "A10",
        "source_file": str(WATER_ROUTE_JSON.relative_to(PROJECT_ROOT)),
        "rule": {
            "access_threshold": ACCESS_THRESHOLD,
            "rho_threshold": RHO_THRESHOLD,
            "clustering": "connected components (single linkage) among accessible "
                          "drainages at rho >= rho_threshold",
            "stated_as": "rho >= 0.6 clustering at access >= 0.5 (Figure 14 caption)",
        },
        "correlation_caveat": (
            "Only the Mississippi, Yazoo, Tensas and Bayou Macon pairs come from the "
            "§S15 USGS gauge analysis. The Upland, OuachitaSystem and PearlGulf rows are "
            "stipulated in water_route_catchment_epsilon.py, whose own comment calls them "
            "interpolated, and there is no upland gauge in the repository (audit A11). "
            "The Upland row is what raises Poverty Point and Lower Jackson to four."),
        "drainage_names": names,
        "correlation_matrix": rho.tolist(),
        "sites": rows,
        "changes_against_published": [
            {"site": s, "location": w, "published": o, "under_rule": n}
            for s, w, o, n in changed
        ],
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w") as fh:
        json.dump(payload, fh, indent=2)
    print(f"\nWrote {OUT_PATH}")


if __name__ == "__main__":
    main()
