"""Descriptive summary of the Poverty Point white oak ring-width chronology.

Source: Stahle, Edmondson, and Stahle 2013, data workbook (sheet "9. ARSTAN_OUT"),
filed with the report in pdfs/ (not tracked). The chronology spans 1855 to 2010.
STD is the standardized index (ring width divided by a fitted spline, long-term
mean near 1). RES is the residual index, with year-to-year persistence removed.

This is a description of modern tree growth. It is not an estimate of the model's
uncertainty index, which is defined on food returns.

Run: python3 scripts/analysis/tree_ring_variability.py
"""
import json
from pathlib import Path

import numpy as np
import openpyxl

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "pdfs" / "Stahle_Edmondson_Stahle-2013-PPWorkbook_dendrogeomorphological_data.xlsx"
OUT = ROOT / "results" / "analysis" / "tree_ring_variability.json"
NAMED_DROUGHTS = (1918, 1925, 1955, 1956, 1988, 1998, 2000)  # report p. 7


def lag1(x):
    d = x - x.mean()
    return float((d[1:] * d[:-1]).sum() / (d * d).sum())


def describe(years, x):
    out = {
        "n_years": int(x.size),
        "first_year": int(years.min()),
        "last_year": int(years.max()),
        "mean": round(float(x.mean()), 3),
        "sd": round(float(x.std(ddof=1)), 3),
        "lag1_autocorrelation": round(lag1(x), 3),
        "min": round(float(x.min()), 3),
        "min_year": int(years[np.argmin(x)]),
        "max": round(float(x.max()), 3),
    }
    for thr in (0.8, 0.7, 0.6):
        n = int((x < thr).sum())
        out[f"years_below_{thr}"] = n
        out[f"mean_interval_years_below_{thr}"] = round(x.size / n, 1) if n else None
    return out


def main():
    ws = openpyxl.load_workbook(WORKBOOK, data_only=True, read_only=True)["9. ARSTAN_OUT"]
    rows = [r[:8] for r in ws.iter_rows(values_only=True)
            if isinstance(r[0], (int, float)) and 1800 < r[0] < 2100]
    a = np.array(rows, dtype=float)
    yr, num, std, res = a[:, 0], a[:, 1], a[:, 5], a[:, 6]
    assert a.shape[0] == 156 and yr[0] == 1855 and yr[-1] == 2010
    result = {
        "source": "Stahle, Edmondson, and Stahle 2013, PPWorkbook.xlsx, sheet 9 (ARSTAN output)",
        "note": "Index of tree growth, not of food returns. Descriptive only.",
        "max_radii": int(num.max()),
        "first_year_with_10_radii": int(yr[num >= 10].min()),
        "standardized": {
            "all_years": describe(yr, std),
            "ten_or_more_radii": describe(yr[num >= 10], std[num >= 10]),
        },
        "residual": {
            "all_years": describe(yr, res),
            "ten_or_more_radii": describe(yr[num >= 10], res[num >= 10]),
        },
        "years_standardized_below_0.6": [int(y) for y in yr[std < 0.6]],
        "named_drought_years": {
            str(y): {"standardized": float(std[yr == y][0]), "residual": float(res[yr == y][0])}
            for y in NAMED_DROUGHTS
        },
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
