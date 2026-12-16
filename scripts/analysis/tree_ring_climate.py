"""Climate signal of the Poverty Point white oak chronology, and the regional
drought record it can be compared with.

Inputs
  pdfs/Stahle_Edmondson_Stahle-2013-PPWorkbook_dendrogeomorphological_data.xlsx
      sheet "9. ARSTAN_OUT": annual ring-width indices 1855-2010 (not tracked;
      unpublished data of Stahle, Edmondson, and Stahle 2013).
  data/raw/noaa_louisiana_division_2/
      NOAA instrumental records for Louisiana Climate Division 2 (1895-) and
      the Living Blended Drought Atlas June-August PMDI for the same division
      (997-2015). See the README in that folder.

Four questions
  1. How strongly does ring width at the site follow summer moisture?
     Normal linear regression of the residual index on June-August PMDI,
     1895-2010. The predictor was fixed in advance as June-August PMDI because
     that is the quantity the 1,000-year reconstruction estimates. Monthly
     correlations are reported as description only.
  2. How variable is growing-season rainfall in the instrumental record, in
     absolute terms?
  3. How often did severe summer drought occur over 997-2015, and how much did
     that frequency change from century to century?
  4. What recurrence interval of severe drought does that record give, on the
     scale of the manuscript's shortfall interval T?

Statistical method
  The regression uses the conjugate normal-inverse-gamma prior, for which the
  posterior is exact. Draws are independent samples from that posterior, so
  there are no Markov chains and no convergence diagnostics to report. Stan is
  not used for this reason. Priors (stated on the scale of the data, where the
  index has mean near 1 and PMDI runs from about -6 to +6):
      intercept ~ Normal(1, 1^2 * s2), slope ~ Normal(0, 1^2 * s2),
      s2 ~ Inverse-Gamma(1, 0.05)
  The slope prior allows a change of the whole index range per PMDI unit and is
  weak against 116 observations. A prior-sensitivity run multiplies both prior
  standard deviations by 10.
  Frequencies use a Beta(1, 1) prior and report the equal-tailed 95% interval.
  Years in a tree-ring or drought series are autocorrelated, so the binomial
  interval is too narrow. An effective sample size from the lag-1
  autocorrelation is used to widen it, and both are reported.

None of this measures conditions at 3650-3050 cal BP, and none of it measures
food returns.

Run: python3 scripts/analysis/tree_ring_climate.py
"""
import glob
import json
import warnings
from pathlib import Path

import numpy as np
import openpyxl
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "pdfs" / "Stahle_Edmondson_Stahle-2013-PPWorkbook_dendrogeomorphological_data.xlsx"
NOAA = ROOT / "data" / "raw" / "noaa_louisiana_division_2"
OUT = ROOT / "results" / "analysis" / "tree_ring_climate.json"
SEED = 20261130
N_DRAWS = 20000
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def load_chronology():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ws = openpyxl.load_workbook(WORKBOOK, data_only=True, read_only=True)["9. ARSTAN_OUT"]
        rows = [r[:8] for r in ws.iter_rows(values_only=True)
                if isinstance(r[0], (int, float)) and 1800 < r[0] < 2100]
    a = np.array(rows, dtype=float)
    assert a.shape[0] == 156 and a[0, 0] == 1855 and a[-1, 0] == 2010
    return {int(r[0]): {"num": int(r[1]), "std": r[5], "res": r[6]} for r in a}


def load_monthly(element):
    (fn,) = glob.glob(str(NOAA / f"climdiv_{element}_*.txt"))
    out = {}
    for line in open(fn):
        vals = [float(x) for x in line[10:].split()]
        year = int(line[6:10])
        if year <= 2025:  # 2026 is incomplete in the 2026-11-05 release
            assert len(vals) == 12 and min(vals) > -9, line
            out[year] = vals
    return out


def load_lbda():
    out = {}
    for line in open(NOAA / "lbda_jja_pmdi_recalib_2015_division_1602.txt"):
        key, val = line.split()
        if val != "NA":
            out[int(key[6:])] = float(val)
    return out


def lag1(x):
    d = np.asarray(x, dtype=float) - np.mean(x)
    return float((d[1:] * d[:-1]).sum() / (d * d).sum())


def beta_interval(k, n, n_eff=None):
    """Equal-tailed 95% interval of a rate under Beta(1, 1). If n_eff is given,
    the counts are scaled to that effective sample size."""
    if n_eff is not None:
        k, n = k * n_eff / n, n_eff
    lo, hi = stats.beta.ppf([0.025, 0.975], 1 + k, 1 + n - k)
    return [round(float(lo), 4), round(float(hi), 4)]


def conjugate_regression(x, y, prior_sd_scale=1.0, rng=None):
    """Exact posterior draws for y = a + x b + e, e ~ Normal(0, s2).
    x is one predictor or a matrix with one column per predictor."""
    n = len(y)
    X = np.column_stack([np.ones(n), x])
    k = X.shape[1]
    m0 = np.array([1.0] + [0.0] * (k - 1))
    V0inv = np.eye(k) / prior_sd_scale ** 2
    a0, b0 = 1.0, 0.05
    Vn = np.linalg.inv(V0inv + X.T @ X)
    mn = Vn @ (V0inv @ m0 + X.T @ y)
    an = a0 + n / 2
    bn = b0 + 0.5 * (y @ y + m0 @ V0inv @ m0 - mn @ np.linalg.inv(Vn) @ mn)
    s2 = stats.invgamma.rvs(an, scale=bn, size=N_DRAWS, random_state=rng)
    z = rng.standard_normal((N_DRAWS, k))
    L = np.linalg.cholesky(Vn)
    beta = mn + (z @ L.T) * np.sqrt(s2)[:, None]
    return beta, s2


def q(v, digits=3):
    lo, med, hi = np.percentile(v, [2.5, 50, 97.5])
    return {"median": round(float(med), digits), "interval_95": [round(float(lo), digits), round(float(hi), digits)]}


def main():
    rng = np.random.default_rng(SEED)
    ch = load_chronology()
    pcp, tmp, pdsi, pmdi = (load_monthly(e) for e in ("pcpndv", "tmpcdv", "pdsidv", "pmdidv"))
    lbda = load_lbda()
    result = {
        "note": ("Modern tree growth and regional drought records. Not a record of the occupation "
                 "and not a measure of food returns."),
        "seed": SEED,
        "posterior_draws": N_DRAWS,
    }

    # ---- 1. Climate response of the site chronology, 1895-2010 --------------
    years = [y for y in range(1895, 2011) if y in pmdi]
    res = np.array([ch[y]["res"] for y in years])
    std = np.array([ch[y]["std"] for y in years])
    jja = np.array([np.mean(pmdi[y][5:8]) for y in years])
    monthly = {}
    for name, d in (("precipitation", pcp), ("pdsi", pdsi), ("temperature", tmp)):
        monthly[name] = {m: round(float(np.corrcoef(res, [d[y][i] for y in years])[0, 1]), 2)
                         for i, m in enumerate(MONTHS)}
    beta, s2 = conjugate_regression(jja, res, 1.0, rng)
    fitted = beta[:, [0]] + beta[:, [1]] * jja[None, :]
    var_fit = fitted.var(axis=1)
    r2 = var_fit / (var_fit + s2)
    # posterior predictive check: number of years with index below 0.7
    yrep = fitted + rng.standard_normal(fitted.shape) * np.sqrt(s2)[:, None]
    ppc = (yrep < 0.7).sum(axis=1)
    beta_wide, s2_wide = conjugate_regression(jja, res, 10.0, rng)
    # Second model, added after the first was examined: the lowest-growth year
    # (1955) followed the severe drought of 1954 and was not itself a dry summer,
    # so the previous summer's PMDI is added as a second predictor. Growth that
    # depends on the previous year's reserves is a standard feature of oak
    # chronologies. This model was not specified in advance.
    years2 = [y for y in years if (y - 1) in pmdi]
    res2 = np.array([ch[y]["res"] for y in years2])
    std2 = np.array([ch[y]["std"] for y in years2])
    X2 = np.column_stack([[np.mean(pmdi[y][5:8]) for y in years2],
                          [np.mean(pmdi[y - 1][5:8]) for y in years2]])
    lagged = {}
    for name, resp in (("residual_index", res2), ("standardized_index", std2)):
        b2, s22 = conjugate_regression(X2, resp, 1.0, rng)
        fit2 = b2[:, [0]] + b2[:, 1:] @ X2.T
        v2 = fit2.var(axis=1)
        lagged[name] = {
            "n_years": len(years2),
            "slope_current_summer": q(b2[:, 1], 4),
            "slope_previous_summer": q(b2[:, 2], 4),
            "probability_previous_summer_slope_positive": round(float((b2[:, 2] > 0).mean()), 4),
            "bayesian_r2": q(v2 / (v2 + s22)),
        }
    severe = jja <= -3
    result["climate_response_1895_2010"] = {
        "n_years": len(years),
        "response": "residual index",
        "predictor": "June-August mean Palmer Modified Drought Index, Louisiana Climate Division 2",
        "pearson_r_residual_index": round(float(np.corrcoef(res, jja)[0, 1]), 3),
        "pearson_r_standardized_index": round(float(np.corrcoef(std, jja)[0, 1]), 3),
        "slope_index_per_pmdi_unit": q(beta[:, 1], 4),
        "probability_slope_positive": round(float((beta[:, 1] > 0).mean()), 4),
        "intercept": q(beta[:, 0]),
        "residual_sd": q(np.sqrt(s2)),
        "bayesian_r2": q(r2),
        "growth_change_from_pmdi_0_to_minus_3": q(-3 * beta[:, 1]),
        "prior_sensitivity_slope_prior_sd_x10": q(beta_wide[:, 1], 4),
        "posterior_predictive_check": {
            "statistic": "number of years with residual index below 0.7",
            "observed": int((res < 0.7).sum()),
            "replicated": q(ppc, 1),
        },
        "severe_drought_summers_pmdi_le_minus_3": {
            "n": int(severe.sum()),
            "years": [int(y) for y, s in zip(years, severe) if s],
            "mean_residual_index": round(float(res[severe].mean()), 3),
            "n_with_index_below_0.8": int((res[severe] < 0.8).sum()),
        },
        "ten_lowest_growth_years": [
            {"year": int(years[i]), "residual_index": round(float(res[i]), 3), "jja_pmdi": round(float(jja[i]), 2),
             "jja_pmdi_previous_year": (round(float(np.mean(pmdi[years[i] - 1][5:8])), 2)
                                        if (years[i] - 1) in pmdi else None)}
            for i in np.argsort(res)[:10]
        ],
        "model_with_previous_summer_not_prespecified": lagged,
        "years_named_as_droughts_in_the_report": {
            str(y): {"jja_pmdi": round(float(np.mean(pmdi[y][5:8])), 2),
                     "jja_pmdi_previous_year": round(float(np.mean(pmdi[y - 1][5:8])), 2),
                     "lowest_monthly_pdsi_in_year": round(float(min(pdsi[y])), 2)}
            for y in (1918, 1925, 1955, 1956, 1988, 1998, 2000)
        },
        "monthly_correlations_residual_index_descriptive": monthly,
    }

    # ---- 2. Instrumental rainfall variability, 1895-2025 --------------------
    yrs = sorted(pcp)
    grow = np.array([sum(pcp[y][3:9]) for y in yrs]) * 25.4       # April-September, mm
    annual = np.array([sum(pcp[y]) for y in yrs]) * 25.4
    rel = grow / grow.mean()
    n_eff = len(rel) * (1 - lag1(rel)) / (1 + lag1(rel))
    result["instrumental_rainfall"] = {
        "first_year": yrs[0], "last_year": yrs[-1], "n_years": len(yrs),
        "april_september_mean_mm": round(float(grow.mean()), 0),
        "april_september_cv": round(float(grow.std(ddof=1) / grow.mean()), 3),
        "annual_mean_mm": round(float(annual.mean()), 0),
        "annual_cv": round(float(annual.std(ddof=1) / annual.mean()), 3),
        "april_september_lag1_autocorrelation": round(lag1(rel), 3),
        "driest_april_september": {"year": int(yrs[int(np.argmin(rel))]), "fraction_of_mean": round(float(rel.min()), 2)},
        "seasons_below_75_percent_of_mean": {
            "n": int((rel < 0.75).sum()),
            "rate_interval_95": beta_interval(int((rel < 0.75).sum()), len(rel)),
            "rate_interval_95_effective_n": beta_interval(int((rel < 0.75).sum()), len(rel), min(n_eff, len(rel))),
        },
        "seasons_below_60_percent_of_mean": {"n": int((rel < 0.60).sum())},
    }

    # ---- 3 and 4. Summer drought, 997-2015 ---------------------------------
    ly = np.array(sorted(lbda))
    lv = np.array([lbda[y] for y in ly])
    recon = ly <= 1978
    cal = [y for y in range(1895, 1979)]
    r_cal = float(np.corrcoef([lbda[y] for y in cal], [np.mean(pmdi[y][5:8]) for y in cal])[0, 1])
    centuries = []
    for c0 in range(1000, 2000, 100):
        m = (ly >= c0) & (ly < c0 + 100)
        centuries.append({"century_start": c0, "n_years": int(m.sum()),
                          "n_pmdi_le_minus_3": int((lv[m] <= -3).sum()),
                          "n_pmdi_le_minus_2": int((lv[m] <= -2).sum()),
                          "sd": round(float(lv[m].std(ddof=1)), 2)})
    def block(mask, label):
        v = lv[mask]
        rho = lag1(v)
        ne = min(len(v), len(v) * (1 - rho) / (1 + rho))
        out = {"label": label, "n_years": int(len(v)), "mean": round(float(v.mean()), 2),
               "sd": round(float(v.std(ddof=1)), 2), "lag1_autocorrelation": round(rho, 3),
               "effective_n": round(float(ne), 0)}
        for thr in (-2, -3, -4):
            k = int((v <= thr).sum())
            lo, hi = beta_interval(k, len(v), ne)
            out[f"pmdi_le_{abs(thr)}"] = {
                "n": k, "rate": round(k / len(v), 4),
                "rate_interval_95": beta_interval(k, len(v)),
                "rate_interval_95_effective_n": [lo, hi],
                "mean_recurrence_years": round(len(v) / k, 1) if k else None,
                "recurrence_interval_95_effective_n": [round(1 / hi, 1), round(1 / lo, 1)],
            }
        return out
    n3 = [c["n_pmdi_le_minus_3"] for c in centuries]
    result["summer_drought_997_2015"] = {
        "source": "Living Blended Drought Atlas, June-August PMDI, Louisiana Climate Division 2",
        "caveats": [
            "Reconstructed from tree rings through 1978 and instrumental after.",
            "Palmer indices are standardized to local climate, so the share of years in a drought class is "
            "similar in most regions by construction. The record shows how drought frequency changed over "
            "time at this location. It does not show that this region is more variable than others.",
            "The record begins in 997 CE, about 2,000 years after the Poverty Point occupation ended.",
        ],
        "first_year": int(ly.min()), "last_year": int(ly.max()),
        "reconstruction_vs_instrumental_r_1895_1978": round(r_cal, 3),
        "reconstructed_997_1854": block((ly <= 1854), "997-1854"),
        "chronology_window_1855_2010": block((ly >= 1855) & (ly <= 2010), "1855-2010"),
        "all_reconstructed_997_1978": block(recon, "997-1978"),
        "by_century": centuries,
        "severe_drought_years_per_century_min_max": [min(n3), max(n3)],
        "longest_run_of_consecutive_years_le_minus_2": int(max(
            (len(s) for s in "".join("1" if v <= -2 else "0" for v in lv[recon]).split("0")), default=0)),
    }
    b = result["summer_drought_997_2015"]["all_reconstructed_997_1978"]["pmdi_le_3"]
    result["comparison_with_scenario"] = {
        "scenario_recurrence_interval_years": 10,
        "scenario_magnitude": 0.45,
        "severe_summer_drought_recurrence_years_997_1978": b["mean_recurrence_years"],
        "interval_95": b["recurrence_interval_95_effective_n"],
        "pmdi_value_exceeded_in_one_year_in_ten": round(float(np.percentile(lv[recon], 10)), 2),
        "statement": ("The recurrence of severe summer drought is close to the scenario interval. The "
                      "magnitude of a shortfall in food cannot be read from a drought index or from ring "
                      "width, so the scenario magnitude remains an assumption."),
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
