"""Sensitivity of the EPA Level IV ecoregion diversity measure to buffer radius.

The static-diversity analysis (gis_epsilon_eparegions.py, Supplemental S12)
uses a 25 km circular buffer. Kelly (2013:97) gives 20 to 30 km as the maximum
comfortable daily ROUND TRIP for hunters on foot, which is a one-way radius of
10 to 15 km. This script recomputes the per-site class count, Shannon index H,
and the mapped epsilon at 10, 15, and 25 km so the manuscript can report
whether the site ordering depends on the radius.

It reuses the site list, ecoregion loader, and Shannon function of
gis_epsilon_eparegions.py and does not touch that script's output.

Output: results/gis/gis_buffer_sensitivity.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
from scipy.stats import spearmanr
from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gis_epsilon_eparegions as base  # noqa: E402

RADII_KM = (10.0, 15.0, 25.0)


def measure(eco, radius_km):
    rows = {}
    for name, _smithsonian, lon, lat in base.SITES:
        pt = gpd.GeoSeries([Point(lon, lat)], crs='EPSG:4326').to_crs(eco.crs).iloc[0]
        buf = pt.buffer(radius_km * 1000.0)
        hits = eco[eco.intersects(buf)]
        areas = {}
        for _, row in hits.iterrows():
            a = row.geometry.intersection(buf).area
            if a > 0:
                key = f"{row['US_L4CODE']}: {row['US_L4NAME']}"
                areas[key] = areas.get(key, 0.0) + a / 1e6
        H = base.shannon(areas)
        rows[name] = {
            'n_l4_classes': len(areas),
            'H': H,
            'epsilon_gis_l4': min(0.5, 0.5 * H / np.log(5)),
        }
    return rows


def main():
    eco = base.load_ecoregions()
    eco = eco[eco.geometry.notna()]
    by_radius = {f'{r:g}': measure(eco, r) for r in RADII_KM}

    names = [s[0] for s in base.SITES]
    ref = [by_radius['25'][n]['H'] for n in names]
    rank_agreement = {}
    for r in RADII_KM:
        key = f'{r:g}'
        vals = [by_radius[key][n]['H'] for n in names]
        rho, _ = spearmanr(ref, vals)
        order = sorted(names, key=lambda n: -by_radius[key][n]['H'])
        rank_agreement[key] = {
            'spearman_rho_H_vs_25km': float(rho),
            'poverty_point_rank_by_H': order.index('Poverty Point') + 1,
            'order_by_H': order,
        }

    print(f"{'Site':<22}" + ''.join(f"{f'{r:g} km: n  H':>18}" for r in RADII_KM))
    for n in names:
        print(f'{n:<22}' + ''.join(
            f"{by_radius[f'{r:g}'][n]['n_l4_classes']:>11d} {by_radius[f'{r:g}'][n]['H']:>6.2f}"
            for r in RADII_KM))
    for k, v in rank_agreement.items():
        print(f"{k} km: rho vs 25 km = {v['spearman_rho_H_vs_25km']:+.2f}, "
              f"Poverty Point rank = {v['poverty_point_rank_by_H']} of {len(names)}")

    out = Path(__file__).resolve().parent.parent.parent / 'results' / 'gis' / 'gis_buffer_sensitivity.json'
    with open(out, 'w') as f:
        json.dump({
            'radii_km': list(RADII_KM),
            'by_radius': by_radius,
            'rank_agreement': rank_agreement,
            'note': ('Descriptive sensitivity check. Spearman rho is a rank '
                     'summary across eleven sites, not an inferential test. '
                     'Seven of the eleven site positions are unverified (Table 2).'),
            'radius_source': 'Kelly 2013:97, 20-30 km maximum comfortable daily round trip',
        }, f, indent=2)
    print(f'Wrote {out}')


if __name__ == '__main__':
    main()
