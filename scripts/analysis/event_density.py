"""Construction-event density at Poverty Point and Watson Brake.

Blind-audit findings C8 and A12. Section 6.8 reports a headline ratio of 47 to
85 times, built from Poverty Point's at least 100 events over a 75-year
construction window against Watson Brake's 11 to 20 events over "~700 years" (both
revised 2026-11-29; see the SITES dict).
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
  cuts Poverty Point's density by a factor of two to five. Since 2026-11-19 the
  construction window itself is a range, 75 to 265 years, because the 75-year
  figure is a published estimate that no model bounds (see
  PP_CONSTRUCTION_WINDOW below).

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

# Poverty Point construction window, in years (revised 2026-11-19).
# Until 2026-11-19 a single 75-year window was used and described as the
# output of Bayesian modeling by Kidder and Grooms (2024). It is not. The
# 3300-3225 cal BP interval is cited by Kidder and Grooms (2024:113) from
# Spivey et al. (2015). Their own Model 5 dates only material sealed beneath
# the earthworks (Start 3400-3200, End 3320-3045 cal BP, 95.4% hpd, p. 109),
# and no surface of any construction is dated (p. 109), so no model bounds
# the window. The window is therefore carried as a range:
#   low  75  : the published estimate (Spivey et al. 2015, cited and endorsed
#              in Kidder and Grooms 2024:113). It is not a lower limit set by
#              the dates; individual features were built in weeks to months.
#   mid  108 : midpoint of the Model 5 Start boundary (3300) to the midpoint
#              of the Model 4 SITE End boundary for site occupation
#              (3250-3135 cal BP, 95.4% hpd, Table 2, p. 106), 3192.5.
#   high 265 : older limit of the Model 5 Start boundary (3400) to the younger
#              limit of the occupation End boundary (3135).
PP_MODEL5_START_954 = (3400, 3200)
PP_OCCUPATION_END_954 = (3250, 3135)
PP_WINDOW_PUBLISHED = 75
PP_WINDOW_MID = round((sum(PP_MODEL5_START_954) - sum(PP_OCCUPATION_END_954)) / 2)
PP_WINDOW_MAX = PP_MODEL5_START_954[0] - PP_OCCUPATION_END_954[1]
PP_CONSTRUCTION_WINDOW = {
    "low": PP_WINDOW_PUBLISHED,
    "mid": PP_WINDOW_MID,
    "high": PP_WINDOW_MAX,
    "source": ("Low: 3300-3225 cal BP, the published estimate (Spivey et al. 2015, "
               "cited in Kidder and Grooms 2024:113); not a lower limit set by the "
               "dates. Mid: midpoint of the Model 5 Start boundary (3400-3200 cal BP, "
               "95.4% hpd; Kidder and Grooms 2024:109) to the midpoint of the site "
               "occupation End boundary (3250-3135 cal BP, 95.4% hpd; Kidder and "
               "Grooms 2024:106, Table 2). High: older limit of the first to younger "
               "limit of the second. Model 5 dates material beneath the earthworks; "
               "no construction surface is dated, so the window is not modeled."),
}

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
            "caveat": ("None of these components is independently dated into a "
                       "construction window (audit C8)."),
        },
        "construction_window_years": {
            "low": PP_CONSTRUCTION_WINDOW["low"],
            "high": PP_CONSTRUCTION_WINDOW["high"],
            "source": PP_CONSTRUCTION_WINDOW["source"],
        },
        "occupation_span_years": {
            "low": 164, "high": 397,
            "source": ("Occupation of 164-397 years, 95.4% hpd, 3535-3135 cal BP "
                       "(Kidder and Grooms 2024)."),
        },
    },
    "Watson Brake": {
        "events": {
            "low": 6, "high": 32,
            "source": ("Saunders et al. 2005b:639 report fills per mound: five mounds "
                       "with one fill, two with two, two with three, two with four, "
                       "Mound A with at least six, and three in its attached platform. "
                       "That is at least 32 fill units if each is one event (ridge "
                       "fills, one or two per ridge, are not counted), and at least 6 "
                       "events if fills in different mounds were raised together. The "
                       "authors give no site-wide count and state that further "
                       "subdivision into building stages cannot be supported by the "
                       "dates (2005b:650). Revised 2026-11-29 from 11-20, which is not "
                       "in the source."),
        },
        "construction_window_years": {
            "low": 500, "high": 825,
            "source": ("At least five centuries (Saunders et al. 2005b:663): earthworks "
                       "begun ca. 3500 B.C., last dated fill ca. 3000 B.C., and no "
                       "absolute date for the end (2005b:631, 646, 648). The upper end "
                       "runs to 2675 B.C., the close of ENSO Pulse 4 (2975-2675 B.C.), "
                       "the interval in which the authors place the end of building "
                       "(2005b:664). Revised 2026-11-29 from 500-700; the 700 was the "
                       "manuscript's own 5400-4700 cal BP bracket, which is not in the "
                       "source."),
        },
        "occupation_span_years": {
            "low": 500, "high": 825,
            "source": ("Same bracket as construction. Watson Brake has no Bayesian "
                       "occupation model, and the source gives no separate occupation "
                       "span."),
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
    print(f"The Poverty Point construction window is carried as {PP_CONSTRUCTION_WINDOW['low']}"
          f" to {PP_CONSTRUCTION_WINDOW['high']} years because no model bounds it (see")
    print("PP_CONSTRUCTION_WINDOW). The range spans about an order of magnitude, so the")
    print("direction of the contrast is what the record supports, not the precise ratio.")

    payload = {
        "generated_by": "scripts/analysis/event_density.py",
        "audit_findings_addressed": ["C8", "A12"],
        "inputs": SITES,
        "densities": results,
        "ratios": ratios,
        "like_for_like_ratio_range": like_for_like,
        "full_ratio_range": [all_lo, all_hi],
        "poverty_point_construction_window": PP_CONSTRUCTION_WINDOW,
        "superseded_2026_11_19": {
            "like_for_like_ratio_range_with_75_year_window": [33.3, 84.8],
            "note": ("Before 2026-11-19 the Poverty Point window was fixed at 75 years "
                     "and attributed to Bayesian modeling by Kidder and Grooms 2024, "
                     "which gave a like-for-like range of 33x to 85x."),
        },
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
