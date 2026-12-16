#!/usr/bin/env python3
"""Non-local share of chipped stone by sample, Gibson and Griffing 1994 Table 2.

Descriptive only. Reads the transcription of the printed table, checks each
row's cell sum against the printed total, and writes the non-local share
(every class except local pebble chert) of each row. No model is fitted.

Output: results/analysis/gibson_griffing_table2_shares.json
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "data" / "raw" / "gibson_griffing_1994" / "table2_chipped_stone.csv"
OUT_PATH = ROOT / "results" / "analysis" / "gibson_griffing_table2_shares.json"

CLASSES = ["LPC", "NOV", "NGF", "WHI", "OTEX"]
NONLOCAL = ["NOV", "NGF", "WHI", "OTEX"]
HINTERLAND_MIN_KM = 7.0  # the nine sites lie 7 to 32 km from Mound A


def load_rows():
    with open(CSV_PATH, newline="") as f:
        return list(csv.DictReader(f))


def cell(row, name):
    """Printed cell as an integer. The source's '~' (combined under WHI) is 0."""
    v = row[name].strip()
    return 0 if v == "~" else int(v)


def compute():
    out = []
    for row in load_rows():
        counts = {c: cell(row, c) for c in CLASSES}
        n = sum(counts.values())
        y = sum(counts[c] for c in NONLOCAL)
        dist = None if row["distance_km"] == "-" else float(row["distance_km"])
        out.append({
            "site": row["site"],
            "distance_km": dist,
            "source_group": row["source_group"] or None,
            "cell_sum": n,
            "printed_total": int(row["printed_total"]),
            "cells_match_printed_total": n == int(row["printed_total"]),
            "nonlocal_count": y,
            "nonlocal_share": y / n,
            "most_common_nonlocal_class": (
                None if row["NOV"].strip() == "~"
                else max(NONLOCAL, key=lambda c: counts[c])),
            "hinterland": dist is not None and dist >= HINTERLAND_MIN_KM,
        })
    return out


def main():
    rows = compute()
    pp = next(r for r in rows if r["site"] == "Poverty Point")
    hinter = [r for r in rows if r["hinterland"]]
    core = [r for r in rows if not r["hinterland"]]
    pooled_n = sum(r["cell_sum"] for r in core)
    pooled_y = sum(r["nonlocal_count"] for r in core)
    summary = {
        "source": "Gibson and Griffing 1994, Table 2, p. 224",
        "note": ("Descriptive shares of samples. Not a measure of the amount "
                 "of non-local stone at a site. No model is fitted."),
        "rows": rows,
        "poverty_point_share": pp["nonlocal_share"],
        "hinterland_share_min": min(r["nonlocal_share"] for r in hinter),
        "hinterland_share_max": max(r["nonlocal_share"] for r in hinter),
        "hinterland_sites_above_poverty_point": sorted(
            r["site"] for r in hinter
            if r["nonlocal_share"] > pp["nonlocal_share"]),
        "pooled_core_and_localities": {
            "nonlocal_count": pooled_y, "cell_sum": pooled_n,
            "nonlocal_share": pooled_y / pooled_n},
        "rows_not_matching_printed_total": [
            r["site"] for r in rows if not r["cells_match_printed_total"]],
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w") as f:
        json.dump(summary, f, indent=2)
    for r in rows:
        print(f"{r['site']:16s} n={r['cell_sum']:6d} nonlocal={r['nonlocal_count']:6d} "
              f"share={100 * r['nonlocal_share']:5.1f}%  top={r['most_common_nonlocal_class']}")
    print("above PP:", summary["hinterland_sites_above_poverty_point"])
    print("pooled:", summary["pooled_core_and_localities"])
    print("sum mismatch:", summary["rows_not_matching_printed_total"])
    print(f"wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
