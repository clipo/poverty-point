#!/usr/bin/env python3
"""Build docs/jamt/numbers_map_2026-09.md for the Plan 3 (2026-09-02) canonical-MLS
manuscript rewrite.

Re-runnable. Table 1 (numbers map) re-derives everything from the current
`results/analysis/canonical_results_manifest.json` and fresh greps of
`Manuscript.md` / `Supplemental.md`, so re-running after the manifest's
"pending" keys are filled in (background batch: phase_space_replicated.json,
calibration_replicates.json, phase_space_fine.json / ablation phase_transition
crossover reruns) will replace "PENDING" rows with real proposed values
without any other change to this script.

Table 2 (section inventory) maps every heading to the Plan 3 task that owns
it (from docs/superpowers/plans/2026-09-02-canonical-mls-manuscript.md) and to
the audit findings whose "PP location" line falls inside that heading's span
(from docs/jamt/mls_consistency_audit_2026-09-02.md §1). The heading spans are
recomputed from the live files each run; the finding-to-line mapping is
transcribed from the audit's §1 table (a frozen, dated document) and is not
expected to change unless the audit itself is revised.

Usage: .venv/bin/python scripts/analysis/build_numbers_map.py
Output: docs/jamt/numbers_map_2026-09.md
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "results/analysis/canonical_results_manifest.json"
MANUSCRIPT = ROOT / "docs/jamt/Manuscript.md"
SUPPLEMENTAL = ROOT / "docs/jamt/Supplemental.md"
AUDIT = ROOT / "docs/jamt/mls_consistency_audit_2026-09-02.md"
OUT = ROOT / "docs/jamt/numbers_map_2026-09.md"

# Sentinel for a Table 1 row-family that no manifest key backs. Such a row is
# neither "has a value" nor "pending"; it has to be resolved by hand.
NO_MANIFEST_KEY = "(none)"


# ---------------------------------------------------------------------------
# Manifest access helpers
# ---------------------------------------------------------------------------

def load_manifest():
    with open(MANIFEST_PATH) as f:
        return json.load(f)


def manifest_value(manifest, key, subkey=None):
    """Return (status, value_or_None, source_file) for entries[key] (and
    entries[key]['value'][subkey] if subkey given)."""
    entry = manifest["entries"].get(key)
    if entry is None:
        return "missing", None, None
    status = entry.get("status")
    if status != "ok":
        return status, None, entry.get("source_file")
    value = entry.get("value")
    if subkey is not None:
        if isinstance(value, dict) and subkey in value:
            value = value[subkey]
        else:
            return "missing-subkey", None, entry.get("source_file")
    return "ok", value, entry.get("source_file")


def fmt(x, nd=3):
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def pending_note(manifest, key):
    entry = manifest["entries"].get(key, {})
    note = entry.get("note", "")
    return f"PENDING (manifest key `{key}`; {note})" if note else f"PENDING (manifest key `{key}`)"


# ---------------------------------------------------------------------------
# Token groups: each group is one row-family in the numbers map. Every group
# carries the literal search pattern(s), the manifest key(s) that supply the
# replacement, the owning Plan 3 task, and whether the fix is a wording
# change (not just a digit swap).
# ---------------------------------------------------------------------------

def build_groups(manifest):
    g = []

    def add(label, patterns, task, new_value, manifest_keys, wording=False, note=""):
        g.append({
            "label": label,
            "patterns": patterns,
            "task": task,
            "new_value": new_value,
            "manifest_keys": manifest_keys,
            "wording": wording,
            "note": note,
        })

    # sigma* by epsilon --------------------------------------------------
    st, v035, src = manifest_value(manifest, "sigma_star_by_epsilon", "0.35")
    add("sigma* at PP epsilon=0.35 (old ~0.40)", [r"0\.40"], "T1/T3/T4/T6",
        f"{v035:.3f} (sigma_star_by_epsilon[0.35])" if st == "ok" else pending_note(manifest, "sigma_star_by_epsilon"),
        ["sigma_star_by_epsilon:0.35"])

    st, v0, src = manifest_value(manifest, "sigma_star_by_epsilon", "0.0")
    add("sigma* at epsilon=0 (old ~0.57)", [r"0\.57"], "T1",
        f"{v0:.3f} (sigma_star_by_epsilon[0.0])" if st == "ok" else pending_note(manifest, "sigma_star_by_epsilon"),
        ["sigma_star_by_epsilon:0.0"])

    st, v049, src = manifest_value(manifest, "sigma_star_by_epsilon", "0.49")
    add("sigma* at epsilon=0.49 / posterior 0.36 (ambiguous token, see context)", [r"0\.36"], "T1/T4/T6",
        (f"sigma*(eps=0.49)={v049:.3f} (sigma_star_by_epsilon[0.49]); "
         f"OR posterior rubric P_above={manifest['entries']['threshold_posterior_by_prior']['value']['rubric']['P_above_threshold_regional']:.2f} "
         "(threshold_posterior_by_prior.rubric) if this 0.36 is the posterior-probability token, not the threshold token"),
        ["sigma_star_by_epsilon:0.49", "threshold_posterior_by_prior:rubric.P_above_threshold_regional"],
        note="AMBIGUOUS token: 0.36 is used in the frozen text both as sigma*(eps=0.49) and as the old posterior P(sigma_eff>sigma*)=0.36 under the rubric prior. Disambiguate by context before applying.")

    # ABM crossovers ------------------------------------------------------
    st_r, cross_sig_reg, _ = manifest_value(manifest, "abm_crossover_regional_signal")
    st_n, cross_sig_nom, _ = manifest_value(manifest, "abm_crossover_site_nominal_signal")
    add("ABM signal-conditional crossover sigma_eff* (old 0.413)", [r"0\.413"], "T3",
        (f"regional={cross_sig_reg:.3f} (abm_crossover_regional_signal); "
         f"nominal site axis={cross_sig_nom:.3f} (abm_crossover_site_nominal_signal)")
        if st_r == "ok" and st_n == "ok"
        else pending_note(manifest, "abm_crossover_regional_signal") + " / abm_crossover_site_nominal_signal",
        ["abm_crossover_regional_signal", "abm_crossover_site_nominal_signal"])
    st_rr, cross_rnd_reg, _ = manifest_value(manifest, "abm_crossover_regional_random")
    st_rn, cross_rnd_nom, _ = manifest_value(manifest, "abm_crossover_site_nominal_random")
    add("ABM random-partner crossover sigma_eff* (old 0.400)", [r"0\.400\b"], "T3",
        (f"regional={cross_rnd_reg:.3f} (abm_crossover_regional_random); "
         f"nominal site axis={cross_rnd_nom:.3f} (abm_crossover_site_nominal_random)")
        if st_rr == "ok" and st_rn == "ok"
        else pending_note(manifest, "abm_crossover_regional_random") + " / abm_crossover_site_nominal_random",
        ["abm_crossover_regional_random", "abm_crossover_site_nominal_random"])

    # lambda_W ablation (removed under canonical form) --------------------
    st_full, v_full, _ = manifest_value(manifest, "ablation_sigma_star_full")
    st_ns, v_ns, _ = manifest_value(manifest, "ablation_sigma_star_nostock")
    st_abs, v_abs, _ = manifest_value(manifest, "ablation_shift_abs")
    ns_text = (
        f"remove; replace with no-stock counterfactual: sigma*_full={v_full:.3f} vs "
        f"sigma*_nostock={v_ns:.3f} (Delta={v_abs:.3f}, ~{100*v_abs/v_full:+.1f}%) "
        "(ablation_sigma_star_full, ablation_sigma_star_nostock, ablation_shift_abs)"
        if st_full == "ok" and st_ns == "ok" else "remove; replace with no-stock counterfactual (manifest keys pending)"
    )
    add("lambda_W ablation sigma* full (old 0.543 signal-blind)", [r"0\.543"], "T3", ns_text,
        ["ablation_sigma_star_full", "ablation_sigma_star_nostock", "ablation_shift_abs"], wording=True,
        note="lambda_W is no longer a free parameter (derived via C_model(lambda_W)=C_signal); no lambda_W ablation exists in canonical form.")
    add("lambda_W ablation +36% shift language", [r"36%"], "T3", ns_text,
        ["ablation_sigma_star_full", "ablation_sigma_star_nostock", "ablation_shift_abs"], wording=True)
    add("lambda_W ablation sigma* at lambda_W=0.30 (old 0.263)", [r"0\.263"], "T3", ns_text,
        ["ablation_sigma_star_full", "ablation_sigma_star_nostock", "ablation_shift_abs"], wording=True)

    # Posterior probability range and gap ---------------------------------
    post = manifest["entries"]["threshold_posterior_by_prior"]["value"]
    add("Posterior P(above) range low end (old 0.36) / interval [0.36,0.56]", [r"0\.36[\u2013\-]0\.56", r"\[0\.36,\s*0\.56\]", r"lbrack 0\.36,0\.56"], "T4/T5/T6",
        (f"rubric P_above={post['rubric']['P_above_threshold_regional']:.2f}, "
         f"flat P_above={post['flat']['P_above_threshold_regional']:.2f}, "
         f"gis_mixture P_above={post['gis_mixture']['P_above_threshold_regional']:.2f} "
         "(threshold_posterior_by_prior); axis-corrected: necessity condition MET, not a near tie"),
        ["threshold_posterior_by_prior:rubric.P_above_threshold_regional",
         "threshold_posterior_by_prior:flat.P_above_threshold_regional",
         "threshold_posterior_by_prior:gis_mixture.P_above_threshold_regional"], wording=True)
    add("Posterior P(above) flat prior (old 0.56)", [r"0\.56\b"], "T4/T5/T6",
        f"flat P_above={post['flat']['P_above_threshold_regional']:.2f} (threshold_posterior_by_prior.flat)",
        ["threshold_posterior_by_prior:flat.P_above_threshold_regional"], wording=True)
    add("Posterior P(above) GIS-mixture prior (old 0.48)", [r"0\.48\b"], "T4/T5/T6",
        f"gis_mixture P_above={post['gis_mixture']['P_above_threshold_regional']:.2f} (threshold_posterior_by_prior.gis_mixture)",
        ["threshold_posterior_by_prior:gis_mixture.P_above_threshold_regional"], wording=True,
        note="AMBIGUOUS with Table 2 zone-access scores and Fig 8 envelope [+0.48,+0.80]; disambiguate by context (posterior paragraph in §6.2 / §7.4(b) / §S13).")

    # Regional gap ----------------------------------------------------------
    gap = post["rubric"]
    add("Regional gap mean (old -0.05)", [r"-0\.05\b", r"\u22120\.05"], "T4/T5",
        f"gap_regional_mean={gap['gap_regional_mean']:.3f} (threshold_posterior_by_prior.rubric.gap_regional_mean)",
        ["threshold_posterior_by_prior:rubric.gap_regional_mean"], wording=True,
        note="Old value from the pre-axis-correction (sigma_eff vs sigma*) comparison; new value is on the regional axis and is positive (necessity met), not near zero.")
    add("Regional gap CI (old [-0.26, +0.18])", [r"\[-0\.26,\s*\+?0\.18\]"], "T4/T5",
        f"gap_regional_ci95={[round(x,3) for x in gap['gap_regional_ci95']]} (threshold_posterior_by_prior.rubric.gap_regional_ci95)",
        ["threshold_posterior_by_prior:rubric.gap_regional_ci95"], wording=True)

    # sigma_LMV / sigma* ratio ----------------------------------------------
    st, ratio, _ = manifest_value(manifest, "pp_ratio_regional")
    add("sigma_LMV/sigma* ratio (old 1.591)", [r"1\.591"], "T4",
        f"{ratio:.3f} (pp_ratio_regional, regional axis)" if st == "ok" else pending_note(manifest, "pp_ratio_regional"),
        ["pp_ratio_regional"])

    # OAT swings --------------------------------------------------------
    oat = manifest["entries"]["oat_top_swings"]["value"]
    swing_map = [(t["param"], t["swing"]) for t in oat["top_four"]]
    for old_tok in ["0.225", "0.154", "0.150", "0.137"]:
        add(f"OAT swing magnitude (old {old_tok})", [re.escape(old_tok)], "T3/T6",
            "top four swings now: " + "; ".join(f"{p}={s:.3f}" for p, s in swing_map) + " (oat_top_swings.top_four)",
            ["oat_top_swings"], note="Old figure was a single swing value; ranking/identities of top parameters changed (w0 now enters top four). Map to the correct rank position by context, not by numeric proximity.")

    # Price S(t) ----------------------------------------------------------
    price = manifest["entries"]["price_S_by_scenario"]["value"]
    add("Price S(t) above threshold (old +0.04)", [r"\+0\.04\b"], "T3/T6",
        f"pp_scenario mean_selection_post_burn={price['pp_scenario']['mean_selection_post_burn']:+.3f} (price_S_by_scenario.pp_scenario)",
        ["price_S_by_scenario:pp_scenario.mean_selection_post_burn"])
    add("Price S(t) below threshold (old -0.007)", [r"-0\.007\b", r"\u22120\.007"], "T3/T6",
        f"low_sigma mean_selection_post_burn={price['low_sigma']['mean_selection_post_burn']:+.4f} (price_S_by_scenario.low_sigma)",
        ["price_S_by_scenario:low_sigma.mean_selection_post_burn"])

    # Figure 8 ensemble ----------------------------------------------------
    fig8 = manifest["entries"]["fig8_ensemble_summary"]["value"]
    add("Fig 8 dominance median (old +0.64)", [r"\+0\.64\b"], "T3",
        f"dominance_median_postburn={fig8['dominance_median_postburn']:.2f} (fig8_ensemble_summary)",
        ["fig8_ensemble_summary:dominance_median_postburn"],
        note="CHECK against dominance_median_final_year=%.2f before applying; old prose used the post-burn-in median specifically." % fig8["dominance_median_final_year"])
    add("Fig 8 dominance envelope (old [+0.48, +0.80])", [r"\[\+0\.48,\s*\+0\.80\]"], "T3",
        f"[{fig8['dominance_p10_postburn']:.2f}, {fig8['dominance_p90_postburn']:.2f}] (fig8_ensemble_summary p10/p90 postburn)",
        ["fig8_ensemble_summary:dominance_p10_postburn", "fig8_ensemble_summary:dominance_p90_postburn"])
    add("Fig 8 monument stock range (old 22,444-24,692)", [r"22,4\d\d[\u2013\-]24,6\d\d"], "T3",
        (f"median={fig8['monument_median_final_year']:.0f}, "
         f"p10={fig8['monument_p10_final_year']:.0f}, p90={fig8['monument_p90_final_year']:.0f} "
         "(fig8_ensemble_summary final_year monument stats)"),
        ["fig8_ensemble_summary:monument_median_final_year", "fig8_ensemble_summary:monument_p10_final_year", "fig8_ensemble_summary:monument_p90_final_year"],
        note="New ensemble median (~34,436) is well above the old range; confirm this reflects the re-run 5-rep ensemble and not a units mismatch before writing into prose.")
    add("Fig 8 aggregation-size range (old 37-45)", [r"37-45"], "T3",
        (f"median={fig8['agg_size_median_final_year']:.1f}, p10={fig8['agg_size_p10_final_year']:.1f}, "
         f"p90={fig8['agg_size_p90_final_year']:.1f} (fig8_ensemble_summary agg_size final_year stats)"),
        ["fig8_ensemble_summary:agg_size_median_final_year", "fig8_ensemble_summary:agg_size_p10_final_year", "fig8_ensemble_summary:agg_size_p90_final_year"])

    # Phase-space boundary --------------------------------------------------
    st_ps, ps_boundary, _ = manifest_value(manifest, "phase_space_boundary_by_epsilon")
    if st_ps == "ok":
        # The boundary is a dict keyed by epsilon; the low- and high-epsilon
        # ends are what the frozen text quotes as a range.
        _eps_sorted = sorted(ps_boundary, key=float)
        _lo_eps, _hi_eps = _eps_sorted[0], _eps_sorted[-1]
        _lo_val, _hi_val = ps_boundary[_lo_eps], ps_boundary[_hi_eps]
        ps_low_txt = (f"{_lo_val:.3f} at epsilon={_lo_eps} (phase_space_boundary_by_epsilon; "
                      f"boundary falls to {_hi_val:.3f} at epsilon={_hi_eps})")
        ps_high_txt = (f"{_hi_val:.3f} at epsilon={_hi_eps} (phase_space_boundary_by_epsilon)")
    else:
        ps_low_txt = pending_note(manifest, "phase_space_boundary_by_epsilon")
        ps_high_txt = pending_note(manifest, "phase_space_boundary_by_epsilon")
    add("Phase-space boundary low-epsilon (old 0.55-0.60)", [r"0\.55[\u2013\-]0\.60", r"0\.55\s*-\s*0\.60"], "T3",
        ps_low_txt,
        ["phase_space_boundary_by_epsilon"])
    add("Phase-space boundary high-epsilon (old 0.42) / other 0.42 uses", [r"0\.42\b"], "T3",
        ps_high_txt + "; NOTE: 0.42 also appears as Table 2 epsilon values and OAT beta_net rows unrelated to this figure",
        ["phase_space_boundary_by_epsilon"],
        note="Token 0.42 is heavily overloaded in the text (Table 2 epsilon scores, S3.6 beta_net rows, WB sigma_site_star=0.240 rounds differently). Triage each hit individually.")

    # ABM saturation --------------------------------------------------------
    st_ss, sat_sig, _ = manifest_value(manifest, "abm_saturation_dominance_signal")
    st_sr, sat_rnd, _ = manifest_value(manifest, "abm_saturation_dominance_random")
    add("ABM saturation dominance (old +0.93)", [r"\+\s?0\.93\b", r"0\.93\d?\b"], "T3",
        (f"signal-conditional={sat_sig:+.3f} (abm_saturation_dominance_signal); "
         f"random-partner={sat_rnd:+.3f} (abm_saturation_dominance_random)")
        if st_ss == "ok" and st_sr == "ok"
        else pending_note(manifest, "abm_saturation_dominance_signal") + " / abm_saturation_dominance_random",
        ["abm_saturation_dominance_signal", "abm_saturation_dominance_random"])

    # Watson Brake regime ---------------------------------------------------
    st, wb_sig, _ = manifest_value(manifest, "wb_sigma_star_eps043_n8")
    add("WB threshold sigma* (old 0.375/0.38 rounding)", [r"0\.375\b"], "T4/T6",
        f"{wb_sig:.3f} (wb_sigma_star_eps043_n8, regional axis, eps=0.43 n=8)" if st == "ok" else pending_note(manifest, "wb_sigma_star_eps043_n8"),
        ["wb_sigma_star_eps043_n8"])
    add("WB mu_eff / sigma sample mean (old 0.319)", [r"0\.319\b"], "T4/T6",
        "no direct manifest counterpart for this specific stochastic-pilot mu_eff value; re-derive from wb_sigma_star_eps043_n8 and the WB sigma distribution used in S17.1, or rerun regime_switching_wb.py's mu_eff",
        ["wb_sigma_star_eps043_n8"],
        note="0.319 was mu_eff for the S17.1 Monte Carlo pilot (sigma mean 0.56 fed through the ecotone/window transform), not sigma* itself; confirm against results/sensitivity/regime_switching_wb.json before replacing.")

    # WB closure ---------------------------------------------------------
    wb_overpred = manifest["entries"]["wb_regime_overpred_factor_range"]["value"]
    wb_scaling = manifest["entries"]["wb_per_event_scaling_closure"]["value"]
    add("WB continuous-equilibrium overshoot factor (old 9x)", [r"9\\?times", r"9\u00d7", r"9\s*[xX]\b"], "T4/T6",
        f"overpred_factor range [{wb_overpred['min']:.2f}, {wb_overpred['max']:.2f}]x across sd/persistence grid (wb_regime_overpred_factor_range); regime-switching account now closes most years above threshold, so the flat 9x continuous-equilibrium overshoot framing changes qualitatively",
        ["wb_regime_overpred_factor_range"], wording=True)
    add("WB per-event-scaling predicted volume (old ~25,000 m3)", [r"25,000"], "T4/T6",
        f"best_alpha={wb_scaling['best_alpha']}, mean_log_overpred={wb_scaling['mean_log_overpred_at_best_alpha']:.3f} (wb_per_event_scaling_closure)",
        ["wb_per_event_scaling_closure"])
    add("WB per-event-scaling closure ratio (old 0.91x)", [r"0\.91\s?[x\u00d7]"], "T4/T6",
        f"mean_log_overpred_at_best_alpha={wb_scaling['mean_log_overpred_at_best_alpha']:.3f} at best_alpha={wb_scaling['best_alpha']} (wb_per_event_scaling_closure); convert to a ratio via 10**mean_log_overpred before writing into prose",
        ["wb_per_event_scaling_closure"])

    # Renovation ----------------------------------------------------------
    renov = manifest["entries"]["renovation_ratio"]["value"]["pp"]
    add("Renovation: steady-state monument stock (old 130 units)", [r"\b130\b"], "T4",
        f"{manifest['entries']['pp_equilibrium_M_g']['value']:.1f} units (pp_equilibrium_M_g, at lambda_W={manifest['entries']['lambda_W_pp']['value']:.4f})",
        ["pp_equilibrium_M_g", "lambda_W_pp"])
    add("Renovation: maintenance share (old 83%)", [r"83%"], "T4",
        f"{renov['maintenance_share']*100:.1f}% (renovation_ratio.pp.maintenance_share)",
        ["renovation_ratio:pp.maintenance_share"])
    add("Renovation: decay timescale 1/delta (old 12.5 yr, unchanged)", [r"12\.5\b"], "T4",
        "12.5 yr, unchanged (delta=0.08 is a fixed model parameter, not manifest-derived)",
        [], wording=True)

    # Event density ---------------------------------------------------------
    add("PP-vs-WB event-density ratio (old 47-85x)", [r"47-85"], "T4/T6",
        "no manifest key found for this ratio; verify whether it survives the WB regime-fraction correction (results/sensitivity/regime_switching_wb.json, results/sensitivity/per_event_labor_scaling.json) or needs independent recomputation from event counts (not a manifest output)",
        [], wording=True, note="CONCERN: not traceable to any manifest key; flag for the Task 4/6 implementer to resolve, possibly out of scope for the manifest and computed directly from archaeological event counts (unaffected by axis/regime corrections) plus the unchanged R(M_g) mechanism.")

    # 750,000 scaling factor -------------------------------------------------
    st_cal, cal_factor, _ = manifest_value(manifest, "calibration_scaling_factor_m3_per_unit")
    add("750,000 m3 calibration anchor / scaling-factor statements", [r"750,000"], "T4",
        (f"scaling factor={cal_factor:.2f} m3 per monument unit "
         f"(calibration_scaling_factor_m3_per_unit)")
        if st_cal == "ok"
        else pending_note(manifest, "calibration_scaling_factor_m3_per_unit"),
        ["calibration_scaling_factor_m3_per_unit"],
        note="750,000 m3 itself is the archaeological volume anchor (Gibson 2000; Ortmann and Kidder 2013) and is NOT model-derived: do not change the anchor, only the derived scaling-factor / m3-per-unit statements built on it.")

    # k_agg -----------------------------------------------------------------
    st, kagg, _ = manifest_value(manifest, "pp_equilibrium_k_agg")
    st2, keff, _ = manifest_value(manifest, "pp_equilibrium_k_eff")
    add("k_agg in the 4-6 range (old qualitative range)", [r"4-6 range", r"4 to 6"], "T1",
        f"k_agg={kagg:.2f} at PP equilibrium (pp_equilibrium_k_agg); k_eff={keff:.2f} (pp_equilibrium_k_eff)" if st == "ok" else pending_note(manifest, "pp_equilibrium_k_agg"),
        ["pp_equilibrium_k_agg", "pp_equilibrium_k_eff"], wording=True,
        note="Old prose gave a qualitative range; new prose can state the single PP-equilibrium value directly.")

    # lambda_W = 0.15 (asserted) ---------------------------------------------
    st, lw, _ = manifest_value(manifest, "lambda_W_pp")
    add("lambda_W = 0.15 (asserted; becomes derived)", [r"\\lambda_\{?W\}?\s*=\s*0\.15", r"0\.15\s*\(asserted\)", r"asserted central value of 0\.15"], "T1/T6",
        f"lambda_W={lw:.4f}, derived from C_model(lambda_W)=C_signal=0.18 (lambda_W_pp, C_model_pp), not asserted" if st == "ok" else pending_note(manifest, "lambda_W_pp"),
        ["lambda_W_pp", "C_model_pp"], wording=True)

    # Ethnographic lambda_W plausibility range 0.05-0.30 ----------------------
    add("Ethnographic lambda_W plausibility window (old 0.05-0.30)", [r"0\.05-0\.30", r"0\.05\$-\$0\.30", r"0\.05.0\.30"], "T3",
        "remove as a free-parameter justification (lambda_W is now derived, not asserted-then-bracketed); keep the ethnographic studies as a plausibility check on the derived value if desired",
        ["lambda_W_pp"], wording=True)

    # Fixed-point loop diagnostics: 18 steps, 10^-6 ---------------------------
    comp = manifest["entries"]["composite_vs_lambda_W"]["value"]
    add("Fixed-point loop convergence (old '18 steps')", [r"18 steps", r"were all 18\b", r"18\.4"], "T1/T6",
        f"loop retained as diagnostic only; converges in {comp['iterations']} iterations, relative difference from lambda_W = {comp['relative_difference']*100:.4f}% (composite_vs_lambda_W)",
        ["composite_vs_lambda_W"], wording=True)
    add("Fixed-point loop tolerance (old 10^-6)", [r"10\^\{-6\}", r"10\^-6", r"10\u207b\u2076"], "T1/T6",
        f"diagnostic only; composite lambda differs from lambda_W by {comp['relative_difference']*100:.4f}% (under 0.5%) (composite_vs_lambda_W)",
        ["composite_vs_lambda_W"], wording=True)

    # 129.78 (old equilibrium M_g at lambda_W=0.15) ---------------------------
    st, mg, _ = manifest_value(manifest, "pp_equilibrium_M_g")
    add("Equilibrium M_g at old lambda_W=0.15 (old 129.78)", [r"129\.78"], "T1/T6",
        f"{mg:.2f} at derived lambda_W={lw:.4f} (pp_equilibrium_M_g)" if st == "ok" else pending_note(manifest, "pp_equilibrium_M_g"),
        ["pp_equilibrium_M_g", "lambda_W_pp"])

    return g


TOKEN_LABELS_ORDER = None  # groups already carry ordering


# ---------------------------------------------------------------------------
# Grep helpers
# ---------------------------------------------------------------------------

def load_lines(path):
    with open(path, encoding="utf-8") as f:
        return f.readlines()


def context_words(line, match_start, match_end, n=12):
    """~n words of context centered on the match."""
    before = line[:match_start].split()
    after = line[match_end:].split()
    match_text = line[match_start:match_end]
    half = n // 2
    ctx = before[-half:] + [f"[[{match_text}]]"] + after[:half]
    return " ".join(ctx)


def find_occurrences(lines, pattern):
    rx = re.compile(pattern)
    out = []
    for i, line in enumerate(lines, start=1):
        for m in rx.finditer(line):
            out.append((i, context_words(line, m.start(), m.end()), m.group(0)))
    return out


# ---------------------------------------------------------------------------
# Section inventory (Table 2)
# ---------------------------------------------------------------------------

HEADING_RE = re.compile(r"^(#{2,3})\s+(.*)$")


def get_headings(lines):
    out = []
    for i, line in enumerate(lines, start=1):
        m = HEADING_RE.match(line.rstrip("\n"))
        if m:
            out.append((i, len(m.group(1)), m.group(2).strip()))
    return out


def heading_task_manuscript(heading_text, line_no):
    t = heading_text.lower()
    if t.startswith("abstract"):
        return "T2"
    if re.match(r"^1\.? introduction|^1 introduction", t) or t.startswith("1."):
        return "T2"
    if t.startswith("2.") or t == "2. theoretical framework" or re.match(r"^2\b", t):
        return "T1"
    if t.startswith("3.") or "agent-based model" in t:
        return "T2"
    if t.startswith("4."):
        return "T3"
    if t.startswith("5."):
        return "none (archaeological content unchanged per Global Constraints; verify only)"
    if t.startswith("6."):
        return "T4"
    if t.startswith("7."):
        return "T5"
    if t.startswith("8."):
        return "T5"
    if "acknowledg" in t or "data availab" in t:
        return "none"
    if "references cited" in t:
        return "T7 (add theory-paper reference)"
    if "supplemental material" in t:
        return "(boundary marker)"
    return "unclassified -- verify manually"


SECTION_NUM_RE = re.compile(r"^s(\d+)(?:\.(\d+))?", re.IGNORECASE)


def heading_task_supplemental(heading_text, line_no):
    t = heading_text.lower().strip()
    m = SECTION_NUM_RE.match(t)
    if "table s1" in t or "table s2" in t:
        return "T6 (Step 2, parameters)"
    if "supplemental references" in t:
        return "T7 (add theory-paper reference to RIS/refs)"
    if m:
        n = int(m.group(1))
        if n == 1:
            return "T6 (Step 1, ODD)"
        if n == 2:
            return "T6 (Step 2, parameters)"
        if n == 3:
            return "T6 (Step 3, sensitivity)"
        if n == 4:
            return "T6 (figure captions)"
        if n == 5:
            return "T6 (Step 4)"
        if n == 6:
            return "T4 (Table 2 support) / T6 general"
        if n == 7:
            return "T6 (Step 5)"
        if n == 8:
            return "T7 (terminology sweep only; not itemized in Task 6)"
        if n == 9:
            return "T6 (figure captions)"
        if n == 10:
            return "T6 (Step 6) / T4 Step 3 cross-reference"
        if n in (11, 12, 14, 15, 16):
            return "T7 (terminology sweep only; not itemized in Task 6)"
        if n == 13:
            return "T4 (Table 2 Monte Carlo)"
        if n == 17:
            return "T6 (Step 6 for S17.1/S17.2; general for S17.3-S17.8)"
    return "unclassified -- verify manually"


# Audit §1 finding -> PP location line references (Manuscript.md unless
# prefixed Supp). Transcribed from mls_consistency_audit_2026-09-02.md §1
# table, "PP location" column, Jul 2 Manuscript.md / Supplemental.md line
# numbers. Findings with no PP location (theory-paper-only, e.g. #24) are
# omitted here and listed separately.
FINDING_PP_LOCATIONS = {
    1: [("Ms", 121), ("Ms", 133), ("Ms", 595)],
    2: [("Ms", 183), ("Ms", 195), ("Ms", 197), ("Ms", 205), ("Ms", 229), ("Ms", 285), ("Ms", 235), ("Supp", 168), ("Supp", 170)],
    3: [("Ms", 181), ("Ms", 183), ("Supp", 172), ("Supp", 176)],
    4: [("Ms", 277), ("Ms", 285), ("Ms", 287), ("Supp", 174)],
    5: [("Ms", 17), ("Ms", 43), ("Ms", 133), ("Ms", 565)],
    6: [("Ms", 139)],
    7: [("Ms", 613), ("Ms", 625), ("Ms", 687)],
    8: [("Ms", 133), ("Ms", 139), ("Ms", 195), ("Ms", 207), ("Ms", 213)],
    9: [("Ms", 58), ("Ms", 217), ("Ms", 219), ("Supp", 15), ("Supp", 32)],
    10: [("Ms", 60), ("Ms", 65)],
    11: [("Ms", 165), ("Ms", 169)],
    12: [("Ms", 181), ("Supp", 144)],
    13: [("Ms", 181), ("Ms", 189), ("Supp", 180), ("Supp", 182)],
    14: [("Ms", 129), ("Ms", 133), ("Ms", 593), ("Ms", 595), ("Supp", 356), ("Supp", 391)],
    15: [("Ms", 153), ("Ms", 549), ("Ms", 553)],
    16: [("Supp", 188)],  # Table S2, approx start line
    17: [("Ms", 141)],
    18: [("Ms", 151)],
    19: [("Ms", 43), ("Ms", 49)],
    20: [("Supp", 172)],
    21: [("Supp", 100), ("Supp", 35)],  # Table S1/S2 + S1.6
    22: [("Ms", 145), ("Ms", 591)],
    23: [("Ms", 211)],
    25: [("Ms", 587), ("Ms", 591)],
}
FINDING_NO_PP_LOCATION = [24]


def heading_span_lookup(headings, total_lines):
    """headings: list of (line_no, level, text). Returns list of
    (start_line, end_line, text) spans at the finest granularity available."""
    spans = []
    for idx, (line_no, level, text) in enumerate(headings):
        end = headings[idx + 1][0] - 1 if idx + 1 < len(headings) else total_lines
        spans.append((line_no, end, text))
    return spans


def line_to_heading(spans, line_no):
    for start, end, text in spans:
        if start <= line_no <= end:
            return text
    return None


def build_section_inventory(ms_lines, supp_lines):
    ms_headings = get_headings(ms_lines)
    supp_headings = get_headings(supp_lines)
    ms_spans = heading_span_lookup(ms_headings, len(ms_lines))
    supp_spans = heading_span_lookup(supp_headings, len(supp_lines))

    # finding -> set of section headings it touches
    section_findings = {}
    for finding_num, locs in FINDING_PP_LOCATIONS.items():
        for doc, line_no in locs:
            spans = ms_spans if doc == "Ms" else supp_spans
            heading = line_to_heading(spans, line_no)
            if heading:
                section_findings.setdefault((doc, heading), set()).add(finding_num)

    rows = []
    for line_no, level, text in ms_headings:
        task = heading_task_manuscript(text, line_no)
        findings = sorted(section_findings.get(("Ms", text), set()))
        rows.append(("Manuscript.md", line_no, "#" * level, text, task, findings))

    # Unnumbered ### subheadings under S2 (e.g. "Cost parameters",
    # "Signaling parameters") don't match SECTION_NUM_RE; inherit the task
    # of the nearest preceding numbered ## heading instead of "unclassified".
    last_numbered_task = None
    for line_no, level, text in supp_headings:
        m = SECTION_NUM_RE.match(text.lower().strip())
        if level == 2 and m:
            last_numbered_task = heading_task_supplemental(text, line_no)
            task = last_numbered_task
        else:
            task = heading_task_supplemental(text, line_no)
            if task == "unclassified -- verify manually" and last_numbered_task is not None:
                task = last_numbered_task + " (inherited from enclosing section)"
        findings = sorted(section_findings.get(("Supp", text), set()))
        rows.append(("Supplemental.md", line_no, "#" * level, text, task, findings))
    return rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def escape_pipe(s):
    return s.replace("|", "\\|")


def main():
    manifest = load_manifest()
    ms_lines = load_lines(MANUSCRIPT)
    supp_lines = load_lines(SUPPLEMENTAL)
    groups = build_groups(manifest)

    rows = []
    for grp in groups:
        for pattern in grp["patterns"]:
            for doc_name, lines in [("Manuscript.md", ms_lines), ("Supplemental.md", supp_lines)]:
                for line_no, ctx, matched_text in find_occurrences(lines, pattern):
                    rows.append({
                        "label": grp["label"],
                        "file_line": f"{doc_name}:{line_no}",
                        "context": ctx,
                        "old_value": matched_text,
                        "new_value": grp["new_value"],
                        "manifest_keys": (", ".join(f"`{k}`" for k in grp["manifest_keys"])
                                           or NO_MANIFEST_KEY),
                        "task": grp["task"],
                        "wording": "yes" if grp["wording"] else "no",
                        "note": grp["note"],
                    })

    # Three-way split, all counted rather than assumed. A row is PENDING when
    # its manifest key is not yet ok; it is unbacked when the row-family has no
    # manifest key at all (the event-density ratio and the renovation decay
    # timescale, which are not manifest outputs). Everything else carries a
    # manifest-derived proposed value. Counting unbacked rows as "with a
    # manifest value", as an earlier version did, overstated the coverage.
    n_pending = sum(1 for r in rows if "PENDING" in r["new_value"])
    n_no_key = sum(1 for r in rows if r["manifest_keys"] == NO_MANIFEST_KEY
                    and "PENDING" not in r["new_value"])
    n_ok = len(rows) - n_pending - n_no_key

    section_rows = build_section_inventory(ms_lines, supp_lines)

    lines_out = []
    lines_out.append("# Numbers map and section inventory (2026-09)")
    lines_out.append("")
    header = (f"Generated by `scripts/analysis/build_numbers_map.py` against manifest git_head "
              f"`{manifest.get('git_head', '?')}`.")
    if n_pending:
        header += (" Re-run this script after the background batch fills in the manifest's "
                    "pending keys to refresh Table 1's PENDING rows.")
    else:
        header += (" No row is waiting on a pending manifest key.")
    lines_out.append(header)
    lines_out.append("")
    lines_out.append(
        f"**Table 1 occurrence count:** {len(rows)} total: {n_ok} with a manifest-derived "
        f"proposed value, {n_no_key} with no manifest key (resolve by hand; see each row's "
        f"note), {n_pending} PENDING on a manifest key that is not yet filled in.")
    lines_out.append("")
    lines_out.append("## Table 1: Numbers map")
    lines_out.append("")
    lines_out.append("Every occurrence of a model-derived token named in Task 0 Step 2, with the proposed "
                      "replacement. `wording change` = yes means the fix is not a pure digit swap (framing, "
                      "removed mechanism, or terminology also changes); later tasks should read the note "
                      "column before applying. AMBIGUOUS notes mean the literal token search cannot by "
                      "itself distinguish two different quantities that happen to share a numeral; use the "
                      "context column and the surrounding prose to pick the right manifest key.")
    lines_out.append("")
    lines_out.append("| Group | file:line | context (~12 words) | old value in text | proposed new value | manifest key(s) | task | wording change | note |")
    lines_out.append("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        lines_out.append("| " + " | ".join([
            escape_pipe(r["label"]),
            escape_pipe(r["file_line"]),
            escape_pipe(r["context"]),
            escape_pipe(r["old_value"]),
            escape_pipe(r["new_value"]),
            escape_pipe(r["manifest_keys"]),
            escape_pipe(r["task"]),
            r["wording"],
            escape_pipe(r["note"]),
        ]) + " |")

    lines_out.append("")
    lines_out.append("## Table 2: Section inventory")
    lines_out.append("")
    lines_out.append("Every `##`/`###` heading in both documents, the Plan 3 task that owns it, and the "
                      "audit findings (docs/jamt/mls_consistency_audit_2026-09-02.md §1) whose PP location "
                      "falls inside that section as of the Jul 2 (Manuscript.md) / Jun 30 (Supplemental.md) "
                      "line numbers frozen in the audit. Finding 24 has no PP location (informational only, "
                      "theory-paper companion-work note) and is not attached to any section.")
    lines_out.append("")
    lines_out.append("| Document | Line | Level | Heading | Owning task | Audit findings to close |")
    lines_out.append("|---|---|---|---|---|---|")
    for doc, line_no, level, text, task, findings in section_rows:
        findings_str = ", ".join(f"#{n}" for n in findings) if findings else ""
        lines_out.append(f"| {doc} | {line_no} | {level} | {escape_pipe(text)} | {escape_pipe(task)} | {findings_str} |")

    lines_out.append("")
    lines_out.append(f"Finding #{FINDING_NO_PP_LOCATION[0]} (companion-work deferral) has no PP location and is not attached to any section above; see audit §1.")
    lines_out.append("")

    OUT.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print(f"Wrote {OUT} ({len(rows)} Table 1 rows: {n_ok} manifest-backed, "
          f"{n_no_key} with no manifest key, {n_pending} PENDING; "
          f"{len(section_rows)} Table 2 rows).")


if __name__ == "__main__":
    main()
