#!/usr/bin/env python3
"""
Create Figure: Regional Chronological Synthesis

Shows the revised chronological framework from Kidder & Grooms 2024,
Grooms et al. 2023, Kidder Henry & Arco 2018, and Saunders et al. 2005.

Two panels:
A. Regional timeline showing Watson Brake, Jaketown, and Poverty Point
   occupation spans with construction events, exchange networks, and
   the flood/collapse event.
B. Expanded view of the construction window (3500-3000 BP) showing
   convergence of construction events and the flood termination.

Formatting follows CLAUDE.md requirements:
- Sans-serif font
- Colorblind-safe palette (Okabe-Ito derived)
- 300 DPI, 7 inch width
- No titles on figures

Author: Generated for Poverty Point JAS manuscript
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
from matplotlib.patches import FancyArrowPatch, Rectangle, Patch
from matplotlib.gridspec import GridSpec
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUTPUT_DIR = os.path.join(PROJECT_ROOT, 'figures', 'manuscript')
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Shared project figure style (Arial, Okabe-Ito, panel letters)
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fig_style import apply_style, panel_label, OI  # noqa: E402

apply_style(9)

# Okabe-Ito palette under the names this script uses
CB = {
    'blue': OI['blue'],
    'orange': OI['orange'],
    'green': OI['green'],
    'red': OI['vermillion'],
    'purple': OI['purple'],
    'brown': '#A6761D',
    'gray': '#8C8C8C',
    'yellow': OI['yellow'],
    'light_blue': OI['sky'],
    'dark_gray': '#555555',
}

# ============================================================
# Data from processed papers (all dates in cal BP)
# ============================================================

# Watson Brake (Saunders et al. 2005)
# Revised 2026-11-29 against the article. Earthworks begun ca. 3500 B.C.
# (5450 cal BP); substantial mound raising from ca. 3350 B.C. (5300 cal BP);
# last dated fill ca. 3000 B.C. (4950 cal BP); no absolute date for the end
# (2005b:631, 646, 648). The authors place the end of building within ENSO
# Pulse 4, 2975-2675 B.C. (2005b:664), so the light extension runs to 4625.
wb_occupation = (5450, 4950)
wb_construction = [(5300, 4950)]
wb_end_latest = 4625
wb_label = 'Watson Brake'

# Frenchman's Bend (range from D. Greenlee, co-author review comment 27,
# docs/jamt/greenlee_review_inventory.md; the five dates with large errors
# are in Saunders et al. 1994:142-143, 151, 153)
# Most dates have large SDs (+/-120 to +/-230); two reliable dates
# (Campeloma shell +/-40; charcoal +/-60) span 5600-5320 BP (2sigma)
fmb_occupation = (5600, 5320)
fmb_label = "Frenchman's Bend"

# Lower Jackson (Saunders et al. 2001:75). The only date, Beta-143029,
# 5000 +/- 60 BP, 3955-3655 BC at 2 sigma (= 5904-5604 cal BP), is on an
# aggregate charcoal sample from the buried surface beneath the mound. It is
# a terminus post quem: the mound was built at an unknown time afterwards
# (Saunders et al. 2001:75; Kidder and Grooms 2024:113-114, who also reject it
# as a multi-entity sample). Until 2026-11-19 the mound was drawn as a
# construction event at 5500 +/- 150 cal BP, a value no source reports.
lj_tpq = (5904, 5604)
lj_label = 'Lower Jackson'

# Modeled phases are given as (Start boundary range, End boundary range),
# each a 95.4% (2 sigma) range in cal BP, oldest first. Until 2026-11-19 the
# Jaketown phases were drawn from their Start boundary ranges alone, which
# showed the uncertainty in when a phase began as if it were the phase's
# length. Each phase is now drawn from the midpoint of its Start range to the
# midpoint of its End range, with whiskers showing both ranges.
# Jaketown (Grooms et al. 2023:1459, 1464, phase headings, 2 sigma)
jt_phase2 = ((3585, 3395), (3445, 3380))   # intensive occupation
jt_phase3 = ((3425, 3365), (3390, 3325))   # earthwork construction, Mounds A and X
jt_feasting = 3430          # fall feasting episode before mound construction
jt_label = 'Jaketown'

# Poverty Point
pp_occupation = (3650, 3050)    # conventional span (Table 1; ca. 1700-1100 BCE), panel A
# Model 4 SITE occupation boundaries (Kidder and Grooms 2024:106, Table 2, 95.4% hpd)
pp_occ_model = ((3535, 3430), (3250, 3135))
# Model 5 boundaries on dates from material sealed beneath the earthworks
# (Kidder and Grooms 2024:109, Figure 6 caption, 95.4% hpd). Construction
# followed these dates; no surface of any construction is dated.
pp_ew_tpq = ((3400, 3200), (3320, 3045))
# Mound A: four dates from the buried surface beneath the mound, combined
# range 3342-3206 cal BP (95%), mean 3261 (Ortmann and Kidder 2013)
pp_moundA = 3261
pp_moundA_rng = (3342, 3206)
# Ridge West 3: built after 3355-3210 cal BP (95.4%), the youngest acceptable
# date from the buried pre-construction surface (Kidder et al. 2021:212)
pp_rw3_rng = (3355, 3210)
pp_label = 'Poverty Point'

# Key events
gap_wb_pp = (4950, 3650)  # last dated Watson Brake fill to PP emergence; 975 yr if building ran to 4625
# End of the Poverty Point-period occupation at Jaketown, buried by the
# crevasse splay: median 3310, 95.4% range 3400-3140 cal BP; Early Woodland
# reoccupation median 2780 cal BP (Kidder et al. 2018, Table 2). 3310 is a
# modeled boundary median, not a date on the crevasse deposit.
flood_event = 3310
flood_rng = (3400, 3140)
abandonment_end = 2780


def mid(rng):
    return (rng[0] + rng[1]) / 2.0


def draw_phase(ax, y, phase, color, alpha, height, whisker_dy):
    """Bar between boundary midpoints, with whiskers for both boundary ranges."""
    (s, e) = phase
    ax.barh(y, mid(s) - mid(e), left=mid(e), height=height, color=color,
            alpha=alpha, edgecolor='black', linewidth=0.6)
    for rng in (s, e):
        ax.errorbar(mid(rng), y + whisker_dy, xerr=(rng[0] - rng[1]) / 2.0,
                    fmt='none', ecolor='black', elinewidth=0.8, capsize=2.5,
                    zorder=6)

# ============================================================
# Figure
# ============================================================

# constrained layout with no tight savefig bbox, so the saved canvas is
# exactly the declared 7 in (2100 px at 300 dpi). It was 2,236 px because
# bbox_inches='tight' with pad_inches=0.2 added padding beyond the figsize.
fig = plt.figure(figsize=(7, 6), layout='constrained')
# figure=fig so constrained layout manages this grid; without it the
# long site tick labels are clipped at the canvas edge.
gs = GridSpec(2, 1, height_ratios=[1, 1.2], figure=fig)

# ------ Panel A: Full regional timeline ------
ax1 = fig.add_subplot(gs[0])

y_positions = {
    "Frenchman's Bend": 4.5,
    'Lower Jackson': 3.5,
    'Watson Brake': 2.5,
    'Jaketown': 1.5,
    'Poverty Point': 0.5,
}
bar_height = 0.6

# Frenchman's Bend (Middle Archaic; two reliable dates span 5600-5320 BP,
# many other dates have large SDs in this range or older). Solid bar shows
# the reliable cluster; light extension to older dates indicates the broader
# uncertainty envelope.
ax1.barh(y_positions[fmb_label], 400, left=5350, height=bar_height,
         color=CB['purple'], alpha=0.18, edgecolor='none')
ax1.barh(y_positions[fmb_label], fmb_occupation[0] - fmb_occupation[1],
         left=fmb_occupation[1], height=bar_height, color=CB['purple'],
         alpha=0.7, edgecolor=CB['purple'], linewidth=1.0)

# Lower Jackson: the 2-sigma range of the submound date (whisker, gray
# diamond at its midpoint) and an open arrow toward younger ages, since the
# mound was built at an unknown time after it.
ax1.errorbar(mid(lj_tpq), y_positions[lj_label], xerr=(lj_tpq[0] - lj_tpq[1]) / 2.0,
             fmt='D', color=CB['gray'], markersize=7, markeredgecolor='black',
             markeredgewidth=0.8, ecolor='black', capsize=3, linewidth=1, zorder=6)
ax1.annotate('', xy=(lj_tpq[1] - 380, y_positions[lj_label]),
             xytext=(lj_tpq[1], y_positions[lj_label]),
             arrowprops=dict(arrowstyle='->', color=CB['gray'], lw=1.2, ls='--'))
ax1.text(lj_tpq[1] - 400, y_positions[lj_label], 'mound built after\nsubmound date',
         fontsize=7, color=CB['gray'], ha='right', va='center', style='italic')

# Watson Brake
ax1.barh(y_positions[wb_label], wb_occupation[0] - wb_occupation[1],
         left=wb_occupation[1], height=bar_height, color=CB['brown'],
         alpha=0.4, edgecolor=CB['brown'], linewidth=0.8)
for cs, ce in wb_construction:
    ax1.barh(y_positions[wb_label], cs - ce, left=ce, height=bar_height,
             color=CB['brown'], alpha=0.8, edgecolor='black', linewidth=0.5)
ax1.barh(y_positions[wb_label], wb_occupation[1] - wb_end_latest,
         left=wb_end_latest, height=bar_height, color=CB['brown'],
         alpha=0.15, edgecolor=CB['brown'], linewidth=0.8, linestyle='--')

# Jaketown: initial occupation ca. 4500 cal BP (Grooms et al. 2023:1459) to
# burial by the crevasse splay at 3310 cal BP (Kidder et al. 2018); Table 1
# (changed from 4000-3000 on 2026-11-17 to match the sources) with the earthwork-construction sub-block. Phase detail is in Panel B.
jt_occupation_A = (4500, 3310)
ax1.barh(y_positions[jt_label], jt_occupation_A[0] - jt_occupation_A[1],
         left=jt_occupation_A[1], height=bar_height, color=CB['blue'],
         alpha=0.3, edgecolor=CB['blue'], linewidth=0.8)
ax1.barh(y_positions[jt_label], mid(jt_phase3[0]) - mid(jt_phase3[1]),
         left=mid(jt_phase3[1]), height=bar_height, color=CB['blue'],
         alpha=0.85, edgecolor='black', linewidth=0.8)

# Poverty Point
ax1.barh(y_positions[pp_label], pp_occupation[0] - pp_occupation[1],
         left=pp_occupation[1], height=bar_height, color=CB['orange'],
         alpha=0.4, edgecolor=CB['orange'], linewidth=0.8)
ax1.barh(y_positions[pp_label], mid(pp_ew_tpq[0]) - mid(pp_ew_tpq[1]),
         left=mid(pp_ew_tpq[1]), height=bar_height, color=CB['orange'],
         alpha=0.85, edgecolor='black', linewidth=0.8)

# Flood event line (limited to the LA period y-range; the flood marks
# the end of LA at PP and Jaketown but is irrelevant to the MA sites above)
ax1.axvline(x=flood_event, color=CB['red'], linewidth=2, linestyle='-',
            alpha=0.8, zorder=5, ymin=0.03, ymax=0.36)

# Watson-Brake-to-Poverty-Point gap annotation (1,050 yr). Drawn in the
# channel between the Jaketown row (1.5) and the Watson Brake row (2.5) so
# it does not read as belonging to Jaketown.
gap_mid = (gap_wb_pp[0] + gap_wb_pp[1]) / 2
ax1.annotate('', xy=(gap_wb_pp[1], 2.0), xytext=(gap_wb_pp[0], 2.0),
             arrowprops=dict(arrowstyle='<->', color=CB['gray'],
                             lw=1.0, ls='--'))
ax1.text(gap_mid, 2.0, 'gap of ~975 to 1,300 yr', fontsize=7, ha='center', va='center',
         color='#555555', style='italic', zorder=7,
         bbox=dict(boxstyle='square,pad=0.05', facecolor='white', edgecolor='none'))

# Labels
ax1.set_yticks([0.5, 1.5, 2.5, 3.5, 4.5])
ax1.set_yticklabels(['Poverty Point', 'Jaketown', 'Watson Brake',
                     'Lower Jackson', "Frenchman's Bend"])
ax1.set_xlabel('Calendar years BP')
ax1.set_xlim(6000, 2200)
ax1.invert_xaxis()
ax1.set_xlim(2200, 6000)  # re-enforce after invert; shows the Lower Jackson range to 5904
ax1.set_ylim(-0.1, 5.9)
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)

# Legend for Panel A
legend_elements = [
    Patch(facecolor=CB['gray'], alpha=0.25, edgecolor='gray',
          label='Occupation'),
    Patch(facecolor=CB['gray'], alpha=0.85, edgecolor='black',
          label='Earthwork construction'),
    plt.Line2D([0], [0], color=CB['red'], linewidth=2,
               label='End of Jaketown occupation (median 3310 BP)'),
]
ax1.legend(handles=legend_elements, loc='upper left', framealpha=0.9,
           fontsize=7, ncol=2)

panel_label(ax1, 'A')

# ------ Panel B: Expanded construction window ------
ax2 = fig.add_subplot(gs[1])

# Rows (y): Jaketown occupation phase 2 (3.3), Jaketown earthwork phase 3
# (2.8), Poverty Point modeled occupation (2.3), Poverty Point Model 5
# boundaries on dates from beneath the earthworks (1.8), Mound A (1.25),
# Ridge West 3 (0.7). Each phase has its own row so that its boundary
# whiskers, drawn through the bar centre, do not overlap another phase's.
Y_JT2, Y_JT3, Y_PPO, Y_PPE, Y_MA, Y_RW3 = 3.3, 2.8, 2.3, 1.8, 1.25, 0.7
draw_phase(ax2, Y_JT2, jt_phase2, CB['blue'], 0.35, 0.34, 0.0)
draw_phase(ax2, Y_JT3, jt_phase3, CB['blue'], 0.9, 0.34, 0.0)
draw_phase(ax2, Y_PPO, pp_occ_model, CB['orange'], 0.3, 0.34, 0.0)
draw_phase(ax2, Y_PPE, pp_ew_tpq, CB['orange'], 0.9, 0.34, 0.0)

# Jaketown feasting event (Grooms et al. 2023:1464, citing Ward et al.
# 2022:769) at 3430 cal BP, just before Jaketown earthwork construction.
# The axis is inverted so that BP increases left to right; offsets are in
# display points, so a positive x offset places the label on the older side.
ax2.plot(jt_feasting, Y_JT2 + 0.3, marker='v', color=CB['green'],
         markersize=8, zorder=5)
ax2.annotate('Fall feasting', xy=(jt_feasting, Y_JT2 + 0.3),
             xytext=(7, 0), textcoords='offset points', fontsize=7,
             color=CB['green'], ha='left', va='center', fontweight='bold')

# Exchange annotation at the older limit of the phase 2 Start boundary
ax2.text(3555, Y_JT2 + 0.68, 'Soapstone exchange begins', fontsize=7,
         color=CB['blue'], ha='center', va='center', style='italic')

# Individual construction events: each built after the dated buried surface
# beneath it (whisker = 95% range of those dates)
ax2.errorbar(mid(pp_moundA_rng), Y_MA, xerr=(pp_moundA_rng[0] - pp_moundA_rng[1]) / 2.0,
             fmt='none', ecolor='black', elinewidth=0.8, capsize=2.5, zorder=4)
ax2.plot(pp_moundA, Y_MA, marker='s', color=CB['orange'], markersize=8,
         zorder=5, markeredgecolor='black', markeredgewidth=0.5)
ax2.annotate('Mound A: after 3342-3206 BP,\nbuilt in <90 days', xy=(pp_moundA_rng[0], Y_MA),
             xytext=(8, 0), textcoords='offset points',
             fontsize=7, color=CB['dark_gray'], ha='left', va='center')

ax2.errorbar(mid(pp_rw3_rng), Y_RW3, xerr=(pp_rw3_rng[0] - pp_rw3_rng[1]) / 2.0,
             fmt='none', ecolor='black', elinewidth=0.8, capsize=2.5, zorder=4)
ax2.plot(mid(pp_rw3_rng), Y_RW3, marker='D', color=CB['orange'], markersize=7,
         zorder=5, markeredgecolor='black', markeredgewidth=0.5)
ax2.annotate('Ridge West 3: after 3355-3210 BP,\nbuilt in days to weeks', xy=(pp_rw3_rng[0], Y_RW3),
             xytext=(8, 0), textcoords='offset points',
             fontsize=7, color=CB['dark_gray'], ha='left', va='center')

# End of the Jaketown Poverty Point-period occupation: median line and the
# 95.4% range of the modeled boundary
ax2.axvspan(flood_rng[0], flood_rng[1], color=CB['red'], alpha=0.07, zorder=0)
ax2.axvline(x=flood_event, color=CB['red'], linewidth=2.0, alpha=0.8,
            zorder=5)

# Interval between the modeled medians for the end of the Jaketown
# occupation and its Early Woodland reoccupation
ax2.annotate('', xy=(abandonment_end, 4.25), xytext=(flood_event, 4.25),
             arrowprops=dict(arrowstyle='<->', color=CB['red'], lw=1.0))
ax2.text((flood_event + abandonment_end) / 2, 4.32,
         '~530 yr between medians', fontsize=7, ha='center',
         color=CB['red'], style='italic')

# Arrows showing convergence
ax2.annotate('', xy=(3315, 4.8), xytext=(3425, 4.8),
             arrowprops=dict(arrowstyle='->', color=CB['purple'], lw=1.5))
ax2.annotate('', xy=(3315, 4.55), xytext=(3535, 4.55),
             arrowprops=dict(arrowstyle='->', color=CB['purple'], lw=1.5))
ax2.text(3550, 4.675, 'Convergence', fontsize=8, color=CB['purple'],
         fontweight='bold', ha='left', va='center')

# Post-flood annotation
ax2.text(2900, Y_RW3,
         'Post-flood: no monuments,\nno exchange, no lapidary art',
         fontsize=7, color=CB['red'], ha='center', va='center',
         bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                   edgecolor=CB['red'], alpha=0.8))

# Labels
ax2.set_yticks([Y_RW3, Y_MA, Y_PPE, Y_PPO, Y_JT3, Y_JT2])
ax2.set_yticklabels(['Ridge West 3', 'Mound A', 'PP earthworks\n(dates beneath)',
                     'PP occupation', 'Jaketown\nearthworks', 'Jaketown intensive\noccupation'])
ax2.set_xlabel('Calendar years BP')
ax2.set_xlim(3700, 2700)
ax2.invert_xaxis()
ax2.set_ylim(0.35, 5.0)
ax2.spines['top'].set_visible(False)
ax2.spines['right'].set_visible(False)

panel_label(ax2, 'B')

# Save
plt.savefig(os.path.join(OUTPUT_DIR, 'figure_10_regional_chronology.png'),
            dpi=300, facecolor='white')
plt.savefig(os.path.join(OUTPUT_DIR, 'figure_10_regional_chronology.pdf'),
            facecolor='white')
plt.close()

print("Figure saved to figures/manuscript/figure_10_regional_chronology.png")
print("Figure saved to figures/manuscript/figure_10_regional_chronology.pdf")
