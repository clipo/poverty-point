"""Construction-event density at Poverty Point and Watson Brake.

Blind-audit findings C8 and A12. Section 6.8 reports a headline ratio of 47 to
85 times, built from Poverty Point's at least 100 events over a 75-year
construction window against Watson Brake's 11 to 20 events over "~700 years".
Two problems sit under that number.

  A12. The 700-year figure is the manuscript's own 5400-4700 cal BP occupation
  bracket applied to construction. Saunders et al. 2005b put minor earthworks at
  ca. 3500 B.C., substantial mound-raising from ca. 3350 B.C., and abandonment
  "some time after 3000 B.C.", which is at least 500 years, not 700. The span is
  a lower bound, so the density is an upper bound and the ratio an upper bound.

  C8. The 75-year denominator is chosen rather than argued. The 64 ridge
  components, 36 post circles and 16 prepared surfaces are not independently
  dated into the 3300-3225 cal BP earthwork window, and the site's Bayesian
  occupation estimate is 164 to 397 years (95.4% hpd). Using the occupation span
  cuts Poverty Point's density by a factor of two to five.

The two corrections push the ratio in opposite directions, so the honest
statement is a range with its inputs shown, not a point estimate. This script
computes the density under both denominator conventions at both sites and
reports the ratio as a range.

All chronology values come from the manuscript and the supplement as cited in
the SITES dict below; nothing is estimated here.

Output: results/sensitivity/event_density.json
"""
from pathlib import Path
import json
from itertools import product

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = PROJECT_ROOT / "results" / "sensitivity" / "event_density.json"

SITES = {
    "Poverty Point": {
        "events": {
            "low": 100,
            "high": 100,
            "source": ("At least 100 documented construction events: 64 distinct ridge "
                       "construction components (Hargrave et al. 2021), 16 sequential "
                       "prepared activity surfaces beneath Mound C (Ortmann 2010), the "
                       "build-decommission-rebuild cycles in the 36 plaza post circles "
                       "(Clay 2023), and Mound A (Ortmann and Kidder 2013). The manuscript "
                       "states only the 'at least 100' lower bound, so 100 "
                       "is used as both ends here and every Poverty Point density and "
                       "every ratio below is a lower bound on the event side."),
            "caveat": ("None of these components is independently dated into the "
                       "3300-3225 cal BP earthwork window (audit C8)."),
        },
        "construction_window_years": {
            "low": 75, "high": 75,
            "source": ("Active earthwork construction compressed into roughly 75 years, "
                       "3300-3225 cal BP (Kidder and Grooms 2024), from Bayesian "
                       "modeling of 157 radiocarbon dates."),
        },
        "occupation_span_years": {
            "low": 164, "high": 397,
            "source": ("Occupation of 164-397 years, 95.4% hpd, 3535-3135 cal BP "
                       "(Kidder and Grooms 2024)."),
        },
    },
    "Watson Brake": {
        "events": {
            "low": 11, "high": 20,
            "source": ("11 mounds with episodic construction and 200-plus-year "
                       "inter-stage gaps (Saunders et al. 2005b); the manuscript's "
                       "11-20 range counts mound stages. Both the 11-mound count and "
                       "the inter-stage gaps are verified against the source."),
        },
        "construction_window_years": {
            "low": 500, "high": 700,
            "source": ("At least 500 years: Saunders et al. 2005b put minor earthworks "
                       "at ca. 3500 B.C., substantial mound-raising from ca. 3350 B.C., "
                       "and abandonment some time after 3000 B.C. The 700-year figure "
                       "the manuscript uses is its own 5400-4700 cal BP occupation "
                       "bracket applied to construction (audit A12), so it is carried "
                       "here as the upper end of the span, not as the cited value."),
        },
        "occupation_span_years": {
            "low": 700, "high": 700,
            "source": ("5400-4700 cal BP occupation bracket as stated in §5.1. Watson "
                       "Brake has no Bayesian occupation model comparable to Poverty "
                       "Point's, so the occupation and the upper construction span "
                       "coincide."),
        },
    },
}

CONVENTIONS = [
    ("construction_window", "construction_window_years",
     "dated construction window per site"),
    ("occupation_span", "occupation_span_years",
     "full occupation span per site"),
]


def density_range(events, years):
    """Events per year: lowest is fewest events over the longest span."""
    lo = events["low"] / years["high"]
    hi = events["high"] / years["low"]
    return lo, hi


def main():
    results = {}
    print(f"{'Site':16s} {'denominator':36s} {'events':>11s} {'years':>11s} "
          f"{'events/yr':>19s}")
    print("-" * 96)
    for site, data in SITES.items():
        results[site] = {}
        for key, field, label in CONVENTIONS:
            ev, yr = data["events"], data[field]
            lo, hi = density_range(ev, yr)
            results[site][key] = {
                "denominator": label,
                "events": [ev["low"], ev["high"]],
                "years": [yr["low"], yr["high"]],
                "density_per_year": [lo, hi],
            }
            print(f"{site:16s} {label:36s} "
                  f"{ev['low']:5d}-{ev['high']:<5d} {yr['low']:5d}-{yr['high']:<5d} "
                  f"{lo:9.4f}-{hi:<9.4f}")

    print()
    print(f"{'Poverty Point over Watson Brake':62s} {'ratio range':>20s}")
    print("-" * 84)
    ratios = {}
    for (pk, _, plabel), (wk, _, wlabel) in product(CONVENTIONS, CONVENTIONS):
        pp = results["Poverty Point"][pk]["density_per_year"]
        wb = results["Watson Brake"][wk]["density_per_year"]
        lo, hi = pp[0] / wb[1], pp[1] / wb[0]
        ratios[f"PP_{pk}_over_WB_{wk}"] = {
            "poverty_point_denominator": plabel,
            "watson_brake_denominator": wlabel,
            "ratio_range": [lo, hi],
        }
        print(f"PP {plabel:36s} / WB {wlabel:36s} "
              f"{lo:6.1f}x-{hi:.1f}x")

    all_lo = min(r["ratio_range"][0] for r in ratios.values())
    all_hi = max(r["ratio_range"][1] for r in ratios.values())
    like_for_like = ratios["PP_construction_window_over_WB_construction_window"]["ratio_range"]

    print()
    print(f"Like-for-like (construction window at both sites): "
          f"{like_for_like[0]:.0f}x to {like_for_like[1]:.0f}x")
    print(f"Across every denominator pairing:                  "
          f"{all_lo:.0f}x to {all_hi:.0f}x")
    print()
    print("The manuscript's headline of 47x to 85x sits inside the like-for-like range")
    print("but rests on a 700-year Watson Brake construction span the cited source does")
    print("not give and a 75-year Poverty Point window whose event counts are not dated")
    print("into it. The range spans roughly an order of magnitude, so the direction of")
    print("the contrast is what the record supports, not the precise ratio.")

    payload = {
        "generated_by": "scripts/analysis/event_density.py",
        "audit_findings_addressed": ["C8", "A12"],
        "inputs": SITES,
        "densities": results,
        "ratios": ratios,
        "like_for_like_ratio_range": like_for_like,
        "full_ratio_range": [all_lo, all_hi],
        "published_headline": {
            "ratio_range": [47, 85],
            "watson_brake_span_years": 700,
            "poverty_point_window_years": 75,
            "note": ("The 700-year Watson Brake span is the manuscript's own occupation "
                     "bracket, not the span Saunders et al. 2005b gives, which is at "
                     "least 500 years (audit A12). The 75-year Poverty Point window is "
                     "chosen rather than argued, and the occupation span of 164-397 "
                     "years cuts the density by a factor of two to five (audit C8)."),
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w") as fh:
        json.dump(payload, fh, indent=2)
    print(f"\nWrote {OUT_PATH}")


if __name__ == "__main__":
    main()
