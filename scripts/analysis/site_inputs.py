"""Single loader for the eleven LMV site inputs used by the cross-site analyses.

Every downstream script reads its per-site epsilon, ordinal monument-scale code,
zone weights, phenology access flags, n_agg and observed volume from
``data/sites/table2_site_inputs.json`` through this module. Nothing is hardcoded
in the analysis scripts any more.

Written for blind-audit remediation items A5 and A8:

  * A5. The coastal Pearl River pair (Claiborne, Cedarland) carries Table 2's
    published epsilon of 0.40, not the superseded 0.30 that the magnitude
    scripts hardcoded.
  * A8. Ordinal monument scale follows Table 2's published classes under the
    mapping stated in the Table 2 caption (very large = 3, mid = 2, small = 1,
    minimal = 0). The superseded coding gave Frenchman's Bend 1 (Table 2 says
    "Mid (5 mounds)" = 2) and the coastal pair 1 (Table 2 says "minimal" = 0).

Precision convention: ``epsilon_static`` returns the two-decimal value printed
in Table 2, which is the value the manuscript reports and the value the audit
reproduced. ``epsilon_static_exact`` returns the unrounded rubric value for
sensitivity work; the two differ because rounding to two decimals creates ties
among the interior sites that the rubric itself does not produce.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SITE_INPUTS_PATH = PROJECT_ROOT / "data" / "sites" / "table2_site_inputs.json"
# Ruling R5's source of record for earthwork volume. table2_site_inputs.json
# still carries an observed_volume_m3 column, but its own known-issues text
# says six of the eleven values there are wrong against this file, so the
# volume accessors below read this one instead.
MONUMENT_VOLUMES_PATH = PROJECT_ROOT / "data" / "sites" / "monument_volumes.json"
WATER_ROUTE_RESULTS = PROJECT_ROOT / "results" / "sensitivity" / "water_route_epsilon.json"


@lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    """Return the whole site-inputs document."""
    with SITE_INPUTS_PATH.open() as fh:
        return json.load(fh)


def site_order() -> list[str]:
    """Site names in the canonical Table 2 display order."""
    return [s["name"] for s in load()["sites"]]


def _by_name() -> dict[str, dict]:
    return {s["name"]: s for s in load()["sites"]}


def _column(getter, names: list[str] | None = None) -> list:
    idx = _by_name()
    for name in (names or site_order()):
        yield getter(idx[name])


def epsilon_static(names: list[str] | None = None) -> list[float]:
    """Table 2's printed epsilon (two decimals). Coastal pair = 0.40 (A5)."""
    return list(_column(lambda s: s["epsilon_static"]["table2_printed"], names))


def epsilon_static_exact(names: list[str] | None = None) -> list[float]:
    """Unrounded rubric epsilon = (H / ln 5) * 0.5."""
    return list(_column(lambda s: s["epsilon_static"]["value"], names))


def epsilon_phenology(names: list[str] | None = None) -> list[float]:
    """Full-access peak count rescaled to [0.10, 0.50] per §S16 Test A."""
    return list(_column(lambda s: s["epsilon_phenology"]["value"], names))


def phenology_peak_count(names: list[str] | None = None) -> list[int]:
    """Number of resource peaks a site reaches at full access (flag = 1.0)."""
    return list(_column(lambda s: s["phenology_access"]["full_access_peak_count"], names))


def phenology_access(names: list[str] | None = None) -> list[list[float]]:
    """[HM, SFS, SA, FWA, WF] access flags as coded in §S16 / Figure 15."""
    return list(_column(lambda s: list(s["phenology_access"]["values"]), names))


def epsilon_water_route(names: list[str] | None = None) -> list[float]:
    """Water-route epsilon from the stored §S17.4 result file.

    Read from ``results/sensitivity/water_route_epsilon.json`` when present so
    that a rerun of ``water_route_catchment_epsilon.py`` propagates, with the
    recorded copy in the data file as the fallback and as a drift check.
    """
    recorded = {s["name"]: s["epsilon_water_route"]["value"] for s in load()["sites"]}
    if WATER_ROUTE_RESULTS.exists():
        with WATER_ROUTE_RESULTS.open() as fh:
            live = {r["site"]: r["eps_water_route"] for r in json.load(fh)["sites"]}
        for name, value in recorded.items():
            if name in live and abs(live[name] - value) > 1e-6:
                print(f"  NOTE: water-route epsilon for {name} has drifted from the "
                      f"recorded {value:.6f} to {live[name]:.6f}; using the live value.")
        recorded.update({k: v for k, v in live.items() if k in recorded})
    return [recorded[name] for name in (names or site_order())]


def spearman_known(x, outcome):
    """Spearman correlation over the sites whose outcome is known.

    A monument class of None means that no evidence establishes the site's
    monument outcome for its period. Such a site is dropped, not coded.
    """
    from scipy.stats import spearmanr
    pairs = [(a, b) for a, b in zip(x, outcome) if b is not None]
    return spearmanr([a for a, _ in pairs], [b for _, b in pairs])


def n_known(outcome) -> int:
    """Number of sites with a known outcome."""
    return sum(b is not None for b in outcome)


def ordinal_scale(names: list[str] | None = None) -> list[int | None]:
    """Table 2's monument classes as ordinal codes (A8); None where unknown."""
    return list(_column(lambda s: s["monument_class"]["ordinal"], names))


def monument_class(names: list[str] | None = None) -> list[str]:
    return list(_column(lambda s: s["monument_class"]["class"], names))


def n_agg(names: list[str] | None = None) -> list[int]:
    """Per-site crowd size. UNSOURCED; withdrawn as an input under ruling R5."""
    return list(_column(lambda s: s["n_agg"]["value"], names))


@lru_cache(maxsize=1)
def _monument_volumes() -> dict[str, dict]:
    """Ruling R5's per-site volume record, keyed by site name."""
    with MONUMENT_VOLUMES_PATH.open() as fh:
        return json.load(fh)["sites"]


def observed_volume_m3(names: list[str] | None = None) -> list[float | None]:
    """Observed earthwork volume under ruling R5, None where UNVERIFIED.

    Reads data/sites/monument_volumes.json, which Task 4 rebuilt from 1 m
    USGS 3DEP LiDAR and published sources with a method and a two-sided
    uncertainty range per site. Five sites (Insley, Caney, Frenchman's Bend,
    Claiborne, Cedarland) have no verified volume and return None rather than
    a number, so a caller cannot silently treat an unknown as a value. Two
    sites return a real 0.0: J.W. Copes and Cowpen Slough have no earthwork,
    which is an observation and not a missing datum, and Table 2 records the
    same.

    The superseded column in table2_site_inputs.json is still readable through
    observed_volume_m3_superseded() for provenance work, and must not be used
    for analysis.
    """
    vols = _monument_volumes()
    out: list[float | None] = []
    for name in (names or site_order()):
        pref = vols[name]["preferred"]
        v = pref.get("volume_m3")
        out.append(None if v is None else float(v))
    return out


def volume_method(names: list[str] | None = None) -> list[str]:
    """How each volume was obtained: lidar, published, none, or unverified."""
    vols = _monument_volumes()
    return [vols[name]["preferred"].get("method", "unknown")
            for name in (names or site_order())]


def sites_with_verified_volume(names: list[str] | None = None) -> list[str]:
    """The site names that carry a volume, in canonical order."""
    order = names or site_order()
    return [n for n, v in zip(order, observed_volume_m3(order)) if v is not None]


def sites_without_verified_volume(names: list[str] | None = None) -> list[str]:
    """The UNVERIFIED sites, to be listed by any analysis that drops them."""
    order = names or site_order()
    return [n for n, v in zip(order, observed_volume_m3(order)) if v is None]


def observed_volume_m3_superseded(names: list[str] | None = None) -> list[float]:
    """The pre-R5 column from table2_site_inputs.json. Provenance only."""
    return list(_column(lambda s: s["observed_volume_m3"]["value"], names))


def zone_weights(names: list[str] | None = None) -> list[list[float]]:
    """Table 2 zone weights (aquatic, upland, drainage, mast, prairie)."""
    return list(_column(lambda s: list(s["zone_weights"]["values"]), names))


def trinomials(names: list[str] | None = None) -> list[str]:
    return list(_column(lambda s: s["trinomial"], names))


@lru_cache(maxsize=1)
def _coordinates() -> dict[str, tuple[float, float]]:
    """(lon, lat) per site from data/sites/late_archaic_sites.csv."""
    import csv

    path = PROJECT_ROOT / "data" / "sites" / "late_archaic_sites.csv"
    with path.open() as fh:
        return {row["name"]: (float(row["longitude"]), float(row["latitude"]))
                for row in csv.DictReader(fh)}


def coordinates(names: list[str] | None = None) -> list[tuple[float, float]]:
    """(lon, lat) in the canonical site order, from the sourced CSV."""
    coords = _coordinates()
    return [coords[name] for name in (names or site_order())]


def provenance_block() -> dict[str, Any]:
    """Provenance stanza to embed in every result file this data feeds."""
    doc = load()
    return {
        "site_inputs_file": str(SITE_INPUTS_PATH.relative_to(PROJECT_ROOT)),
        "site_inputs_schema": doc["schema"],
        "site_inputs_created": doc["created"],
        "site_inputs_provenance": doc["provenance"],
        "site_inputs_known_issues": doc["known_issues"],
    }


def as_dict(field: str) -> dict[str, Any]:
    """Convenience: {site name: value} for one of the accessor fields."""
    getters = {
        "epsilon_static": epsilon_static,
        "epsilon_static_exact": epsilon_static_exact,
        "epsilon_phenology": epsilon_phenology,
        "epsilon_water_route": epsilon_water_route,
        "ordinal_scale": ordinal_scale,
        "n_agg": n_agg,
        "observed_volume_m3": observed_volume_m3,
        "phenology_peak_count": phenology_peak_count,
    }
    names = site_order()
    return dict(zip(names, getters[field](names)))


if __name__ == "__main__":
    names = site_order()
    print(f"{'Site':22s} {'eps_st':>7s} {'eps_ph':>7s} {'eps_wr':>7s} "
          f"{'ord':>4s} {'n_agg':>6s} {'vol_m3':>9s}")
    print("-" * 68)
    for row in zip(names, epsilon_static(), epsilon_phenology(),
                   epsilon_water_route(), ordinal_scale(), n_agg(),
                   observed_volume_m3()):
        print(f"{row[0]:22s} {row[1]:7.2f} {row[2]:7.3f} {row[3]:7.4f} "
              f"{str(row[4]):>4s} {row[5]:6d} {row[6] if row[6] is None else round(row[6])!s:>9}")
    print(f"\nRead from {SITE_INPUTS_PATH}")
